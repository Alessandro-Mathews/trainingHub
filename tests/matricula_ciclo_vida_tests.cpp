#include "traininghub/services/MatriculaService.h"

#include <array>
#include <chrono>
#include <filesystem>
#include <fstream>
#include <future>
#include <iostream>
#include <sstream>
#include <stdexcept>

namespace
{
void verificarEscritaCondicionada()
{
    using namespace traininghub;
    auto db = drogon::orm::DbClient::newSqlite3Client("filename=:memory:", 1);
    db->setTimeout(5.0);
    db->execSqlSync("PRAGMA foreign_keys=ON");
    db->execSqlSync("CREATE TABLE academia(id INTEGER PRIMARY KEY)");
    db->execSqlSync("CREATE TABLE usuario(id INTEGER PRIMARY KEY,academia_id INTEGER)");
    db->execSqlSync("CREATE TABLE aluno(id INTEGER PRIMARY KEY,usuario_id INTEGER)");
    db->execSqlSync("CREATE TABLE plano(id INTEGER PRIMARY KEY,academia_id INTEGER)");
    const auto root = std::filesystem::path{__FILE__}.parent_path().parent_path();
    for (const auto *name : {"007_matricula.sql", "008_matricula_cancelamento.sql"})
    {
        std::ifstream file(root / "migrations" / name);
        if (!file) throw std::runtime_error("Cannot read Matricula migration");
        std::stringstream script;
        script << file.rdbuf();
        std::string statement;
        while (std::getline(script, statement, ';'))
            if (statement.find_first_not_of(" \r\n\t") != std::string::npos) db->execSqlSync(statement);
    }
    db->execSqlSync("INSERT INTO academia VALUES(1)");
    db->execSqlSync("INSERT INTO usuario VALUES(1,1)");
    db->execSqlSync("INSERT INTO aluno VALUES(1,1)");
    db->execSqlSync("INSERT INTO plano VALUES(1,1)");
    db->execSqlSync("INSERT INTO matricula(academia_id,aluno_id,plano_id,nome_plano_contratado,"
        "valor_contratado_centavos,duracao_contratada_dias,data_inicio,data_fim) "
        "VALUES(1,1,1,'Teste',0,2,datetime('now','-1 day'),datetime('now','+1 day'))");
    repositories::MatriculaRepository repository{db};
    const auto awaitRecord = [](auto operation)
    {
        using Record = std::optional<repositories::MatriculaTemporal>;
        auto promise = std::make_shared<std::promise<Record>>();
        auto future = promise->get_future();
        operation([promise](const Record &value) { promise->set_value(value); },
            [promise](const drogon::orm::DrogonDbException &)
            { promise->set_exception(std::make_exception_ptr(std::runtime_error("Repository failed"))); });
        if (future.wait_for(std::chrono::seconds{5}) != std::future_status::ready)
            throw std::runtime_error("Repository callback timed out");
        return future.get();
    };
    const auto previous = awaitRecord([&](auto success, auto error)
        { repository.buscarPorId(1, 1, success, error); });
    if (!previous || services::MatriculaService::determinarSituacao(previous->matricula, previous->agoraUtc)
        != services::SituacaoMatricula::Ativa) throw std::runtime_error("Fixture must initially be active");
    // Simulate expiry after pre-reading, without sleeping or a production synchronization hook.
    db->execSqlSync("UPDATE matricula SET data_inicio='2000-01-01 00:00:00',data_fim='2000-01-03 00:00:00'");
    const auto expired = awaitRecord([&](auto success, auto error) { repository.cancelar(1, 1, success, error); });
    if (expired || !db->execSqlSync("SELECT cancelado_em FROM matricula")[0][0].isNull())
        throw std::runtime_error("Effective write must reject expired validity");
    db->execSqlSync("UPDATE matricula SET data_inicio=datetime('now','-1 day'),data_fim=datetime('now','+1 day')");
    const auto external = awaitRecord([&](auto success, auto error) { repository.cancelar(2, 1, success, error); });
    if (external) throw std::runtime_error("Repository write must restrict tenant");
    const auto cancelled = awaitRecord([&](auto success, auto error) { repository.cancelar(1, 1, success, error); });
    const auto repeated = awaitRecord([&](auto success, auto error) { repository.cancelar(1, 1, success, error); });
    if (!cancelled || !cancelled->matricula.canceladoEm || repeated
        || db->execSqlSync("SELECT cancelado_em FROM matricula")[0][0].as<std::string>() != *cancelled->matricula.canceladoEm)
        throw std::runtime_error("Conditional write must preserve first cancellation");
    db->closeAll();
}

template <typename Result, typename Operation>
Result aguardarRepository(Operation operation)
{
    auto promise = std::make_shared<std::promise<Result>>();
    auto future = promise->get_future();
    operation([promise](const Result &value) { promise->set_value(value); },
        [promise](const drogon::orm::DrogonDbException &)
        { promise->set_exception(std::make_exception_ptr(std::runtime_error("Creation Repository failed"))); });
    if (future.wait_for(std::chrono::seconds{5}) != std::future_status::ready)
        throw std::runtime_error("Creation Repository callback timed out");
    return future.get();
}

void verificarCriacaoCondicionada()
{
    using namespace traininghub;
    using Context = repositories::ContextoCriacaoMatricula;
    using Record = std::optional<repositories::MatriculaTemporal>;
    auto db = drogon::orm::DbClient::newSqlite3Client("filename=:memory:", 1);
    db->setTimeout(5.0);
    db->execSqlSync("PRAGMA foreign_keys=ON");
    const auto root = std::filesystem::path{__FILE__}.parent_path().parent_path();
    for (const auto *name : {"001_initial_schema.sql", "002_canonical_profiles.sql", "003_aluno.sql",
             "004_instrutor.sql", "005_aluno_instrutor.sql", "006_plano.sql", "007_matricula.sql",
             "008_matricula_cancelamento.sql"})
    {
        std::ifstream file(root / "migrations" / name);
        if (!file) throw std::runtime_error("Cannot read creation fixture migration");
        std::stringstream script;
        std::string line;
        while (std::getline(file, line))
        {
            const auto first = line.find_first_not_of(" \t");
            if (first != std::string::npos && line.compare(first, 2, "--") != 0) script << line << '\n';
        }
        std::string statement;
        while (std::getline(script, statement, ';'))
            if (statement.find_first_not_of(" \r\n\t") != std::string::npos) db->execSqlSync(statement);
    }
    db->execSqlSync("INSERT INTO academia(id,nome) VALUES(41,'TH42')");
    db->execSqlSync("INSERT INTO usuario(id,academia_id,perfil_id,nome,email,senha_hash) "
        "SELECT 103,41,id,'Aluno TH42','guard@example.test','unused-by-Repository' FROM perfil WHERE nome='Aluno'");
    db->execSqlSync("INSERT INTO aluno(id,usuario_id) VALUES(503,103)");
    db->execSqlSync("INSERT INTO plano(id,academia_id,nome,valor_centavos,duracao_dias) "
        "VALUES(601,41,'Plano TH42',12345,30)");
    repositories::MatriculaRepository repository{db};
    const auto preRead = [&]
    {
        const auto context = aguardarRepository<Context>([&](auto success, auto error)
            { repository.verificarCriacao(41, 503, 601, success, error); });
        if (!context.alunoExiste || !context.planoExiste || !context.usuarioAtivo || !context.perfilAtivo
            || !context.academiaAtiva || !context.planoAtivo || !context.vigenciaValida
            || context.perfilNome != std::optional<std::string>{"Aluno"})
            throw std::runtime_error("Creation fixture must be eligible before each state change");
        return context;
    };
    const auto create = [&](const Context &context)
    {
        return aguardarRepository<Record>([&](auto success, auto error)
            { repository.criar(41, 503, 601, *context.perfilNome, success, error); });
    };
    const auto count = [&]
        { return db->execSqlSync("SELECT COUNT(*) FROM matricula")[0][0].as<std::int64_t>(); };

    const auto initial = create(preRead());
    if (!initial || count() != 1 || initial->matricula.academiaId != 41
        || initial->matricula.alunoId != 503 || initial->matricula.planoId != 601
        || initial->matricula.nomePlanoContratado != "Plano TH42"
        || initial->matricula.valorContratadoCentavos != 12345 || initial->matricula.duracaoContratadaDias != 30)
        throw std::runtime_error("Eligible creation must return and persist the positive control");

    struct StateChange { const char *name; const char *invalidate; const char *restore; };
    const std::array changes{
        StateChange{"Plano activity", "UPDATE plano SET ativo=0 WHERE id=601", "UPDATE plano SET ativo=1 WHERE id=601"},
        StateChange{"Usuario activity", "UPDATE usuario SET ativo=0 WHERE id=103", "UPDATE usuario SET ativo=1 WHERE id=103"},
        StateChange{"Perfil activity", "UPDATE perfil SET ativo=0 WHERE id=(SELECT perfil_id FROM usuario WHERE id=103)",
            "UPDATE perfil SET ativo=1 WHERE id=(SELECT perfil_id FROM usuario WHERE id=103)"},
        StateChange{"Perfil name", "UPDATE perfil SET nome='TH42 no longer Aluno' WHERE id=(SELECT perfil_id FROM usuario WHERE id=103)",
            "UPDATE perfil SET nome='Aluno' WHERE id=(SELECT perfil_id FROM usuario WHERE id=103)"},
        StateChange{"Academia activity", "UPDATE academia SET ativo=0 WHERE id=41", "UPDATE academia SET ativo=1 WHERE id=41"}
    };
    for (const auto &change : changes)
    {
        const auto context = preRead();
        const auto before = count();
        // Preserve the successful pre-read while changing the state observed by the INSERT.
        db->execSqlSync(change.invalidate);
        const auto rejected = create(context);
        const auto after = count();
        db->execSqlSync(change.restore);
        if (rejected || after != before)
            throw std::runtime_error(std::string{"Effective creation must reject "} + change.name
                + " changes without inserting a row");
    }
    const auto restored = create(preRead());
    if (!restored || restored->matricula.id == initial->matricula.id || count() != 2)
        throw std::runtime_error("Restored eligibility must persist a second positive control");
    db->closeAll();
}
}

