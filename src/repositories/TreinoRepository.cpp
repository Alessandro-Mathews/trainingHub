#include "traininghub/repositories/TreinoRepository.h"

#include <utility>

namespace traininghub::repositories
{
namespace
{
const std::string columns = "id,academia_id,nome,descricao,responsavel_instrutor_id,ativo,criado_em";
const std::string referenceConsistent =
    "(responsavel_instrutor_id IS NULL OR EXISTS (SELECT 1 FROM instrutor i "
    "JOIN usuario u ON u.id=i.usuario_id WHERE i.id=treino.responsavel_instrutor_id "
    "AND u.academia_id=treino.academia_id))";
const std::string instructorProjection =
    "SELECT i.id,COALESCE(u.ativo=1 AND p.ativo=1 AND p.nome='Instrutor' AND a.ativo=1,0) AS elegivel "
    "FROM instrutor i JOIN usuario u ON u.id=i.usuario_id "
    "LEFT JOIN perfil p ON p.id=u.perfil_id LEFT JOIN academia a ON a.id=u.academia_id ";

models::Treino fromRow(const drogon::orm::Row &row)
{
    models::Treino value;
    value.id = row["id"].as<std::int64_t>();
    value.academiaId = row["academia_id"].as<std::int64_t>();
    value.nome = row["nome"].as<std::string>();
    if (!row["descricao"].isNull()) value.descricao = row["descricao"].as<std::string>();
    if (!row["responsavel_instrutor_id"].isNull())
        value.responsavelInstrutorId = row["responsavel_instrutor_id"].as<std::int64_t>();
    const auto ativo = row["ativo"].as<int>();
    if (value.id <= 0 || value.academiaId <= 0 || (ativo != 0 && ativo != 1)
        || (value.responsavelInstrutorId && *value.responsavelInstrutorId <= 0))
        throw drogon::orm::ConversionError("Invalid Treino persisted domain");
    value.ativo = ativo == 1;
    value.criadoEm = row["criado_em"].as<std::string>();
    return value;
}

auto mapOne(TreinoRepository::FindCallback callback, TreinoRepository::ErrorCallback errorCallback)
{
    return [callback = std::move(callback), errorCallback](const drogon::orm::Result &result)
    {
        std::optional<models::Treino> value;
        try
        {
            if (!result.empty()) value = fromRow(result[0]);
        }
        catch (...)
        {
            errorCallback(drogon::orm::ConversionError("Failed to map Treino database result"));
            return;
        }
        callback(value);
    };
}

auto mapInstructor(TreinoRepository::InstrutorCallback callback, TreinoRepository::ErrorCallback errorCallback)
{
    return [callback = std::move(callback), errorCallback](const drogon::orm::Result &result)
    {
        std::optional<InstrutorParaTreino> value;
        try
        {
            if (!result.empty()) value = InstrutorParaTreino{result[0]["id"].as<std::int64_t>(),
                result[0]["elegivel"].as<int>() == 1};
        }
        catch (...)
        {
            errorCallback(drogon::orm::ConversionError("Failed to map Treino instructor"));
            return;
        }
        callback(value);
    };
}
}

TreinoRepository::TreinoRepository(const drogon::orm::DbClientPtr &db) : db_(db) {}

void TreinoRepository::buscarInstrutor(std::int64_t academiaId, std::int64_t instrutorId,
    InstrutorCallback callback, ErrorCallback errorCallback) const
{
    db_->execSqlAsync(instructorProjection + "WHERE i.id=? AND u.academia_id=?",
        mapInstructor(std::move(callback), errorCallback), errorCallback, instrutorId, academiaId);
}

void TreinoRepository::buscarInstrutorPorUsuario(std::int64_t academiaId, std::int64_t usuarioId,
    InstrutorCallback callback, ErrorCallback errorCallback) const
{
    db_->execSqlAsync(instructorProjection + "WHERE i.usuario_id=? AND u.academia_id=?",
        mapInstructor(std::move(callback), errorCallback), errorCallback, usuarioId, academiaId);
}

void TreinoRepository::criar(std::int64_t academiaId, const std::string &nome,
    const std::optional<std::string> &descricao, std::optional<std::int64_t> responsavel,
    FindCallback callback, ErrorCallback errorCallback) const
{
    // Assignment eligibility is checked at the INSERT's effective state, not only by the Service.
    db_->execSqlAsync(
        "WITH entrada(academia,novo_nome,nova_descricao,novo_responsavel) AS (VALUES (?,?,?,?)) "
        "INSERT INTO treino (academia_id,nome,descricao,responsavel_instrutor_id) "
        "SELECT e.academia,e.novo_nome,e.nova_descricao,e.novo_responsavel FROM entrada e "
        "WHERE e.novo_responsavel IS NULL OR EXISTS (SELECT 1 FROM instrutor i "
        "JOIN usuario u ON u.id=i.usuario_id JOIN perfil p ON p.id=u.perfil_id "
        "JOIN academia a ON a.id=u.academia_id WHERE i.id=e.novo_responsavel "
        "AND u.academia_id=e.academia AND u.ativo=1 AND p.ativo=1 AND p.nome='Instrutor' AND a.ativo=1) "
        "RETURNING " + columns,
        mapOne(std::move(callback), errorCallback), errorCallback, academiaId, nome, descricao, responsavel);
}

void TreinoRepository::listarPorAcademia(std::int64_t academiaId, ListCallback callback,
    ErrorCallback errorCallback) const
{
    db_->execSqlAsync("SELECT " + columns + " FROM treino WHERE academia_id=? AND "
        + referenceConsistent + " ORDER BY id",
        [callback = std::move(callback), errorCallback](const drogon::orm::Result &result)
        {
            std::vector<models::Treino> values;
            try
            {
                values.reserve(result.size());
                for (const auto &row : result) values.push_back(fromRow(row));
            }
            catch (...)
            {
                errorCallback(drogon::orm::ConversionError("Failed to map Treino database result"));
                return;
            }
            callback(values);
        }, errorCallback, academiaId);
}

void TreinoRepository::buscarPorId(std::int64_t academiaId, std::int64_t id,
    FindCallback callback, ErrorCallback errorCallback) const
{
    db_->execSqlAsync("SELECT " + columns + " FROM treino WHERE id=? AND academia_id=? AND "
        + referenceConsistent, mapOne(std::move(callback), errorCallback), errorCallback, id, academiaId);
}

void TreinoRepository::atualizar(std::int64_t academiaId, std::int64_t id, const std::string &nome,
    const std::optional<std::string> &descricao, std::optional<std::int64_t> responsavel,
    std::optional<std::int64_t> instrutorAtor, FindCallback callback, ErrorCallback errorCallback) const
{
    // The old owner and actor eligibility participate in the same atomic UPDATE as the new data.
    // Historical inactive responsibility may be retained, but a new assignment must be eligible.
    db_->execSqlAsync(
        "WITH entrada(academia,alvo,novo_nome,nova_descricao,novo_responsavel,instrutor_ator) "
        "AS (VALUES (?,?,?,?,?,?)) "
        "UPDATE treino SET nome=e.novo_nome,descricao=e.nova_descricao,responsavel_instrutor_id=e.novo_responsavel "
        "FROM entrada e WHERE treino.id=e.alvo AND treino.academia_id=e.academia "
        "AND (e.instrutor_ator IS NULL OR (treino.responsavel_instrutor_id=e.instrutor_ator "
        "AND e.novo_responsavel=e.instrutor_ator AND EXISTS (SELECT 1 FROM instrutor i "
        "JOIN usuario u ON u.id=i.usuario_id JOIN perfil p ON p.id=u.perfil_id "
        "JOIN academia a ON a.id=u.academia_id WHERE i.id=e.instrutor_ator "
        "AND u.academia_id=e.academia AND u.ativo=1 AND p.ativo=1 AND p.nome='Instrutor' AND a.ativo=1))) "
        "AND (e.novo_responsavel IS NULL OR EXISTS (SELECT 1 FROM instrutor i "
        "JOIN usuario u ON u.id=i.usuario_id WHERE i.id=e.novo_responsavel AND u.academia_id=e.academia "
        "AND (treino.responsavel_instrutor_id=e.novo_responsavel OR EXISTS (SELECT 1 FROM perfil p "
        "JOIN academia a ON a.id=u.academia_id WHERE p.id=u.perfil_id "
        "AND u.ativo=1 AND p.ativo=1 AND p.nome='Instrutor' AND a.ativo=1)))) RETURNING " + columns,
        mapOne(std::move(callback), errorCallback), errorCallback,
        academiaId, id, nome, descricao, responsavel, instrutorAtor);
}

void TreinoRepository::atualizarStatus(std::int64_t academiaId, std::int64_t id, bool ativo,
    std::optional<std::int64_t> instrutorAtor, FindCallback callback, ErrorCallback errorCallback) const
{
    db_->execSqlAsync(
        "WITH entrada(academia,alvo,novo_ativo,instrutor_ator) AS (VALUES (?,?,?,?)) "
        "UPDATE treino SET ativo=e.novo_ativo FROM entrada e "
        "WHERE treino.id=e.alvo AND treino.academia_id=e.academia "
        "AND (e.instrutor_ator IS NULL OR (treino.responsavel_instrutor_id=e.instrutor_ator "
        "AND EXISTS (SELECT 1 FROM instrutor i JOIN usuario u ON u.id=i.usuario_id "
        "JOIN perfil p ON p.id=u.perfil_id JOIN academia a ON a.id=u.academia_id "
        "WHERE i.id=e.instrutor_ator AND u.academia_id=e.academia "
        "AND u.ativo=1 AND p.ativo=1 AND p.nome='Instrutor' AND a.ativo=1))) AND "
        + referenceConsistent + " RETURNING " + columns,
        mapOne(std::move(callback), errorCallback), errorCallback, academiaId, id, ativo ? 1 : 0, instrutorAtor);
}
}
