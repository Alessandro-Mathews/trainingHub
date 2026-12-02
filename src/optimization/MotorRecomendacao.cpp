#include "traininghub/optimization/MotorRecomendacao.h"
#include "traininghub/optimization/CombinacoesGrupos.h"

#include <stdexcept>

namespace traininghub::optimization
{
bool entradaValida(const EntradaMotor &entrada)
{
    if (entrada.diasPorSemana < DIAS_MINIMO || entrada.diasPorSemana > DIAS_MAXIMO
        || entrada.exerciciosPorDia < EXERCICIOS_POR_DIA_MINIMO || entrada.exerciciosPorDia > EXERCICIOS_POR_DIA_MAXIMO
        || entrada.gruposAlvo.empty() || entrada.gruposAlvo.size() > GRUPOS_MUSCULARES.size())
        return false;
    std::array<bool, GRUPOS_MUSCULARES.size()> visto{};
    for (const auto &grupo : entrada.gruposAlvo)
    {
        const auto indice = indiceDoGrupo(grupo);
        if (!indice || visto[static_cast<std::size_t>(*indice)]) return false;
        visto[static_cast<std::size_t>(*indice)] = true;
    }
    return true;
}

std::optional<std::size_t> selecionarMelhor(const std::vector<CriteriosPontuacao> &candidatos)
{
    std::optional<std::size_t> melhor;
    for (std::size_t indice = 0; indice < candidatos.size(); ++indice)
        if (!melhor || candidatos[indice].total() > candidatos[*melhor].total()) melhor = indice;
    return melhor;
}

ResultadoMotor recomendar(const EntradaMotor &entrada)
{
    if (!entradaValida(entrada)) throw std::invalid_argument("Entrada invalida para o motor de recomendacao");
    const auto filtro = filtrarExercicios(entrada.exercicios, entrada.gruposAlvo, entrada.gruposRestritos);
    ResultadoMotor resultado;
    resultado.gruposRestritos = filtro.gruposRestritos;
    resultado.exerciciosIncompativeis = filtro.incompativeis;
    if (filtro.gruposDisponiveis.empty()) { resultado.motivo = Motivo::SemExerciciosCompativeis; return resultado; }
    if (filtro.gruposDisponiveis.size() < static_cast<std::size_t>(entrada.diasPorSemana))
    { resultado.motivo = Motivo::GruposInsuficientes; return resultado; }

    // Selecao em fluxo: guarda so o melhor ate agora, com a regra de selecionarMelhor
    // (somente uma pontuacao estritamente maior substitui; empate mantem o primeiro).
    std::vector<DiaDistribuido> melhorDias;
    std::optional<CriteriosPontuacao> melhor;
    const auto combinacoes = gerarCombinacoes(filtro.gruposDisponiveis, entrada.diasPorSemana,
        [&](const Combinacao &combinacao)
        {
            auto dias = distribuirPorDias(combinacao, filtro, entrada.exerciciosPorDia);
            const auto criterios = pontuar(dias, filtro);
            if (!melhor || selecionarMelhor(std::vector<CriteriosPontuacao>{*melhor, criterios}) == std::size_t{1})
            {
                melhor = criterios;
                melhorDias = std::move(dias);
            }
        });
    resultado.combinacoesAvaliadas = static_cast<std::int64_t>(combinacoes.geradas);
    if (!melhor) { resultado.motivo = Motivo::GruposInsuficientes; return resultado; }

    auto &recomendacao = resultado.recomendacao.emplace();
    recomendacao.criterios = *melhor;
    recomendacao.pontuacao = melhor->total();
    for (std::size_t indice = 0; indice < melhorDias.size(); ++indice)
    {
        DiaRecomendado dia;
        dia.dia = static_cast<int>(indice) + 1;
        for (const auto grupo : melhorDias[indice].grupos)
            dia.grupos.emplace_back(GRUPOS_MUSCULARES[static_cast<std::size_t>(grupo)]);
        std::int64_t posicao = 0;
        for (const auto exercicio : melhorDias[indice].exercicios)
        {
            const auto &origem = filtro.compativeis[exercicio];
            ItemRecomendado item;
            item.exercicioId = origem.id;
            item.nome = origem.nome;
            item.grupoMuscular = origem.grupoMuscular;
            item.ordem = static_cast<std::int64_t>(dia.dia) * ORDEM_POR_DIA + ++posicao;
            dia.exercicios.push_back(std::move(item));
        }
        recomendacao.dias.push_back(std::move(dia));
    }
    return resultado;
}
}
