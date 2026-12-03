# TH-51, TH-60 e TH-61 — Testes e validação integrada

## Objetivo

Fechar a validação antes do code freeze:

- TH-51: testes do módulo de Treinos;
- TH-60: suíte do mecanismo de Recomendação;
- TH-61: validação integrada.

O escopo foi reduzido: reaproveitar os testes existentes e acrescentar casos só
onde havia lacuna. Não há mudança de código de produção, migrations ou CMake.

Status usados nas tabelas:

- **Coberto**: um teste verifica o critério diretamente.
- **Parcial → coberto**: existia só cobertura indireta, e esta entrega acrescentou casos.
- **Novo**: o critério não tinha teste; esta entrega criou um.

## O que foi acrescentado

| Arquivo | TH | Conteúdo |
|---|---|---|
| `tests/aluno_treino_integration.py` (bloco novo) | TH-51 | A projeção viva em `/api/me/treino` muda **só pelas APIs** das TH-43/44/45, sem `UPDATE` SQL: <br>- criar exercícios e treino, compor, atribuir;<br>- renomear o treino;<br>- mudar a prescrição e a ordem;<br>- inativar um exercício (continua visível com `ativo:false` e não entra em nova associação);<br>- remover um item (204);<br>- inativar o treino (continua legível e pode ser repetido, mas não vira novo alvo);<br>- 404 para outra academia. |
| `tests/recomendacao_cenarios_integration.py` (nova) | TH-60 | Os cenários do motor pela rota de preview (TH-57), conferidos por um **oráculo Python independente**. O oráculo reimplementa as regras publicadas: filtro, partições equilibradas, distribuição, pontuação e seleção. Ele avalia todas as combinações de cada cenário e exige que a API devolva exatamente a melhor: pontuação, critérios, grupos por dia, exercícios e combinações avaliadas. |
| `tests/fluxos_integrados.py` (nova) | TH-61 | O fluxo E2E com servidor real e duas academias. O SQL só faz o bootstrap: migrations, academias e o primeiro ADMIN de cada. |
| `.github/workflows/ci.yml` | TH-60/61 | Registra as duas suítes novas. |

A suíte da TH-60 passou por prova de mutação no oráculo. Três mutantes foram
mortos:

- empate ficando com o último;
- peso de recuperação alterado;
- desempate da ordem dos dias.

## TH-51 — Testes do módulo de Treinos

| Critério | Testes | Status | Resultado |
|---|---|---|---|
| Exercícios | `exercicio_integration.py` (TH-43: CRUD/status, 11 grupos UTF-8, UNIQUE concorrente, FK/CHECK); `exercicios_interface.py` (TH-48) | Coberto | ✅ |
| Treinos | `treino_integration.py` (TH-44: responsável, ownership do Instrutor, nomes duplicados, inativos); `treino_repository_tests.cpp`; `treinos_interface.py` (TH-49) | Coberto | ✅ (C++ só no CI) |
| Treino–Exercício | `treino_exercicio_integration.py` (TH-45: UNIQUEs, lacunas, inativo histórico, DELETE físico); `treino_exercicio_repository_tests.cpp` | Coberto | ✅ (C++ só no CI) |
| Treino–Aluno | `aluno_treino_integration.py` (TH-46: atribuição única, idempotência, vínculo/ownership, concorrência); `aluno_treino_repository_tests.cpp`; `meu_treino_interface.py` (TH-50) | Parcial → coberto | ✅ A projeção viva via APIs foi acrescentada. Antes, só era testada com `UPDATE` SQL. |
| Restrições | `restricao_aluno_integration.py` (TH-47: ciclo de vida, projeção reduzida ao Instrutor, sigilo da descrição); `restricao_aluno_repository_tests.cpp`; efeito no motor em `recomendacao_integration.py` e `recomendacao_cenarios_integration.py` | Coberto | ✅ |
| Autorização | `authorization_tests.cpp` (matriz de todas as operações, inclusive Treinos, Restrições e Recomendações); matrizes por perfil nas suítes de integração HTTP `exercicio_integration.py`, `treino_integration.py`, `treino_exercicio_integration.py`, `aluno_treino_integration.py` e `restricao_aluno_integration.py` | Coberto | ✅ (C++ só no CI) |
| Multi-tenancy | 404 indistinguível nos dois sentidos em todas as suítes acima; bloco novo da TH-51; `fluxos_integrados.py` | Coberto | ✅ |
| Cenários inválidos | JSON estrito: chaves duplicadas, content-type, campos e query extras, IDs inválidos ou acima de int64, 500 controlado sem vazar SQL. Presente nas suítes de integração HTTP `exercicio_integration.py`, `treino_integration.py`, `treino_exercicio_integration.py`, `aluno_treino_integration.py` e `restricao_aluno_integration.py` (não nas suítes de interface nem nos testes C++). | Coberto | ✅ |

