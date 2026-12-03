#pragma once

#include <cstdint>
#include <optional>
#include <string>
#include <vector>

namespace traininghub::models
{
// Item de uma recomendacao salva. Nome, grupo e atividade vem do exercicio atual (referencia viva).
struct RecomendacaoItem
{
    std::int64_t id{};
    std::int64_t exercicioId{};
    std::string nome;
    std::string grupoMuscular;
    bool exercicioAtivo{};
    std::int64_t series{};
    std::int64_t repeticoes{};
    std::optional<std::int64_t> descansoSegundos;
    std::int64_t ordem{}; // dia * 100 + posicao
};

struct Recomendacao
{
    std::int64_t id{};
    std::int64_t alunoId{};
    std::string alunoNome;
    std::string status; // RASCUNHO, APROVADA ou REJEITADA
    std::int64_t diasPorSemana{};
    std::int64_t exerciciosPorDia{};
    std::vector<std::string> gruposAlvo;
    std::int64_t pontuacao{};
    std::int64_t combinacoesAvaliadas{};
    std::int64_t criadoPorUsuarioId{};
    std::string criadoEm;
    std::optional<std::int64_t> decididoPorUsuarioId;
    std::optional<std::string> decididoEm;
    std::optional<std::string> motivoRejeicao;
    std::optional<std::int64_t> treinoId;
    std::int64_t totalItens{};
    std::vector<RecomendacaoItem> itens; // vazio na listagem
};
}
