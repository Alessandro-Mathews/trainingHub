# TH-58 — Fluxo de aprovação da recomendação pelo Instrutor

## Objetivo e arquitetura

A recomendação automática (TH-52 a TH-57) não substitui direto o treino do
Aluno. Agora ela pode ser salva como **rascunho**. O Instrutor consulta, ajusta,
aprova ou rejeita esse rascunho. Só uma recomendação **aprovada** vira treino
efetivo: a aprovação cria o treino, copia a composição e atribui o treino ao
Aluno, tudo em uma transação.

Critérios de aceite:

| Critério | Onde |
|---|---|
| Gerar recomendação como rascunho | `POST /api/alunos/{alunoId}/recomendacoes` |
| Instrutor consulta a recomendação | `GET /api/recomendacoes`, `GET /api/alunos/{alunoId}/recomendacoes`, `GET /api/recomendacoes/{id}` |
| Permitir aprovação | `POST /api/recomendacoes/{id}/aprovar` |
| Permitir rejeição | `POST /api/recomendacoes/{id}/rejeitar` |
| Ajustes antes da aprovação | `PUT` e `DELETE /api/recomendacoes/{id}/itens/{itemId}`, só em RASCUNHO |
| Só a aprovada vira treino efetivo | A aprovação é o único caminho que grava `treino`, `treino_exercicio` e `aluno_treino` |

A integração segue o padrão do projeto:
AuthenticationFilter → `RecomendacaoController` → `RecomendacaoService` →
`RecomendacaoRepository` → SQLite. O Service chama o motor; o Repository roda o
motor dentro da transação de gravação, pelo callback `Calcular`.

A mesma entrega acrescenta duas coisas que a TH-59 (tela) usa:

- `GET /api/me/alunos`: os Alunos vinculados ao Instrutor da sessão;
- o campo `instrutorId` em `GET /api/auth/me` (contrato em `docs/TH-25-autorizacao-perfil.md`).

## Migration 014

`migrations/014_recomendacao.sql` cria duas tabelas. Como `aluno_treino` e
`restricao_aluno`, `recomendacao` não tem `academia_id`: o tenant vem de
`aluno → usuario.academia_id` e é repetido em todo SQL.

**`recomendacao`**

| Coluna | Regra |
|---|---|
| `id` | INTEGER PK AUTOINCREMENT |
| `aluno_id` | FK `aluno` RESTRICT |
| `status` | `RASCUNHO`, `APROVADA` ou `REJEITADA`; padrão `RASCUNHO` |
| `dias_por_semana`, `exercicios_por_dia` | parâmetros usados; inteiros 1–6 e 1–10 |
| `grupos_alvo` | grupos usados, separados por vírgula, na ordem informada (os nomes canônicos não têm vírgula) |
| `pontuacao`, `combinacoes_avaliadas` | resultado do motor **na geração**; não são recalculados depois de ajustes |
| `criado_por_usuario_id`, `criado_em` | quem gerou e quando |
| `decidido_por_usuario_id`, `decidido_em` | quem aprovou ou rejeitou e quando |
| `motivo_rejeicao` | opcional; mesmo CHECK de texto da TH-47 (sem NUL, 1–1000 caracteres, não vazio) |
| `treino_id` | UNIQUE, FK `treino` RESTRICT; preenchido só na aprovação |

Um CHECK amarra o estado aos campos:

- RASCUNHO: decisão, motivo e `treino_id` nulos;
- APROVADA: decisão e `treino_id` preenchidos, motivo nulo;
- REJEITADA: decisão preenchida, `treino_id` nulo.

**`recomendacao_item`**

| Coluna | Regra |
|---|---|
| `recomendacao_id`, `exercicio_id` | FKs RESTRICT |
| `series`, `repeticoes`, `descanso_segundos` | mesmos CHECKs da `treino_exercicio` (TH-45) |
| `ordem` | `dia × 100 + posição` (TH-52): dia de 1 a 6, posição de 1 a 99, ou seja 101–699 sem múltiplos de 100 |

`UNIQUE(recomendacao_id, ordem)` e `UNIQUE(recomendacao_id, exercicio_id)`
repetem as UNIQUEs da TH-45. Assim, copiar os itens para `treino_exercicio`
nunca viola UNIQUE.