int main()
{
    using namespace traininghub::services;
    try
    {
        traininghub::models::Matricula matricula;
        matricula.dataInicio = "2026-01-01 00:00:00";
        matricula.dataFim = "2026-02-01 00:00:00";
        const std::array cases{
            std::pair{"2025-12-31 23:59:59", SituacaoMatricula::Inativa},
            std::pair{"2026-01-01 00:00:00", SituacaoMatricula::Ativa},
            std::pair{"2026-01-15 12:00:00", SituacaoMatricula::Ativa},
            std::pair{"2026-02-01 00:00:00", SituacaoMatricula::Inativa},
            std::pair{"2026-02-01 00:00:01", SituacaoMatricula::Inativa}
        };
        for (const auto &[instant, expected] : cases)
            if (MatriculaService::determinarSituacao(matricula, instant) != expected)
                throw std::runtime_error("Incorrect validity boundary");
        matricula.canceladoEm = "2026-01-15 12:00:00";
        if (MatriculaService::determinarSituacao(matricula, "2026-01-15 12:00:00") != SituacaoMatricula::Cancelada)
            throw std::runtime_error("Cancellation must override active validity");
        if (MatriculaService::determinarSituacao(matricula, "2026-02-02 00:00:00") != SituacaoMatricula::Cancelada)
            throw std::runtime_error("Cancellation must survive natural expiration");
        matricula.canceladoEm = matricula.dataInicio;
        if (MatriculaService::determinarSituacao(matricula, matricula.dataInicio) != SituacaoMatricula::Cancelada)
            throw std::runtime_error("Cancellation at inclusive start must be preserved");
        std::cout << "Matricula lifecycle: 8 deterministic Service cases passed.\n";
        verificarEscritaCondicionada();
        std::cout << "Repository gates: expiry after pre-read, tenant and immutable cancellation passed.\n";
        verificarCriacaoCondicionada();
        std::cout << "TH-42 creation gates: 5 state-change rejections and 2 positive persistence controls passed.\n";
        return 0;
    }
    catch (const std::exception &error)
    {
        std::cerr << error.what() << '\n';
        return 1;
    }
}
