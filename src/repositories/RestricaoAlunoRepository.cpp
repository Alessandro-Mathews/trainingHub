#include "traininghub/repositories/RestricaoAlunoRepository.h"

namespace traininghub::repositories
{
namespace
{
models::RestricaoAluno map(const drogon::orm::Row& row)
{
    models::RestricaoAluno value;
    value.id = row["id"].as<std::int64_t>();
    value.alunoId = row["aluno_id"].as<std::int64_t>();
    value.categoria = row["categoria"].as<std::string>();
    value.descricao = row["descricao"].as<std::string>();
    if (!row["grupo_muscular"].isNull()) value.grupoMuscular = row["grupo_muscular"].as<std::string>();
    const auto active = row["ativo"].as<int>();
    if (value.id <= 0 || value.alunoId <= 0 || (active != 0 && active != 1))
        throw drogon::orm::ConversionError("Invalid RestricaoAluno row");
    value.ativo = active == 1;
    value.criadoEm = row["criado_em"].as<std::string>();
    value.atualizadoEm = row["atualizado_em"].as<std::string>();
    return value;
}
}

void RestricaoAlunoRepository::listar(std::int64_t academy, std::int64_t aluno, ListCallback callback, ErrorCallback error) const
{
    db_->execSqlAsync("SELECT r.id,r.aluno_id,r.categoria,r.descricao,r.grupo_muscular,r.ativo,r.criado_em,r.atualizado_em FROM restricao_aluno r JOIN aluno a ON a.id=r.aluno_id JOIN usuario u ON u.id=a.usuario_id WHERE u.academia_id=? AND a.id=? ORDER BY r.id",
        [callback=std::move(callback), error](const drogon::orm::Result& rows) { try { std::vector<models::RestricaoAluno> out; for (const auto& row: rows) out.push_back(map(row)); callback(out); } catch (...) { error(drogon::orm::ConversionError("Invalid restriction rows")); } }, error, academy, aluno);
}

void RestricaoAlunoRepository::criar(std::int64_t academy, models::RestricaoAluno v, FindCallback callback, ErrorCallback error) const
{
    db_->execSqlAsync("INSERT INTO restricao_aluno(aluno_id,categoria,descricao,grupo_muscular) SELECT a.id,?,?,? FROM aluno a JOIN usuario u ON u.id=a.usuario_id WHERE a.id=? AND u.academia_id=? RETURNING id,aluno_id,categoria,descricao,grupo_muscular,ativo,criado_em,atualizado_em",
        [callback=std::move(callback), error](const drogon::orm::Result& rows) { try { callback(rows.empty()?std::nullopt:std::optional<models::RestricaoAluno>(map(rows[0]))); } catch (...) { error(drogon::orm::ConversionError("Invalid restriction row")); } }, error, v.categoria, v.descricao, v.grupoMuscular, v.alunoId, academy);
}

void RestricaoAlunoRepository::atualizar(std::int64_t academy, models::RestricaoAluno v, FindCallback callback, ErrorCallback error) const
{
    db_->execSqlAsync("UPDATE restricao_aluno SET categoria=?,descricao=?,grupo_muscular=?,ativo=?,atualizado_em=CURRENT_TIMESTAMP WHERE id=? AND aluno_id=? AND EXISTS (SELECT 1 FROM aluno a JOIN usuario u ON u.id=a.usuario_id WHERE a.id=restricao_aluno.aluno_id AND u.academia_id=?) RETURNING id,aluno_id,categoria,descricao,grupo_muscular,ativo,criado_em,atualizado_em",
        [callback=std::move(callback), error](const drogon::orm::Result& rows) { try { callback(rows.empty()?std::nullopt:std::optional<models::RestricaoAluno>(map(rows[0]))); } catch (...) { error(drogon::orm::ConversionError("Invalid restriction row")); } }, error, v.categoria, v.descricao, v.grupoMuscular, v.ativo?1:0, v.id, v.alunoId, academy);
}

void RestricaoAlunoRepository::desativar(std::int64_t academy, std::int64_t aluno, std::int64_t id, FindCallback callback, ErrorCallback error) const
{
    db_->execSqlAsync("UPDATE restricao_aluno SET ativo=0,atualizado_em=CURRENT_TIMESTAMP WHERE id=? AND aluno_id=? AND EXISTS (SELECT 1 FROM aluno a JOIN usuario u ON u.id=a.usuario_id WHERE a.id=restricao_aluno.aluno_id AND u.academia_id=?) RETURNING id,aluno_id,categoria,descricao,grupo_muscular,ativo,criado_em,atualizado_em",
        [callback=std::move(callback), error](const drogon::orm::Result& rows) { try { callback(rows.empty()?std::nullopt:std::optional<models::RestricaoAluno>(map(rows[0]))); } catch (...) { error(drogon::orm::ConversionError("Invalid restriction row")); } }, error, id, aluno, academy);
}
}
