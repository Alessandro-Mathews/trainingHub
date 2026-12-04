#include "traininghub/repositories/RecomendacaoRepository.h"

#include <memory>
#include <utility>

namespace traininghub::repositories
{
namespace
{
using TransactionPtr = std::shared_ptr<drogon::orm::Transaction>;
using ErrorCallback = RecomendacaoRepository::ErrorCallback;

const std::string eligibleActor =
    "EXISTS (SELECT 1 FROM instrutor i JOIN usuario iu ON iu.id=i.usuario_id "
    "JOIN perfil ip ON ip.id=iu.perfil_id JOIN academia ia ON ia.id=iu.academia_id "
    "WHERE i.id=e.instrutor_ator AND iu.id=e.usuario_ator AND iu.academia_id=e.academia "
    "AND iu.ativo=1 AND ip.ativo=1 AND ip.nome='Instrutor' AND ia.ativo=1)";
// Access gate repeated in every TH-58 statement: an Instructor needs the current link and eligibility.
const std::string gate = "(e.instrutor_ator IS NULL OR (al.instrutor_id=e.instrutor_ator AND " + eligibleActor + "))";
const std::string columns =
    "r.id AS rec_id,r.aluno_id,u.nome AS aluno_nome,r.status,r.dias_por_semana,r.exercicios_por_dia,r.grupos_alvo,"
    "r.pontuacao,r.combinacoes_avaliadas,r.criado_por_usuario_id,r.criado_em,r.decidido_por_usuario_id,"
    "r.decidido_em,r.motivo_rejeicao,r.treino_id";
const std::string totalItens =
    "(SELECT COUNT(*) FROM recomendacao_item ri WHERE ri.recomendacao_id=r.id) AS total_itens";

drogon::orm::ConversionError failure(const char *message)
{
    return drogon::orm::ConversionError(message);
}

bool activity(const drogon::orm::Field &field)
{
    const auto value = field.as<int>();
    if (value != 0 && value != 1) throw drogon::orm::ConversionError("Invalid Recomendacao activity");
    return value == 1;
}

std::vector<std::string> grupos(const std::string &text)
{
    std::vector<std::string> values;
    std::string::size_type start = 0;
    while (true)
    {
        const auto end = text.find(',', start);
        values.push_back(text.substr(start, end == std::string::npos ? std::string::npos : end - start));
        if (end == std::string::npos) break;
        start = end + 1;
    }
    return values;
}

models::Recomendacao cabecalho(const drogon::orm::Row &row)
{
    models::Recomendacao value;
    value.id = row["rec_id"].as<std::int64_t>();
    value.alunoId = row["aluno_id"].as<std::int64_t>();
    value.alunoNome = row["aluno_nome"].as<std::string>();
    value.status = row["status"].as<std::string>();
    value.diasPorSemana = row["dias_por_semana"].as<std::int64_t>();
    value.exerciciosPorDia = row["exercicios_por_dia"].as<std::int64_t>();
    value.gruposAlvo = grupos(row["grupos_alvo"].as<std::string>());
    value.pontuacao = row["pontuacao"].as<std::int64_t>();
    value.combinacoesAvaliadas = row["combinacoes_avaliadas"].as<std::int64_t>();
    value.criadoPorUsuarioId = row["criado_por_usuario_id"].as<std::int64_t>();
    value.criadoEm = row["criado_em"].as<std::string>();
    if (!row["decidido_por_usuario_id"].isNull())
        value.decididoPorUsuarioId = row["decidido_por_usuario_id"].as<std::int64_t>();
    if (!row["decidido_em"].isNull()) value.decididoEm = row["decidido_em"].as<std::string>();
    if (!row["motivo_rejeicao"].isNull()) value.motivoRejeicao = row["motivo_rejeicao"].as<std::string>();
    if (!row["treino_id"].isNull()) value.treinoId = row["treino_id"].as<std::int64_t>();
    if (value.id <= 0 || value.alunoId <= 0
        || (value.status != "RASCUNHO" && value.status != "APROVADA" && value.status != "REJEITADA"))
        throw drogon::orm::ConversionError("Invalid Recomendacao identity");
    return value;
}

std::vector<models::Recomendacao> resumos(const drogon::orm::Result &rows)
{
    std::vector<models::Recomendacao> values;
    for (const auto &row : rows)
    {
        if (row["rec_id"].isNull()) continue;
        auto value = cabecalho(row);
        value.totalItens = row["total_itens"].as<std::int64_t>();
        values.push_back(std::move(value));
    }
    return values;
}

// One statement: header, access gate and live items (current exercise name, group and activity).
void buscarCom(const drogon::orm::DbClientPtr &db, std::int64_t academiaId, std::int64_t id,
    std::optional<std::int64_t> instrutorAtor, std::int64_t usuarioAtor,
    RecomendacaoRepository::FindCallback callback, ErrorCallback errorCallback)
{
    db->execSqlAsync(
        "WITH entrada(academia,recomendacao,instrutor_ator,usuario_ator) AS (VALUES (?,?,?,?)) "
        "SELECT " + columns + ",ri.id AS item_id,ri.exercicio_id,ri.series,ri.repeticoes,ri.descanso_segundos,"
        "ri.ordem,x.nome AS exercicio_nome,x.grupo_muscular,x.ativo AS exercicio_ativo "
        "FROM entrada e JOIN recomendacao r ON r.id=e.recomendacao JOIN aluno al ON al.id=r.aluno_id "
        "JOIN usuario u ON u.id=al.usuario_id "
        "LEFT JOIN recomendacao_item ri ON ri.recomendacao_id=r.id "
        "LEFT JOIN exercicio x ON x.id=ri.exercicio_id AND x.academia_id=u.academia_id "
        "WHERE u.academia_id=e.academia AND " + gate + " ORDER BY ri.ordem ASC,ri.id ASC",
        [callback = std::move(callback), errorCallback](const drogon::orm::Result &rows)
        {
            std::optional<models::Recomendacao> value;
            try
            {
                if (!rows.empty())
                {
                    value = cabecalho(rows[0]);
                    for (const auto &row : rows)
                    {
                        if (row["item_id"].isNull()) continue;
                        if (row["exercicio_nome"].isNull())
                            throw drogon::orm::ConversionError("Recomendacao item outside the tenant");
                        models::RecomendacaoItem item;
                        item.id = row["item_id"].as<std::int64_t>();
                        item.exercicioId = row["exercicio_id"].as<std::int64_t>();
                        item.nome = row["exercicio_nome"].as<std::string>();
                        item.grupoMuscular = row["grupo_muscular"].as<std::string>();
                        item.exercicioAtivo = activity(row["exercicio_ativo"]);
                        item.series = row["series"].as<std::int64_t>();
                        item.repeticoes = row["repeticoes"].as<std::int64_t>();
                        if (!row["descanso_segundos"].isNull())
                            item.descansoSegundos = row["descanso_segundos"].as<std::int64_t>();
                        item.ordem = row["ordem"].as<std::int64_t>();
                        if (item.id <= 0 || item.exercicioId <= 0 || item.series <= 0 || item.repeticoes <= 0
                            || item.ordem < 101 || (item.descansoSegundos && *item.descansoSegundos < 0))
                            throw drogon::orm::ConversionError("Invalid Recomendacao item");
                        value->itens.push_back(std::move(item));
                    }
                    value->totalItens = static_cast<std::int64_t>(value->itens.size());
                }
            }
            catch (...)
            {
                errorCallback(failure("Failed to map Recomendacao"));
                return;
            }
            callback(value);
        }, errorCallback, academiaId, id, instrutorAtor, usuarioAtor);
}

void carregarCom(const drogon::orm::DbClientPtr &db, std::int64_t academiaId, std::int64_t alunoId,
    std::optional<std::int64_t> instrutorAtor, std::int64_t usuarioAtor,
    RecomendacaoRepository::DadosCallback callback, ErrorCallback errorCallback)
{
    // One statement: the access gate (tenant, link, actor eligibility), the student's active
    // restrictions and the tenant's active exercises come from the same read snapshot.
    // Restrictions follow the TH-47 reference rule: active only, exact group, same tenant.
    db->execSqlAsync(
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
                errorCallback(failure("Failed to map Recomendacao input"));
                return;
            }
            callback(value);
        }, errorCallback, academiaId, alunoId, instrutorAtor, usuarioAtor);
}

