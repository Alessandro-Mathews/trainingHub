# Sprint 08 — Sistema Praticamente Concluído

**Prazo da Sprint: 31/10/2026.** No prazo, a `main` tinha perfis, autenticação,
usuários, a Base Web e o CI (TH-19 a TH-24, até 31/10). O conjunto de funcionalidades
descrito aqui foi concluído em **03/12/2026**, depois do prazo.

| Item do enunciado | Onde está atendido | Concluído em |
| --- | --- | --- |
| Funcionalidades concluídas | Tabela abaixo; `docs/IMPLEMENTATION_STATUS.md` | 30/09 a 03/12/2026 |
| Principais fluxos em funcionamento | Três fluxos abaixo; `tests/fluxos_integrados.py` | 03/12/2026 |
| Controle de permissões | TH-25, TH-34, TH-46, TH-58; [Manual Técnico](../manual-tecnico.md#autorização) | 02/11 a 03/12/2026 |
| Melhorias de usabilidade | TH-48 a TH-50, TH-59, TH-65, TH-67 | 02/12 e 03/12/2026 |
| Revisão das regras de negócio | Seção abaixo | 21/11 a 03/12/2026 |
| Alterações de escopo | Seção abaixo | — |
| Link do repositório | <https://github.com/Alessandro-Mathews/trainingHub> | — |

## Funcionalidades concluídas

| Área | Funcionalidades | THs | Concluído em |
| --- | --- | --- | --- |
| Acesso | Login com sessão, logout, quatro perfis, autorização no servidor | TH-20, TH-24, TH-25, TH-28 | 17/10 a 08/11/2026 |
| Pessoas | Alunos, instrutores, vínculo, edição e desativação de contas | TH-19, TH-26, TH-27, TH-30 a TH-35, TH-63 | 27/10 a 26/11/2026 |
| Comercial | Planos, matrículas com snapshot e ciclo de vida, consulta pelo aluno | TH-36 a TH-42 | 26/11 a 29/11/2026 |
| Treinos | Catálogo de exercícios, treinos, composição, atribuição, Meu treino | TH-43 a TH-46, TH-48 a TH-50 | 29/11 a 03/12/2026 |
| Restrições | Lesões, condições e limitações do aluno por grupo muscular (API) | TH-47 | 02/12/2026 |
| Motor de recomendação | Geração, rascunho, ajuste, aprovação, rejeição e exclusão | TH-52 a TH-59, TH-68 | 02/12 e 03/12/2026 |
| Apoio | Importação JSON de dados de demonstração | TH-64 | 03/12/2026 |
| Experiência | Cronômetro de descanso, checklist do dia, ajustes pós-ensaio | TH-65, TH-67 | 03/12/2026 |

## Principais fluxos em funcionamento

**1. Cadastro e matrícula (ADMIN ou GESTOR)**

Cadastrar o instrutor → cadastrar o aluno → definir o instrutor responsável → criar o
plano → matricular o aluno. O aluno entra e vê a matrícula em "Minhas matrículas".

![Fluxo de cadastro e matrícula](../img/sprint08-fluxo-matricula.png)

**2. Treino montado (ADMIN, GESTOR ou INSTRUTOR)**

Cadastrar exercícios → criar o treino → montar com séries, repetições, descanso e ordem.

![Treino montado](../img/sprint08-fluxo-treino.png)

**3. Recomendação aprovada (INSTRUTOR)**

1. Gerar o rascunho para um aluno vinculado.
2. Revisar o rascunho: os grupos com restrição ficam de fora.
3. Ajustar um item.
4. Aprovar. O treino é criado e atribuído ao aluno.
5. O aluno vê o treino em "Meu treino", com o checklist e o cronômetro.

![Recomendação aprovada e Meu treino](../img/sprint08-fluxo-recomendacao.png)

Os três fluxos são percorridos pela API em `tests/fluxos_integrados.py`, com duas
academias (CT51 da Sprint 9).

## Controle de permissões

Cada rota exige uma permissão. O Controller a confere e o Service confere de novo; o
SQL repete a academia, o vínculo e o responsável. A matriz completa (4 perfis × 32
operações) está no [Manual Técnico](../manual-tecnico.md#autorização) e é testada em
`tests/authorization_tests.cpp`.

Exemplos de acessos permitidos e restritos:

| Ação | ADMIN | GESTOR | INSTRUTOR | ALUNO |
| --- | --- | --- | --- | --- |
| Cadastrar aluno ou instrutor | 201 | 201 | 403 | 403 |
| Criar conta de GESTOR | 201 | 403 | 403 | 403 |
| Criar plano ou matrícula | 201 | 201 | 403 | 403 |
| Criar treino | 201 | 201 | 201 (fica responsável) | 403 |
| Alterar treino de outro instrutor | 200 | 200 | 404 | 403 |
| Gerar recomendação para aluno vinculado | 201 | 201 | 201 | 403 |
| Gerar recomendação para aluno não vinculado | 201 | 201 | 404 | 403 |
| Ver `Meu treino` e `Minhas matrículas` | 403 | 403 | 403 | 200 |
| Registro de outra academia, em rota que o perfil pode usar | 404 | 404 | 404 | 403 (o perfil é checado antes) |
| Sem sessão | 401 | 401 | 401 | 401 |

Desde a TH-66, o menu não oferece a tela de Alunos ao INSTRUTOR. A chamada direta à API
continua negada pelo backend:

![Resposta 403 de GET /api/alunos para o INSTRUTOR](../img/sprint08-sem-permissao.png)

## Melhorias de usabilidade

| Melhoria | Motivo | TH |
| --- | --- | --- |
| Busca e filtros no catálogo de exercícios | Catálogo grande (33 exercícios na demonstração) | TH-48 |
| Treino exibido por dia (ordem 101, 201…) | Treinos divididos na semana | TH-49, TH-50 |
| Meu treino em cartões, pensado para o celular | O aluno usa o celular na academia | TH-50 |
| Grupos restritos do aluno mostrados antes de gerar | O instrutor sabe o que o motor vai excluir | TH-59 |
| Ajuste do rascunho em modal | Pedido no ensaio da apresentação | TH-67 |
| Exclusão de rascunho separada da rejeição | Rascunhos de teste poluíam o histórico | TH-67, TH-68 |
| Aviso de dia incompleto no rascunho | Evitar aprovar um dia vazio sem perceber | TH-67 |
| Cronômetro de descanso e checklist do dia | Acompanhar o treino sem papel | TH-65, TH-67 |
| Mensagens claras por situação (400, 403, 404, 409, sessão expirada) | Dizer ao usuário o que fazer | todas as telas |

## Revisão das regras de negócio

| Revisão | Ajuste efetuado | TH | Data |
| --- | --- | --- | --- |
| Autorização dos módulos de pessoas | Matriz consolidada; segunda checagem no Service | TH-34 | 21/11/2026 |
| Valor de `ativo` fora de 0/1 no banco | Passou a gerar erro controlado, nunca acesso | TH-33 | 21/11/2026 |
| Situação da matrícula | Calculada a partir das datas, nunca gravada; cancelamento só de matrícula ativa | TH-38 | 28/11/2026 |
| Exercício ou treino inativo | Não entra em novas associações; continua visível onde já estava | TH-45, TH-46 | 30/11/2026 |
| Leitura do instrutor | Continua vendo o treino atribuído ao seu aluno, mesmo que outro seja o responsável | TH-46 | 30/11/2026 |
| Restrições e o INSTRUTOR | O INSTRUTOR vê o grupo e a categoria, sem a descrição | TH-47 | 02/12/2026 |
| Aprovação da recomendação | Tudo é revalidado na aprovação: aluno, vínculo, exercícios ativos, restrições novas | TH-58 | 03/12/2026 |
| Exclusão de recomendação | Só de rascunho; decididas são históricas (409) | TH-68 | 03/12/2026 |

## Alterações de escopo

| Alteração | Tipo | Justificativa |
| --- | --- | --- |
| Restrições do aluno e motor de recomendação | Incluído | É o componente computacional avançado exigido; usa as restrições para não sugerir exercícios de grupos lesionados. |
| Importação JSON | Incluído | Preparar dados de demonstração e de testes sem SQL direto. |
| Exportação de dados | Adiado | Ver Sprint 7 e o roadmap. |
| Telas de Usuários e Perfis | Adiado | A API existe; as contas são geridas pelas telas de Alunos e Instrutores. |
| Tela de restrições e de atribuição manual de treino | Adiado | A API existe; a interface priorizou o fluxo de recomendação. |
| Protótipo em Figma | Não feito | A interface foi prototipada direto no código (Sprint 2). |
| Repaginação visual | Incluído | TH-66, integrada à `main` em 04/12/2026 (PR #47): identidade da TH-21 sobre design tokens, Dashboard novo e menu por perfil. |

Justificativas confirmadas pela equipe em 04/12/2026.

## Repositório

<https://github.com/Alessandro-Mathews/trainingHub>

## Dificuldades e próximos passos

- **Concentração das entregas** entre 26/11 e 03/12, que exigiu revisões e testes em
  ritmo alto.
- **Build local bloqueado** no fim do período (incidente do vcpkg, Sprint 12).
- **Próximos passos:** testes completos (Sprint 9), documentação (Sprints 10 e 11) e a
  versão final (Sprint 12).
