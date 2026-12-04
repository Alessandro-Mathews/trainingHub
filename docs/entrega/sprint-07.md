# Sprint 07 — Sistema Quase Completo

**Prazo da Sprint: 24/10/2026.** No prazo, a `main` tinha a estrutura inicial, perfis
e autenticação (TH-24, 20/10). Os recursos de consulta desta Sprint entraram entre
28/10 e 03/12/2026. **Parte deles foi atendida de forma parcial**, como registrado em
cada item.

| Item do enunciado | Situação | Onde está | Concluído em |
| --- | --- | --- | --- |
| Dashboard | Atendido | Dashboard da TH-66, com contadores e Panorama (o da TH-21 só mostrava academias e saúde) | 04/12/2026 |
| Relatórios | Parcial: listagens consolidadas, sem relatório próprio | Planos, Matrículas, Recomendações | 28/11 a 03/12/2026 |
| Pesquisas | Atendido nas telas de catálogo | Exercícios, Treinos | 02/12 e 03/12/2026 |
| Filtros | Atendido | Exercícios, Treinos, Recomendações | 02/12 e 03/12/2026 |
| Exportação | Não implementada (justificada) | — | — |
| Logs ou histórico | Parcial | Matrículas, restrições, recomendações | 26/11 a 03/12/2026 |
| Integração com os módulos anteriores | Atendido | Seção abaixo | — |
| Link do repositório | — | <https://github.com/Alessandro-Mathews/trainingHub> | — |

## Dashboard

O primeiro Dashboard veio da Base Web (TH-21, 28/10/2026) e mostrava só o total de
academias e o estado do servidor e do banco. O Dashboard atual é da repaginação
visual (TH-66, 04/12/2026), **depois do prazo**. Todos os dados são reais, lidos das
rotas existentes:

| Indicador | Fonte | Perfis |
| --- | --- | --- |
| Alunos | `GET /api/alunos` (para o INSTRUTOR, `GET /api/me/alunos`) | ADMIN, GESTOR, INSTRUTOR |
| Exercícios e treinos | `GET /api/exercicios`, `GET /api/treinos` | ADMIN, GESTOR, INSTRUTOR |
| Recomendações em rascunho | `GET /api/recomendacoes?status=RASCUNHO` | ADMIN, GESTOR, INSTRUTOR |
| Academias | `GET /api/academias` | ADMIN |
| Panorama: recomendações por situação | `GET /api/recomendacoes` | ADMIN, GESTOR, INSTRUTOR |
| Panorama: alunos ativos por plano | `GET /api/planos` + `GET /api/matriculas` | ADMIN, GESTOR |
| Saúde do sistema | `GET /api/health`, `GET /api/health/database` | todos do painel |

Os gráficos do Panorama são barras em SVG, com um texto alternativo que lista todos os
valores. O teste é `tests/dashboard_interface.py`.

![Dashboard da versão atual](../img/sprint07-dashboard.png)

## Relatórios

Não há módulo de relatórios com períodos ou gráficos. As listagens fazem o papel de
consulta consolidada:

| Listagem | Informação consolidada | TH |
| --- | --- | --- |
| Planos | Número de **alunos com matrícula ativa** em cada plano | TH-67 |
| Matrículas | Situação calculada (ATIVA, INATIVA, CANCELADA), valor e vigência de cada contrato | TH-38, TH-40 |
| Recomendações | Status, pontuação, autor e data de cada recomendação; quem aprovou ou rejeitou e o motivo | TH-59, TH-67 |
| Minhas matrículas | Histórico de contratos do próprio aluno | TH-41 |

![Planos com alunos ativos](../img/sprint07-planos-alunos-ativos.png)

## Pesquisas e filtros

| Tela | Pesquisa | Filtros | TH |
| --- | --- | --- | --- |
| Exercícios | Por nome | Grupo muscular; status (ativos, inativos); "Limpar filtros" | TH-48 |
| Treinos | Por nome | Status | TH-49 |
| Recomendações | — | Status (Rascunho, Aprovada, Rejeitada, Todos); abre em Rascunho | TH-59, TH-67 |

Na API, `GET /api/recomendacoes?status=...` filtra no servidor. Nas demais telas, a
pesquisa e os filtros rodam no navegador sobre a lista da academia.

![Exercícios filtrados por grupo muscular](../img/sprint07-filtro-exercicios.png)

![Recomendações filtradas por status](../img/sprint07-filtro-recomendacoes.png)

## Exportação de dados

**Não implementada.** O sistema não exporta dados (CSV, PDF ou planilha). Só existe o
caminho inverso: a importação de dados de demonstração por JSON
(`tools/importar_dados.py`, TH-64, 03/12/2026).

Justificativa: o tempo foi priorizado para o motor de recomendação e para os testes, e
a exportação não era essencial para o fluxo da academia nesta versão. A exportação está no
[roadmap](../limitacoes-e-roadmap.md#fase-2--base-saas).

## Logs e histórico de operações: atendimento parcial

Não há log de auditoria geral (quem alterou o quê, em todas as entidades). O que existe:

| Recurso | O que registra | TH | Concluído em |
| --- | --- | --- | --- |
| Matrícula | Snapshot do plano contratado (nome, valor, duração) e `cancelado_em` | TH-37, TH-38 | 26 e 28/11/2026 |
| Restrição do aluno | `criado_por_usuario_id`, `atualizado_por_usuario_id`, `criado_em`, `atualizado_em` | TH-47 | 02/12/2026 |
| Recomendação | Quem gerou e quando; quem aprovou ou rejeitou, quando e o motivo | TH-58 | 03/12/2026 |
| Entidades principais | `criado_em` (em `aluno_treino`, `atribuido_em`; `recomendacao_item` não tem data) | migrations 001–014 | — |

Lacunas:

- alterações de usuário, plano, exercício e treino não guardam autor nem versão anterior;
- a atribuição de treino guarda só o treino atual e `atribuido_em`, sem histórico de trocas;
- não há log de acesso (logins).

O log de auditoria está no roadmap; ver
[limitações e roadmap](../limitacoes-e-roadmap.md#fase-2--base-saas).

![Recomendação com autoria e motivo da rejeição](../img/sprint07-historico-recomendacao.png)

## Integração com os módulos anteriores

- A contagem de alunos ativos em Planos usa as matrículas (Sprint 5).
- As recomendações usam o vínculo aluno-instrutor (Sprint 4), o catálogo de exercícios
  (Sprint 6) e as restrições do aluno.
- O histórico das recomendações aprovadas aponta para o treino criado e atribuído
  (Sprint 6).

## Repositório

<https://github.com/Alessandro-Mathews/trainingHub>

## Dificuldades e próximos passos

- **Prioridade:** o tempo foi para os módulos de negócio, para o motor de recomendação
  e para os testes. Relatórios por período e exportação
  ficaram para depois.
- **Próximos passos:**
  - exportação CSV/PDF;
  - log de auditoria;
  - histórico de treinos do aluno no servidor.
