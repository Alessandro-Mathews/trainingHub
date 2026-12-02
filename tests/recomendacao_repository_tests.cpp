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
using Dados = traininghub::repositories::DadosRecomendacao;
constexpr std::int64_t MAXIMUM = 9223372036854775807LL;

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
                / ("th57-repository-" + std::to_string(random()) + "-" + std::to_string(random()));
            if (std::filesystem::create_directory(candidate)) { directory = candidate; return; }
        }
        throw std::runtime_error("Cannot create isolated Recomendacao directory");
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

struct Outcome
{
    std::optional<Dados> value;
    bool failed{};
};

Outcome load(const Repository &repository, std::int64_t academia, std::int64_t aluno,
    std::optional<std::int64_t> instrutor, std::int64_t usuario)
{
    auto promise = std::make_shared<std::promise<Outcome>>();
    auto future = promise->get_future();
    repository.carregar(academia, aluno, instrutor, usuario,
        [promise](const std::optional<Dados> &value) { promise->set_value({value, false}); },
        [promise](const drogon::orm::DrogonDbException &) { promise->set_value({std::nullopt, true}); });
    if (future.wait_for(std::chrono::seconds{10}) != std::future_status::ready)
        throw std::runtime_error("Recomendacao Repository callback timed out");
    return future.get();
}

std::vector<std::int64_t> ids(const Dados &dados)
{
    std::vector<std::int64_t> values;
    for (const auto &exercicio : dados.exercicios) values.push_back(exercicio.id);
    return values;
}

