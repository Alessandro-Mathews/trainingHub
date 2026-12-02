#include "traininghub/repositories/RecomendacaoRepository.h"

#include <utility>

namespace traininghub::repositories
{
namespace
{
const std::string eligibleActor =
    "EXISTS (SELECT 1 FROM instrutor i JOIN usuario iu ON iu.id=i.usuario_id "
    "JOIN perfil ip ON ip.id=iu.perfil_id JOIN academia ia ON ia.id=iu.academia_id "
    "WHERE i.id=e.instrutor_ator AND iu.id=e.usuario_ator AND iu.academia_id=e.academia "
    "AND iu.ativo=1 AND ip.ativo=1 AND ip.nome='Instrutor' AND ia.ativo=1)";
}

RecomendacaoRepository::RecomendacaoRepository(const drogon::orm::DbClientPtr &db) : db_(db) {}

void RecomendacaoRepository::carregar(std::int64_t academiaId, std::int64_t alunoId,
    std::optional<std::int64_t> instrutorAtor, std::int64_t usuarioAtor,
    DadosCallback callback, ErrorCallback errorCallback) const
{
    // One statement: the access gate (tenant, link, actor eligibility), the student's active
    // restrictions and the tenant's active exercises come from the same read snapshot.
    // Restrictions follow the TH-47 reference rule: active only, exact group, same tenant.
    db_->execSqlAsync(
        "WITH entrada(academia,aluno,instrutor_ator,usuario_ator) AS (VALUES (?,?,?,?)), "
        "alvo AS (SELECT al.id,u.academia_id AS academia,"
        "COALESCE(u.ativo=1 AND p.ativo=1 AND p.nome='Aluno' AND a.ativo=1,0) AS elegivel "
        "FROM entrada e JOIN aluno al ON al.id=e.aluno JOIN usuario u ON u.id=al.usuario_id "
        "LEFT JOIN perfil p ON p.id=u.perfil_id LEFT JOIN academia a ON a.id=u.academia_id "
        "WHERE u.academia_id=e.academia "
        "AND (e.instrutor_ator IS NULL OR (al.instrutor_id=e.instrutor_ator AND " + eligibleActor + "))) "
        "SELECT 'A' AS tipo,elegivel AS id,NULL AS nome,NULL AS grupo FROM alvo "
        "UNION ALL SELECT DISTINCT 'R',NULL,NULL,r.grupo_muscular FROM alvo "
        "JOIN restricao_aluno r ON r.aluno_id=alvo.id AND r.ativo=1 "
        "UNION ALL SELECT 'X',x.id,x.nome,x.grupo_muscular FROM alvo "
        "JOIN exercicio x ON x.academia_id=alvo.academia AND x.ativo=1 "
        "ORDER BY 1,2,4",
        [callback = std::move(callback), errorCallback](const drogon::orm::Result &rows)
        {
            std::optional<DadosRecomendacao> value;
            try
            {
                for (const auto &row : rows)
                {
                    const auto tipo = row["tipo"].as<std::string>();
                    if (tipo == "A")
                    {
                        value.emplace();
                        value->alunoElegivel = row["id"].as<int>() == 1;
                    }
                    else if (!value) throw drogon::orm::ConversionError("Recomendacao rows without student");
                    else if (tipo == "R") value->gruposRestritos.push_back(row["grupo"].as<std::string>());
                    else if (tipo == "X")
                    {
                        optimization::ExercicioCandidato exercicio;
                        exercicio.id = row["id"].as<std::int64_t>();
                        exercicio.nome = row["nome"].as<std::string>();
                        exercicio.grupoMuscular = row["grupo"].as<std::string>();
                        if (exercicio.id <= 0) throw drogon::orm::ConversionError("Invalid Exercicio identity");
                        value->exercicios.push_back(std::move(exercicio));
                    }
                    else throw drogon::orm::ConversionError("Unknown Recomendacao row");
                }
            }
            catch (...)
            {
                errorCallback(drogon::orm::ConversionError("Failed to map Recomendacao input"));
                return;
            }
            callback(value);
        }, errorCallback, academiaId, alunoId, instrutorAtor, usuarioAtor);
}
}
