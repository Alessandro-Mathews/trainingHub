#include "traininghub/services/RecomendacaoService.h"
#include "traininghub/optimization/MotorRecomendacao.h"
#include "traininghub/security/AuthorizationService.h"

#include <string_view>
#include <utility>

namespace traininghub::services
{
namespace
{
using repositories::EstadoRecomendacao;
using repositories::ResultadoRecomendacao;
constexpr std::size_t maximumMotivo = 1000;

bool authorize(const security::ValidatedAuthContext &actor, security::Operation operation,
    const RecomendacaoService::ErrorCallback &errorCallback)
{
    if (actor.identity.userId <= 0 || actor.identity.academiaId <= 0 || actor.identity.perfilId <= 0)
    { errorCallback(RecomendacaoError::Unauthorized); return false; }
    if (!security::AuthorizationService::allows(actor.role, operation))
    { errorCallback(RecomendacaoError::Forbidden); return false; }
    return true;
}

repositories::RecomendacaoRepository::ErrorCallback databaseError(RecomendacaoService::ErrorCallback callback)
{
    return [callback = std::move(callback)](const drogon::orm::DrogonDbException &error)
    {
        // UNIQUE/FK on a conditional write: the state changed between validation and write.
        if (dynamic_cast<const drogon::orm::UniqueViolation *>(&error)
            || dynamic_cast<const drogon::orm::ForeignKeyViolation *>(&error))
            callback(RecomendacaoError::Conflict);
        else
            callback(RecomendacaoError::Internal);
    };
}

RecomendacaoError erro(EstadoRecomendacao estado)
{
    switch (estado)
    {
    case EstadoRecomendacao::NaoEncontrada: return RecomendacaoError::NotFound;
    case EstadoRecomendacao::ItemNaoEncontrado: return RecomendacaoError::ItemNotFound;
    case EstadoRecomendacao::ExercicioNaoEncontrado: return RecomendacaoError::ExercicioNotFound;
    case EstadoRecomendacao::NaoRascunho: return RecomendacaoError::NotDraft;
    case EstadoRecomendacao::AlunoInelegivel: return RecomendacaoError::IneligibleAluno;
    case EstadoRecomendacao::Vazia: return RecomendacaoError::EmptyRecomendacao;
    case EstadoRecomendacao::ExercicioInativo: return RecomendacaoError::InactiveExercicio;
    case EstadoRecomendacao::ExercicioRestrito: return RecomendacaoError::RestrictedExercicio;
    case EstadoRecomendacao::DiaInvalido: return RecomendacaoError::InvalidDay;
    case EstadoRecomendacao::Repetido: return RecomendacaoError::Duplicate;
    case EstadoRecomendacao::Conflito: return RecomendacaoError::Conflict;
    case EstadoRecomendacao::Ok:
    case EstadoRecomendacao::SemRecomendacao: break;
    }
    return RecomendacaoError::Internal;
}

std::optional<optimization::EntradaMotor> entrada(const ParametrosRecomendacao &parametros)
{
    using namespace optimization;
    if (parametros.diasPorSemana < DIAS_MINIMO || parametros.diasPorSemana > DIAS_MAXIMO
        || parametros.exerciciosPorDia < EXERCICIOS_POR_DIA_MINIMO
        || parametros.exerciciosPorDia > EXERCICIOS_POR_DIA_MAXIMO) return std::nullopt;
    EntradaMotor value;
    value.diasPorSemana = static_cast<int>(parametros.diasPorSemana);
    value.exerciciosPorDia = static_cast<int>(parametros.exerciciosPorDia);
    if (parametros.gruposAlvo) value.gruposAlvo = *parametros.gruposAlvo;
    else
    {
        for (const auto grupo : GRUPOS_MUSCULARES) value.gruposAlvo.emplace_back(grupo);
    }
    if (!entradaValida(value)) return std::nullopt;
    return value;
}

RecomendacaoGerada gerada(std::int64_t alunoId, const optimization::EntradaMotor &base,
    const optimization::ResultadoMotor &resultado)
{
    RecomendacaoGerada value;
    value.alunoId = alunoId;
    value.diasPorSemana = base.diasPorSemana;
    value.exerciciosPorDia = base.exerciciosPorDia;
    value.gruposAlvo = base.gruposAlvo;
    value.resultado = resultado;
    return value;
}

// Canonical groups never contain commas (TH-43), so the stored list is comma separated.
std::string juntar(const std::vector<std::string> &grupos)
{
    std::string text;
    for (const auto &grupo : grupos)
    {
        if (!text.empty()) text += ',';
        text += grupo;
    }
    return text;
}

bool naoVazio(const std::string &text)
{
    return text.find_first_not_of(" \t\r\n\f\v") != std::string::npos;
}

// Counts Unicode code points like SQLite length(), as in TH-47. Invalid UTF-8 and NUL are rejected.
std::optional<std::size_t> codePoints(std::string_view text)
{
    std::size_t count = 0;
    for (std::size_t index = 0; index < text.size(); ++count)
    {
        const auto byte = [&](std::size_t offset) { return static_cast<unsigned char>(text[index + offset]); };
        const auto lead = byte(0);
        const std::size_t length = lead < 0x80 ? 1 : lead >= 0xC2 && lead <= 0xDF ? 2
            : lead >= 0xE0 && lead <= 0xEF ? 3 : lead >= 0xF0 && lead <= 0xF4 ? 4 : 0;
        if (lead == 0 || length == 0 || length > text.size() - index) return std::nullopt;
        for (std::size_t offset = 1; offset < length; ++offset)
            if ((byte(offset) & 0xC0) != 0x80) return std::nullopt;
        if ((lead == 0xE0 && byte(1) < 0xA0) || (lead == 0xED && byte(1) >= 0xA0)
            || (lead == 0xF0 && byte(1) < 0x90) || (lead == 0xF4 && byte(1) >= 0x90)) return std::nullopt;
        index += length;
    }
    return count;
}

// ordem = dia * 100 + posicao, dia de 1 a 6 e posicao de 1 a 99 (TH-52).
bool ajusteValido(const repositories::AjusteItemRecomendacao &ajuste)
{
    return ajuste.exercicioId > 0 && ajuste.series > 0 && ajuste.repeticoes > 0
        && (!ajuste.descansoSegundos || *ajuste.descansoSegundos >= 0)
        && ajuste.ordem >= 101 && ajuste.ordem <= 699 && ajuste.ordem % 100 != 0;
}

repositories::RecomendacaoRepository::ResultadoCallback resultadoComRecomendacao(
    RecomendacaoService::FindCallback callback, RecomendacaoService::ErrorCallback errorCallback)
{
    return [callback = std::move(callback), errorCallback = std::move(errorCallback)](const ResultadoRecomendacao &value)
    {
        if (value.estado != EstadoRecomendacao::Ok) { errorCallback(erro(value.estado)); return; }
        if (!value.recomendacao) { errorCallback(RecomendacaoError::Conflict); return; }
        callback(*value.recomendacao);
    };
}
}

RecomendacaoService::RecomendacaoService(repositories::RecomendacaoRepository repository,
    repositories::TreinoRepository treinos) : repository_(std::move(repository)), treinos_(std::move(treinos)) {}

void RecomendacaoService::comInstrutor(const security::ValidatedAuthContext &actor,
    ActorCallback callback, ErrorCallback errorCallback) const
{
    // The Instructor is resolved by the authenticated Usuario; the link is repeated in SQL.
    if (actor.role != security::Role::INSTRUTOR) { callback(std::nullopt); return; }
    treinos_.buscarInstrutorPorUsuario(actor.identity.academiaId, actor.identity.userId,
        [callback, errorCallback](const std::optional<repositories::InstrutorParaTreino> &value)
        {
            if (!value || !value->elegivel) { errorCallback(RecomendacaoError::Forbidden); return; }
            callback(value->id);
        }, databaseError(errorCallback));
}

void RecomendacaoService::gerar(const security::ValidatedAuthContext &actor, std::int64_t alunoId,
    const ParametrosRecomendacao &parametros, Callback callback, ErrorCallback errorCallback) const
{
    if (!authorize(actor, security::Operation::RecomendacoesGerar, errorCallback)) return;
    auto validada = entrada(parametros);
    if (alunoId <= 0 || !validada) { errorCallback(RecomendacaoError::InvalidInput); return; }

    comInstrutor(actor, [repository = repository_, actor, alunoId, base = std::move(*validada), callback, errorCallback]
        (std::optional<std::int64_t> instrutor)
    {
        repository.carregar(actor.identity.academiaId, alunoId, instrutor, actor.identity.userId,
            [alunoId, base, callback, errorCallback](const std::optional<repositories::DadosRecomendacao> &dados)
            {
                if (!dados) { errorCallback(RecomendacaoError::NotFound); return; }
                if (!dados->alunoElegivel) { errorCallback(RecomendacaoError::IneligibleAluno); return; }
                auto completa = base;
                completa.exercicios = dados->exercicios;
                completa.gruposRestritos = dados->gruposRestritos;
                RecomendacaoGerada value;
                try
                {
                    value = gerada(alunoId, completa, optimization::recomendar(completa));
                }
                catch (...)
                {
                    errorCallback(RecomendacaoError::Internal);
                    return;
                }
                callback(value);
            }, databaseError(errorCallback));
    }, errorCallback);
}

void RecomendacaoService::salvar(const security::ValidatedAuthContext &actor, std::int64_t alunoId,
    const ParametrosRecomendacao &parametros, SalvaCallback callback, ErrorCallback errorCallback) const
{
    if (!authorize(actor, security::Operation::RecomendacoesManage, errorCallback)) return;
    auto validada = entrada(parametros);
    if (alunoId <= 0 || !validada) { errorCallback(RecomendacaoError::InvalidInput); return; }
    comInstrutor(actor, [repository = repository_, actor, alunoId, base = std::move(*validada), callback, errorCallback]
        (std::optional<std::int64_t> instrutor)
    {
        // The engine runs inside the repository transaction, over the snapshot it locked.
        repositories::RecomendacaoRepository::Calcular calcular = [base](const repositories::DadosRecomendacao &dados)
        {
            auto completa = base;
            completa.exercicios = dados.exercicios;
            completa.gruposRestritos = dados.gruposRestritos;
            return optimization::recomendar(completa);
        };
        repository.salvar(actor.identity.academiaId, alunoId, instrutor, actor.identity.userId,
            base.diasPorSemana, base.exerciciosPorDia, juntar(base.gruposAlvo), calcular,
            [alunoId, base, callback, errorCallback](const ResultadoRecomendacao &value)
            {
                const bool salva = value.estado == EstadoRecomendacao::Ok && value.recomendacao;
                if ((!salva && value.estado != EstadoRecomendacao::SemRecomendacao) || !value.motor)
                {
                    errorCallback(erro(value.estado));
                    return;
                }
                RecomendacaoSalva result;
                if (salva) result.salva = value.recomendacao;
                result.gerada = gerada(alunoId, base, *value.motor);
                callback(result);
            }, databaseError(errorCallback));
    }, errorCallback);
}

void RecomendacaoService::listar(const security::ValidatedAuthContext &actor, const std::optional<std::string> &status,
    ListCallback callback, ErrorCallback errorCallback) const
{
    if (!authorize(actor, security::Operation::RecomendacoesRead, errorCallback)) return;
    if (status && *status != "RASCUNHO" && *status != "APROVADA" && *status != "REJEITADA")
    { errorCallback(RecomendacaoError::InvalidInput); return; }
    comInstrutor(actor, [repository = repository_, actor, status, callback, errorCallback]
        (std::optional<std::int64_t> instrutor)
    {
        repository.listar(actor.identity.academiaId, status, instrutor, actor.identity.userId,
            callback, databaseError(errorCallback));
    }, errorCallback);
}

void RecomendacaoService::listarPorAluno(const security::ValidatedAuthContext &actor, std::int64_t alunoId,
    ListCallback callback, ErrorCallback errorCallback) const
{
    if (!authorize(actor, security::Operation::RecomendacoesRead, errorCallback)) return;
    if (alunoId <= 0) { errorCallback(RecomendacaoError::InvalidInput); return; }
    comInstrutor(actor, [repository = repository_, actor, alunoId, callback, errorCallback]
        (std::optional<std::int64_t> instrutor)
    {
        repository.listarPorAluno(actor.identity.academiaId, alunoId, instrutor, actor.identity.userId,
            [callback, errorCallback](const std::optional<std::vector<models::Recomendacao>> &values)
            {
                if (!values) { errorCallback(RecomendacaoError::NotFound); return; }
                callback(*values);
            }, databaseError(errorCallback));
    }, errorCallback);
}

void RecomendacaoService::buscar(const security::ValidatedAuthContext &actor, std::int64_t id,
    FindCallback callback, ErrorCallback errorCallback) const
{
    if (!authorize(actor, security::Operation::RecomendacoesRead, errorCallback)) return;
    if (id <= 0) { errorCallback(RecomendacaoError::InvalidInput); return; }
    comInstrutor(actor, [repository = repository_, actor, id, callback, errorCallback]
        (std::optional<std::int64_t> instrutor)
    {
        repository.buscar(actor.identity.academiaId, id, instrutor, actor.identity.userId,
            [callback, errorCallback](const std::optional<models::Recomendacao> &value)
            {
                if (!value) { errorCallback(RecomendacaoError::NotFound); return; }
                callback(*value);
            }, databaseError(errorCallback));
    }, errorCallback);
}

void RecomendacaoService::ajustarItem(const security::ValidatedAuthContext &actor, std::int64_t id,
    std::int64_t itemId, const repositories::AjusteItemRecomendacao &ajuste,
    FindCallback callback, ErrorCallback errorCallback) const
{
    if (!authorize(actor, security::Operation::RecomendacoesManage, errorCallback)) return;
    if (id <= 0 || itemId <= 0 || !ajusteValido(ajuste)) { errorCallback(RecomendacaoError::InvalidInput); return; }
    comInstrutor(actor, [repository = repository_, actor, id, itemId, ajuste, callback, errorCallback]
        (std::optional<std::int64_t> instrutor)
    {
        repository.ajustarItem(actor.identity.academiaId, id, itemId, instrutor, actor.identity.userId, ajuste,
            resultadoComRecomendacao(callback, errorCallback), databaseError(errorCallback));
    }, errorCallback);
}

void RecomendacaoService::removerItem(const security::ValidatedAuthContext &actor, std::int64_t id,
    std::int64_t itemId, DoneCallback callback, ErrorCallback errorCallback) const
{
    if (!authorize(actor, security::Operation::RecomendacoesManage, errorCallback)) return;
    if (id <= 0 || itemId <= 0) { errorCallback(RecomendacaoError::InvalidInput); return; }
    comInstrutor(actor, [repository = repository_, actor, id, itemId, callback, errorCallback]
        (std::optional<std::int64_t> instrutor)
    {
        repository.removerItem(actor.identity.academiaId, id, itemId, instrutor, actor.identity.userId,
            [callback, errorCallback](const ResultadoRecomendacao &value)
            {
                if (value.estado != EstadoRecomendacao::Ok) { errorCallback(erro(value.estado)); return; }
                callback();
            }, databaseError(errorCallback));
    }, errorCallback);
}

void RecomendacaoService::aprovar(const security::ValidatedAuthContext &actor, std::int64_t id,
    const std::optional<std::string> &nome, AprovadaCallback callback, ErrorCallback errorCallback) const
{
    if (!authorize(actor, security::Operation::RecomendacoesManage, errorCallback)) return;
    // Same rule as the TH-44 name: required text with at least one non-blank character.
    if (id <= 0 || (nome && !naoVazio(*nome))) { errorCallback(RecomendacaoError::InvalidInput); return; }
    comInstrutor(actor, [repository = repository_, actor, id, nome, callback, errorCallback]
        (std::optional<std::int64_t> instrutor)
    {
        repository.aprovar(actor.identity.academiaId, id, instrutor, actor.identity.userId, nome,
            [callback, errorCallback](const ResultadoRecomendacao &value)
            {
                if (value.estado != EstadoRecomendacao::Ok) { errorCallback(erro(value.estado)); return; }
                if (!value.recomendacao || !value.atribuicao) { errorCallback(RecomendacaoError::Internal); return; }
                callback(RecomendacaoAprovada{*value.recomendacao, *value.atribuicao});
            }, databaseError(errorCallback));
    }, errorCallback);
}

void RecomendacaoService::rejeitar(const security::ValidatedAuthContext &actor, std::int64_t id,
    const std::optional<std::string> &motivo, FindCallback callback, ErrorCallback errorCallback) const
{
    if (!authorize(actor, security::Operation::RecomendacoesManage, errorCallback)) return;
    if (id <= 0) { errorCallback(RecomendacaoError::InvalidInput); return; }
    if (motivo)
    {
        const auto length = codePoints(*motivo);
        if (!length || *length > maximumMotivo || !naoVazio(*motivo))
        { errorCallback(RecomendacaoError::InvalidInput); return; }
    }
    comInstrutor(actor, [repository = repository_, actor, id, motivo, callback, errorCallback]
        (std::optional<std::int64_t> instrutor)
    {
        repository.rejeitar(actor.identity.academiaId, id, instrutor, actor.identity.userId, motivo,
            resultadoComRecomendacao(callback, errorCallback), databaseError(errorCallback));
    }, errorCallback);
}

void RecomendacaoService::excluir(const security::ValidatedAuthContext &actor, std::int64_t id,
    DoneCallback callback, ErrorCallback errorCallback) const
{
    if (!authorize(actor, security::Operation::RecomendacoesManage, errorCallback)) return;
    if (id <= 0) { errorCallback(RecomendacaoError::InvalidInput); return; }
    comInstrutor(actor, [repository = repository_, actor, id, callback, errorCallback]
        (std::optional<std::int64_t> instrutor)
    {
        repository.excluir(actor.identity.academiaId, id, instrutor, actor.identity.userId,
            [callback, errorCallback](const ResultadoRecomendacao &value)
            {
                if (value.estado != EstadoRecomendacao::Ok) { errorCallback(erro(value.estado)); return; }
                callback();
            }, databaseError(errorCallback));
    }, errorCallback);
}

void RecomendacaoService::listarAlunosVinculados(const security::ValidatedAuthContext &actor,
    AlunosCallback callback, ErrorCallback errorCallback) const
{
    if (!authorize(actor, security::Operation::AlunosVinculadosSelfRead, errorCallback)) return;
    treinos_.buscarInstrutorPorUsuario(actor.identity.academiaId, actor.identity.userId,
        [repository = repository_, actor, callback, errorCallback]
        (const std::optional<repositories::InstrutorParaTreino> &value)
        {
            if (!value || !value->elegivel) { errorCallback(RecomendacaoError::Forbidden); return; }
            repository.listarAlunosDoInstrutor(actor.identity.academiaId, value->id, actor.identity.userId,
                callback, databaseError(errorCallback));
        }, databaseError(errorCallback));
}
}
