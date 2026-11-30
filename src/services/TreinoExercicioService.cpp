#include "traininghub/services/TreinoExercicioService.h"
#include "traininghub/security/AuthorizationService.h"

#include <utility>

namespace traininghub::services
{
namespace
{
bool authorize(const security::ValidatedAuthContext &actor, security::Operation operation,
    const TreinoExercicioService::ErrorCallback &errorCallback)
{
    if (actor.identity.userId <= 0 || actor.identity.academiaId <= 0 || actor.identity.perfilId <= 0)
    { errorCallback(TreinoExercicioError::Unauthorized); return false; }
    if (!security::AuthorizationService::allows(actor.role, operation))
    { errorCallback(TreinoExercicioError::Forbidden); return false; }
    return true;
}

bool valid(const DadosTreinoExercicio &dados)
{
    return dados.exercicioId > 0 && dados.series > 0 && dados.repeticoes > 0 && dados.ordem > 0
        && (!dados.descansoSegundos || *dados.descansoSegundos >= 0);
}

repositories::TreinoExercicioRepository::ErrorCallback databaseError(TreinoExercicioService::ErrorCallback callback)
{
    return [callback = std::move(callback)](const drogon::orm::DrogonDbException &error)
    {
        if (dynamic_cast<const drogon::orm::UniqueViolation *>(&error)
            || dynamic_cast<const drogon::orm::ForeignKeyViolation *>(&error))
            callback(TreinoExercicioError::Conflict);
        else callback(TreinoExercicioError::Internal);
    };
}

auto written(TreinoExercicioService::FindCallback callback, TreinoExercicioService::ErrorCallback errorCallback)
{
    return [callback = std::move(callback), errorCallback](const std::optional<models::TreinoExercicio> &value)
    {
        if (value) callback(*value);
        else errorCallback(TreinoExercicioError::Conflict);
    };
}
}

TreinoExercicioService::TreinoExercicioService(repositories::TreinoExercicioRepository repository,
    repositories::TreinoRepository treinos, repositories::ExercicioRepository exercicios)
    : repository_(std::move(repository)), treinos_(std::move(treinos)), exercicios_(std::move(exercicios)) {}

void TreinoExercicioService::comInstrutor(const security::ValidatedAuthContext &actor,
    ActorCallback callback, ErrorCallback errorCallback) const
{
    if (actor.role != security::Role::INSTRUTOR) { callback(std::nullopt); return; }
    treinos_.buscarInstrutorPorUsuario(actor.identity.academiaId, actor.identity.userId,
        [callback, errorCallback](const std::optional<repositories::InstrutorParaTreino> &value)
        {
            if (!value || !value->elegivel) { errorCallback(TreinoExercicioError::Forbidden); return; }
            callback(value->id);
        }, databaseError(errorCallback));
}

void TreinoExercicioService::comTreino(const security::ValidatedAuthContext &actor, std::int64_t treinoId,
    ActorCallback callback, ErrorCallback errorCallback) const
{
    comInstrutor(actor, [treinos = treinos_, actor, treinoId, callback, errorCallback](std::optional<std::int64_t> own)
    {
        treinos.buscarPorId(actor.identity.academiaId, treinoId,
            [own, callback, errorCallback](const std::optional<models::Treino> &treino)
            {
                if (!treino || (own && treino->responsavelInstrutorId != own))
                { errorCallback(TreinoExercicioError::NotFound); return; }
                callback(own);
            }, databaseError(errorCallback));
    }, errorCallback);
}

void TreinoExercicioService::validarExercicio(std::int64_t academiaId, std::int64_t exercicioId, bool novaReferencia,
    std::function<void()> callback, ErrorCallback errorCallback) const
{
    exercicios_.buscarPorId(academiaId, exercicioId,
        [novaReferencia, callback, errorCallback](const std::optional<models::Exercicio> &value)
        {
            if (!value) { errorCallback(TreinoExercicioError::NotFound); return; }
            if (novaReferencia && !value->ativo) { errorCallback(TreinoExercicioError::InactiveExercicio); return; }
            callback();
        }, databaseError(errorCallback));
}

void TreinoExercicioService::criar(const security::ValidatedAuthContext &actor, std::int64_t treinoId,
    const DadosTreinoExercicio &dados, FindCallback callback, ErrorCallback errorCallback) const
{
    if (!authorize(actor, security::Operation::TreinosManage, errorCallback)) return;
    if (treinoId <= 0 || !valid(dados)) { errorCallback(TreinoExercicioError::InvalidInput); return; }
    comTreino(actor, treinoId, [service = *this, actor, treinoId, dados, callback, errorCallback](std::optional<std::int64_t> own)
    {
        service.validarExercicio(actor.identity.academiaId, dados.exercicioId, true,
            [service, actor, treinoId, dados, own, callback, errorCallback]
            {
                service.repository_.criar(actor.identity.academiaId, treinoId, dados, own,
                    written(callback, errorCallback), databaseError(errorCallback));
            }, errorCallback);
    }, errorCallback);
}

void TreinoExercicioService::listarPorTreino(const security::ValidatedAuthContext &actor, std::int64_t treinoId,
    ListCallback callback, ErrorCallback errorCallback) const
{
    if (!authorize(actor, security::Operation::TreinosRead, errorCallback)) return;
    if (treinoId <= 0) { errorCallback(TreinoExercicioError::InvalidInput); return; }
    comInstrutor(actor, [repository = repository_, actor, treinoId, callback, errorCallback](std::optional<std::int64_t>)
    {
        repository.listarPorTreino(actor.identity.academiaId, treinoId,
            [callback, errorCallback](const std::optional<std::vector<models::TreinoExercicio>> &values)
            {
                if (!values) { errorCallback(TreinoExercicioError::NotFound); return; }
                callback(*values);
            }, databaseError(errorCallback));
    }, errorCallback);
}

void TreinoExercicioService::atualizar(const security::ValidatedAuthContext &actor, std::int64_t treinoId,
    std::int64_t itemId, const DadosTreinoExercicio &dados, FindCallback callback, ErrorCallback errorCallback) const
{
    if (!authorize(actor, security::Operation::TreinosManage, errorCallback)) return;
    if (treinoId <= 0 || itemId <= 0 || !valid(dados)) { errorCallback(TreinoExercicioError::InvalidInput); return; }
    comTreino(actor, treinoId, [service = *this, actor, treinoId, itemId, dados, callback, errorCallback](std::optional<std::int64_t> own)
    {
        service.repository_.buscarPorId(actor.identity.academiaId, treinoId, itemId,
            [service, actor, treinoId, itemId, dados, own, callback, errorCallback](const std::optional<models::TreinoExercicio> &previous)
            {
                if (!previous) { errorCallback(TreinoExercicioError::NotFound); return; }
                service.validarExercicio(actor.identity.academiaId, dados.exercicioId, dados.exercicioId != previous->exercicioId,
                    [service, actor, treinoId, itemId, dados, own, callback, errorCallback]
                    {
                        service.repository_.atualizar(actor.identity.academiaId, treinoId, itemId, dados, own,
                            written(callback, errorCallback), databaseError(errorCallback));
                    }, errorCallback);
            }, databaseError(errorCallback));
    }, errorCallback);
}

void TreinoExercicioService::remover(const security::ValidatedAuthContext &actor, std::int64_t treinoId,
    std::int64_t itemId, std::function<void()> callback, ErrorCallback errorCallback) const
{
    if (!authorize(actor, security::Operation::TreinosManage, errorCallback)) return;
    if (treinoId <= 0 || itemId <= 0) { errorCallback(TreinoExercicioError::InvalidInput); return; }
    comTreino(actor, treinoId, [repository = repository_, actor, treinoId, itemId, callback, errorCallback](std::optional<std::int64_t> own)
    {
        repository.remover(actor.identity.academiaId, treinoId, itemId, own,
            [callback, errorCallback](bool removed)
            {
                if (!removed) { errorCallback(TreinoExercicioError::NotFound); return; }
                callback();
            }, databaseError(errorCallback));
    }, errorCallback);
}
}
