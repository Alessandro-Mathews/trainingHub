#pragma once

#include <cstdint>
#include <optional>
#include <string>

namespace traininghub::models
{
struct Exercicio
{
    std::int64_t id{};
    std::int64_t academiaId{};
    std::string nome;
    std::optional<std::string> descricao;
    std::string grupoMuscular;
    bool ativo{true};
    std::string criadoEm;
};
}
