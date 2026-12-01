#include "traininghub/controllers/RestricaoAlunoController.h"
#include "traininghub/services/RestricaoAlunoService.h"
#include "traininghub/security/AuthorizationGuard.h"

#include <drogon/drogon.h>
#include <charconv>
#include <memory>
#include <utility>

namespace traininghub::controllers
{
namespace
{
using HttpCallback = std::function<void(const drogon::HttpResponsePtr &)>;

services::RestricaoAlunoService service()
{
    const auto db = drogon::app().getDbClient("default");
    return services::RestricaoAlunoService{repositories::RestricaoAlunoRepository{db}, repositories::TreinoRepository{db}};
}

drogon::HttpResponsePtr message(drogon::HttpStatusCode status, const std::string &text)
{
    Json::Value json;
    json["erro"] = text;
    auto response = drogon::HttpResponse::newHttpJsonResponse(json);
    response->setStatusCode(status);
    return response;
}

HttpCallback noStore(HttpCallback callback)
{
    return [callback = std::move(callback)](const drogon::HttpResponsePtr &response)
    {
        response->addHeader("Cache-Control", "no-store");
        callback(response);
    };
}

services::RestricaoAlunoService::ErrorCallback onError(HttpCallback callback)
{
    return [callback](services::RestricaoAlunoError error)
    {
        using services::RestricaoAlunoError;
        switch (error)
        {
        case RestricaoAlunoError::InvalidInput:
            callback(message(drogon::k400BadRequest,
                "Informe categoria e grupo muscular canonicos e descricao nula ou com texto valido de ate 1000 caracteres.")); break;
        case RestricaoAlunoError::Unauthorized:
            callback(security::AuthorizationGuard::error(drogon::k401Unauthorized)); break;
        case RestricaoAlunoError::Forbidden:
            callback(security::AuthorizationGuard::error(drogon::k403Forbidden)); break;
        case RestricaoAlunoError::NotFound:
            callback(message(drogon::k404NotFound, "Aluno ou restricao nao encontrado na academia.")); break;
        case RestricaoAlunoError::IneligibleAluno:
            callback(message(drogon::k400BadRequest, "Aluno deve possuir Usuario e Perfil Aluno ativos.")); break;
        case RestricaoAlunoError::Conflict:
            callback(message(drogon::k409Conflict, "Relacionamento indisponivel ou alterado durante a escrita.")); break;
        case RestricaoAlunoError::Internal:
            callback(message(drogon::k500InternalServerError, "Erro interno ao acessar restricoes do aluno.")); break;
        }
    };
}

Json::Value toJson(const models::RestricaoAluno &restricao)
{
    Json::Value json;
    json["id"] = Json::Int64(restricao.id);
    json["aluno_id"] = Json::Int64(restricao.alunoId);
    json["categoria"] = restricao.categoria;
    json["grupo_muscular"] = restricao.grupoMuscular;
    json["descricao"] = restricao.descricao ? Json::Value(*restricao.descricao) : Json::Value(Json::nullValue);
    json["ativo"] = restricao.ativo;
    json["criado_em"] = restricao.criadoEm;
    json["atualizado_em"] = restricao.atualizadoEm;
    return json;
}

Json::Value toJson(const repositories::RestricaoParaInstrutor &restricao)
{
    Json::Value json;
    json["id"] = Json::Int64(restricao.id);
    json["categoria"] = restricao.categoria;
    json["grupo_muscular"] = restricao.grupoMuscular;
    return json;
}

std::optional<std::int64_t> positiveId(const std::string &text)
{
    std::int64_t id{};
    const auto [end, error] = std::from_chars(text.data(), text.data() + text.size(), id);
    if (error != std::errc{} || end != text.data() + text.size() || id <= 0) return std::nullopt;
    return id;
}

std::optional<Json::Value> strictJson(const drogon::HttpRequestPtr &req)
{
    if (req->contentType() != drogon::CT_APPLICATION_JSON || req->body().empty()) return std::nullopt;
    Json::CharReaderBuilder builder;
    Json::CharReaderBuilder::ecma404Mode(&builder.settings_);
    builder["collectComments"] = false;
    builder["rejectDupKeys"] = true;
    builder["stackLimit"] = static_cast<Json::UInt>(drogon::app().getJsonParserStackLimit());
    const std::unique_ptr<Json::CharReader> reader(builder.newCharReader());
    Json::Value json;
    Json::String errors;
    const auto body = req->body();
    try
    {
        if (!reader->parse(body.data(), body.data() + body.size(), &json, &errors)) return std::nullopt;
    }
    catch (const Json::Exception &)
    {
        return std::nullopt;
    }
    return json;
}

std::optional<services::DadosRestricaoAluno> readDados(const drogon::HttpRequestPtr &req)
{
    const auto json = strictJson(req);
    if (!req->query().empty() || !json || !json->isObject()
        || json->size() != (json->isMember("descricao") ? 3U : 2U)
        || !json->isMember("categoria") || !(*json)["categoria"].isString()
        || !json->isMember("grupo_muscular") || !(*json)["grupo_muscular"].isString()
        || (json->isMember("descricao") && !(*json)["descricao"].isNull() && !(*json)["descricao"].isString()))
        return std::nullopt;
    services::DadosRestricaoAluno dados;
    dados.categoria = (*json)["categoria"].asString();
    dados.grupoMuscular = (*json)["grupo_muscular"].asString();
    if (json->isMember("descricao") && !(*json)["descricao"].isNull())
        dados.descricao = (*json)["descricao"].asString();
    return dados;
}

template <typename Value>
std::function<void(const std::vector<Value> &)> respondList(HttpCallback callback)
{
    return [callback](const std::vector<Value> &values)
    {
        Json::Value json(Json::arrayValue);
        for (const auto &value : values) json.append(toJson(value));
        callback(drogon::HttpResponse::newHttpJsonResponse(json));
    };
}

services::RestricaoAlunoService::FindCallback respond(HttpCallback callback,
    drogon::HttpStatusCode status = drogon::k200OK)
{
    return [callback, status](const models::RestricaoAluno &restricao)
    {
        auto response = drogon::HttpResponse::newHttpJsonResponse(toJson(restricao));
        response->setStatusCode(status);
        callback(response);
    };
}
}

void RestricaoAlunoController::criar(const drogon::HttpRequestPtr &req, HttpCallback &&callback,
    const std::string &textAluno)
{
    callback = noStore(std::move(callback));
    if (!security::AuthorizationGuard::require(req, security::Operation::RestricoesManage, callback)) return;
    const auto aluno = positiveId(textAluno);
    const auto dados = readDados(req);
    if (!aluno || !dados)
    { callback(message(drogon::k400BadRequest, "Informe aluno e somente os campos editaveis da restricao em JSON, sem query.")); return; }
    service().criar(security::AuthorizationGuard::context(req), *aluno, *dados,
        respond(callback, drogon::k201Created), onError(callback));
}

void RestricaoAlunoController::listar(const drogon::HttpRequestPtr &req, HttpCallback &&callback,
    const std::string &textAluno)
{
    callback = noStore(std::move(callback));
    if (!security::AuthorizationGuard::require(req, security::Operation::RestricoesRead, callback)) return;
    const auto aluno = positiveId(textAluno);
    if (!aluno || !req->query().empty() || !req->body().empty())
    { callback(message(drogon::k400BadRequest, "Informe aluno positivo, sem query ou body.")); return; }
    service().listar(security::AuthorizationGuard::context(req), *aluno,
        respondList<models::RestricaoAluno>(callback),
        respondList<repositories::RestricaoParaInstrutor>(callback), onError(callback));
}

void RestricaoAlunoController::atualizar(const drogon::HttpRequestPtr &req, HttpCallback &&callback,
    const std::string &textAluno, const std::string &textId)
{
    callback = noStore(std::move(callback));
    if (!security::AuthorizationGuard::require(req, security::Operation::RestricoesManage, callback)) return;
    const auto aluno = positiveId(textAluno), id = positiveId(textId);
    const auto dados = readDados(req);
    if (!aluno || !id || !dados)
    { callback(message(drogon::k400BadRequest, "Informe ids e campos editaveis validos em JSON, sem query.")); return; }
    service().atualizar(security::AuthorizationGuard::context(req), *aluno, *id, *dados,
        respond(callback), onError(callback));
}

void RestricaoAlunoController::atualizarStatus(const drogon::HttpRequestPtr &req, HttpCallback &&callback,
    const std::string &textAluno, const std::string &textId)
{
    callback = noStore(std::move(callback));
    if (!security::AuthorizationGuard::require(req, security::Operation::RestricoesManage, callback)) return;
    const auto aluno = positiveId(textAluno), id = positiveId(textId);
    const auto json = strictJson(req);
    if (!aluno || !id || !req->query().empty() || !json || !json->isObject() || json->size() != 1
        || !json->isMember("ativo") || !(*json)["ativo"].isBool())
    { callback(message(drogon::k400BadRequest, "Informe ids positivos e somente ativo boolean em JSON, sem query.")); return; }
    service().atualizarStatus(security::AuthorizationGuard::context(req), *aluno, *id, (*json)["ativo"].asBool(),
        respond(callback), onError(callback));
}
}
