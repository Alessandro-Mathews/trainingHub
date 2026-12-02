// TH-57: selecao da melhor recomendacao e pipeline completo. Contem o main do CTest.

#include "teste.h"
#include "traininghub/optimization/CombinacoesGrupos.h"
#include "traininghub/optimization/MotorRecomendacao.h"

#include <algorithm>
#include <iostream>
#include <set>

namespace motor_teste
{
namespace
{
using namespace traininghub::optimization;

EntradaMotor entradaBase(int dias, int porDia)
{
    EntradaMotor entrada;
    entrada.diasPorSemana = dias;
    entrada.exerciciosPorDia = porDia;
    entrada.gruposAlvo = todosOsGrupos();
    entrada.exercicios = catalogoCompleto();
    return entrada;
}

std::vector<std::vector<std::int64_t>> plano(const Recomendacao &recomendacao)
{
    std::vector<std::vector<std::int64_t>> dias;
    for (const auto &dia : recomendacao.dias)
    {
        std::vector<std::int64_t> ids;
        for (const auto &item : dia.exercicios) ids.push_back(item.exercicioId);
        dias.push_back(ids);
    }
    return dias;
}

CriteriosPontuacao total(int valor)
{
    CriteriosPontuacao criterios;
    criterios.cobertura = valor;
    return criterios;
}
}

void testarSelecao()
{
    using namespace traininghub::optimization;
    exigir(!selecionarMelhor({}),"Sem candidatos, sem selecao");
    exigir(selecionarMelhor({total(10), total(30), total(30), total(20)}) == 1U, "Maior total; empate fica com o primeiro");
    exigir(selecionarMelhor({total(-5)}) == 0U, "Candidato unico e selecionado mesmo negativo");

    // Validacao da entrada.
    exigir(entradaValida(entradaBase(1, 1)) && entradaValida(entradaBase(6, 10)), "Limites aceitos");
    for (const auto &[dias, porDia] : std::vector<std::pair<int, int>>{{0, 3}, {7, 3}, {3, 0}, {3, 11}})
        exigir(!entradaValida(entradaBase(dias, porDia)), "Limites rejeitados");
    auto grupos = entradaBase(3, 3);
    grupos.gruposAlvo = {};
    exigir(!entradaValida(grupos), "Alvo vazio rejeitado");
    grupos.gruposAlvo = {"Peitoral", "Peitoral"};
    exigir(!entradaValida(grupos), "Grupo repetido rejeitado");
    grupos.gruposAlvo = {"peitoral"};
    exigir(!entradaValida(grupos), "Grupo nao canonico rejeitado");
    bool lancou = false;
    try { recomendar(grupos); } catch (const std::invalid_argument &) { lancou = true; }
    exigir(lancou, "Motor recusa entrada invalida");

    // Motivos sem recomendacao.
    auto semExercicio = entradaBase(1, 3);
    semExercicio.gruposAlvo = {"Peitoral"};
    semExercicio.gruposRestritos = {"Peitoral"};
    const auto vazio = recomendar(semExercicio);
    exigir(!vazio.recomendacao && vazio.motivo == Motivo::SemExerciciosCompativeis
        && vazio.combinacoesAvaliadas == 0 && vazio.exerciciosIncompativeis == 2, "SEM_EXERCICIOS_COMPATIVEIS");
    auto poucos = entradaBase(3, 3);
    poucos.gruposAlvo = {"Peitoral", "Costas"};
    const auto insuficiente = recomendar(poucos);
    exigir(!insuficiente.recomendacao && insuficiente.motivo == Motivo::GruposInsuficientes, "GRUPOS_INSUFICIENTES");

    // Pipeline completo: 3 dias, 4 exercicios por dia, Ombros restrito.
    auto entrada = entradaBase(3, 4);
    entrada.gruposRestritos = {"Ombros"};
    const auto resultado = recomendar(entrada);
    exigir(resultado.recomendacao && resultado.motivo == Motivo::Nenhum, "Recomendacao gerada");
    exigir(resultado.gruposRestritos == std::vector<std::string>{"Ombros"} && resultado.exerciciosIncompativeis == 2,
        "Restricao refletida no resultado");
    exigir(resultado.combinacoesAvaliadas == 2100, "Particoes 4+3+3 de dez grupos: 10!/(4!3!3!2!) = 2100");
    const auto &recomendacao = *resultado.recomendacao;
    exigir(recomendacao.dias.size() == 3 && recomendacao.pontuacao == recomendacao.criterios.total(), "Tres dias pontuados");
    std::set<std::int64_t> exercicios;
    std::set<std::string> gruposVistos;
    for (const auto &dia : recomendacao.dias)
    {
        exigir(dia.exercicios.size() <= 4, "Limite por dia");
        for (const auto &grupo : dia.grupos)
            exigir(gruposVistos.insert(grupo).second, "Cada grupo aparece em um so dia");
        std::int64_t posicao = 0;
        for (const auto &item : dia.exercicios)
        {
            exigir(item.grupoMuscular != "Ombros", "Nenhum exercicio de grupo restrito");
            exigir(std::find(dia.grupos.begin(), dia.grupos.end(), item.grupoMuscular) != dia.grupos.end(),
                "Exercicio pertence a um grupo do dia");
            exigir(item.ordem == dia.dia * ORDEM_POR_DIA + ++posicao && item.ordem >= 101, "Ordem dia*100 + posicao");
            exigir(item.series == SERIES_SUGERIDAS && item.repeticoes == REPETICOES_SUGERIDAS
                && item.descansoSegundos == DESCANSO_SUGERIDO_SEGUNDOS, "Prescricao sugerida fixa");
            exigir(exercicios.insert(item.exercicioId).second, "Exercicio nao se repete na semana");
        }
    }
    exigir(gruposVistos.size() == 10, "Os dez grupos disponiveis distribuidos");

    // Busca exaustiva: nenhuma combinacao pontua mais, e o empate fica com a primeira.
    const auto filtro = filtrarExercicios(entrada.exercicios, entrada.gruposAlvo, entrada.gruposRestritos);
    std::vector<CriteriosPontuacao> todos;
    std::vector<std::vector<DiaDistribuido>> distribuicoes;
    for (const auto &combinacao : listarCombinacoes(filtro.gruposDisponiveis, 3))
    {
        distribuicoes.push_back(distribuirPorDias(combinacao, filtro, 4));
        todos.push_back(pontuar(distribuicoes.back(), filtro));
    }
    const auto escolhido = selecionarMelhor(todos);
    exigir(escolhido && todos[*escolhido].total() == recomendacao.pontuacao, "Pontuacao maxima entre todas as combinacoes");
    for (std::size_t dia = 0; dia < 3; ++dia)
    {
        std::vector<std::string> nomes;
        for (const auto grupo : distribuicoes[*escolhido][dia].grupos)
            nomes.emplace_back(GRUPOS_MUSCULARES[static_cast<std::size_t>(grupo)]);
        exigir(nomes == recomendacao.dias[dia].grupos, "Mesma combinacao escolhida pela selecao independente");
    }

    // Determinismo: a ordem de leitura do banco nao muda o resultado.
    auto embaralhada = entrada;
    std::reverse(embaralhada.exercicios.begin(), embaralhada.exercicios.end());
    embaralhada.gruposRestritos = {"Ombros", "Ombros"};
    const auto repetido = recomendar(embaralhada);
    exigir(repetido.recomendacao && plano(*repetido.recomendacao) == plano(recomendacao)
        && repetido.recomendacao->pontuacao == recomendacao.pontuacao, "Mesmo resultado para a mesma entrada");

    // Pior caso: cinco dias com os onze grupos (17.325 combinacoes).
    const auto pior = recomendar(entradaBase(5, 10));
    exigir(pior.recomendacao && pior.combinacoesAvaliadas == 17325, "Pior caso avaliado por inteiro");
}
}

int main()
{
    try
    {
        motor_teste::testarFiltro();
        motor_teste::testarCombinacoes();
        motor_teste::testarDistribuicao();
        motor_teste::testarPontuacao();
        motor_teste::testarSelecao();
        std::cout << "Motor de recomendacao passed: filtro por restricao, particoes equilibradas exaustivas (pior caso 17325), "
                     "distribuicao por dias, pontuacao inteira, selecao deterministica e ordem dia*100+posicao.\n";
        return 0;
    }
    catch (const std::exception &error)
    {
        std::cerr << error.what() << '\n';
        return 1;
    }
}
