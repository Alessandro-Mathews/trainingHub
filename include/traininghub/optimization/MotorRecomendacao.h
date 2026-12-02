#pragma once

// TH-57: selecao da melhor recomendacao e pipeline completo do motor
// (filtro -> combinacoes -> distribuicao -> pontuacao -> selecao).

#include "traininghub/optimization/PontuacaoRecomendacao.h"

namespace traininghub::optimization
{
// Dias e exercicios por dia nos limites, grupos-alvo nao vazios, canonicos e sem repeticao.
bool entradaValida(const EntradaMotor &entrada);

// Indice da maior pontuacao total. No empate vence o primeiro candidato, ou seja, a
// combinacao que vem antes na ordem canonica da TH-54. Lista vazia gera nullopt.
std::optional<std::size_t> selecionarMelhor(const std::vector<CriteriosPontuacao> &candidatos);

// Executa o motor de forma deterministica: a mesma entrada, em qualquer ordem de
// exercicios ou restricoes, produz o mesmo resultado. Lanca std::invalid_argument
// quando entradaValida(entrada) e falso.
ResultadoMotor recomendar(const EntradaMotor &entrada);
}
