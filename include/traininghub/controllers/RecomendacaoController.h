#pragma once

#include <drogon/HttpController.h>

namespace traininghub::controllers
{
class RecomendacaoController : public drogon::HttpController<RecomendacaoController>
{
public:
    METHOD_LIST_BEGIN
    ADD_METHOD_TO(RecomendacaoController::gerar, "/api/alunos/{alunoId}/recomendacao-treino", drogon::Post, "traininghub::security::AuthenticationFilter");
    // TH-58
    ADD_METHOD_TO(RecomendacaoController::salvar, "/api/alunos/{alunoId}/recomendacoes", drogon::Post, "traininghub::security::AuthenticationFilter");
    ADD_METHOD_TO(RecomendacaoController::listarPorAluno, "/api/alunos/{alunoId}/recomendacoes", drogon::Get, "traininghub::security::AuthenticationFilter");
    ADD_METHOD_TO(RecomendacaoController::listar, "/api/recomendacoes", drogon::Get, "traininghub::security::AuthenticationFilter");
    ADD_METHOD_TO(RecomendacaoController::buscar, "/api/recomendacoes/{id}", drogon::Get, "traininghub::security::AuthenticationFilter");
    ADD_METHOD_TO(RecomendacaoController::ajustarItem, "/api/recomendacoes/{id}/itens/{itemId}", drogon::Put, "traininghub::security::AuthenticationFilter");
    ADD_METHOD_TO(RecomendacaoController::removerItem, "/api/recomendacoes/{id}/itens/{itemId}", drogon::Delete, "traininghub::security::AuthenticationFilter");
    ADD_METHOD_TO(RecomendacaoController::aprovar, "/api/recomendacoes/{id}/aprovar", drogon::Post, "traininghub::security::AuthenticationFilter");
    ADD_METHOD_TO(RecomendacaoController::rejeitar, "/api/recomendacoes/{id}/rejeitar", drogon::Post, "traininghub::security::AuthenticationFilter");
    ADD_METHOD_TO(RecomendacaoController::alunosVinculados, "/api/me/alunos", drogon::Get, "traininghub::security::AuthenticationFilter");
    // TH-68
    ADD_METHOD_TO(RecomendacaoController::excluir, "/api/recomendacoes/{id}", drogon::Delete, "traininghub::security::AuthenticationFilter");
    METHOD_LIST_END
    void gerar(const drogon::HttpRequestPtr &req, std::function<void(const drogon::HttpResponsePtr &)> &&callback,
        const std::string &alunoId);
    void salvar(const drogon::HttpRequestPtr &req, std::function<void(const drogon::HttpResponsePtr &)> &&callback,
        const std::string &alunoId);
    void listarPorAluno(const drogon::HttpRequestPtr &req,
        std::function<void(const drogon::HttpResponsePtr &)> &&callback, const std::string &alunoId);
    void listar(const drogon::HttpRequestPtr &req, std::function<void(const drogon::HttpResponsePtr &)> &&callback);
    void buscar(const drogon::HttpRequestPtr &req, std::function<void(const drogon::HttpResponsePtr &)> &&callback,
        const std::string &id);
    void ajustarItem(const drogon::HttpRequestPtr &req,
        std::function<void(const drogon::HttpResponsePtr &)> &&callback, const std::string &id,
        const std::string &itemId);
    void removerItem(const drogon::HttpRequestPtr &req,
        std::function<void(const drogon::HttpResponsePtr &)> &&callback, const std::string &id,
        const std::string &itemId);
    void aprovar(const drogon::HttpRequestPtr &req, std::function<void(const drogon::HttpResponsePtr &)> &&callback,
        const std::string &id);
    void rejeitar(const drogon::HttpRequestPtr &req, std::function<void(const drogon::HttpResponsePtr &)> &&callback,
        const std::string &id);
    void alunosVinculados(const drogon::HttpRequestPtr &req,
        std::function<void(const drogon::HttpResponsePtr &)> &&callback);
    void excluir(const drogon::HttpRequestPtr &req, std::function<void(const drogon::HttpResponsePtr &)> &&callback,
        const std::string &id);
};
}
