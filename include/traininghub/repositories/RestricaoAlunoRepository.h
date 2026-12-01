#pragma once

#include "traininghub/models/RestricaoAluno.h"
#include <drogon/orm/DbClient.h>
#include <functional>
#include <optional>
#include <vector>

namespace traininghub::repositories
{
class RestricaoAlunoRepository
{
public:
    using ListCallback = std::function<void(const std::vector<models::RestricaoAluno>&)>;
    using FindCallback = std::function<void(const std::optional<models::RestricaoAluno>&)>;
    using ErrorCallback = drogon::orm::ExceptionCallback;
    explicit RestricaoAlunoRepository(const drogon::orm::DbClientPtr& db) : db_(db) {}
    void listar(std::int64_t academiaId, std::int64_t alunoId, ListCallback, ErrorCallback) const;
    void criar(std::int64_t academiaId, models::RestricaoAluno value, FindCallback, ErrorCallback) const;
    void atualizar(std::int64_t academiaId, models::RestricaoAluno value, FindCallback, ErrorCallback) const;
    void desativar(std::int64_t academiaId, std::int64_t alunoId, std::int64_t id, FindCallback, ErrorCallback) const;
private:
    drogon::orm::DbClientPtr db_;
};
}
