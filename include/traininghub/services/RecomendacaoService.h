#pragma once

#include "traininghub/models/AlunoTreino.h"
#include "traininghub/models/Recomendacao.h"
#include "traininghub/optimization/RecomendacaoModelo.h"
#include "traininghub/repositories/RecomendacaoRepository.h"
#include "traininghub/repositories/TreinoRepository.h"
#include "traininghub/security/ValidatedAuthContext.h"

namespace traininghub::services
{
enum class RecomendacaoError
{
    InvalidInput, Unauthorized, Forbidden, NotFound, IneligibleAluno, Internal,
    // TH-58
    ItemNotFound, ExercicioNotFound, InactiveExercicio, RestrictedExercicio, EmptyRecomendacao,
    InvalidDay, NotDraft, Duplicate, Conflict
};

struct ParametrosRecomendacao
{
    std::int64_t diasPorSemana{};
    std::int64_t exerciciosPorDia{};
    // nullopt: os onze grupos canonicos.
    std::optional<std::vector<std::string>> gruposAlvo;
};

struct RecomendacaoGerada
{
    std::int64_t alunoId{};
    int diasPorSemana{};
    int exerciciosPorDia{};
    std::vector<std::string> gruposAlvo;
    optimization::ResultadoMotor resultado;
};

// TH-58: salva preenchida quando o rascunho foi gravado; senao, gerada traz o motivo do motor.
struct RecomendacaoSalva
{
    std::optional<models::Recomendacao> salva;
    RecomendacaoGerada gerada;
};

struct RecomendacaoAprovada
{
    models::Recomendacao recomendacao;
    models::AlunoTreino atribuicao;
};

class RecomendacaoService
{
public:
    using Callback = std::function<void(const RecomendacaoGerada &)>;
    using SalvaCallback = std::function<void(const RecomendacaoSalva &)>;
    using FindCallback = std::function<void(const models::Recomendacao &)>;
    using ListCallback = std::function<void(const std::vector<models::Recomendacao> &)>;
    using AlunosCallback = std::function<void(const std::vector<repositories::AlunoVinculado> &)>;
    using AprovadaCallback = std::function<void(const RecomendacaoAprovada &)>;
    using DoneCallback = std::function<void()>;
    using ErrorCallback = std::function<void(RecomendacaoError)>;
    RecomendacaoService(repositories::RecomendacaoRepository repository, repositories::TreinoRepository treinos);
    // Calcula sob demanda; nada e gravado.
    void gerar(const security::ValidatedAuthContext &actor, std::int64_t alunoId,
        const ParametrosRecomendacao &parametros, Callback callback, ErrorCallback errorCallback) const;

    // TH-58
    void salvar(const security::ValidatedAuthContext &actor, std::int64_t alunoId,
        const ParametrosRecomendacao &parametros, SalvaCallback callback, ErrorCallback errorCallback) const;
    void listar(const security::ValidatedAuthContext &actor, const std::optional<std::string> &status,
        ListCallback callback, ErrorCallback errorCallback) const;
    void listarPorAluno(const security::ValidatedAuthContext &actor, std::int64_t alunoId,
        ListCallback callback, ErrorCallback errorCallback) const;
    void buscar(const security::ValidatedAuthContext &actor, std::int64_t id,
        FindCallback callback, ErrorCallback errorCallback) const;
    void ajustarItem(const security::ValidatedAuthContext &actor, std::int64_t id, std::int64_t itemId,
        const repositories::AjusteItemRecomendacao &ajuste, FindCallback callback, ErrorCallback errorCallback) const;
    void removerItem(const security::ValidatedAuthContext &actor, std::int64_t id, std::int64_t itemId,
        DoneCallback callback, ErrorCallback errorCallback) const;
    void aprovar(const security::ValidatedAuthContext &actor, std::int64_t id, const std::optional<std::string> &nome,
        AprovadaCallback callback, ErrorCallback errorCallback) const;
    void rejeitar(const security::ValidatedAuthContext &actor, std::int64_t id,
        const std::optional<std::string> &motivo, FindCallback callback, ErrorCallback errorCallback) const;
    // TH-68: exclui um RASCUNHO e seus itens; decidida -> NotDraft.
    void excluir(const security::ValidatedAuthContext &actor, std::int64_t id,
        DoneCallback callback, ErrorCallback errorCallback) const;
    // Somente INSTRUTOR elegivel: Alunos com vinculo atual.
    void listarAlunosVinculados(const security::ValidatedAuthContext &actor,
        AlunosCallback callback, ErrorCallback errorCallback) const;
private:
    using ActorCallback = std::function<void(std::optional<std::int64_t>)>;
    void comInstrutor(const security::ValidatedAuthContext &actor, ActorCallback callback,
        ErrorCallback errorCallback) const;
    repositories::RecomendacaoRepository repository_;
    repositories::TreinoRepository treinos_;
};
}
