#pragma once

#include "traininghub/repositories/UsuarioRepository.h"
#include "traininghub/repositories/AuthContextRepository.h"
#include "traininghub/repositories/TreinoRepository.h"
#include "traininghub/security/AuthSession.h"
#include "traininghub/security/ValidatedAuthContext.h"

#include <functional>
#include <optional>

namespace traininghub::services
{

class AuthService
{
public:
    using AuthCallback =
        std::function<void(const std::optional<security::AuthSession> &)>;
    using ErrorCallback = std::function<void()>;
    using InstrutorCallback = std::function<void(std::optional<std::int64_t>)>;

    AuthService(repositories::UsuarioRepository repository,
                repositories::AuthContextRepository authContext,
                repositories::TreinoRepository instrutores);

    void authenticate(std::int64_t academiaId, const std::string &email,
                      const std::string &password, AuthCallback callback,
                      ErrorCallback errorCallback) const;

    // Cadastro de Instrutor da sessao, resolvido no servidor e amarrado ao tenant.
    // nullopt para outros perfis, sem cadastro em instrutor ou inelegivel; nunca nega acesso.
    void instrutorDoContexto(const security::ValidatedAuthContext &context,
                             InstrutorCallback callback, ErrorCallback errorCallback) const;

private:
    repositories::UsuarioRepository repository_;
    repositories::AuthContextRepository authContext_;
    repositories::TreinoRepository instrutores_;
};

}
