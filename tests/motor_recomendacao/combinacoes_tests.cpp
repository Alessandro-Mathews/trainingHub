// TH-54: combinacoes de grupos musculares por dia (particoes equilibradas de G').

#include "teste.h"
#include "traininghub/optimization/CombinacoesGrupos.h"

#include <algorithm>
#include <set>

namespace motor_teste
{
namespace
{
std::vector<int> primeiros(int n)
{
    std::vector<int> grupos(static_cast<std::size_t>(n));
    for (int i = 0; i < n; ++i) grupos[static_cast<std::size_t>(i)] = i;
    return grupos;
}

std::size_t contar(const std::vector<int> &grupos, int dias, std::size_t limite = traininghub::optimization::LIMITE_COMBINACOES)
{
    return traininghub::optimization::gerarCombinacoes(grupos, dias,
        [](const traininghub::optimization::Combinacao &) {}, limite).geradas;
}
}

void testarCombinacoes()
{
    using namespace traininghub::optimization;
    // Contagens exatas com os onze grupos: n! / (prod(tamanho!) * prod(blocos de mesmo tamanho)!).
    const std::size_t esperado[] = {0, 1, 462, 5775, 15400, 17325, 10395};
    for (int dias = 1; dias <= DIAS_MAXIMO; ++dias)
    {
        const auto resultado = gerarCombinacoes(primeiros(11), dias, [](const Combinacao &) {});
        exigir(resultado.geradas == esperado[dias] && !resultado.truncado, "Contagem exata de particoes equilibradas");
    }
    // Nenhum tamanho de G' (1 a 11) ultrapassa o pior caso, que cabe no limite: busca exaustiva.
    std::size_t maior = 0;
    for (int n = 1; n <= 11; ++n)
        for (int dias = 1; dias <= DIAS_MAXIMO; ++dias) maior = std::max(maior, contar(primeiros(n), dias));
    exigir(maior == 17325 && maior <= LIMITE_COMBINACOES, "Pior caso 17.325 dentro do limite");

    // Cada combinacao e uma particao valida, equilibrada, canonica e unica.
    const std::vector<int> grupos{0, 2, 4, 7, 9};
    const auto combinacoes = listarCombinacoes(grupos, 2);
    exigir(combinacoes.size() == 10, "C(5,2) particoes 3+2");
    std::set<Combinacao> unicas;
    for (const auto &combinacao : combinacoes)
    {
        exigir(combinacao.size() == 2, "Exatamente um bloco por dia");
        std::vector<int> todos;
        for (const auto &bloco : combinacao)
        {
            exigir(bloco.size() == 2 || bloco.size() == 3, "Blocos diferem em no maximo 1");
            exigir(std::is_sorted(bloco.begin(), bloco.end()), "Bloco em ordem canonica");
            todos.insert(todos.end(), bloco.begin(), bloco.end());
        }
        exigir(combinacao[0][0] < combinacao[1][0], "Blocos ordenados pelo menor grupo, sem simetrias");
        std::sort(todos.begin(), todos.end());
        exigir(todos == grupos, "Cada grupo aparece em exatamente um dia");
        unicas.insert(combinacao);
    }
    exigir(unicas.size() == combinacoes.size(), "Nenhuma particao repetida");
    exigir(combinacoes.front() == Combinacao{{0, 2, 4}, {7, 9}}, "Primeira combinacao na ordem canonica");
    exigir(listarCombinacoes(grupos, 2) == combinacoes, "Enumeracao deterministica");

    // Limite: corta e sinaliza; exatamente no limite nao e truncado.
    const auto cortado = gerarCombinacoes(primeiros(11), 5, [](const Combinacao &) {}, 100);
    exigir(cortado.geradas == 100 && cortado.truncado, "Limite de combinacoes respeitado");
    const auto exato = gerarCombinacoes(primeiros(4), 2, [](const Combinacao &) {}, 3);
    exigir(exato.geradas == 3 && !exato.truncado, "Exatamente no limite nao e truncado");

    // Sem particao possivel.
    exigir(contar(primeiros(2), 3) == 0, "Menos grupos que dias");
    exigir(contar({}, 1) == 0, "G' vazio");
    exigir(contar(primeiros(3), 0) == 0, "Zero dias");
}
}
