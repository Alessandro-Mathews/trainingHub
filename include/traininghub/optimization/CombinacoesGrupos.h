#pragma once

// TH-54: geracao de combinacoes de grupos musculares por dia.

#include "traininghub/optimization/RecomendacaoModelo.h"

#include <functional>

namespace traininghub::optimization
{
struct ResultadoCombinacoes
{
    std::size_t geradas{};
    bool truncado{};
};

// Enumera as particoes de `grupos` (G') em exatamente `dias` blocos nao vazios cujos
// tamanhos diferem em no maximo 1. Os blocos nao sao rotulados: cada particao aparece uma
// unica vez, em ordem lexicografica da sua forma canonica (restricted growth string).
// Nenhuma combinacao e gerada quando `dias` < 1 ou quando ha menos grupos que dias.
// A enumeracao para em `limite` combinacoes e marca `truncado`.
ResultadoCombinacoes gerarCombinacoes(const std::vector<int> &grupos, int dias,
    const std::function<void(const Combinacao &)> &visitar, std::size_t limite = LIMITE_COMBINACOES);

// Conveniencia para testes: materializa todas as combinacoes geradas.
std::vector<Combinacao> listarCombinacoes(const std::vector<int> &grupos, int dias,
    std::size_t limite = LIMITE_COMBINACOES);
}
