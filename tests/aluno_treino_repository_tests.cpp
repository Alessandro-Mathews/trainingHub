#include "traininghub/database/SqliteConfig.h"
#include "traininghub/repositories/AlunoTreinoRepository.h"

#include <sqlite3.h>
#include <algorithm>
#include <chrono>
#include <filesystem>
#include <fstream>
#include <future>
#include <iostream>
#include <limits>
#include <memory>
#include <random>
#include <sstream>
#include <stdexcept>
#include <utility>

namespace
{
using Association = traininghub::models::AlunoTreino;
using Repository = traininghub::repositories::AlunoTreinoRepository;
using Context = traininghub::repositories::ContextoAtribuicaoAlunoTreino;
using Consultation = traininghub::repositories::ConsultaAlunoTreino;
using Rows = std::vector<std::vector<std::optional<std::string>>>;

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
                / ("th46-repository-" + std::to_string(random()) + "-" + std::to_string(random()));
            if (std::filesystem::create_directory(candidate)) { directory = candidate; return; }
        }
        throw std::runtime_error("Cannot create isolated AlunoTreino directory");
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

Rows query(sqlite3 *db, const std::string &sql)
{
    sqlite3_stmt *raw = nullptr;
    const auto prepared = sqlite3_prepare_v2(db, sql.c_str(), -1, &raw, nullptr);
    const std::unique_ptr<sqlite3_stmt, decltype(&sqlite3_finalize)> statement(raw, sqlite3_finalize);
    require(prepared == SQLITE_OK, "Cannot prepare independent SQLite query");
    Rows rows;
    int result;
    while ((result = sqlite3_step(statement.get())) == SQLITE_ROW)
    {
        std::vector<std::optional<std::string>> row;
        for (int column = 0; column < sqlite3_column_count(statement.get()); ++column)
        {
            if (sqlite3_column_type(statement.get(), column) == SQLITE_NULL) row.emplace_back(std::nullopt);
            else row.emplace_back(std::string(reinterpret_cast<const char *>(sqlite3_column_text(statement.get(), column)),
                sqlite3_column_bytes(statement.get(), column)));
        }
        rows.push_back(std::move(row));
    }
    require(result == SQLITE_DONE, "Independent SQLite query failed");
    return rows;
}

Rows snapshot(sqlite3 *db)
{
    return query(db, "SELECT id,aluno_id,treino_id,atribuido_em FROM aluno_treino ORDER BY id");
}

template <typename T> struct Outcome
{
    T value{};
    bool failed{};
};

template <typename T, typename Operation> Outcome<T> awaitRepository(Operation operation)
{
    auto promise = std::make_shared<std::promise<Outcome<T>>>();
    auto future = promise->get_future();
    operation([promise](const T &value) { promise->set_value({value, false}); },
        [promise](const drogon::orm::DrogonDbException &) { promise->set_value({T{}, true}); });
    if (future.wait_for(std::chrono::seconds{10}) != std::future_status::ready)
        throw std::runtime_error("AlunoTreino Repository callback timed out");
    return future.get();
}

void checkReturned(sqlite3 *db, const Association &value)
{
    const std::vector<std::optional<std::string>> expected{std::to_string(value.id), std::to_string(value.alunoId),
        std::to_string(value.treinoId), value.atribuidoEm};
    const auto rows = snapshot(db);
    require(std::find(rows.begin(), rows.end(), expected) != rows.end(),
        "RETURNING must match all four independently persisted association fields");
}

