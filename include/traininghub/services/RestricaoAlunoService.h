#pragma once

#include "traininghub/repositories/RestricaoAlunoRepository.h"
#include "traininghub/repositories/TreinoRepository.h"
#include "traininghub/security/ValidatedAuthContext.h"

namespace traininghub::services
{
enum class RestricaoAlunoError
{
    InvalidInput, Unauthorized, Forbidden, NotFound, IneligibleAluno, Conflict, Internal
};

using DadosRestricaoAluno = repositories::DadosRestricaoAluno;

class RestricaoAlunoService
{
public:
    using ErrorCallback = std::function<void(RestricaoAlunoError)>;
    using FindCallback = std::function<void(const models::RestricaoAluno &)>;
    using ListCallback = std::function<void(const std::vector<models::RestricaoAluno> &)>;
    using InstrutorListCallback = std::function<void(const std::vector<repositories::RestricaoParaInstrutor> &)>;

    RestricaoAlunoService(repositories::RestricaoAlunoRepository repository, repositories::TreinoRepository treinos);
    // Exactly one callback runs: complete for ADMIN/GESTOR, reduced for INSTRUTOR, or the error.
    void listar(const security::ValidatedAuthContext &actor, std::int64_t alunoId, ListCallback callback,
        InstrutorListCallback instrutorCallback, ErrorCallback errorCallback) const;
    void criar(const security::ValidatedAuthContext &actor, std::int64_t alunoId,
        const DadosRestricaoAluno &dados, FindCallback callback, ErrorCallback errorCallback) const;
    void atualizar(const security::ValidatedAuthContext &actor, std::int64_t alunoId, std::int64_t id,
        const DadosRestricaoAluno &dados, FindCallback callback, ErrorCallback errorCallback) const;
    void atualizarStatus(const security::ValidatedAuthContext &actor, std::int64_t alunoId, std::int64_t id,
        bool ativo, FindCallback callback, ErrorCallback errorCallback) const;

private:
    repositories::RestricaoAlunoRepository repository_;
    repositories::TreinoRepository treinos_;
};
}
