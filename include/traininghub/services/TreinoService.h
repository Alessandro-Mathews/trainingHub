#pragma once

#include "traininghub/repositories/TreinoRepository.h"
#include "traininghub/security/ValidatedAuthContext.h"

namespace traininghub::services
{
enum class TreinoError
{
    InvalidInput, Unauthorized, Forbidden, NotFound, InstrutorNotFound,
    IneligibleInstrutor, RelationshipConflict, Internal
};

struct DadosTreino
{
    std::string nome;
    std::optional<std::string> descricao;
    std::optional<std::int64_t> responsavelInstrutorId;
};

class TreinoService
{
public:
    using ErrorCallback = std::function<void(TreinoError)>;
    using FindCallback = std::function<void(const models::Treino &)>;
    using ListCallback = repositories::TreinoRepository::ListCallback;

    explicit TreinoService(repositories::TreinoRepository repository);
    void criar(const security::ValidatedAuthContext &actor, const DadosTreino &dados,
        FindCallback callback, ErrorCallback errorCallback) const;
    void listarPorAcademia(const security::ValidatedAuthContext &actor,
        ListCallback callback, ErrorCallback errorCallback) const;
    void buscarPorId(const security::ValidatedAuthContext &actor, std::int64_t id,
        FindCallback callback, ErrorCallback errorCallback) const;
    void atualizar(const security::ValidatedAuthContext &actor, std::int64_t id,
        const DadosTreino &dados, FindCallback callback, ErrorCallback errorCallback) const;
    void atualizarStatus(const security::ValidatedAuthContext &actor, std::int64_t id, bool ativo,
        FindCallback callback, ErrorCallback errorCallback) const;

private:
    using ActorCallback = std::function<void(std::optional<std::int64_t>)>;
    void comInstrutorDoAtor(const security::ValidatedAuthContext &actor,
        ActorCallback callback, ErrorCallback errorCallback) const;
    void validarResponsavel(std::int64_t academiaId, std::optional<std::int64_t> id,
        std::function<void()> callback, ErrorCallback errorCallback) const;
    repositories::TreinoRepository repository_;
};
}