Os itens não guardam snapshot de nome ou grupo. A leitura usa o exercício
atual, como a referência viva da TH-46. Um exercício inativado depois do
rascunho aparece com `"ativo": false` e bloqueia a aprovação.

Recomendações decididas (APROVADA ou REJEITADA) não têm DELETE: são histórico, e
a rejeição faz o papel de desativação. Só um **RASCUNHO** pode ser excluído
fisicamente, com os seus itens (TH-68, abaixo). Um rascunho ainda não gerou
treino nem decisão. Itens de rascunho também são removidos fisicamente, como as
associações da TH-45.

## Rotas

Todas exigem sessão (`AuthenticationFilter`) e respondem com
`Cache-Control: no-store`. IDs são `Json::Int64`; valores acima de 2^53 saem
exatos. Corpos usam JSON estrito, como nas outras THs: content-type exato
`application/json`, ECMA-404, `rejectDupKeys`, `stackLimit`, raiz objeto, sem
campos extras. Nenhuma rota aceita query, exceto `GET /api/recomendacoes`, que
aceita só `status`.

A rota de preview da TH-57, `POST /api/alunos/{alunoId}/recomendacao-treino`,
**continua igual** e não grava nada.

### Representações

**Resumo** (itens das listas):

```json
{
  "id": 12,
  "aluno": { "id": 503, "nome": "Bruna" },
  "status": "RASCUNHO",
  "pontuacao": 168,
  "criado_em": "2026-12-03 14:05:10",
  "decidido_em": null,
  "treino_id": null,
  "total_itens": 8
}
```

**Recomendação completa** (GET de uma, criação, ajuste, rejeição): o resumo
mais os campos abaixo.

```json
{
  "id": 12,
  "aluno": { "id": 503, "nome": "Bruna" },
  "status": "RASCUNHO",
  "pontuacao": 168,
  "criado_em": "2026-12-03 14:05:10",
  "decidido_em": null,
  "treino_id": null,
  "total_itens": 2,
  "parametros": { "dias_por_semana": 2, "exercicios_por_dia": 1, "grupos_alvo": ["Peitoral", "Costas"] },
  "combinacoes_avaliadas": 1,
  "criado_por_usuario_id": 102,
  "decidido_por_usuario_id": null,
  "motivo_rejeicao": null,
  "aviso": "Recomendacao sujeita a revisao do Instrutor. A ausencia de restricoes cadastradas nao significa que os exercicios sejam seguros para o Aluno.",
  "itens": [
    { "id": 40, "dia": 1, "posicao": 1, "ordem": 101, "exercicio_id": 1001, "nome": "Supino",
      "grupo_muscular": "Peitoral", "ativo": true, "series": 3, "repeticoes": 12, "descanso_segundos": 60 },
    { "id": 41, "dia": 2, "posicao": 1, "ordem": 201, "exercicio_id": 1011, "nome": "Remada",
      "grupo_muscular": "Costas", "ativo": true, "series": 3, "repeticoes": 12, "descanso_segundos": 60 }
  ]
}
```

Regras da representação completa:

- `itens` é uma lista plana em ordem crescente de `ordem`. Para agrupar por dia,
  a tela usa `dia`; dentro do dia, `posicao`.
- `dia = ordem / 100` e `posicao = ordem % 100`.
- `nome`, `grupo_muscular` e `ativo` vêm do exercício atual.
- `descanso_segundos` pode ser `null`.
- `criado_em` e `decidido_em` são texto `AAAA-MM-DD HH:MM:SS` em UTC (`CURRENT_TIMESTAMP` do SQLite).

### `POST /api/alunos/{alunoId}/recomendacoes` — gerar e salvar rascunho

Body igual ao da preview:
`{ "dias_por_semana": 1–6, "exercicios_por_dia": 1–10, "grupos_alvo": [...] opcional }`.

Em uma transação `BEGIN IMMEDIATE`:

1. lê os dados do motor no mesmo statement da TH-57;
2. roda o motor;
3. grava o cabeçalho e os itens.

