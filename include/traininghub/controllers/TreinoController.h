#pragma once

#include <drogon/HttpController.h>

namespace traininghub::controllers
{
class TreinoController : public drogon::HttpController<TreinoController>
{
public:
    METHOD_LIST_BEGIN
    ADD_METHOD_TO(TreinoController::criar, "/api/treinos", drogon::Post, "traininghub::security::AuthenticationFilter");
    ADD_METHOD_TO(TreinoController::listar, "/api/treinos", drogon::Get, "traininghub::security::AuthenticationFilter");
    ADD_METHOD_TO(TreinoController::buscarPorId, "/api/treinos/{id}", drogon::Get, "traininghub::security::AuthenticationFilter");
    ADD_METHOD_TO(TreinoController::atualizar, "/api/treinos/{id}", drogon::Put, "traininghub::security::AuthenticationFilter");
    ADD_METHOD_TO(TreinoController::atualizarStatus, "/api/treinos/{id}/status", drogon::Put, "traininghub::security::AuthenticationFilter");
    METHOD_LIST_END

    void criar(const drogon::HttpRequestPtr &req,
        std::function<void(const drogon::HttpResponsePtr &)> &&callback);
    void listar(const drogon::HttpRequestPtr &req,
        std::function<void(const drogon::HttpResponsePtr &)> &&callback);
    void buscarPorId(const drogon::HttpRequestPtr &req,
        std::function<void(const drogon::HttpResponsePtr &)> &&callback, const std::string &id);
    void atualizar(const drogon::HttpRequestPtr &req,
        std::function<void(const drogon::HttpResponsePtr &)> &&callback, const std::string &id);
    void atualizarStatus(const drogon::HttpRequestPtr &req,
        std::function<void(const drogon::HttpResponsePtr &)> &&callback, const std::string &id);
};
}
