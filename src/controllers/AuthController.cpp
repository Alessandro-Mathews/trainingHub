#include "traininghub/controllers/AuthController.h"
#include "traininghub/security/SessionManager.h"
#include "traininghub/security/AuthorizationGuard.h"
#include "traininghub/services/AuthService.h"

#include <drogon/drogon.h>

namespace traininghub::controllers
{
namespace
{
drogon::HttpResponsePtr messageResponse(drogon::HttpStatusCode status,
                                       const std::string &message)
{
    Json::Value json;
    json["message"] = message;
    auto response = drogon::HttpResponse::newHttpJsonResponse(json);
    response->setStatusCode(status);
    response->addHeader("Cache-Control", "no-store");
    return response;
}

Json::Value contextJson(const security::AuthSession &user)
{
    Json::Value json;
    json["userId"] = Json::Int64(user.userId);
    json["academiaId"] = Json::Int64(user.academiaId);
    json["perfilId"] = Json::Int64(user.perfilId);
    return json;
}

drogon::HttpResponsePtr contextResponse(const Json::Value &json)
{
    auto response = drogon::HttpResponse::newHttpJsonResponse(json);
    response->addHeader("Cache-Control", "no-store");
    return response;
}

services::AuthService authService()
{
    const auto db = drogon::app().getDbClient("default");
    return services::AuthService{repositories::UsuarioRepository{db}, repositories::AuthContextRepository{db},
                                 repositories::TreinoRepository{db}};
}

const char *roleName(security::Role role)
{
    switch (role)
    {
    case security::Role::ADMIN: return "ADMIN";
    case security::Role::GESTOR: return "GESTOR";
    case security::Role::INSTRUTOR: return "INSTRUTOR";
    case security::Role::ALUNO: return "ALUNO";
    case security::Role::UNKNOWN: return nullptr;
    }
    return nullptr;
}
}

void AuthController::login(
    const drogon::HttpRequestPtr &req,
    std::function<void(const drogon::HttpResponsePtr &)> &&callback) const
{
    const auto json = req->getJsonObject();
    if (!json || !json->isObject()
        || ((*json)["academia_id"].type() != Json::intValue
            && (*json)["academia_id"].type() != Json::uintValue)
        || !(*json)["academia_id"].isInt64()
        || (*json)["academia_id"].asInt64() <= 0
        || !(*json)["email"].isString() || (*json)["email"].asString().empty()
        || !(*json)["senha"].isString() || (*json)["senha"].asString().empty())
    {
        callback(messageResponse(drogon::k400BadRequest,
                                 "Informe academia_id, email e senha validos."));
        return;
    }

    const auto session = req->session();
    if (!session)
    {
        callback(messageResponse(drogon::k500InternalServerError,
                                 "Nao foi possivel autenticar."));
        return;
    }

    authService().authenticate(
        (*json)["academia_id"].asInt64(), (*json)["email"].asString(),
        (*json)["senha"].asString(),
        [session, callback](const std::optional<security::AuthSession> &user)
        {
            if (!user)
            {
                callback(messageResponse(drogon::k401Unauthorized,
                                         "Credenciais invalidas."));
                return;
            }

            if (!security::SessionManager::authenticate(session, *user))
            {
                callback(messageResponse(drogon::k500InternalServerError,
                                         "Nao foi possivel autenticar."));
                return;
            }
            callback(contextResponse(contextJson(*user)));
        },
        [callback]
        {
            LOG_ERROR << "Falha interna ao autenticar usuario.";
            callback(messageResponse(drogon::k500InternalServerError,
                                     "Nao foi possivel autenticar."));
        }
    );
}

void AuthController::me(
    const drogon::HttpRequestPtr &req,
    std::function<void(const drogon::HttpResponsePtr &)> &&callback) const
{
    if (!security::AuthorizationGuard::require(req, security::Operation::ContextRead, callback)) return;
    const auto context = security::AuthorizationGuard::context(req);
    // instrutorId: Instructor record of the session, or null; resolved on the server (TH-58).
    authService().instrutorDoContexto(context,
        [callback, context](std::optional<std::int64_t> instrutorId)
        {
            auto json = contextJson(context.identity);
            if (const auto *role = roleName(context.role)) json["role"] = role;
            json["instrutorId"] = instrutorId ? Json::Value(Json::Int64(*instrutorId)) : Json::Value(Json::nullValue);
            callback(contextResponse(json));
        },
        [callback]
        {
            LOG_ERROR << "Falha interna ao resolver o contexto do usuario.";
            callback(messageResponse(drogon::k500InternalServerError,
                                     "Nao foi possivel consultar o contexto."));
        });
}

void AuthController::logout(
    const drogon::HttpRequestPtr &req,
    std::function<void(const drogon::HttpResponsePtr &)> &&callback) const
{
    security::SessionManager::logout(req->session());
    callback(messageResponse(drogon::k200OK, "Sessao encerrada."));
}

}
