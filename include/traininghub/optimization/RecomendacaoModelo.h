#pragma once

// TH-52: modelo da Recomendacao de Treinos. Tipos puros, sem Drogon nem SQLite,
// usados por todas as etapas do motor (TH-53 a TH-57).

#include <array>
#include <cstdint>
#include <optional>
#include <string>
#include <string_view>
#include <vector>

namespace traininghub::optimization
{
// Os onze grupos canonicos da TH-43, na ordem canonica usada por todo o motor.
inline constexpr std::array<std::string_view, 11> GRUPOS_MUSCULARES{
    "Peitoral", "Costas", "Ombros", "Bíceps", "Tríceps", "Antebraços",
    "Abdômen", "Quadríceps", "Posteriores de coxa", "Glúteos", "Panturrilhas"};

// Familias de movimento usadas pela pontuacao. Core nao conta para sinergia nem recuperacao.
enum class Familia { Empurrar, Puxar, Pernas, Core };
inline constexpr std::array<Familia, 11> FAMILIA_DO_GRUPO{
    Familia::Empurrar, Familia::Puxar, Familia::Empurrar, Familia::Puxar, Familia::Empurrar, Familia::Puxar,
    Familia::Core, Familia::Pernas, Familia::Pernas, Familia::Pernas, Familia::Pernas};

// Indice canonico do grupo, ou nullopt para texto fora dos onze valores (comparacao exata).
std::optional<int> indiceDoGrupo(std::string_view grupo);

// Limites da entrada e constantes da prescricao sugerida.
inline constexpr int DIAS_MINIMO = 1;
inline constexpr int DIAS_MAXIMO = 6;
inline constexpr int EXERCICIOS_POR_DIA_MINIMO = 1;
inline constexpr int EXERCICIOS_POR_DIA_MAXIMO = 10;
inline constexpr int SERIES_SUGERIDAS = 3;
inline constexpr int REPETICOES_SUGERIDAS = 12;
inline constexpr int DESCANSO_SUGERIDO_SEGUNDOS = 60;
// Ordem gravavel na TH-45: dia * ORDEM_POR_DIA + posicao (101, 102, ..., 201, ...).
inline constexpr int ORDEM_POR_DIA = 100;
// Teto de seguranca da TH-54. O pior caso com os onze grupos e 17.325, entao nao corta.
inline constexpr std::size_t LIMITE_COMBINACOES = 20000;

// Pesos inteiros da TH-56; inteiros mantem a pontuacao exata e deterministica.
inline constexpr int PESO_COBERTURA = 10;
inline constexpr int PESO_PREENCHIMENTO = 5;
inline constexpr int PESO_EQUILIBRIO = 3;
inline constexpr int PESO_SINERGIA = 4;
inline constexpr int PESO_RECUPERACAO = 8;

struct ExercicioCandidato
{
    std::int64_t id{};
    std::string nome;
    std::string grupoMuscular;
};

// Entrada do motor: parametros do Instrutor/Gestor e dados ja lidos do banco.
struct EntradaMotor
{
    int diasPorSemana{};
    int exerciciosPorDia{};
    std::vector<std::string> gruposAlvo;
    std::vector<ExercicioCandidato> exercicios; // somente exercicios ativos do tenant
    std::vector<std::string> gruposRestritos;    // grupos com restricao ativa do Aluno
};

// Combinacao (TH-54): grupos por dia, como indices canonicos. Cada bloco e crescente e
// os blocos seguem a ordem do menor indice; cada grupo aparece em exatamente um bloco.
using Combinacao = std::vector<std::vector<int>>;

// Dia distribuido (TH-55): grupos e exercicios por indice em ResultadoFiltro::compativeis.
struct DiaDistribuido
{
    std::vector<int> grupos;
    std::vector<std::size_t> exercicios;
};

struct CriteriosPontuacao
{
    int cobertura{};
    int preenchimento{};
    int equilibrio{};
    int sinergia{};
    int recuperacao{};
    int total() const { return cobertura + preenchimento + equilibrio + sinergia + recuperacao; }
};

struct ItemRecomendado
{
    std::int64_t exercicioId{};
    std::string nome;
    std::string grupoMuscular;
    int series{SERIES_SUGERIDAS};
    int repeticoes{REPETICOES_SUGERIDAS};
    int descansoSegundos{DESCANSO_SUGERIDO_SEGUNDOS};
    std::int64_t ordem{};
};

struct DiaRecomendado
{
    int dia{};
    std::vector<std::string> grupos;
    std::vector<ItemRecomendado> exercicios;
};

struct Recomendacao
{
    std::vector<DiaRecomendado> dias;
    CriteriosPontuacao criterios;
    int pontuacao{};
};

enum class Motivo { Nenhum, SemExerciciosCompativeis, GruposInsuficientes };

struct ResultadoMotor
{
    std::optional<Recomendacao> recomendacao;
    Motivo motivo{Motivo::Nenhum};
    std::vector<std::string> gruposRestritos; // sem repeticao, na ordem canonica
    std::int64_t exerciciosIncompativeis{};
    std::int64_t combinacoesAvaliadas{};
};
}
