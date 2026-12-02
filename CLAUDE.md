# CLAUDE.md — TrainingHub

Projeto acadêmico (Ciência da Computação, 8NA): aplicação web de gestão de academias, com alunos, instrutores, planos, matrículas, exercícios, treinos e restrições. O trabalho é organizado por THs (tickets do Jira) e Sprints.

Contexto completo: @docs/PROJECT_CONTEXT.md

Fontes de verdade, nesta ordem: código atual → `docs/TH-*.md` → `migrations/` → `tests/`. O PROJECT_CONTEXT é um resumo. Se ele divergir do código, **reporte a divergência antes de alterar qualquer coisa**.

## Stack e ambiente
- C++20, Drogon 1.9.13, SQLite, Argon2, REST + JSON
- Frontend: HTML, CSS, JS puro, Bootstrap 5.3.3 local (`public/`)
- Build: CMake + Ninja, GCC via **MSYS2 UCRT64**, vcpkg **`x64-mingw-dynamic`** (não trocar nenhum dos dois)
- Windows 11. Repositório em `C:\Projetos\trainingHub` (`/c/Projetos/trainingHub` no MSYS2), vcpkg em `C:\Projetos\vcpkg`
- Build e execução (MSYS2 UCRT64): `cmake --build build` e `./build/traininghub.exe` → http://127.0.0.1:8080
- Testes: CTest (C++) e suítes Python de integração em `tests/`, todas registradas no `.github/workflows/ci.yml`

## Arquitetura (obrigatória)
Controller → Service → Repository → SQLite
- **Controller:** HTTP, parsing estrito, autorização da rota
- **Service:** regras de negócio e **segunda checagem de autorização**
- **Repository:** SQL, com o tenant e as checagens de responsável repetidas no próprio SQL
- Todo módulo novo segue esse padrão. Use as TH-43 a 46 (Exercícios, Treinos, Composição, Atribuição) como referência de estilo e formatação.

## Regras invioláveis
1. **Multi-tenant por academia:** toda leitura e escrita é amarrada à `academiaId` da sessão. Recurso de outra academia, ou inexistente, retorna **404**.
2. **Sessão de servidor** (cookie `JSESSIONID`). Nunca introduzir JWT.
3. **Perfis canônicos:** ADMIN, GESTOR, INSTRUTOR, ALUNO. Sem aliases nem permissões implícitas. Operação nova entra no `AuthorizationService` **e** na matriz de `tests/authorization_tests.cpp`, com as dimensões corretas.
4. **Autorização sempre no backend.** Menu oculto ou validação em JS não contam.
5. **JSON estrito:** `rejectDupKeys`, content-type `application/json` exato, `stackLimit`, rejeitar campos e query params inesperados.
6. **IDs são int64.** Nunca `double`. No frontend, preservar valores acima de 2^53 (ver `public/js/api.js`).
7. **Status HTTP:** 400 entrada inválida, 401 sem sessão, 403 sem permissão, 404 inexistente ou oculto, 409 só para conflito esperado. Não mapear qualquer erro SQLite para 409. Autenticação vem antes de validações que possam vazar dados.
8. **Migrations são incrementais e imutáveis.** Nunca altere uma migration já integrada; crie a próxima numeração.
9. Sem DELETE físico de entidades de negócio: desativação via `ativo` / `PUT .../status`, salvo contrato documentado em contrário.

## Banco e testes
- **Nunca** altere `data/traininghub.db` sem autorização explícita. Antes de qualquer alteração autorizada: servidor parado, backup e conferência de integridade (`foreign_key_check`, `integrity_check`).
- Testes e sondas rodam com banco temporário ou cópia, nunca com o banco real.
- Toda TH entrega: testes de repository (C++), suíte HTTP em Python (tenant, permissões por perfil, inativos, IDs grandes, JSON inválido), registro no CMake e no CI, e `docs/TH-XX-*.md` no padrão das outras THs.
- Prefira testar fluxos pela API em vez de inserir vínculos por SQL.

## Git (o usuário executa)
- **Não rode** `git add`, `commit`, `push`, `merge`, `rebase`, `reset` nem `checkout` sem autorização explícita. Comandos de leitura (`status`, `log`, `diff`, `show`) estão liberados.
- Commits no formato do `CONTRIBUTING.md`: `TH-XX tipo: descrição`.
- Ao terminar uma tarefa, entregue o resumo do diff, os resultados dos testes e os comandos git sugeridos.

## Fluxo de trabalho por TH
1. Ler a TH, os docs relacionados, o código real, as migrations e os testes.
2. Propor o desenho (endpoints, autorização, modelo, status, validações, inativos, tenant, concorrência, escopo e fora de escopo) e **esperar aprovação**.
3. Implementar.
4. Validar: build sem warnings, CTest completo, suíte nova e regressões dos módulos dependentes.
5. Fazer a revisão independente com um subagente que não participou da implementação (BLOCKER / IMPORTANT / MINOR). Corrigir e repetir até zerar BLOCKER e IMPORTANT.
6. Entregar ao usuário.

## Comunicação
Responder em português do Brasil. Ser direto e citar evidências com `arquivo:linha`.
