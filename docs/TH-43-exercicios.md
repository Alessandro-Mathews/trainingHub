# TH-43 — Catálogo de Exercícios

## Objetivo e arquitetura

O módulo gerencia os exercícios utilizados futuramente na montagem dos treinos.
Esta entrega oferece somente backend: cadastro, consulta, atualização e
ativação/desativação de um catálogo isolado por Academia.

O fluxo segue os módulos existentes:

```text
HTTP → AuthenticationFilter → AuthorizationService::validate
     → ValidatedAuthContext → ExercicioController → ExercicioService
     → ExercicioRepository → SQLite
```

O Controller autoriza antes de interpretar a entrada, valida o contrato HTTP e
serializa JSON. O Service repete a autorização, valida o domínio e obtém o tenant
do contexto autenticado. O Repository executa SQL parametrizado assíncrono e não
conhece HTTP, sessão ou Role. O model é uma struct header-only.

## Persistência e migration

A migration `009_exercicio.sql` deve ser aplicada após 001–008, antes de
disponibilizar as novas rotas. Não existe execução automática de migrations no
startup. A entrega não aplica migrations ao banco persistente de desenvolvimento.

| SQLite / JSON | Campo C++ | Tipo e regra |
|---|---|---|
| `id` | `id` | INTEGER PRIMARY KEY AUTOINCREMENT / int64; gerado e imutável |
| `academia_id` | `academiaId` | INTEGER NOT NULL / int64; tenant do contexto |
| `nome` | `nome` | TEXT NOT NULL / string; conteúdo não vazio |
| `descricao` | `descricao` | TEXT nullable / optional string |
| `grupo_muscular` | `grupoMuscular` | TEXT NOT NULL / string canônica obrigatória |
| `ativo` | `ativo` | INTEGER NOT NULL DEFAULT 1, CHECK 0/1 / bool |
| `criado_em` | `criadoEm` | DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP / string |

A FK de `academia_id` referencia `academia(id)` com `ON DELETE RESTRICT` e
`ON UPDATE RESTRICT`. A constraint `UNIQUE(academia_id,nome)` protege a unicidade,
inclusive sob concorrência. O CHECK de `grupo_muscular` contém exatamente os onze
valores abaixo, com a mesma comparação exata usada no Service.

O índice automático da UNIQUE atende à busca por Academia. O teste inspeciona
`EXPLAIN QUERY PLAN` da listagem e verifica o uso desse índice. SQLite utiliza uma
B-tree temporária para `ORDER BY id`, pois o índice ordena por tenant e nome.
Não foi acrescentado outro índice: o catálogo sem paginação reutiliza o índice
existente para restringir tenant, aceitando a ordenação temporária.
Se houver evidência futura de custo relevante de ordenação, um índice com tenant
e ID poderá ser avaliado nessa tarefa de desempenho.

A migration é aditiva e não altera tabelas anteriores. Em rollback do executável,
preservar a tabela e seus dados; não existe migration down automática.

## Grupos musculares canônicos

São aceitos exatamente:

- Peitoral
- Costas
- Ombros
- Bíceps
- Tríceps
- Antebraços
- Abdômen
- Quadríceps
- Posteriores de coxa
- Glúteos
- Panturrilhas

O campo é TEXT, obrigatório em POST e PUT. Não existem tabela de domínio, enum
SQL, Categoria ou relacionamento N:N. Não há trim, lowercase, aliases ou
normalização Unicode. `Peitoral` é válido; `peitoral`, `PEITORAL`, ` Peitoral`
e `Peitoral ` são inválidos. Os acentos são preservados em UTF-8.

## Nome, descrição e status

Nome segue Plano: rejeita vazio ou somente whitespace ASCII `" \t\r\n\f\v"`.
Valores válidos são preservados sem trim, normalização de caixa ou limite
comercial adicional. `Supino reto`, `supino reto` e ` Supino reto` são nomes
distintos pela igualdade exata SQLite. O mesmo nome é permitido entre Academias.
Inativar um Exercício não libera seu nome no tenant.

Descrição é opcional. Omissão e `null` persistem SQL NULL; `""` permanece string
vazia. Omitir descrição em PUT substitui o valor anterior por NULL.

POST sempre cria `ativo=true`. PUT de dados preserva ID, Academia, atividade e
criação. O endpoint de status altera somente `ativo`. Repetir dados ou status
válidos retorna 200. Inativos continuam listados, consultáveis, editáveis e
reativáveis. Editar um inativo não o reativa. Não existe DELETE ou PATCH.

