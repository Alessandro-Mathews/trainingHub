# TH-45 — Exercícios do Treino

## Escopo e arquitetura

O módulo permite adicionar, consultar, alterar e remover exercícios da composição
de um Treino, com séries, repetições exatas, descanso opcional e ordem de execução.
Segue o fluxo existente de AuthenticationFilter, AuthorizationService,
ValidatedAuthContext, Controller, Service, Repository e SQLite. A entidade
TreinoExercicio é uma struct header-only. O módulo não altera os contratos de
Treino ou do catálogo de Exercícios.

O Controller autoriza a operação antes de interpretar o contrato HTTP. O Service
repete a autorização, resolve a especialização do instrutor autenticado, verifica
ownership e classifica referências. O Repository não conhece HTTP ou Role e usa
SQL parametrizado assíncrono, com condições repetidas na escrita efetiva.

## Migration e schema

Aplicar `011_treino_exercicio.sql` após 001–010 no banco de destino explicitamente
escolhido. Não existe executor automático de migrations no startup. Os testes
aplicam migrations somente em bancos temporários; o banco persistente de
desenvolvimento não recebe 011 nesta entrega.

| Campo | SQLite | C++ / regra |
|---|---|---|
| id | INTEGER PRIMARY KEY AUTOINCREMENT | int64, gerado e imutável |
| treino_id | INTEGER NOT NULL | int64, FK Treino |
| exercicio_id | INTEGER NOT NULL | int64, FK Exercício |
| series | INTEGER NOT NULL | int64 > 0 |
| repeticoes | INTEGER NOT NULL | int64 > 0, contagem exata |
| descanso_segundos | INTEGER nullable | optional int64 >= 0 |
| ordem | INTEGER NOT NULL | int64 > 0 |
| criado_em | DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP | string, imutável |

Os CHECKs das quantidades também exigem `typeof(...)='integer'`. Descanso NULL
significa não definido/não aplicável; zero significa sem descanso. Não há máximo
funcional arbitrário: os valores devem ser representáveis em int64.

As FKs de Treino e Exercício usam ON DELETE RESTRICT e ON UPDATE RESTRICT.
As constraints UNIQUE(treino_id,ordem) e UNIQUE(treino_id,exercicio_id) impedem
posições e exercícios repetidos dentro de um mesmo treino. O mesmo exercício e
a mesma posição podem aparecer em treinos diferentes.

O tenant não é armazenado na associação. Toda consulta vincula Treino e Exercício
à Academia autenticada. FKs simples por ID não garantem igualdade de tenant;
essa condição é aplicada nas consultas e escritas do Repository. Referências
externamente inconsistentes não são expostas nem alteradas pela API.

Os índices automáticos das duas constraints já atendem ao prefixo treino_id.
O índice separado `idx_treino_exercicio_exercicio_id` atende à localização de
filhos para verificação da FK de Exercício. EXPLAIN QUERY PLAN confirmou
`SEARCH ... USING COVERING INDEX idx_treino_exercicio_exercicio_id (exercicio_id=?)`.
A consulta de composição por treino, ordenada por ordem/id, utiliza o índice
automático de treino/ordem. Não foi criado índice redundante apenas em treino_id.

A migration é aditiva. O teste compara os registros de todas as entidades
anteriores antes/depois de 011 e verifica foreign_key_check. Em rollback do
executável, preservar tabela e dados; não existe down automático.

## Endpoints e representações

| Método e rota | Operation | Sucesso |
|---|---|---|
| POST /api/treinos/{treinoId}/exercicios | TreinosManage | 201, item completo |
| GET /api/treinos/{treinoId}/exercicios | TreinosRead | 200, array direto |
| PUT /api/treinos/{treinoId}/exercicios/{itemId} | TreinosManage | 200, item completo |
| DELETE /api/treinos/{treinoId}/exercicios/{itemId} | TreinosManage | 204, sem body |

POST e PUT aceitam somente os seguintes campos:

```json
{
  "exercicio_id": 42,
  "series": 3,
  "repeticoes": 12,
  "descanso_segundos": 90,
  "ordem": 1
}
```

Exercício, séries, repetições e ordem são obrigatórios. PUT é completo.
Descanso omitido ou null persiste SQL NULL, inclusive quando havia descanso
preenchido antes do PUT. Zero permanece zero. Não são aceitas faixas ou texto
para repetições.

POST/PUT retornam exatamente oito campos; IDs e timestamp abaixo são ilustrativos:

```json
{
  "id": 100,
  "treino_id": 10,
  "exercicio_id": 42,
  "series": 3,
  "repeticoes": 12,
  "descanso_segundos": 90,
  "ordem": 1,
  "criado_em": "2026-11-30 12:00:00"
}
```

