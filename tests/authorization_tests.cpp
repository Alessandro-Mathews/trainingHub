#include "traininghub/security/AuthorizationService.h"

#include <array>
#include <iostream>
#include <stdexcept>
#include <type_traits>

namespace
{
using traininghub::security::Operation;

// Without default: a new enumerator fails this build until the count, list and matrix are updated.
#pragma GCC diagnostic push
#pragma GCC diagnostic error "-Wswitch"
constexpr std::size_t operationCount(Operation operation = Operation::ContextRead)
{
    switch (operation)
    {
    case Operation::ContextRead: case Operation::AcademiasRead: case Operation::PerfisRead:
    case Operation::PerfisManage: case Operation::UsuariosRead: case Operation::UsuariosCreate:
    case Operation::AlunosCreate: case Operation::AlunosRead: case Operation::InstrutoresCreate:
    case Operation::InstrutoresRead: case Operation::AlunosInstrutorRead: case Operation::AlunosInstrutorManage:
    case Operation::UsuariosUpdate: case Operation::UsuariosManageStatus: case Operation::PlanosRead:
    case Operation::PlanosManage: case Operation::MatriculasRead: case Operation::MatriculasManage:
    case Operation::MatriculasSelfRead: case Operation::ExerciciosRead: case Operation::ExerciciosManage:
    case Operation::TreinosRead: case Operation::TreinosManage: case Operation::AlunosTreinoRead:
    case Operation::AlunosTreinoManage: case Operation::TreinosSelfRead: case Operation::RestricoesRead:
    case Operation::RestricoesManage: case Operation::RecomendacoesGerar: case Operation::RecomendacoesRead:
    case Operation::RecomendacoesManage: case Operation::AlunosVinculadosSelfRead:
        break;
    }
    return static_cast<std::size_t>(Operation::AlunosVinculadosSelfRead) + 1;
}
#pragma GCC diagnostic pop

template <std::size_t Size>
constexpr bool listsEveryOperation(const std::array<Operation, Size> &operations)
{
    if (Size != operationCount()) return false;
    for (std::size_t index = 0; index < Size; ++index)
        if (operations[index] != static_cast<Operation>(index)) return false;
    return true;
}
}

int main()
{
    using namespace traininghub::security;
    try
    {
        constexpr std::array roles{Role::UNKNOWN, Role::ADMIN, Role::GESTOR, Role::INSTRUTOR, Role::ALUNO};
        constexpr std::array operations{Operation::ContextRead, Operation::AcademiasRead,
            Operation::PerfisRead, Operation::PerfisManage, Operation::UsuariosRead, Operation::UsuariosCreate,
            Operation::AlunosCreate, Operation::AlunosRead, Operation::InstrutoresCreate, Operation::InstrutoresRead,
            Operation::AlunosInstrutorRead, Operation::AlunosInstrutorManage,
            Operation::UsuariosUpdate, Operation::UsuariosManageStatus, Operation::PlanosRead, Operation::PlanosManage,
            Operation::MatriculasRead, Operation::MatriculasManage, Operation::MatriculasSelfRead,
            Operation::ExerciciosRead, Operation::ExerciciosManage, Operation::TreinosRead, Operation::TreinosManage,
            Operation::AlunosTreinoRead, Operation::AlunosTreinoManage, Operation::TreinosSelfRead,
            Operation::RestricoesRead, Operation::RestricoesManage,
            Operation::RecomendacoesGerar, Operation::RecomendacoesRead, Operation::RecomendacoesManage,
            Operation::AlunosVinculadosSelfRead};
        const bool access[5][32] = {
            {false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false},
            {true, true, true, true, true, true, true, true, true, true, true, true, true, true, true, true, true, true, false, true, true, true, true, true, true, false, true, true, true, true, true, false},
            {true, false, true, false, true, true, true, true, true, true, true, true, true, true, true, true, true, true, false, true, true, true, true, true, true, false, true, true, true, true, true, false},
            {true, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, true, false, true, true, true, true, false, true, false, true, true, true, true},
            {true, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, true, false, false, false, false, false, false, true, false, false, false, false, false, false}
        };
        // A missing column would otherwise be read out of bounds by the loop below.
        static_assert(std::extent_v<decltype(access), 0> == roles.size());
        static_assert(std::extent_v<decltype(access), 1> == operations.size());
        static_assert(listsEveryOperation(operations));
        const bool assignments[5][5] = {
            {false, false, false, false, false},
            {false, false, true, true, true},
            {false, false, false, true, true},
            {false, false, false, false, false},
            {false, false, false, false, false}
        };
        for (std::size_t actor = 0; actor < roles.size(); ++actor)
        {
            for (std::size_t operation = 0; operation < operations.size(); ++operation)
                if (AuthorizationService::allows(roles[actor], operations[operation]) != access[actor][operation])
                    throw std::runtime_error("Access matrix mismatch");
            for (std::size_t target = 0; target < roles.size(); ++target)
                if (AuthorizationService::canAssign(roles[actor], roles[target]) != assignments[actor][target])
                    throw std::runtime_error("Assignment matrix mismatch");
        }
        const std::array names{"Administrador", "Gestor", "Instrutor", "Aluno"};
        for (std::size_t index = 0; index < names.size(); ++index)
            if (roleFromName(names[index]) != roles[index + 1])
                throw std::runtime_error("Canonical name mismatch");
        for (const auto *name : {"", "Admin", "ADMIN", "admin", "administrador", "Administrador ", " Aluno", "aluno"})
            if (roleFromName(name) != Role::UNKNOWN)
                throw std::runtime_error("Noncanonical name received privileges");
        if (AuthorizationService::allows(Role::ADMIN, static_cast<Operation>(999)))
            throw std::runtime_error("Unknown operation allowed");
        std::cout << "Authorization role, access and assignment matrices passed.\n";
        return 0;
    }
    catch (const std::exception &error)
    {
        std::cerr << error.what() << '\n';
        return 1;
    }
}
