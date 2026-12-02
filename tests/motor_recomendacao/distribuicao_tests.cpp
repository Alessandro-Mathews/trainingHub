// TH-55: distribuicao dos exercicios por dias.

#include "teste.h"
#include "traininghub/optimization/DistribuicaoDias.h"

#include <set>

namespace motor_teste
{
namespace
{
std::vector<std::int64_t> ids(const traininghub::optimization::DiaDistribuido &dia,
    const traininghub::optimization::ResultadoFiltro &filtro)
{
    std::vector<std::int64_t> valores;
    for (const auto indice : dia.exercicios) valores.push_back(filtro.compativeis[indice].id);
    return valores;
}
}

void testarDistribuicao()
{
    using namespace traininghub::optimization;
    const auto filtro = filtrarExercicios(catalogoCompleto(), todosOsGrupos(), {});
    // Peitoral=0 e Ombros=2 (Empurrar), Costas=1 (Puxar), Quadriceps=7 e Gluteos=9 (Pernas), Triceps=4 (Empurrar).
    exigir(familiasEmComum({0, 1}, {2, 4}) == 1 && familiasEmComum({0, 1}, {7, 9}) == 0
        && familiasEmComum({6}, {6}) == 0, "Familias em comum ignoram Core");

    // Rodizio entre os grupos do dia, id crescente dentro do grupo.
    const auto rodizio = distribuirPorDias({{0, 2}, {1, 7}}, filtro, 3);
    exigir(rodizio.size() == 2, "Um dia por bloco");
    exigir(rodizio[0].grupos == std::vector<int>{0, 2} && ids(rodizio[0], filtro) == std::vector<std::int64_t>{11, 31, 12},
        "Dia 1: Peitoral, Ombros, Peitoral");
    exigir(ids(rodizio[1], filtro) == std::vector<std::int64_t>{21, 81, 22}, "Dia 2: Costas, Quadriceps, Costas");

    // Ordem gulosa dos dias: depois de {Peitoral, Costas} vem o bloco sem familia em comum.
    const auto ordem = distribuirPorDias({{0, 1}, {2, 4}, {7, 9}}, filtro, 2);
    exigir(ordem[0].grupos == std::vector<int>{0, 1} && ordem[1].grupos == std::vector<int>{7, 9}
        && ordem[2].grupos == std::vector<int>{2, 4}, "Dias seguem a menor sobreposicao de familias");

    // Dia incompleto quando os grupos dele nao tem exercicios suficientes.
    const auto curto = distribuirPorDias({{0}, {1, 2}}, filtro, 5);
    exigir(curto[0].exercicios.size() == 2 && curto[1].exercicios.size() == 4, "Dia limitado aos exercicios existentes");

    // Nenhum exercicio se repete na semana e cada dia respeita o limite.
    const auto semana = distribuirPorDias({{0, 3, 6, 9}, {1, 4, 7}, {2, 5, 8, 10}}, filtro, 10);
    std::set<std::size_t> vistos;
    std::size_t total = 0;
    for (const auto &dia : semana)
    {
        exigir(dia.exercicios.size() <= 10, "Limite de exercicios por dia");
        total += dia.exercicios.size();
        vistos.insert(dia.exercicios.begin(), dia.exercicios.end());
    }
    exigir(vistos.size() == total && total == 22, "Exercicio unico na semana; todos aproveitados");
    exigir(distribuirPorDias({{0, 3, 6, 9}, {1, 4, 7}, {2, 5, 8, 10}}, filtro, 10).size() == semana.size()
        && ids(distribuirPorDias({{0, 3, 6, 9}, {1, 4, 7}, {2, 5, 8, 10}}, filtro, 10)[1], filtro) == ids(semana[1], filtro),
        "Distribuicao deterministica");
    exigir(distribuirPorDias({}, filtro, 3).empty() && distribuirPorDias({{0}}, filtro, 0).empty(), "Entrada vazia");
}
}
