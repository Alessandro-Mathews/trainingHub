#include "traininghub/controllers/AlunoTreinoController.h"
#include "traininghub/services/AlunoTreinoService.h"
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

services::AlunoTreinoService service()
{
    const auto db = drogon::app().getDbClient("default");
    return services::AlunoTreinoService{repositories::AlunoTreinoRepository{db}, repositories::TreinoRepository{db}};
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

services::AlunoTreinoService::ErrorCallback onError(HttpCallback callback)
{
    return [callback](services::AlunoTreinoError error)
    {
        using services::AlunoTreinoError;
        switch (error)
        {
        case AlunoTreinoError::InvalidInput:
            callback(message(drogon::k400BadRequest, "Informe identificadores inteiros positivos de 64 bits.")); break;
        case AlunoTreinoError::Unauthorized:
            callback(security::AuthorizationGuard::error(drogon::k401Unauthorized)); break;
        case AlunoTreinoError::Forbidden:
            callback(security::AuthorizationGuard::error(drogon::k403Forbidden)); break;
        case AlunoTreinoError::NotFound:
            callback(message(drogon::k404NotFound, "Aluno ou treino nao encontrado na academia.")); break;
        case AlunoTreinoError::IneligibleAluno:
            callback(message(drogon::k400BadRequest, "Aluno deve possuir Usuario e Perfil Aluno ativos.")); break;
        case AlunoTreinoError::InactiveTreino:
            callback(message(drogon::k400BadRequest, "Treino deve estar ativo para nova atribuicao ou troca.")); break;
        case AlunoTreinoError::Conflict:
            callback(message(drogon::k409Conflict, "Relacionamento indisponivel ou alterado durante a escrita.")); break;
        case AlunoTreinoError::Internal:
            callback(message(drogon::k500InternalServerError, "Erro interno ao acessar treino do aluno.")); break;
        }
    };
}

Json::Value toJson(const repositories::ConsultaAlunoTreino &value)
{
    Json::Value json;
    json["treino"] = Json::Value(Json::nullValue);
    if (!value.treino) return json;
    const auto &current = *value.treino;
    const auto &treino = current.treino;
    Json::Value workout;
    workout["id"] = Json::Int64(treino.id);
    workout["nome"] = treino.nome;
    workout["descricao"] = treino.descricao ? Json::Value(*treino.descricao) : Json::Value(Json::nullValue);
    workout["ativo"] = treino.ativo;
    workout["atribuido_em"] = current.atribuicao.atribuidoEm;
    workout["exercicios"] = Json::Value(Json::arrayValue);
    for (const auto &execution : current.exercicios)
    {
        const auto &item = execution.item;
        const auto &exercise = execution.exercicio;
        Json::Value entry;
        entry["id"] = Json::Int64(item.id);
        entry["exercicio_id"] = Json::Int64(item.exercicioId);
        entry["nome"] = exercise.nome;
        entry["descricao"] = exercise.descricao ? Json::Value(*exercise.descricao) : Json::Value(Json::nullValue);
        entry["grupo_muscular"] = exercise.grupoMuscular;
        entry["ativo"] = exercise.ativo;
        entry["series"] = Json::Int64(item.series);
        entry["repeticoes"] = Json::Int64(item.repeticoes);
        entry["descanso_segundos"] = item.descansoSegundos
            ? Json::Value(Json::Int64(*item.descansoSegundos)) : Json::Value(Json::nullValue);
        entry["ordem"] = Json::Int64(item.ordem);
        workout["exercicios"].append(entry);
    }
    json["treino"] = workout;
    return json;
}

std::optional<std::int64_t> positiveId(const std::string &text)
{
    std::int64_t id{};
    const auto [end, error] = std::from_chars(text.data(), text.data() + text.size(), id);
    if (error != std::errc{} || end != text.data() + text.size() || id <= 0) return std::nullopt;
    return id;
}

std::optional<std::int64_t> readTreino(const drogon::HttpRequestPtr &req)
{
    if (!req->query().empty() || req->contentType() != drogon::CT_APPLICATION_JSON || req->body().empty()) return std::nullopt;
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
    if (!json.isObject() || json.size() != 1 || !json.isMember("treino_id")) return std::nullopt;
    const auto &id = json["treino_id"];
    if ((id.type() != Json::intValue && id.type() != Json::uintValue) || !id.isInt64() || id.asInt64() <= 0) return std::nullopt;
    return id.asInt64();
}

bool emptyContract(const drogon::HttpRequestPtr &req)
{
    return req->query().empty() && req->body().empty();
}

services::AlunoTreinoService::FindCallback respond(HttpCallback callback)
{
    return [callback](const repositories::ConsultaAlunoTreino &value)
    { callback(drogon::HttpResponse::newHttpJsonResponse(toJson(value))); };
}
}

void AlunoTreinoController::atribuir(const drogon::HttpRequestPtr &req, HttpCallback &&callback,
    const std::string &textAluno)
{
    callback = noStore(std::move(callback));
    if (!security::AuthorizationGuard::require(req, security::Operation::AlunosTreinoManage, callback)) return;
    const auto aluno = positiveId(textAluno), treino = readTreino(req);
    if (!aluno || !treino)
    { callback(message(drogon::k400BadRequest, "Informe aluno e somente treino_id inteiro positivo em JSON, sem query.")); return; }
    service().atribuir(security::AuthorizationGuard::context(req), *aluno, *treino, respond(callback), onError(callback));
}

void AlunoTreinoController::buscarPorAluno(const drogon::HttpRequestPtr &req, HttpCallback &&callback,
    const std::string &textAluno)
{
    callback = noStore(std::move(callback));
    if (!security::AuthorizationGuard::require(req, security::Operation::AlunosTreinoRead, callback)) return;
    const auto aluno = positiveId(textAluno);
    if (!aluno || !emptyContract(req))
    { callback(message(drogon::k400BadRequest, "Informe aluno positivo, sem query ou body.")); return; }
    service().buscarPorAluno(security::AuthorizationGuard::context(req), *aluno, respond(callback), onError(callback));
}

void AlunoTreinoController::buscarProprio(const drogon::HttpRequestPtr &req, HttpCallback &&callback)
{
    callback = noStore(std::move(callback));
    if (!security::AuthorizationGuard::require(req, security::Operation::TreinosSelfRead, callback)) return;
    if (!emptyContract(req))
    { callback(message(drogon::k400BadRequest, "Consulta propria nao aceita query ou body.")); return; }
    service().buscarProprio(security::AuthorizationGuard::context(req), respond(callback), onError(callback));
}
}
