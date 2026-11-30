#include "traininghub/services/AlunoTreinoService.h"
#include "traininghub/security/AuthorizationService.h"

#include <utility>

namespace traininghub::services
{
namespace
{
bool authorize(const security::ValidatedAuthContext &actor, security::Operation operation,
    const AlunoTreinoService::ErrorCallback &errorCallback)
{
    if (actor.identity.userId <= 0 || actor.identity.academiaId <= 0 || actor.identity.perfilId <= 0)
    { errorCallback(AlunoTreinoError::Unauthorized); return false; }
    if (!security::AuthorizationService::allows(actor.role, operation))
    { errorCallback(AlunoTreinoError::Forbidden); return false; }
    return true;
}

repositories::AlunoTreinoRepository::ErrorCallback databaseError(AlunoTreinoService::ErrorCallback callback)
{
    return [callback = std::move(callback)](const drogon::orm::DrogonDbException &error)
    {
        if (dynamic_cast<const drogon::orm::UniqueViolation *>(&error)
            || dynamic_cast<const drogon::orm::ForeignKeyViolation *>(&error)) callback(AlunoTreinoError::Conflict);
        else callback(AlunoTreinoError::Internal);
    };
}

auto found(AlunoTreinoService::FindCallback callback, AlunoTreinoService::ErrorCallback errorCallback,
    AlunoTreinoError missing = AlunoTreinoError::NotFound)
{
    return [callback = std::move(callback), errorCallback, missing](const std::optional<repositories::ConsultaAlunoTreino> &value)
    {
        if (value) callback(*value);
        else errorCallback(missing);
    };
}
}

AlunoTreinoService::AlunoTreinoService(repositories::AlunoTreinoRepository repository,
    repositories::TreinoRepository treinos) : repository_(std::move(repository)), treinos_(std::move(treinos)) {}

void AlunoTreinoService::comInstrutor(const security::ValidatedAuthContext &actor,
    ActorCallback callback, ErrorCallback errorCallback) const
{
    if (actor.role != security::Role::INSTRUTOR) { callback(std::nullopt); return; }
    treinos_.buscarInstrutorPorUsuario(actor.identity.academiaId, actor.identity.userId,
        [callback, errorCallback](const std::optional<repositories::InstrutorParaTreino> &value)
        {
            if (!value || !value->elegivel) { errorCallback(AlunoTreinoError::Forbidden); return; }
            callback(value->id);
        }, databaseError(errorCallback));
}

void AlunoTreinoService::atribuir(const security::ValidatedAuthContext &actor, std::int64_t alunoId,
    std::int64_t treinoId, FindCallback callback, ErrorCallback errorCallback) const
{
    if (!authorize(actor, security::Operation::AlunosTreinoManage, errorCallback)) return;
    if (alunoId <= 0 || treinoId <= 0) { errorCallback(AlunoTreinoError::InvalidInput); return; }
    comInstrutor(actor, [service = *this, actor, alunoId, treinoId, callback, errorCallback](std::optional<std::int64_t> own)
    {
        service.repository_.verificarAtribuicao(actor.identity.academiaId, alunoId, treinoId,
            [service, actor, alunoId, treinoId, own, callback, errorCallback](const repositories::ContextoAtribuicaoAlunoTreino &context)
            {
                if (!context.alunoExiste || !context.treinoExiste
                    || (own && (context.instrutorAluno != own || context.responsavelTreino != own)))
                { errorCallback(AlunoTreinoError::NotFound); return; }
                if (!context.alunoElegivel) { errorCallback(AlunoTreinoError::IneligibleAluno); return; }
                if (!context.treinoAtivo && context.treinoAtual != treinoId)
                { errorCallback(AlunoTreinoError::InactiveTreino); return; }
                service.repository_.atribuir(actor.identity.academiaId, alunoId, treinoId, own, actor.identity.userId,
                    [repository = service.repository_, actor, alunoId, own, callback, errorCallback]
                    (const std::optional<models::AlunoTreino> &saved)
                    {
                        if (!saved) { errorCallback(AlunoTreinoError::Conflict); return; }
                        repository.buscarPorAluno(actor.identity.academiaId, alunoId, own, actor.identity.userId,
                            found(callback, errorCallback, AlunoTreinoError::Conflict), databaseError(errorCallback));
                    }, databaseError(errorCallback));
            }, databaseError(errorCallback));
    }, errorCallback);
}

void AlunoTreinoService::buscarPorAluno(const security::ValidatedAuthContext &actor, std::int64_t alunoId,
    FindCallback callback, ErrorCallback errorCallback) const
{
    if (!authorize(actor, security::Operation::AlunosTreinoRead, errorCallback)) return;
    if (alunoId <= 0) { errorCallback(AlunoTreinoError::InvalidInput); return; }
    comInstrutor(actor, [repository = repository_, actor, alunoId, callback, errorCallback](std::optional<std::int64_t> own)
    {
        repository.buscarPorAluno(actor.identity.academiaId, alunoId, own, actor.identity.userId,
            found(callback, errorCallback), databaseError(errorCallback));
    }, errorCallback);
}

void AlunoTreinoService::buscarProprio(const security::ValidatedAuthContext &actor,
    FindCallback callback, ErrorCallback errorCallback) const
{
    if (!authorize(actor, security::Operation::TreinosSelfRead, errorCallback)) return;
    repository_.buscarPorUsuario(actor.identity.academiaId, actor.identity.userId,
        found(callback, errorCallback), databaseError(errorCallback));
}
}
