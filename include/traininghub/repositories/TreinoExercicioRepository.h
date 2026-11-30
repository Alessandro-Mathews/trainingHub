#pragma once

#include "traininghub/models/TreinoExercicio.h"
#include <drogon/orm/DbClient.h>
#include <functional>
#include <vector>

namespace traininghub::repositories
{
struct DadosTreinoExercicio
{
    std::int64_t exercicioId{};
    std::int64_t series{};
    std::int64_t repeticoes{};
    std::optional<std::int64_t> descansoSegundos;
    std::int64_t ordem{};
};

class TreinoExercicioRepository
{
public:
    using FindCallback = std::function<void(const std::optional<models::TreinoExercicio> &)>;
    using ListCallback = std::function<void(const std::optional<std::vector<models::TreinoExercicio>> &)>;
    using RemoveCallback = std::function<void(bool)>;
    using ErrorCallback = drogon::orm::ExceptionCallback;

    explicit TreinoExercicioRepository(const drogon::orm::DbClientPtr &db);
    void criar(std::int64_t academiaId, std::int64_t treinoId, const DadosTreinoExercicio &dados,
        std::optional<std::int64_t> instrutorAtor, FindCallback callback, ErrorCallback errorCallback) const;
    void listarPorTreino(std::int64_t academiaId, std::int64_t treinoId,
        ListCallback callback, ErrorCallback errorCallback) const;
    void buscarPorId(std::int64_t academiaId, std::int64_t treinoId, std::int64_t itemId,
        FindCallback callback, ErrorCallback errorCallback) const;
    void atualizar(std::int64_t academiaId, std::int64_t treinoId, std::int64_t itemId,
        const DadosTreinoExercicio &dados, std::optional<std::int64_t> instrutorAtor,
        FindCallback callback, ErrorCallback errorCallback) const;
    void remover(std::int64_t academiaId, std::int64_t treinoId, std::int64_t itemId,
        std::optional<std::int64_t> instrutorAtor, RemoveCallback callback, ErrorCallback errorCallback) const;
private:
    drogon::orm::DbClientPtr db_;
};
}
