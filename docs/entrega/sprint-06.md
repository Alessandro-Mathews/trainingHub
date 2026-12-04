# Sprint 06 — Aprimoramento

**Prazo da Sprint: 17/10/2026.** No prazo, a `main` tinha a estrutura inicial, o fluxo
de Git e o CRUD de perfis (TH-20, 17/10). O terceiro módulo, **Exercícios e Treinos**,
foi entregue entre 29/11 e 03/12/2026, **depois do prazo**.

| Item do enunciado | Onde está atendido | Concluído em |
| --- | --- | --- |
| Correções apontadas na Pré-Banca | A equipe não participou; ver as revisões independentes abaixo | — |
| Terceiro módulo | Exercícios, treinos, composição, atribuição e área de treino do aluno (TH-43 a TH-46, TH-48 a TH-50) | 29/11 a 03/12/2026 |
| Evidências das funcionalidades | Telas Exercícios, Treinos e Meu treino | 02/12 e 03/12/2026 |
| Integração entre os módulos | Seção abaixo; `tests/fluxos_integrados.py` (TH-61) | 03/12/2026 |
| Melhorias na interface | TH-48, TH-49, TH-50, TH-65, TH-66, TH-67 | 02/12 a 04/12/2026 |
| Ajustes de navegação | TH-41, TH-49, TH-50, TH-66, TH-67 | 29/11 a 04/12/2026 |
| Link do repositório | <https://github.com/Alessandro-Mathews/trainingHub> | — |

## Pré-Banca e correções

**A equipe não participou da Pré-Banca prevista nesta Sprint.** As instruções das
Sprints só foram conhecidas pela equipe no fim do período, depois da data da Pré-Banca.

Sem o retorno da banca, as correções vieram de dois mecanismos usados ao longo do
projeto.

**Revisão independente por entrega.** Depois de cada implementação, a mudança era
revisada por um revisor que não tinha participado dela. Os achados eram classificados
em BLOCKER, IMPORTANT e MINOR, e a entrega só seguia com zero BLOCKER e zero IMPORTANT.
Resultados registrados nos documentos das THs:

| TH | Achados | O que foi corrigido | Fonte |
| --- | --- | --- | --- |
| TH-46 | 0 BLOCKER, 0 IMPORTANT, 0 MINOR | — | `docs/PROJECT_CONTEXT.md` |
| TH-47 | 0 BLOCKER, 0 IMPORTANT, 2 MINOR | Teste do 409 no POST acrescentado | `docs/TH-47-restricoes-aluno.md` |
| TH-48 | 0 BLOCKER, 0 IMPORTANT, 3 MINOR | — | `docs/TH-48-interface-exercicios.md` |
| TH-49 | 0 BLOCKER, 1 IMPORTANT | Desfazer na troca de ordem com falha | `docs/TH-49-montagem-treinos.md` |
| TH-50 | 0 BLOCKER, 0 IMPORTANT, 8 MINOR | — | `docs/TH-50-area-treino-aluno.md` |
| TH-51/60/61 | 0 BLOCKER, 1 IMPORTANT | Documento corrigido | `docs/TH-51-60-61-validacao.md` |
| TH-52 a TH-57 | 2 BLOCKER, 0 IMPORTANT, 5 MINOR | Os dois BLOCKER (compilação e asserção errada) | `docs/TH-52-57-motor-recomendacao.md` |
| TH-59 | 0 BLOCKER, 0 IMPORTANT | — | `docs/TH-59-interface-recomendacoes.md` |
| TH-65, TH-67 | 0 BLOCKER, 0 IMPORTANT | MINORs registrados em "Limites conhecidos" | `docs/TH-65-cronometro-descanso.md`, `docs/TH-67-ajustes-experiencia.md` |

**Auditorias e provas adicionais:**

- prova de mutação (TH-47 e TH-60);
- verificação visual com Chrome em 375 px e desktop (TH-65, TH-67), que achou um erro
  que os testes não pegavam;
- ensaio da apresentação, que gerou os ajustes da TH-67.

As revisões das THs anteriores à TH-46 foram registradas no Jira e nos Pull Requests do
GitHub. A partir da TH-46, o resultado da revisão também consta no `docs/TH-*.md`.

## O terceiro módulo: Exercícios e Treinos