GET retorna um array desses objetos, ordenado por ordem ASC e id ASC.
Treino local válido sem itens retorna 200 com `[]`; treino ausente ou externo
retorna 404. Não há expansão do catálogo nem snapshot de nome/descrição/grupo.
Renomear um exercício não altera a associação.

PUT pode trocar o exercício, mantendo o ID do item e criado_em. Ordem ocupada ou
exercício já associado causa 409. Não há swap ou deslocamento automático.
Posições começam em 1, mas gaps são permitidos. Remover a ordem 2 de 1,2,3 deixa
1,3. DELETE remove fisicamente somente a associação, preservando Treino,
Exercício e todos os demais itens. Repetir DELETE retorna 404.

## Autorização, tenant e ownership

| Papel | Consulta | POST/PUT/DELETE |
|---|---|---|
| ADMIN | Todos os treinos do próprio tenant | Todos os treinos do próprio tenant |
| GESTOR | Todos os treinos do próprio tenant | Todos os treinos do próprio tenant |
| INSTRUTOR elegível | Todos os treinos do próprio tenant | Somente treinos próprios |
| ALUNO / UNKNOWN | 403 | 403 |
| Sem sessão válida | 401 | 401 |

TreinosRead e TreinosManage são reutilizados sem alterar AuthorizationService,
o enum ou a matriz 5×23. Manage não substitui ownership. O instrutor autenticado
é resolvido por usuario_id e tenant; Usuario.id e Instrutor.id não são
intercambiáveis. Especialização ausente/inelegível gera 403 conforme TH-44.

Instrutor recebe 404 ao escrever em treino alheio ou sem responsável. Itens de
outro treino e recursos de outra Academia também retornam 404. O cliente não
escolhe tenant no body ou query. O filtro existente revalida Usuario, Perfil e
Academia; não há infraestrutura de autenticação duplicada.

## Inatividade e referência histórica

Treino inativo continua permitindo consulta e edição da composição por ator
autorizado. POST exige exercício local ativo. PUT que troca a referência também
exige destino local ativo. Exercício inexistente/externo gera 404; exercício
local inativo para nova associação/troca gera 400.

Se um exercício associado for posteriormente inativado, o item permanece
consultável. PUT mantendo o mesmo exercicio_id pode alterar execução e ordem.
DELETE continua permitido, assim como a troca para outro exercício ativo.
Depois da remoção, reassociar o exercício ainda inativo é rejeitado.

Não são copiados dados do catálogo. Não existe snapshot, inativação da associação
ou histórico adicional de remoção.

## Atomicidade e concorrência

INSERT valida tenant de ambos os pais, elegibilidade do destino e ownership do
instrutor no próprio statement. UPDATE repete essas condições, restringindo o ID
do item e treino roteado. A retenção histórica compara o exercício atualmente
persistido no instante efetivo do UPDATE. Uma referência inativa observada numa
pré-leitura não pode ser reatribuída se outra conexão já tiver substituído essa
referência por outro exercício.

DELETE restringe item, treino, tenant de ambos os pais e ownership na remoção
efetiva. Nenhuma escrita ou remoção é global por item ID. A elegibilidade do
instrutor ator também é repetida no SQL de escrita.

Cada mutação efetiva usa um único statement SQLite; o Service pode executar
pré-leituras. Não há reordenação de múltiplas linhas.
UNIQUE é a proteção efetiva de posições/exercícios concorrentes. Escritas válidas
concorrentes não possuem optimistic locking. O módulo não promete revogação
retroativa de operações administrativas após o snapshot de autenticação nem
proíbe desativação do exercício após uma associação válida.

## Contratos HTTP e erros

POST/PUT exigem application/json, aceitando charset=utf-8. O parser ECMA-404
rejeita documentos inválidos, comentários, trailing comma, concatenação e chaves
duplicadas, inclusive equivalentes por escape. Mantém o limite de profundidade
do Drogon. A raiz deve ser objeto, com somente os campos aprovados.

IDs e quantidades JSON precisam ser tokens inteiros representáveis em int64.
Não há coerção de string, booleano, float ou notação científica. Path exige
decimal positivo int64 com parsing completo, rejeitando espaços, sinal positivo,
sufixo e overflow. IDs e quantidades retornam como Json::Int64, sem double.
Clientes JavaScript precisam preservar valores acima de Number.MAX_SAFE_INTEGER.

Qualquer query não vazia é rejeitada para ator autorizado. GET/DELETE rejeitam
body não vazio independentemente de Content-Type. DELETE vazio não exige
Content-Type. Todas as respostas recebem Cache-Control: no-store.

