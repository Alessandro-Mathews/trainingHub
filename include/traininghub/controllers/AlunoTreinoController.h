#pragma once

#include <drogon/HttpController.h>

namespace traininghub::controllers
{
class AlunoTreinoController : public drogon::HttpController<AlunoTreinoController>
{
public:
    METHOD_LIST_BEGIN
    ADD_METHOD_TO(AlunoTreinoController::atribuir, "/api/alunos/{alunoId}/treino", drogon::Put, "traininghub::security::AuthenticationFilter");
    ADD_METHOD_TO(AlunoTreinoController::buscarPorAluno, "/api/alunos/{alunoId}/treino", drogon::Get, "traininghub::security::AuthenticationFilter");
    ADD_METHOD_TO(AlunoTreinoController::buscarProprio, "/api/me/treino", drogon::Get, "traininghub::security::AuthenticationFilter");
    METHOD_LIST_END
    void atribuir(const drogon::HttpRequestPtr &req, std::function<void(const drogon::HttpResponsePtr &)> &&callback,
        const std::string &alunoId);
    void buscarPorAluno(const drogon::HttpRequestPtr &req, std::function<void(const drogon::HttpResponsePtr &)> &&callback,
        const std::string &alunoId);
    void buscarProprio(const drogon::HttpRequestPtr &req, std::function<void(const drogon::HttpResponsePtr &)> &&callback);
};
}