// Responds only after COMMIT succeeds. The commit callback must not capture the transaction:
// the transaction commits when its last shared_ptr is released.
void responderNoCommit(const TransactionPtr &trans, ResultadoRecomendacao resultado,
    RecomendacaoRepository::ResultadoCallback callback, ErrorCallback errorCallback)
{
    trans->setCommitCallback(
        [resultado = std::move(resultado), callback = std::move(callback), errorCallback](bool committed)
        {
            if (committed) callback(resultado);
            else errorCallback(failure("Recomendacao transaction commit failed"));
        });
}

void encerrar(const TransactionPtr &trans, EstadoRecomendacao estado,
    const RecomendacaoRepository::ResultadoCallback &callback)
{
    trans->rollback();
    ResultadoRecomendacao resultado;
    resultado.estado = estado;
    callback(resultado);
}

// Sequential inserts inside the transaction; a free function avoids a self-referencing closure.
void inserirItens(const TransactionPtr &trans, std::int64_t recomendacaoId,
    std::shared_ptr<const std::vector<optimization::ItemRecomendado>> itens, std::size_t indice,
    std::function<void()> concluir, ErrorCallback errorCallback)
{
    if (indice >= itens->size())
    {
        concluir();
        return;
    }
    const auto &item = (*itens)[indice];
    trans->execSqlAsync(
        "INSERT INTO recomendacao_item(recomendacao_id,exercicio_id,series,repeticoes,descanso_segundos,ordem) "
        "VALUES(?,?,?,?,?,?)",
        [trans, recomendacaoId, itens, indice, concluir, errorCallback](const drogon::orm::Result &)
        { inserirItens(trans, recomendacaoId, itens, indice + 1, concluir, errorCallback); },
        errorCallback, recomendacaoId, item.exercicioId, static_cast<std::int64_t>(item.series),
        static_cast<std::int64_t>(item.repeticoes), static_cast<std::int64_t>(item.descansoSegundos), item.ordem);
}

// Classifies a failed conditional write after the fact, with the same access gate.
void diagnosticar(const drogon::orm::DbClientPtr &db, std::int64_t academiaId, std::int64_t id,
    std::optional<std::int64_t> itemId, std::optional<std::int64_t> instrutorAtor, std::int64_t usuarioAtor,
    RecomendacaoRepository::ResultadoCallback callback, ErrorCallback errorCallback)
{
    buscarCom(db, academiaId, id, instrutorAtor, usuarioAtor,
        [itemId, callback = std::move(callback)](const std::optional<models::Recomendacao> &value)
        {
            ResultadoRecomendacao resultado;
            if (!value) resultado.estado = EstadoRecomendacao::NaoEncontrada;
            else
            {
                bool itemExiste = !itemId;
                for (const auto &item : value->itens) itemExiste = itemExiste || item.id == *itemId;
                if (!itemExiste) resultado.estado = EstadoRecomendacao::ItemNaoEncontrado;
                else if (value->status != "RASCUNHO") resultado.estado = EstadoRecomendacao::NaoRascunho;
                else resultado.estado = EstadoRecomendacao::Conflito;
            }
            callback(resultado);
        }, std::move(errorCallback));
}

