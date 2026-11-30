#pragma once

#include <cstdint>
#include <optional>
#include <string>

namespace traininghub::models
{
struct Treino
{
    std::int64_t id{};
    std::int64_t academiaId{};
    std::string nome;
    std::optional<std::string> descricao;
    std::optional<std::int64_t> responsavelInstrutorId;
    bool ativo{true};
    std::string criadoEm;
};
}