## Endpoints e JSON

| Método e rota | Operation | Sucesso |
|---|---|---|
| POST `/api/exercicios` | ExerciciosManage | 201, entidade completa |
| GET `/api/exercicios` | ExerciciosRead | 200, array direto |
| GET `/api/exercicios/{id}` | ExerciciosRead | 200, entidade completa |
| PUT `/api/exercicios/{id}` | ExerciciosManage | 200, entidade completa |
| PUT `/api/exercicios/{id}/status` | ExerciciosManage | 200, entidade completa |

POST e PUT aceitam somente `nome`, `grupo_muscular` e, opcionalmente, `descricao`:

```json
{
  "nome": "Supino reto",
  "descricao": "Exercício realizado com barra no banco reto.",
  "grupo_muscular": "Peitoral"
}
```

PUT é completo para os campos obrigatórios editáveis. Status aceita exatamente
um booleano:

```json
{"ativo": false}
```

Resposta com exatamente sete campos; ID e timestamp são ilustrativos:

```json
{
  "id": 42,
  "academia_id": 1,
  "nome": "Supino reto",
  "descricao": "Exercício realizado com barra no banco reto.",
  "grupo_muscular": "Peitoral",
  "ativo": true,
  "criado_em": "2026-11-29 12:00:00"
}
```

Descrição NULL aparece como `null`. IDs usam números JSON int64, sem passagem por
double. O timestamp preserva o texto SQLite. Todas as respostas das cinco rotas,
inclusive erros, incluem `Cache-Control: no-store`.

Listagem retorna apenas o tenant autenticado, ordenada por ID crescente,
incluindo inativos; retorna `[]` quando vazia. Não há filtros ou paginação.
Recurso externo e inexistente retornam o mesmo 404 genérico.

## Autorização e tenant

| Papel | ExerciciosRead | ExerciciosManage |
|---|---|---|
| ADMIN | Próprio tenant | Próprio tenant |
| GESTOR | Próprio tenant | Próprio tenant |
| INSTRUTOR | Próprio tenant | 403 |
| ALUNO | 403 | 403 |
| UNKNOWN | 403 | 403 |
| Sem sessão válida | 401 | 401 |

As duas Operations foram acrescentadas ao final do enum, preservando a ordem
e a política das anteriores. ADMIN não recebe bypass global.

Tenant vem exclusivamente de `ValidatedAuthContext`. Cliente não escolhe
Academia no body ou query. Busca individual e ambos os UPDATEs restringem
`id` e `academia_id` no próprio SQL; listagem restringe `academia_id`.

O AuthenticationFilter existente revalida Usuario, Perfil e Academia.
Academia/Usuario inativado após login gera 401 e revoga a sessão. Perfil inativo
gera 403. O módulo não duplica essas regras e não promete cancelar operações
já iniciadas após a validação do filtro.

## Validações e erros

Escritas exigem `application/json`; `application/json; charset=utf-8` é aceito.
O parser estrito consome o documento inteiro e mantém o limite de profundidade
do Drogon. Rejeita chaves duplicadas, inclusive nomes equivalentes com escapes
JSON, comentários, trailing comma e documentos concatenados. Essa política
segue Matrícula; o comportamento permissivo de Plano não foi alterado.

Raiz precisa ser objeto. Campos obrigatórios precisam ser strings; descrição
aceita string ou null. Campos extras/protegidos são rejeitados, incluindo `id`,
`academia_id`, `academiaId`, `ativo`, `criado_em` e `criadoEm` nas rotas de dados.
Status aceita somente `ativo` booleano, nunca número, string ou null.

Qualquer query não vazia é inválida. GET não aceita body não vazio e não exige
Content-Type. Path exige inteiro positivo int64, com parsing completo por
`std::from_chars`; zero, negativos, sinal positivo, espaços, decimais, notação
científica, sufixos e overflow são inválidos.

| HTTP | Cenário |
|---|---|
| 200 | Consulta, atualização ou status válido, inclusive repetição |
| 201 | Criação |
| 400 | Contrato HTTP, campo, tipo, ID ou domínio inválido |
| 401 | Sessão inválida/revogada ou Usuario/Academia indisponível |
| 403 | Papel proibido ou Perfil inativo |
| 404 | Exercício inexistente ou de outro tenant |
| 409 | Nome duplicado no tenant ou conflito referencial esperado |
| 500 | Falha inesperada de persistência/conversão |

