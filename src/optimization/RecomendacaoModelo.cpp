#include "traininghub/optimization/RecomendacaoModelo.h"

namespace traininghub::optimization
{
std::optional<int> indiceDoGrupo(std::string_view grupo)
{
    for (std::size_t indice = 0; indice < GRUPOS_MUSCULARES.size(); ++indice)
        if (GRUPOS_MUSCULARES[indice] == grupo) return static_cast<int>(indice);
    return std::nullopt;
}
}
