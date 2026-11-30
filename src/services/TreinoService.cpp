#include "traininghub/services/TreinoService.h"
#include "traininghub/security/AuthorizationService.h"

#include <utility>

namespace traininghub::services
{
namespace
{
bool authorize(const security::ValidatedAuthContext &actor, security::Operation operation,
    const TreinoService::ErrorCallback &errorCallback)
{
    if (actor.identity.userId <= 0 || actor.identity.academiaId <= 0 || actor.identity.perfilId <= 0)
    { errorCallback(TreinoError::Unauthorized); return false; }
    if (!security::AuthorizationService::allows(actor.role, operation))
    { errorCallback(TreinoError::Forbidden); return false; }
    return true;
}

bool valid(const DadosTreino &dados)
{
    return dados.nome.find_first_not_of(" \t\r\n\f\v") != std::string::npos
        && (!dados.responsavelInstrutorId || *dados.responsavelInstrutorId > 0);
}

repositories::TreinoRepository::ErrorCallback databaseError(TreinoService::ErrorCallback callback)
{
    return [callback = std::move(callback)](const drogon::orm::DrogonDbException &error)
    {
        if (dynamic_cast<const drogon::orm::ForeignKeyViolation *>(&error))
            callback(TreinoError::RelationshipConflict);
        else
            callback(TreinoError::Internal);
    };
}

auto found(TreinoService::FindCallback callback, TreinoService::ErrorCallback errorCallback,
    TreinoError missing = TreinoError::NotFound)
{
    return [callback = std::move(callback), errorCallback, missing](const std::optional<models::Treino> &value)
    {
        if (value) callback(*value);
        else errorCallback(missing);
    };
}
}

TreinoService::TreinoService(repositories::TreinoRepository repository) : repository_(std::move(repository)) {}

void TreinoService::comInstrutorDoAtor(const security::ValidatedAuthContext &actor,
    ActorCallback callback, ErrorCallback errorCallback) const
{
    if (actor.role != security::Role::INSTRUTOR) { callback(std::nullopt); return; }
    repository_.buscarInstrutorPorUsuario(actor.identity.academiaId, actor.identity.userId,
        [callback, errorCallback](const std::optional<repositories::InstrutorParaTreino> &instrutor)
        {
            if (!instrutor || !instrutor->elegivel) { errorCallback(TreinoError::Forbidden); return; }
            callback(instrutor->id);
        }, databaseError(errorCallback));
}

void TreinoService::validarResponsavel(std::int64_t academiaId, std::optional<std::int64_t> id,
    std::function<void()> callback, ErrorCallback errorCallback) const
{
    if (!id) { callback(); return; }
    repository_.buscarInstrutor(academiaId, *id,
        [callback, errorCallback](const std::optional<repositories::InstrutorParaTreino> &instrutor)
        {
            if (!instrutor) { errorCallback(TreinoError::InstrutorNotFound); return; }
            if (!instrutor->elegivel) { errorCallback(TreinoError::IneligibleInstrutor); return; }
            callback();
        }, databaseError(errorCallback));
}

void TreinoService::criar(const security::ValidatedAuthContext &actor, const DadosTreino &dados,
    FindCallback callback, ErrorCallback errorCallback) const
{
    if (!authorize(actor, security::Operation::TreinosManage, errorCallback)) return;
    if (!valid(dados)) { errorCallback(TreinoError::InvalidInput); return; }
    comInstrutorDoAtor(actor, [service = *this, actor, dados, callback, errorCallback](std::optional<std::int64_t> own)
    {
        if (own && dados.responsavelInstrutorId && dados.responsavelInstrutorId != own)
        { errorCallback(TreinoError::Forbidden); return; }
        const auto responsavel = own ? own : dados.responsavelInstrutorId;
        service.validarResponsavel(actor.identity.academiaId, responsavel,
            [service, actor, dados, responsavel, callback, errorCallback]
            {
                service.repository_.criar(actor.identity.academiaId, dados.nome, dados.descricao, responsavel,
                    found(callback, errorCallback, TreinoError::RelationshipConflict), databaseError(errorCallback));
            }, errorCallback);
    }, errorCallback);
}

void TreinoService::listarPorAcademia(const security::ValidatedAuthContext &actor,
    ListCallback callback, ErrorCallback errorCallback) const
{
    if (!authorize(actor, security::Operation::TreinosRead, errorCallback)) return;
    comInstrutorDoAtor(actor, [repository = repository_, actor, callback, errorCallback](std::optional<std::int64_t>)
    {
        repository.listarPorAcademia(actor.identity.academiaId, callback, databaseError(errorCallback));
    }, errorCallback);
}

void TreinoService::buscarPorId(const security::ValidatedAuthContext &actor, std::int64_t id,
    FindCallback callback, ErrorCallback errorCallback) const
{
    if (!authorize(actor, security::Operation::TreinosRead, errorCallback)) return;
    if (id <= 0) { errorCallback(TreinoError::InvalidInput); return; }
    comInstrutorDoAtor(actor, [repository = repository_, actor, id, callback, errorCallback](std::optional<std::int64_t>)
    {
        repository.buscarPorId(actor.identity.academiaId, id, found(callback, errorCallback), databaseError(errorCallback));
    }, errorCallback);
}

void TreinoService::atualizar(const security::ValidatedAuthContext &actor, std::int64_t id,
    const DadosTreino &dados, FindCallback callback, ErrorCallback errorCallback) const
{
    if (!authorize(actor, security::Operation::TreinosManage, errorCallback)) return;
    if (id <= 0 || !valid(dados)) { errorCallback(TreinoError::InvalidInput); return; }
    comInstrutorDoAtor(actor, [service = *this, actor, id, dados, callback, errorCallback](std::optional<std::int64_t> own)
    {
        service.repository_.buscarPorId(actor.identity.academiaId, id,
            [service, actor, id, dados, own, callback, errorCallback](const std::optional<models::Treino> &previous)
            {
                if (!previous || (own && previous->responsavelInstrutorId != own))
                { errorCallback(TreinoError::NotFound); return; }
                // Complete PUT requires an Instructor to retain their explicit own specialization ID.
                if (own && dados.responsavelInstrutorId != own)
                { errorCallback(TreinoError::Forbidden); return; }
                const auto save = [service, actor, id, dados, own, callback, errorCallback]
                {
                    service.repository_.atualizar(actor.identity.academiaId, id, dados.nome, dados.descricao,
                        dados.responsavelInstrutorId, own,
                        found(callback, errorCallback, TreinoError::RelationshipConflict), databaseError(errorCallback));
                };
                if (dados.responsavelInstrutorId == previous->responsavelInstrutorId) save();
                else service.validarResponsavel(actor.identity.academiaId, dados.responsavelInstrutorId, save, errorCallback);
            }, databaseError(errorCallback));
    }, errorCallback);
}

void TreinoService::atualizarStatus(const security::ValidatedAuthContext &actor, std::int64_t id, bool ativo,
    FindCallback callback, ErrorCallback errorCallback) const
{
    if (!authorize(actor, security::Operation::TreinosManage, errorCallback)) return;
    if (id <= 0) { errorCallback(TreinoError::InvalidInput); return; }
    comInstrutorDoAtor(actor, [repository = repository_, actor, id, ativo, callback, errorCallback](std::optional<std::int64_t> own)
    {
        // SQL applies ownership even if responsibility changes after this actor lookup.
        repository.atualizarStatus(actor.identity.academiaId, id, ativo, own,
            found(callback, errorCallback), databaseError(errorCallback));
    }, errorCallback);
}
}
