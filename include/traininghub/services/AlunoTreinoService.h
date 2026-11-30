#pragma once

#include "traininghub/repositories/AlunoTreinoRepository.h"
#include "traininghub/repositories/TreinoRepository.h"
#include "traininghub/security/ValidatedAuthContext.h"

namespace traininghub::services
{
enum class AlunoTreinoError { InvalidInput, Unauthorized, Forbidden, NotFound, IneligibleAluno, InactiveTreino, Conflict, Internal };

class AlunoTreinoService
{
public:
    using FindCallback = std::function<void(const repositories::ConsultaAlunoTreino &)>;
    using ErrorCallback = std::function<void(AlunoTreinoError)>;
    AlunoTreinoService(repositories::AlunoTreinoRepository repository, repositories::TreinoRepository treinos);
    void atribuir(const security::ValidatedAuthContext &actor, std::int64_t alunoId, std::int64_t treinoId,
        FindCallback callback, ErrorCallback errorCallback) const;
    void buscarPorAluno(const security::ValidatedAuthContext &actor, std::int64_t alunoId,
        FindCallback callback, ErrorCallback errorCallback) const;
    void buscarProprio(const security::ValidatedAuthContext &actor,
        FindCallback callback, ErrorCallback errorCallback) const;
private:
    using ActorCallback = std::function<void(std::optional<std::int64_t>)>;
    void comInstrutor(const security::ValidatedAuthContext &actor, ActorCallback callback, ErrorCallback errorCallback) const;
    repositories::AlunoTreinoRepository repository_;
    repositories::TreinoRepository treinos_;
};
}