| HTTP | Cenário |
|---|---|
| 400 | Contrato/domínio inválido ou exercício local inativo para nova referência |
| 401 | Sessão inválida/revogada conforme infraestrutura existente |
| 403 | Papel proibido ou instrutor ator inelegível |
| 404 | Recurso ausente/externo, item de outro treino ou ownership negado |
| 409 | UNIQUE/FK esperada ou INSERT/UPDATE condicionado sem resultado após pré-validação |
| 500 | Falha inesperada de banco, CHECK ou conversão |

DELETE condicionado sem resultado retorna 404. Erros de negócio usam `erro`;
autenticação/autorização preservam `message`. Erros não expõem SQL, schema,
constraints, paths internos ou credenciais. Não há conversão genérica de erro
SQLite para conflito.

## Testes, build e CI

`tests/treino_exercicio_integration.py` usa servidor e sessões reais, SQLite,
config/log temporários, porta dinâmica, três conexões e cleanup com terminate,
wait e fallback de kill. O guard em finally compara existência e SHA-256 do
banco persistente. A suíte cobre contratos, roles, ownership, isolamento
bidirecional, histórico inativo, Treino inativo, constraints, migration
incremental, int64, UNIQUE concorrente, ordenação, gaps e remoção isolada.

PUT de descanso omitido começa com valor não nulo. Os testes usam timestamp
antigo conhecido para detectar atualização indevida de criado_em sem falso
positivo no mesmo segundo. Rejeições verificam snapshot de persistência.

`tests/treino_exercicio_repository_tests.cpp` chama o Repository compilado real.
Uma conexão SQLite independente altera ownership/atividade após pré-leituras e
antes da chamada efetiva. Cobre INSERT/UPDATE/DELETE, tenant de ambos os pais,
referência histórica efetiva, conflitos reais, bindings, callbacks, RETURNING,
timestamp imutável, consulta ordenada e int64. SQL copiado não é a prova principal.

CMake registra somente as três novas fontes de produção e o novo teste C++.
O projeto de testes é configurado separadamente. O workflow inclui a suíte
TH-45 após Treino, totalizando 21 suítes Python e seis testes CTest.

Com MSYS2 UCRT64, dependências no PATH e PYTHONUTF8=1, reconfigurar e executar:

```sh
cmake -S . -B build
cmake -S tests -B build/security-tests
cmake --build build --parallel 2
cmake --build build/security-tests --parallel 2
ctest --test-dir build/security-tests --output-on-failure --no-tests=error
python -B tests/treino_exercicio_integration.py
```

## Validação local

A implementação foi validada na branch `feature/TH-45-exercicios-treino`, sobre
`af03dc2`, merge da TH-44. Aplicação e projeto de testes foram reconfigurados e
compilados com MSYS2 UCRT64 e as dependências existentes. CTest passou 6/6.
As 21 suítes Python registradas no workflow passaram com PYTHONUTF8=1.
A nova suíte passou com 605 verificações HTTP; Exercício passou com 514 e
Treino com 611. Esses números descrevem esta execução, não contagens permanentes.

As campanhas de mutation testing ocorreram somente em cópias temporárias externas
ao checkout. Foram detectados 27/27 mutantes, sem sobreviventes ou falhas de
compilação contabilizadas como detecção. Dezenove probes compilaram o Repository
real e comprovaram tenant por operação, ownership por escrita, atividade em
INSERT/troca, retenção histórica, item de outro treino, timestamp, ordenação e
tenant do exercício atual/novo. O baseline do Repository passou antes e após a
restauração da cópia.

Oito probes HTTP/migration detectaram remoção das duas UNIQUEs, dos quatro
CHECKs, renumeração após DELETE e descanso omitido incorretamente preenchido no
PUT. O último probe compilou a aplicação alterada na cópia externa e falhou na
comparação da resposta com NULL após descanso anterior de 90 segundos. O baseline
HTTP externo passou com 605 verificações. O banco persistente ausente nessa cópia
permaneceu ausente no baseline e em todos os probes.

Uma primeira tentativa da suíte de interface sem PYTHONUTF8=1 falhou por encoding
de texto enviado ao Node. A execução com o ambiente UTF-8 já definido pelo CI
passou sem alterar a interface ou seus testes. GitHub Actions remoto não foi
executado.

O banco persistente não foi migrado. Seu SHA-256 calculado antes e depois das
suítes permaneceu:

```text
10C935F52AD5FEADA7F2C25D9257CCBB01CC076D7AFD1306518C98F5970BABA8
```

## Fora de escopo

Esta entrega não implementa Treino–Aluno, prescrição individual, carga/peso,
tempo de execução, RPE/RIR, observações, superset, circuito, dias, semanas,
periodização, snapshot do exercício, frontend, reordenação automática,
bulk reorder, PATCH ou soft delete da associação.