// Final read inside the transaction, then the response waits for COMMIT.
void concluirLeitura(const TransactionPtr &trans, std::int64_t academiaId, std::int64_t id,
    std::optional<std::int64_t> instrutorAtor, std::int64_t usuarioAtor, ResultadoRecomendacao base,
    RecomendacaoRepository::ResultadoCallback callback, ErrorCallback errorCallback)
{
    buscarCom(trans, academiaId, id, instrutorAtor, usuarioAtor,
        [trans, base = std::move(base), callback, errorCallback](const std::optional<models::Recomendacao> &value)
        {
            if (!value)
            {
                trans->rollback();
                errorCallback(failure("Recomendacao unavailable inside its transaction"));
                return;
            }
            auto resultado = base;
            resultado.estado = EstadoRecomendacao::Ok;
            resultado.recomendacao = value;
            responderNoCommit(trans, std::move(resultado), callback, errorCallback);
        }, errorCallback);
}
}

RecomendacaoRepository::RecomendacaoRepository(const drogon::orm::DbClientPtr &db) : db_(db) {}

void RecomendacaoRepository::carregar(std::int64_t academiaId, std::int64_t alunoId,
    std::optional<std::int64_t> instrutorAtor, std::int64_t usuarioAtor,
    DadosCallback callback, ErrorCallback errorCallback) const
{
    carregarCom(db_, academiaId, alunoId, instrutorAtor, usuarioAtor, std::move(callback), std::move(errorCallback));
}

void RecomendacaoRepository::salvar(std::int64_t academiaId, std::int64_t alunoId,
    std::optional<std::int64_t> instrutorAtor, std::int64_t usuarioAtor, std::int64_t diasPorSemana,
    std::int64_t exerciciosPorDia, const std::string &gruposAlvo, Calcular calcular,
    ResultadoCallback callback, ErrorCallback errorCallback) const
{
    // IMMEDIATE takes the write lock at BEGIN: the engine input and the draft share one snapshot.
    db_->newTransactionAsync(
        [academiaId, alunoId, instrutorAtor, usuarioAtor, diasPorSemana, exerciciosPorDia, gruposAlvo,
            calcular = std::move(calcular), callback = std::move(callback), errorCallback]
        (const std::shared_ptr<drogon::orm::Transaction> &trans)
        {
            if (!trans) { errorCallback(failure("Recomendacao transaction unavailable")); return; }
            carregarCom(trans, academiaId, alunoId, instrutorAtor, usuarioAtor,
                [trans, academiaId, alunoId, instrutorAtor, usuarioAtor, diasPorSemana, exerciciosPorDia,
                    gruposAlvo, calcular, callback, errorCallback](const std::optional<DadosRecomendacao> &dados)
                {
                    if (!dados) { encerrar(trans, EstadoRecomendacao::NaoEncontrada, callback); return; }
                    if (!dados->alunoElegivel) { encerrar(trans, EstadoRecomendacao::AlunoInelegivel, callback); return; }
                    optimization::ResultadoMotor motor;
                    try
                    {
                        motor = calcular(*dados);
                    }
                    catch (...)
                    {
                        trans->rollback();
                        errorCallback(failure("Recommendation engine failed"));
                        return;
                    }
                    if (!motor.recomendacao)
                    {
                        trans->rollback();
                        ResultadoRecomendacao resultado;
                        resultado.estado = EstadoRecomendacao::SemRecomendacao;
                        resultado.motor = motor;
                        callback(resultado);
                        return;
                    }
                    auto itens = std::make_shared<std::vector<optimization::ItemRecomendado>>();
                    for (const auto &dia : motor.recomendacao->dias)
                        for (const auto &item : dia.exercicios) itens->push_back(item);
                    const auto pontuacao = static_cast<std::int64_t>(motor.recomendacao->pontuacao);
                    const auto combinacoes = motor.combinacoesAvaliadas;
                    ResultadoRecomendacao base;
                    base.motor = std::move(motor);
                    trans->execSqlAsync(
                        "INSERT INTO recomendacao(aluno_id,dias_por_semana,exercicios_por_dia,grupos_alvo,pontuacao,"
                        "combinacoes_avaliadas,criado_por_usuario_id) SELECT al.id,?,?,?,?,?,? FROM aluno al "
                        "JOIN usuario u ON u.id=al.usuario_id WHERE al.id=? AND u.academia_id=? RETURNING id",
                        [trans, academiaId, instrutorAtor, usuarioAtor, itens, base, callback, errorCallback]
                        (const drogon::orm::Result &rows)
                        {
                            std::int64_t id{};
                            try
                            {
                                if (!rows.empty()) id = rows[0]["id"].as<std::int64_t>();
                            }
                            catch (...) { id = 0; }
                            if (id <= 0) { encerrar(trans, EstadoRecomendacao::Conflito, callback); return; }
                            std::shared_ptr<const std::vector<optimization::ItemRecomendado>> lista = itens;
                            inserirItens(trans, id, lista, 0,
                                [trans, academiaId, id, instrutorAtor, usuarioAtor, base, callback, errorCallback]()
                                {
                                    concluirLeitura(trans, academiaId, id, instrutorAtor, usuarioAtor, base,
                                        callback, errorCallback);
                                }, errorCallback);
                        }, errorCallback, diasPorSemana, exerciciosPorDia, gruposAlvo, pontuacao, combinacoes,
                        usuarioAtor, alunoId, academiaId);
                }, errorCallback);
        }, drogon::orm::TransactionType::Immediate);
}