## TH-60 — Suíte do mecanismo de Recomendação

| Critério | Testes | Status | Resultado |
|---|---|---|---|
| Aluno sem restrições | `recomendacao_cenarios_integration.py`: 1 a 6 dias × 1, 2, 4 e 10 exercícios por dia (24 cenários com oráculo); `recomendacao_integration.py`; `filtro_tests.cpp` | Coberto + novo | ✅ |
| Aluno com restrições | Restrições criadas pela API da TH-47 (dois grupos), 1 a 6 dias, e restrição inativada que deixa de filtrar; `recomendacao_integration.py`; `filtro_tests.cpp` | Coberto + novo | ✅ |
| Diferentes objetivos (grupos-alvo) | Cinco objetivos (empurrar, puxar com grupo vazio, pernas, misto, superior), cada um em todas as quantidades de dias possíveis e em ordem invertida. O resultado é o mesmo e os `parametros` ecoam a ordem informada. | Parcial → coberto | ✅ |
| Diferentes quantidades de dias | 1 a 6 dias, com e sem restrição; antes o HTTP não testava 4 dias | Parcial → coberto | ✅ |
| Exercícios insuficientes | Dia incompleto (3 de 10 vagas); dias desiguais (`equilibrio = -6`); `GRUPOS_INSUFICIENTES` com poucos grupos e com grupo sem exercício ativo; `distribuicao_tests.cpp` | Coberto + novo | ✅ |
| Nenhuma combinação possível | `SEM_EXERCICIOS_COMPATIVEIS` com o alvo todo restrito, e com o grupo que só tem exercício inativo ou de outra academia; `selecao_tests.cpp` | Coberto + novo | ✅ |
| Comparação de scores | O oráculo pontua todas as combinações de cada cenário. Ver os números abaixo. A suíte também compara o mesmo pedido entre um aluno livre e um restrito: o livre tem mais cobertura e maior pontuação. `pontuacao_tests.cpp` traz valores calculados à mão. | Novo (HTTP) | ✅ |
| Seleção da melhor solução | Para cada cenário, a API devolve a combinação de maior total. No empate fica a primeira. Ver os números abaixo. `selecao_tests.cpp` repete a busca exaustiva em C++. A mesma entrada dá o mesmo resultado, e a preview nunca grava. | Coberto + novo | ✅ |

Números da suíte nova: 112 cenários conferidos pelo oráculo em 118 checagens HTTP. Em 64 cenários as combinações têm pontuações diferentes. Em 55 a vencedora não é a primeira enumerada. Em 41 há empate no topo, resolvido pela primeira. Em 5 não há resultado.

## TH-61 — Validação integrada

`tests/fluxos_integrados.py` percorre, pela API, o seguinte fluxo:

1. **Login e cadastro.** Na academia A, o ADMIN cadastra:
   - Gestor, Instrutor e Aluno (`POST /api/usuarios`, depois as especializações);
   - o vínculo do Aluno com o Instrutor, um Plano e uma Matrícula;
   - 12 exercícios (ADMIN e GESTOR);
   - uma restrição.

   Os quatro perfis fazem login.
2. **Instrutor.**
   - Vê o aluno em `/api/me/alunos` e a restrição reduzida, sem a descrição.
   - Monta um treino manual e o atribui.
   - Gera a recomendação, ajusta um item e aprova.
3. **Aluno.**
   - Vê o treino aprovado em `/api/me/treino`: os mesmos itens, com o ajuste.
   - Vê a Matrícula ATIVA em `/api/me/matriculas`.
4. **Academia B.**
   - Recebe o mesmo cadastro (ID acima de 2^53), um treino próprio e um rascunho próprio.
   - Nenhum perfil de B enxerga nada de A: 404 para quem tem a permissão, 403 para quem não tem.
   - As listas de B não têm nenhum ID ou nome de A.
   - Nove escritas de B sobre A dão 404, e A fica inalterado.
   - O inverso também foi testado.
5. **Banco temporário.** `integrity_check`, `foreign_key_check` e contagens por academia.

