#pragma once

#include "traininghub/repositories/ExercicioRepository.h"
#include "traininghub/security/ValidatedAuthContext.h"

namespace traininghub::services
{
enum class ExercicioError
{
    InvalidInput, Unauthorized, Forbidden, NotFound, DuplicateName, RelationshipConflict, Internal
};

struct DadosExercicio
{
    std::string nome;
    std::optional<std::string> descricao;
    std::string grupoMuscular;
};

class ExercicioService
{
public:
    using ErrorCallback = std::function<void(ExercicioError)>;
    using FindCallback = std::function<void(const models::Exercicio &)>;
    using ListCallback = repositories::ExercicioRepository::ListCallback;

    explicit ExercicioService(repositories::ExercicioRepository repository);
    void criar(const security::ValidatedAuthContext &actor, const DadosExercicio &dados,
        FindCallback callback, ErrorCallback errorCallback) const;
    void listarPorAcademia(const security::ValidatedAuthContext &actor, ListCallback callback,
        ErrorCallback errorCallback) const;
    void buscarPorId(const security::ValidatedAuthContext &actor, std::int64_t id,
        FindCallback callback, ErrorCallback errorCallback) const;
    void atualizar(const security::ValidatedAuthContext &actor, std::int64_t id,
        const DadosExercicio &dados, FindCallback callback, ErrorCallback errorCallback) const;
    void atualizarStatus(const security::ValidatedAuthContext &actor, std::int64_t id,
        bool ativo, FindCallback callback, ErrorCallback errorCallback) const;

private:
    repositories::ExercicioRepository repository_;
};
}
