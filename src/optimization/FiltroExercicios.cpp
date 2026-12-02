#include "traininghub/optimization/FiltroExercicios.h"

#include <algorithm>

namespace traininghub::optimization
{
ResultadoFiltro filtrarExercicios(const std::vector<ExercicioCandidato> &exercicios,
    const std::vector<std::string> &gruposAlvo, const std::vector<std::string> &gruposRestritos)
{
    std::array<bool, GRUPOS_MUSCULARES.size()> alvo{};
    std::array<bool, GRUPOS_MUSCULARES.size()> restrito{};
    for (const auto &grupo : gruposAlvo)
        if (const auto indice = indiceDoGrupo(grupo)) alvo[*indice] = true;
    for (const auto &grupo : gruposRestritos)
        if (const auto indice = indiceDoGrupo(grupo)) restrito[*indice] = true;

    ResultadoFiltro resultado;
    for (std::size_t indice = 0; indice < GRUPOS_MUSCULARES.size(); ++indice)
        if (restrito[indice]) resultado.gruposRestritos.emplace_back(GRUPOS_MUSCULARES[indice]);

    std::vector<std::pair<int, const ExercicioCandidato *>> aproveitaveis;
    for (const auto &exercicio : exercicios)
    {
        const auto indice = indiceDoGrupo(exercicio.grupoMuscular);
        if (!indice) continue;
        if (restrito[*indice]) { ++resultado.incompativeis; continue; }
        if (alvo[*indice]) aproveitaveis.emplace_back(*indice, &exercicio);
    }
    // A ordem nao depende da ordem de leitura do banco, o que torna o motor deterministico.
    std::sort(aproveitaveis.begin(), aproveitaveis.end(), [](const auto &a, const auto &b)
    { return a.first != b.first ? a.first < b.first : a.second->id < b.second->id; });
    for (const auto &[grupo, exercicio] : aproveitaveis)
    {
        resultado.porGrupo[grupo].push_back(resultado.compativeis.size());
        resultado.compativeis.push_back(*exercicio);
    }
    for (std::size_t indice = 0; indice < GRUPOS_MUSCULARES.size(); ++indice)
        if (!resultado.porGrupo[indice].empty()) resultado.gruposDisponiveis.push_back(static_cast<int>(indice));
    return resultado;
}
}
