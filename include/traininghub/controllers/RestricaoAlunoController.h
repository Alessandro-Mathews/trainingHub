#pragma once

#include <drogon/HttpController.h>

namespace traininghub::controllers
{
class RestricaoAlunoController : public drogon::HttpController<RestricaoAlunoController>
{
public:
    METHOD_LIST_BEGIN
    ADD_METHOD_TO(RestricaoAlunoController::criar, "/api/alunos/{alunoId}/restricoes", drogon::Post, "traininghub::security::AuthenticationFilter");
    ADD_METHOD_TO(RestricaoAlunoController::listar, "/api/alunos/{alunoId}/restricoes", drogon::Get, "traininghub::security::AuthenticationFilter");
    ADD_METHOD_TO(RestricaoAlunoController::atualizar, "/api/alunos/{alunoId}/restricoes/{id}", drogon::Put, "traininghub::security::AuthenticationFilter");
    ADD_METHOD_TO(RestricaoAlunoController::atualizarStatus, "/api/alunos/{alunoId}/restricoes/{id}/status", drogon::Put, "traininghub::security::AuthenticationFilter");
    METHOD_LIST_END

    void criar(const drogon::HttpRequestPtr &req,
        std::function<void(const drogon::HttpResponsePtr &)> &&callback, const std::string &alunoId);
    void listar(const drogon::HttpRequestPtr &req,
        std::function<void(const drogon::HttpResponsePtr &)> &&callback, const std::string &alunoId);
    void atualizar(const drogon::HttpRequestPtr &req,
        std::function<void(const drogon::HttpResponsePtr &)> &&callback,
        const std::string &alunoId, const std::string &id);
    void atualizarStatus(const drogon::HttpRequestPtr &req,
        std::function<void(const drogon::HttpResponsePtr &)> &&callback,
        const std::string &alunoId, const std::string &id);
};
}
