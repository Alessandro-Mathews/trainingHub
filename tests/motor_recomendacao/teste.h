#pragma once

// Apoio comum aos testes puros do motor de recomendacao (TH-52 a TH-57).

#include "traininghub/optimization/RecomendacaoModelo.h"

#include <stdexcept>
#include <string>
#include <vector>

namespace motor_teste
{
inline void exigir(bool condicao, const std::string &mensagem)
{
    if (!condicao) throw std::runtime_error(mensagem);
}

inline traininghub::optimization::ExercicioCandidato exercicio(std::int64_t id, const std::string &grupo)
{
    return {id, "Exercicio " + std::to_string(id), grupo};
}

inline std::vector<std::string> todosOsGrupos()
{
    return std::vector<std::string>(traininghub::optimization::GRUPOS_MUSCULARES.begin(),
        traininghub::optimization::GRUPOS_MUSCULARES.end());
}

// Dois exercicios por grupo canonico: ids 10*g+1 e 10*g+2 (g = indice canonico + 1).
inline std::vector<traininghub::optimization::ExercicioCandidato> catalogoCompleto()
{
    std::vector<traininghub::optimization::ExercicioCandidato> catalogo;
    for (std::size_t g = 0; g < traininghub::optimization::GRUPOS_MUSCULARES.size(); ++g)
        for (std::int64_t n = 1; n <= 2; ++n)
            catalogo.push_back(exercicio(static_cast<std::int64_t>(g + 1) * 10 + n,
                std::string(traininghub::optimization::GRUPOS_MUSCULARES[g])));
    return catalogo;
}

void testarFiltro();
void testarCombinacoes();
void testarDistribuicao();
void testarPontuacao();
void testarSelecao();
}
