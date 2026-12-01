#include "traininghub/services/RestricaoAlunoService.h"
#include "traininghub/security/AuthorizationService.h"

#include <algorithm>
#include <array>
#include <string_view>
#include <utility>

namespace traininghub::services
{
namespace
{
constexpr std::size_t maximumDescription = 1000;

bool authorize(const security::ValidatedAuthContext &actor, security::Operation operation,
    const RestricaoAlunoService::ErrorCallback &errorCallback)
{
    if (actor.identity.userId <= 0 || actor.identity.academiaId <= 0 || actor.identity.perfilId <= 0)
    { errorCallback(RestricaoAlunoError::Unauthorized); return false; }
    if (!security::AuthorizationService::allows(actor.role, operation))
    { errorCallback(RestricaoAlunoError::Forbidden); return false; }
    return true;
}

// Counts Unicode code points like SQLite length(). Invalid UTF-8 and NUL would make
// both counts diverge, so they are rejected instead of reaching the CHECK constraint.
std::optional<std::size_t> codePoints(std::string_view text)
{
    std::size_t count = 0;
    for (std::size_t index = 0; index < text.size(); ++count)
    {
        const auto byte = [&](std::size_t offset) { return static_cast<unsigned char>(text[index + offset]); };
        const auto lead = byte(0);
        const std::size_t length = lead < 0x80 ? 1 : lead >= 0xC2 && lead <= 0xDF ? 2
            : lead >= 0xE0 && lead <= 0xEF ? 3 : lead >= 0xF0 && lead <= 0xF4 ? 4 : 0;
        if (lead == 0 || length == 0 || length > text.size() - index) return std::nullopt;
        for (std::size_t offset = 1; offset < length; ++offset)
            if ((byte(offset) & 0xC0) != 0x80) return std::nullopt;
        // Overlong forms, surrogates and values above U+10FFFF.
        if ((lead == 0xE0 && byte(1) < 0xA0) || (lead == 0xED && byte(1) >= 0xA0)
            || (lead == 0xF0 && byte(1) < 0x90) || (lead == 0xF4 && byte(1) >= 0x90)) return std::nullopt;
        index += length;
    }
    return count;
}

bool valid(const DadosRestricaoAluno &dados)
{
    static constexpr std::array<std::string_view, 4> categorias{"lesao", "condicao", "limitacao", "outra"};
    static constexpr std::array<std::string_view, 11> grupos{
        "Peitoral", "Costas", "Ombros", "Bíceps", "Tríceps", "Antebraços",
        "Abdômen", "Quadríceps", "Posteriores de coxa", "Glúteos", "Panturrilhas"};
    if (std::find(categorias.begin(), categorias.end(), dados.categoria) == categorias.end()
        || std::find(grupos.begin(), grupos.end(), dados.grupoMuscular) == grupos.end()) return false;
    if (!dados.descricao) return true;
    const auto length = codePoints(*dados.descricao);
    return length && *length <= maximumDescription
        && dados.descricao->find_first_not_of(" \t\r\n\f\v") != std::string::npos;
}

repositories::RestricaoAlunoRepository::ErrorCallback databaseError(RestricaoAlunoService::ErrorCallback callback)
{
    return [callback = std::move(callback)](const drogon::orm::DrogonDbException &error)
    {
        if (dynamic_cast<const drogon::orm::ForeignKeyViolation *>(&error))
            callback(RestricaoAlunoError::Conflict);
        else
            callback(RestricaoAlunoError::Internal);
    };
}

auto found(RestricaoAlunoService::FindCallback callback, RestricaoAlunoService::ErrorCallback errorCallback,
    RestricaoAlunoError missing = RestricaoAlunoError::NotFound)
{
    return [callback = std::move(callback), errorCallback, missing](const std::optional<models::RestricaoAluno> &value)
    {
        if (value) callback(*value);
        else errorCallback(missing);
    };
}

template <typename Callback>
auto foundList(Callback callback, RestricaoAlunoService::ErrorCallback errorCallback)
{
    return [callback = std::move(callback), errorCallback](const auto &values)
    {
        if (values) callback(*values);
        else errorCallback(RestricaoAlunoError::NotFound);
    };
}
}

RestricaoAlunoService::RestricaoAlunoService(repositories::RestricaoAlunoRepository repository,
    repositories::TreinoRepository treinos) : repository_(std::move(repository)), treinos_(std::move(treinos)) {}

void RestricaoAlunoService::listar(const security::ValidatedAuthContext &actor, std::int64_t alunoId,
    ListCallback callback, InstrutorListCallback instrutorCallback, ErrorCallback errorCallback) const
{
    if (!authorize(actor, security::Operation::RestricoesRead, errorCallback)) return;
    if (alunoId <= 0) { errorCallback(RestricaoAlunoError::InvalidInput); return; }
    // Only these roles receive the complete record; any other reader gets the reduced path.
    if (actor.role == security::Role::ADMIN || actor.role == security::Role::GESTOR)
    {
        repository_.listarPorAluno(actor.identity.academiaId, alunoId,
            foundList(std::move(callback), errorCallback), databaseError(errorCallback));
        return;
    }
    treinos_.buscarInstrutorPorUsuario(actor.identity.academiaId, actor.identity.userId,
        [repository = repository_, actor, alunoId, instrutorCallback, errorCallback]
        (const std::optional<repositories::InstrutorParaTreino> &instrutor)
        {
            if (!instrutor || !instrutor->elegivel) { errorCallback(RestricaoAlunoError::Forbidden); return; }
            repository.listarParaInstrutor(actor.identity.academiaId, alunoId, instrutor->id, actor.identity.userId,
                foundList(instrutorCallback, errorCallback), databaseError(errorCallback));
        }, databaseError(errorCallback));
}

void RestricaoAlunoService::criar(const security::ValidatedAuthContext &actor, std::int64_t alunoId,
    const DadosRestricaoAluno &dados, FindCallback callback, ErrorCallback errorCallback) const
{
    if (!authorize(actor, security::Operation::RestricoesManage, errorCallback)) return;
    if (alunoId <= 0 || !valid(dados)) { errorCallback(RestricaoAlunoError::InvalidInput); return; }
    repository_.verificarAluno(actor.identity.academiaId, alunoId,
        [repository = repository_, actor, alunoId, dados, callback, errorCallback]
        (const std::optional<repositories::AlunoParaRestricao> &aluno)
        {
            if (!aluno) { errorCallback(RestricaoAlunoError::NotFound); return; }
            if (!aluno->elegivel) { errorCallback(RestricaoAlunoError::IneligibleAluno); return; }
            repository.criar(actor.identity.academiaId, alunoId, actor.identity.userId, dados,
                found(callback, errorCallback, RestricaoAlunoError::Conflict), databaseError(errorCallback));
        }, databaseError(errorCallback));
}

void RestricaoAlunoService::atualizar(const security::ValidatedAuthContext &actor, std::int64_t alunoId,
    std::int64_t id, const DadosRestricaoAluno &dados, FindCallback callback, ErrorCallback errorCallback) const
{
    if (!authorize(actor, security::Operation::RestricoesManage, errorCallback)) return;
    if (alunoId <= 0 || id <= 0 || !valid(dados)) { errorCallback(RestricaoAlunoError::InvalidInput); return; }
    repository_.atualizar(actor.identity.academiaId, alunoId, id, actor.identity.userId, dados,
        found(std::move(callback), errorCallback), databaseError(errorCallback));
}

void RestricaoAlunoService::atualizarStatus(const security::ValidatedAuthContext &actor, std::int64_t alunoId,
    std::int64_t id, bool ativo, FindCallback callback, ErrorCallback errorCallback) const
{
    if (!authorize(actor, security::Operation::RestricoesManage, errorCallback)) return;
    if (alunoId <= 0 || id <= 0) { errorCallback(RestricaoAlunoError::InvalidInput); return; }
    repository_.atualizarStatus(actor.identity.academiaId, alunoId, id, actor.identity.userId, ativo,
        found(std::move(callback), errorCallback), databaseError(errorCallback));
}
}