void verifyRepository()
{
    traininghub::database::configureSqliteForeignKeys();
    TemporaryDatabase temporary;
    const auto filename = (temporary.directory / "aluno_treino.db").generic_string();
    sqlite3 *raw = nullptr;
    const auto opened = sqlite3_open(filename.c_str(), &raw);
    const std::unique_ptr<sqlite3, decltype(&sqlite3_close)> writer(raw, sqlite3_close);
    require(opened == SQLITE_OK, "Cannot open isolated AlunoTreino fixture");
    const auto root = std::filesystem::path{__FILE__}.parent_path().parent_path();
    for (const auto *name : {"001_initial_schema.sql", "002_canonical_profiles.sql", "003_aluno.sql",
             "004_instrutor.sql", "005_aluno_instrutor.sql", "006_plano.sql", "007_matricula.sql",
             "008_matricula_cancelamento.sql", "009_exercicio.sql", "010_treino.sql", "011_treino_exercicio.sql",
             "012_aluno_treino.sql"})
    {
        std::ifstream file(root / "migrations" / name);
        require(file.good(), "Cannot read AlunoTreino fixture migration");
        std::ostringstream script;
        script << file.rdbuf();
        execute(writer.get(), script.str());
    }
    execute(writer.get(), "INSERT INTO academia(id,nome) VALUES(41,'A'),(42,'B');"
        "INSERT INTO usuario(id,academia_id,perfil_id,nome,email,senha_hash) "
        "SELECT 101,41,id,'Instructor A','i101@example.test','unused' FROM perfil WHERE nome='Instrutor';"
        "INSERT INTO usuario(id,academia_id,perfil_id,nome,email,senha_hash) "
        "SELECT 102,41,id,'Instructor B','i102@example.test','unused' FROM perfil WHERE nome='Instrutor';"
        "INSERT INTO usuario(id,academia_id,perfil_id,nome,email,senha_hash) "
        "SELECT 103,42,id,'External instructor','i103@example.test','unused' FROM perfil WHERE nome='Instrutor';"
        "INSERT INTO usuario(id,academia_id,perfil_id,nome,email,senha_hash) "
        "SELECT 104,41,id,'Replacement instructor user','i104@example.test','unused' FROM perfil WHERE nome='Instrutor';"
        "INSERT INTO instrutor(id,usuario_id) VALUES(501,101),(502,102),(601,103);");
    for (int offset = 1; offset <= 11; ++offset)
    {
        const auto user = std::to_string(200 + offset);
        execute(writer.get(), "INSERT INTO usuario(id,academia_id,perfil_id,nome,email,senha_hash) SELECT "
            + user + "," + (offset == 7 ? "42" : "41") + ",id,'Student','s" + user
            + "@example.test','unused' FROM perfil WHERE nome='Aluno';"
            "INSERT INTO aluno(id,usuario_id,instrutor_id) VALUES(" + std::to_string(900 + offset) + "," + user + ","
            + (offset == 2 ? "502" : offset == 3 ? "NULL" : offset == 7 ? "601" : "501") + ");");
    }
    execute(writer.get(), "UPDATE usuario SET ativo=0 WHERE id=204;"
        "UPDATE usuario SET perfil_id=(SELECT id FROM perfil WHERE nome='Instrutor') WHERE id=205;"
        "INSERT INTO treino(id,academia_id,nome,descricao,responsavel_instrutor_id,ativo) VALUES"
        "(701,41,'Owned','Description',501,1),(702,41,'Replacement',NULL,501,1),"
        "(703,41,'Other owner',NULL,502,1),(704,41,'Unassigned',NULL,NULL,1),"
        "(705,41,'Inactive',NULL,501,0),(706,42,'External',NULL,601,1);"
        "INSERT INTO exercicio(id,academia_id,nome,descricao,grupo_muscular) VALUES"
        "(801,41,'One',NULL,'Peitoral'),(802,41,'Two','Exercise description','Costas'),"
        "(803,41,'Three',NULL,'Ombros'),(804,42,'External exercise',NULL,'Peitoral');"
        "INSERT INTO treino_exercicio(id,treino_id,exercicio_id,series,repeticoes,descanso_segundos,ordem) VALUES"
        "(1001,701,801,3,12,NULL,10),(1002,701,802,4,8,0,2),(1003,701,803,5,6,90,5);");

    // The compiled Repository owns every operation under test. This independent
    // SQLite connection changes committed state after pre-reads and observes persistence.
    auto db = drogon::orm::DbClient::newSqlite3Client("filename=" + filename, 1);
    db->setTimeout(5.0);
    Repository repository{db};
    const auto actorUser = [](std::optional<std::int64_t> actor) -> std::int64_t
    {
        if (actor == 501) return 101;
        if (actor == 502) return 102;
        if (actor == 601) return 103;
        return 0;
    };
    const auto assign = [&](std::int64_t tenant, std::int64_t aluno, std::int64_t treino,
                            std::optional<std::int64_t> actor = std::nullopt)
    {
        return awaitRepository<std::optional<Association>>([&](auto success, auto error)
            { repository.atribuir(tenant, aluno, treino, actor, actorUser(actor), success, error); });
    };
    const auto context = [&](std::int64_t tenant, std::int64_t aluno, std::int64_t treino)
    {
        return awaitRepository<Context>([&](auto success, auto error)
            { repository.verificarAtribuicao(tenant, aluno, treino, success, error); });
    };
    const auto read = [&](std::int64_t tenant, std::int64_t aluno,
                          std::optional<std::int64_t> actor = std::nullopt)
    {
        return awaitRepository<std::optional<Consultation>>([&](auto success, auto error)
            { repository.buscarPorAluno(tenant, aluno, actor, actorUser(actor), success, error); });
    };
    const auto self = [&](std::int64_t tenant, std::int64_t usuario)
    {
        return awaitRepository<std::optional<Consultation>>([&](auto success, auto error)
            { repository.buscarPorUsuario(tenant, usuario, success, error); });
    };
    const auto requireAssociation = [&](const Outcome<std::optional<Association>> &result, const char *message)
    {
        require(!result.failed && result.value.has_value(), message);
        checkReturned(writer.get(), *result.value);
        return *result.value;
    };
    const auto reject = [&](std::int64_t tenant, std::int64_t aluno, std::int64_t treino,
                            std::optional<std::int64_t> actor, const char *message)
    {
        const auto before = snapshot(writer.get());
        const auto result = assign(tenant, aluno, treino, actor);
        require(!result.failed && !result.value, message);
        require(snapshot(writer.get()) == before, "Rejected assignment must preserve every persisted association");
    };
    const auto requireProjection = [&](const Outcome<std::optional<Consultation>> &result, const char *message)
    {
        require(!result.failed && result.value && result.value->treino, message);
        return *result.value->treino;
    };

    const auto empty = read(41, 911);
    require(!empty.failed && empty.value && !empty.value->treino,
        "Existing local student without assignment must remain distinguishable from missing student");
    require(!read(41, 999999).value && !read(41, 907).value, "Administrative reads must hide absent/foreign students");
    require(!self(41, 999999).value && !self(41, 207).value, "Self reads must hide absent/foreign user specialization");
    const auto initialContext = context(41, 901, 701);
    require(!initialContext.failed && initialContext.value.alunoExiste && initialContext.value.alunoElegivel
        && initialContext.value.treinoExiste && initialContext.value.treinoAtivo
        && initialContext.value.instrutorAluno == 501 && initialContext.value.responsavelTreino == 501
        && !initialContext.value.treinoAtual, "Real eligibility pre-read must bind all contextual fields");
    require(!context(41, 907, 701).value.alunoExiste && !context(41, 901, 706).value.treinoExiste,
        "Pre-read must classify foreign targets as absent");
    const auto initialStart = *query(writer.get(), "SELECT CURRENT_TIMESTAMP")[0][0];
    auto assigned = requireAssociation(assign(41, 901, 701, 501), "Initial own assignment failed");
    const auto initialEnd = *query(writer.get(), "SELECT CURRENT_TIMESTAMP")[0][0];
    require(assigned.alunoId == 901 && assigned.treinoId == 701 && assigned.id > 0 && assigned.atribuidoEm.size() == 19,
        "Initial assignment must return exact model fields through real bindings/RETURNING");
    require(initialStart <= assigned.atribuidoEm && assigned.atribuidoEm <= initialEnd,
        "Initial assignment timestamp must use the actual SQLite write moment");
    execute(writer.get(), "UPDATE aluno_treino SET atribuido_em='2001-02-03 04:05:06' WHERE aluno_id=901");
    assigned.atribuidoEm = "2001-02-03 04:05:06";
    const auto idempotent = requireAssociation(assign(41, 901, 701, 501), "Idempotent own assignment failed");
    require(idempotent.id == assigned.id && idempotent.atribuidoEm == assigned.atribuidoEm,
        "Idempotent assignment must preserve association ID and original timestamp");
    execute(writer.get(), "UPDATE treino SET ativo=0 WHERE id=701");
    const auto inactiveIdempotent = requireAssociation(assign(41, 901, 701, 501), "Same historical inactive Treino must remain idempotent");
    require(inactiveIdempotent.id == assigned.id && inactiveIdempotent.atribuidoEm == assigned.atribuidoEm,
        "Inactive historical idempotence must preserve identity/timestamp");
    reject(41, 906, 705, std::nullopt, "New reference to inactive Treino must not persist");
    reject(41, 901, 705, std::nullopt, "Switch to inactive Treino must not persist");
    const auto replacementStart = *query(writer.get(), "SELECT CURRENT_TIMESTAMP")[0][0];
    const auto replacement = requireAssociation(assign(41, 901, 702, 501), "Replacement with active own Treino failed");
    const auto replacementEnd = *query(writer.get(), "SELECT CURRENT_TIMESTAMP")[0][0];
    require(replacement.id == assigned.id && replacement.treinoId == 702
        && replacement.atribuidoEm != assigned.atribuidoEm && replacementStart <= replacement.atribuidoEm
        && replacement.atribuidoEm <= replacementEnd,
        "Replacement must preserve ID and update the assignment timestamp");
    execute(writer.get(), "UPDATE treino SET ativo=1 WHERE id=701");
    requireAssociation(assign(41, 901, 701, 501), "Restore own active assignment failed");
    requireAssociation(assign(42, 907, 706, 601), "External tenant positive assignment failed");
    requireAssociation(assign(41, 902, 703, 502), "Second instructor positive assignment failed");
    requireAssociation(assign(41, 903, 704), "Administrative unassigned-parent assignment failed");

    reject(41, 907, 706, std::nullopt, "Write must restrict student tenant even when both targets are external");
    reject(41, 907, 701, std::nullopt, "Write must reject foreign student with local Treino");
    reject(41, 901, 706, std::nullopt, "Write must reject local student with foreign Treino");
    reject(42, 907, 701, std::nullopt, "Write must enforce equal student/Treino tenants bidirectionally");
    reject(41, 999999, 701, std::nullopt, "Write must reject nonexistent student");
    reject(41, 901, 999999, std::nullopt, "Write must reject nonexistent Treino");
    reject(41, 904, 701, std::nullopt, "Write must reject inactive student's Usuario");
    reject(41, 905, 701, std::nullopt, "Write must reject noncanonical student profile");
    reject(41, 902, 701, 501, "Write must restrict current Aluno-Instrutor link");
    reject(41, 903, 701, 501, "Write must reject student without Instructor link");
    reject(41, 901, 703, 501, "Write must restrict target Treino ownership");
    reject(41, 901, 704, 501, "Write must reject unassigned target Treino for Instructor");
    reject(41, 901, 701, 101, "Usuario ID must not substitute for Instrutor specialization ID");
    reject(41, 901, 701, 999999, "Write must reject absent Instructor specialization");

    // Current link and ownership remain mandatory even for the same persisted Treino.
    require(context(41, 901, 701).value.instrutorAluno == 501, "Link pre-read must observe original Instructor");
    execute(writer.get(), "UPDATE aluno SET instrutor_id=502 WHERE id=901");
    reject(41, 901, 701, 501, "Idempotent write must reject link lost after pre-read");
    reject(41, 901, 702, 501, "Replacement must reject link lost after pre-read");
    execute(writer.get(), "UPDATE aluno SET instrutor_id=501 WHERE id=901");
    require(context(41, 901, 701).value.responsavelTreino == 501, "Owner pre-read must observe own Treino");
    execute(writer.get(), "UPDATE treino SET responsavel_instrutor_id=502 WHERE id=701");
    reject(41, 901, 701, 501, "Idempotent write must reject ownership lost after pre-read");
    execute(writer.get(), "UPDATE treino SET responsavel_instrutor_id=501 WHERE id=701");
    require(context(41, 901, 702).value.responsavelTreino == 501, "Replacement pre-read must observe own destination");
    execute(writer.get(), "UPDATE treino SET responsavel_instrutor_id=502 WHERE id=702");
    reject(41, 901, 702, 501, "Replacement must reject target ownership lost after pre-read");
    execute(writer.get(), "UPDATE treino SET responsavel_instrutor_id=501 WHERE id=702");

    const auto studentRace = [&](const std::string &mutation, const std::string &restore, const char *message)
    {
        const auto before = context(41, 901, 702);
        require(!before.failed && before.value.alunoElegivel && before.value.treinoAtivo,
            "Eligibility race pre-read must see valid local targets");
        execute(writer.get(), mutation);
        reject(41, 901, 702, std::nullopt, message);
        reject(41, 901, 701, 501, message);
        execute(writer.get(), restore);
    };
    studentRace("UPDATE usuario SET ativo=0 WHERE id=201", "UPDATE usuario SET ativo=1 WHERE id=201",
        "Write must revalidate student activity after pre-read");
    studentRace("UPDATE usuario SET perfil_id=(SELECT id FROM perfil WHERE nome='Instrutor') WHERE id=201",
        "UPDATE usuario SET perfil_id=(SELECT id FROM perfil WHERE nome='Aluno') WHERE id=201",
        "Write must revalidate canonical student profile after pre-read");
    studentRace("UPDATE perfil SET ativo=0 WHERE nome='Aluno'", "UPDATE perfil SET ativo=1 WHERE nome='Aluno'",
        "Write must revalidate student profile activity after pre-read");
    studentRace("UPDATE academia SET ativo=0 WHERE id=41", "UPDATE academia SET ativo=1 WHERE id=41",
        "Write must revalidate academy activity after pre-read");
    studentRace("UPDATE usuario SET academia_id=42 WHERE id=201", "UPDATE usuario SET academia_id=41 WHERE id=201",
        "Write must reject student tenant changed after pre-read");
    require(context(41, 901, 702).value.treinoAtivo, "Treino activity pre-read must observe active destination");
    execute(writer.get(), "UPDATE treino SET ativo=0 WHERE id=702");
    reject(41, 901, 702, std::nullopt, "Write must reject destination inactivated after pre-read");
    execute(writer.get(), "UPDATE treino SET ativo=1 WHERE id=702");
    require(context(41, 901, 702).value.treinoExiste, "Treino tenant pre-read must observe local destination");
    execute(writer.get(), "UPDATE treino SET academia_id=42 WHERE id=702");
    reject(41, 901, 702, std::nullopt, "Write must reject Treino tenant changed after pre-read");
    execute(writer.get(), "UPDATE treino SET academia_id=41 WHERE id=702");

    for (const auto &change : std::vector<std::pair<std::string, std::string>>{
             {"UPDATE usuario SET ativo=0 WHERE id=101", "UPDATE usuario SET ativo=1 WHERE id=101"},
             {"UPDATE usuario SET perfil_id=(SELECT id FROM perfil WHERE nome='Aluno') WHERE id=101",
              "UPDATE usuario SET perfil_id=(SELECT id FROM perfil WHERE nome='Instrutor') WHERE id=101"},
             {"UPDATE perfil SET ativo=0 WHERE nome='Instrutor'", "UPDATE perfil SET ativo=1 WHERE nome='Instrutor'"}})
    {
        execute(writer.get(), change.first);
        reject(41, 901, 701, 501, "Idempotent Instructor write must revalidate actor eligibility");
        reject(41, 901, 702, 501, "Replacement Instructor write must revalidate actor eligibility");
        requireAssociation(assign(41, 908, 701), "Administrative assignment must not depend on historical responsible eligibility");
        execute(writer.get(), change.second);
    }
    require(context(41, 901, 701).value.responsavelTreino == 501,
        "Specialization pre-read must observe original responsible Instructor");
    execute(writer.get(), "UPDATE instrutor SET usuario_id=104 WHERE id=501");
    reject(41, 901, 701, 501, "Idempotent write must bind the effective Instructor specialization to authenticated Usuario");
    reject(41, 901, 702, 501, "Replacement must reject Instructor specialization rebound after actor lookup");
    const auto reboundRead = read(41, 901, 501);
    require(!reboundRead.failed && !reboundRead.value,
        "Instructor read must reject specialization rebound to another eligible Usuario after actor lookup");
    execute(writer.get(), "UPDATE instrutor SET usuario_id=101 WHERE id=501");
    requireProjection(read(41, 901, 501), "Restored authenticated Instructor specialization must permit linked-student read");

    // The effective association, not cached context, grants historical inactive retention.
    execute(writer.get(), "UPDATE treino SET ativo=0 WHERE id=701");
    require(context(41, 901, 701).value.treinoAtual == 701, "Historical pre-read must observe persisted X");
    execute(writer.get(), "UPDATE aluno_treino SET treino_id=702 WHERE aluno_id=901");
    reject(41, 901, 701, std::nullopt, "Write must reject inactive X when another connection already replaced X with Y");
    execute(writer.get(), "UPDATE aluno_treino SET treino_id=701 WHERE aluno_id=901");
    requireAssociation(assign(41, 901, 701, 501), "Effective inactive current reference must remain retainable");
    const auto noCurrent = context(41, 906, 705);
    require(!noCurrent.failed && !noCurrent.value.treinoAtual, "Concurrent creation pre-read must observe no association");
    execute(writer.get(), "INSERT INTO aluno_treino(aluno_id,treino_id) VALUES(906,705)");
    const auto concurrentExisting = requireAssociation(assign(41, 906, 705, 501),
        "A concurrently created identical inactive association must be retained using effective state");
    require(query(writer.get(), "SELECT COUNT(*) FROM aluno_treino WHERE aluno_id=906") == Rows{{"1"}}
        && concurrentExisting.treinoId == 705, "Concurrent association creation must not create history");
    execute(writer.get(), "UPDATE treino SET ativo=1 WHERE id=701");

    const auto projected = requireProjection(read(41, 901, 501), "Instructor projection of linked student failed");
    require(projected.atribuicao.alunoId == 901 && projected.treino.id == 701 && projected.treino.nome == "Owned"
        && projected.exercicios.size() == 3 && projected.exercicios[0].item.id == 1002
        && projected.exercicios[1].item.id == 1003 && projected.exercicios[2].item.id == 1001,
        "Projection must join current assignment and order composition by ordem/id, not insertion ID");
    require(projected.exercicios[0].exercicio.id == 802 && projected.exercicios[0].exercicio.nome == "Two"
        && projected.exercicios[0].item.series == 4 && projected.exercicios[0].item.repeticoes == 8
        && projected.exercicios[0].item.descansoSegundos == 0 && !projected.exercicios[2].item.descansoSegundos,
        "Projection must bind exercise/catalog execution data, including zero and NULL rest");
    const auto selfProjection = requireProjection(self(41, 201), "Self query must resolve Aluno from Usuario ID");
    require(selfProjection.atribuicao.alunoId == 901 && selfProjection.treino.id == 701,
        "Self query must use the authenticated user's specialization");
    require(!self(41, 901).value && !self(42, 201).value, "Self query must not treat Aluno ID as Usuario ID or ignore tenant");
    require(requireProjection(self(41, 202), "Second self query failed").treino.id == 703,
        "Self query must not return another student's assigned Treino");
    require(!read(41, 902, 501).value && !read(41, 903, 501).value,
        "Instructor administrative query must enforce the current student link");
    const auto emptyWorkout = requireProjection(read(41, 903), "Empty workout remains assigned");
    require(emptyWorkout.treino.id == 704 && emptyWorkout.exercicios.empty(), "Empty assigned Treino must not become missing");

    execute(writer.get(), "UPDATE treino SET nome='Live Treino',descricao=NULL WHERE id=701;"
        "UPDATE exercicio SET ativo=0 WHERE id=801;"
        "UPDATE exercicio SET nome='Live exercise',descricao=NULL,grupo_muscular='Ombros' WHERE id=802;"
        "UPDATE treino_exercicio SET series=9,repeticoes=17,descanso_segundos=0,ordem=6 WHERE id=1002;");
    const auto live = requireProjection(self(41, 201), "Live self projection failed");
    require(live.treino.nome == "Live Treino" && !live.treino.descricao && live.exercicios.size() == 3
        && live.exercicios[0].item.id == 1003 && live.exercicios[1].item.id == 1002
        && live.exercicios[1].item.series == 9 && live.exercicios[1].item.repeticoes == 17
        && live.exercicios[1].exercicio.nome == "Live exercise" && !live.exercicios[1].exercicio.descricao
        && live.exercicios[1].exercicio.grupoMuscular == "Ombros" && !live.exercicios[2].exercicio.ativo,
        "Projection must reflect live catalog/composition changes and include inactive exercises");
    require(requireProjection(read(41, 908), "Shared workout query failed").exercicios[1].item.series == 9,
        "Students sharing a Treino must see the same current composition");

    // Historical target eligibility never hides administrative consultations.
    execute(writer.get(), "UPDATE usuario SET ativo=0 WHERE id=201;"
        "UPDATE usuario SET perfil_id=(SELECT id FROM perfil WHERE nome='Instrutor') WHERE id=201;"
        "UPDATE treino SET ativo=0,responsavel_instrutor_id=502 WHERE id=701;"
        "UPDATE usuario SET ativo=0 WHERE id=102;");
    const auto historicalRead = requireProjection(read(41, 901), "Administrative read must preserve ineligible historical references");
    require(!historicalRead.treino.ativo && historicalRead.treino.id == 701,
        "Administrative consultation must include inactive assigned Treino");
    require(requireProjection(read(41, 901, 501), "Linked instructor read must not require current Treino ownership").treino.id == 701,
        "Instructor read must depend on Aluno link rather than Treino ownership");
    execute(writer.get(), "UPDATE aluno SET instrutor_id=502 WHERE id=901");
    require(!read(41, 901, 501).value, "Administrative Instructor query must recheck student link in the effective SELECT");
    execute(writer.get(), "UPDATE aluno SET instrutor_id=501 WHERE id=901;"
        "UPDATE usuario SET ativo=1,perfil_id=(SELECT id FROM perfil WHERE nome='Aluno') WHERE id=201;"
        "UPDATE treino SET ativo=1,responsavel_instrutor_id=501 WHERE id=701;"
        "UPDATE usuario SET ativo=1 WHERE id=102;");
    execute(writer.get(), "UPDATE treino SET academia_id=42 WHERE id=701");
    require(!read(41, 901).value && !self(41, 201).value, "Read must hide assignment pointing to a foreign Treino");
    execute(writer.get(), "UPDATE treino SET academia_id=41 WHERE id=701");

    // Two independent SQLite clients may replace the same current row, never append history.
    auto dbTwo = drogon::orm::DbClient::newSqlite3Client("filename=" + filename, 1);
    dbTwo->setTimeout(5.0);
    Repository repositoryTwo{dbTwo};
    auto firstWriter = std::async(std::launch::async, [&]
        { return assign(41, 909, 701, 501); });
    auto secondWriter = std::async(std::launch::async, [&]
    {
        return awaitRepository<std::optional<Association>>([&](auto success, auto error)
            { repositoryTwo.atribuir(41, 909, 702, 501, 101, success, error); });
    });
    const auto first = firstWriter.get(), second = secondWriter.get();
    require(!first.failed && first.value && !second.failed && second.value,
        "Concurrent valid assignments must safely serialize through the real Repository");
    require(first.value->id == second.value->id && first.value->treinoId == 701 && second.value->treinoId == 702
        && query(writer.get(), "SELECT COUNT(*) FROM aluno_treino WHERE aluno_id=909") == Rows{{"1"}},
        "UNIQUE current assignment must preserve one stable association under concurrent writers");
    const auto finalCurrent = requireProjection(read(41, 909), "Concurrent current assignment lookup failed");
    require(finalCurrent.treino.id == 701 || finalCurrent.treino.id == 702, "Concurrent final state must match one valid request");
    dbTwo->closeAll();

    // Every endpoint-facing identifier remains exact above Number.MAX_SAFE_INTEGER.
    constexpr std::int64_t large = 9007199254740993LL;
    constexpr auto maximum = std::numeric_limits<std::int64_t>::max();
    execute(writer.get(), "INSERT INTO usuario(id,academia_id,perfil_id,nome,email,senha_hash) SELECT " + std::to_string(large)
        + ",41,id,'Large','large@example.test','unused' FROM perfil WHERE nome='Aluno';"
        "INSERT INTO aluno(id,usuario_id,instrutor_id) VALUES(" + std::to_string(large + 1) + "," + std::to_string(large) + ",501);"
        "INSERT INTO treino(id,academia_id,nome,responsavel_instrutor_id) VALUES(" + std::to_string(maximum) + ",41,'Maximum',501);");
    const auto big = requireAssociation(assign(41, large + 1, maximum, 501), "Large student/INT64_MAX Treino assignment failed");
    require(big.alunoId == large + 1 && big.treinoId == maximum, "Association IDs must not pass through int32 or double");
    const auto bigSelf = requireProjection(self(41, large), "Large authenticated Usuario self projection failed");
    require(bigSelf.atribuicao.alunoId == large + 1 && bigSelf.treino.id == maximum && bigSelf.exercicios.empty(),
        "Large self resolution and maximum empty Treino projection must remain exact");
    execute(writer.get(), "UPDATE aluno_treino SET id=" + std::to_string(maximum)
        + ",atribuido_em='2001-02-03 04:05:06' WHERE aluno_id=" + std::to_string(large + 1));
    const auto maximumIdempotent = requireAssociation(assign(41, large + 1, maximum, 501),
        "INT64_MAX association must support idempotence without allocating another ID");
    require(maximumIdempotent.id == maximum && maximumIdempotent.atribuidoEm == "2001-02-03 04:05:06",
        "Maximum persisted association ID/timestamp must remain exact on idempotent write");
    const auto maximumReplacement = requireAssociation(assign(41, large + 1, 702, 501),
        "INT64_MAX association must support replacement without allocating another ID");
    require(maximumReplacement.id == maximum && maximumReplacement.treinoId == 702
        && maximumReplacement.atribuidoEm != maximumIdempotent.atribuidoEm,
        "Maximum association replacement must preserve ID and refresh assignment time");
    require(query(writer.get(), "PRAGMA foreign_key_check").empty(), "Fixture must finish with intact foreign keys");
    db->closeAll();
}
}

int main()
{
    try
    {
        verifyRepository();
        std::cout << "AlunoTreino real Repository passed: atomic tenant/eligibility/link/ownership, effective inactive history, "
                     "idempotent identity/timestamp, replacement, coherent live projection, current self identity, "
                     "concurrent UNIQUE, int64 and independent SQLite snapshots.\n";
        return 0;
    }
    catch (const std::exception &error)
    {
        std::cerr << error.what() << '\n';
        return 1;
    }
}
