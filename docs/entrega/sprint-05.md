# Sprint 05 — Segundo Módulo Funcionando

**Prazo da Sprint: 03/10/2026.** No prazo, a `main` tinha só a estrutura inicial
(30/09) e o fluxo de Git (TH-23, 01/10). O segundo módulo, **Comercial (Planos e
Matrículas)**, foi entregue entre 26/11 e 29/11/2026, **depois do prazo**.

| Item do enunciado | Onde está atendido | Concluído em |
| --- | --- | --- |
| Descrição do segundo módulo | Seção abaixo; `docs/TH-36-planos.md` a `docs/TH-41-interface-aluno.md` | 26/11 a 29/11/2026 |
| Evidências das funcionalidades | Telas Planos, Matrículas e Minhas matrículas (TH-39, TH-40, TH-41) | 28/11 e 29/11/2026 |
| Integração com o banco | Migrations 006 a 008 | 26/11 e 28/11/2026 |
| Regras de negócio | TH-36, TH-37, TH-38 | 26/11 e 28/11/2026 |
| Testes e resultados | TH-42 e suítes do módulo | 29/11/2026 |
| Bugs e correções | Seção abaixo | 28/11 e 02/12/2026 |
| Link do repositório | <https://github.com/Alessandro-Mathews/trainingHub> | — |

## O módulo: Planos e Matrículas

| Funcionalidade | API | Tela | TH |
| --- | --- | --- | --- |
| Cadastrar, editar, desativar e reativar planos | `/api/planos` | Planos | TH-36, TH-39 |
| Ver quantos alunos ativos cada plano tem | `GET /api/matriculas` (contagem na tela) | Planos | TH-67 |
| Matricular um aluno num plano | `POST /api/matriculas` | Matrículas → Nova matrícula | TH-37, TH-40 |
| Consultar matrículas e situação | `GET /api/matriculas`, `GET /api/alunos/{id}/matriculas` | Matrículas | TH-37, TH-38 |
| Cancelar matrícula | `PUT /api/matriculas/{id}/cancelamento` | Matrículas → Cancelar matrícula | TH-38, TH-40 |
| O aluno consulta as próprias matrículas | `GET /api/me/matriculas` | Minhas matrículas | TH-41 |
| Testes de integração do módulo | — | — | TH-42 |

A gestão é de ADMIN e GESTOR; o ALUNO só consulta as próprias matrículas.

## Evidências das funcionalidades

![Lista de planos com alunos ativos](../img/sprint05-planos.png)

![Nova matrícula](../img/sprint05-matricula-nova.png)

![Matrícula cancelada na lista](../img/sprint05-matricula-cancelada.png)

![Minhas matrículas, na visão do aluno](../img/sprint05-minhas-matriculas.png)

## Integração com o banco de dados

| Tabela | Migration | Destaques |
| --- | --- | --- |
| `plano` | 006 (26/11/2026) | `valor_centavos >= 0`, `duracao_dias > 0`, `UNIQUE(academia_id, nome)` |
| `matricula` | 007 (26/11/2026) | FKs para aluno e plano; cópia do plano contratado; datas de início e fim |
| `matricula.cancelado_em` | 008 (28/11/2026) | Data do cancelamento, dentro da vigência |

O valor é guardado em centavos (inteiro), sem arredondamento de ponto flutuante. As
datas usam o relógio do SQLite, em UTC.

## Regras de negócio

| Regra | Onde |
| --- | --- |
| O nome do plano é único na academia | TH-36; 409 |
| Plano não é apagado: é desativado; plano inativo não aceita novas matrículas | TH-36, TH-37 |
| A matrícula guarda uma **cópia** do nome, do valor e da duração do plano. Mudar o plano depois não muda contratos antigos | TH-37 |
| A matrícula começa na hora da criação e termina após a duração contratada | TH-37 |
| Só alunos com conta ativa podem ser matriculados | TH-37 |
| A situação é **calculada**, nunca gravada: ATIVA (na vigência), INATIVA (fora dela), CANCELADA (com `cancelado_em`) | TH-38 |
| Só matrícula ativa pode ser cancelada; o cancelamento não se desfaz | TH-38; 409 |
| O aluno vê só as próprias matrículas | TH-41 |

## Testes e resultados

| Teste | Tipo | Resultado registrado |
| --- | --- | --- |
| `plano_integration.py` | HTTP | 412 verificações aprovadas (TH-42) |
| `matricula_integration.py` | HTTP | 348 verificações aprovadas (TH-42) |
| `matricula_ciclo_vida` | CTest | 8 casos do classificador de situação + 7 guardas de criação aprovados |
| `minhas_matriculas_integration.py` | HTTP | Aprovada (TH-41) |
| `planos_interface.py`, `matriculas_interface.py`, `minhas_matriculas_interface.py` | Interface | Aprovadas (TH-39 a TH-41) |
| Regressão completa | CTest + Python | 4/4 CTest e 18/18 suítes Python aprovadas na TH-42 |

Os testes cobrem:

- os fluxos principais;
- as validações (valor negativo, duração zero, nome repetido);
- o isolamento entre academias;
- as permissões por perfil;
- as mudanças entre a leitura e a escrita: plano desativado ou aluno inativado no meio
  da operação.

![Execução da suíte de matrículas](../img/sprint05-teste-matriculas.png)

## Bugs identificados e correções

| Data | Problema | Correção | Fonte |
| --- | --- | --- | --- |
| 28/11/2026 | A suíte de interface de planos dependia do banco de desenvolvimento para rodar. | A suíte passou a criar o próprio banco temporário. | commit "TH-39 test: corrigir execução sem banco de desenvolvimento" |
| 02/12/2026 | Teste instável de `data_inicio`: o relógio do Python podia virar o segundo antes do relógio do SQLite. | Os limites passaram a vir de `SELECT CURRENT_TIMESTAMP` no SQLite. | PR #34 |

## Repositório

<https://github.com/Alessandro-Mathews/trainingHub>

## Dificuldades e próximos passos

- **Datas e fuso:** toda data vem do relógio do SQLite, em UTC, para evitar diferenças
  entre o servidor e os testes. As telas avisam que as datas estão em UTC.
- **Concorrência:** a matrícula precisa revalidar aluno e plano na própria escrita, para
  não aceitar um plano desativado entre a leitura e a gravação.
- **Próximo passo, na época:** o terceiro módulo, com exercícios e treinos (Sprint 6).
