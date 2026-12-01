#pragma once
#include <drogon/HttpController.h>

namespace traininghub::controllers
{
class RestricaoAlunoController : public drogon::HttpController<RestricaoAlunoController>
{
public:
    METHOD_LIST_BEGIN
    ADD_METHOD_TO(RestricaoAlunoController::listar, "/api/alunos/{alunoId}/restricoes", drogon::Get, "traininghub::security::AuthenticationFilter");
    ADD_METHOD_TO(RestricaoAlunoController::criar, "/api/alunos/{alunoId}/restricoes", drogon::Post, "traininghub::security::AuthenticationFilter");
    ADD_METHOD_TO(RestricaoAlunoController::atualizar, "/api/alunos/{alunoId}/restricoes/{id}", drogon::Put, "traininghub::security::AuthenticationFilter");
    ADD_METHOD_TO(RestricaoAlunoController::remover, "/api/alunos/{alunoId}/restricoes/{id}", drogon::Delete, "traininghub::security::AuthenticationFilter");
    METHOD_LIST_END
    void listar(const drogon::HttpRequestPtr&, std::function<void(const drogon::HttpResponsePtr&)>&&, const std::string& alunoId);
    void criar(const drogon::HttpRequestPtr&, std::function<void(const drogon::HttpResponsePtr&)>&&, const std::string& alunoId);
    void atualizar(const drogon::HttpRequestPtr&, std::function<void(const drogon::HttpResponsePtr&)>&&, const std::string& alunoId, const std::string& id);
    void remover(const drogon::HttpRequestPtr&, std::function<void(const drogon::HttpResponsePtr&)>&&, const std::string& alunoId, const std::string& id);
};
}
