# Sprint 03 — Estrutura Inicial Funcionando

**Prazo da Sprint: 19/09/2026.** O repositório só começou em 30/09/2026. Por isso,
**nenhum item desta Sprint estava pronto no prazo**. A tabela mostra quando cada item
passou a existir na `main`, segundo o Git.

| Item do enunciado | Onde está atendido | Concluído em |
| --- | --- | --- |
| Descrição da estrutura implementada | Estrutura em camadas do commit inicial; [Manual Técnico](../manual-tecnico.md#organização-dos-módulos) | 30/09/2026 |
| Banco de dados conectado | `config.json` + `GET /api/health/database` | 30/09/2026 |
| Login | TH-24 (API e sessão); TH-28 (tela de login) | 20/10 e 08/11/2026 |
| Cadastro de usuários | TH-19 (API); telas de Alunos e Instrutores (TH-31, TH-32) | 27/10/2026; 16 e 21/11/2026 |
| Controle de perfis | TH-20 (CRUD de perfis); TH-25 (autorização por perfil) | 17/10 e 02/11/2026 |
| CRUD principal | Perfis (TH-20) e Usuários (TH-19, TH-63) | 17/10 a 10/11/2026 |
| Execução local | [README](../../README.md#início-rápido-sem-compilar) | instruções finais na TH-62 |
| Link do repositório | <https://github.com/Alessandro-Mathews/trainingHub> | — |

## Estrutura implementada

O commit inicial (30/09/2026) criou o servidor C++20 com Drogon e a divisão em camadas
usada até o fim:

- `controllers/`: HTTP;
- `services/`: regras de negócio;
- `repositories/`: SQL;
- `models/`: estruturas de dados;
- `migrations/`: esquema do banco.

O primeiro módulo foi o de Academias (`GET /api/academias`), mais as rotas de saúde do
servidor e do banco. A identidade visual e o layout web vieram com a TH-21
(28/10/2026).

```mermaid
flowchart LR
  nav["Navegador"] --> ctrl["Controller"] --> svc["Service"] --> repo["Repository"] --> db[("SQLite")]
```

## Banco de dados conectado

- O Drogon abre o arquivo SQLite definido em `config.json` (`db_clients`).
- `GET /api/health/database` executa uma consulta e responde
  `{"database": "connected"}`. O Dashboard mostra esse estado como "Banco de dados".
- A migration `001_initial_schema.sql` criou `academia`, `perfil` e `usuario`.

![Dashboard com o estado do banco](../img/sprint03-dashboard-banco.png)

## Login, cadastro e controle de perfis

**Login (TH-24, 20/10/2026; tela na TH-28, 08/11/2026)**

- `POST /api/auth/login` com código da academia, e-mail e senha;
- a sessão fica no servidor (cookie `JSESSIONID`);
- a senha é guardada só como hash Argon2id.

![Tela de login](../img/sprint03-login.png)

**Cadastro de usuários (TH-19, 27/10/2026)**

- `POST /api/usuarios` cria a conta na academia da sessão, com perfil, nome, e-mail e
  senha;
- o e-mail é único por academia (409 se repetido).

Pela interface, as contas são criadas nas telas de Alunos (TH-31, 16/11/2026) e de
Instrutores (TH-32, 21/11/2026). Não há tela genérica de usuários: o item aparece no
menu como "Em breve".

**Controle de perfis (TH-20, 17/10/2026; TH-25, 02/11/2026)**

- Os quatro perfis canônicos são ADMIN, GESTOR, INSTRUTOR e ALUNO, criados pela
  migration 002.
- Cada rota exige uma permissão, checada no Controller e de novo no Service.
- A matriz completa está no [Manual Técnico](../manual-tecnico.md#autorização).

![Resposta 403 de GET /api/perfis para o INSTRUTOR](../img/sprint03-perfil-403.png)

## CRUD principal

O CRUD da base de acesso é o de **perfis e usuários**:

| Operação | Perfis (TH-20) | Usuários (TH-19, TH-63) |
| --- | --- | --- |
| Cadastrar | `POST /api/perfis` | `POST /api/usuarios` |
| Consultar | `GET /api/perfis`, `GET /api/perfis/{id}` | `GET /api/usuarios`, `GET /api/usuarios/{id}` |
| Atualizar | `PUT /api/perfis/{id}` | `PUT /api/usuarios/{id}` (TH-63, 10/11/2026) |
| Excluir | `DELETE /api/perfis/{id}` | Desativação: `PUT /api/usuarios/{id}/status` (TH-63) |

Os CRUDs dos módulos de negócio vieram nas Sprints seguintes: alunos, instrutores,
planos, matrículas, exercícios e treinos. Todos seguem a regra abaixo.

### "Excluir" no CRUD: desativação em vez de exclusão física

O produto **não faz DELETE físico de entidades de negócio**. Usuários, planos,
exercícios, treinos e restrições são "excluídos" por desativação: campo `ativo` e rotas
`PUT .../status`. Matrículas são canceladas (`PUT /api/matriculas/{id}/cancelamento`,
com `cancelado_em`).

Motivos:

- **histórico:** uma matrícula antiga continua apontando para o aluno e o plano que
  existiam quando foi feita;
- **integridade:** nenhuma chave estrangeira apaga em cascata (`ON DELETE RESTRICT` a
  partir da migration 003, o padrão do SQLite na 001), então apagar
  um registro referenciado é recusado pelo banco;
- **reversibilidade:** um registro desativado por engano pode ser reativado.

A exclusão física existe só onde o registro não é histórico:

| O que é excluído | Rota | Motivo | TH | Concluído em |
| --- | --- | --- | --- | --- |
| Exercício dentro de um treino | `DELETE /api/treinos/{treinoId}/exercicios/{itemId}` | A composição é configuração do treino, não histórico. | TH-45 | 30/11/2026 |
| Item de rascunho de recomendação | `DELETE /api/recomendacoes/{id}/itens/{itemId}` | O rascunho ainda está sendo ajustado. | TH-58 | 03/12/2026 |
| Perfil de acesso | `DELETE /api/perfis/{id}` (só ADMIN) | Mantido da TH-20; a FK recusa excluir um perfil usado por qualquer usuário, e a desativação também existe (`ativo: 0`). | TH-20 | 17/10/2026 |
| Rascunho de recomendação | `DELETE /api/recomendacoes/{id}` | O rascunho não gerou treino nem decisão; recomendações decididas não podem ser excluídas (409). | TH-68 | 03/12/2026 |

Fontes: `CLAUDE.md` (regra 9), `docs/TH-36-planos.md`, `docs/TH-45-exercicios-treino.md`,
`docs/TH-58-aprovacao-recomendacao.md`.

## Execução local

O procedimento completo está no [README](../../README.md):

- **Sem compilar:** pacote Windows do CI + `tools/inicializar_banco.py` (cria o banco, a
  primeira academia e o primeiro ADMIN) + `traininghub.exe`.
- **A partir do código:** MSYS2 UCRT64, CMake, Ninja e vcpkg, com os mesmos passos do CI.

A aplicação abre em <http://127.0.0.1:8080>.

No print abaixo, o servidor usa a porta 8081 (alterada no `config.json`), porque a 8080
estava ocupada na máquina da captura. O pacote é o do CI, com um banco novo.

![Servidor em execução local](../img/sprint03-execucao-local.png)

## Repositório

<https://github.com/Alessandro-Mathews/trainingHub>

## Dificuldades e próximos passos

- **Início tardio:** o primeiro commit é de 30/09/2026, depois do prazo desta Sprint.
  As instruções detalhadas das Sprints chegaram à equipe no fim do período.
- **Ambiente de build:** configurar o C++ com Drogon no Windows (MSYS2 UCRT64 e vcpkg
  `x64-mingw-dynamic`) tomou tempo. O ambiente foi fixado no CI (TH-22, 31/10/2026).
- **Próximos passos, na época:** módulo de alunos e instrutores (Sprint 4) e módulo
  comercial (Sprint 5).
