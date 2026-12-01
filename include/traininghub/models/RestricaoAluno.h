#pragma once

#include <cstdint>
#include <optional>
#include <string>

namespace traininghub::models
{
struct RestricaoAluno
{
    std::int64_t id{};
    std::int64_t alunoId{};
    std::string categoria;
    std::string descricao;
    std::optional<std::string> grupoMuscular;
    bool ativo{true};
    std::string criadoEm;
    std::string atualizadoEm;
};
}