void RecomendacaoRepository::listar(std::int64_t academiaId, const std::optional<std::string> &status,
    std::optional<std::int64_t> instrutorAtor, std::int64_t usuarioAtor,
    AllCallback callback, ErrorCallback errorCallback) const
{
    db_->execSqlAsync(
        "WITH entrada(academia,status,instrutor_ator,usuario_ator) AS (VALUES (?,?,?,?)) "
        "SELECT " + columns + "," + totalItens + " FROM entrada e JOIN recomendacao r "
        "JOIN aluno al ON al.id=r.aluno_id JOIN usuario u ON u.id=al.usuario_id "
        "WHERE u.academia_id=e.academia AND (e.status IS NULL OR r.status=e.status) AND " + gate
        + " ORDER BY r.id DESC",
        [callback = std::move(callback), errorCallback](const drogon::orm::Result &rows)
        {
            std::vector<models::Recomendacao> values;
            try { values = resumos(rows); }
            catch (...)
            {
                errorCallback(failure("Failed to map Recomendacao list"));
                return;
            }
            callback(values);
        }, errorCallback, academiaId, status, instrutorAtor, usuarioAtor);
}

void RecomendacaoRepository::listarPorAluno(std::int64_t academiaId, std::int64_t alunoId,
    std::optional<std::int64_t> instrutorAtor, std::int64_t usuarioAtor,
    ListCallback callback, ErrorCallback errorCallback) const
{
    // No row: student hidden. One row with NULL recommendation: accessible student without drafts.
    db_->execSqlAsync(
        "WITH entrada(academia,aluno,instrutor_ator,usuario_ator) AS (VALUES (?,?,?,?)) "
        "SELECT al.id AS alvo_id," + columns + "," + totalItens + " FROM entrada e "
        "JOIN aluno al ON al.id=e.aluno JOIN usuario u ON u.id=al.usuario_id "
        "LEFT JOIN recomendacao r ON r.aluno_id=al.id "
        "WHERE u.academia_id=e.academia AND " + gate + " ORDER BY r.id DESC",
        [callback = std::move(callback), errorCallback](const drogon::orm::Result &rows)
        {
            std::optional<std::vector<models::Recomendacao>> values;
            try
            {
                if (!rows.empty()) values = resumos(rows);
            }
            catch (...)
            {
                errorCallback(failure("Failed to map Recomendacao list"));
                return;
            }
            callback(values);
        }, errorCallback, academiaId, alunoId, instrutorAtor, usuarioAtor);
}

void RecomendacaoRepository::listarAlunosDoInstrutor(std::int64_t academiaId, std::int64_t instrutorAtor,
    std::int64_t usuarioAtor, AlunosCallback callback, ErrorCallback errorCallback) const
{
    db_->execSqlAsync(
        "WITH entrada(academia,instrutor_ator,usuario_ator) AS (VALUES (?,?,?)) "
        "SELECT al.id,u.nome,COALESCE(u.ativo=1 AND p.ativo=1 AND p.nome='Aluno' AND a.ativo=1,0) AS elegivel "
        "FROM entrada e JOIN aluno al ON al.instrutor_id=e.instrutor_ator JOIN usuario u ON u.id=al.usuario_id "
        "LEFT JOIN perfil p ON p.id=u.perfil_id LEFT JOIN academia a ON a.id=u.academia_id "
        "WHERE u.academia_id=e.academia AND " + eligibleActor + " ORDER BY u.nome ASC,al.id ASC",
        [callback = std::move(callback), errorCallback](const drogon::orm::Result &rows)
        {
            std::vector<AlunoVinculado> values;
            try
            {
                for (const auto &row : rows)
                {
                    AlunoVinculado value;
                    value.id = row["id"].as<std::int64_t>();
                    value.nome = row["nome"].as<std::string>();
                    value.elegivel = row["elegivel"].as<int>() == 1;
                    if (value.id <= 0) throw drogon::orm::ConversionError("Invalid Aluno identity");
                    values.push_back(std::move(value));
                }
            }
            catch (...)
            {
                errorCallback(failure("Failed to map linked Alunos"));
                return;
            }
            callback(values);
        }, errorCallback, academiaId, instrutorAtor, usuarioAtor);
}

void RecomendacaoRepository::buscar(std::int64_t academiaId, std::int64_t id,
    std::optional<std::int64_t> instrutorAtor, std::int64_t usuarioAtor,
    FindCallback callback, ErrorCallback errorCallback) const
{
    buscarCom(db_, academiaId, id, instrutorAtor, usuarioAtor, std::move(callback), std::move(errorCallback));
}

