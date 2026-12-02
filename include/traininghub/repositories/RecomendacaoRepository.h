#pragma once

#include "traininghub/optimization/RecomendacaoModelo.h"

#include <drogon/orm/DbClient.h>
#include <functional>
#include <optional>
#include <string>
#include <vector>

namespace traininghub::repositories
{
// Dados de entrada do motor, lidos em um unico statement (um snapshot).
struct DadosRecomendacao
{
    bool alunoElegivel{};
    std::vector<optimization::ExercicioCandidato> exercicios; // ativos da academia
    std::vector<std::string> gruposRestritos;                 // restricoes ativas, sem repeticao
};

class RecomendacaoRepository
{
public:
    using DadosCallback = std::function<void(const std::optional<DadosRecomendacao> &)>;
    using ErrorCallback = drogon::orm::ExceptionCallback;
    explicit RecomendacaoRepository(const drogon::orm::DbClientPtr &db);
    // nullopt: Aluno inexistente, de outra academia ou, para um Instrutor, sem vinculo atual
    // ou com Instrutor inelegivel. O tenant e o vinculo sao repetidos no proprio SQL.
    void carregar(std::int64_t academiaId, std::int64_t alunoId, std::optional<std::int64_t> instrutorAtor,
        std::int64_t usuarioAtor, DadosCallback callback, ErrorCallback errorCallback) const;
private:
    drogon::orm::DbClientPtr db_;
};
}
