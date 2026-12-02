#include "traininghub/optimization/PontuacaoRecomendacao.h"

#include <algorithm>

namespace traininghub::optimization
{
CriteriosPontuacao pontuar(const std::vector<DiaDistribuido> &dias, const ResultadoFiltro &filtro)
{
    CriteriosPontuacao criterios;
    if (dias.empty()) return criterios;

    std::array<bool, GRUPOS_MUSCULARES.size()> coberto{};
    std::size_t preenchidas = 0, maior = 0, menor = dias.front().exercicios.size();
    int pares = 0, repeticoes = 0;
    for (std::size_t indice = 0; indice < dias.size(); ++indice)
    {
        const auto &dia = dias[indice];
        for (const auto exercicio : dia.exercicios)
        {
            const auto grupo = indiceDoGrupo(filtro.compativeis[exercicio].grupoMuscular);
            if (grupo) coberto[static_cast<std::size_t>(*grupo)] = true;
        }
        preenchidas += dia.exercicios.size();
        maior = std::max(maior, dia.exercicios.size());
        menor = std::min(menor, dia.exercicios.size());
        for (std::size_t a = 0; a < dia.grupos.size(); ++a)
            for (std::size_t b = a + 1; b < dia.grupos.size(); ++b)
            {
                const auto familia = FAMILIA_DO_GRUPO[static_cast<std::size_t>(dia.grupos[a])];
                if (familia != Familia::Core && familia == FAMILIA_DO_GRUPO[static_cast<std::size_t>(dia.grupos[b])])
                    ++pares;
            }
        if (indice > 0) repeticoes += familiasEmComum(dias[indice - 1].grupos, dia.grupos);
    }
    criterios.cobertura = PESO_COBERTURA * static_cast<int>(std::count(coberto.begin(), coberto.end(), true));
    criterios.preenchimento = PESO_PREENCHIMENTO * static_cast<int>(preenchidas);
    criterios.equilibrio = -PESO_EQUILIBRIO * static_cast<int>(maior - menor);
    criterios.sinergia = PESO_SINERGIA * pares;
    criterios.recuperacao = -PESO_RECUPERACAO * repeticoes;
    return criterios;
}
}
