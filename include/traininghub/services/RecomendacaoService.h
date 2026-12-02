#pragma once

#include "traininghub/optimization/RecomendacaoModelo.h"
#include "traininghub/repositories/RecomendacaoRepository.h"
#include "traininghub/repositories/TreinoRepository.h"
#include "traininghub/security/ValidatedAuthContext.h"

namespace traininghub::services
{
enum class RecomendacaoError { InvalidInput, Unauthorized, Forbidden, NotFound, IneligibleAluno, Internal };

struct ParametrosRecomendacao
{
    std::int64_t diasPorSemana{};
    std::int64_t exerciciosPorDia{};
    // nullopt: os onze grupos canonicos.
    std::optional<std::vector<std::string>> gruposAlvo;
};

struct RecomendacaoGerada
{
    std::int64_t alunoId{};
    int diasPorSemana{};
    int exerciciosPorDia{};
    std::vector<std::string> gruposAlvo;
    optimization::ResultadoMotor resultado;
};

class RecomendacaoService
{
public:
    using Callback = std::function<void(const RecomendacaoGerada &)>;
    using ErrorCallback = std::function<void(RecomendacaoError)>;
    RecomendacaoService(repositories::RecomendacaoRepository repository, repositories::TreinoRepository treinos);
    // Calcula sob demanda; nada e gravado.
    void gerar(const security::ValidatedAuthContext &actor, std::int64_t alunoId,
        const ParametrosRecomendacao &parametros, Callback callback, ErrorCallback errorCallback) const;
private:
    repositories::RecomendacaoRepository repository_;
    repositories::TreinoRepository treinos_;
};
}
