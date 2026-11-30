#include "traininghub/database/SqliteConfig.h"
#include "traininghub/repositories/TreinoExercicioRepository.h"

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

namespace
{
using Item = traininghub::models::TreinoExercicio;
using Dados = traininghub::repositories::DadosTreinoExercicio;
using Repository = traininghub::repositories::TreinoExercicioRepository;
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
                / ("th45-repository-" + std::to_string(random()) + "-" + std::to_string(random()));
            if (std::filesystem::create_directory(candidate)) { directory = candidate; return; }
        }
        throw std::runtime_error("Cannot create isolated TreinoExercicio directory");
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
    return query(db, "SELECT id,treino_id,exercicio_id,series,repeticoes,descanso_segundos,ordem,criado_em "
        "FROM treino_exercicio ORDER BY id");
}

template <typename T> struct Outcome
{
    T value{};
    bool failed{};
    bool unique{};
};

template <typename T, typename Operation> Outcome<T> awaitRepository(Operation operation)
{
    auto promise = std::make_shared<std::promise<Outcome<T>>>();
    auto future = promise->get_future();
    operation([promise](const T &value) { promise->set_value({value, false, false}); },
        [promise](const drogon::orm::DrogonDbException &error)
        { promise->set_value({T{}, true, dynamic_cast<const drogon::orm::UniqueViolation *>(&error) != nullptr}); });
    if (future.wait_for(std::chrono::seconds{10}) != std::future_status::ready)
        throw std::runtime_error("TreinoExercicio Repository callback timed out");
    return future.get();
}

void checkReturned(sqlite3 *db, const Item &item)
{
    const std::vector<std::optional<std::string>> expected{std::to_string(item.id), std::to_string(item.treinoId),
        std::to_string(item.exercicioId), std::to_string(item.series), std::to_string(item.repeticoes),
        item.descansoSegundos ? std::optional<std::string>{std::to_string(*item.descansoSegundos)} : std::nullopt,
        std::to_string(item.ordem), item.criadoEm};
    const auto rows = snapshot(db);
    require(std::find(rows.begin(), rows.end(), expected) != rows.end(),
        "RETURNING must match all eight independently persisted fields");
}