void RecomendacaoRepository::ajustarItem(std::int64_t academiaId, std::int64_t id, std::int64_t itemId,
    std::optional<std::int64_t> instrutorAtor, std::int64_t usuarioAtor, const AjusteItemRecomendacao &ajuste,
    ResultadoCallback callback, ErrorCallback errorCallback) const
{
    // Pre-classification for precise errors; the UPDATE repeats every guard.
    db_->execSqlAsync(
        "WITH entrada(academia,recomendacao,item,instrutor_ator,usuario_ator,exercicio,ordem) "
        "AS (VALUES (?,?,?,?,?,?,?)) "
        "SELECT r.status,r.dias_por_semana,"
        "EXISTS (SELECT 1 FROM recomendacao_item ri WHERE ri.id=e.item AND ri.recomendacao_id=r.id) AS item_existe,"
        "(SELECT x.ativo FROM exercicio x WHERE x.id=e.exercicio AND x.academia_id=u.academia_id) AS exercicio_ativo,"
        "EXISTS (SELECT 1 FROM exercicio x JOIN restricao_aluno ra ON ra.grupo_muscular=x.grupo_muscular "
        "WHERE x.id=e.exercicio AND ra.aluno_id=al.id AND ra.ativo=1) AS restrito,"
        "EXISTS (SELECT 1 FROM recomendacao_item o WHERE o.recomendacao_id=r.id AND o.id<>e.item "
        "AND (o.exercicio_id=e.exercicio OR o.ordem=e.ordem)) AS repetido "
        "FROM entrada e JOIN recomendacao r ON r.id=e.recomendacao JOIN aluno al ON al.id=r.aluno_id "
        "JOIN usuario u ON u.id=al.usuario_id WHERE u.academia_id=e.academia AND " + gate,
        [db = db_, academiaId, id, itemId, instrutorAtor, usuarioAtor, ajuste, callback, errorCallback]
        (const drogon::orm::Result &rows)
        {
            ResultadoRecomendacao resultado;
            try
            {
                if (rows.empty()) resultado.estado = EstadoRecomendacao::NaoEncontrada;
                else
                {
                    const auto &row = rows[0];
                    if (row["item_existe"].as<int>() != 1) resultado.estado = EstadoRecomendacao::ItemNaoEncontrado;
                    else if (row["status"].as<std::string>() != "RASCUNHO")
                        resultado.estado = EstadoRecomendacao::NaoRascunho;
                    else if (row["exercicio_ativo"].isNull())
                        resultado.estado = EstadoRecomendacao::ExercicioNaoEncontrado;
                    else if (!activity(row["exercicio_ativo"])) resultado.estado = EstadoRecomendacao::ExercicioInativo;
                    else if (row["restrito"].as<int>() == 1) resultado.estado = EstadoRecomendacao::ExercicioRestrito;
                    else if (ajuste.ordem / 100 > row["dias_por_semana"].as<std::int64_t>())
                        resultado.estado = EstadoRecomendacao::DiaInvalido;
                    else if (row["repetido"].as<int>() == 1) resultado.estado = EstadoRecomendacao::Repetido;
                }
            }
            catch (...)
            {
                errorCallback(failure("Failed to classify Recomendacao item"));
                return;
            }
            if (resultado.estado != EstadoRecomendacao::Ok) { callback(resultado); return; }
            db->execSqlAsync(
                "WITH entrada(academia,recomendacao,item,instrutor_ator,usuario_ator,exercicio,series,repeticoes,"
                "descanso,ordem) AS (VALUES (?,?,?,?,?,?,?,?,?,?)) "
                "UPDATE recomendacao_item SET exercicio_id=(SELECT exercicio FROM entrada),"
                "series=(SELECT series FROM entrada),repeticoes=(SELECT repeticoes FROM entrada),"
                "descanso_segundos=(SELECT descanso FROM entrada),ordem=(SELECT ordem FROM entrada) "
                "WHERE id=(SELECT item FROM entrada) AND recomendacao_id=(SELECT recomendacao FROM entrada) "
                "AND EXISTS (SELECT 1 FROM entrada e JOIN recomendacao r ON r.id=e.recomendacao "
                "JOIN aluno al ON al.id=r.aluno_id JOIN usuario u ON u.id=al.usuario_id "
                "JOIN exercicio x ON x.id=e.exercicio AND x.academia_id=u.academia_id "
                "WHERE r.status='RASCUNHO' AND u.academia_id=e.academia AND x.ativo=1 "
                "AND e.ordem/100<=r.dias_por_semana AND NOT EXISTS (SELECT 1 FROM restricao_aluno ra "
                "WHERE ra.aluno_id=al.id AND ra.ativo=1 AND ra.grupo_muscular=x.grupo_muscular) AND " + gate
                + ") RETURNING id",
                [db, academiaId, id, itemId, instrutorAtor, usuarioAtor, callback, errorCallback]
                (const drogon::orm::Result &updated)
                {
                    if (updated.empty())
                    {
                        diagnosticar(db, academiaId, id, itemId, instrutorAtor, usuarioAtor, callback, errorCallback);
                        return;
                    }
                    buscarCom(db, academiaId, id, instrutorAtor, usuarioAtor,
                        [callback](const std::optional<models::Recomendacao> &value)
                        {
                            ResultadoRecomendacao resultado;
                            if (!value) resultado.estado = EstadoRecomendacao::Conflito;
                            else resultado.recomendacao = value;
                            callback(resultado);
                        }, errorCallback);
                }, errorCallback, academiaId, id, itemId, instrutorAtor, usuarioAtor, ajuste.exercicioId,
                ajuste.series, ajuste.repeticoes, ajuste.descansoSegundos, ajuste.ordem);
        }, errorCallback, academiaId, id, itemId, instrutorAtor, usuarioAtor, ajuste.exercicioId, ajuste.ordem);
}

