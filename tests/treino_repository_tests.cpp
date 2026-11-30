#include "traininghub/database/SqliteConfig.h"
#include "traininghub/repositories/TreinoRepository.h"

#include <sqlite3.h>
#include <algorithm>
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
using traininghub::models::Treino;
using traininghub::repositories::InstrutorParaTreino;
using traininghub::repositories::TreinoRepository;
using Snapshot = std::vector<std::vector<std::optional<std::string>>>;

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
                / ("th44-repository-" + std::to_string(random()) + "-" + std::to_string(random()));
            if (std::filesystem::create_directory(candidate)) { directory = candidate; return; }
        }
        throw std::runtime_error("Cannot create isolated Treino directory");
    }
    ~TemporaryDatabase()
    {
        std::error_code error;
        std::filesystem::remove_all(directory, error);
    }
};

void execute(sqlite3 *db, const std::string &statement)
{
    char *error = nullptr;
    if (sqlite3_exec(db, statement.c_str(), nullptr, nullptr, &error) != SQLITE_OK)
    {
        const std::string message = error ? error : "SQLite fixture failed";
        sqlite3_free(error);
        throw std::runtime_error(message);
    }
}

Snapshot snapshot(sqlite3 *db)
{
    sqlite3_stmt *raw = nullptr;
    const auto result = sqlite3_prepare_v2(db,
        "SELECT id,academia_id,nome,descricao,responsavel_instrutor_id,ativo,criado_em FROM treino ORDER BY id",
        -1, &raw, nullptr);
    const std::unique_ptr<sqlite3_stmt, decltype(&sqlite3_finalize)> statement(raw, sqlite3_finalize);
    require(result == SQLITE_OK, "Cannot read Treino snapshot");
    Snapshot rows;
    int step;
    while ((step = sqlite3_step(statement.get())) == SQLITE_ROW)
    {
        std::vector<std::optional<std::string>> row;
        for (int column = 0; column < 7; ++column)
        {
            if (sqlite3_column_type(statement.get(), column) == SQLITE_NULL) row.emplace_back(std::nullopt);
            else row.emplace_back(std::string(reinterpret_cast<const char *>(sqlite3_column_text(statement.get(), column)),
                sqlite3_column_bytes(statement.get(), column)));
        }
        rows.push_back(std::move(row));
    }
    require(step == SQLITE_DONE, "Treino snapshot failed");
    return rows;
}

template <typename Value, typename Operation>
std::optional<Value> awaitRepository(Operation operation)
{
    auto promise = std::make_shared<std::promise<std::optional<Value>>>();
    auto future = promise->get_future();
    operation([promise](const std::optional<Value> &value) { promise->set_value(value); },
        [promise](const drogon::orm::DrogonDbException &error)
        { promise->set_exception(std::make_exception_ptr(std::runtime_error(error.base().what()))); });
    if (future.wait_for(std::chrono::seconds{10}) != std::future_status::ready)
        throw std::runtime_error("Treino Repository callback timed out");
    return future.get();
}

void checkReturned(sqlite3 *db, const Treino &value)
{
    const std::vector<std::optional<std::string>> expected{std::to_string(value.id), std::to_string(value.academiaId),
        value.nome, value.descricao,
        value.responsavelInstrutorId ? std::optional<std::string>{std::to_string(*value.responsavelInstrutorId)} : std::nullopt,
        value.ativo ? "1" : "0", value.criadoEm};
    const auto rows = snapshot(db);
    require(std::find(rows.begin(), rows.end(), expected) != rows.end(), "RETURNING must match all seven persisted fields");
}

