# TrainingHub — Status de Implementação

Estado em **04/12/2026**, na `main` no commit `a2e60f9` (merge do PR #47, TH-66), mais a
documentação da TH-62. O CI desse commit passou
([execução 47403965658](https://github.com/Alessandro-Mathews/trainingHub/actions/runs/47403965658)).
A versão final é a tag `v1.0.0`, no commit `dee7f12` (merge do PR #48, TH-62), com
[CI verde](https://github.com/Alessandro-Mathews/trainingHub/actions/runs/47460028666) e [release](https://github.com/Alessandro-Mathews/trainingHub/releases/tag/v1.0.0).
Este documento resume o que existe. Os contratos detalhados estão
nos `docs/TH-*.md`, e a visão técnica no [Manual Técnico](manual-tecnico.md).

## Resumo

| Item | Situação |
| --- | --- |
| Módulos de negócio | Todos implementados e integrados (tabela abaixo) |
| Banco | 14 migrations (`001` a `014`), 14 tabelas |
| API | 67 rotas REST/JSON, sessão de servidor, autorização em 32 operações |
| Interface | 11 telas, com a repaginação visual e o menu por perfil da TH-66 |
| Componente avançado | Motor de recomendação integrado (TH-52 a TH-59, TH-68) |
| Testes | 11 testes CTest; 32 suítes Python (19 HTTP, 12 de interface, 1 fluxo integrado) |
| CI | GitHub Actions em todo PR e push na `main`; publica o pacote Windows como artefato |
| Documentação | README, Manual do Usuário, Manual Técnico, roteiro de demonstração, limitações e roadmap, seções das Sprints (TH-62) |
| Versão final | Tag `v1.0.0` em `dee7f12`, com release e pacote Windows anexado |

## Módulos

| Módulo | API | Tela | THs | Na `main` desde |
| --- | --- | --- | --- | --- |
| Academias e saúde | `GET /api/academias`, `/api/health`, `/api/health/database` | Dashboard, Academias | estrutura inicial (API, 30/09), TH-21 (telas, 28/10) | 30/09/2026 |
| Perfis | CRUD `/api/perfis` | — ("Em breve") | TH-20 | 17/10/2026 |
| Autenticação | `/api/auth/login`, `/me`, `/logout` | Login | TH-24, TH-28 | 20/10/2026 |
| Usuários | `/api/usuarios` (criar, listar, editar, status) | Via Alunos e Instrutores | TH-19, TH-63 | 27/10/2026 |
| Autorização | `AuthorizationService` + `AuthorizationGuard` | — | TH-25, TH-34 | 02/11/2026 |
| Alunos e instrutores | `/api/alunos`, `/api/instrutores`, vínculo, `/api/me/alunos` | Alunos, Instrutores | TH-26, TH-27, TH-30 a TH-35, TH-58 | 07/11/2026 |
| Planos | `/api/planos` | Planos | TH-36, TH-39 | 26/11/2026 |
| Matrículas | `/api/matriculas`, cancelamento, `/api/me/matriculas` | Matrículas, Minhas matrículas | TH-37, TH-38, TH-40 a TH-42 | 26/11/2026 |
| Exercícios | `/api/exercicios` | Exercícios | TH-43, TH-48 | 29/11/2026 |
| Treinos e composição | `/api/treinos`, `/api/treinos/{id}/exercicios` | Treinos | TH-44, TH-45, TH-49 | 30/11/2026 |
| Atribuição de treino | `/api/alunos/{id}/treino`, `/api/me/treino` | Meu treino (sem tela de atribuição manual) | TH-46, TH-50 | 30/11/2026 |
| Restrições do aluno | `/api/alunos/{id}/restricoes` | Exibidas em Recomendações (sem tela própria) | TH-47 | 02/12/2026 |
| Motor de recomendação | prévia, rascunho, ajuste, aprovação, rejeição, exclusão | Recomendações | TH-52 a TH-59, TH-68 | 02/12/2026 |
| Importação JSON | `tools/importar_dados.py` (usa a API) | — | TH-64 | 03/12/2026 |
| Experiência | cronômetro, checklist, "Ver execução", página de apresentação | Meu treino, Recomendações, `/inicio.html` | TH-65, TH-67 | 03/12/2026 |
| Repaginação visual | design tokens, Dashboard com contadores e Panorama, menu por perfil, coluna Instrutor, séries e progresso por dia, −30 s / +30 s, "▶ Vídeo" | todas | TH-66 | 04/12/2026 |
| Criação do banco | `tools/inicializar_banco.py` | — | TH-62 | branch da TH-62 |

## Ambiente

- Windows 11, MSYS2 UCRT64 (GCC, CMake, Ninja), C++20.
- vcpkg `x64-mingw-dynamic`:
  - o CI usa o modo manifest, fixado no commit `e456309`;
  - a máquina local usa o modo clássico em `C:\Projetos\vcpkg`.
- Drogon 1.9.13 (ORM + SQLite), SQLite, Argon2.
- Servidor em `127.0.0.1:8080`; banco em `./data/traininghub.db`, com
  `connection_number: 1`.
- **Build local bloqueado** desde o incidente do vcpkg (TH-52 a TH-57): as entregas
  seguintes foram validadas com o pacote gerado pelo CI. Ver o
  [registro na Sprint 12](entrega/sprint-12.md#incidente-do-vcpkg-ambiente-de-build).

## Validação do Início rápido (TH-62, 04/12/2026)

O Início rápido do [README](../README.md#início-rápido-sem-compilar) foi seguido do
zero, numa pasta temporária, com uma cópia do pacote do CI
(`C:\Projetos\traininghub-bin-final`). O banco de desenvolvimento não foi usado.

| # | Passo | Resultado |
| --- | --- | --- |
| 1 | `tools/inicializar_banco.py` | 14 migrations aplicadas; academia 1 e ADMIN criados; hash `$argon2id$v=19$m=65536,t=3,p=1$` |
| 2 | Subir `traininghub.exe` | `/api/health/database` 200 |
| 3 | Login do ADMIN | 200; `/api/auth/me` com `role` ADMIN |
| 4 | Criar instrutor e aluno (`aluno@exemplo.com`) com as mesmas chamadas das telas; vincular | 201, 201, 200 |
| 5 | `tools/importar_dados.py tools/dados-demo.json` | Código 0, 0 erros. Resultado: 33 exercícios, 3 planos, 2 treinos, restrição de Ombros e "Treino A — Iniciante" atribuído |
| 6 | Matrícula no plano Mensal | 201 |
| 7 | INSTRUTOR gera recomendação (3 dias × 4 exercícios) | 201 RASCUNHO, pontuação 200, 12 itens, nenhum de Ombros |
| 8 | INSTRUTOR aprova | 200 APROVADA; treino criado e atribuído |
| 9 | ALUNO consulta | Meu treino com o treino aprovado, 12 exercícios nos dias 1 a 3; matrícula ATIVA; `/api/alunos` 403 |
| 10 | Banco ao final | `integrity_check` ok; `foreign_key_check` sem violações |

Também foram testados:

- a recusa do script quando o banco já existe, sem alterar o arquivo;
- a recusa de senha vazia, sem deixar arquivo;
- o login com senha errada: 401.

## Pendências para a entrega final

- Registro do ensaio cronometrado (Sprint 12). Os vídeos 16:9 e 9:16 já foram gravados e
  publicados (16:9: <https://youtu.be/LD7jfY3yAm4>; 9:16:
  <https://www.instagram.com/reel/Dgl-FlbBQkG/>).

Code freeze: 04/12/2026, 16:01, no commit `a2e60f9`. O build local foi restaurado em
04/12/2026 (testes C++ compilados e executados com MSYS2 UCRT64).

As limitações do produto estão em [limitacoes-e-roadmap.md](limitacoes-e-roadmap.md).
