#pragma once

#include "traininghub/models/AlunoTreino.h"
#include "traininghub/models/Treino.h"
#include "traininghub/models/TreinoExercicio.h"
#include "traininghub/models/Exercicio.h"
#include <drogon/orm/DbClient.h>
#include <functional>
#include <optional>
#include <vector>

namespace traininghub::repositories
{
struct ContextoAtribuicaoAlunoTreino
{
    bool alunoExiste{};
    bool alunoElegivel{};
    bool treinoExiste{};
    bool treinoAtivo{};
    std::optional<std::int64_t> instrutorAluno;
    std::optional<std::int64_t> responsavelTreino;
    std::optional<std::int64_t> treinoAtual;
};
struct ExercicioDoTreino
{
    models::TreinoExercicio item;
    models::Exercicio exercicio;
};
struct TreinoAtribuido
{
    models::AlunoTreino atribuicao;
    models::Treino treino;
    std::vector<ExercicioDoTreino> exercicios;
};
struct ConsultaAlunoTreino
{
    std::optional<TreinoAtribuido> treino;
};

class AlunoTreinoRepository
{
public:
    using FindCallback = std::function<void(const std::optional<models::AlunoTreino> &)>;
    using ContextCallback = std::function<void(const ContextoAtribuicaoAlunoTreino &)>;
    using ConsultaCallback = std::function<void(const std::optional<ConsultaAlunoTreino> &)>;
    using ErrorCallback = drogon::orm::ExceptionCallback;
    explicit AlunoTreinoRepository(const drogon::orm::DbClientPtr &db);
    void verificarAtribuicao(std::int64_t academiaId, std::int64_t alunoId, std::int64_t treinoId,
        ContextCallback callback, ErrorCallback errorCallback) const;
    void atribuir(std::int64_t academiaId, std::int64_t alunoId, std::int64_t treinoId,
        std::optional<std::int64_t> instrutorAtor, std::int64_t usuarioAtor,
        FindCallback callback, ErrorCallback errorCallback) const;
    void buscarPorAluno(std::int64_t academiaId, std::int64_t alunoId,
        std::optional<std::int64_t> instrutorAtor, std::int64_t usuarioAtor,
        ConsultaCallback callback, ErrorCallback errorCallback) const;
    void buscarPorUsuario(std::int64_t academiaId, std::int64_t usuarioId,
        ConsultaCallback callback, ErrorCallback errorCallback) const;
private:
    void consultar(std::int64_t academiaId, std::int64_t identity, bool porUsuario,
        std::optional<std::int64_t> instrutorAtor, std::int64_t usuarioAtor,
        ConsultaCallback callback, ErrorCallback errorCallback) const;
    drogon::orm::DbClientPtr db_;
};
}
