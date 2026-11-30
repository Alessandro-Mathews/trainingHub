#pragma once

#include <drogon/HttpController.h>

namespace traininghub::controllers
{
class TreinoExercicioController : public drogon::HttpController<TreinoExercicioController>
{
public:
    METHOD_LIST_BEGIN
    ADD_METHOD_TO(TreinoExercicioController::criar, "/api/treinos/{treinoId}/exercicios", drogon::Post, "traininghub::security::AuthenticationFilter");
    ADD_METHOD_TO(TreinoExercicioController::listar, "/api/treinos/{treinoId}/exercicios", drogon::Get, "traininghub::security::AuthenticationFilter");
    ADD_METHOD_TO(TreinoExercicioController::atualizar, "/api/treinos/{treinoId}/exercicios/{itemId}", drogon::Put, "traininghub::security::AuthenticationFilter");
    ADD_METHOD_TO(TreinoExercicioController::remover, "/api/treinos/{treinoId}/exercicios/{itemId}", drogon::Delete, "traininghub::security::AuthenticationFilter");
    METHOD_LIST_END

    void criar(const drogon::HttpRequestPtr &req, std::function<void(const drogon::HttpResponsePtr &)> &&callback,
        const std::string &treinoId);
    void listar(const drogon::HttpRequestPtr &req, std::function<void(const drogon::HttpResponsePtr &)> &&callback,
        const std::string &treinoId);
    void atualizar(const drogon::HttpRequestPtr &req, std::function<void(const drogon::HttpResponsePtr &)> &&callback,
        const std::string &treinoId, const std::string &itemId);
    void remover(const drogon::HttpRequestPtr &req, std::function<void(const drogon::HttpResponsePtr &)> &&callback,
        const std::string &treinoId, const std::string &itemId);
};
}
