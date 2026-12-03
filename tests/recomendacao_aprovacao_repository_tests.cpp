#include "traininghub/database/SqliteConfig.h"
#include "traininghub/repositories/RecomendacaoRepository.h"

#include <sqlite3.h>
#include <chrono>
#include <filesystem>
#include <fstream>
#include <future>
#include <iostream>
#include <memory>
#include <random>
#include <sstream>
#include <stdexcept>

namespace
{
using Repository = traininghub::repositories::RecomendacaoRepository;
using Resultado = traininghub::repositories::ResultadoRecomendacao;
using Estado = traininghub::repositories::EstadoRecomendacao;
using Ajuste = traininghub::repositories::AjusteItemRecomendacao;
using Recomendacao = traininghub::models::Recomendacao;
using Found = std::optional<Recomendacao>;
namespace optimization = traininghub::optimization;

void require(bool condition, const char *message)
{
    if (!condition) throw std::runtime_error(message);
}

struct TemporaryDatabase
{
    std::filesystem::path directory;
    TemporaryDatabase()
    {
        std::random_device random;
        for (int attempt = 0; attempt < 10; ++attempt)
        {
            const auto candidate = std::filesystem::temp_directory_path()
                / ("th58-repository-" + std::to_string(random()) + "-" + std::to_string(random()));
            if (std::filesystem::create_directory(candidate)) { directory = candidate; return; }
        }
        throw std::runtime_error("Cannot create isolated TH-58 directory");
    }
    ~TemporaryDatabase()
    {
        std::error_code error;
        std::filesystem::remove_all(directory, error);
    }
};

void execute(sqlite3 *db, const std::string &sql)
{
    char *error = nullptr;
    if (sqlite3_exec(db, sql.c_str(), nullptr, nullptr, &error) != SQLITE_OK)
    {
        const std::string message = error ? error : "SQLite fixture failed";
        sqlite3_free(error);
        throw std::runtime_error(message);
    }
}

std::int64_t scalar(sqlite3 *db, const std::string &sql)
{
    sqlite3_stmt *raw = nullptr;
    if (sqlite3_prepare_v2(db, sql.c_str(), -1, &raw, nullptr) != SQLITE_OK)
        throw std::runtime_error("Cannot prepare TH-58 probe");
    const std::unique_ptr<sqlite3_stmt, decltype(&sqlite3_finalize)> statement(raw, sqlite3_finalize);
    if (sqlite3_step(statement.get()) != SQLITE_ROW) throw std::runtime_error("TH-58 probe without row");
    return sqlite3_column_int64(statement.get(), 0);
}

bool noRows(sqlite3 *db, const std::string &sql)
{
    sqlite3_stmt *raw = nullptr;
    if (sqlite3_prepare_v2(db, sql.c_str(), -1, &raw, nullptr) != SQLITE_OK)
        throw std::runtime_error("Cannot prepare TH-58 check");
    const std::unique_ptr<sqlite3_stmt, decltype(&sqlite3_finalize)> statement(raw, sqlite3_finalize);
    return sqlite3_step(statement.get()) == SQLITE_DONE;
}

// Starts an asynchronous Repository call and returns its future; errors become exceptions.
template <typename T, typename Call>
std::future<T> start(Call call)
{
    auto promise = std::make_shared<std::promise<T>>();
    auto future = promise->get_future();
    call([promise](const T &value) { promise->set_value(value); },
        [promise](const drogon::orm::DrogonDbException &error)
        { promise->set_exception(std::make_exception_ptr(std::runtime_error(error.base().what()))); });
    return future;
}

template <typename T>
T finish(std::future<T> &future)
{
    if (future.wait_for(std::chrono::seconds{15}) != std::future_status::ready)
        throw std::runtime_error("TH-58 Repository callback timed out");
    return future.get();
}

template <typename T, typename Call>
T wait(Call call)
{
    auto future = start<T>(std::move(call));
    return finish(future);
}

optimization::ItemRecomendado item(std::int64_t exercicio, std::int64_t ordem)
{
    optimization::ItemRecomendado value;
    value.exercicioId = exercicio;
    value.ordem = ordem;
    return value;
}

// Fixed engine output: the Repository test does not depend on the engine itself.
optimization::ResultadoMotor motor(bool comRecomendacao)
{
    optimization::ResultadoMotor value;
    value.combinacoesAvaliadas = 3;
    if (!comRecomendacao)
    {
        value.motivo = optimization::Motivo::GruposInsuficientes;
        return value;
    }
    optimization::Recomendacao recomendacao;
    recomendacao.pontuacao = 50;
    optimization::DiaRecomendado primeiro;
    primeiro.dia = 1;
    primeiro.exercicios = {item(801, 101), item(803, 102)};
    optimization::DiaRecomendado segundo;
    segundo.dia = 2;
    segundo.exercicios = {item(805, 201)};
    recomendacao.dias = {primeiro, segundo};
    value.recomendacao = recomendacao;
    return value;
}

Resultado salvar(const Repository &repository, std::int64_t academia, std::int64_t aluno,
    std::optional<std::int64_t> instrutor, std::int64_t usuario, bool comRecomendacao = true)
{
    Repository::Calcular calcular = [comRecomendacao](const traininghub::repositories::DadosRecomendacao &dados)
    {
        if (!dados.alunoElegivel || dados.exercicios.empty())
            throw std::runtime_error("Engine called without eligible input");
        return motor(comRecomendacao);
    };
    return wait<Resultado>([&](auto done, auto fail)
    { repository.salvar(academia, aluno, instrutor, usuario, 2, 3, "Peitoral,Costas,Quadríceps", calcular, done, fail); });
}

Found buscar(const Repository &repository, std::int64_t academia, std::int64_t id,
    std::optional<std::int64_t> instrutor = std::nullopt, std::int64_t usuario = 100)
{
    return wait<Found>([&](auto done, auto fail) { repository.buscar(academia, id, instrutor, usuario, done, fail); });
}

Resultado ajustar(const Repository &repository, std::int64_t id, std::int64_t itemId, const Ajuste &ajuste,
    std::optional<std::int64_t> instrutor = std::nullopt, std::int64_t usuario = 100)
{
    return wait<Resultado>([&](auto done, auto fail)
    { repository.ajustarItem(41, id, itemId, instrutor, usuario, ajuste, done, fail); });
}

Resultado remover(const Repository &repository, std::int64_t id, std::int64_t itemId)
{
    return wait<Resultado>([&](auto done, auto fail) { repository.removerItem(41, id, itemId, std::nullopt, 100, done, fail); });
}

Resultado aprovar(const Repository &repository, std::int64_t id, std::optional<std::int64_t> instrutor = std::nullopt,
    std::int64_t usuario = 100, std::optional<std::string> nome = std::nullopt)
{
    return wait<Resultado>([&](auto done, auto fail) { repository.aprovar(41, id, instrutor, usuario, nome, done, fail); });
}

Resultado rejeitar(const Repository &repository, std::int64_t id, std::optional<std::string> motivo = std::nullopt)
{
    return wait<Resultado>([&](auto done, auto fail) { repository.rejeitar(41, id, std::nullopt, 100, motivo, done, fail); });
}

Resultado excluir(const Repository &repository, std::int64_t academia, std::int64_t id,
    std::optional<std::int64_t> instrutor = std::nullopt, std::int64_t usuario = 100)
{
    return wait<Resultado>([&](auto done, auto fail) { repository.excluir(academia, id, instrutor, usuario, done, fail); });
}

Ajuste ajuste(std::int64_t exercicio, std::int64_t ordem, std::optional<std::int64_t> descanso = std::nullopt)
{
    Ajuste value;
    value.exercicioId = exercicio;
    value.series = 4;
    value.repeticoes = 10;
    value.descansoSegundos = descanso;
    value.ordem = ordem;
    return value;
}

std::int64_t novoRascunho(const Repository &repository)
{
    const auto saved = salvar(repository, 41, 901, std::nullopt, 100);
    require(saved.estado == Estado::Ok && saved.recomendacao && saved.recomendacao->status == "RASCUNHO",
        "Draft must be saved");
    return saved.recomendacao->id;
}

void verifyRepository()
{
    traininghub::database::configureSqliteForeignKeys();
    TemporaryDatabase temporary;
    const auto filename = (temporary.directory / "aprovacao.db").generic_string();
    sqlite3 *raw = nullptr;
    const auto opened = sqlite3_open(filename.c_str(), &raw);
    const std::unique_ptr<sqlite3, decltype(&sqlite3_close)> writer(raw, sqlite3_close);
    require(opened == SQLITE_OK, "Cannot open isolated TH-58 fixture");
    const auto root = std::filesystem::path{__FILE__}.parent_path().parent_path();
    for (const auto *name : {"001_initial_schema.sql", "002_canonical_profiles.sql", "003_aluno.sql",
             "004_instrutor.sql", "005_aluno_instrutor.sql", "006_plano.sql", "007_matricula.sql",
             "008_matricula_cancelamento.sql", "009_exercicio.sql", "010_treino.sql", "011_treino_exercicio.sql",
             "012_aluno_treino.sql", "013_restricao_aluno.sql", "014_recomendacao.sql"})
    {
        std::ifstream file(root / "migrations" / name);
        require(file.good(), "Cannot read TH-58 fixture migration");
        std::ostringstream script;
        script << file.rdbuf();
        execute(writer.get(), script.str());
    }
    const auto user = [](int id, int academia, const char *perfil, const char *nome)
    {
        return "INSERT INTO usuario(id,academia_id,perfil_id,nome,email,senha_hash) SELECT " + std::to_string(id) + ","
            + std::to_string(academia) + ",id,'" + nome + "','u" + std::to_string(id) + "@example.test','unused' "
            "FROM perfil WHERE nome='" + perfil + "';";
    };
    execute(writer.get(), "INSERT INTO academia(id,nome) VALUES(41,'A'),(42,'B');"
        + user(100, 41, "Administrador", "Admin") + user(101, 41, "Instrutor", "Instrutor A")
        + user(102, 41, "Instrutor", "Instrutor B") + user(201, 41, "Aluno", "Bruna")
        + user(202, 41, "Aluno", "Ana") + user(110, 42, "Administrador", "Admin B") + user(203, 42, "Aluno", "Externa") +
        "INSERT INTO instrutor(id,usuario_id) VALUES(501,101),(502,102);"
        "INSERT INTO aluno(id,usuario_id,instrutor_id) VALUES(901,201,501),(902,202,502),(903,203,NULL);"
        "INSERT INTO exercicio(id,academia_id,nome,grupo_muscular,ativo) VALUES"
        "(801,41,'Supino','Peitoral',1),(802,41,'Crucifixo','Peitoral',1),(803,41,'Remada','Costas',1),"
        "(804,41,'Puxada','Costas',1),(805,41,'Agachamento','Quadríceps',1),(806,41,'Inativo','Ombros',0),"
        "(807,41,'Desenvolvimento','Ombros',1),(808,42,'Externo','Peitoral',1);");

    auto db = drogon::orm::DbClient::newSqlite3Client("filename=" + filename, 1);
    db->setTimeout(10.0);
    const Repository repository{db};

    // Draft: engine output persisted with the day convention; nothing about workouts changes.
    const auto saved = salvar(repository, 41, 901, std::nullopt, 100);
    require(saved.estado == Estado::Ok && saved.recomendacao && saved.motor, "Draft saved");
    const auto &draft = *saved.recomendacao;
    require(draft.status == "RASCUNHO" && draft.alunoId == 901 && draft.alunoNome == "Bruna"
        && draft.pontuacao == 50 && draft.combinacoesAvaliadas == 3 && draft.diasPorSemana == 2
        && draft.gruposAlvo == std::vector<std::string>{"Peitoral", "Costas", "Quadríceps"}
        && draft.criadoPorUsuarioId == 100 && !draft.treinoId && !draft.decididoEm, "Draft header mapped");
    require(draft.itens.size() == 3 && draft.itens[0].ordem == 101 && draft.itens[1].ordem == 102
        && draft.itens[2].ordem == 201 && draft.itens[0].nome == "Supino" && draft.itens[2].grupoMuscular == "Quadríceps"
        && draft.itens[0].series == 3 && draft.itens[0].repeticoes == 12 && draft.itens[0].descansoSegundos == 60,
        "Draft items mapped in order");
    require(scalar(writer.get(), "SELECT COUNT(*) FROM treino") == 0, "Draft never creates a workout");

    // No recommendation: nothing written. Hidden students: tenant and instructor link.
    const auto before = scalar(writer.get(), "SELECT COUNT(*) FROM recomendacao");
    require(salvar(repository, 41, 901, std::nullopt, 100, false).estado == Estado::SemRecomendacao,
        "Engine without recommendation");
    require(scalar(writer.get(), "SELECT COUNT(*) FROM recomendacao") == before, "Nothing saved without recommendation");
    require(salvar(repository, 41, 903, std::nullopt, 100).estado == Estado::NaoEncontrada, "External student hidden");
    require(salvar(repository, 41, 901, 502, 102).estado == Estado::NaoEncontrada, "Unlinked instructor hidden");
    require(salvar(repository, 41, 901, 501, 102).estado == Estado::NaoEncontrada, "Instructor identity checked");
    require(!buscar(repository, 42, draft.id), "Draft hidden from other tenant");
    require(!buscar(repository, 41, draft.id, 502, 102), "Draft hidden from unlinked instructor");
    require(buscar(repository, 41, draft.id, 501, 101).has_value(), "Draft visible to linked instructor");

    // Adjustments in RASCUNHO: prescription, swap and order; every invalid case keeps the item.
    const auto second = draft.itens[1].id;
    auto adjusted = ajustar(repository, draft.id, second, ajuste(804, 103), 501, 101);
    require(adjusted.estado == Estado::Ok && adjusted.recomendacao, "Linked instructor adjusts");
    require(adjusted.recomendacao->itens[1].exercicioId == 804 && adjusted.recomendacao->itens[1].ordem == 103
        && adjusted.recomendacao->itens[1].series == 4 && !adjusted.recomendacao->itens[1].descansoSegundos,
        "Adjustment persisted");
    require(ajustar(repository, draft.id, second, ajuste(801, 104)).estado == Estado::Repetido, "Duplicate exercise");
    require(ajustar(repository, draft.id, second, ajuste(804, 101)).estado == Estado::Repetido, "Duplicate order");
    require(ajustar(repository, draft.id, second, ajuste(806, 104)).estado == Estado::ExercicioInativo, "Inactive");
    require(ajustar(repository, draft.id, second, ajuste(808, 104)).estado == Estado::ExercicioNaoEncontrado,
        "External exercise");
    require(ajustar(repository, draft.id, second, ajuste(804, 301)).estado == Estado::DiaInvalido, "Day beyond plan");
    require(ajustar(repository, draft.id, 999999, ajuste(804, 104)).estado == Estado::ItemNaoEncontrado, "Missing item");
    require(ajustar(repository, draft.id, second, ajuste(804, 104), 502, 102).estado == Estado::NaoEncontrada,
        "Unlinked instructor cannot adjust");
    execute(writer.get(), "INSERT INTO restricao_aluno(aluno_id,categoria,grupo_muscular,criado_por_usuario_id,"
        "atualizado_por_usuario_id) VALUES(901,'lesao','Ombros',100,100);");
    require(ajustar(repository, draft.id, second, ajuste(807, 104)).estado == Estado::ExercicioRestrito,
        "Restricted group");
    require(buscar(repository, 41, draft.id)->itens[1].exercicioId == 804, "Rejected adjustments keep the item");

    // Removal of a draft item.
    require(remover(repository, draft.id, draft.itens[2].id).estado == Estado::Ok, "Item removed");
    require(remover(repository, draft.id, draft.itens[2].id).estado == Estado::ItemNaoEncontrado, "Removed item gone");
    require(buscar(repository, 41, draft.id)->itens.size() == 2, "Two items left");

    // Approval by the linked instructor: workout, composition, assignment and decision together.
    const auto approved = aprovar(repository, draft.id, 501, 101);
    require(approved.estado == Estado::Ok && approved.recomendacao && approved.atribuicao, "Approved");
    const auto treino = approved.recomendacao->treinoId.value_or(0);
    require(approved.recomendacao->status == "APROVADA" && treino > 0
        && approved.recomendacao->decididoPorUsuarioId == 101 && approved.recomendacao->decididoEm, "Decision stored");
    require(approved.atribuicao->alunoId == 901 && approved.atribuicao->treinoId == treino, "Assignment returned");
    const auto id = std::to_string(treino);
    require(scalar(writer.get(), "SELECT responsavel_instrutor_id FROM treino WHERE id=" + id) == 501
        && scalar(writer.get(), "SELECT academia_id FROM treino WHERE id=" + id) == 41
        && scalar(writer.get(), "SELECT nome LIKE 'Recomendação #" + std::to_string(draft.id) + " — %' FROM treino "
            "WHERE id=" + id) == 1, "Workout created with automatic name and the instructor as responsible");
    require(scalar(writer.get(), "SELECT COUNT(*) FROM treino_exercicio WHERE treino_id=" + id) == 2,
        "Composition has exactly the draft items");
    require(scalar(writer.get(), "SELECT COUNT(*) FROM treino_exercicio WHERE treino_id=" + id
        + " AND ((exercicio_id=801 AND ordem=101 AND series=3) OR (exercicio_id=804 AND ordem=103 AND series=4 "
        "AND descanso_segundos IS NULL))") == 2, "Composition copied with the adjusted values");
    require(scalar(writer.get(), "SELECT treino_id FROM aluno_treino WHERE aluno_id=901") == treino, "Assigned");
    const auto assignment = scalar(writer.get(), "SELECT id FROM aluno_treino WHERE aluno_id=901");

    // A decided recommendation accepts nothing else.
    require(aprovar(repository, draft.id).estado == Estado::NaoRascunho, "Approve twice");
    require(rejeitar(repository, draft.id).estado == Estado::NaoRascunho, "Reject after approval");
    require(ajustar(repository, draft.id, second, ajuste(804, 105)).estado == Estado::NaoRascunho, "Adjust after approval");
    require(remover(repository, draft.id, second).estado == Estado::NaoRascunho, "Remove after approval");
    require(scalar(writer.get(), "SELECT COUNT(*) FROM treino") == 1, "Still one workout");

    // Rejection creates nothing and freezes the draft.
    const auto rejectedId = novoRascunho(repository);
    const auto rejected = rejeitar(repository, rejectedId, std::string{"Prefiro outro plano"});
    require(rejected.estado == Estado::Ok && rejected.recomendacao->status == "REJEITADA"
        && rejected.recomendacao->motivoRejeicao == std::optional<std::string>{"Prefiro outro plano"}
        && !rejected.recomendacao->treinoId, "Rejected");
    require(scalar(writer.get(), "SELECT COUNT(*) FROM treino") == 1, "Rejection creates no workout");
    const auto rejectedItem = rejected.recomendacao->itens[0].id;
    require(ajustar(repository, rejectedId, rejectedItem, ajuste(802, 104)).estado == Estado::NaoRascunho,
        "Adjust after rejection");
    require(aprovar(repository, rejectedId).estado == Estado::NaoRascunho, "Approve after rejection");

    // A restriction created after the draft blocks approval and the rollback leaves nothing behind.
    const auto blockedId = novoRascunho(repository);
    execute(writer.get(), "INSERT INTO restricao_aluno(aluno_id,categoria,grupo_muscular,criado_por_usuario_id,"
        "atualizado_por_usuario_id) VALUES(901,'lesao','Peitoral',100,100);");
    require(aprovar(repository, blockedId).estado == Estado::ExercicioRestrito, "Late restriction blocks approval");
    require(scalar(writer.get(), "SELECT COUNT(*) FROM treino") == 1
        && scalar(writer.get(), "SELECT treino_id FROM aluno_treino WHERE aluno_id=901") == treino
        && scalar(writer.get(), "SELECT status='RASCUNHO' FROM recomendacao WHERE id=" + std::to_string(blockedId)) == 1,
        "Blocked approval wrote nothing");
    execute(writer.get(), "UPDATE restricao_aluno SET ativo=0 WHERE grupo_muscular='Peitoral';"
        "UPDATE exercicio SET ativo=0 WHERE id=805;");
    require(aprovar(repository, blockedId).estado == Estado::ExercicioInativo, "Inactive exercise blocks approval");
    execute(writer.get(), "UPDATE exercicio SET ativo=1 WHERE id=805;");

    // Administrative approval: responsible is the student's eligible instructor; assignment keeps its id.
    const auto admin = aprovar(repository, blockedId, std::nullopt, 100, std::string{"Plano novo"});
    require(admin.estado == Estado::Ok && admin.recomendacao->treinoId, "Admin approves");
    const auto adminTreino = std::to_string(*admin.recomendacao->treinoId);
    require(scalar(writer.get(), "SELECT responsavel_instrutor_id FROM treino WHERE id=" + adminTreino) == 501
        && scalar(writer.get(), "SELECT nome='Plano novo' FROM treino WHERE id=" + adminTreino) == 1
        && scalar(writer.get(), "SELECT treino_id FROM aluno_treino WHERE aluno_id=901") == *admin.recomendacao->treinoId
        && scalar(writer.get(), "SELECT id FROM aluno_treino WHERE aluno_id=901") == assignment,
        "Replacement keeps the association id");
    execute(writer.get(), "UPDATE usuario SET ativo=0 WHERE id=101;");
    const auto noInstructorId = novoRascunho(repository);
    const auto noInstructor = aprovar(repository, noInstructorId);
    require(noInstructor.estado == Estado::Ok, "Admin approves with ineligible instructor");
    require(scalar(writer.get(), "SELECT responsavel_instrutor_id IS NULL FROM treino WHERE id="
        + std::to_string(*noInstructor.recomendacao->treinoId)) == 1, "Ineligible instructor is not responsible");
    execute(writer.get(), "UPDATE usuario SET ativo=1 WHERE id=101;");

    // Concurrent decisions: exactly one wins, the other sees a decided recommendation.
    const auto raceId = novoRascunho(repository);
    auto first = start<Resultado>([&](auto done, auto fail)
    { repository.aprovar(41, raceId, std::nullopt, 100, std::nullopt, done, fail); });
    auto other = start<Resultado>([&](auto done, auto fail)
    { repository.aprovar(41, raceId, std::nullopt, 100, std::nullopt, done, fail); });
    const auto a = finish(first);
    const auto b = finish(other);
    require((a.estado == Estado::Ok) != (b.estado == Estado::Ok)
        && (a.estado == Estado::NaoRascunho || b.estado == Estado::NaoRascunho), "Double approval: one wins");
    const auto mixedId = novoRascunho(repository);
    auto approve = start<Resultado>([&](auto done, auto fail)
    { repository.aprovar(41, mixedId, std::nullopt, 100, std::nullopt, done, fail); });
    auto reject = start<Resultado>([&](auto done, auto fail)
    { repository.rejeitar(41, mixedId, std::nullopt, 100, std::nullopt, done, fail); });
    const auto c = finish(approve);
    const auto d = finish(reject);
    require((c.estado == Estado::Ok) != (d.estado == Estado::Ok)
        && (c.estado == Estado::NaoRascunho || d.estado == Estado::NaoRascunho), "Approve and reject: one wins");
    require(scalar(writer.get(), "SELECT COUNT(*) FROM recomendacao WHERE status='APROVADA' AND treino_id IS NULL") == 0,
        "Approved always has a workout");

    // Empty draft and ineligible student.
    const auto emptyId = novoRascunho(repository);
    const auto emptyDraft = buscar(repository, 41, emptyId);
    require(emptyDraft.has_value(), "Empty candidate visible");
    for (const auto &value : emptyDraft->itens)
        require(remover(repository, emptyId, value.id).estado == Estado::Ok, "Item removed from empty candidate");
    require(aprovar(repository, emptyId).estado == Estado::Vazia, "Empty draft cannot be approved");
    const auto ineligibleId = novoRascunho(repository);
    execute(writer.get(), "UPDATE usuario SET ativo=0 WHERE id=201;");
    require(aprovar(repository, ineligibleId).estado == Estado::AlunoInelegivel, "Ineligible student");
    require(salvar(repository, 41, 901, std::nullopt, 100).estado == Estado::AlunoInelegivel, "Ineligible draft");
    execute(writer.get(), "UPDATE usuario SET ativo=1 WHERE id=201;");

    // Lists: tenant, instructor link and status filter; linked students of the instructor.
    const auto all = wait<std::vector<Recomendacao>>([&](auto done, auto fail)
    { repository.listar(41, std::nullopt, std::nullopt, 100, done, fail); });
    require(!all.empty() && all.front().id > all.back().id && all.front().alunoNome == "Bruna", "Academy list");
    const auto drafts = wait<std::vector<Recomendacao>>([&](auto done, auto fail)
    { repository.listar(41, std::string{"RASCUNHO"}, std::nullopt, 100, done, fail); });
    for (const auto &value : drafts) require(value.status == "RASCUNHO", "Status filter");
    require(wait<std::vector<Recomendacao>>([&](auto done, auto fail)
    { repository.listar(41, std::nullopt, 502, 102, done, fail); }).empty(), "Instructor sees only linked students");
    require(wait<std::vector<Recomendacao>>([&](auto done, auto fail)
    { repository.listar(42, std::nullopt, std::nullopt, 110, done, fail); }).empty(), "Other tenant sees nothing");
    const auto linked = wait<std::vector<traininghub::repositories::AlunoVinculado>>([&](auto done, auto fail)
    { repository.listarAlunosDoInstrutor(41, 501, 101, done, fail); });
    require(linked.size() == 1 && linked[0].id == 901 && linked[0].nome == "Bruna" && linked[0].elegivel,
        "Linked students");
    require(wait<std::vector<traininghub::repositories::AlunoVinculado>>([&](auto done, auto fail)
    { repository.listarAlunosDoInstrutor(41, 501, 102, done, fail); }).empty(), "Instructor identity checked");
    const auto perAluno = wait<std::optional<std::vector<Recomendacao>>>([&](auto done, auto fail)
    { repository.listarPorAluno(41, 902, std::nullopt, 100, done, fail); });
    require(perAluno && perAluno->empty(), "Accessible student without recommendations");
    require(!wait<std::optional<std::vector<Recomendacao>>>([&](auto done, auto fail)
    { repository.listarPorAluno(41, 903, std::nullopt, 100, done, fail); }), "External student hidden in list");

    // TH-68: physical deletion of a draft and its items; decided recommendations stay.
    const auto doomedId = novoRascunho(repository);
    const auto doomed = std::to_string(doomedId);
    require(scalar(writer.get(), "SELECT COUNT(*) FROM recomendacao_item WHERE recomendacao_id=" + doomed) == 3,
        "Draft to delete has items");
    require(excluir(repository, 42, doomedId, std::nullopt, 110).estado == Estado::NaoEncontrada,
        "Other tenant cannot delete");
    require(excluir(repository, 41, doomedId, 502, 102).estado == Estado::NaoEncontrada,
        "Unlinked instructor cannot delete");
    require(excluir(repository, 41, doomedId, 501, 102).estado == Estado::NaoEncontrada,
        "Instructor identity checked on delete");
    require(excluir(repository, 41, 999999).estado == Estado::NaoEncontrada, "Missing recommendation");
    require(excluir(repository, 41, doomedId, 501, 101).estado == Estado::Ok, "Linked instructor deletes draft");
    require(scalar(writer.get(), "SELECT COUNT(*) FROM recomendacao WHERE id=" + doomed) == 0
        && scalar(writer.get(), "SELECT COUNT(*) FROM recomendacao_item WHERE recomendacao_id=" + doomed) == 0,
        "Draft and items deleted");
    require(!buscar(repository, 41, doomedId), "Deleted draft gone");
    require(excluir(repository, 41, doomedId).estado == Estado::NaoEncontrada, "Delete twice");
    const auto workouts = scalar(writer.get(), "SELECT COUNT(*) FROM treino");
    require(excluir(repository, 41, draft.id).estado == Estado::NaoRascunho, "Approved is not deleted");
    require(excluir(repository, 41, rejectedId).estado == Estado::NaoRascunho, "Rejected is not deleted");
    require(scalar(writer.get(), "SELECT COUNT(*) FROM recomendacao WHERE id IN (" + std::to_string(draft.id) + ","
        + std::to_string(rejectedId) + ")") == 2
        && scalar(writer.get(), "SELECT COUNT(*) FROM recomendacao_item WHERE recomendacao_id="
            + std::to_string(draft.id)) == 2
        && scalar(writer.get(), "SELECT COUNT(*) FROM treino") == workouts, "Decided recommendations intact");
    const auto contestedId = novoRascunho(repository);
    auto removal = start<Resultado>([&](auto done, auto fail)
    { repository.excluir(41, contestedId, std::nullopt, 100, done, fail); });
    auto approval = start<Resultado>([&](auto done, auto fail)
    { repository.aprovar(41, contestedId, std::nullopt, 100, std::nullopt, done, fail); });
    const auto e = finish(removal);
    const auto f = finish(approval);
    const auto contested = std::to_string(contestedId);
    require((e.estado == Estado::Ok && f.estado == Estado::NaoEncontrada
            && scalar(writer.get(), "SELECT COUNT(*) FROM recomendacao WHERE id=" + contested) == 0
            && scalar(writer.get(), "SELECT COUNT(*) FROM treino") == workouts)
        || (f.estado == Estado::Ok && e.estado == Estado::NaoRascunho
            && scalar(writer.get(), "SELECT status='APROVADA' FROM recomendacao WHERE id=" + contested) == 1),
        "Delete and approve: one wins");

    require(noRows(writer.get(), "PRAGMA foreign_key_check"), "Foreign keys intact");
    db->closeAll();
}
}

int main()
{
    try
    {
        verifyRepository();
        std::cout << "TH-58 real Repository passed: draft in one transaction, adjustments only in RASCUNHO, approval "
                     "creates and assigns the workout atomically, rejection creates nothing, late restriction blocks "
                     "with rollback, concurrent decisions, tenant and instructor link.\n";
        return 0;
    }
    catch (const std::exception &error)
    {
        std::cerr << error.what() << '\n';
        return 1;
    }
}
