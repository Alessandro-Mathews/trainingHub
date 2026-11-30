#include "traininghub/repositories/AlunoTreinoRepository.h"

#include <utility>

namespace traininghub::repositories
{
namespace
{
const std::string consistentTreino =
    "(t.responsavel_instrutor_id IS NULL OR EXISTS (SELECT 1 FROM instrutor ri "
    "JOIN usuario ru ON ru.id=ri.usuario_id WHERE ri.id=t.responsavel_instrutor_id AND ru.academia_id=t.academia_id))";
const std::string eligibleActor =
    "EXISTS (SELECT 1 FROM instrutor i JOIN usuario iu ON iu.id=i.usuario_id "
    "JOIN perfil ip ON ip.id=iu.perfil_id JOIN academia ia ON ia.id=iu.academia_id "
    "WHERE i.id=e.instrutor_ator AND iu.id=e.usuario_ator AND iu.academia_id=e.academia "
    "AND iu.ativo=1 AND ip.ativo=1 AND ip.nome='Instrutor' AND ia.ativo=1)";

models::AlunoTreino assignment(const drogon::orm::Row &row, bool projection)
{
    models::AlunoTreino value;
    value.id = row[projection ? "atribuicao_id" : "id"].as<std::int64_t>();
    value.alunoId = row["aluno_id"].as<std::int64_t>();
    value.treinoId = row["treino_id"].as<std::int64_t>();
    value.atribuidoEm = row["atribuido_em"].as<std::string>();
    if (value.id <= 0 || value.alunoId <= 0 || value.treinoId <= 0)
        throw drogon::orm::ConversionError("Invalid AlunoTreino identity");
    return value;
}

bool activity(const drogon::orm::Field &field)
{
    const auto value = field.as<int>();
    if (value != 0 && value != 1) throw drogon::orm::ConversionError("Invalid AlunoTreino activity");
    return value == 1;
}

ConsultaAlunoTreino projection(const drogon::orm::Result &rows)
{
    ConsultaAlunoTreino result;
    const auto &first = rows[0];
    if (first["atribuicao_id"].isNull()) return result;
    result.treino.emplace();
    auto &value = *result.treino;
    value.atribuicao = assignment(first, true);
    value.treino.id = first["treino_id"].as<std::int64_t>();
    value.treino.academiaId = first["treino_academia"].as<std::int64_t>();
    value.treino.nome = first["treino_nome"].as<std::string>();
    if (!first["treino_descricao"].isNull()) value.treino.descricao = first["treino_descricao"].as<std::string>();
    if (!first["responsavel_instrutor_id"].isNull())
        value.treino.responsavelInstrutorId = first["responsavel_instrutor_id"].as<std::int64_t>();
    value.treino.ativo = activity(first["treino_ativo"]);
    value.treino.criadoEm = first["treino_criado"].as<std::string>();
    for (const auto &row : rows)
    {
        if (row["item_id"].isNull()) continue;
        ExercicioDoTreino execution;
        auto &item = execution.item;
        item.id = row["item_id"].as<std::int64_t>();
        item.treinoId = value.treino.id;
        item.exercicioId = row["exercicio_id"].as<std::int64_t>();
        item.series = row["series"].as<std::int64_t>();
        item.repeticoes = row["repeticoes"].as<std::int64_t>();
        if (!row["descanso_segundos"].isNull()) item.descansoSegundos = row["descanso_segundos"].as<std::int64_t>();
        item.ordem = row["ordem"].as<std::int64_t>();
        item.criadoEm = row["item_criado"].as<std::string>();
        if (item.id <= 0 || item.exercicioId <= 0 || item.series <= 0 || item.repeticoes <= 0
            || item.ordem <= 0 || (item.descansoSegundos && *item.descansoSegundos < 0))
            throw drogon::orm::ConversionError("Invalid AlunoTreino execution");
        auto &exercise = execution.exercicio;
        exercise.id = item.exercicioId;
        exercise.academiaId = value.treino.academiaId;
        exercise.nome = row["exercicio_nome"].as<std::string>();
        if (!row["exercicio_descricao"].isNull()) exercise.descricao = row["exercicio_descricao"].as<std::string>();
        exercise.grupoMuscular = row["grupo_muscular"].as<std::string>();
        exercise.ativo = activity(row["exercicio_ativo"]);
        exercise.criadoEm = row["exercicio_criado"].as<std::string>();
        value.exercicios.push_back(std::move(execution));
    }
    return result;
}
}

AlunoTreinoRepository::AlunoTreinoRepository(const drogon::orm::DbClientPtr &db) : db_(db) {}

void AlunoTreinoRepository::verificarAtribuicao(std::int64_t academiaId, std::int64_t alunoId, std::int64_t treinoId,
    ContextCallback callback, ErrorCallback errorCallback) const
{
    db_->execSqlAsync(
        "SELECT al.id AS aluno_id,al.instrutor_id, "
        "COALESCE(u.ativo=1 AND p.ativo=1 AND p.nome='Aluno' AND a.ativo=1,0) AS elegivel, "
        "t.id AS treino_id,t.ativo,t.responsavel_instrutor_id,at.treino_id AS treino_atual "
        "FROM (SELECT 1) seed LEFT JOIN aluno al ON al.id=? AND EXISTS "
        "(SELECT 1 FROM usuario au WHERE au.id=al.usuario_id AND au.academia_id=?) "
        "LEFT JOIN usuario u ON u.id=al.usuario_id LEFT JOIN perfil p ON p.id=u.perfil_id "
        "LEFT JOIN academia a ON a.id=u.academia_id LEFT JOIN treino t ON t.id=? AND t.academia_id=? AND "
        + consistentTreino + " LEFT JOIN aluno_treino at ON at.aluno_id=al.id",
        [callback = std::move(callback), errorCallback](const drogon::orm::Result &rows)
        {
            ContextoAtribuicaoAlunoTreino value;
            try
            {
                const auto &row = rows[0];
                value.alunoExiste = !row["aluno_id"].isNull();
                value.alunoElegivel = row["elegivel"].as<int>() == 1;
                value.treinoExiste = !row["treino_id"].isNull();
                if (value.treinoExiste) value.treinoAtivo = activity(row["ativo"]);
                if (!row["instrutor_id"].isNull()) value.instrutorAluno = row["instrutor_id"].as<std::int64_t>();
                if (!row["responsavel_instrutor_id"].isNull()) value.responsavelTreino = row["responsavel_instrutor_id"].as<std::int64_t>();
                if (!row["treino_atual"].isNull()) value.treinoAtual = row["treino_atual"].as<std::int64_t>();
            }
            catch (...)
            {
                errorCallback(drogon::orm::ConversionError("Failed to map AlunoTreino eligibility"));
                return;
            }
            callback(value);
        }, errorCallback, alunoId, academiaId, treinoId, academiaId);
}

void AlunoTreinoRepository::atribuir(std::int64_t academiaId, std::int64_t alunoId, std::int64_t treinoId,
    std::optional<std::int64_t> instrutorAtor, std::int64_t usuarioAtor,
    FindCallback callback, ErrorCallback errorCallback) const
{
    // Every guard and the historical exception use the effective UPSERT state.
    db_->execSqlAsync(
        "WITH entrada(academia,aluno,treino,instrutor_ator,usuario_ator) AS (VALUES (?,?,?,?,?)) "
        "INSERT INTO aluno_treino(id,aluno_id,treino_id) "
        "SELECT (SELECT atual.id FROM aluno_treino atual WHERE atual.aluno_id=al.id),al.id,t.id FROM entrada e "
        "JOIN aluno al ON al.id=e.aluno JOIN usuario u ON u.id=al.usuario_id "
        "JOIN perfil p ON p.id=u.perfil_id JOIN academia a ON a.id=u.academia_id "
        "JOIN treino t ON t.id=e.treino AND t.academia_id=e.academia "
        "WHERE u.academia_id=e.academia AND t.academia_id=u.academia_id "
        "AND u.ativo=1 AND p.ativo=1 AND p.nome='Aluno' AND a.ativo=1 AND " + consistentTreino
        + " AND (t.ativo=1 OR EXISTS (SELECT 1 FROM aluno_treino atual "
        "WHERE atual.aluno_id=al.id AND atual.treino_id=t.id)) "
        "AND (e.instrutor_ator IS NULL OR (al.instrutor_id=e.instrutor_ator "
        "AND t.responsavel_instrutor_id=e.instrutor_ator AND " + eligibleActor + ")) "
        "ON CONFLICT(aluno_id) DO UPDATE SET treino_id=excluded.treino_id,atribuido_em=CASE "
        "WHEN aluno_treino.treino_id=excluded.treino_id THEN aluno_treino.atribuido_em ELSE CURRENT_TIMESTAMP END "
        "RETURNING id,aluno_id,treino_id,atribuido_em",
        [callback = std::move(callback), errorCallback](const drogon::orm::Result &rows)
        {
            std::optional<models::AlunoTreino> value;
            try { if (!rows.empty()) value = assignment(rows[0], false); }
            catch (...)
            {
                errorCallback(drogon::orm::ConversionError("Failed to map AlunoTreino write"));
                return;
            }
            callback(value);
        }, errorCallback, academiaId, alunoId, treinoId, instrutorAtor, usuarioAtor);
}

void AlunoTreinoRepository::buscarPorAluno(std::int64_t academiaId, std::int64_t alunoId,
    std::optional<std::int64_t> instrutorAtor, std::int64_t usuarioAtor,
    ConsultaCallback callback, ErrorCallback errorCallback) const
{
    consultar(academiaId, alunoId, false, instrutorAtor, usuarioAtor, std::move(callback), std::move(errorCallback));
}

void AlunoTreinoRepository::buscarPorUsuario(std::int64_t academiaId, std::int64_t usuarioId,
    ConsultaCallback callback, ErrorCallback errorCallback) const
{
    consultar(academiaId, usuarioId, true, std::nullopt, usuarioId, std::move(callback), std::move(errorCallback));
}

void AlunoTreinoRepository::consultar(std::int64_t academiaId, std::int64_t identity, bool porUsuario,
    std::optional<std::int64_t> instrutorAtor, std::int64_t usuarioAtor,
    ConsultaCallback callback, ErrorCallback errorCallback) const
{
    // Owner selection, current assignment, workout and execution share one read snapshot.
    const std::string identityCondition = porUsuario ? "u.id=e.identidade" : "al.id=e.identidade";
    db_->execSqlAsync(
        "WITH entrada(academia,identidade,instrutor_ator,usuario_ator) AS (VALUES (?,?,?,?)) "
        "SELECT at.id AS atribuicao_id,al.id AS aluno_id,t.id AS treino_id,at.atribuido_em, "
        "t.academia_id AS treino_academia,t.nome AS treino_nome,t.descricao AS treino_descricao, "
        "t.ativo AS treino_ativo,t.criado_em AS treino_criado,t.responsavel_instrutor_id, "
        "r.id AS item_id,r.exercicio_id,r.series,r.repeticoes,r.descanso_segundos,r.ordem,r.criado_em AS item_criado, "
        "x.nome AS exercicio_nome,x.descricao AS exercicio_descricao,x.grupo_muscular,x.ativo AS exercicio_ativo, "
        "x.criado_em AS exercicio_criado FROM entrada e JOIN aluno al JOIN usuario u ON u.id=al.usuario_id "
        "LEFT JOIN aluno_treino at ON at.aluno_id=al.id "
        "LEFT JOIN treino t ON t.id=at.treino_id AND t.academia_id=u.academia_id AND " + consistentTreino
        + " LEFT JOIN treino_exercicio r ON r.treino_id=t.id AND EXISTS "
        "(SELECT 1 FROM exercicio local WHERE local.id=r.exercicio_id AND local.academia_id=t.academia_id) "
        "LEFT JOIN exercicio x ON x.id=r.exercicio_id AND x.academia_id=t.academia_id "
        "WHERE " + identityCondition + " AND u.academia_id=e.academia "
        "AND (e.instrutor_ator IS NULL OR (al.instrutor_id=e.instrutor_ator AND " + eligibleActor + ")) "
        "ORDER BY r.ordem ASC,r.id ASC",
        [callback = std::move(callback), errorCallback](const drogon::orm::Result &rows)
        {
            std::optional<ConsultaAlunoTreino> value;
            try
            {
                if (!rows.empty() && (rows[0]["atribuicao_id"].isNull() || !rows[0]["treino_id"].isNull()))
                    value = projection(rows);
            }
            catch (...)
            {
                errorCallback(drogon::orm::ConversionError("Failed to map AlunoTreino projection"));
                return;
            }
            callback(value);
        }, errorCallback, academiaId, identity, instrutorAtor, usuarioAtor);
}
}