void RecomendacaoRepository::removerItem(std::int64_t academiaId, std::int64_t id, std::int64_t itemId,
    std::optional<std::int64_t> instrutorAtor, std::int64_t usuarioAtor,
    ResultadoCallback callback, ErrorCallback errorCallback) const
{
    // Draft items are not business entities: physical delete, as in TH-45.
    db_->execSqlAsync(
        "WITH entrada(academia,recomendacao,item,instrutor_ator,usuario_ator) AS (VALUES (?,?,?,?,?)) "
        "DELETE FROM recomendacao_item WHERE id=(SELECT item FROM entrada) "
        "AND recomendacao_id=(SELECT recomendacao FROM entrada) "
        "AND EXISTS (SELECT 1 FROM entrada e JOIN recomendacao r ON r.id=e.recomendacao "
        "JOIN aluno al ON al.id=r.aluno_id JOIN usuario u ON u.id=al.usuario_id "
        "WHERE r.status='RASCUNHO' AND u.academia_id=e.academia AND " + gate + ") RETURNING id",
        [db = db_, academiaId, id, itemId, instrutorAtor, usuarioAtor, callback, errorCallback]
        (const drogon::orm::Result &rows)
        {
            if (rows.empty())
            {
                diagnosticar(db, academiaId, id, itemId, instrutorAtor, usuarioAtor, callback, errorCallback);
                return;
            }
            callback(ResultadoRecomendacao{});
        }, errorCallback, academiaId, id, itemId, instrutorAtor, usuarioAtor);
}

