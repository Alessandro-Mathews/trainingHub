#include "traininghub/controllers/TreinoExercicioController.h"
#include "traininghub/services/TreinoExercicioService.h"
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

services::TreinoExercicioService service()
{
    const auto db = drogon::app().getDbClient("default");
    return services::TreinoExercicioService{repositories::TreinoExercicioRepository{db},
        repositories::TreinoRepository{db}, repositories::ExercicioRepository{db}};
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

services::TreinoExercicioService::ErrorCallback onError(HttpCallback callback)
{
    return [callback](services::TreinoExercicioError error)
    {
        using services::TreinoExercicioError;
        switch (error)
        {
        case TreinoExercicioError::InvalidInput:
            callback(message(drogon::k400BadRequest, "Informe referencias e quantidades inteiras validas.")); break;
        case TreinoExercicioError::Unauthorized:
            callback(security::AuthorizationGuard::error(drogon::k401Unauthorized)); break;
        case TreinoExercicioError::Forbidden:
            callback(security::AuthorizationGuard::error(drogon::k403Forbidden)); break;
        case TreinoExercicioError::NotFound:
            callback(message(drogon::k404NotFound, "Treino, item ou exercicio nao encontrado na academia.")); break;
        case TreinoExercicioError::InactiveExercicio:
            callback(message(drogon::k400BadRequest, "Exercicio deve estar ativo para nova associacao ou troca.")); break;
        case TreinoExercicioError::Conflict:
            callback(message(drogon::k409Conflict, "Ordem, exercicio ou relacionamento indisponivel durante a escrita.")); break;
        case TreinoExercicioError::Internal:
            callback(message(drogon::k500InternalServerError, "Erro interno ao acessar composicao do treino.")); break;
        }
    };
}

Json::Value toJson(const models::TreinoExercicio &value)
{
    Json::Value json;
    json["id"] = Json::Int64(value.id);
    json["treino_id"] = Json::Int64(value.treinoId);
    json["exercicio_id"] = Json::Int64(value.exercicioId);
    json["series"] = Json::Int64(value.series);
    json["repeticoes"] = Json::Int64(value.repeticoes);
    json["descanso_segundos"] = value.descansoSegundos
        ? Json::Value(Json::Int64(*value.descansoSegundos)) : Json::Value(Json::nullValue);
    json["ordem"] = Json::Int64(value.ordem);
    json["criado_em"] = value.criadoEm;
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
    catch (const Json::Exception &) { return std::nullopt; }
    return json;
}

bool integer(const Json::Value &value, std::int64_t minimum)
{
    return (value.type() == Json::intValue || value.type() == Json::uintValue)
        && value.isInt64() && value.asInt64() >= minimum;
}

std::optional<services::DadosTreinoExercicio> readDados(const drogon::HttpRequestPtr &req)
{
    const auto json = strictJson(req);
    if (!req->query().empty() || !json || !json->isObject()
        || json->size() != (json->isMember("descanso_segundos") ? 5U : 4U)) return std::nullopt;
    for (const auto *key : {"exercicio_id", "series", "repeticoes", "ordem"})
        if (!json->isMember(key) || !integer((*json)[key], 1)) return std::nullopt;
    services::DadosTreinoExercicio dados;
    dados.exercicioId = (*json)["exercicio_id"].asInt64();
    dados.series = (*json)["series"].asInt64();
    dados.repeticoes = (*json)["repeticoes"].asInt64();
    dados.ordem = (*json)["ordem"].asInt64();
    if (json->isMember("descanso_segundos") && !(*json)["descanso_segundos"].isNull())
    {
        if (!integer((*json)["descanso_segundos"], 0)) return std::nullopt;
        dados.descansoSegundos = (*json)["descanso_segundos"].asInt64();
    }
    return dados;
}

bool emptyContract(const drogon::HttpRequestPtr &req)
{
    return req->query().empty() && req->body().empty();
}
}

void TreinoExercicioController::criar(const drogon::HttpRequestPtr &req, HttpCallback &&callback,
    const std::string &textTreino)
{
    callback = noStore(std::move(callback));
    if (!security::AuthorizationGuard::require(req, security::Operation::TreinosManage, callback)) return;
    const auto treino = positiveId(textTreino);
    const auto dados = readDados(req);
    if (!treino || !dados)
    { callback(message(drogon::k400BadRequest, "Informe id e campos editaveis validos em JSON, sem query.")); return; }
    service().criar(security::AuthorizationGuard::context(req), *treino, *dados,
        [callback](const models::TreinoExercicio &value)
        {
            auto response = drogon::HttpResponse::newHttpJsonResponse(toJson(value));
            response->setStatusCode(drogon::k201Created);
            callback(response);
        }, onError(callback));
}

void TreinoExercicioController::listar(const drogon::HttpRequestPtr &req, HttpCallback &&callback,
    const std::string &textTreino)
{
    callback = noStore(std::move(callback));
    if (!security::AuthorizationGuard::require(req, security::Operation::TreinosRead, callback)) return;
    const auto treino = positiveId(textTreino);
    if (!treino || !emptyContract(req))
    { callback(message(drogon::k400BadRequest, "Informe id positivo, sem query ou body.")); return; }
    service().listarPorTreino(security::AuthorizationGuard::context(req), *treino,
        [callback](const std::vector<models::TreinoExercicio> &values)
        {
            Json::Value json(Json::arrayValue);
            for (const auto &value : values) json.append(toJson(value));
            callback(drogon::HttpResponse::newHttpJsonResponse(json));
        }, onError(callback));
}

void TreinoExercicioController::atualizar(const drogon::HttpRequestPtr &req, HttpCallback &&callback,
    const std::string &textTreino, const std::string &textItem)
{
    callback = noStore(std::move(callback));
    if (!security::AuthorizationGuard::require(req, security::Operation::TreinosManage, callback)) return;
    const auto treino = positiveId(textTreino), item = positiveId(textItem);
    const auto dados = readDados(req);
    if (!treino || !item || !dados)
    { callback(message(drogon::k400BadRequest, "Informe ids e campos editaveis validos em JSON, sem query.")); return; }
    service().atualizar(security::AuthorizationGuard::context(req), *treino, *item, *dados,
        [callback](const models::TreinoExercicio &value) { callback(drogon::HttpResponse::newHttpJsonResponse(toJson(value))); }, onError(callback));
}

void TreinoExercicioController::remover(const drogon::HttpRequestPtr &req, HttpCallback &&callback,
    const std::string &textTreino, const std::string &textItem)
{
    callback = noStore(std::move(callback));
    if (!security::AuthorizationGuard::require(req, security::Operation::TreinosManage, callback)) return;
    const auto treino = positiveId(textTreino), item = positiveId(textItem);
    if (!treino || !item || !emptyContract(req))
    { callback(message(drogon::k400BadRequest, "Informe ids positivos, sem query ou body.")); return; }
    service().remover(security::AuthorizationGuard::context(req), *treino, *item,
        [callback]
        {
            auto response = drogon::HttpResponse::newHttpResponse();
            response->setStatusCode(drogon::k204NoContent);
            callback(response);
        }, onError(callback));
}
}