| Funcionalidade | API | Tela | TH | Concluído em |
| --- | --- | --- | --- | --- |
| Catálogo de exercícios por grupo muscular, com desativação | `/api/exercicios` | Exercícios | TH-43, TH-48 | 29/11 e 02/12/2026 |
| Treinos da academia, com instrutor responsável | `/api/treinos` | Treinos | TH-44, TH-49 | 30/11 e 03/12/2026 |
| Composição: exercícios do treino com séries, repetições, descanso e ordem | `/api/treinos/{id}/exercicios` | Treinos → Montar | TH-45, TH-49 | 30/11 e 03/12/2026 |
| Atribuição do treino atual ao aluno | `/api/alunos/{id}/treino` | — (API; pela tela, via aprovação de recomendação) | TH-46 | 30/11/2026 |
| Área de treino do aluno | `GET /api/me/treino` | Meu treino | TH-50 | 03/12/2026 |
| Cronômetro de descanso e checklist do dia | — | Meu treino | TH-65, TH-67 | 03/12/2026 |

Regras principais:

- o nome do exercício é único na academia, e o grupo muscular é um dos 11 canônicos;
- o INSTRUTOR cria treinos e altera só os seus;
- o mesmo exercício não se repete no treino, e duas linhas não têm a mesma ordem;
- exercício ou treino inativo não entra em novas associações, mas continua visível
  onde já estava;
- o aluno tem um único treino atual.

## Evidências das funcionalidades

![Catálogo de exercícios com filtros](../img/sprint06-exercicios.png)

![Montagem de treino](../img/sprint06-treino-montar.png)

![Meu treino na visão do aluno](../img/sprint06-meu-treino.png)

## Integração entre os módulos

```mermaid
flowchart LR
  pessoas["Alunos e Instrutores<br/>(Sprint 4)"] -- "vínculo aluno-instrutor" --> treinos
  exercicios["Exercícios"] -- "composição" --> treinos["Treinos"]
  treinos -- "atribuição" --> meu["Meu treino (aluno)"]
  comercial["Planos e Matrículas<br/>(Sprint 5)"] --> minhas["Minhas matrículas (aluno)"]
  pessoas --> comercial
```

- **Pessoas → Treinos:** o instrutor responsável (TH-30) define sobre quais alunos o
  INSTRUTOR pode atuar.
- **Exercícios → Treinos:** a composição referencia o catálogo. Um exercício
  desativado depois aparece como "Exercício desativado no catálogo".
- **Treinos → Aluno:** o treino atribuído aparece em Meu treino, sempre com o estado
  atual do treino e dos exercícios.
- **Prova:** `tests/fluxos_integrados.py` (TH-61, 03/12/2026) percorre o caminho todo,
  com duas academias: cadastro → vínculo → matrícula → treino → recomendação →
  aprovação → visão do aluno.

## Melhorias na interface

| Melhoria | TH |
| --- | --- |
| Catálogo de exercícios com busca, filtros e descrição recolhível | TH-48 |
| Montagem de treino com ↑ Subir / ↓ Descer e exibição por dia | TH-49 |
| Meu treino pensado para o celular, com cartões por exercício | TH-50 |
| Cronômetro de descanso com aviso por vibração e som | TH-65 |
| Checklist do dia, links "Ver execução", coluna "Alunos ativos" nos planos e página de apresentação | TH-67 |
| Repaginação visual: design tokens, Dashboard novo, coluna Instrutor em Alunos, séries e progresso por dia em Meu treino, −30 s / +30 s no cronômetro, botão "▶ Vídeo" | TH-66 |
| Mensagens com `aria-live` e foco controlado depois de cada ação, para teclado e leitor de tela | todas as telas |

![Página de apresentação](../img/sprint06-inicio.png)

## Ajustes de navegação

- **Área do aluno separada (TH-41, TH-50):**
  - o ALUNO vê só "Minhas matrículas" e "Meu treino";
  - um endereço administrativo aberto por ele volta à área do aluno.
- **Telas com detalhe (TH-49, TH-59):** "← Voltar aos treinos" e "← Voltar às
  recomendações".
- **Menu no celular:** abre como gaveta e fecha sozinho ao escolher a tela.
- **Página de apresentação (TH-67):** `/inicio.html`, com link a partir do login.
- **Menu por perfil (TH-66, 04/12/2026):** cada perfil vê só as telas que pode usar. Antes
  dela, o INSTRUTOR via itens que respondiam "Sem permissão" (TH-49, "Limites
  conhecidos").

## Repositório

<https://github.com/Alessandro-Mathews/trainingHub>

## Dificuldades e próximos passos

- **Sem Pré-Banca:** a equipe não teve o retorno externo previsto. As revisões
  independentes por entrega fizeram esse papel.
- **Concentração no fim:** o módulo entrou entre 29/11 e 03/12, junto com o motor de
  recomendação.
- **Próximos passos:** restrições do aluno e o motor de recomendação (componente
  avançado), descritos nas Sprints 8 e 12.
