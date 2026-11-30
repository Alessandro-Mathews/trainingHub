#include "traininghub/repositories/TreinoExercicioRepository.h"

#include <utility>

namespace traininghub::repositories
{
namespace
{
const std::string columns = "id,treino_id,exercicio_id,series,repeticoes,descanso_segundos,ordem,criado_em";
const std::string consistentParent =
    "(t.responsavel_instrutor_id IS NULL OR EXISTS (SELECT 1 FROM instrutor i "
    "JOIN usuario u ON u.id=i.usuario_id WHERE i.id=t.responsavel_instrutor_id AND u.academia_id=t.academia_id))";
const std::string parentCondition = "t.id=e.treino AND t.academia_id=e.academia AND " + consistentParent;
const std::string ownerCondition =
    "(e.instrutor_ator IS NULL OR (t.responsavel_instrutor_id=e.instrutor_ator AND EXISTS "
    "(SELECT 1 FROM instrutor i JOIN usuario u ON u.id=i.usuario_id JOIN perfil p ON p.id=u.perfil_id "
    "JOIN academia a ON a.id=u.academia_id WHERE i.id=e.instrutor_ator AND u.academia_id=e.academia "
    "AND u.ativo=1 AND p.ativo=1 AND p.nome='Instrutor' AND a.ativo=1)))";

models::TreinoExercicio fromRow(const drogon::orm::Row &row)
{
    models::TreinoExercicio value;
    value.id = row["id"].as<std::int64_t>();
    value.treinoId = row["treino_id"].as<std::int64_t>();
    value.exercicioId = row["exercicio_id"].as<std::int64_t>();
    value.series = row["series"].as<std::int64_t>();
    value.repeticoes = row["repeticoes"].as<std::int64_t>();
    if (!row["descanso_segundos"].isNull()) value.descansoSegundos = row["descanso_segundos"].as<std::int64_t>();
    value.ordem = row["ordem"].as<std::int64_t>();
    value.criadoEm = row["criado_em"].as<std::string>();
    if (value.id <= 0 || value.treinoId <= 0 || value.exercicioId <= 0 || value.series <= 0
        || value.repeticoes <= 0 || value.ordem <= 0 || (value.descansoSegundos && *value.descansoSegundos < 0))
        throw drogon::orm::ConversionError("Invalid TreinoExercicio persisted domain");
    return value;
}

auto mapOne(TreinoExercicioRepository::FindCallback callback, TreinoExercicioRepository::ErrorCallback errorCallback)
{
    return [callback = std::move(callback), errorCallback](const drogon::orm::Result &result)
    {
        std::optional<models::TreinoExercicio> value;
        try { if (!result.empty()) value = fromRow(result[0]); }
        catch (...)
        {
            errorCallback(drogon::orm::ConversionError("Failed to map TreinoExercicio result"));
            return;
        }
        callback(value);
    };
}
}

TreinoExercicioRepository::TreinoExercicioRepository(const drogon::orm::DbClientPtr &db) : db_(db) {}

void TreinoExercicioRepository::criar(std::int64_t academiaId, std::int64_t treinoId,
    const DadosTreinoExercicio &dados, std::optional<std::int64_t> instrutorAtor,
    FindCallback callback, ErrorCallback errorCallback) const
{
    // References, activity and ownership participate in the INSERT's effective state.
    db_->execSqlAsync(
        "WITH entrada(academia,treino,exercicio,series,repeticoes,descanso,ordem,instrutor_ator) AS (VALUES (?,?,?,?,?,?,?,?)) "
        "INSERT INTO treino_exercicio(treino_id,exercicio_id,series,repeticoes,descanso_segundos,ordem) "
        "SELECT t.id,x.id,e.series,e.repeticoes,e.descanso,e.ordem FROM entrada e "
        "JOIN treino t ON " + parentCondition + " JOIN exercicio x ON x.id=e.exercicio "
        "AND x.academia_id=t.academia_id WHERE " + ownerCondition + " AND x.ativo=1 RETURNING " + columns,
        mapOne(std::move(callback), errorCallback), errorCallback,
        academiaId, treinoId, dados.exercicioId, dados.series, dados.repeticoes, dados.descansoSegundos, dados.ordem, instrutorAtor);
}

void TreinoExercicioRepository::listarPorTreino(std::int64_t academiaId, std::int64_t treinoId,
    ListCallback callback, ErrorCallback errorCallback) const
{
    // A single snapshot distinguishes a missing parent from an empty local composition.
    db_->execSqlAsync(
        "SELECT r.id,r.treino_id,r.exercicio_id,r.series,r.repeticoes,r.descanso_segundos,r.ordem,r.criado_em "
        "FROM treino t LEFT JOIN treino_exercicio r ON r.treino_id=t.id AND EXISTS "
        "(SELECT 1 FROM exercicio x WHERE x.id=r.exercicio_id AND x.academia_id=t.academia_id) "
        "WHERE t.id=? AND t.academia_id=? AND " + consistentParent + " ORDER BY r.ordem ASC,r.id ASC",
        [callback = std::move(callback), errorCallback](const drogon::orm::Result &result)
        {
            std::optional<std::vector<models::TreinoExercicio>> values;
            try
            {
                if (!result.empty())
                {
                    values.emplace();
                    for (const auto &row : result) if (!row["id"].isNull()) values->push_back(fromRow(row));
                }
            }
            catch (...)
            {
                errorCallback(drogon::orm::ConversionError("Failed to map TreinoExercicio list"));
                return;
            }
            callback(values);
        }, errorCallback, treinoId, academiaId);
}

void TreinoExercicioRepository::buscarPorId(std::int64_t academiaId, std::int64_t treinoId,
    std::int64_t itemId, FindCallback callback, ErrorCallback errorCallback) const
{
    db_->execSqlAsync(
        "SELECT r.id,r.treino_id,r.exercicio_id,r.series,r.repeticoes,r.descanso_segundos,r.ordem,r.criado_em "
        "FROM treino_exercicio r JOIN treino t ON t.id=r.treino_id "
        "JOIN exercicio x ON x.id=r.exercicio_id AND x.academia_id=t.academia_id "
        "WHERE r.id=? AND r.treino_id=? AND t.academia_id=? AND " + consistentParent,
        mapOne(std::move(callback), errorCallback), errorCallback, itemId, treinoId, academiaId);
}

void TreinoExercicioRepository::atualizar(std::int64_t academiaId, std::int64_t treinoId, std::int64_t itemId,
    const DadosTreinoExercicio &dados, std::optional<std::int64_t> instrutorAtor,
    FindCallback callback, ErrorCallback errorCallback) const
{
    // Historical retention compares against the row at the effective UPDATE, never a pre-read.
    db_->execSqlAsync(
        "WITH entrada(academia,treino,item,exercicio,series,repeticoes,descanso,ordem,instrutor_ator) "
        "AS (VALUES (?,?,?,?,?,?,?,?,?)) UPDATE treino_exercicio "
        "SET exercicio_id=e.exercicio,series=e.series,repeticoes=e.repeticoes,descanso_segundos=e.descanso,ordem=e.ordem "
        "FROM entrada e WHERE treino_exercicio.id=e.item AND treino_exercicio.treino_id=e.treino AND EXISTS "
        "(SELECT 1 FROM treino t JOIN exercicio x ON x.id=e.exercicio AND x.academia_id=t.academia_id "
        "JOIN exercicio previous ON previous.id=treino_exercicio.exercicio_id AND previous.academia_id=t.academia_id "
        "WHERE " + parentCondition + " AND " + ownerCondition
        + " AND (treino_exercicio.exercicio_id=e.exercicio OR x.ativo=1)) RETURNING " + columns,
        mapOne(std::move(callback), errorCallback), errorCallback,
        academiaId, treinoId, itemId, dados.exercicioId, dados.series, dados.repeticoes, dados.descansoSegundos, dados.ordem, instrutorAtor);
}

void TreinoExercicioRepository::remover(std::int64_t academiaId, std::int64_t treinoId, std::int64_t itemId,
    std::optional<std::int64_t> instrutorAtor, RemoveCallback callback, ErrorCallback errorCallback) const
{
    db_->execSqlAsync(
        "WITH entrada(academia,treino,item,instrutor_ator) AS (VALUES (?,?,?,?)) "
        "DELETE FROM treino_exercicio WHERE id=(SELECT item FROM entrada) AND treino_id=(SELECT treino FROM entrada) "
        "AND EXISTS (SELECT 1 FROM entrada e JOIN treino t ON " + parentCondition
        + " JOIN exercicio x ON x.id=treino_exercicio.exercicio_id AND x.academia_id=t.academia_id "
        "WHERE " + ownerCondition + ") RETURNING id",
        [callback = std::move(callback)](const drogon::orm::Result &result) { callback(!result.empty()); },
        errorCallback, academiaId, treinoId, itemId, instrutorAtor);
}
}
