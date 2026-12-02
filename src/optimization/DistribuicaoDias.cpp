#include "traininghub/optimization/DistribuicaoDias.h"

#include <limits>

namespace traininghub::optimization
{
namespace
{
std::array<bool, 3> familias(const std::vector<int> &grupos)
{
    std::array<bool, 3> presentes{};
    for (const auto grupo : grupos)
    {
        const auto familia = FAMILIA_DO_GRUPO[static_cast<std::size_t>(grupo)];
        if (familia != Familia::Core) presentes[static_cast<std::size_t>(familia)] = true;
    }
    return presentes;
}
}

int familiasEmComum(const std::vector<int> &a, const std::vector<int> &b)
{
    const auto primeiro = familias(a), segundo = familias(b);
    int comum = 0;
    for (std::size_t familia = 0; familia < primeiro.size(); ++familia)
        if (primeiro[familia] && segundo[familia]) ++comum;
    return comum;
}

std::vector<DiaDistribuido> distribuirPorDias(const Combinacao &combinacao, const ResultadoFiltro &filtro,
    int exerciciosPorDia)
{
    std::vector<DiaDistribuido> dias;
    if (combinacao.empty() || exerciciosPorDia < 1) return dias;
    std::vector<bool> usado(combinacao.size(), false);
    std::size_t atual = 0;
    for (std::size_t posicao = 0; posicao < combinacao.size(); ++posicao)
    {
        if (posicao > 0)
        {
            int melhor = std::numeric_limits<int>::max();
            const auto anterior = atual;
            for (std::size_t bloco = 0; bloco < combinacao.size(); ++bloco)
            {
                if (usado[bloco]) continue;
                const auto comum = familiasEmComum(combinacao[anterior], combinacao[bloco]);
                if (comum < melhor) { melhor = comum; atual = bloco; }
            }
        }
        usado[atual] = true;

        DiaDistribuido dia;
        dia.grupos = combinacao[atual];
        std::vector<std::size_t> proximo(dia.grupos.size(), 0);
        bool restou = true;
        while (static_cast<int>(dia.exercicios.size()) < exerciciosPorDia && restou)
        {
            restou = false;
            for (std::size_t grupo = 0; grupo < dia.grupos.size()
                 && static_cast<int>(dia.exercicios.size()) < exerciciosPorDia; ++grupo)
            {
                const auto &lista = filtro.porGrupo[static_cast<std::size_t>(dia.grupos[grupo])];
                if (proximo[grupo] >= lista.size()) continue;
                dia.exercicios.push_back(lista[proximo[grupo]++]);
                restou = true;
            }
        }
        dias.push_back(std::move(dia));
    }
    return dias;
}
}
