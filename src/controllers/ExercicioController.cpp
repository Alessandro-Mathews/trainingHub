#include "traininghub/controllers/ExercicioController.h"
#include "traininghub/services/ExercicioService.h"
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

services::ExercicioService service()
{
    return services::ExercicioService{repositories::ExercicioRepository{drogon::app().getDbClient("default")}};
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

services::ExercicioService::ErrorCallback onError(HttpCallback callback)
{
    return [callback](services::ExercicioError error)
    {
        using services::ExercicioError;
        switch (error)
        {
        case ExercicioError::InvalidInput:
            callback(message(drogon::k400BadRequest, "Informe nome nao vazio e grupo muscular canonico.")); break;
        case ExercicioError::Unauthorized:
            callback(security::AuthorizationGuard::error(drogon::k401Unauthorized)); break;
        case ExercicioError::Forbidden:
            callback(security::AuthorizationGuard::error(drogon::k403Forbidden)); break;
        case ExercicioError::NotFound:
            callback(message(drogon::k404NotFound, "Exercicio nao encontrado na academia.")); break;
        case ExercicioError::DuplicateName:
            callback(message(drogon::k409Conflict, "Nome de exercicio ja cadastrado nesta academia.")); break;
        case ExercicioError::RelationshipConflict:
            callback(message(drogon::k409Conflict, "Academia indisponivel para associacao.")); break;
        case ExercicioError::Internal:
            callback(message(drogon::k500InternalServerError, "Erro interno ao acessar exercicios.")); break;
        }
    };
}

Json::Value toJson(const models::Exercicio &exercicio)
{
    Json::Value json;
    json["id"] = Json::Int64(exercicio.id);
    json["academia_id"] = Json::Int64(exercicio.academiaId);
    json["nome"] = exercicio.nome;
    json["descricao"] = exercicio.descricao ? Json::Value(*exercicio.descricao) : Json::Value(Json::nullValue);
    json["grupo_muscular"] = exercicio.grupoMuscular;
    json["ativo"] = exercicio.ativo;
    json["criado_em"] = exercicio.criadoEm;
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

std::optional<services::DadosExercicio> readDados(const drogon::HttpRequestPtr &req)
{
    const auto json = strictJson(req);
    if (!req->query().empty() || !json || !json->isObject()
        || json->size() != (json->isMember("descricao") ? 3U : 2U)
        || !json->isMember("nome") || !(*json)["nome"].isString()
        || !json->isMember("grupo_muscular") || !(*json)["grupo_muscular"].isString()
        || (json->isMember("descricao") && !(*json)["descricao"].isNull() && !(*json)["descricao"].isString()))
        return std::nullopt;
    services::DadosExercicio dados;
    dados.nome = (*json)["nome"].asString();
    if (json->isMember("descricao") && !(*json)["descricao"].isNull())
        dados.descricao = (*json)["descricao"].asString();
    dados.grupoMuscular = (*json)["grupo_muscular"].asString();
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

void ExercicioController::criar(const drogon::HttpRequestPtr &req, HttpCallback &&callback)
{
    callback = noStore(std::move(callback));
    if (!security::AuthorizationGuard::require(req, security::Operation::ExerciciosManage, callback)) return;
    const auto dados = readDados(req);
    if (!dados) { callback(message(drogon::k400BadRequest, "Informe somente os campos editaveis do exercicio em JSON, sem query.")); return; }
    service().criar(security::AuthorizationGuard::context(req), *dados,
        [callback](const models::Exercicio &exercicio)
        {
            auto response = drogon::HttpResponse::newHttpJsonResponse(toJson(exercicio));
            response->setStatusCode(drogon::k201Created);
            callback(response);
        }, onError(callback));
}

void ExercicioController::listar(const drogon::HttpRequestPtr &req, HttpCallback &&callback)
{
    callback = noStore(std::move(callback));
    if (!security::AuthorizationGuard::require(req, security::Operation::ExerciciosRead, callback)) return;
    if (!readContract(req, callback)) return;
    service().listarPorAcademia(security::AuthorizationGuard::context(req),
        [callback](const std::vector<models::Exercicio> &exercicios)
        {
            Json::Value json(Json::arrayValue);
            for (const auto &exercicio : exercicios) json.append(toJson(exercicio));
            callback(drogon::HttpResponse::newHttpJsonResponse(json));
        }, onError(callback));
}

void ExercicioController::buscarPorId(const drogon::HttpRequestPtr &req, HttpCallback &&callback,
    const std::string &textId)
{
    callback = noStore(std::move(callback));
    if (!security::AuthorizationGuard::require(req, security::Operation::ExerciciosRead, callback)) return;
    if (!readContract(req, callback)) return;
    const auto id = positiveId(textId);
    if (!id) { callback(message(drogon::k400BadRequest, "Informe id positivo de 64 bits.")); return; }
    service().buscarPorId(security::AuthorizationGuard::context(req), *id,
        [callback](const models::Exercicio &exercicio) { callback(drogon::HttpResponse::newHttpJsonResponse(toJson(exercicio))); }, onError(callback));
}

void ExercicioController::atualizar(const drogon::HttpRequestPtr &req, HttpCallback &&callback,
    const std::string &textId)
{
    callback = noStore(std::move(callback));
    if (!security::AuthorizationGuard::require(req, security::Operation::ExerciciosManage, callback)) return;
    const auto id = positiveId(textId);
    const auto dados = readDados(req);
    if (!id || !dados) { callback(message(drogon::k400BadRequest, "Informe id e campos editaveis validos em JSON, sem query.")); return; }
    service().atualizar(security::AuthorizationGuard::context(req), *id, *dados,
        [callback](const models::Exercicio &exercicio) { callback(drogon::HttpResponse::newHttpJsonResponse(toJson(exercicio))); }, onError(callback));
}

void ExercicioController::atualizarStatus(const drogon::HttpRequestPtr &req, HttpCallback &&callback,
    const std::string &textId)
{
    callback = noStore(std::move(callback));
    if (!security::AuthorizationGuard::require(req, security::Operation::ExerciciosManage, callback)) return;
    const auto id = positiveId(textId);
    const auto json = strictJson(req);
    if (!id || !req->query().empty() || !json || !json->isObject() || json->size() != 1
        || !json->isMember("ativo") || !(*json)["ativo"].isBool())
    { callback(message(drogon::k400BadRequest, "Informe id positivo e somente ativo boolean em JSON, sem query.")); return; }
    service().atualizarStatus(security::AuthorizationGuard::context(req), *id, (*json)["ativo"].asBool(),
        [callback](const models::Exercicio &exercicio) { callback(drogon::HttpResponse::newHttpJsonResponse(toJson(exercicio))); }, onError(callback));
}
}
