#include "traininghub/optimization/CombinacoesGrupos.h"

namespace traininghub::optimization
{
namespace
{
// Backtracking sobre a forma canonica (restricted growth string): o elemento i entra em um
// bloco ja aberto ou abre o proximo. Cada bloco aceita no maximo `menor` elementos, e somente
// `maiores` blocos podem chegar a `menor + 1`. Como n = dias * menor + maiores, toda folha com
// `dias` blocos tem exatamente esse formato equilibrado.
struct Enumeracao
{
    const std::vector<int> &grupos;
    std::size_t dias;
    std::size_t menor;
    std::size_t maiores;
    const std::function<void(const Combinacao &)> &visitar;
    std::size_t limite;
    Combinacao blocos;
    std::size_t blocosMaiores{};
    ResultadoCombinacoes resultado;

    // Retorna false quando o limite foi atingido e a enumeracao deve parar.
    bool proximo(std::size_t posicao)
    {
        if (posicao == grupos.size())
        {
            if (blocos.size() != dias) return true;
            if (resultado.geradas == limite) { resultado.truncado = true; return false; }
            ++resultado.geradas;
            visitar(blocos);
            return true;
        }
        const auto restantes = grupos.size() - posicao - 1;
        for (std::size_t bloco = 0; bloco < blocos.size(); ++bloco)
        {
            const auto tamanho = blocos[bloco].size();
            const bool cresce = tamanho == menor;
            if (tamanho > menor || (cresce && blocosMaiores == maiores)) continue;
            // Os dias ainda sem grupo precisam de elementos suficientes.
            if (restantes < dias - blocos.size()) continue;
            if (cresce) ++blocosMaiores;
            blocos[bloco].push_back(grupos[posicao]);
            const bool continuar = proximo(posicao + 1);
            blocos[bloco].pop_back();
            if (cresce) --blocosMaiores;
            if (!continuar) return false;
        }
        if (blocos.size() < dias)
        {
            blocos.push_back({grupos[posicao]});
            const bool continuar = proximo(posicao + 1);
            blocos.pop_back();
            if (!continuar) return false;
        }
        return true;
    }
};
}

ResultadoCombinacoes gerarCombinacoes(const std::vector<int> &grupos, int dias,
    const std::function<void(const Combinacao &)> &visitar, std::size_t limite)
{
    if (dias < 1 || grupos.size() < static_cast<std::size_t>(dias)) return {};
    const auto total = static_cast<std::size_t>(dias);
    Enumeracao enumeracao{grupos, total, grupos.size() / total, grupos.size() % total, visitar, limite, {}, 0, {}};
    enumeracao.proximo(0);
    return enumeracao.resultado;
}

std::vector<Combinacao> listarCombinacoes(const std::vector<int> &grupos, int dias, std::size_t limite)
{
    std::vector<Combinacao> combinacoes;
    gerarCombinacoes(grupos, dias, [&combinacoes](const Combinacao &combinacao)
    { combinacoes.push_back(combinacao); }, limite);
    return combinacoes;
}
}
