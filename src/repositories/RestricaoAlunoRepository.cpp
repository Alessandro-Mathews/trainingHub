#include "traininghub/repositories/RestricaoAlunoRepository.h"

#include <utility>

namespace traininghub::repositories
{
namespace
{
const std::string columns = "id,aluno_id,categoria,grupo_muscular,descricao,ativo,criado_em,atualizado_em";
const std::string localActor =
    "EXISTS (SELECT 1 FROM usuario ator WHERE ator.id=e.usuario_ator AND ator.academia_id=e.academia)";
const std::string localTarget =
    "restricao_aluno.id=e.alvo AND restricao_aluno.aluno_id=e.aluno AND EXISTS "
    "(SELECT 1 FROM aluno al JOIN usuario u ON u.id=al.usuario_id "
    "WHERE al.id=restricao_aluno.aluno_id AND u.academia_id=e.academia) AND " + localActor;

bool activity(const drogon::orm::Field &field)
{
    const auto value = field.as<int>();
    if (value != 0 && value != 1) throw drogon::orm::ConversionError("Invalid RestricaoAluno activity");
    return value == 1;
}

models::RestricaoAluno fromRow(const drogon::orm::Row &row)
{
    models::RestricaoAluno value;
    value.id = row["id"].as<std::int64_t>();
    value.alunoId = row["aluno_id"].as<std::int64_t>();
    value.categoria = row["categoria"].as<std::string>();
    value.grupoMuscular = row["grupo_muscular"].as<std::string>();
    if (!row["descricao"].isNull()) value.descricao = row["descricao"].as<std::string>();
    value.ativo = activity(row["ativo"]);
    value.criadoEm = row["criado_em"].as<std::string>();
    value.atualizadoEm = row["atualizado_em"].as<std::string>();
    if (value.id <= 0 || value.alunoId <= 0)
        throw drogon::orm::ConversionError("Invalid RestricaoAluno identity");
    return value;
}

RestricaoParaInstrutor fromInstructorRow(const drogon::orm::Row &row)
{
    RestricaoParaInstrutor value;
    value.id = row["id"].as<std::int64_t>();
    value.categoria = row["categoria"].as<std::string>();
    value.grupoMuscular = row["grupo_muscular"].as<std::string>();
    if (value.id <= 0) throw drogon::orm::ConversionError("Invalid RestricaoAluno identity");
    return value;
}

auto mapOne(RestricaoAlunoRepository::FindCallback callback, RestricaoAlunoRepository::ErrorCallback errorCallback)
{
    return [callback = std::move(callback), errorCallback](const drogon::orm::Result &result)
    {
        std::optional<models::RestricaoAluno> value;
        try
        {
            if (!result.empty()) value = fromRow(result[0]);
        }
        catch (...)
        {
            errorCallback(drogon::orm::ConversionError("Failed to map RestricaoAluno result"));
            return;
        }
        callback(value);
    };
}

// No row means that the student is not accessible; a NULL restriction means an empty list.
template <typename Value, typename Callback, typename Mapper>
auto mapList(Callback callback, RestricaoAlunoRepository::ErrorCallback errorCallback, Mapper mapper)
{
    return [callback = std::move(callback), errorCallback, mapper](const drogon::orm::Result &result)
    {
        std::optional<std::vector<Value>> values;
        try
        {
            if (!result.empty())
            {
                values.emplace();
                for (const auto &row : result)
                    if (!row["id"].isNull()) values->push_back(mapper(row));
            }
        }
        catch (...)
        {
            errorCallback(drogon::orm::ConversionError("Failed to map RestricaoAluno list"));
            return;
        }
        callback(values);
    };
}
}

RestricaoAlunoRepository::RestricaoAlunoRepository(const drogon::orm::DbClientPtr &db) : db_(db) {}

void RestricaoAlunoRepository::verificarAluno(std::int64_t academiaId, std::int64_t alunoId,
    AlunoCallback callback, ErrorCallback errorCallback) const
{
    db_->execSqlAsync(
        "SELECT COALESCE(u.ativo=1 AND p.ativo=1 AND p.nome='Aluno' AND a.ativo=1,0) AS elegivel "
        "FROM aluno al JOIN usuario u ON u.id=al.usuario_id LEFT JOIN perfil p ON p.id=u.perfil_id "
        "LEFT JOIN academia a ON a.id=u.academia_id WHERE al.id=? AND u.academia_id=?",
        [callback = std::move(callback), errorCallback](const drogon::orm::Result &result)
        {
            std::optional<AlunoParaRestricao> value;
            try
            {
                if (!result.empty()) value = AlunoParaRestricao{result[0]["elegivel"].as<int>() == 1};
            }
            catch (...)
            {
                errorCallback(drogon::orm::ConversionError("Failed to map RestricaoAluno eligibility"));
                return;
            }
            callback(value);
        }, errorCallback, alunoId, academiaId);
}

void RestricaoAlunoRepository::listarPorAluno(std::int64_t academiaId, std::int64_t alunoId,
    ListCallback callback, ErrorCallback errorCallback) const
{
    db_->execSqlAsync(
        "SELECT r.id,r.aluno_id,r.categoria,r.grupo_muscular,r.descricao,r.ativo,r.criado_em,r.atualizado_em "
        "FROM aluno al JOIN usuario u ON u.id=al.usuario_id LEFT JOIN restricao_aluno r ON r.aluno_id=al.id "
        "WHERE al.id=? AND u.academia_id=? ORDER BY r.id",
        mapList<models::RestricaoAluno>(std::move(callback), errorCallback, fromRow),
        errorCallback, alunoId, academiaId);
}

void RestricaoAlunoRepository::listarParaInstrutor(std::int64_t academiaId, std::int64_t alunoId,
    std::int64_t instrutorAtor, std::int64_t usuarioAtor,
    InstrutorListCallback callback, ErrorCallback errorCallback) const
{
    // The description is never selected. Activity stays in the JOIN so that a linked
    // student whose restrictions are all inactive yields an empty list, not a missing one.
    db_->execSqlAsync(
        "WITH entrada(academia,aluno,instrutor_ator,usuario_ator) AS (VALUES (?,?,?,?)) "
        "SELECT r.id,r.categoria,r.grupo_muscular FROM entrada e JOIN aluno al ON al.id=e.aluno "
        "JOIN usuario u ON u.id=al.usuario_id "
        "LEFT JOIN restricao_aluno r ON r.aluno_id=al.id AND r.ativo=1 "
        "WHERE u.academia_id=e.academia AND al.instrutor_id=e.instrutor_ator AND EXISTS "
        "(SELECT 1 FROM instrutor i JOIN usuario iu ON iu.id=i.usuario_id "
        "JOIN perfil ip ON ip.id=iu.perfil_id JOIN academia ia ON ia.id=iu.academia_id "
        "WHERE i.id=e.instrutor_ator AND iu.id=e.usuario_ator AND iu.academia_id=e.academia "
        "AND iu.ativo=1 AND ip.ativo=1 AND ip.nome='Instrutor' AND ia.ativo=1) ORDER BY r.id",
        mapList<RestricaoParaInstrutor>(std::move(callback), errorCallback, fromInstructorRow),
        errorCallback, academiaId, alunoId, instrutorAtor, usuarioAtor);
}

void RestricaoAlunoRepository::criar(std::int64_t academiaId, std::int64_t alunoId, std::int64_t usuarioAtor,
    const DadosRestricaoAluno &dados, FindCallback callback, ErrorCallback errorCallback) const
{
    // Tenant, student eligibility and actor are checked at the INSERT's effective state.
    db_->execSqlAsync(
        "WITH entrada(academia,aluno,usuario_ator,nova_categoria,novo_grupo,nova_descricao) AS (VALUES (?,?,?,?,?,?)) "
        "INSERT INTO restricao_aluno(aluno_id,categoria,grupo_muscular,descricao,"
        "criado_por_usuario_id,atualizado_por_usuario_id) "
        "SELECT al.id,e.nova_categoria,e.novo_grupo,e.nova_descricao,e.usuario_ator,e.usuario_ator "
        "FROM entrada e JOIN aluno al ON al.id=e.aluno JOIN usuario u ON u.id=al.usuario_id "
        "JOIN perfil p ON p.id=u.perfil_id JOIN academia a ON a.id=u.academia_id "
        "WHERE u.academia_id=e.academia AND u.ativo=1 AND p.ativo=1 AND p.nome='Aluno' AND a.ativo=1 AND "
        + localActor + " RETURNING " + columns,
        mapOne(std::move(callback), errorCallback), errorCallback,
        academiaId, alunoId, usuarioAtor, dados.categoria, dados.grupoMuscular, dados.descricao);
}

void RestricaoAlunoRepository::atualizar(std::int64_t academiaId, std::int64_t alunoId, std::int64_t id,
    std::int64_t usuarioAtor, const DadosRestricaoAluno &dados,
    FindCallback callback, ErrorCallback errorCallback) const
{
    // SET expressions read the previous row, so repeating the same data keeps the last editor.
    const std::string changed =
        "(restricao_aluno.categoria IS NOT e.nova_categoria OR restricao_aluno.grupo_muscular IS NOT e.novo_grupo "
        "OR restricao_aluno.descricao IS NOT e.nova_descricao)";
    db_->execSqlAsync(
        "WITH entrada(academia,aluno,alvo,usuario_ator,nova_categoria,novo_grupo,nova_descricao) "
        "AS (VALUES (?,?,?,?,?,?,?)) UPDATE restricao_aluno SET "
        "categoria=e.nova_categoria,grupo_muscular=e.novo_grupo,descricao=e.nova_descricao,"
        "atualizado_por_usuario_id=CASE WHEN " + changed
        + " THEN e.usuario_ator ELSE restricao_aluno.atualizado_por_usuario_id END,"
        "atualizado_em=CASE WHEN " + changed + " THEN CURRENT_TIMESTAMP ELSE restricao_aluno.atualizado_em END "
        "FROM entrada e WHERE " + localTarget + " RETURNING " + columns,
        mapOne(std::move(callback), errorCallback), errorCallback,
        academiaId, alunoId, id, usuarioAtor, dados.categoria, dados.grupoMuscular, dados.descricao);
}

void RestricaoAlunoRepository::atualizarStatus(std::int64_t academiaId, std::int64_t alunoId, std::int64_t id,
    std::int64_t usuarioAtor, bool ativo, FindCallback callback, ErrorCallback errorCallback) const
{
    db_->execSqlAsync(
        "WITH entrada(academia,aluno,alvo,usuario_ator,novo_ativo) AS (VALUES (?,?,?,?,?)) "
        "UPDATE restricao_aluno SET ativo=e.novo_ativo,"
        "atualizado_por_usuario_id=CASE WHEN restricao_aluno.ativo IS NOT e.novo_ativo "
        "THEN e.usuario_ator ELSE restricao_aluno.atualizado_por_usuario_id END,"
        "atualizado_em=CASE WHEN restricao_aluno.ativo IS NOT e.novo_ativo "
        "THEN CURRENT_TIMESTAMP ELSE restricao_aluno.atualizado_em END "
        "FROM entrada e WHERE " + localTarget + " RETURNING " + columns,
        mapOne(std::move(callback), errorCallback), errorCallback,
        academiaId, alunoId, id, usuarioAtor, ativo ? 1 : 0);
}
}
