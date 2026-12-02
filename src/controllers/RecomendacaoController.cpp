#include "traininghub/controllers/RecomendacaoController.h"
#include "traininghub/services/RecomendacaoService.h"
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

// Fixed text: an empty restriction list means "no incompatibility registered", never "safe".
constexpr const char *AVISO = "Recomendacao sujeita a revisao do Instrutor. A ausencia de restricoes cadastradas "
    "nao significa que os exercicios sejam seguros para o Aluno.";

services::RecomendacaoService service()
{
    const auto db = drogon::app().getDbClient("default");
    return services::RecomendacaoService{repositories::RecomendacaoRepository{db}, repositories::TreinoRepository{db}};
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

services::RecomendacaoService::ErrorCallback onError(HttpCallback callback)
{
    return [callback](services::RecomendacaoError error)
    {
        using services::RecomendacaoError;
        switch (error)
        {
        case RecomendacaoError::InvalidInput:
            callback(message(drogon::k400BadRequest, "Informe dias_por_semana de 1 a 6, exercicios_por_dia de 1 a 10 "
                "e grupos_alvo canonicos sem repeticao.")); break;
        case RecomendacaoError::Unauthorized:
            callback(security::AuthorizationGuard::error(drogon::k401Unauthorized)); break;
        case RecomendacaoError::Forbidden:
            callback(security::AuthorizationGuard::error(drogon::k403Forbidden)); break;
        case RecomendacaoError::NotFound:
            callback(message(drogon::k404NotFound, "Aluno nao encontrado na academia.")); break;
        case RecomendacaoError::IneligibleAluno:
            callback(message(drogon::k400BadRequest, "Aluno deve possuir Usuario e Perfil Aluno ativos.")); break;
        case RecomendacaoError::Internal:
            callback(message(drogon::k500InternalServerError, "Erro interno ao gerar recomendacao de treino.")); break;
        }
    };
}

Json::Value strings(const std::vector<std::string> &values)
{
    Json::Value json(Json::arrayValue);
    for (const auto &value : values) json.append(value);
    return json;
}

const char *motivo(optimization::Motivo value)
{
    switch (value)
    {
    case optimization::Motivo::SemExerciciosCompativeis: return "SEM_EXERCICIOS_COMPATIVEIS";
    case optimization::Motivo::GruposInsuficientes: return "GRUPOS_INSUFICIENTES";
    case optimization::Motivo::Nenhum: break;
    }
    return nullptr;
}

Json::Value toJson(const services::RecomendacaoGerada &value)
{
    const auto &resultado = value.resultado;
    Json::Value json;
    json["aluno_id"] = Json::Int64(value.alunoId);
    Json::Value parametros;
    parametros["dias_por_semana"] = value.diasPorSemana;
    parametros["exercicios_por_dia"] = value.exerciciosPorDia;
    parametros["grupos_alvo"] = strings(value.gruposAlvo);
    json["parametros"] = parametros;
    json["grupos_restritos"] = strings(resultado.gruposRestritos);
    json["exercicios_incompativeis"] = Json::Int64(resultado.exerciciosIncompativeis);
    json["combinacoes_avaliadas"] = Json::Int64(resultado.combinacoesAvaliadas);
    json["aviso"] = AVISO;
    const auto *reason = motivo(resultado.motivo);
    json["motivo"] = reason ? Json::Value(reason) : Json::Value(Json::nullValue);
    json["recomendacao"] = Json::Value(Json::nullValue);
    if (!resultado.recomendacao) return json;
    const auto &recomendacao = *resultado.recomendacao;
    Json::Value body;
    body["pontuacao"] = recomendacao.pontuacao;
    Json::Value criterios;
    criterios["cobertura"] = recomendacao.criterios.cobertura;
    criterios["preenchimento"] = recomendacao.criterios.preenchimento;
    criterios["equilibrio"] = recomendacao.criterios.equilibrio;
    criterios["sinergia"] = recomendacao.criterios.sinergia;
    criterios["recuperacao"] = recomendacao.criterios.recuperacao;
    body["criterios"] = criterios;
    body["dias"] = Json::Value(Json::arrayValue);
    for (const auto &dia : recomendacao.dias)
    {
        Json::Value day;
        day["dia"] = dia.dia;
        day["grupos"] = strings(dia.grupos);
        day["exercicios"] = Json::Value(Json::arrayValue);
        for (const auto &item : dia.exercicios)
        {
            Json::Value entry;
            entry["exercicio_id"] = Json::Int64(item.exercicioId);
            entry["nome"] = item.nome;
            entry["grupo_muscular"] = item.grupoMuscular;
            entry["series"] = item.series;
            entry["repeticoes"] = item.repeticoes;
            entry["descanso_segundos"] = item.descansoSegundos;
            entry["ordem"] = Json::Int64(item.ordem);
            day["exercicios"].append(entry);
        }
        body["dias"].append(day);
    }
    json["recomendacao"] = body;
    return json;
}

std::optional<std::int64_t> positiveId(const std::string &text)
{
    std::int64_t id{};
    const auto [end, error] = std::from_chars(text.data(), text.data() + text.size(), id);
    if (error != std::errc{} || end != text.data() + text.size() || id <= 0) return std::nullopt;
    return id;
}

bool integer(const Json::Value &value)
{
    return (value.type() == Json::intValue || value.type() == Json::uintValue) && value.isInt64();
}

// Strict contract: exact JSON content type, no query, object root, no duplicate or unknown keys.
std::optional<services::ParametrosRecomendacao> readParametros(const drogon::HttpRequestPtr &req)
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
    if (!json.isObject() || json.size() != (json.isMember("grupos_alvo") ? 3U : 2U)) return std::nullopt;
    if (!json.isMember("dias_por_semana") || !json.isMember("exercicios_por_dia")
        || !integer(json["dias_por_semana"]) || !integer(json["exercicios_por_dia"])) return std::nullopt;
    services::ParametrosRecomendacao parametros;
    parametros.diasPorSemana = json["dias_por_semana"].asInt64();
    parametros.exerciciosPorDia = json["exercicios_por_dia"].asInt64();
    if (json.isMember("grupos_alvo"))
    {
        const auto &grupos = json["grupos_alvo"];
        if (!grupos.isArray()) return std::nullopt;
        parametros.gruposAlvo.emplace();
        for (const auto &grupo : grupos)
        {
            if (!grupo.isString()) return std::nullopt;
            parametros.gruposAlvo->push_back(grupo.asString());
        }
    }
    return parametros;
}
}

void RecomendacaoController::gerar(const drogon::HttpRequestPtr &req, HttpCallback &&callback,
    const std::string &textAluno)
{
    callback = noStore(std::move(callback));
    if (!security::AuthorizationGuard::require(req, security::Operation::RecomendacoesGerar, callback)) return;
    const auto aluno = positiveId(textAluno);
    const auto parametros = readParametros(req);
    if (!aluno || !parametros)
    {
        callback(message(drogon::k400BadRequest, "Informe aluno positivo e somente dias_por_semana, exercicios_por_dia "
            "e grupos_alvo opcional em JSON, sem query."));
        return;
    }
    service().gerar(security::AuthorizationGuard::context(req), *aluno, *parametros,
        [callback](const services::RecomendacaoGerada &value)
        { callback(drogon::HttpResponse::newHttpJsonResponse(toJson(value))); },
        onError(callback));
}
}
