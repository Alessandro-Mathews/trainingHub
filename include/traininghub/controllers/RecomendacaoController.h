#pragma once

#include <drogon/HttpController.h>

namespace traininghub::controllers
{
class RecomendacaoController : public drogon::HttpController<RecomendacaoController>
{
public:
    METHOD_LIST_BEGIN
    ADD_METHOD_TO(RecomendacaoController::gerar, "/api/alunos/{alunoId}/recomendacao-treino", drogon::Post, "traininghub::security::AuthenticationFilter");
    METHOD_LIST_END
    void gerar(const drogon::HttpRequestPtr &req, std::function<void(const drogon::HttpResponsePtr &)> &&callback,
        const std::string &alunoId);
};
}