Erros do módulo usam `{"erro":"..."}`. Autenticação/autorização preservam
`{"message":"..."}`. Nenhum erro HTTP expõe SQL, paths internos ou constraints.
Falha de CHECK inesperada não é convertida artificialmente em duplicidade.
O mapper rejeita atividade persistida diferente de 0/1.

## Testes, build e CI

`tests/exercicio_integration.py` executa HTTP real até SQLite temporário. Cria
configuração e log temporários, porta dinâmica, três conexões e sessões reais.
O teardown encerra e aguarda o servidor, com fallback de kill. O guard compara
existência/SHA-256 do banco persistente em `finally`.

A suíte verifica:

- Migration 009 sobre 001–008 com registros anteriores em todas as entidades,
  incluindo Plano, Matrícula e vínculo Aluno–Instrutor; snapshots preservados.
- Cadastro, leitura SQL em conexões posteriores, GET, listagem ordenada, PUT
  completo, descrição omitida/null/vazia e timestamps preservados.
- Os onze grupos em cadastro e atualização; nomes e grupos inválidos.
- Inativação, edição sem reativação, consulta por Instrutor e reativação.
- Cinco rotas, cinco papéis, cookie inválido e autorização antes do payload.
- Isolamento bidirecional, tentativas de tenant no body/query e 404 indistinguível.
- Contratos HTTP, Content-Type, JSON RAW duplicado, tipos e campos protegidos.
- Paths `9007199254740993`, INT64_MAX e overflow; leitura/edição/status de IDs
  grandes persistidos e tenant acima de 2^53, sem double.
- Revogação de Academia/Usuario, Perfil inativo e recuperação conforme filtro.
- UNIQUE concorrente com barreira e sessões independentes: um 201, um 409 e uma linha.
- FK, RESTRICT, UNIQUE, defaults, NOT NULL e CHECKs por SQL direto; perda de tenant
  durante INSERT comprova o mapping 409 e rollback pelo pool real.
- Conversão segura de atividade corrompida somente na fixture; falha de schema
  controlada produz 500 nas cinco rotas, sem alterar tabelas de autenticação.

`tests/authorization_tests.cpp` amplia a matriz de 5×19 para 5×21, preservando
as expectativas anteriores, atribuições, nomes canônicos e operação desconhecida.
Não há novo target C++. CMake inclui explicitamente as três novas fontes.
CI executa a nova suíte após Plano e antes de Matrícula.

Com MSYS2 UCRT64 e dependências disponíveis no PATH:

```sh
cmake --build build --parallel 2
cmake --build build/security-tests --parallel 2
./build/security-tests/authorization_tests.exe
python -B tests/exercicio_integration.py
ctest --test-dir build/security-tests --output-on-failure --no-tests=error
```

## Validação local

Na branch `feature/TH-43-modulo-exercicios`, a base é `002deba`, merge da TH-42
em main. Os builds da aplicação e dos testes C++ passaram. O log de compilação
inclui as três novas fontes e o link do executável usado pelas suítes.

O teste individual de autorização passou. A nova suíte passou com 511 verificações
HTTP, além das assertions SQL e de domínio. CTest passou 4/4. As 19 suítes Python
registradas no CI passaram, incluindo as regressões de Plano, Matrícula,
ciclo de vida, self-service e interfaces anteriores.

A suíte de Exercício também passou com 511 verificações em uma cópia temporária
do código e dos binários sem banco persistente. `data/traininghub.db` permaneceu
ausente nessa cópia. O banco original não foi movido, renomeado ou migrado.

O SHA-256 do banco persistente permaneceu igual antes e depois:

```text
10C935F52AD5FEADA7F2C25D9257CCBB01CC076D7AFD1306518C98F5970BABA8
```

São dez arquivos novos e cinco modificados. Configuração, frontend e módulos
comerciais permaneceram intactos. Não houve staging, commit ou push.
O workflow foi validado localmente; GitHub Actions remoto não foi executado.

## Limites futuros

Exercício possui ID estável e inativação não exclui registros. A futura associação
com Treino deverá validar tenant e definir sua política para exercícios inativos.
Histórico, snapshots e efeito de renomeações serão decisões do módulo Treino.
Esta entrega não implementa Treino, séries, repetições, carga, descanso ou frontend.

Clientes JavaScript futuros deverão preservar IDs acima de Number.MAX_SAFE_INTEGER.
O contrato numérico int64 não deve ser consumido mediante conversão indiscriminada
para Number. As escritas não possuem optimistic locking. A reserva de porta
dinâmica mantém a janela usual entre liberar o socket e iniciar o servidor.
