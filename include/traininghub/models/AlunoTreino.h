#pragma once

#include <cstdint>
#include <string>

namespace traininghub::models
{
struct AlunoTreino
{
    std::int64_t id{};
    std::int64_t alunoId{};
    std::int64_t treinoId{};
    std::string atribuidoEm;
};
}
