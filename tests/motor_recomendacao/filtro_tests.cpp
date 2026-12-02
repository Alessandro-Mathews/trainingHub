// TH-53: filtro de exercicios incompativeis.

#include "teste.h"
#include "traininghub/optimization/FiltroExercicios.h"

namespace motor_teste
{
void testarFiltro()
{
    using namespace traininghub::optimization;
    exigir(indiceDoGrupo("Peitoral") == 0 && indiceDoGrupo("Panturrilhas") == 10, "Indices canonicos");
    for (const auto *invalido : {"", "peitoral", "Peitoral ", "Biceps", "Abdomen"})
        exigir(!indiceDoGrupo(invalido), "Comparacao de grupo deve ser exata, sem normalizacao");

    // Restricao ativa exclui todos os exercicios do grupo, dentro e fora do alvo.
    const std::vector<ExercicioCandidato> exercicios{exercicio(5, "Costas"), exercicio(3, "Peitoral"),
        exercicio(9, "Ombros"), exercicio(1, "Peitoral"), exercicio(7, "Quadríceps"), exercicio(8, "Desconhecido")};
    const auto resultado = filtrarExercicios(exercicios, {"Peitoral", "Costas", "Ombros"},
        {"Ombros", "Quadríceps", "Ombros"});
    exigir(resultado.compativeis.size() == 3, "Somente exercicios do alvo e nao restritos");
    exigir(resultado.compativeis[0].id == 1 && resultado.compativeis[1].id == 3 && resultado.compativeis[2].id == 5,
        "Ordem por grupo canonico e id, independente da entrada");
    exigir(resultado.incompativeis == 2, "Exercicios de grupos restritos contam como incompativeis, mesmo fora do alvo");
    exigir(resultado.gruposRestritos == std::vector<std::string>{"Ombros", "Quadríceps"},
        "Grupos restritos sem repeticao e em ordem canonica");
    exigir(resultado.gruposDisponiveis == std::vector<int>{0, 1}, "G' contem somente grupos com exercicio compativel");
    exigir(resultado.porGrupo[0] == std::vector<std::size_t>{0, 1}
        && resultado.porGrupo[1] == std::vector<std::size_t>{2} && resultado.porGrupo[2].empty(),
        "Indices por grupo apontam para os compativeis");

    // Sem restricoes nada e excluido; isso NAO significa exercicio seguro, so nenhuma incompatibilidade cadastrada.
    const auto livre = filtrarExercicios(catalogoCompleto(), todosOsGrupos(), {});
    exigir(livre.compativeis.size() == 22 && livre.incompativeis == 0 && livre.gruposDisponiveis.size() == 11,
        "Sem restricoes todos os exercicios canonicos sao aproveitaveis");

    // Todos os grupos-alvo restritos: G' vazio.
    const auto bloqueado = filtrarExercicios(catalogoCompleto(), {"Peitoral"}, {"Peitoral"});
    exigir(bloqueado.compativeis.empty() && bloqueado.gruposDisponiveis.empty() && bloqueado.incompativeis == 2,
        "Alvo totalmente restrito nao deixa exercicio");
}
}
