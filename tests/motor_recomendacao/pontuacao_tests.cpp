// TH-56: pontuacao das recomendacoes, com valores calculados a mao.

#include "teste.h"
#include "traininghub/optimization/PontuacaoRecomendacao.h"

namespace motor_teste
{
void testarPontuacao()
{
    using namespace traininghub::optimization;
    const auto filtro = filtrarExercicios(catalogoCompleto(), todosOsGrupos(), {});

    // Dia 1 {Peitoral, Ombros}: 11, 31, 12. Dia 2 {Costas, Quadriceps}: 21, 81, 22.
    const auto a = pontuar(distribuirPorDias({{0, 2}, {1, 7}}, filtro, 3), filtro);
    exigir(a.cobertura == 4 * PESO_COBERTURA, "Cobertura: quatro grupos");
    exigir(a.preenchimento == 6 * PESO_PREENCHIMENTO, "Preenchimento: seis vagas");
    exigir(a.equilibrio == 0, "Equilibrio: dias com 3 e 3");
    exigir(a.sinergia == PESO_SINERGIA, "Sinergia: Peitoral e Ombros (Empurrar)");
    exigir(a.recuperacao == 0, "Recuperacao: Empurrar seguido de Puxar/Pernas");
    exigir(a.total() == 74, "Total 40 + 30 + 0 + 4 + 0");

    // Um exercicio por dia: Costas e Triceps ficam sem exercicio; Empurrar repete em dias seguidos.
    const auto b = pontuar(distribuirPorDias({{0, 1}, {2, 4}}, filtro, 1), filtro);
    exigir(b.cobertura == 2 * PESO_COBERTURA && b.preenchimento == 2 * PESO_PREENCHIMENTO
        && b.sinergia == PESO_SINERGIA && b.recuperacao == -PESO_RECUPERACAO && b.total() == 26,
        "Cobertura parcial e penalidade de recuperacao");

    // Dias desiguais: 2 e 4 exercicios.
    const auto c = pontuar(distribuirPorDias({{0}, {1, 2}}, filtro, 5), filtro);
    exigir(c.equilibrio == -2 * PESO_EQUILIBRIO, "Equilibrio penaliza a diferenca entre dias");

    // Abdomen (Core) entre dois dias de Empurrar nao gera sobreposicao com eles.
    const auto core = pontuar(distribuirPorDias({{0}, {6}}, filtro, 1), filtro);
    exigir(core.sinergia == 0 && core.recuperacao == 0, "Core sem sinergia e sem penalidade de recuperacao");

    const auto vazio = pontuar({}, filtro);
    exigir(vazio.total() == 0, "Sem dias, pontuacao zero");
    exigir(pontuar(distribuirPorDias({{0, 2}, {1, 7}}, filtro, 3), filtro).total() == a.total(), "Pontuacao deterministica");
}
}
