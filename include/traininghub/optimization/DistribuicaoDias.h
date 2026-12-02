#pragma once

// TH-55: distribuicao dos exercicios pelos dias de uma combinacao de grupos.

#include "traininghub/optimization/FiltroExercicios.h"

namespace traininghub::optimization
{
// Sobreposicao entre dois dias: familias Empurrar/Puxar/Pernas presentes em ambos.
int familiasEmComum(const std::vector<int> &a, const std::vector<int> &b);

// 1. Ordena os blocos em dias: o dia 1 e o bloco do menor grupo canonico; cada dia seguinte
//    e o bloco restante com menos familias em comum com o dia anterior (empate: o primeiro
//    bloco da combinacao). Heuristica gulosa e deterministica.
// 2. Preenche cada dia com ate `exerciciosPorDia` exercicios, em rodizio entre os grupos do
//    dia (ordem canonica), escolhendo em cada grupo o proximo id crescente. Um dia so fica
//    incompleto quando os grupos dele nao tem exercicios suficientes.
// Cada grupo pertence a um unico dia, entao nenhum exercicio se repete na semana.
std::vector<DiaDistribuido> distribuirPorDias(const Combinacao &combinacao, const ResultadoFiltro &filtro,
    int exerciciosPorDia);
}
