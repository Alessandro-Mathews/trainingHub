#include "traininghub/services/ExercicioService.h"
#include "traininghub/security/AuthorizationService.h"

#include <algorithm>
#include <array>
#include <string_view>
#include <utility>

namespace traininghub::services
{
namespace
{
bool authorize(const security::ValidatedAuthContext &actor, security::Operation operation,
    const ExercicioService::ErrorCallback &errorCallback)
{
    if (actor.identity.userId <= 0 || actor.identity.academiaId <= 0 || actor.identity.perfilId <= 0)
    { errorCallback(ExercicioError::Unauthorized); return false; }
    if (!security::AuthorizationService::allows(actor.role, operation))
    { errorCallback(ExercicioError::Forbidden); return false; }
    return true;
}

bool valid(const DadosExercicio &dados)
{
    static constexpr std::array<std::string_view, 11> grupos{
        "Peitoral", "Costas", "Ombros", "Bíceps", "Tríceps", "Antebraços",
        "Abdômen", "Quadríceps", "Posteriores de coxa", "Glúteos", "Panturrilhas"};
    return dados.nome.find_first_not_of(" \t\r\n\f\v") != std::string::npos
        && std::find(grupos.begin(), grupos.end(), dados.grupoMuscular) != grupos.end();
}

repositories::ExercicioRepository::ErrorCallback databaseError(ExercicioService::ErrorCallback callback)
{
    return [callback = std::move(callback)](const drogon::orm::DrogonDbException &error)
    {
        if (dynamic_cast<const drogon::orm::UniqueViolation *>(&error))
            callback(ExercicioError::DuplicateName);
        else if (dynamic_cast<const drogon::orm::ForeignKeyViolation *>(&error))
            callback(ExercicioError::RelationshipConflict);
        else
            callback(ExercicioError::Internal);
    };
}

auto found(ExercicioService::FindCallback callback, ExercicioService::ErrorCallback errorCallback)
{
    return [callback = std::move(callback), errorCallback](const std::optional<models::Exercicio> &exercicio)
    {
        if (exercicio) callback(*exercicio);
        else errorCallback(ExercicioError::NotFound);
    };
}
}

ExercicioService::ExercicioService(repositories::ExercicioRepository repository) : repository_(std::move(repository)) {}

void ExercicioService::criar(const security::ValidatedAuthContext &actor, const DadosExercicio &dados,
    FindCallback callback, ErrorCallback errorCallback) const
{
    if (!authorize(actor, security::Operation::ExerciciosManage, errorCallback)) return;
    if (!valid(dados)) { errorCallback(ExercicioError::InvalidInput); return; }
    repository_.criar(actor.identity.academiaId, dados.nome, dados.descricao, dados.grupoMuscular,
        [callback, errorCallback](const std::optional<models::Exercicio> &exercicio)
        {
            if (exercicio) callback(*exercicio);
            else errorCallback(ExercicioError::Internal);
        }, databaseError(errorCallback));
}

void ExercicioService::listarPorAcademia(const security::ValidatedAuthContext &actor,
    ListCallback callback, ErrorCallback errorCallback) const
{
    if (!authorize(actor, security::Operation::ExerciciosRead, errorCallback)) return;
    repository_.listarPorAcademia(actor.identity.academiaId, std::move(callback), databaseError(errorCallback));
}

void ExercicioService::buscarPorId(const security::ValidatedAuthContext &actor, std::int64_t id,
    FindCallback callback, ErrorCallback errorCallback) const
{
    if (!authorize(actor, security::Operation::ExerciciosRead, errorCallback)) return;
    if (id <= 0) { errorCallback(ExercicioError::InvalidInput); return; }
    repository_.buscarPorId(actor.identity.academiaId, id, found(std::move(callback), errorCallback),
        databaseError(errorCallback));
}

void ExercicioService::atualizar(const security::ValidatedAuthContext &actor, std::int64_t id,
    const DadosExercicio &dados, FindCallback callback, ErrorCallback errorCallback) const
{
    if (!authorize(actor, security::Operation::ExerciciosManage, errorCallback)) return;
    if (id <= 0 || !valid(dados)) { errorCallback(ExercicioError::InvalidInput); return; }
    repository_.atualizar(actor.identity.academiaId, id, dados.nome, dados.descricao, dados.grupoMuscular, found(std::move(callback), errorCallback), databaseError(errorCallback));
}

void ExercicioService::atualizarStatus(const security::ValidatedAuthContext &actor, std::int64_t id,
    bool ativo, FindCallback callback, ErrorCallback errorCallback) const
{
    if (!authorize(actor, security::Operation::ExerciciosManage, errorCallback)) return;
    if (id <= 0) { errorCallback(ExercicioError::InvalidInput); return; }
    repository_.atualizarStatus(actor.identity.academiaId, id, ativo,
        found(std::move(callback), errorCallback), databaseError(errorCallback));
}
}