void verifyRepository()
{
    traininghub::database::configureSqliteForeignKeys();
    TemporaryDatabase temporary;
    const auto filename = (temporary.directory / "treino.db").generic_string();
    sqlite3 *raw = nullptr;
    const auto opened = sqlite3_open(filename.c_str(), &raw);
    const std::unique_ptr<sqlite3, decltype(&sqlite3_close)> writer(raw, sqlite3_close);
    require(opened == SQLITE_OK, "Cannot open isolated Treino database");
    const auto root = std::filesystem::path{__FILE__}.parent_path().parent_path();
    for (const auto *name : {"001_initial_schema.sql", "002_canonical_profiles.sql", "003_aluno.sql",
             "004_instrutor.sql", "005_aluno_instrutor.sql", "006_plano.sql", "007_matricula.sql",
             "008_matricula_cancelamento.sql", "009_exercicio.sql", "010_treino.sql"})
    {
        std::ifstream file(root / "migrations" / name);
        require(file.good(), "Cannot read Treino fixture migration");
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
        "SELECT 103,41,id,'X','x@example.test','unused' FROM perfil WHERE nome='Instrutor';"
        "INSERT INTO instrutor(id,usuario_id) VALUES(501,101),(502,102),(503,103);"
        "INSERT INTO treino(id,academia_id,nome,descricao,responsavel_instrutor_id,ativo,criado_em) VALUES"
        "(61,42,'External','External description',NULL,0,'2026-01-01 01:02:03'),"
        "(62,41,'Other owner','Other description',502,0,'2026-01-02 01:02:03'),"
        "(63,41,'Own','Own description',501,0,'2026-01-03 01:02:03'),"
        "(64,41,'Unassigned','Assignment description',NULL,1,'2026-01-04 01:02:03');");
    // The independent connection observes committed persistence, not a copied production statement.
    auto db = drogon::orm::DbClient::newSqlite3Client("filename=" + filename, 1);
    db->setTimeout(5.0);
    TreinoRepository repository{db};

    const auto rejectUpdate = [&](std::int64_t tenant, std::int64_t id,
                                  std::optional<std::int64_t> responsible, std::optional<std::int64_t> actor,
                                  const char *message)
    {
        const auto before = snapshot(writer.get());
        const auto result = awaitRepository<Treino>([&](auto success, auto error)
            { repository.atualizar(tenant, id, "Forbidden edit", "Changed description", responsible, actor, success, error); });
        require(!result, message);
        require(snapshot(writer.get()) == before, "Rejected UPDATE must preserve every Treino field");
    };
    rejectUpdate(41, 61, std::nullopt, std::nullopt, "UPDATE must restrict tenant in the Repository");
    rejectUpdate(41, 62, 501, 501, "UPDATE must restrict current ownership in the Repository");
    const auto own = awaitRepository<Treino>([&](auto success, auto error)
        { repository.buscarPorId(41, 63, success, error); });
    require(own && own->responsavelInstrutorId == 501, "Pre-read must observe original owner");
    execute(writer.get(), "UPDATE treino SET responsavel_instrutor_id=502 WHERE id=63");
    rejectUpdate(41, 63, 501, 501, "UPDATE must reject ownership lost after pre-read");

    const auto edited = awaitRepository<Treino>([&](auto success, auto error)
        { repository.atualizar(41, 62, "Allowed edit", "Allowed description", 502, 502, success, error); });
    require(edited && edited->id == 62 && edited->academiaId == 41 && edited->nome == "Allowed edit"
        && edited->descricao == "Allowed description" && edited->responsavelInstrutorId == 502
        && !edited->ativo && edited->criadoEm == "2026-01-02 01:02:03", "Eligible owner UPDATE positive control failed");
    checkReturned(writer.get(), *edited);
    const auto created = awaitRepository<Treino>([&](auto success, auto error)
        { repository.criar(41, "Eligible creation", "Initial description", 503, success, error); });
    require(created && created->id > 64 && created->academiaId == 41 && created->nome == "Eligible creation"
        && created->descricao == "Initial description" && created->responsavelInstrutorId == 503
        && created->ativo && !created->criadoEm.empty(), "Eligible INSERT positive control failed");
    checkReturned(writer.get(), *created);

    const auto loseEligibility = [&]
    {
        const auto target = awaitRepository<InstrutorParaTreino>([&](auto success, auto error)
            { repository.buscarInstrutor(41, 503, success, error); });
        require(target && target->id == 503 && target->elegivel, "Pre-read must observe eligible instructor");
        // Commit on connection B after A's pre-read and before A's actual write. No timing dependency.
        execute(writer.get(), "UPDATE usuario SET ativo=0 WHERE id=103");
    };
    loseEligibility();
    const auto beforeInsert = snapshot(writer.get());
    const auto rejected = awaitRepository<Treino>([&](auto success, auto error)
        { repository.criar(41, "Ineligible creation", "Rejected description", 503, success, error); });
    require(!rejected, "INSERT must revalidate eligibility after pre-read");
    require(snapshot(writer.get()) == beforeInsert, "Rejected INSERT must not persist a row");

    execute(writer.get(), "UPDATE usuario SET ativo=1 WHERE id=103");
    loseEligibility();
    rejectUpdate(41, 64, 503, std::nullopt, "UPDATE must revalidate new assignment eligibility after pre-read");
    const auto historical = awaitRepository<Treino>([&](auto success, auto error)
        { repository.atualizar(41, created->id, "Historical edit", std::nullopt, 503, std::nullopt, success, error); });
    require(historical && historical->responsavelInstrutorId == 503 && !historical->descricao,
        "Historical inactive responsibility must remain editable");
    checkReturned(writer.get(), *historical);
    db->closeAll();
}
}

int main()
{
    try
    {
        verifyRepository();
        std::cout << "Treino real Repository passed: tenant/ownership UPDATE, eligibility INSERT/UPDATE after pre-read, "
                     "historical retention, real bindings/callbacks/RETURNING and independent SQLite snapshots.\n";
        return 0;
    }
    catch (const std::exception &error)
    {
        std::cerr << error.what() << '\n';
        return 1;
    }
}
