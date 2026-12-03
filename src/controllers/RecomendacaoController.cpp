#include "traininghub/controllers/RecomendacaoController.h"
#include "traininghub/services/RecomendacaoService.h"
#include "traininghub/security/AuthorizationGuard.h"

#include <drogon/drogon.h>
#include <charconv>
#include <memory>
#include <string_view>
#include <utility>

namespace traininghub::controllers
{
namespace
{
using HttpCallback = std::function<void(const drogon::HttpResponsePtr &)>;

// Fixed text: an empty restriction list means "no incompatibility registered", never "safe".
constexpr const char *AVISO = "Recomendacao sujeita a revisao do Instrutor. A ausencia de restricoes cadastradas "
    "nao significa que os exercicios sejam seguros para o Aluno.";
constexpr const char *PARAMETROS_INVALIDOS = "Informe dias_por_semana de 1 a 6, exercicios_por_dia de 1 a 10 "
    "e grupos_alvo canonicos sem repeticao.";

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

services::RecomendacaoService::ErrorCallback onError(HttpCallback callback,
    std::string invalid = PARAMETROS_INVALIDOS)
{
    return [callback, invalid](services::RecomendacaoError error)
    {
        using services::RecomendacaoError;
        switch (error)
        {
        case RecomendacaoError::InvalidInput:
            callback(message(drogon::k400BadRequest, invalid)); break;
        case RecomendacaoError::Unauthorized:
            callback(security::AuthorizationGuard::error(drogon::k401Unauthorized)); break;
        case RecomendacaoError::Forbidden:
            callback(security::AuthorizationGuard::error(drogon::k403Forbidden)); break;
        case RecomendacaoError::NotFound:
            callback(message(drogon::k404NotFound, "Recurso nao encontrado na academia.")); break;
        case RecomendacaoError::IneligibleAluno:
            callback(message(drogon::k400BadRequest, "Aluno deve possuir Usuario e Perfil Aluno ativos.")); break;
        case RecomendacaoError::Internal:
            callback(message(drogon::k500InternalServerError, "Erro interno ao processar recomendacao de treino.")); break;
        case RecomendacaoError::ItemNotFound:
            callback(message(drogon::k404NotFound, "Item nao encontrado na recomendacao.")); break;
        case RecomendacaoError::ExercicioNotFound:
            callback(message(drogon::k404NotFound, "Exercicio nao encontrado na academia.")); break;
        case RecomendacaoError::InactiveExercicio:
            callback(message(drogon::k400BadRequest, "A recomendacao usa exercicio inativo.")); break;
        case RecomendacaoError::RestrictedExercicio:
            callback(message(drogon::k400BadRequest,
                "A recomendacao usa exercicio de grupo com restricao ativa do Aluno.")); break;
        case RecomendacaoError::EmptyRecomendacao:
            callback(message(drogon::k400BadRequest, "A recomendacao nao possui itens.")); break;
        case RecomendacaoError::InvalidDay:
            callback(message(drogon::k400BadRequest, "O dia da ordem excede dias_por_semana da recomendacao.")); break;
        case RecomendacaoError::NotDraft:
            callback(message(drogon::k409Conflict, "A recomendacao ja foi decidida e nao aceita alteracao.")); break;
        case RecomendacaoError::Duplicate:
            callback(message(drogon::k409Conflict, "Exercicio ou ordem ja usados nesta recomendacao.")); break;
        case RecomendacaoError::Conflict:
            callback(message(drogon::k409Conflict, "A recomendacao foi alterada durante a operacao.")); break;
        }
    };
}

Json::Value strings(const std::vector<std::string> &values)
{
    Json::Value json(Json::arrayValue);
    for (const auto &value : values) json.append(value);
    return json;
}

Json::Value optionalId(const std::optional<std::int64_t> &value)
{
    return value ? Json::Value(Json::Int64(*value)) : Json::Value(Json::nullValue);
}

Json::Value optionalText(const std::optional<std::string> &value)
{
    return value ? Json::Value(*value) : Json::Value(Json::nullValue);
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

// TH-58: summary used by both lists.
Json::Value resumo(const models::Recomendacao &value)
{
    Json::Value json;
    json["id"] = Json::Int64(value.id);
    Json::Value aluno;
    aluno["id"] = Json::Int64(value.alunoId);
    aluno["nome"] = value.alunoNome;
    json["aluno"] = aluno;
    json["status"] = value.status;
    json["pontuacao"] = Json::Int64(value.pontuacao);
    json["criado_em"] = value.criadoEm;
    json["decidido_em"] = optionalText(value.decididoEm);
    json["treino_id"] = optionalId(value.treinoId);
    json["total_itens"] = Json::Int64(value.totalItens);
    return json;
}

// TH-58: full recommendation. Items are flat, ordered by ordem, and carry dia and posicao.
Json::Value completa(const models::Recomendacao &value)
{
    auto json = resumo(value);
    Json::Value parametros;
    parametros["dias_por_semana"] = Json::Int64(value.diasPorSemana);
    parametros["exercicios_por_dia"] = Json::Int64(value.exerciciosPorDia);
    parametros["grupos_alvo"] = strings(value.gruposAlvo);
    json["parametros"] = parametros;
    json["combinacoes_avaliadas"] = Json::Int64(value.combinacoesAvaliadas);
    json["criado_por_usuario_id"] = Json::Int64(value.criadoPorUsuarioId);
    json["decidido_por_usuario_id"] = optionalId(value.decididoPorUsuarioId);
    json["motivo_rejeicao"] = optionalText(value.motivoRejeicao);
    json["aviso"] = AVISO;
    json["itens"] = Json::Value(Json::arrayValue);
    for (const auto &item : value.itens)
    {
        Json::Value entry;
        entry["id"] = Json::Int64(item.id);
        entry["dia"] = Json::Int64(item.ordem / 100);
        entry["posicao"] = Json::Int64(item.ordem % 100);
        entry["ordem"] = Json::Int64(item.ordem);
        entry["exercicio_id"] = Json::Int64(item.exercicioId);
        entry["nome"] = item.nome;
        entry["grupo_muscular"] = item.grupoMuscular;
        entry["ativo"] = item.exercicioAtivo;
        entry["series"] = Json::Int64(item.series);
        entry["repeticoes"] = Json::Int64(item.repeticoes);
        entry["descanso_segundos"] = optionalId(item.descansoSegundos);
        json["itens"].append(entry);
    }
    return json;
}

drogon::HttpResponsePtr jsonResponse(const Json::Value &json, drogon::HttpStatusCode status = drogon::k200OK)
{
    auto response = drogon::HttpResponse::newHttpJsonResponse(json);
    response->setStatusCode(status);
    return response;
}

std::optional<std::int64_t> positiveId(std::string_view text)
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

// Strict contract: exact JSON content type, ECMA-404, no duplicate keys, bounded depth.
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
    if (!json.isObject()) return std::nullopt;
    return json;
}

std::optional<services::ParametrosRecomendacao> readParametros(const drogon::HttpRequestPtr &req)
{
    if (!req->query().empty()) return std::nullopt;
    const auto parsed = strictJson(req);
    if (!parsed) return std::nullopt;
    const auto &json = *parsed;
    if (json.size() != (json.isMember("grupos_alvo") ? 3U : 2U)) return std::nullopt;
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

std::optional<repositories::AjusteItemRecomendacao> readAjuste(const drogon::HttpRequestPtr &req)
{
    if (!req->query().empty()) return std::nullopt;
    const auto parsed = strictJson(req);
    if (!parsed) return std::nullopt;
    const auto &json = *parsed;
    if (json.size() != (json.isMember("descanso_segundos") ? 5U : 4U)) return std::nullopt;
    for (const auto *field : {"exercicio_id", "series", "repeticoes", "ordem"})
        if (!json.isMember(field) || !integer(json[field])) return std::nullopt;
    repositories::AjusteItemRecomendacao ajuste;
    ajuste.exercicioId = json["exercicio_id"].asInt64();
    ajuste.series = json["series"].asInt64();
    ajuste.repeticoes = json["repeticoes"].asInt64();
    ajuste.ordem = json["ordem"].asInt64();
    if (json.isMember("descanso_segundos") && !json["descanso_segundos"].isNull())
    {
        if (!integer(json["descanso_segundos"])) return std::nullopt;
        ajuste.descansoSegundos = json["descanso_segundos"].asInt64();
    }
    return ajuste;
}

// Object with at most one optional text field; null means absent.
std::optional<std::optional<std::string>> readTextoOpcional(const drogon::HttpRequestPtr &req, const char *field)
{
    if (!req->query().empty()) return std::nullopt;
    const auto parsed = strictJson(req);
    if (!parsed) return std::nullopt;
    const auto &json = *parsed;
    if (json.size() != (json.isMember(field) ? 1U : 0U)) return std::nullopt;
    std::optional<std::string> value;
    if (json.isMember(field) && !json[field].isNull())
    {
        if (!json[field].isString()) return std::nullopt;
        value = json[field].asString();
    }
    return std::optional<std::optional<std::string>>{std::in_place, value};
}

// GET /api/recomendacoes accepts only one optional status parameter; anything else is rejected.
std::optional<std::optional<std::string>> readStatus(const drogon::HttpRequestPtr &req)
{
    std::string_view query{req->query()};
    std::optional<std::string> status;
    while (!query.empty())
    {
        const auto separator = query.find('&');
        const auto parameter = query.substr(0, separator);
        const auto equals = parameter.find('=');
        if (equals == std::string_view::npos || status
            || drogon::utils::urlDecode(parameter.substr(0, equals)) != "status") return std::nullopt;
        status = drogon::utils::urlDecode(parameter.substr(equals + 1));
        if (separator == std::string_view::npos) break;
        query.remove_prefix(separator + 1);
    }
    if (!req->query().empty() && !status) return std::nullopt;
    return std::optional<std::optional<std::string>>{std::in_place, status};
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

void RecomendacaoController::salvar(const drogon::HttpRequestPtr &req, HttpCallback &&callback,
    const std::string &textAluno)
{
    callback = noStore(std::move(callback));
    if (!security::AuthorizationGuard::require(req, security::Operation::RecomendacoesManage, callback)) return;
    const auto aluno = positiveId(textAluno);
    const auto parametros = readParametros(req);
    if (!aluno || !parametros)
    {
        callback(message(drogon::k400BadRequest, "Informe aluno positivo e somente dias_por_semana, exercicios_por_dia "
            "e grupos_alvo opcional em JSON, sem query."));
        return;
    }
    service().salvar(security::AuthorizationGuard::context(req), *aluno, *parametros,
        [callback](const services::RecomendacaoSalva &value)
        {
            // Without a recommendation nothing is written: the preview body, with motivo, and 200.
            if (!value.salva) { callback(jsonResponse(toJson(value.gerada))); return; }
            callback(jsonResponse(completa(*value.salva), drogon::k201Created));
        },
        onError(callback));
}

void RecomendacaoController::listarPorAluno(const drogon::HttpRequestPtr &req, HttpCallback &&callback,
    const std::string &textAluno)
{
    callback = noStore(std::move(callback));
    if (!security::AuthorizationGuard::require(req, security::Operation::RecomendacoesRead, callback)) return;
    if (!readContract(req, callback)) return;
    const auto aluno = positiveId(textAluno);
    if (!aluno) { callback(message(drogon::k400BadRequest, "Informe aluno positivo.")); return; }
    service().listarPorAluno(security::AuthorizationGuard::context(req), *aluno,
        [callback](const std::vector<models::Recomendacao> &values)
        {
            Json::Value json(Json::arrayValue);
            for (const auto &value : values) json.append(resumo(value));
            callback(jsonResponse(json));
        },
        onError(callback, "Informe aluno positivo."));
}

void RecomendacaoController::listar(const drogon::HttpRequestPtr &req, HttpCallback &&callback)
{
    callback = noStore(std::move(callback));
    if (!security::AuthorizationGuard::require(req, security::Operation::RecomendacoesRead, callback)) return;
    const auto status = readStatus(req);
    if (!status || !req->body().empty())
    {
        callback(message(drogon::k400BadRequest, "Consulta aceita somente status opcional na query, sem body."));
        return;
    }
    service().listar(security::AuthorizationGuard::context(req), *status,
        [callback](const std::vector<models::Recomendacao> &values)
        {
            Json::Value json(Json::arrayValue);
            for (const auto &value : values) json.append(resumo(value));
            callback(jsonResponse(json));
        },
        onError(callback, "Informe status RASCUNHO, APROVADA ou REJEITADA."));
}

void RecomendacaoController::buscar(const drogon::HttpRequestPtr &req, HttpCallback &&callback,
    const std::string &textId)
{
    callback = noStore(std::move(callback));
    if (!security::AuthorizationGuard::require(req, security::Operation::RecomendacoesRead, callback)) return;
    if (!readContract(req, callback)) return;
    const auto id = positiveId(textId);
    if (!id) { callback(message(drogon::k400BadRequest, "Informe recomendacao positiva.")); return; }
    service().buscar(security::AuthorizationGuard::context(req), *id,
        [callback](const models::Recomendacao &value) { callback(jsonResponse(completa(value))); },
        onError(callback, "Informe recomendacao positiva."));
}

void RecomendacaoController::ajustarItem(const drogon::HttpRequestPtr &req, HttpCallback &&callback,
    const std::string &textId, const std::string &textItem)
{
    callback = noStore(std::move(callback));
    if (!security::AuthorizationGuard::require(req, security::Operation::RecomendacoesManage, callback)) return;
    const std::string invalid = "Informe somente exercicio_id, series, repeticoes, ordem (dia * 100 + posicao, "
        "dia de 1 a 6) e descanso_segundos opcional em JSON, sem query.";
    const auto id = positiveId(textId);
    const auto item = positiveId(textItem);
    const auto ajuste = readAjuste(req);
    if (!id || !item || !ajuste) { callback(message(drogon::k400BadRequest, invalid)); return; }
    service().ajustarItem(security::AuthorizationGuard::context(req), *id, *item, *ajuste,
        [callback](const models::Recomendacao &value) { callback(jsonResponse(completa(value))); },
        onError(callback, invalid));
}

void RecomendacaoController::removerItem(const drogon::HttpRequestPtr &req, HttpCallback &&callback,
    const std::string &textId, const std::string &textItem)
{
    callback = noStore(std::move(callback));
    if (!security::AuthorizationGuard::require(req, security::Operation::RecomendacoesManage, callback)) return;
    if (!readContract(req, callback)) return;
    const auto id = positiveId(textId);
    const auto item = positiveId(textItem);
    if (!id || !item) { callback(message(drogon::k400BadRequest, "Informe recomendacao e item positivos.")); return; }
    service().removerItem(security::AuthorizationGuard::context(req), *id, *item,
        [callback]
        {
            auto response = drogon::HttpResponse::newHttpResponse();
            response->setStatusCode(drogon::k204NoContent);
            callback(response);
        },
        onError(callback, "Informe recomendacao e item positivos."));
}

void RecomendacaoController::aprovar(const drogon::HttpRequestPtr &req, HttpCallback &&callback,
    const std::string &textId)
{
    callback = noStore(std::move(callback));
    if (!security::AuthorizationGuard::require(req, security::Operation::RecomendacoesManage, callback)) return;
    const std::string invalid = "Informe um objeto JSON com nome opcional nao vazio, sem query.";
    const auto id = positiveId(textId);
    const auto nome = readTextoOpcional(req, "nome");
    if (!id || !nome) { callback(message(drogon::k400BadRequest, invalid)); return; }
    service().aprovar(security::AuthorizationGuard::context(req), *id, *nome,
        [callback](const services::RecomendacaoAprovada &value)
        {
            Json::Value json;
            json["recomendacao"] = completa(value.recomendacao);
            Json::Value atribuicao;
            atribuicao["id"] = Json::Int64(value.atribuicao.id);
            atribuicao["aluno_id"] = Json::Int64(value.atribuicao.alunoId);
            atribuicao["treino_id"] = Json::Int64(value.atribuicao.treinoId);
            atribuicao["atribuido_em"] = value.atribuicao.atribuidoEm;
            json["atribuicao"] = atribuicao;
            callback(jsonResponse(json));
        },
        onError(callback, invalid));
}

void RecomendacaoController::rejeitar(const drogon::HttpRequestPtr &req, HttpCallback &&callback,
    const std::string &textId)
{
    callback = noStore(std::move(callback));
    if (!security::AuthorizationGuard::require(req, security::Operation::RecomendacoesManage, callback)) return;
    const std::string invalid = "Informe um objeto JSON com motivo opcional de 1 a 1000 caracteres, sem query.";
    const auto id = positiveId(textId);
    const auto motivoRejeicao = readTextoOpcional(req, "motivo");
    if (!id || !motivoRejeicao) { callback(message(drogon::k400BadRequest, invalid)); return; }
    service().rejeitar(security::AuthorizationGuard::context(req), *id, *motivoRejeicao,
        [callback](const models::Recomendacao &value) { callback(jsonResponse(completa(value))); },
        onError(callback, invalid));
}

void RecomendacaoController::alunosVinculados(const drogon::HttpRequestPtr &req, HttpCallback &&callback)
{
    callback = noStore(std::move(callback));
    if (!security::AuthorizationGuard::require(req, security::Operation::AlunosVinculadosSelfRead, callback)) return;
    if (!readContract(req, callback)) return;
    service().listarAlunosVinculados(security::AuthorizationGuard::context(req),
        [callback](const std::vector<repositories::AlunoVinculado> &values)
        {
            Json::Value json(Json::arrayValue);
            for (const auto &value : values)
            {
                Json::Value entry;
                entry["id"] = Json::Int64(value.id);
                entry["nome"] = value.nome;
                entry["elegivel"] = value.elegivel;
                json.append(entry);
            }
            callback(jsonResponse(json));
        },
        onError(callback, "Consulta nao aceita query ou body."));
}

void RecomendacaoController::excluir(const drogon::HttpRequestPtr &req, HttpCallback &&callback,
    const std::string &textId)
{
    callback = noStore(std::move(callback));
    if (!security::AuthorizationGuard::require(req, security::Operation::RecomendacoesManage, callback)) return;
    if (!readContract(req, callback)) return;
    const auto id = positiveId(textId);
    if (!id) { callback(message(drogon::k400BadRequest, "Informe recomendacao positiva.")); return; }
    service().excluir(security::AuthorizationGuard::context(req), *id,
        [callback]
        {
            auto response = drogon::HttpResponse::newHttpResponse();
            response->setStatusCode(drogon::k204NoContent);
            callback(response);
        },
        onError(callback, "Informe recomendacao positiva."));
}
}
