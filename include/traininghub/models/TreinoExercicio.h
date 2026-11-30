#pragma once

#include <cstdint>
#include <optional>
#include <string>

namespace traininghub::models
{
struct TreinoExercicio
{
    std::int64_t id{};
    std::int64_t treinoId{};
    std::int64_t exercicioId{};
    std::int64_t series{};
    std::int64_t repeticoes{};
    std::optional<std::int64_t> descansoSegundos;
    std::int64_t ordem{};
    std::string criadoEm;
};
}
