#include "traininghub/controllers/RestricaoAlunoController.h"
#include "traininghub/repositories/RestricaoAlunoRepository.h"
#include "traininghub/security/AuthorizationGuard.h"
#include <charconv>
#include <drogon/drogon.h>
#include <memory>
#include <set>

namespace traininghub::controllers
{
namespace
{
using Callback = std::function<void(const drogon::HttpResponsePtr&)>;
std::optional<std::int64_t> idFrom(const std::string& text) { std::int64_t n{}; auto [p,e]=std::from_chars(text.data(),text.data()+text.size(),n); if(e!=std::errc{}||p!=text.data()+text.size()||n<=0)return {}; return n; }
drogon::HttpResponsePtr error(drogon::HttpStatusCode status, const std::string& detail) { Json::Value j; j["erro"]=detail; auto r=drogon::HttpResponse::newHttpJsonResponse(j); r->setStatusCode(status); r->addHeader("Cache-Control","no-store"); return r; }
bool allowed(const drogon::HttpRequestPtr& req, security::Operation op, Callback& cb) { cb=[cb=std::move(cb)](const drogon::HttpResponsePtr& r){r->addHeader("Cache-Control","no-store");cb(r);}; return security::AuthorizationGuard::require(req,op,cb); }
std::optional<Json::Value> body(const drogon::HttpRequestPtr& req)
{
    if(req->contentType()!=drogon::CT_APPLICATION_JSON && req->getHeader("content-type").find("application/json")==std::string::npos)return {};
    const auto b=req->body(); if(b.empty())return {};
    Json::CharReaderBuilder builder; Json::CharReaderBuilder::ecma404Mode(&builder.settings_); builder["collectComments"]=false;
    std::unique_ptr<Json::CharReader> reader(builder.newCharReader()); Json::Value j; Json::String errors;
    try { if(!reader->parse(b.data(),b.data()+b.size(),&j,&errors))return {}; } catch(...) { return {}; } return j;
}
bool parse(const Json::Value& j, bool update, models::RestricaoAluno& v)
{
    static const std::set<std::string> categories{"lesao","condicao","limitacao","outra"};
    static const std::set<std::string> groups{"Peitoral","Costas","Ombros","Bíceps","Tríceps","Antebraços","Abdômen","Quadríceps","Posteriores de coxa","Glúteos","Panturrilhas"};
    const Json::ArrayIndex expected=update?4:3;
    if(!j.isObject() || j.size()!=expected || !j.isMember("categoria") || !j["categoria"].isString() || !categories.contains(j["categoria"].asString()) || !j.isMember("descricao") || !j["descricao"].isString())return false;
    v.categoria=j["categoria"].asString(); v.descricao=j["descricao"].asString();
    if(v.descricao.empty()||v.descricao.size()>1000||v.descricao.find_first_not_of(" \t\r\n")==std::string::npos)return false;
    if(!j.isMember("grupo_muscular"))return false;
    const auto& g=j["grupo_muscular"]; if(!g.isNull()){if(!g.isString()||!groups.contains(g.asString()))return false; v.grupoMuscular=g.asString();}
    if(update){if(!j.isMember("ativo")||!j["ativo"].isBool())return false; v.ativo=j["ativo"].asBool();}
    return true;
}
Json::Value json(const models::RestricaoAluno& v){Json::Value j; j["id"]=Json::Int64(v.id);j["aluno_id"]=Json::Int64(v.alunoId);j["categoria"]=v.categoria;j["descricao"]=v.descricao;j["grupo_muscular"]=v.grupoMuscular?Json::Value(*v.grupoMuscular):Json::Value(Json::nullValue);j["ativo"]=v.ativo;j["criado_em"]=v.criadoEm;j["atualizado_em"]=v.atualizadoEm;return j;}
auto repository(){return repositories::RestricaoAlunoRepository(drogon::app().getDbClient("default"));}
auto dbError(Callback cb){return [cb=std::move(cb)](const drogon::orm::DrogonDbException&){cb(error(drogon::k500InternalServerError,"Erro interno ao acessar restrições."));};}
}

void RestricaoAlunoController::listar(const drogon::HttpRequestPtr& req, Callback&& cb, const std::string& text)
{
    if(!allowed(req,security::Operation::RestricoesRead,cb))return;
    auto aluno=idFrom(text); if(!aluno||!req->query().empty()||!req->body().empty()){cb(error(drogon::k400BadRequest,"Informe aluno válido, sem query ou body."));return;}
    repository().listar(security::AuthorizationGuard::context(req).identity.academiaId,*aluno,[cb](const auto& rows){Json::Value out(Json::arrayValue);for(const auto& r:rows)out.append(json(r));cb(drogon::HttpResponse::newHttpJsonResponse(out));},dbError(cb));
}
void RestricaoAlunoController::criar(const drogon::HttpRequestPtr& req, Callback&& cb, const std::string& text)
{
    if(!allowed(req,security::Operation::RestricoesManage,cb))return;
    auto aluno=idFrom(text);auto j=body(req);models::RestricaoAluno v;
    if(!aluno||!req->query().empty()||!j||!parse(*j,false,v)){cb(error(drogon::k400BadRequest,"Informe categoria, descrição e grupo_muscular válido (ou null)."));return;} v.alunoId=*aluno;
    repository().criar(security::AuthorizationGuard::context(req).identity.academiaId,v,[cb](const auto& saved){if(!saved){cb(error(drogon::k404NotFound,"Aluno não encontrado nesta academia."));return;}auto r=drogon::HttpResponse::newHttpJsonResponse(json(*saved));r->setStatusCode(drogon::k201Created);cb(r);},dbError(cb));
}
void RestricaoAlunoController::atualizar(const drogon::HttpRequestPtr& req, Callback&& cb, const std::string& text, const std::string& rid)
{
    if(!allowed(req,security::Operation::RestricoesManage,cb))return;
    auto aluno=idFrom(text),id=idFrom(rid);auto j=body(req);models::RestricaoAluno v;
    if(!aluno||!id||!req->query().empty()||!j||!parse(*j,true,v)){cb(error(drogon::k400BadRequest,"Informe ids válidos e categoria, descrição, grupo_muscular e ativo."));return;}v.id=*id;v.alunoId=*aluno;
    repository().atualizar(security::AuthorizationGuard::context(req).identity.academiaId,v,[cb](const auto& saved){if(!saved){cb(error(drogon::k404NotFound,"Restrição não encontrada para este aluno."));return;}cb(drogon::HttpResponse::newHttpJsonResponse(json(*saved)));},dbError(cb));
}
void RestricaoAlunoController::remover(const drogon::HttpRequestPtr& req, Callback&& cb, const std::string& text, const std::string& rid)
{
    if(!allowed(req,security::Operation::RestricoesManage,cb))return;
    auto aluno=idFrom(text),id=idFrom(rid);if(!aluno||!id||!req->query().empty()||!req->body().empty()){cb(error(drogon::k400BadRequest,"Informe ids válidos, sem query ou body."));return;}
    repository().desativar(security::AuthorizationGuard::context(req).identity.academiaId,*aluno,*id,[cb](const auto& saved){if(!saved){cb(error(drogon::k404NotFound,"Restrição não encontrada para este aluno."));return;}cb(drogon::HttpResponse::newHttpJsonResponse(json(*saved)));},dbError(cb));
}
}
