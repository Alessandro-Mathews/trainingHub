#include "traininghub/repositories/ExercicioRepository.h"

#include <utility>

namespace traininghub::repositories
{
namespace
{
models::Exercicio fromRow(const drogon::orm::Row &row)
{
    models::Exercicio exercicio;
    exercicio.id = row["id"].as<std::int64_t>();
    exercicio.academiaId = row["academia_id"].as<std::int64_t>();
    exercicio.nome = row["nome"].as<std::string>();
    if (!row["descricao"].isNull()) exercicio.descricao = row["descricao"].as<std::string>();
    exercicio.grupoMuscular = row["grupo_muscular"].as<std::string>();
    const auto ativo = row["ativo"].as<int>();
    if (ativo != 0 && ativo != 1)
        throw drogon::orm::ConversionError("Invalid Exercicio persisted domain");
    exercicio.ativo = ativo == 1;
    exercicio.criadoEm = row["criado_em"].as<std::string>();
    return exercicio;
}

auto mapOne(ExercicioRepository::FindCallback callback, ExercicioRepository::ErrorCallback errorCallback)
{
    return [callback = std::move(callback), errorCallback](const drogon::orm::Result &result)
    {
        std::optional<models::Exercicio> exercicio;
        try
        {
            if (!result.empty()) exercicio = fromRow(result[0]);
        }
        catch (...)
        {
            errorCallback(drogon::orm::ConversionError("Failed to map Exercicio database result"));
            return;
        }
        callback(exercicio);
    };
}
}

ExercicioRepository::ExercicioRepository(const drogon::orm::DbClientPtr &db) : db_(db) {}

void ExercicioRepository::criar(std::int64_t academiaId, const std::string &nome,
    const std::optional<std::string> &descricao, const std::string &grupoMuscular, FindCallback callback, ErrorCallback errorCallback) const
{
    db_->execSqlAsync(
        "INSERT INTO exercicio (academia_id,nome,descricao,grupo_muscular) VALUES (?,?,?,?) "
        "RETURNING id,academia_id,nome,descricao,grupo_muscular,ativo,criado_em",
        mapOne(std::move(callback), errorCallback), errorCallback,
        academiaId, nome, descricao, grupoMuscular);
}

void ExercicioRepository::listarPorAcademia(std::int64_t academiaId, ListCallback callback,
    ErrorCallback errorCallback) const
{
    db_->execSqlAsync(
        "SELECT id,academia_id,nome,descricao,grupo_muscular,ativo,criado_em "
        "FROM exercicio WHERE academia_id = ? ORDER BY id",
        [callback = std::move(callback), errorCallback](const drogon::orm::Result &result)
        {
            std::vector<models::Exercicio> exercicios;
            try
            {
                exercicios.reserve(result.size());
                for (const auto &row : result) exercicios.push_back(fromRow(row));
            }
            catch (...)
            {
                errorCallback(drogon::orm::ConversionError("Failed to map Exercicio database result"));
                return;
            }
            callback(exercicios);
        }, errorCallback, academiaId);
}

void ExercicioRepository::buscarPorId(std::int64_t academiaId, std::int64_t id,
    FindCallback callback, ErrorCallback errorCallback) const
{
    db_->execSqlAsync(
        "SELECT id,academia_id,nome,descricao,grupo_muscular,ativo,criado_em "
        "FROM exercicio WHERE id = ? AND academia_id = ?",
        mapOne(std::move(callback), errorCallback), errorCallback, id, academiaId);
}

void ExercicioRepository::atualizar(std::int64_t academiaId, std::int64_t id, const std::string &nome,
    const std::optional<std::string> &descricao, const std::string &grupoMuscular, FindCallback callback, ErrorCallback errorCallback) const
{
    db_->execSqlAsync(
        "UPDATE exercicio SET nome = ?, descricao = ?, grupo_muscular = ? "
        "WHERE id = ? AND academia_id = ? "
        "RETURNING id,academia_id,nome,descricao,grupo_muscular,ativo,criado_em",
        mapOne(std::move(callback), errorCallback), errorCallback,
        nome, descricao, grupoMuscular, id, academiaId);
}

void ExercicioRepository::atualizarStatus(std::int64_t academiaId, std::int64_t id, bool ativo,
    FindCallback callback, ErrorCallback errorCallback) const
{
    db_->execSqlAsync(
        "UPDATE exercicio SET ativo = ? WHERE id = ? AND academia_id = ? "
        "RETURNING id,academia_id,nome,descricao,grupo_muscular,ativo,criado_em",
        mapOne(std::move(callback), errorCallback), errorCallback, ativo ? 1 : 0, id, academiaId);
}
}
