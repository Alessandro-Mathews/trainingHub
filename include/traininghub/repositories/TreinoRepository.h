#pragma once

#include "traininghub/models/Treino.h"

#include <drogon/orm/DbClient.h>
#include <functional>
#include <vector>

namespace traininghub::repositories
{
struct InstrutorParaTreino
{
    std::int64_t id{};
    bool elegivel{};
};

class TreinoRepository
{
public:
    using FindCallback = std::function<void(const std::optional<models::Treino> &)>;
    using ListCallback = std::function<void(const std::vector<models::Treino> &)>;
    using InstrutorCallback = std::function<void(const std::optional<InstrutorParaTreino> &)>;
    using ErrorCallback = drogon::orm::ExceptionCallback;

    explicit TreinoRepository(const drogon::orm::DbClientPtr &db);
    void criar(std::int64_t academiaId, const std::string &nome,
        const std::optional<std::string> &descricao, std::optional<std::int64_t> responsavel,
        FindCallback callback, ErrorCallback errorCallback) const;
    void listarPorAcademia(std::int64_t academiaId, ListCallback callback, ErrorCallback errorCallback) const;
    void buscarPorId(std::int64_t academiaId, std::int64_t id,
        FindCallback callback, ErrorCallback errorCallback) const;
    void atualizar(std::int64_t academiaId, std::int64_t id, const std::string &nome,
        const std::optional<std::string> &descricao, std::optional<std::int64_t> responsavel,
        std::optional<std::int64_t> instrutorAtor, FindCallback callback, ErrorCallback errorCallback) const;
    void atualizarStatus(std::int64_t academiaId, std::int64_t id, bool ativo,
        std::optional<std::int64_t> instrutorAtor, FindCallback callback, ErrorCallback errorCallback) const;
    void buscarInstrutor(std::int64_t academiaId, std::int64_t instrutorId,
        InstrutorCallback callback, ErrorCallback errorCallback) const;
    void buscarInstrutorPorUsuario(std::int64_t academiaId, std::int64_t usuarioId,
        InstrutorCallback callback, ErrorCallback errorCallback) const;

private:
    drogon::orm::DbClientPtr db_;
};
}
