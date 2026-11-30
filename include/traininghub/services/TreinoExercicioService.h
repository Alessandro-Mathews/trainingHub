#pragma once

#include "traininghub/repositories/TreinoExercicioRepository.h"
#include "traininghub/repositories/TreinoRepository.h"
#include "traininghub/repositories/ExercicioRepository.h"
#include "traininghub/security/ValidatedAuthContext.h"

namespace traininghub::services
{
using DadosTreinoExercicio = repositories::DadosTreinoExercicio;
enum class TreinoExercicioError { InvalidInput, Unauthorized, Forbidden, NotFound, InactiveExercicio, Conflict, Internal };

class TreinoExercicioService
{
public:
    using ErrorCallback = std::function<void(TreinoExercicioError)>;
    using FindCallback = std::function<void(const models::TreinoExercicio &)>;
    using ListCallback = std::function<void(const std::vector<models::TreinoExercicio> &)>;
    explicit TreinoExercicioService(repositories::TreinoExercicioRepository repository,
        repositories::TreinoRepository treinos, repositories::ExercicioRepository exercicios);
    void criar(const security::ValidatedAuthContext &actor, std::int64_t treinoId,
        const DadosTreinoExercicio &dados, FindCallback callback, ErrorCallback errorCallback) const;
    void listarPorTreino(const security::ValidatedAuthContext &actor, std::int64_t treinoId,
        ListCallback callback, ErrorCallback errorCallback) const;
    void atualizar(const security::ValidatedAuthContext &actor, std::int64_t treinoId, std::int64_t itemId,
        const DadosTreinoExercicio &dados, FindCallback callback, ErrorCallback errorCallback) const;
    void remover(const security::ValidatedAuthContext &actor, std::int64_t treinoId, std::int64_t itemId,
        std::function<void()> callback, ErrorCallback errorCallback) const;
private:
    using ActorCallback = std::function<void(std::optional<std::int64_t>)>;
    void comInstrutor(const security::ValidatedAuthContext &actor, ActorCallback callback, ErrorCallback errorCallback) const;
    void comTreino(const security::ValidatedAuthContext &actor, std::int64_t treinoId,
        ActorCallback callback, ErrorCallback errorCallback) const;
    void validarExercicio(std::int64_t academiaId, std::int64_t exercicioId, bool novaReferencia,
        std::function<void()> callback, ErrorCallback errorCallback) const;
    repositories::TreinoExercicioRepository repository_;
    repositories::TreinoRepository treinos_;
    repositories::ExercicioRepository exercicios_;
};
}