| HTTP | Corpo |
|---|---|
| 201 | Recomendação completa, `status: "RASCUNHO"` |
| 200 | Motor sem resultado: o mesmo corpo da preview, com `recomendacao: null` e `motivo` (`SEM_EXERCICIOS_COMPATIVEIS` ou `GRUPOS_INSUFICIENTES`). Nada é gravado. |
| 400 | Body, path ou query inválidos; Aluno inelegível |
| 404 | Aluno inexistente, de outra academia ou sem vínculo com o Instrutor |

### `GET /api/recomendacoes[?status=RASCUNHO|APROVADA|REJEITADA]` — lista da tela

- ADMIN e GESTOR veem as recomendações da própria academia.
- O INSTRUTOR vê só as de Alunos com vínculo atual com ele.
- Resposta: array de resumos, do mais novo (`id` maior) para o mais antigo.
- `status` é opcional e aparece no máximo uma vez, com valor exato. Valor
  inválido, parâmetro desconhecido, `status` repetido ou body → 400.

### `GET /api/alunos/{alunoId}/recomendacoes`

Array de resumos do Aluno, do mais novo para o mais antigo. Um Aluno acessível
sem recomendações retorna `[]`. Aluno inacessível → 404.

### `GET /api/recomendacoes/{id}`

Recomendação completa. Recomendação de outro tenant, de Aluno sem vínculo com o
Instrutor ou inexistente → 404.

### `PUT /api/recomendacoes/{id}/itens/{itemId}` — ajustar item

Substitui o item inteiro:

```json
{ "exercicio_id": 1021, "series": 4, "repeticoes": 10, "descanso_segundos": 90, "ordem": 103 }
```

`descanso_segundos` é opcional (ausente ou `null` = sem descanso). Com isso a
rota cobre trocar o exercício, mudar a ordem (dia e posição) e mudar a
prescrição. Responde 200 com a recomendação completa.

| HTTP | Condição |
|---|---|
| 400 | Campos inválidos; `ordem` fora de 101–699 ou múltiplo de 100; dia maior que `dias_por_semana`; exercício inativo; exercício de grupo com restrição ativa do Aluno |
| 404 | Recomendação ou item inexistente ou inacessível; exercício inexistente ou de outra academia |
| 409 | Recomendação já decidida; exercício ou ordem já usados em outro item (sem swap automático, como na TH-45); condição perdida na escrita |

### `DELETE /api/recomendacoes/{id}/itens/{itemId}` — remover item

204 sem corpo. Mesmos 404/409 do PUT. Sem query nem body.

### `POST /api/recomendacoes/{id}/aprovar`

Body: `{}` ou `{ "nome": "Treino de dezembro" }`. O `nome` segue a regra da
TH-44: texto com ao menos um caractere não branco. Sem nome, o treino se chama
`Recomendação #<id> — <DD/MM/AAAA>`, com a data UTC do servidor.

Em uma transação `BEGIN IMMEDIATE`:

1. **Guarda**, em um statement. Confere:
   - tenant e vínculo do Instrutor;
   - status RASCUNHO;
   - Aluno elegível;
   - ao menos um item;
   - nenhum exercício inativo ou fora do tenant;
   - nenhum exercício de grupo com restrição ativa do Aluno.
2. Cria o treino na academia da sessão. O responsável é:
   - o próprio Instrutor, quando é ele que aprova;
   - para ADMIN ou GESTOR, o Instrutor vinculado ao Aluno, se houver e for elegível; senão `NULL`.
3. Copia os itens para `treino_exercicio`, com as mesmas `ordem` (convenção de dias).
4. Atribui o treino ao Aluno como na TH-46: UPSERT em `aluno_treino`. A
   associação mantém o `id` e `atribuido_em` é atualizado, substituindo o treino atual.
5. Marca APROVADA com `WHERE status='RASCUNHO'`. Se nenhuma linha mudar: rollback e 409.
6. Relê a recomendação dentro da transação. A resposta só sai **depois do COMMIT**.

Resposta 200:

```json
{
  "recomendacao": { "...": "recomendação completa, status APROVADA, treino_id preenchido" },
  "atribuicao": { "id": 7, "aluno_id": 503, "treino_id": 33, "atribuido_em": "2026-12-03 14:20:00" }
}
```