void verifyRepository()
{
    traininghub::database::configureSqliteForeignKeys();
    TemporaryDatabase temporary;
    const auto filename = (temporary.directory / "recomendacao.db").generic_string();
    sqlite3 *raw = nullptr;
    const auto opened = sqlite3_open(filename.c_str(), &raw);
    const std::unique_ptr<sqlite3, decltype(&sqlite3_close)> writer(raw, sqlite3_close);
    require(opened == SQLITE_OK, "Cannot open isolated Recomendacao fixture");
    const auto root = std::filesystem::path{__FILE__}.parent_path().parent_path();
    for (const auto *name : {"001_initial_schema.sql", "002_canonical_profiles.sql", "003_aluno.sql",
             "004_instrutor.sql", "005_aluno_instrutor.sql", "006_plano.sql", "007_matricula.sql",
             "008_matricula_cancelamento.sql", "009_exercicio.sql", "010_treino.sql", "011_treino_exercicio.sql",
             "012_aluno_treino.sql", "013_restricao_aluno.sql"})
    {
        std::ifstream file(root / "migrations" / name);
        require(file.good(), "Cannot read Recomendacao fixture migration");
        std::ostringstream script;
        script << file.rdbuf();
        execute(writer.get(), script.str());
    }
    const auto user = [](int id, int academia, const char *perfil)
    {
        return "INSERT INTO usuario(id,academia_id,perfil_id,nome,email,senha_hash) SELECT " + std::to_string(id) + ","
            + std::to_string(academia) + ",id,'User','u" + std::to_string(id) + "@example.test','unused' FROM perfil "
            "WHERE nome='" + perfil + "';";
    };
    execute(writer.get(), "INSERT INTO academia(id,nome) VALUES(41,'A'),(42,'B');"
        + user(100, 41, "Administrador") + user(101, 41, "Instrutor") + user(102, 41, "Instrutor")
        + user(103, 42, "Instrutor") + user(201, 41, "Aluno") + user(202, 41, "Aluno") + user(203, 42, "Aluno")
        + user(204, 41, "Aluno") + user(205, 41, "Aluno") + user(110, 42, "Administrador") +
        "INSERT INTO instrutor(id,usuario_id) VALUES(501,101),(502,102),(601,103);"
        "INSERT INTO aluno(id,usuario_id,instrutor_id) VALUES(901,201,501),(902,202,502),(903,203,601),"
        "(904,204,501),(905,205,501);"
        "UPDATE usuario SET ativo=0 WHERE id=204;"
        "INSERT INTO exercicio(id,academia_id,nome,grupo_muscular,ativo) VALUES"
        "(801,41,'Supino','Peitoral',1),(802,41,'Remada','Costas',1),(803,41,'Inativo','Ombros',0),"
        "(804,42,'Externo','Peitoral',1),(9223372036854775807,41,'Agachamento','Quadríceps',1);"
        "INSERT INTO restricao_aluno(aluno_id,categoria,grupo_muscular,ativo,criado_por_usuario_id,"
        "atualizado_por_usuario_id) VALUES(901,'lesao','Costas',1,100,100),(901,'outra','Costas',1,100,100),"
        "(901,'condicao','Glúteos',0,100,100),(903,'lesao','Peitoral',1,110,110);");

    auto db = drogon::orm::DbClient::newSqlite3Client("filename=" + filename, 1);
    db->setTimeout(5.0);
    const Repository repository{db};

    // Administrative actor: tenant gate only. Active local exercises, active distinct restrictions.
    const auto admin = load(repository, 41, 901, std::nullopt, 100);
    require(!admin.failed && admin.value && admin.value->alunoElegivel, "Local eligible student must load");
    require(ids(*admin.value) == std::vector<std::int64_t>{801, 802, MAXIMUM},
        "Only active exercises of the tenant, int64 preserved");
    require(admin.value->exercicios[2].grupoMuscular == "Quadríceps" && admin.value->exercicios[0].nome == "Supino",
        "Exercise fields mapped");
    require(admin.value->gruposRestritos == std::vector<std::string>{"Costas"},
        "Only active restrictions, duplicates collapsed, other students ignored");

    // Student without restrictions keeps an accessible empty restriction list.
    const auto empty = load(repository, 41, 905, std::nullopt, 100);
    require(empty.value && empty.value->gruposRestritos.empty() && empty.value->exercicios.size() == 3,
        "Accessible student without restrictions");

    // Tenant: external or missing students are indistinguishable.
    require(!load(repository, 41, 903, std::nullopt, 100).value, "External student hidden");
    require(!load(repository, 42, 901, std::nullopt, 110).value, "Student hidden from other tenant");
    require(!load(repository, 41, 999, std::nullopt, 100).value, "Missing student");
    const auto external = load(repository, 42, 903, std::nullopt, 110);
    require(external.value && ids(*external.value) == std::vector<std::int64_t>{804}
        && external.value->gruposRestritos == std::vector<std::string>{"Peitoral"}, "Other tenant sees only its own data");

    // Ineligible student still loads; the Service maps it to 400.
    const auto ineligible = load(repository, 41, 904, std::nullopt, 100);
    require(ineligible.value && !ineligible.value->alunoElegivel, "Ineligible student flagged");

    // Instructor: current link and eligible actor repeated in SQL.
    require(load(repository, 41, 901, 501, 101).value.has_value(), "Linked instructor loads");
    require(!load(repository, 41, 902, 501, 101).value, "Unlinked student hidden from instructor");
    require(!load(repository, 41, 901, 501, 102).value, "Instructor identity must match the authenticated user");
    require(!load(repository, 41, 903, 601, 103).value, "Instructor tenant must match the session tenant");
    // A second connection changes state after any pre-read; the single statement sees it.
    execute(writer.get(), "UPDATE usuario SET ativo=0 WHERE id=101;");
    require(!load(repository, 41, 901, 501, 101).value, "Inactive instructor loses access at read time");
    execute(writer.get(), "UPDATE usuario SET ativo=1 WHERE id=101; UPDATE aluno SET instrutor_id=502 WHERE id=901;");
    require(!load(repository, 41, 901, 501, 101).value, "Link removed after resolution hides the student");
    require(load(repository, 41, 901, 502, 102).value.has_value(), "New linked instructor loads");

    // Database failure reaches only the error callback.
    execute(writer.get(), "ALTER TABLE exercicio RENAME TO exercicio_indisponivel;");
    require(load(repository, 41, 901, std::nullopt, 100).failed, "SQL failure reported as error");
    execute(writer.get(), "ALTER TABLE exercicio_indisponivel RENAME TO exercicio;");
    db->closeAll();
}
}

int main()
{
    try
    {
        verifyRepository();
        std::cout << "Recomendacao real Repository passed: tenant gate, instructor link and identity, eligibility flag, "
                     "active exercises and distinct active restrictions in one snapshot, int64.\n";
        return 0;
    }
    catch (const std::exception &error)
    {
        std::cerr << error.what() << '\n';
        return 1;
    }
}