| Critério | Testes | Status | Resultado |
|---|---|---|---|
| Login | `fluxos_integrados.py` (senha e academia erradas, logout); `auth_integration.py`; `interface_web.py` | Coberto + novo | ✅ |
| Perfis/permissões | `fluxos_integrados.py` (amostra da matriz com sessões reais); `authorization_integration.py`; `alunos_instrutores_authorization_integration.py`; `authorization_tests.cpp` | Coberto + novo | ✅ |
| Academia | `/api/academias` só com a própria academia, ADMIN apenas; `perfil_integration.py`; `interface_web.py` | Coberto | ✅ |
| Usuários | `fluxos_integrados.py` (criação pela API); `usuario_integration.py` (TH-19/63) | Coberto | ✅ |
| Alunos | `fluxos_integrados.py`; `aluno_integration.py`; `alunos_interface.py` | Coberto | ✅ |
| Instrutores | `fluxos_integrados.py`; `instrutor_integration.py`; `aluno_instrutor_integration.py`; `instrutores_interface.py`; `aluno_instrutor_interface.py` | Coberto | ✅ |
| Planos | `fluxos_integrados.py`; `plano_integration.py`; `planos_interface.py` | Coberto | ✅ |
| Matrículas | `fluxos_integrados.py` (snapshot, `/api/me/matriculas`); `matricula_integration.py`; `minhas_matriculas_integration.py`; `matricula_ciclo_vida_tests.cpp`; interfaces TH-40/41 | Coberto | ✅ |
| Exercícios | Ver TH-51 | Coberto | ✅ |
| Treinos | Ver TH-51 | Coberto | ✅ |
| Recomendações | `fluxos_integrados.py`; `recomendacao_integration.py`; `recomendacao_cenarios_integration.py`; `recomendacao_aprovacao_integration.py`; `recomendacoes_interface.py`; motor e repositories em C++ | Coberto | ✅ |
| Isolamento multi-academia | `fluxos_integrados.py` (14 recursos × 4 perfis de B, listas, 9 escritas, sentido inverso); 404 bidirecional nas suítes de módulo | Coberto + novo | ✅ |
| CI verde | GitHub Actions: build, CTest e todas as suítes Python | Pendente | Preencher abaixo |

## Execução local

Ambiente:

- branch `test/TH-51-60-61-validacao`, a partir da `main` (`81ddfe5`, TH-59);
- pacote do CI com a TH-58 em `build/`, igual ao de `C:\Projetos\traininghub-bin-58` (mesmo hash);
- servidores e bancos temporários;
- `data/traininghub.db` não foi aberto nem alterado.

Todas as suítes Python do CI, agora 31, passaram localmente, com 0 falhas.

| Suíte | Resultado |
|---|---|
| `aluno_treino_integration.py` (com o bloco da TH-51) | 318 checagens HTTP |
| `recomendacao_cenarios_integration.py` (nova) | 118 checagens HTTP, 112 cenários |
| `fluxos_integrados.py` (nova) | 192 checagens HTTP |
| `treino_integration.py` | 611 |
| `treino_exercicio_integration.py` | 625 |
| `restricao_aluno_integration.py` | 673 |
| `recomendacao_integration.py` | 88 |
| `recomendacao_aprovacao_integration.py` | 168 |
| Demais 23 suítes (interfaces, usuários, auth, alunos, instrutores, planos, matrículas, exercícios) | passaram |

A revisão independente fez uma rodada, restrita a BLOCKER e IMPORTANT, e achou
0 BLOCKER e 1 IMPORTANT. O IMPORTANT era este documento atribuir os casos de
JSON inválido e as matrizes por perfil a todas as suítes, inclusive às de
interface. O texto foi corrigido para apontar só as suítes de integração HTTP.
A revisão confirmou contra o C++ que o oráculo é fiel ao motor. Também confirmou
que um motor que ficasse com o último empate seria reprovado em 19 cenários.

## O que só o CI valida

- Build da aplicação e dos testes C++. O build local está bloqueado; nenhum arquivo C++ foi alterado.
- CTest, 11 testes:
  - `authorization`, `security`, `sqlite_foreign_keys`, `matricula_ciclo_vida`;
  - `treino_repository`, `treino_exercicio_repository`, `aluno_treino_repository`, `restricao_aluno_repository`;
  - `motor_recomendacao`;
  - `recomendacao_repository`, `recomendacao_aprovacao_repository`.
- As suítes Python contra o binário compilado da própria branch. Localmente, rodaram contra o pacote da TH-58; a TH-59 só mudou o frontend.

## Resultado do CI

- Link da execução: ______________________________
- Resultado (build / CTest / Python): ______________________________
- Data: ______________________________

## Limites conhecidos

- O oráculo da TH-60 foi escrito a partir das regras publicadas (TH-52 a TH-57).
  Ele confirma que a implementação segue essas regras. Ele não julga se os pesos
  são bons do ponto de vista de treino.
- A amostra de permissões da TH-61 não repete a matriz completa. A matriz
  completa está em `authorization_tests.cpp` e nas suítes de cada módulo.
- A suíte E2E roda o fluxo uma vez, em sequência. Concorrência está nas suítes
  de módulo (TH-43/45/46/58).
- Não há teste de navegador real no CI. As interfaces são testadas com o DOM
  simulado. A conferência visual foi manual, nas THs de interface.
