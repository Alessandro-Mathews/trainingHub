#include "traininghub/database/SqliteConfig.h"
#include "traininghub/repositories/RestricaoAlunoRepository.h"

#include <sqlite3.h>
#include <array>
#include <atomic>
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
using Restriction = traininghub::models::RestricaoAluno;
using Data = traininghub::repositories::DadosRestricaoAluno;
using Reduced = traininghub::repositories::RestricaoParaInstrutor;
using Student = traininghub::repositories::AlunoParaRestricao;
using Repository = traininghub::repositories::RestricaoAlunoRepository;
using Found = std::optional<Restriction>;
using List = std::optional<std::vector<Restriction>>;
using ReducedList = std::optional<std::vector<Reduced>>;
using Rows = std::vector<std::vector<std::optional<std::string>>>;

constexpr const char *oldTime = "2001-02-03 04:05:06";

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
                / ("th47-repository-" + std::to_string(random()) + "-" + std::to_string(random()));
            if (std::filesystem::create_directory(candidate)) { directory = candidate; return; }
        }
        throw std::runtime_error("Cannot create isolated RestricaoAluno directory");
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
    return query(db, "SELECT * FROM restricao_aluno ORDER BY id");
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
        throw std::runtime_error("RestricaoAluno Repository callback timed out");
    return future.get();
}

