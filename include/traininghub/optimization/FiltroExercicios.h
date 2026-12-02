#pragma once

// TH-53: filtro de exercicios incompativeis com as restricoes ativas do Aluno (TH-47).

#include "traininghub/optimization/RecomendacaoModelo.h"

namespace traininghub::optimization
{
struct ResultadoFiltro
{
    // Exercicios aproveitaveis, ordenados por (indice canonico do grupo, id).
    std::vector<ExercicioCandidato> compativeis;
    // Para cada grupo canonico, os indices em `compativeis`, em ordem crescente de id.
    std::array<std::vector<std::size_t>, GRUPOS_MUSCULARES.size()> porGrupo;
    // G': grupos-alvo nao restritos com ao menos um exercicio compativel, em ordem canonica.
    std::vector<int> gruposDisponiveis;
    // Grupos restritos sem repeticao, em ordem canonica.
    std::vector<std::string> gruposRestritos;
    // Exercicios cujo grupo possui restricao ativa, dentro ou fora dos grupos-alvo.
    std::int64_t incompativeis{};
};

// Compara grupos por igualdade exata, como a consulta de referencia da TH-47. Um grupo
// restrito exclui todos os exercicios dele. Exercicios com grupo fora dos onze valores
// canonicos nunca sao aproveitados. Lista vazia de restricoes NAO significa exercicio
// seguro: significa somente que nenhuma incompatibilidade foi cadastrada.
ResultadoFiltro filtrarExercicios(const std::vector<ExercicioCandidato> &exercicios,
    const std::vector<std::string> &gruposAlvo, const std::vector<std::string> &gruposRestritos);
}
