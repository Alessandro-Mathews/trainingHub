#include "traininghub/services/RecomendacaoService.h"
#include "traininghub/optimization/MotorRecomendacao.h"
#include "traininghub/security/AuthorizationService.h"

#include <utility>

namespace traininghub::services
{
namespace
{
bool authorize(const security::ValidatedAuthContext &actor, const RecomendacaoService::ErrorCallback &errorCallback)
{
    if (actor.identity.userId <= 0 || actor.identity.academiaId <= 0 || actor.identity.perfilId <= 0)
    { errorCallback(RecomendacaoError::Unauthorized); return false; }
    if (!security::AuthorizationService::allows(actor.role, security::Operation::RecomendacoesGerar))
    { errorCallback(RecomendacaoError::Forbidden); return false; }
    return true;
}

repositories::RecomendacaoRepository::ErrorCallback databaseError(RecomendacaoService::ErrorCallback callback)
{
    return [callback = std::move(callback)](const drogon::orm::DrogonDbException &)
    { callback(RecomendacaoError::Internal); };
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
}

RecomendacaoService::RecomendacaoService(repositories::RecomendacaoRepository repository,
    repositories::TreinoRepository treinos) : repository_(std::move(repository)), treinos_(std::move(treinos)) {}

void RecomendacaoService::gerar(const security::ValidatedAuthContext &actor, std::int64_t alunoId,
    const ParametrosRecomendacao &parametros, Callback callback, ErrorCallback errorCallback) const
{
    if (!authorize(actor, errorCallback)) return;
    auto validada = entrada(parametros);
    if (alunoId <= 0 || !validada) { errorCallback(RecomendacaoError::InvalidInput); return; }

    auto carregar = [repository = repository_, actor, alunoId, base = std::move(*validada), callback, errorCallback]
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
                RecomendacaoGerada gerada;
                gerada.alunoId = alunoId;
                gerada.diasPorSemana = completa.diasPorSemana;
                gerada.exerciciosPorDia = completa.exerciciosPorDia;
                gerada.gruposAlvo = completa.gruposAlvo;
                try
                {
                    gerada.resultado = optimization::recomendar(completa);
                }
                catch (...)
                {
                    errorCallback(RecomendacaoError::Internal);
                    return;
                }
                callback(gerada);
            }, databaseError(errorCallback));
    };

    // The Instructor is resolved by the authenticated Usuario; the link is repeated in SQL.
    if (actor.role != security::Role::INSTRUTOR) { carregar(std::nullopt); return; }
    treinos_.buscarInstrutorPorUsuario(actor.identity.academiaId, actor.identity.userId,
        [carregar, errorCallback](const std::optional<repositories::InstrutorParaTreino> &value)
        {
            if (!value || !value->elegivel) { errorCallback(RecomendacaoError::Forbidden); return; }
            carregar(value->id);
        }, databaseError(errorCallback));
}
}