void verifyRepository()
{
    traininghub::database::configureSqliteForeignKeys();
    TemporaryDatabase temporary;
    const auto filename = (temporary.directory / "treino_exercicio.db").generic_string();
    sqlite3 *raw = nullptr;
    const auto opened = sqlite3_open(filename.c_str(), &raw);
    const std::unique_ptr<sqlite3, decltype(&sqlite3_close)> writer(raw, sqlite3_close);
    require(opened == SQLITE_OK, "Cannot open isolated TreinoExercicio fixture");
    const auto root = std::filesystem::path{__FILE__}.parent_path().parent_path();
    for (const auto *name : {"001_initial_schema.sql", "002_canonical_profiles.sql", "003_aluno.sql",
             "004_instrutor.sql", "005_aluno_instrutor.sql", "006_plano.sql", "007_matricula.sql",
             "008_matricula_cancelamento.sql", "009_exercicio.sql", "010_treino.sql", "011_treino_exercicio.sql"})
    {
        std::ifstream file(root / "migrations" / name);
        require(file.good(), "Cannot read TreinoExercicio fixture migration");
        std::ostringstream script;
        script << file.rdbuf();
        execute(writer.get(), script.str());
    }
    execute(writer.get(), "INSERT INTO academia(id,nome) VALUES(41,'A'),(42,'B');"
        "INSERT INTO usuario(id,academia_id,perfil_id,nome,email,senha_hash) "
        "SELECT 101,41,id,'A','a@example.test','unused' FROM perfil WHERE nome='Instrutor';"
        "INSERT INTO usuario(id,academia_id,perfil_id,nome,email,senha_hash) "
        "SELECT 102,41,id,'B','b@example.test','unused' FROM perfil WHERE nome='Instrutor';"
        "INSERT INTO usuario(id,academia_id,perfil_id,nome,email,senha_hash) "
        "SELECT 201,42,id,'External','external@example.test','unused' FROM perfil WHERE nome='Instrutor';"
        "INSERT INTO instrutor(id,usuario_id) VALUES(501,101),(502,102),(601,201);"
        "INSERT INTO treino(id,academia_id,nome,responsavel_instrutor_id,ativo) VALUES"
        "(61,42,'External',601,1),(62,41,'Other owner',502,1),(63,41,'Own inactive',501,0),"
        "(64,41,'Unassigned',NULL,1),(65,41,'Second own',501,1),(66,41,'Administrative',NULL,1),"
        "(67,41,'Eligibility',501,1),(68,42,'External empty',NULL,1),(69,41,'Local empty',NULL,1);"
        "INSERT INTO exercicio(id,academia_id,nome,grupo_muscular) VALUES"
        "(701,41,'One','Peitoral'),(702,41,'Two','Costas'),(703,41,'Three','Ombros'),"
        "(704,41,'Four','Peitoral'),(705,41,'Five','Costas'),(706,41,'Six','Ombros'),"
        "(707,41,'Seven','Peitoral'),(708,41,'Eight','Costas'),(709,41,'Nine','Ombros'),"
        "(710,41,'Ten','Peitoral'),(711,41,'Eleven','Costas'),(712,41,'Twelve','Ombros'),"
        "(801,42,'External one','Peitoral'),(802,42,'External two','Costas');");

    // Every production operation below calls the compiled Repository. This separate
    // SQLite connection commits fixture changes and observes actual persistence.
    auto db = drogon::orm::DbClient::newSqlite3Client("filename=" + filename, 1);
    db->setTimeout(5.0);
    Repository repository{db};
    const auto create = [&](std::int64_t tenant, std::int64_t treino, const Dados &data,
                            std::optional<std::int64_t> actor = std::nullopt)
    {
        return awaitRepository<std::optional<Item>>([&](auto success, auto error)
            { repository.criar(tenant, treino, data, actor, success, error); });
    };
    const auto update = [&](std::int64_t tenant, std::int64_t treino, std::int64_t item, const Dados &data,
                            std::optional<std::int64_t> actor = std::nullopt)
    {
        return awaitRepository<std::optional<Item>>([&](auto success, auto error)
            { repository.atualizar(tenant, treino, item, data, actor, success, error); });
    };
    const auto remove = [&](std::int64_t tenant, std::int64_t treino, std::int64_t item,
                            std::optional<std::int64_t> actor = std::nullopt)
    {
        return awaitRepository<bool>([&](auto success, auto error)
            { repository.remover(tenant, treino, item, actor, success, error); });
    };
    const auto list = [&](std::int64_t tenant, std::int64_t treino)
    {
        return awaitRepository<std::optional<std::vector<Item>>>([&](auto success, auto error)
            { repository.listarPorTreino(tenant, treino, success, error); });
    };
    const auto find = [&](std::int64_t tenant, std::int64_t treino, std::int64_t item)
    {
        return awaitRepository<std::optional<Item>>([&](auto success, auto error)
            { repository.buscarPorId(tenant, treino, item, success, error); });
    };
    const auto requireItem = [&](const Outcome<std::optional<Item>> &result, const char *message)
    {
        require(!result.failed && result.value.has_value(), message);
        checkReturned(writer.get(), *result.value);
        return *result.value;
    };
    const auto rejectCreate = [&](std::int64_t tenant, std::int64_t treino, const Dados &data,
                                   std::optional<std::int64_t> actor, const char *message)
    {
        const auto before = snapshot(writer.get());
        const auto result = create(tenant, treino, data, actor);
        require(!result.failed && !result.value, message);
        require(snapshot(writer.get()) == before, "Rejected INSERT must preserve every association");
    };
    const auto rejectUpdate = [&](std::int64_t tenant, std::int64_t treino, std::int64_t item, const Dados &data,
                                   std::optional<std::int64_t> actor, const char *message)
    {
        const auto before = snapshot(writer.get());
        const auto result = update(tenant, treino, item, data, actor);
        require(!result.failed && !result.value, message);
        require(snapshot(writer.get()) == before, "Rejected UPDATE must preserve every association");
    };
    const auto rejectRemove = [&](std::int64_t tenant, std::int64_t treino, std::int64_t item,
                                   std::optional<std::int64_t> actor, const char *message)
    {
        const auto before = snapshot(writer.get());
        const auto result = remove(tenant, treino, item, actor);
        require(!result.failed && !result.value, message);
        require(snapshot(writer.get()) == before, "Rejected DELETE must preserve every association");
    };

    const auto empty = list(41, 69);
    require(!empty.failed && empty.value && empty.value->empty(), "Local empty parent must return an empty collection");
    for (const auto treino : {68, 9999})
    {
        const auto missing = list(41, treino);
        require(!missing.failed && !missing.value, "External or missing parent must not become an empty local collection");
    }
    const auto external = requireItem(create(42, 61, {801, 3, 12, 90, 1}), "External positive INSERT failed");
    const auto other = requireItem(create(41, 62, {701, 4, 10, 60, 1}, 502), "Other owner positive INSERT failed");
    auto own = requireItem(create(41, 63, {701, 3, 12, 90, 10}, 501), "Own inactive Treino INSERT failed");
    // A fixed older timestamp makes accidental CURRENT_TIMESTAMP updates observable
    // without sleeps or a same-second false positive.
    own.criadoEm = "2026-01-02 03:04:05";
    execute(writer.get(), "UPDATE treino_exercicio SET criado_em='2026-01-02 03:04:05' WHERE id=" + std::to_string(own.id));
    checkReturned(writer.get(), own);
    const auto administrative = requireItem(create(41, 64, {701, 3, 12, std::nullopt, 1}), "Administrative unassigned INSERT failed");
    const auto secondary = requireItem(create(41, 65, {701, 3, 12, 0, 1}, 501), "Same exercise/order in another Treino must be allowed");
    require(own.id != other.id && own.id != secondary.id && own.treinoId == 63 && own.exercicioId == 701
        && own.series == 3 && own.repeticoes == 12 && own.descansoSegundos == 90 && own.ordem == 10
        && !own.criadoEm.empty(), "INSERT must bind and return the approved fields");
    const auto visible = list(41, 63);
    require(!visible.failed && visible.value && visible.value->size() == 1 && (*visible.value)[0].id == own.id,
        "Local list positive control failed");
    const auto invisible = list(41, 61);
    require(!invisible.failed && !invisible.value, "List must restrict the parent tenant even when it contains items");
    require(!find(41, 61, external.id).value, "Find must restrict tenant");

    rejectCreate(41, 61, {801, 3, 12, 90, 2}, std::nullopt, "INSERT must restrict parent tenant");
    rejectCreate(41, 63, {802, 3, 12, 90, 2}, std::nullopt, "INSERT must restrict exercise tenant");
    rejectCreate(41, 63, {999999, 3, 12, 90, 2}, std::nullopt, "INSERT must reject nonexistent exercise");
    rejectCreate(41, 62, {702, 3, 12, 90, 2}, 501, "INSERT must restrict current ownership");
    rejectCreate(41, 64, {702, 3, 12, 90, 2}, 501, "INSERT must reject unassigned parent for Instructor");
    rejectUpdate(41, 61, external.id, {801, 8, 20, 30, 2}, std::nullopt, "UPDATE must restrict parent tenant");
    rejectUpdate(41, 63, own.id, {802, 8, 20, 30, 2}, std::nullopt, "UPDATE must restrict exercise tenant");
    rejectUpdate(41, 63, own.id, {999999, 8, 20, 30, 2}, std::nullopt, "UPDATE must reject nonexistent exercise");
    rejectUpdate(41, 62, other.id, {701, 8, 20, 30, 2}, 501, "UPDATE must restrict current ownership");
    rejectUpdate(41, 64, administrative.id, {701, 8, 20, 30, 2}, 501, "UPDATE must reject unassigned parent for Instructor");
    rejectRemove(41, 61, external.id, std::nullopt, "DELETE must restrict parent tenant");
    rejectRemove(41, 62, other.id, 501, "DELETE must restrict current ownership");
    rejectRemove(41, 64, administrative.id, 501, "DELETE must reject unassigned parent for Instructor");
    rejectUpdate(41, 65, own.id, {702, 8, 20, 30, 2}, 501, "UPDATE must bind the item to the routed parent");
    rejectRemove(41, 65, own.id, 501, "DELETE must bind the item to the routed parent");
    rejectUpdate(41, 63, 999999, {702, 8, 20, 30, 2}, 501, "Missing UPDATE target must remain absent");
    rejectRemove(41, 63, 999999, 501, "Missing DELETE target must remain absent");

    // Commit owner changes on connection B after successful reads on connection A.
    require(find(41, 63, own.id).value.has_value(), "Ownership pre-read must see the item");
    execute(writer.get(), "UPDATE treino SET responsavel_instrutor_id=502 WHERE id=63");
    rejectCreate(41, 63, {702, 3, 12, 90, 2}, 501, "INSERT must reject ownership lost after pre-read");
    rejectUpdate(41, 63, own.id, {701, 8, 20, 30, 2}, 501, "UPDATE must reject ownership lost after pre-read");
    rejectRemove(41, 63, own.id, 501, "DELETE must reject ownership lost after pre-read");
    execute(writer.get(), "UPDATE treino SET responsavel_instrutor_id=501 WHERE id=63");

    execute(writer.get(), "UPDATE usuario SET ativo=0 WHERE id=101");
    rejectCreate(41, 63, {702, 3, 12, 90, 2}, 501, "INSERT must reject an ineligible Instructor actor");
    rejectUpdate(41, 63, own.id, {701, 8, 20, 30, 2}, 501, "UPDATE must reject an ineligible Instructor actor");
    rejectRemove(41, 63, own.id, 501, "DELETE must reject an ineligible Instructor actor");
    execute(writer.get(), "UPDATE usuario SET ativo=1 WHERE id=101");

    require(query(writer.get(), "SELECT ativo FROM exercicio WHERE id=702") == Rows{{"1"}}, "INSERT pre-read must observe active exercise");
    execute(writer.get(), "UPDATE exercicio SET ativo=0 WHERE id=702");
    rejectCreate(41, 63, {702, 3, 12, 90, 2}, 501, "INSERT must reject exercise inactivated after pre-read");
    execute(writer.get(), "UPDATE exercicio SET ativo=1 WHERE id=702");
    require(query(writer.get(), "SELECT ativo FROM exercicio WHERE id=702") == Rows{{"1"}}, "UPDATE pre-read must observe active exercise");
    execute(writer.get(), "UPDATE exercicio SET ativo=0 WHERE id=702");
    rejectUpdate(41, 63, own.id, {702, 8, 20, 30, 2}, 501, "UPDATE must reject new exercise inactivated after pre-read");
    execute(writer.get(), "UPDATE exercicio SET ativo=1 WHERE id=702; UPDATE exercicio SET ativo=0 WHERE id=701;");
    const auto historical = requireItem(update(41, 63, own.id, {701, 8, 20, std::nullopt, 9}, 501),
        "Historical inactive exercise must remain editable");
    require(historical.id == own.id && historical.treinoId == own.treinoId && historical.exercicioId == 701
        && historical.series == 8 && historical.repeticoes == 20 && !historical.descansoSegundos
        && historical.ordem == 9 && historical.criadoEm == own.criadoEm,
        "Historical update must preserve identity/timestamp and bind quantities/null rest");
    const auto historyList = list(41, 63);
    require(!historyList.failed && historyList.value && historyList.value->size() == 1
        && (*historyList.value)[0].exercicioId == 701, "List must retain historical inactive exercise");
    rejectCreate(41, 66, {701, 3, 12, 90, 1}, std::nullopt, "Historical exercise must not become a new inactive assignment");

    // Retention compares the effective existing reference, never a cached pre-read.
    require(find(41, 63, own.id).value->exercicioId == 701, "Historical pre-read must observe X");
    execute(writer.get(), "UPDATE treino_exercicio SET exercicio_id=702 WHERE id=" + std::to_string(own.id));
    rejectUpdate(41, 63, own.id, {701, 8, 20, 30, 9}, 501,
        "UPDATE must reject reassigning inactive X after another connection replaced X with Y");
    execute(writer.get(), "UPDATE treino_exercicio SET exercicio_id=701 WHERE id=" + std::to_string(own.id));
    const auto switched = requireItem(update(41, 63, own.id, {702, 5, 15, 0, 9}, 501), "Switch to active exercise failed");
    require(switched.id == own.id && switched.exercicioId == 702 && switched.descansoSegundos == 0
        && switched.criadoEm == own.criadoEm, "Exercise switch must preserve item identity/timestamp and zero rest");

    const auto orderedTwo = requireItem(create(41, 63, {703, 3, 12, std::nullopt, 2}, 501), "Order 2 INSERT failed");
    const auto orderedFive = requireItem(create(41, 63, {704, 3, 12, 45, 5}, 501), "Order 5 INSERT failed");
    const auto ordered = list(41, 63);
    require(!ordered.failed && ordered.value && ordered.value->size() == 3
        && (*ordered.value)[0].id == orderedTwo.id && (*ordered.value)[1].id == orderedFive.id
        && (*ordered.value)[2].id == own.id, "List must order by execution order instead of ID");
    const auto conflict = [&](const Outcome<std::optional<Item>> &result, const Rows &before, const char *message)
    {
        require(result.failed && result.unique, message);
        require(snapshot(writer.get()) == before, "UNIQUE conflict must preserve every association");
    };
    auto beforeConflict = snapshot(writer.get());
    conflict(create(41, 63, {705, 3, 12, 60, 2}, 501), beforeConflict, "Duplicate order must report real UniqueViolation");
    beforeConflict = snapshot(writer.get());
    conflict(create(41, 63, {703, 3, 12, 60, 7}, 501), beforeConflict, "Duplicate exercise must report real UniqueViolation");
    beforeConflict = snapshot(writer.get());
    conflict(update(41, 63, own.id, {702, 3, 12, 60, 2}, 501), beforeConflict, "Occupied UPDATE order must report UniqueViolation");
    beforeConflict = snapshot(writer.get());
    conflict(update(41, 63, own.id, {703, 3, 12, 60, 9}, 501), beforeConflict, "Duplicate UPDATE exercise must report UniqueViolation");

    // Externally inconsistent references must never cross the tenant boundary.
    execute(writer.get(), "INSERT INTO treino_exercicio(treino_id,exercicio_id,series,repeticoes,ordem) VALUES(67,802,3,12,1)");
    const auto inconsistentId = std::stoll(*query(writer.get(), "SELECT id FROM treino_exercicio WHERE treino_id=67")[0][0]);
    const auto inconsistentList = list(41, 67);
    require(!inconsistentList.failed && inconsistentList.value && inconsistentList.value->empty(),
        "List must not expose an exercise reference from another tenant");
    require(!find(41, 67, inconsistentId).value, "Find must not expose a foreign exercise reference");
    rejectUpdate(41, 67, inconsistentId, {705, 3, 12, 60, 1}, 501, "UPDATE must reject an existing foreign exercise reference");
    rejectRemove(41, 67, inconsistentId, 501, "DELETE must restrict the existing exercise tenant");
    execute(writer.get(), "DELETE FROM treino_exercicio WHERE id=" + std::to_string(inconsistentId));

    // Removal deletes one association and never changes parent records or other orders.
    const auto parents = query(writer.get(), "SELECT * FROM treino ORDER BY id");
    const auto exercises = query(writer.get(), "SELECT * FROM exercicio ORDER BY id");
    const auto beforeDelete = snapshot(writer.get());
    const auto deleted = remove(41, 63, orderedFive.id, 501);
    require(!deleted.failed && deleted.value, "Own DELETE positive control failed");
    auto expectedDelete = beforeDelete;
    expectedDelete.erase(std::remove_if(expectedDelete.begin(), expectedDelete.end(), [&](const auto &row)
        { return row[0] == std::optional<std::string>{std::to_string(orderedFive.id)}; }), expectedDelete.end());
    require(snapshot(writer.get()) == expectedDelete, "DELETE must remove exactly one association without renumbering");
    require(query(writer.get(), "SELECT * FROM treino ORDER BY id") == parents, "DELETE must preserve every Treino field");
    require(query(writer.get(), "SELECT * FROM exercicio ORDER BY id") == exercises, "DELETE must preserve every Exercicio field");
    rejectRemove(41, 63, orderedFive.id, 501, "Repeated DELETE must report absent");
    execute(writer.get(), "UPDATE exercicio SET ativo=0 WHERE id=703");
    const auto historyDeleted = remove(41, 63, orderedTwo.id, 501);
    require(!historyDeleted.failed && historyDeleted.value, "DELETE must allow a historical inactive exercise");
    rejectCreate(41, 63, {703, 3, 12, 60, 2}, 501, "Removed inactive exercise must not be reassociated");

    // Native int64 values pass through real Repository bindings, mapper and callbacks.
    constexpr std::int64_t large = 9007199254740993LL;
    constexpr auto maximum = std::numeric_limits<std::int64_t>::max();
    execute(writer.get(), "INSERT INTO treino(id,academia_id,nome) VALUES(" + std::to_string(large) + ",41,'Large');"
        "INSERT INTO exercicio(id,academia_id,nome,grupo_muscular) VALUES(" + std::to_string(maximum) + ",41,'Maximum','Peitoral');");
    const auto big = requireItem(create(41, large, {maximum, maximum, large, maximum, maximum}), "Large int64 INSERT failed");
    require(big.treinoId == large && big.exercicioId == maximum && big.series == maximum && big.repeticoes == large
        && big.descansoSegundos == maximum && big.ordem == maximum, "int64 must not pass through double/int32");
    execute(writer.get(), "UPDATE treino_exercicio SET id=" + std::to_string(maximum) + " WHERE id=" + std::to_string(big.id));
    const auto maximumItem = requireItem(update(41, large, maximum, {maximum, large, maximum, std::nullopt, large}),
        "INT64_MAX item UPDATE failed");
    require(maximumItem.id == maximum && maximumItem.criadoEm == big.criadoEm, "Maximum item identity/timestamp must remain exact");
    const auto maximumDeleted = remove(41, large, maximum);
    require(!maximumDeleted.failed && maximumDeleted.value, "INT64_MAX item DELETE failed");
    require(query(writer.get(), "PRAGMA foreign_key_check").empty(), "Fixture must finish with intact foreign keys");
    db->closeAll();
}
}

int main()
{
    try
    {
        verifyRepository();
        std::cout << "TreinoExercicio real Repository passed: tenant/ownership INSERT/UPDATE/DELETE, "
                     "eligibility changes after pre-read, historical effective-reference retention, UNIQUE conflicts, "
                     "ordered lists, isolated removal, exact int64 and independent SQLite snapshots.\n";
        return 0;
    }
    catch (const std::exception &error)
    {
        std::cerr << error.what() << '\n';
        return 1;
    }
}