void RecomendacaoRepository::aprovar(std::int64_t academiaId, std::int64_t id,
    std::optional<std::int64_t> instrutorAtor, std::int64_t usuarioAtor, const std::optional<std::string> &nome,
    ResultadoCallback callback, ErrorCallback errorCallback) const
{
    db_->newTransactionAsync(
        [academiaId, id, instrutorAtor, usuarioAtor, nome, callback = std::move(callback), errorCallback]
        (const std::shared_ptr<drogon::orm::Transaction> &trans)
        {
            if (!trans) { errorCallback(failure("Recomendacao transaction unavailable")); return; }
            // 1. Guard: everything revalidated under the write lock taken at BEGIN IMMEDIATE.
            trans->execSqlAsync(
                "WITH entrada(academia,recomendacao,instrutor_ator,usuario_ator) AS (VALUES (?,?,?,?)) "
                "SELECT r.status,r.aluno_id,"
                "COALESCE(u.ativo=1 AND p.ativo=1 AND p.nome='Aluno' AND a.ativo=1,0) AS elegivel,"
                "(SELECT COUNT(*) FROM recomendacao_item ri WHERE ri.recomendacao_id=r.id) AS itens,"
                "(SELECT COUNT(*) FROM recomendacao_item ri LEFT JOIN exercicio x ON x.id=ri.exercicio_id "
                "AND x.academia_id=u.academia_id WHERE ri.recomendacao_id=r.id AND (x.id IS NULL OR x.ativo<>1)) "
                "AS inativos,"
                "(SELECT COUNT(*) FROM recomendacao_item ri JOIN exercicio x ON x.id=ri.exercicio_id "
                "WHERE ri.recomendacao_id=r.id AND EXISTS (SELECT 1 FROM restricao_aluno ra WHERE ra.aluno_id=al.id "
                "AND ra.ativo=1 AND ra.grupo_muscular=x.grupo_muscular)) AS restritos,"
                "CASE WHEN e.instrutor_ator IS NOT NULL THEN e.instrutor_ator ELSE "
                "(SELECT vi.id FROM instrutor vi JOIN usuario vu ON vu.id=vi.usuario_id "
                "JOIN perfil vp ON vp.id=vu.perfil_id JOIN academia va ON va.id=vu.academia_id "
                "WHERE vi.id=al.instrutor_id AND vu.academia_id=e.academia AND vu.ativo=1 AND vp.ativo=1 "
                "AND vp.nome='Instrutor' AND va.ativo=1) END AS responsavel,"
                "strftime('%d/%m/%Y','now') AS hoje "
                "FROM entrada e JOIN recomendacao r ON r.id=e.recomendacao JOIN aluno al ON al.id=r.aluno_id "
                "JOIN usuario u ON u.id=al.usuario_id LEFT JOIN perfil p ON p.id=u.perfil_id "
                "LEFT JOIN academia a ON a.id=u.academia_id WHERE u.academia_id=e.academia AND " + gate,
                [trans, academiaId, id, instrutorAtor, usuarioAtor, nome, callback, errorCallback]
                (const drogon::orm::Result &rows)
                {
                    std::int64_t alunoId{};
                    std::int64_t itens{};
                    std::optional<std::int64_t> responsavel;
                    std::string nomeTreino;
                    EstadoRecomendacao estado = EstadoRecomendacao::Ok;
                    try
                    {
                        if (rows.empty()) estado = EstadoRecomendacao::NaoEncontrada;
                        else
                        {
                            const auto &row = rows[0];
                            alunoId = row["aluno_id"].as<std::int64_t>();
                            itens = row["itens"].as<std::int64_t>();
                            if (!row["responsavel"].isNull()) responsavel = row["responsavel"].as<std::int64_t>();
                            if (row["status"].as<std::string>() != "RASCUNHO") estado = EstadoRecomendacao::NaoRascunho;
                            else if (row["elegivel"].as<int>() != 1) estado = EstadoRecomendacao::AlunoInelegivel;
                            else if (itens <= 0) estado = EstadoRecomendacao::Vazia;
                            else if (row["inativos"].as<std::int64_t>() > 0) estado = EstadoRecomendacao::ExercicioInativo;
                            else if (row["restritos"].as<std::int64_t>() > 0) estado = EstadoRecomendacao::ExercicioRestrito;
                            nomeTreino = nome ? *nome
                                : "Recomendação #" + std::to_string(id) + " — " + row["hoje"].as<std::string>();
                        }
                    }
                    catch (...)
                    {
                        trans->rollback();
                        errorCallback(failure("Failed to read Recomendacao approval guard"));
                        return;
                    }
                    if (estado != EstadoRecomendacao::Ok) { encerrar(trans, estado, callback); return; }
                    // 2. Workout: tenant of the session, responsible already validated by the guard.
                    trans->execSqlAsync(
                        "INSERT INTO treino(academia_id,nome,descricao,responsavel_instrutor_id) VALUES(?,?,NULL,?) "
                        "RETURNING id",
                        [trans, academiaId, id, instrutorAtor, usuarioAtor, alunoId, itens, callback, errorCallback]
                        (const drogon::orm::Result &created)
                        {
                            std::int64_t treinoId{};
                            try
                            {
                                if (!created.empty()) treinoId = created[0]["id"].as<std::int64_t>();
                            }
                            catch (...) { treinoId = 0; }
                            if (treinoId <= 0) { encerrar(trans, EstadoRecomendacao::Conflito, callback); return; }
                            // 3. Composition: same order convention (dia * 100 + posicao).
                            trans->execSqlAsync(
                                "INSERT INTO treino_exercicio(treino_id,exercicio_id,series,repeticoes,"
                                "descanso_segundos,ordem) SELECT ?,ri.exercicio_id,ri.series,ri.repeticoes,"
                                "ri.descanso_segundos,ri.ordem FROM recomendacao_item ri WHERE ri.recomendacao_id=? "
                                "ORDER BY ri.ordem",
                                [trans, academiaId, id, instrutorAtor, usuarioAtor, alunoId, itens, treinoId,
                                    callback, errorCallback](const drogon::orm::Result &copied)
                                {
                                    if (static_cast<std::int64_t>(copied.affectedRows()) != itens)
                                    { encerrar(trans, EstadoRecomendacao::Conflito, callback); return; }
                                    // 4. Assignment as in TH-46: the association keeps its id.
                                    trans->execSqlAsync(
                                        "INSERT INTO aluno_treino(aluno_id,treino_id) VALUES(?,?) "
                                        "ON CONFLICT(aluno_id) DO UPDATE SET treino_id=excluded.treino_id,"
                                        "atribuido_em=CURRENT_TIMESTAMP RETURNING id,aluno_id,treino_id,atribuido_em",
                                        [trans, academiaId, id, instrutorAtor, usuarioAtor, treinoId,
                                            callback, errorCallback](const drogon::orm::Result &assigned)
                                        {
                                            ResultadoRecomendacao base;
                                            try
                                            {
                                                if (!assigned.empty())
                                                {
                                                    models::AlunoTreino atribuicao;
                                                    atribuicao.id = assigned[0]["id"].as<std::int64_t>();
                                                    atribuicao.alunoId = assigned[0]["aluno_id"].as<std::int64_t>();
                                                    atribuicao.treinoId = assigned[0]["treino_id"].as<std::int64_t>();
                                                    atribuicao.atribuidoEm = assigned[0]["atribuido_em"].as<std::string>();
                                                    base.atribuicao = atribuicao;
                                                }
                                            }
                                            catch (...) { base.atribuicao.reset(); }
                                            if (!base.atribuicao)
                                            { encerrar(trans, EstadoRecomendacao::Conflito, callback); return; }
                                            // 5. Decision: only a draft can still be approved.
                                            trans->execSqlAsync(
                                                "UPDATE recomendacao SET status='APROVADA',treino_id=?,"
                                                "decidido_por_usuario_id=?,decidido_em=CURRENT_TIMESTAMP "
                                                "WHERE id=? AND status='RASCUNHO' RETURNING id",
                                                [trans, academiaId, id, instrutorAtor, usuarioAtor, base,
                                                    callback, errorCallback](const drogon::orm::Result &decided)
                                                {
                                                    if (decided.empty())
                                                    { encerrar(trans, EstadoRecomendacao::Conflito, callback); return; }
                                                    concluirLeitura(trans, academiaId, id, instrutorAtor, usuarioAtor,
                                                        base, callback, errorCallback);
                                                }, errorCallback, treinoId, usuarioAtor, id);
                                        }, errorCallback, alunoId, treinoId);
                                }, errorCallback, treinoId, id);
                        }, errorCallback, academiaId, nomeTreino, responsavel);
                }, errorCallback, academiaId, id, instrutorAtor, usuarioAtor);
        }, drogon::orm::TransactionType::Immediate);
}

