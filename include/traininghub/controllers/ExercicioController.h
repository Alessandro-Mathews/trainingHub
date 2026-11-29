#pragma once

#include <drogon/HttpController.h>

namespace traininghub::controllers
{
class ExercicioController : public drogon::HttpController<ExercicioController>
{
public:
    METHOD_LIST_BEGIN
    ADD_METHOD_TO(ExercicioController::criar, "/api/exercicios", drogon::Post, "traininghub::security::AuthenticationFilter");
    ADD_METHOD_TO(ExercicioController::listar, "/api/exercicios", drogon::Get, "traininghub::security::AuthenticationFilter");
    ADD_METHOD_TO(ExercicioController::buscarPorId, "/api/exercicios/{id}", drogon::Get, "traininghub::security::AuthenticationFilter");
    ADD_METHOD_TO(ExercicioController::atualizar, "/api/exercicios/{id}", drogon::Put, "traininghub::security::AuthenticationFilter");
    ADD_METHOD_TO(ExercicioController::atualizarStatus, "/api/exercicios/{id}/status", drogon::Put, "traininghub::security::AuthenticationFilter");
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
