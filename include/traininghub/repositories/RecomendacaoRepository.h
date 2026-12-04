#pragma once

#include "traininghub/models/AlunoTreino.h"
#include "traininghub/models/Recomendacao.h"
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

// TH-58: resultado de uma escrita sobre recomendacoes salvas.
enum class EstadoRecomendacao
{
    Ok,
    NaoEncontrada,          // recomendacao ou Aluno inexistente, de outro tenant ou sem vinculo
    ItemNaoEncontrado,
    ExercicioNaoEncontrado, // exercicio inexistente ou de outro tenant
    NaoRascunho,            // status ja decidido
    AlunoInelegivel,
    Vazia,                  // aprovacao sem itens
    ExercicioInativo,
    ExercicioRestrito,      // grupo com restricao ativa do Aluno
    DiaInvalido,            // dia da ordem maior que dias_por_semana
    Repetido,               // exercicio ou ordem ja usados na recomendacao
    Conflito,               // condicao perdida na escrita
    SemRecomendacao         // motor sem resultado; nada foi gravado
};

struct ResultadoRecomendacao
{
    EstadoRecomendacao estado{EstadoRecomendacao::Ok};
    std::optional<models::Recomendacao> recomendacao;
    std::optional<optimization::ResultadoMotor> motor;   // salvar: resultado calculado
    std::optional<models::AlunoTreino> atribuicao;       // aprovar: atribuicao efetiva
};

// Aluno com vinculo atual a um Instrutor (GET /api/me/alunos).
struct AlunoVinculado
{
    std::int64_t id{};
    std::string nome;
    bool elegivel{};
};

struct AjusteItemRecomendacao
{
    std::int64_t exercicioId{};
    std::int64_t series{};
    std::int64_t repeticoes{};
    std::optional<std::int64_t> descansoSegundos;
    std::int64_t ordem{};
};

class RecomendacaoRepository
{
public:
    using DadosCallback = std::function<void(const std::optional<DadosRecomendacao> &)>;
    using ResultadoCallback = std::function<void(const ResultadoRecomendacao &)>;
    using ListCallback = std::function<void(const std::optional<std::vector<models::Recomendacao>> &)>;
    using FindCallback = std::function<void(const std::optional<models::Recomendacao> &)>;
    using AllCallback = std::function<void(const std::vector<models::Recomendacao> &)>;
    using AlunosCallback = std::function<void(const std::vector<AlunoVinculado> &)>;
    // Executado dentro da transacao de salvar; pode lancar excecao (vira erro interno).
    using Calcular = std::function<optimization::ResultadoMotor(const DadosRecomendacao &)>;
    using ErrorCallback = drogon::orm::ExceptionCallback;
    explicit RecomendacaoRepository(const drogon::orm::DbClientPtr &db);
    // nullopt: Aluno inexistente, de outra academia ou, para um Instrutor, sem vinculo atual
    // ou com Instrutor inelegivel. O tenant e o vinculo sao repetidos no proprio SQL.
    void carregar(std::int64_t academiaId, std::int64_t alunoId, std::optional<std::int64_t> instrutorAtor,
        std::int64_t usuarioAtor, DadosCallback callback, ErrorCallback errorCallback) const;

    // TH-58. Em todas: instrutorAtor preenchido exige vinculo atual com o Aluno e Instrutor elegivel.
    // Leitura, motor e gravacao do rascunho em uma unica transacao IMMEDIATE.
    void salvar(std::int64_t academiaId, std::int64_t alunoId, std::optional<std::int64_t> instrutorAtor,
        std::int64_t usuarioAtor, std::int64_t diasPorSemana, std::int64_t exerciciosPorDia,
        const std::string &gruposAlvo, Calcular calcular, ResultadoCallback callback,
        ErrorCallback errorCallback) const;
    void listarPorAluno(std::int64_t academiaId, std::int64_t alunoId, std::optional<std::int64_t> instrutorAtor,
        std::int64_t usuarioAtor, ListCallback callback, ErrorCallback errorCallback) const;
    // Recomendacoes visiveis: toda a academia ou, para um Instrutor, so as de Alunos vinculados.
    void listar(std::int64_t academiaId, const std::optional<std::string> &status,
        std::optional<std::int64_t> instrutorAtor, std::int64_t usuarioAtor,
        AllCallback callback, ErrorCallback errorCallback) const;
    void listarAlunosDoInstrutor(std::int64_t academiaId, std::int64_t instrutorAtor, std::int64_t usuarioAtor,
        AlunosCallback callback, ErrorCallback errorCallback) const;
    void buscar(std::int64_t academiaId, std::int64_t id, std::optional<std::int64_t> instrutorAtor,
        std::int64_t usuarioAtor, FindCallback callback, ErrorCallback errorCallback) const;
    void ajustarItem(std::int64_t academiaId, std::int64_t id, std::int64_t itemId,
        std::optional<std::int64_t> instrutorAtor, std::int64_t usuarioAtor, const AjusteItemRecomendacao &ajuste,
        ResultadoCallback callback, ErrorCallback errorCallback) const;
    void removerItem(std::int64_t academiaId, std::int64_t id, std::int64_t itemId,
        std::optional<std::int64_t> instrutorAtor, std::int64_t usuarioAtor,
        ResultadoCallback callback, ErrorCallback errorCallback) const;
    // Revalida tudo, cria o treino, copia a composicao, atribui ao Aluno e marca APROVADA
    // em uma unica transacao IMMEDIATE. nome vazio: nome automatico.
    void aprovar(std::int64_t academiaId, std::int64_t id, std::optional<std::int64_t> instrutorAtor,
        std::int64_t usuarioAtor, const std::optional<std::string> &nome,
        ResultadoCallback callback, ErrorCallback errorCallback) const;
    void rejeitar(std::int64_t academiaId, std::int64_t id, std::optional<std::int64_t> instrutorAtor,
        std::int64_t usuarioAtor, const std::optional<std::string> &motivo,
        ResultadoCallback callback, ErrorCallback errorCallback) const;
    // TH-68: exclusao fisica de um RASCUNHO e dos seus itens em uma unica transacao IMMEDIATE.
    // NaoEncontrada: inexistente ou inacessivel; NaoRascunho: ja decidida.
    void excluir(std::int64_t academiaId, std::int64_t id, std::optional<std::int64_t> instrutorAtor,
        std::int64_t usuarioAtor, ResultadoCallback callback, ErrorCallback errorCallback) const;
private:
    drogon::orm::DbClientPtr db_;
};
}