void RecomendacaoRepository::rejeitar(std::int64_t academiaId, std::int64_t id,
    std::optional<std::int64_t> instrutorAtor, std::int64_t usuarioAtor, const std::optional<std::string> &motivo,
    ResultadoCallback callback, ErrorCallback errorCallback) const
{
    // Single conditional UPDATE: the first decision wins, the other finds no draft.
    db_->execSqlAsync(
        "WITH entrada(academia,recomendacao,instrutor_ator,usuario_ator,motivo) AS (VALUES (?,?,?,?,?)) "
        "UPDATE recomendacao SET status='REJEITADA',decidido_por_usuario_id=(SELECT usuario_ator FROM entrada),"
        "decidido_em=CURRENT_TIMESTAMP,motivo_rejeicao=(SELECT motivo FROM entrada) "
        "WHERE id=(SELECT recomendacao FROM entrada) AND status='RASCUNHO' AND EXISTS (SELECT 1 FROM entrada e "
        "JOIN aluno al ON al.id=recomendacao.aluno_id JOIN usuario u ON u.id=al.usuario_id "
        "WHERE u.academia_id=e.academia AND " + gate + ") RETURNING id",
        [db = db_, academiaId, id, instrutorAtor, usuarioAtor, callback, errorCallback]
        (const drogon::orm::Result &rows)
        {
            if (rows.empty())
            {
                diagnosticar(db, academiaId, id, std::nullopt, instrutorAtor, usuarioAtor, callback, errorCallback);
                return;
            }
            buscarCom(db, academiaId, id, instrutorAtor, usuarioAtor,
                [callback](const std::optional<models::Recomendacao> &value)
                {
                    ResultadoRecomendacao resultado;
                    if (!value) resultado.estado = EstadoRecomendacao::Conflito;
                    else resultado.recomendacao = value;
                    callback(resultado);
                }, errorCallback);
        }, errorCallback, academiaId, id, instrutorAtor, usuarioAtor, motivo);
}

void RecomendacaoRepository::excluir(std::int64_t academiaId, std::int64_t id,
    std::optional<std::int64_t> instrutorAtor, std::int64_t usuarioAtor,
    ResultadoCallback callback, ErrorCallback errorCallback) const
{
    // TH-68. The item FK is RESTRICT: items go first, in the same IMMEDIATE transaction.
    db_->newTransactionAsync(
        [academiaId, id, instrutorAtor, usuarioAtor, callback = std::move(callback), errorCallback]
        (const std::shared_ptr<drogon::orm::Transaction> &trans)
        {
            if (!trans) { errorCallback(failure("Recomendacao transaction unavailable")); return; }
            // 1. Guard under the write lock taken at BEGIN IMMEDIATE: access first, then status.
            trans->execSqlAsync(
                "WITH entrada(academia,recomendacao,instrutor_ator,usuario_ator) AS (VALUES (?,?,?,?)) "
                "SELECT r.status FROM entrada e JOIN recomendacao r ON r.id=e.recomendacao "
                "JOIN aluno al ON al.id=r.aluno_id JOIN usuario u ON u.id=al.usuario_id "
                "WHERE u.academia_id=e.academia AND " + gate,
                [trans, academiaId, id, instrutorAtor, usuarioAtor, callback, errorCallback]
                (const drogon::orm::Result &rows)
                {
                    EstadoRecomendacao estado = EstadoRecomendacao::Ok;
                    try
                    {
                        if (rows.empty()) estado = EstadoRecomendacao::NaoEncontrada;
                        else if (rows[0]["status"].as<std::string>() != "RASCUNHO")
                            estado = EstadoRecomendacao::NaoRascunho;
                    }
                    catch (...)
                    {
                        trans->rollback();
                        errorCallback(failure("Failed to read Recomendacao deletion guard"));
                        return;
                    }
                    if (estado != EstadoRecomendacao::Ok) { encerrar(trans, estado, callback); return; }
                    // 2. Items: status, tenant and link repeated in the statement.
                    trans->execSqlAsync(
                        "WITH entrada(academia,recomendacao,instrutor_ator,usuario_ator) AS (VALUES (?,?,?,?)) "
                        "DELETE FROM recomendacao_item WHERE recomendacao_id=(SELECT recomendacao FROM entrada) "
                        "AND EXISTS (SELECT 1 FROM entrada e JOIN recomendacao r ON r.id=e.recomendacao "
                        "JOIN aluno al ON al.id=r.aluno_id JOIN usuario u ON u.id=al.usuario_id "
                        "WHERE r.status='RASCUNHO' AND u.academia_id=e.academia AND " + gate + ")",
                        [trans, academiaId, id, instrutorAtor, usuarioAtor, callback, errorCallback]
                        (const drogon::orm::Result &)
                        {
                            // 3. Header: only a draft is deleted; no row means the condition was lost.
                            trans->execSqlAsync(
                                "WITH entrada(academia,recomendacao,instrutor_ator,usuario_ator) "
                                "AS (VALUES (?,?,?,?)) "
                                "DELETE FROM recomendacao WHERE id=(SELECT recomendacao FROM entrada) "
                                "AND status='RASCUNHO' AND EXISTS (SELECT 1 FROM entrada e "
                                "JOIN aluno al ON al.id=recomendacao.aluno_id JOIN usuario u ON u.id=al.usuario_id "
                                "WHERE u.academia_id=e.academia AND " + gate + ") RETURNING id",
                                [trans, callback, errorCallback](const drogon::orm::Result &deleted)
                                {
                                    if (deleted.empty())
                                    { encerrar(trans, EstadoRecomendacao::Conflito, callback); return; }
                                    // The response waits for COMMIT.
                                    responderNoCommit(trans, ResultadoRecomendacao{}, callback, errorCallback);
                                }, errorCallback, academiaId, id, instrutorAtor, usuarioAtor);
                        }, errorCallback, academiaId, id, instrutorAtor, usuarioAtor);
                }, errorCallback, academiaId, id, instrutorAtor, usuarioAtor);
        }, drogon::orm::TransactionType::Immediate);
}
}