void verifyRepository()
{
    traininghub::database::configureSqliteForeignKeys();
    TemporaryDatabase temporary;
    const auto filename = (temporary.directory / "restricao_aluno.db").generic_string();
    sqlite3 *raw = nullptr;
    const auto opened = sqlite3_open(filename.c_str(), &raw);
    const std::unique_ptr<sqlite3, decltype(&sqlite3_close)> writer(raw, sqlite3_close);
    require(opened == SQLITE_OK, "Cannot open isolated RestricaoAluno fixture");
    const auto root = std::filesystem::path{__FILE__}.parent_path().parent_path();
    for (const auto *name : {"001_initial_schema.sql", "002_canonical_profiles.sql", "003_aluno.sql",
             "004_instrutor.sql", "005_aluno_instrutor.sql", "006_plano.sql", "007_matricula.sql",
             "008_matricula_cancelamento.sql", "009_exercicio.sql", "010_treino.sql", "011_treino_exercicio.sql",
             "012_aluno_treino.sql", "013_restricao_aluno.sql"})
    {
        std::ifstream file(root / "migrations" / name);
        require(file.good(), "Cannot read RestricaoAluno fixture migration");
        std::ostringstream script;
        script << file.rdbuf();
        execute(writer.get(), script.str());
    }
    execute(writer.get(), "INSERT INTO academia(id,nome) VALUES(41,'A'),(42,'B');");
    const auto user = [&](std::int64_t id, int academy, const std::string &profile)
    {
        execute(writer.get(), "INSERT INTO usuario(id,academia_id,perfil_id,nome,email,senha_hash) SELECT "
            + std::to_string(id) + "," + std::to_string(academy) + ",id,'User','u" + std::to_string(id)
            + "@example.test','unused' FROM perfil WHERE nome='" + profile + "'");
    };
    user(11, 41, "Administrador");
    user(12, 41, "Gestor");
    user(13, 42, "Administrador");
    for (const auto id : {101, 102, 104}) user(id, 41, "Instrutor");
    user(103, 42, "Instrutor");
    for (const auto id : {201, 202, 203}) user(id, 41, "Aluno");
    user(207, 42, "Aluno");
    execute(writer.get(), "INSERT INTO instrutor(id,usuario_id) VALUES(501,101),(502,102),(601,103);"
        "INSERT INTO aluno(id,usuario_id,instrutor_id) VALUES(901,201,501),(902,202,502),(903,203,NULL),(907,207,601);");

    // The compiled Repository owns every operation under test. This independent
    // connection changes committed state after pre-reads and observes persistence.
    auto db = drogon::orm::DbClient::newSqlite3Client("filename=" + filename, 1);
    db->setTimeout(5.0);
    Repository repository{db};
    const Data shoulder{"lesao", "Ombros", "Evitar carga acima da cabeça"};
    const auto check = [&](std::int64_t academy, std::int64_t student)
    {
        return awaitRepository<std::optional<Student>>([&](auto success, auto error)
            { repository.verificarAluno(academy, student, success, error); });
    };
    const auto create = [&](std::int64_t academy, std::int64_t student, std::int64_t actor, const Data &data)
    {
        return awaitRepository<Found>([&](auto success, auto error)
            { repository.criar(academy, student, actor, data, success, error); });
    };
    const auto update = [&](std::int64_t academy, std::int64_t student, std::int64_t id,
                            std::int64_t actor, const Data &data)
    {
        return awaitRepository<Found>([&](auto success, auto error)
            { repository.atualizar(academy, student, id, actor, data, success, error); });
    };
    const auto status = [&](std::int64_t academy, std::int64_t student, std::int64_t id,
                            std::int64_t actor, bool active)
    {
        return awaitRepository<Found>([&](auto success, auto error)
            { repository.atualizarStatus(academy, student, id, actor, active, success, error); });
    };
    const auto list = [&](std::int64_t academy, std::int64_t student)
    {
        return awaitRepository<List>([&](auto success, auto error)
            { repository.listarPorAluno(academy, student, success, error); });
    };
    const auto reduced = [&](std::int64_t academy, std::int64_t student, std::int64_t instructor, std::int64_t actor)
    {
        return awaitRepository<ReducedList>([&](auto success, auto error)
            { repository.listarParaInstrutor(academy, student, instructor, actor, success, error); });
    };
    const auto saved = [&](const Outcome<Found> &result, const char *message)
    {
        require(!result.failed && result.value.has_value(), message);
        const auto &value = *result.value;
        require(query(writer.get(), "SELECT id,aluno_id,categoria,grupo_muscular,descricao,ativo,criado_em,atualizado_em "
            "FROM restricao_aluno WHERE id=" + std::to_string(value.id)) == Rows{{std::to_string(value.id),
                std::to_string(value.alunoId), value.categoria, value.grupoMuscular, value.descricao,
                value.ativo ? "1" : "0", value.criadoEm, value.atualizadoEm}},
            "RETURNING must match all eight independently persisted fields");
        return value;
    };
    const auto unchanged = [&](auto operation, const char *message)
    {
        const auto before = snapshot(writer.get());
        const Outcome<Found> result = operation();
        require(!result.failed && !result.value, message);
        require(snapshot(writer.get()) == before, "Rejected write must preserve every persisted restriction");
    };
    const auto audit = [&](std::int64_t id)
    {
        return query(writer.get(), "SELECT criado_por_usuario_id,atualizado_por_usuario_id,criado_em,atualizado_em "
            "FROM restricao_aluno WHERE id=" + std::to_string(id));
    };
    const auto age = [&](std::int64_t id)
    {
        execute(writer.get(), std::string{"UPDATE restricao_aluno SET criado_em='"} + oldTime + "',atualizado_em='"
            + oldTime + "' WHERE id=" + std::to_string(id));
    };

    // Missing/foreign students stay distinct from an existing student without restrictions.
    const auto empty = list(41, 901);
    require(!empty.failed && empty.value && empty.value->empty(), "Local student without restrictions must yield an empty list");
    const auto emptyReduced = reduced(41, 901, 501, 101);
    require(!emptyReduced.failed && emptyReduced.value && emptyReduced.value->empty(),
        "Linked student without restrictions must yield an empty reduced list");
    for (const auto student : {999999, 907})
    {
        const auto missing = list(41, student);
        require(!missing.failed && !missing.value && !check(41, student).value,
            "Missing and foreign students must be absent");
    }
    require(check(41, 901).value && check(41, 901).value->elegivel, "Active canonical student must be eligible");

    // Bindings, NULL description and audit identity.
    const auto first = saved(create(41, 901, 11, shoulder), "Creation failed");
    require(first.alunoId == 901 && first.categoria == "lesao" && first.grupoMuscular == "Ombros"
        && first.descricao == shoulder.descricao && first.ativo && first.criadoEm.size() == 19,
        "Creation must bind every field");
    const auto second = saved(create(41, 901, 12, {"outra", "Glúteos", std::nullopt}), "NULL description creation failed");
    require(!second.descricao && second.id > first.id, "NULL description must remain NULL");
    require(audit(second.id)[0][0] == "12" && audit(second.id)[0][1] == "12", "Creation must record its actor twice");
    const auto external = saved(create(42, 907, 13, shoulder), "External tenant creation failed");
    const auto peer = saved(create(41, 902, 11, shoulder), "Peer creation failed");
    const auto duplicate = saved(create(41, 901, 11, shoulder), "Identical restrictions must be allowed");
    require(duplicate.id != first.id, "Duplicate must be a separate record");
    const auto all = list(41, 901);
    require(all.value && all.value->size() == 3 && (*all.value)[0].id == first.id
        && (*all.value)[1].id == second.id && (*all.value)[2].id == duplicate.id,
        "Complete list must be limited to the student and ordered by id");

    // Audit changes only when the persisted value changes.
    age(first.id);
    const Rows untouched{{"11", "11", oldTime, oldTime}};
    require(saved(update(41, 901, first.id, 12, shoulder), "Repeated update failed").atualizadoEm == oldTime
        && audit(first.id) == untouched, "Repeating data must preserve editor and timestamp");
    saved(status(41, 901, first.id, 12, true), "Repeated status failed");
    require(audit(first.id) == untouched, "Repeating status must preserve editor and timestamp");
    for (const auto &change : std::vector<Data>{{"condicao", "Ombros", shoulder.descricao},
             {"condicao", "Costas", shoulder.descricao}, {"condicao", "Costas", "Outro texto"},
             {"condicao", "Costas", std::nullopt}, {"condicao", "Costas", "Texto novo"}})
    {
        execute(writer.get(), "UPDATE restricao_aluno SET atualizado_por_usuario_id=11 WHERE id=" + std::to_string(first.id));
        age(first.id);
        const auto value = saved(update(41, 901, first.id, 12, change), "Data update failed");
        require(value.categoria == change.categoria && value.grupoMuscular == change.grupoMuscular
            && value.descricao == change.descricao, "Update must replace every editable field");
        const auto row = audit(first.id)[0];
        require(row[0] == "11" && row[1] == "12" && row[2] == oldTime && row[3] != oldTime,
            "Each changed field must update only the last editor and timestamp");
    }
    age(first.id);
    require(!saved(status(41, 901, first.id, 11, false), "Deactivation failed").ativo, "Status must deactivate");
    const auto deactivated = audit(first.id)[0];
    require(deactivated[0] == "11" && deactivated[1] == "11" && deactivated[2] == oldTime && deactivated[3] != oldTime,
        "Status change must update the last editor and timestamp");
    require(!saved(update(41, 901, first.id, 11, shoulder), "Inactive update failed").ativo,
        "Data update must not reactivate");

    // The reduced list has only active rows and never turns all-inactive into missing.
    const auto visible = reduced(41, 901, 501, 101);
    require(visible.value && visible.value->size() == 2 && (*visible.value)[0].id == second.id
        && (*visible.value)[0].categoria == "outra" && (*visible.value)[0].grupoMuscular == "Glúteos"
        && (*visible.value)[1].id == duplicate.id, "Reduced list must bind active rows in id order");
    saved(status(41, 901, second.id, 11, false), "Second deactivation failed");
    saved(status(41, 901, duplicate.id, 11, false), "Third deactivation failed");
    const auto allInactive = reduced(41, 901, 501, 101);
    require(allInactive.value && allInactive.value->empty(), "All-inactive linked student must yield an empty list");
    require(list(41, 901).value->size() == 3, "Complete list must keep inactive restrictions");
    require(saved(status(41, 901, second.id, 11, true), "Reactivation failed").ativo, "Status must reactivate");

    // Instructor link, tenant, identity and eligibility are evaluated by the effective SELECT.
    const auto hidden = [&](std::int64_t academy, std::int64_t student, std::int64_t instructor,
                            std::int64_t actor, const char *message)
    {
        const auto result = reduced(academy, student, instructor, actor);
        require(!result.failed && !result.value, message);
    };
    hidden(41, 902, 501, 101, "Student linked to another Instructor must be hidden");
    hidden(41, 903, 501, 101, "Unlinked student must be hidden");
    hidden(41, 907, 601, 103, "Foreign student must be hidden");
    hidden(42, 901, 501, 101, "Tenant must be enforced for the student");
    hidden(41, 901, 101, 101, "Usuario ID must not replace Instrutor ID");
    hidden(41, 901, 501, 102, "Instructor must belong to the authenticated user");
    for (const auto &change : std::vector<std::pair<std::string, std::string>>{
             {"UPDATE aluno SET instrutor_id=502 WHERE id=901", "UPDATE aluno SET instrutor_id=501 WHERE id=901"},
             {"UPDATE instrutor SET usuario_id=104 WHERE id=501", "UPDATE instrutor SET usuario_id=101 WHERE id=501"},
             {"UPDATE usuario SET ativo=0 WHERE id=101", "UPDATE usuario SET ativo=1 WHERE id=101"},
             {"UPDATE usuario SET academia_id=42 WHERE id=101", "UPDATE usuario SET academia_id=41 WHERE id=101"},
             {"UPDATE usuario SET academia_id=42 WHERE id=201", "UPDATE usuario SET academia_id=41 WHERE id=201"},
             {"UPDATE academia SET ativo=0 WHERE id=41", "UPDATE academia SET ativo=1 WHERE id=41"},
             {"UPDATE perfil SET ativo=0 WHERE nome='Instrutor'", "UPDATE perfil SET ativo=1 WHERE nome='Instrutor'"},
             {"UPDATE usuario SET perfil_id=(SELECT id FROM perfil WHERE nome='Aluno') WHERE id=101",
              "UPDATE usuario SET perfil_id=(SELECT id FROM perfil WHERE nome='Instrutor') WHERE id=101"}})
    {
        require(reduced(41, 901, 501, 101).value.has_value(), "Instructor control read must succeed");
        execute(writer.get(), change.first);
        hidden(41, 901, 501, 101, "Read must recheck state changed after the Instructor lookup");
        execute(writer.get(), change.second);
    }

    // Writes bind restriction, student, tenant and actor together.
    for (const auto &[academy, student, id, actor] : std::vector<std::array<std::int64_t, 4>>{
             {41, 907, external.id, 11}, {41, 901, external.id, 11}, {42, 901, second.id, 13},
             {41, 901, peer.id, 11}, {41, 901, 999999, 11}, {41, 999999, second.id, 11},
             {41, 901, second.id, 13}, {41, 901, second.id, 999999}})
    {
        unchanged([&] { return update(academy, student, id, actor, {"outra", "Costas", "Invasão"}); },
            "Update must restrict restriction, student, tenant and actor");
        unchanged([&] { return status(academy, student, id, actor, false); },
            "Status must restrict restriction, student, tenant and actor");
    }
    unchanged([&] { return create(41, 907, 11, shoulder); }, "Creation must reject a foreign student");
    unchanged([&] { return create(41, 999999, 11, shoulder); }, "Creation must reject a missing student");
    unchanged([&] { return create(41, 901, 13, shoulder); }, "Creation must reject a foreign actor");
    unchanged([&] { return create(41, 901, 999999, shoulder); }, "Creation must reject a missing actor");

    // Creation rechecks eligibility after the pre-read; corrections do not depend on it.
    for (const auto &change : std::vector<std::pair<std::string, std::string>>{
             {"UPDATE usuario SET ativo=0 WHERE id=201", "UPDATE usuario SET ativo=1 WHERE id=201"},
             {"UPDATE perfil SET ativo=0 WHERE nome='Aluno'", "UPDATE perfil SET ativo=1 WHERE nome='Aluno'"},
             {"UPDATE academia SET ativo=0 WHERE id=41", "UPDATE academia SET ativo=1 WHERE id=41"},
             {"UPDATE usuario SET perfil_id=(SELECT id FROM perfil WHERE nome='Gestor') WHERE id=201",
              "UPDATE usuario SET perfil_id=(SELECT id FROM perfil WHERE nome='Aluno') WHERE id=201"}})
    {
        require(check(41, 901).value->elegivel, "Eligibility pre-read must observe the original state");
        execute(writer.get(), change.first);
        require(check(41, 901).value && !check(41, 901).value->elegivel, "Ineligible local student must remain visible");
        unchanged([&] { return create(41, 901, 11, shoulder); }, "Creation must recheck student eligibility");
        saved(update(41, 901, second.id, 11, {"outra", "Costas", std::nullopt}), "Correction must not require eligibility");
        saved(status(41, 901, second.id, 11, false), "Deactivation must not require eligibility");
        saved(status(41, 901, second.id, 11, true), "Reactivation must not require eligibility");
        require(list(41, 901).value.has_value(), "Complete list must not depend on student eligibility");
        // Academy activity is also an Instructor requirement; the other changes affect only the student.
        const bool academyChanged = change.first.find("academia") != std::string::npos;
        require(reduced(41, 901, 501, 101).value.has_value() != academyChanged,
            "Reduced list must not depend on student eligibility");
        execute(writer.get(), change.second);
    }
    require(check(41, 901).value.has_value(), "Tenant pre-read must observe the local student");
    execute(writer.get(), "UPDATE usuario SET academia_id=42 WHERE id=201");
    unchanged([&] { return create(41, 901, 11, shoulder); }, "Creation must recheck student tenant");
    unchanged([&] { return update(41, 901, second.id, 11, shoulder); }, "Update must recheck student tenant");
    unchanged([&] { return status(41, 901, second.id, 11, false); }, "Status must recheck student tenant");
    require(!list(41, 901).value, "Complete list must recheck student tenant");
    execute(writer.get(), "UPDATE usuario SET academia_id=41 WHERE id=201");

    // A mapping failure reports one error and never the success callback.
    execute(writer.get(), "PRAGMA ignore_check_constraints=ON;UPDATE restricao_aluno SET ativo=2 WHERE id="
        + std::to_string(second.id) + ";PRAGMA ignore_check_constraints=OFF;");
    auto successes = std::make_shared<std::atomic<int>>(0);
    auto failures = std::make_shared<std::atomic<int>>(0);
    const auto failed = [failures](const drogon::orm::DrogonDbException &) { ++*failures; };
    repository.listarPorAluno(41, 901, [successes](const List &) { ++*successes; }, failed);
    repository.atualizar(41, 901, second.id, 11, shoulder, [successes](const Found &) { ++*successes; }, failed);
    require(!check(41, 901).failed, "The single connection must finish the queued operations");
    require(*successes == 0 && *failures == 2, "Each mapping failure must call only its error callback, once");
    execute(writer.get(), "UPDATE restricao_aluno SET ativo=1 WHERE id=" + std::to_string(second.id));

    // Identifiers stay exact above 2^53. INT64_MAX comes last because AUTOINCREMENT is then exhausted.
    constexpr std::int64_t large = 9007199254740993LL;
    constexpr auto maximum = std::numeric_limits<std::int64_t>::max();
    for (const auto exact : {large, maximum})
    {
        const auto text = std::to_string(exact);
        user(exact, 41, "Aluno");
        execute(writer.get(), "INSERT INTO aluno(id,usuario_id,instrutor_id) VALUES(" + text + "," + text + ",501)");
        const auto created = saved(create(41, exact, exact, shoulder), "Large student creation failed");
        require(created.alunoId == exact, "Student ID must remain exact");
        require(audit(created.id)[0][0] == text && audit(created.id)[0][1] == text, "Actor ID must remain exact");
        execute(writer.get(), "UPDATE restricao_aluno SET id=" + text + " WHERE id=" + std::to_string(created.id));
        require(saved(update(41, exact, exact, 11, {"outra", "Costas", "Exato"}), "Large update failed").id == exact
            && !saved(status(41, exact, exact, 11, false), "Large deactivation failed").ativo
            && saved(status(41, exact, exact, 11, true), "Large reactivation failed").id == exact,
            "Restriction ID must remain exact");
        unchanged([&] { return update(41, exact, exact - 1, 11, shoulder); }, "Neighboring ID must not match");
        require((*list(41, exact).value)[0].id == exact && (*reduced(41, exact, 501, 101).value)[0].id == exact,
            "Listed IDs must remain exact");
    }
    require(query(writer.get(), "PRAGMA foreign_key_check").empty(), "Fixture must finish with intact foreign keys");
    db->closeAll();
}
}

int main()
{
    try
    {
        verifyRepository();
        std::cout << "RestricaoAluno real Repository passed: missing/empty students, reduced active projection, "
                     "atomic tenant/student/actor/link/eligibility, change-only audit, single error callback and int64.\n";
        return 0;
    }
    catch (const std::exception &error)
    {
        std::cerr << error.what() << '\n';
        return 1;
    }
}