| HTTP | Condição |
|---|---|
| 400 | Body inválido; nome em branco; Aluno inelegível; rascunho sem itens; exercício inativo; restrição ativa no grupo de algum item |
| 404 | Recomendação inexistente, de outro tenant ou de Aluno sem vínculo com o Instrutor |
| 409 | Já aprovada ou rejeitada; condição perdida na escrita |

Falha de guarda ou erro de SQL em qualquer passo faz rollback: nenhum treino
órfão, nenhuma atribuição parcial. Exceção conhecida (veja Limites): falha de
mapeamento na releitura final.

### `POST /api/recomendacoes/{id}/rejeitar`

Body: `{}` ou `{ "motivo": "..." }`, com motivo de 1 a 1000 caracteres não
vazio (`null` equivale a ausente). É um único `UPDATE ... WHERE status='RASCUNHO'`.
Responde 200 com a recomendação completa (`status: "REJEITADA"`). Não cria
treino. Já decidida → 409; inacessível → 404.

### `DELETE /api/recomendacoes/{id}` — excluir rascunho (TH-68)

Exclui fisicamente um RASCUNHO e todos os seus itens. Sem body e sem query.
Responde 204 sem corpo.

A FK `recomendacao_item.recomendacao_id` é `ON DELETE RESTRICT` (migration 014,
que não muda). Por isso o Repository apaga os itens antes, na mesma transação
`BEGIN IMMEDIATE`:

1. **Guarda** com o gate de tenant e vínculo. Sem linha → 404. Status diferente
   de RASCUNHO → 409.
2. `DELETE FROM recomendacao_item`, condicionado a `status='RASCUNHO'`, tenant e
   vínculo no próprio statement.
3. `DELETE FROM recomendacao ... WHERE status='RASCUNHO' AND <tenant e vínculo>
   RETURNING id`. Se nenhuma linha sair: rollback e 409.
4. A resposta só sai depois do COMMIT.

| HTTP | Condição |
|---|---|
| 204 | Rascunho e itens excluídos |
| 400 | Query, body ou id inválido |
| 401 | Sem sessão |
| 403 | ALUNO, perfil desconhecido, Instrutor sem cadastro ou inelegível |
| 404 | Inexistente, de outra academia ou de Aluno sem vínculo com o Instrutor |
| 409 | APROVADA ou REJEITADA (histórico; a aprovada gerou treino); condição perdida na escrita |

Nada fora de `recomendacao` e `recomendacao_item` muda: treinos, composição e
atribuições ficam intactos.

**Corrida com aprovar ou rejeitar:** com `connection_number: 1`, as transações se
serializam e um dos lados vence.

- A exclusão vence: a aprovação não encontra a recomendação → 404.
- A aprovação vence: a exclusão encontra APROVADA → 409.
- Com a rejeição (um único `UPDATE` condicionado), quem perde recebe 404 ou 409
  pela mesma lógica.

### `GET /api/me/alunos` — Alunos do Instrutor da sessão

Somente INSTRUTOR elegível. Lista os Alunos com vínculo **atual** com ele, em
ordem de nome e depois de id. Tenant, vínculo e elegibilidade do Instrutor são
repetidos no SQL.

```json
[ { "id": 508, "nome": "Ana", "elegivel": true }, { "id": 503, "nome": "Bruna", "elegivel": true } ]
```

- `elegivel` diz se o Aluno pode receber novo rascunho ou aprovação (Usuário,
  Perfil Aluno e academia ativos). A tela pode usar isso para desabilitar ações.
- **Não há e-mail.** `UsuariosRead` é só ADMIN/GESTOR, e o Instrutor não lê
  dados de usuário em nenhuma rota atual. Expor e-mail aqui ampliaria esse
  contrato.
- ADMIN, GESTOR e ALUNO → 403; eles têm `GET /api/alunos` (ADMIN/GESTOR) e as
  rotas `/api/me/*` próprias.
- Perfil Instrutor sem cadastro ou inelegível → 403.
- Query ou body → 400.

## Autorização

Três Operations novas no fim do enum. A matriz de `tests/authorization_tests.cpp`
passa de 5×29 para **5×32**, com os `static_assert` de tamanho e de ordem.

