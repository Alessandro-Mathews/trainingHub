#pragma once

#include "traininghub/models/RestricaoAluno.h"
#include <drogon/orm/DbClient.h>
#include <functional>
#include <optional>
#include <string>
#include <vector>

namespace traininghub::repositories
{
struct DadosRestricaoAluno
{
    std::string categoria;
    std::string grupoMuscular;
    std::optional<std::string> descricao;
};
struct AlunoParaRestricao
{
    bool elegivel{};
};
// Deliberately has no description, so the Instructor path cannot carry it.
struct RestricaoParaInstrutor
{
    std::int64_t id{};
    std::string categoria;
    std::string grupoMuscular;
};

class RestricaoAlunoRepository
{
public:
    using AlunoCallback = std::function<void(const std::optional<AlunoParaRestricao> &)>;
    using FindCallback = std::function<void(const std::optional<models::RestricaoAluno> &)>;
    using ListCallback = std::function<void(const std::optional<std::vector<models::RestricaoAluno>> &)>;
    using InstrutorListCallback = std::function<void(const std::optional<std::vector<RestricaoParaInstrutor>> &)>;
    using ErrorCallback = drogon::orm::ExceptionCallback;

    explicit RestricaoAlunoRepository(const drogon::orm::DbClientPtr &db);
    void verificarAluno(std::int64_t academiaId, std::int64_t alunoId,
        AlunoCallback callback, ErrorCallback errorCallback) const;
    void listarPorAluno(std::int64_t academiaId, std::int64_t alunoId,
        ListCallback callback, ErrorCallback errorCallback) const;
    void listarParaInstrutor(std::int64_t academiaId, std::int64_t alunoId,
        std::int64_t instrutorAtor, std::int64_t usuarioAtor,
        InstrutorListCallback callback, ErrorCallback errorCallback) const;
    void criar(std::int64_t academiaId, std::int64_t alunoId, std::int64_t usuarioAtor,
        const DadosRestricaoAluno &dados, FindCallback callback, ErrorCallback errorCallback) const;
    void atualizar(std::int64_t academiaId, std::int64_t alunoId, std::int64_t id, std::int64_t usuarioAtor,
        const DadosRestricaoAluno &dados, FindCallback callback, ErrorCallback errorCallback) const;
    void atualizarStatus(std::int64_t academiaId, std::int64_t alunoId, std::int64_t id, std::int64_t usuarioAtor,
        bool ativo, FindCallback callback, ErrorCallback errorCallback) const;

private:
    drogon::orm::DbClientPtr db_;
};
}
