#include "traininghub/controllers/TreinoController.h"
#include "traininghub/services/TreinoService.h"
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

services::TreinoService service()
{
    return services::TreinoService{repositories::TreinoRepository{drogon::app().getDbClient("default")}};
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

services::TreinoService::ErrorCallback onError(HttpCallback callback)
{
    return [callback](services::TreinoError error)
    {
        using services::TreinoError;
        switch (error)
        {
        case TreinoError::InvalidInput:
            callback(message(drogon::k400BadRequest, "Informe nome nao vazio e responsavel valido.")); break;
        case TreinoError::Unauthorized:
            callback(security::AuthorizationGuard::error(drogon::k401Unauthorized)); break;
        case TreinoError::Forbidden:
            callback(security::AuthorizationGuard::error(drogon::k403Forbidden)); break;
        case TreinoError::NotFound:
            callback(message(drogon::k404NotFound, "Treino nao encontrado na academia.")); break;
        case TreinoError::InstrutorNotFound:
            callback(message(drogon::k404NotFound, "Instrutor nao encontrado na academia.")); break;
        case TreinoError::IneligibleInstrutor:
            callback(message(drogon::k400BadRequest, "Responsavel deve possuir Usuario e Perfil Instrutor ativos.")); break;
        case TreinoError::RelationshipConflict:
            callback(message(drogon::k409Conflict, "Relacionamento indisponivel ou alterado durante a escrita.")); break;
        case TreinoError::Internal:
            callback(message(drogon::k500InternalServerError, "Erro interno ao acessar treinos.")); break;
        }
    };
}

Json::Value toJson(const models::Treino &treino)
{
    Json::Value json;
    json["id"] = Json::Int64(treino.id);
    json["academia_id"] = Json::Int64(treino.academiaId);
    json["nome"] = treino.nome;
    json["descricao"] = treino.descricao ? Json::Value(*treino.descricao) : Json::Value(Json::nullValue);
    json["responsavel_instrutor_id"] = treino.responsavelInstrutorId
        ? Json::Value(Json::Int64(*treino.responsavelInstrutorId)) : Json::Value(Json::nullValue);
    json["ativo"] = treino.ativo;
    json["criado_em"] = treino.criadoEm;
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

std::optional<services::DadosTreino> readDados(const drogon::HttpRequestPtr &req)
{
    const auto json = strictJson(req);
    if (!req->query().empty() || !json || !json->isObject()
        || json->size() != 1U + (json->isMember("descricao") ? 1U : 0U)
            + (json->isMember("responsavel_instrutor_id") ? 1U : 0U)
        || !json->isMember("nome") || !(*json)["nome"].isString()
        || (json->isMember("descricao") && !(*json)["descricao"].isNull() && !(*json)["descricao"].isString()))
        return std::nullopt;
    services::DadosTreino dados;
    dados.nome = (*json)["nome"].asString();
    if (json->isMember("descricao") && !(*json)["descricao"].isNull())
        dados.descricao = (*json)["descricao"].asString();
    if (json->isMember("responsavel_instrutor_id") && !(*json)["responsavel_instrutor_id"].isNull())
    {
        const auto &id = (*json)["responsavel_instrutor_id"];
        if ((id.type() != Json::intValue && id.type() != Json::uintValue) || !id.isInt64() || id.asInt64() <= 0)
            return std::nullopt;
        dados.responsavelInstrutorId = id.asInt64();
    }
    return dados;
}

bool readContract(const drogon::HttpRequestPtr &req, const HttpCallback &callback)
{
    if (!req->query().empty() || !req->body().empty())
    {
        callback(message(drogon::k400BadRequest, "Consulta nao aceita query ou body."));
        return false;
    }
    return true;
}
}

void TreinoController::criar(const drogon::HttpRequestPtr &req, HttpCallback &&callback)
{
    callback = noStore(std::move(callback));
    if (!security::AuthorizationGuard::require(req, security::Operation::TreinosManage, callback)) return;
    const auto dados = readDados(req);
    if (!dados) { callback(message(drogon::k400BadRequest, "Informe somente os campos editaveis do treino em JSON, sem query.")); return; }
    service().criar(security::AuthorizationGuard::context(req), *dados,
        [callback](const models::Treino &treino)
        {
            auto response = drogon::HttpResponse::newHttpJsonResponse(toJson(treino));
            response->setStatusCode(drogon::k201Created);
            callback(response);
        }, onError(callback));
}

void TreinoController::listar(const drogon::HttpRequestPtr &req, HttpCallback &&callback)
{
    callback = noStore(std::move(callback));
    if (!security::AuthorizationGuard::require(req, security::Operation::TreinosRead, callback)) return;
    if (!readContract(req, callback)) return;
    service().listarPorAcademia(security::AuthorizationGuard::context(req),
        [callback](const std::vector<models::Treino> &treinos)
        {
            Json::Value json(Json::arrayValue);
            for (const auto &treino : treinos) json.append(toJson(treino));
            callback(drogon::HttpResponse::newHttpJsonResponse(json));
        }, onError(callback));
}

void TreinoController::buscarPorId(const drogon::HttpRequestPtr &req, HttpCallback &&callback,
    const std::string &textId)
{
    callback = noStore(std::move(callback));
    if (!security::AuthorizationGuard::require(req, security::Operation::TreinosRead, callback)) return;
    if (!readContract(req, callback)) return;
    const auto id = positiveId(textId);
    if (!id) { callback(message(drogon::k400BadRequest, "Informe id positivo de 64 bits.")); return; }
    service().buscarPorId(security::AuthorizationGuard::context(req), *id,
        [callback](const models::Treino &treino) { callback(drogon::HttpResponse::newHttpJsonResponse(toJson(treino))); }, onError(callback));
}

void TreinoController::atualizar(const drogon::HttpRequestPtr &req, HttpCallback &&callback,
    const std::string &textId)
{
    callback = noStore(std::move(callback));
    if (!security::AuthorizationGuard::require(req, security::Operation::TreinosManage, callback)) return;
    const auto id = positiveId(textId);
    const auto dados = readDados(req);
    if (!id || !dados) { callback(message(drogon::k400BadRequest, "Informe id e campos editaveis validos em JSON, sem query.")); return; }
    service().atualizar(security::AuthorizationGuard::context(req), *id, *dados,
        [callback](const models::Treino &treino) { callback(drogon::HttpResponse::newHttpJsonResponse(toJson(treino))); }, onError(callback));
}

void TreinoController::atualizarStatus(const drogon::HttpRequestPtr &req, HttpCallback &&callback,
    const std::string &textId)
{
    callback = noStore(std::move(callback));
    if (!security::AuthorizationGuard::require(req, security::Operation::TreinosManage, callback)) return;
    const auto id = positiveId(textId);
    const auto json = strictJson(req);
    if (!id || !req->query().empty() || !json || !json->isObject() || json->size() != 1
        || !json->isMember("ativo") || !(*json)["ativo"].isBool())
    { callback(message(drogon::k400BadRequest, "Informe id positivo e somente ativo boolean em JSON, sem query.")); return; }
    service().atualizarStatus(security::AuthorizationGuard::context(req), *id, (*json)["ativo"].asBool(),
        [callback](const models::Treino &treino) { callback(drogon::HttpResponse::newHttpJsonResponse(toJson(treino))); }, onError(callback));
}
}