| Operation | ADMIN | GESTOR | INSTRUTOR | ALUNO | UNKNOWN |
|---|---|---|---|---|---|
| `RecomendacoesRead` | sim | sim | sim (só Alunos vinculados) | não | não |
| `RecomendacoesManage` | sim | sim | sim (só Alunos vinculados) | não | não |
| `AlunosVinculadosSelfRead` | não | não | sim | não | não |

`RecomendacoesManage` cobre salvar, ajustar, remover item, aprovar, rejeitar e
excluir rascunho (TH-68). A TH-68 não cria Operation nova; a matriz continua 5×32.
O Controller checa a Operation; o Service repete a checagem. O Instrutor é
resolvido por `instrutor.usuario_id` e pela academia da sessão
(`TreinoRepository::buscarInstrutorPorUsuario`). Sem cadastro ou inelegível → 403.

O SQL de cada rota repete tenant, vínculo atual e elegibilidade do Instrutor. Uma
mudança depois da resolução vale na hora. Qualquer Instrutor vinculado ao Aluno
atua sobre todas as recomendações dele, inclusive as criadas por ADMIN/GESTOR ou
por um Instrutor anterior.

Ordem das checagens: 401 → 403 da Operation → 400 do contrato (path, query,
body) → 403 do Instrutor sem cadastro → 404 de acesso → 400/409 de estado.

## Concorrência

- Produção usa `connection_number: 1`. Durante a transação as outras consultas
  esperam na fila do Drogon, e as transações não se sobrepõem.
- `BEGIN IMMEDIATE` pega o lock de escrita no início. Isso evita deadlock de
  upgrade com uma conexão de **outro processo** (testes, ferramentas externas). O
  `busy_timeout` de 5 s (`SqliteConfig.cpp`) cobre a espera.
- A garantia vale para `connection_number: 1`. Com mais conexões no mesmo client,
  o Drogon serializa as escritas por um mutex compartilhado em cada statement
  (`Sqlite3Connection.cc`). Uma escrita de outra conexão do pool durante a
  transação pode esperar o `busy_timeout` e falhar com 500. Por isso a suíte da
  TH-58 roda com uma conexão, como a produção.
- **Duas aprovações:** a segunda espera e encontra APROVADA na guarda → 409.
- **Aprovar e rejeitar juntos:** quem chega primeiro vence; o outro encontra a
  recomendação decidida → 409.
- **Ajuste e aprovação juntos:** o ajuste entra antes (e vai para o treino) ou
  depois (409).
- A resposta da aprovação só sai no callback de COMMIT, e o callback não guarda
  a transação: o commit acontece quando o último `shared_ptr` dela é liberado.
  Erro em qualquer statement faz rollback automático no Drogon.

## Testes

- **`tests/recomendacao_aprovacao_repository_tests.cpp`** (CTest
  `recomendacao_aprovacao_repository`): Repository compilado, SQLite real e motor
  fixo (o teste não depende do motor). Cobre:
  - rascunho gravado com a convenção de dias;
  - motor sem resultado não grava nada;
  - tenant e vínculo;
  - ajustes válidos e todos os inválidos;
  - remoção;
  - aprovação pelo Instrutor (treino, composição ajustada, atribuição, responsável);
  - nada é aceito depois de decidida;
  - rejeição não cria treino;
  - restrição criada depois bloqueia a aprovação sem deixar treino (rollback);
  - exercício inativado depois bloqueia;
  - aprovação administrativa com nome, responsável derivado do vínculo e associação que mantém o id;
  - Instrutor inelegível não vira responsável;
  - duas aprovações simultâneas e aprovar/rejeitar simultâneos (exatamente um vence);
  - rascunho vazio;
  - Aluno inelegível;
  - listas e `listarAlunosDoInstrutor`;
  - TH-68: exclusão de rascunho com itens; tenant, vínculo e identidade do
    Instrutor (404); aprovada e rejeitada não são excluídas; excluir e aprovar
    simultâneos (exatamente um vence).
