#pragma once

// TH-56: pontuacao inteira e explicavel de uma distribuicao semanal.

#include "traininghub/optimization/DistribuicaoDias.h"

namespace traininghub::optimization
{
// Criterios (pesos em RecomendacaoModelo.h):
// - cobertura:     +PESO_COBERTURA por grupo de G' que recebeu ao menos um exercicio;
// - preenchimento: +PESO_PREENCHIMENTO por vaga preenchida (maximo dias * exerciciosPorDia);
// - equilibrio:    -PESO_EQUILIBRIO * (maior dia - menor dia), em numero de exercicios;
// - sinergia:      +PESO_SINERGIA por par de grupos da mesma familia no mesmo dia;
// - recuperacao:   -PESO_RECUPERACAO por familia repetida em dias consecutivos.
// Abdomen (Core) nao participa de sinergia nem de recuperacao.
CriteriosPontuacao pontuar(const std::vector<DiaDistribuido> &dias, const ResultadoFiltro &filtro);
}