- **`tests/recomendacao_aprovacao_integration.py`:** servidor real, SQLite
  temporário, `connection_number: 1`. Cobre:
  - fluxo completo pela API;
  - os quatro papéis, mais perfil desconhecido e Instrutor sem cadastro;
  - vínculo e tenant com 404;
  - `/api/me/alunos` e `instrutorId` no `/me`;
  - ajustes (400/404/409);
  - aprovação conferida por `GET /api/alunos/{id}/treino` e `GET /api/me/treino`;
  - rejeição, restrição criada pela API da TH-47 depois do rascunho, 409 de dupla decisão com duas threads;
  - JSON e query estritos;
  - int64 acima de 2^53;
  - a preview continua sem escrita;
  - guard de SHA-256 do banco persistente;
  - TH-68: `DELETE /api/recomendacoes/{id}` com 204 (itens apagados, treinos
    intactos), 409 para aprovada e rejeitada, 404 para outra academia, Instrutor
    não vinculado e id inexistente, 403 para ALUNO, perfil desconhecido e
    Instrutor sem cadastro, 401 sem sessão, 400 para query, body e id inválido,
    e a corrida excluir × aprovar (`[200, 409]` ou `[204, 404]`).
- **Auth:**
  - `tests/auth_integration.py` confere `instrutorId` para os quatro perfis. O
    cadastro de Instrutor existe nos quatro casos, mas só INSTRUTOR o expõe, com
    id 2^53 + 5. Também confere INSTRUTOR sem cadastro (`null`, nunca 403). A
    fixture passa a aplicar a `004_instrutor.sql`.
  - `tests/authorization_integration.py` também aplica a 004, porque chama `/me` como Instrutor.
  - `tests/interface_web.py` atualiza a igualdade exata do `/me`.
- Registro: `tests/CMakeLists.txt` e `.github/workflows/ci.yml`.

## Validação

O build local está bloqueado (veja `docs/TH-52-57-motor-recomendacao.md`).
Nesta máquina foram executados:

- `py_compile` das suítes Python novas e alteradas;
- os 16 statements SQL do `RecomendacaoRepository`, extraídos do `.cpp`,
  preparados contra as migrations 001–014 com SQLite 3.54. Contagem de
  parâmetros conferida com os argumentos ligados;
- uma simulação do fluxo com esses mesmos statements: gate, classificação do
  ajuste, cópia, atribuição, decisão e rejeição.

Build, CTest e as suítes HTTP rodam só no GitHub Actions. Esta seção deve
receber o resultado do CI antes do merge.

TH-68: os 19 statements do `RecomendacaoRepository` (16 + 3 da exclusão) foram
preparados de novo contra as migrations 001–014, com 0 falhas. Uma simulação
do fluxo de exclusão também passou: gate, status, itens antes do cabeçalho,
RESTRICT da FK e `foreign_key_check`.

## Histórico

| TH | Mudança |
|---|---|
| TH-58 | Rascunho, consulta, ajuste, aprovação e rejeição; `GET /api/me/alunos`; `instrutorId` no `/me` |
| TH-68 | `DELETE /api/recomendacoes/{id}`: exclusão física de RASCUNHO e itens, sem migration nova nem Operation nova |

## Limites conhecidos

- A `pontuacao` é a do motor na geração. Ajustes não a recalculam.
- Rascunhos não expiram. Aprovar um rascunho não rejeita os outros do mesmo Aluno.
- Não há rota para acrescentar item ao rascunho; só trocar ou remover.
- O SQL de atribuição da aprovação repete o da TH-46 (UPSERT) dentro da
  transação, em vez de chamar o `AlunoTreinoRepository`.
- A data do nome automático é UTC.
- Se a releitura final da aprovação, dentro da transação, falhar no mapeamento
  (dado fora das CHECKs), a transação comita e a resposta é 500. É improvável,
  porque as CHECKs impedem esse dado. A correção (rollback antes do erro em
  `concluirLeitura`) ficou como MINOR da revisão.
- `GET /api/recomendacoes?status=RASCUNHO&` (com `&` no fim) é aceito.
- Ordem 400 × 403 para Instrutor sem cadastro: body inválido responde 400 antes
  da resolução do cadastro, como na TH-47 e na TH-57. Nenhum dado vaza.

## Fora de escopo

Tela (TH-59), bateria ampliada do motor (TH-60), acrescentar item ao rascunho,
recalcular a pontuação, histórico de treinos, expiração e rejeição automática
de rascunhos, e mudanças no motor.
