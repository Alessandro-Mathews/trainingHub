# TH-44 — Módulo de Treinos

## Escopo

Treino pertence à Academia e possui identidade própria. Esta entrega implementa
cadastro, consulta, atualização completa e ativação/desativação, com responsável
técnico opcional para operações administrativas.

Não implementa Treino–Aluno, Treino–Exercício, séries, repetições, carga, descanso,
ordem de exercícios, dias da semana, objetivo, nível, divisão ou frontend.

O fluxo segue os módulos existentes:

```text
HTTP → AuthenticationFilter → AuthorizationService::validate
     → ValidatedAuthContext → TreinoController → TreinoService
     → TreinoRepository → SQLite
```

O Controller autoriza antes de interpretar o contrato HTTP. O Service repete
autorização, resolve o Instrutor do ator e valida domínio e referências.
O Repository usa SQL parametrizado assíncrono, sem conhecer HTTP ou Role.
JSON é construído somente no Controller. O model é uma struct header-only.

## Schema e migration

Aplicar `010_treino.sql` após 001–009, antes de disponibilizar as novas rotas.
Não há executor automático de migrations no startup. Esta entrega não aplica
010 ao banco persistente de desenvolvimento.

| SQLite / JSON | Model C++ | Tipo e regra |
|---|---|---|
| `id` | `id` | INTEGER PRIMARY KEY AUTOINCREMENT / int64 |
| `academia_id` | `academiaId` | INTEGER NOT NULL / int64; tenant autenticado |
| `nome` | `nome` | TEXT NOT NULL / string obrigatória |
| `descricao` | `descricao` | TEXT nullable / optional string |
| `responsavel_instrutor_id` | `responsavelInstrutorId` | INTEGER nullable / optional int64; FK Instrutor |
| `ativo` | `ativo` | INTEGER NOT NULL DEFAULT 1, CHECK 0/1 / bool |
| `criado_em` | `criadoEm` | DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP / string |

As FKs para `academia(id)` e `instrutor(id)` usam `ON DELETE RESTRICT` e
`ON UPDATE RESTRICT`. Não há cascatas ou limpeza automática de responsável.
Os índices `idx_treino_academia_id` e `idx_treino_responsavel_instrutor_id`
atendem consultas por tenant e verificações referenciais, respectivamente.
O índice por tenant também permite a ordem por rowid/ID dentro da Academia.

Nome não possui UNIQUE. Dois treinos chamados `Treino A` podem coexistir no
mesmo tenant, inclusive sob criação concorrente. ID é a identidade do recurso.

A migration é aditiva. O teste compara todos os registros anteriores após
aplicação de 010, incluindo vínculo, Plano, Matrícula cancelada e Exercício.
Em rollback do executável, preservar a tabela e seus dados. Não existe down
automático. A implementação usa SQLite com CTE, UPDATE FROM e RETURNING,
compatíveis com a dependência atual; UPDATE FROM requer SQLite 3.33 ou superior
e RETURNING requer 3.35 ou superior, já utilizado pelos módulos anteriores.

## Campos e status

Nome segue Exercício: rejeita vazio ou somente whitespace ASCII `" \t\r\n\f\v"`.
Não há trim, lowercase, normalização ou limite comercial adicional. Unicode,
caixa e espaços válidos são preservados exatamente.

Descrição omitida ou null persiste SQL NULL. `""` permanece string vazia.
PUT omitindo descrição limpa o valor anterior. PUT de dados preserva ID,
Academia, atividade e criação. Não há `atualizado_em`.

POST sempre cria ativo. Status altera somente `ativo`, retorna entidade completa
e é idempotente. Inativos continuam listados, consultáveis, editáveis por ator
autorizado e reativáveis. PUT de dados não reativa implicitamente.
Não existem DELETE, PATCH, filtros ou paginação.

## Responsável e identidade

`responsavel_instrutor_id` referencia exclusivamente `Instrutor.id`.
`Usuario.id` e `Instrutor.id` não são intercambiáveis. A sessão contém Usuario ID;
o Service resolve a especialização por `instrutor.usuario_id` e pelo tenant.
Perfil INSTRUTOR sem especialização válida recebe 403 nas operações do módulo.

ADMIN/GESTOR podem criar sem responsável, atribuir Instrutor local elegível,
trocar responsável ou removê-lo com null. Omissão em PUT administrativo também
remove responsável, pois PUT é completo para os campos editáveis.

Nova atribuição exige Instrutor existente no tenant, com Usuario ativo=1,
Perfil ativo=1 e nome canônico `Instrutor`, além de Academia ativa=1. Não existe
coluna `ativo` em Instrutor. Referência inexistente ou externa retorna o mesmo
404. Referência local inelegível retorna 400, seguindo o precedente do vínculo.

Inativar Usuario/Perfil do responsável não apaga a FK nem exclui o Treino.
ADMIN/GESTOR continuam consultando e podem editar nome/descrição mantendo o
mesmo responsável histórico. Também podem removê-lo. Uma nova atribuição a
Instrutor inelegível é rejeitada, mesmo que esse Instrutor tenha outros treinos.

O módulo verifica consistência de tenant do responsável nas consultas. Uma
referência que tenha passado a apontar para Usuario de outra Academia por
alteração externa não é exposta por GET/list/status; não é transformada em null.
A API não oferece transferência de tenant.

## Autorização e ownership

| Papel | TreinosRead | TreinosManage |
|---|---|---|
| ADMIN | Todos do próprio tenant | Todos do próprio tenant |
| GESTOR | Todos do próprio tenant | Todos do próprio tenant |
| INSTRUTOR | Todos do próprio tenant | Criação própria; PUT/status somente próprios |
| ALUNO | 403 | 403 |
| UNKNOWN | 403 | 403 |
| Sem sessão válida | 401 | 401 |

As duas Operations foram acrescentadas ao final das 21 existentes. A matriz
central passa a 5×23; permissões e posições anteriores permanecem intactas.
ADMIN não recebe bypass global. A Operation Manage não substitui ownership.

No POST do INSTRUTOR, responsável omitido/null é substituído pelo próprio
Instrutor resolvido no servidor. ID próprio explícito também é aceito. Outro
ID positivo estruturalmente válido gera 403, sem consultar sua existência.

No PUT do INSTRUTOR, `responsavel_instrutor_id` deve estar explicitamente
presente e ser igual ao próprio Instrutor ID. Omissão, null ou outro ID gera
403 quando o treino é próprio. A aplicação não remove ou troca silenciosamente
o responsável. Treino alheio ou sem responsável retorna 404 em PUT/status,
mesmo pertencendo à mesma Academia. Leitura desses treinos é permitida.

Tenant vem exclusivamente de `ValidatedAuthContext`. Body/query não escolhem
Academia. O filtro existente revalida Usuario, Perfil e Academia; inativação
de Usuario/Academia após login resulta em 401 e revoga a sessão. Perfil inativo
resulta em 403. O módulo não duplica o filtro nem promete revogação retroativa
de operações já iniciadas após seu snapshot.

## Escritas atômicas e histórico

INSERT revalida elegibilidade e tenant do responsável no próprio SQL.
PUT usa CTE de parâmetros e UPDATE FROM, restringindo ID e Academia. Para ator
INSTRUTOR, também exige responsável atual igual ao ator, novo responsável igual
ao ator e elegibilidade atual da especialização. Status repete ownership e
elegibilidade na própria escrita. Não há UPDATE global por ID.

Retenção histórica é decidida pelo estado efetivo do UPDATE: manter responsável
atual local não exige reativá-lo; atribuir outro responsável exige elegibilidade
na escrita. Se uma pré-leitura observar o responsável antigo e outro ator o
remover antes do UPDATE, o predicado não permite reatribuição de um inativo.
Service também verifica propriedade antes do PUT para classificar 404/403.

Nenhuma linha no INSERT/PUT após validação gera 409 por relacionamento alterado.
Status sem linha retorna 404, incluindo perda concorrente de ownership.
FK perdida durante escrita gera 409. Falhas inesperadas de CHECK, UNIQUE ou
conversão permanecem 500; não existe conflito de nome duplicado.

Statements únicos serializam a decisão com a escrita SQLite; não requerem
transação adicional. A suíte não força deterministicamente a janela entre
pré-leitura e escrita de elegibilidade/ownership. A proteção está nos predicados
SQL; não foi introduzido sleep de negócio ou hook de sincronização de produção.
Escritas administrativas válidas concorrentes seguem a última escrita efetivada;
não há optimistic locking.

## Endpoints e JSON

| Método e rota | Operation | Sucesso |
|---|---|---|
| POST `/api/treinos` | TreinosManage | 201, entidade completa |
| GET `/api/treinos` | TreinosRead | 200, array direto |
| GET `/api/treinos/{id}` | TreinosRead | 200, entidade completa |
| PUT `/api/treinos/{id}` | TreinosManage | 200, entidade completa |
| PUT `/api/treinos/{id}/status` | TreinosManage | 200, entidade completa |

POST/PUT permitem somente nome, descrição e responsável. Nome é obrigatório.
Descrição e responsável são opcionais para administrativos. Exemplo com
responsável explícito, também apropriado para PUT do próprio Instrutor:

```json
{
  "nome": "Treino A",
  "descricao": "Treino da academia",
  "responsavel_instrutor_id": 42
}
```

Status aceita exatamente:

```json
{"ativo": false}
```

Resposta com sete campos; IDs e timestamp são ilustrativos:

```json
{
  "id": 100,
  "academia_id": 1,
  "nome": "Treino A",
  "descricao": null,
  "responsavel_instrutor_id": 42,
  "ativo": true,
  "criado_em": "2026-11-29 12:00:00"
}
```

Responsável ausente aparece como null. IDs são números JSON int64 serializados
com Json::Int64, sem double. Timestamp preserva texto SQLite. Listagem retorna
array direto ordenado por ID crescente, ativos e inativos; vazio retorna `[]`.
Todos os papéis permitidos consultam todo o próprio tenant, incluindo Instrutor.
Todas as respostas das cinco rotas incluem `Cache-Control: no-store`.

## Validações HTTP e erros

Escritas exigem application/json, aceitando `application/json; charset=utf-8`.
Raiz deve ser objeto. Parser ECMA-404 estrito rejeita duplicatas, inclusive chave
equivalente via escape JSON, comentários, trailing comma, documentos concatenados
e JSON inválido. Mantém o limite de profundidade do Drogon.

IDs de path exigem decimal positivo int64 com parsing completo por from_chars.
Responsável aceita null ou token JSON inteiro positivo int64, nunca booleano,
string, float ou notação científica. Overflow é rejeitado. Zero, negativos,
espaços, sinal positivo, sufixos e notação científica são inválidos no path.

Campos extras/protegidos são rejeitados, incluindo ID, Academia, status,
timestamp, Aluno, exercícios, grupo muscular, Usuario e criador. Status exige
somente booleano `ativo`. Qualquer query não vazia recebe 400 para ator
autorizado. GET não exige Content-Type e rejeita body não vazio.

| HTTP | Cenário |
|---|---|
| 200 | Consulta, atualização ou status válido/idempotente |
| 201 | Criação, incluindo nome repetido |
| 400 | Contrato/domínio inválido ou nova atribuição a Instrutor local inelegível |
| 401 | Sessão inválida/revogada, Usuario ou Academia indisponível |
| 403 | Papel proibido, especialização do ator inválida ou tentativa de trocar/remover responsabilidade própria |
| 404 | Treino/referência ausente ou externo; escrita fora do ownership |
| 409 | Conflito referencial ou estado alterado durante escrita condicionada |
| 500 | Falha inesperada de persistência/conversão |

Erros de negócio usam `erro`; autenticação/autorização preservam `message`.
HTTP não expõe SQL, paths internos, schema, constraints ou credenciais.

## Testes e integração

`tests/treino_integration.py` usa HTTP real, sessões reais, TemporaryDirectory,
SQLite/config/log temporários, porta dinâmica e três conexões. Cleanup encerra e
aguarda processo, com fallback de kill. Guard em finally preserva existência e
SHA-256 do banco persistente. SQL de verificação usa conexões posteriores.

A suíte cobre migration incremental 001–010 com registros anteriores, sete
campos, constraints/defaults, nomes repetidos sequenciais e concorrentes,
descrição preenchida limpa por PUT omitido, null explícito e string vazia,
CRUD/status, inativos, ownership entre dois
Instrutores e registros administrativos, responsabilidade histórica,
especialização ausente, referência externa/inelegível, isolamento bidirecional,
controles positivos das cinco rotas para ADMIN/GESTOR/INSTRUTOR, negativas de
ALUNO/UNKNOWN/sem sessão, revogação real, contratos RAW, Content-Type, int64
até INT64_MAX, timestamp imutável e erros seguros 400/401/403/404/409/500.

O C++ existente de autorização cobre 5×23 operações e mantém atribuições,
nomes canônicos e operação desconhecida. O teste específico
`tests/treino_repository_tests.cpp`, compilado pelo target `treino_repository_tests`,
exercita o `TreinoRepository` real contra SQLite temporário. Cobre tenant no
UPDATE, ownership no UPDATE e perda de ownership após pré-leitura. Duas conexões
orquestram a perda de elegibilidade entre pré-leitura e escrita, tanto no INSERT
quanto na atribuição via UPDATE, sem depender de sleeps ou timing probabilístico.
Controles positivos exercitam bindings, callbacks e RETURNING reais, comparam os
sete campos persistidos e confirmam a manutenção de responsável histórico inativo.
O teste está registrado no CTest como `treino_repository`.

CMake da aplicação inclui as três novas fontes de produção. O projeto de testes
é configurado separadamente em `tests/`. CI registra Treino após Exercício e
executa as 20 suítes Python do workflow e o CTest completo, incluindo o novo teste
automaticamente. Na validação final da TH-44, havia cinco testes CTest registrados.

Com MSYS2 UCRT64 e dependências no PATH:

```sh
cmake --build build --parallel 2
cmake --build build/security-tests --parallel 2
./build/security-tests/authorization_tests.exe
python -B tests/treino_integration.py
ctest --test-dir build/security-tests --output-on-failure --no-tests=error
```

## Validação local

Na branch `feature/TH-44-modulo-treinos`, sobre `6c2687c` (merge da TH-43),
os builds da aplicação e dos testes C++ passaram. O log confirma compilação das
três fontes de Treino e link do executável usado pelas suítes.

Na validação final da TH-44 após a correção dos findings, o rebuild limpo da
aplicação e dos testes C++ passou. CTest passou 5/5, incluindo o teste específico
do Repository, e as suítes Python do workflow passaram 20/20. Treino passou com
611 verificações HTTP, além das assertions SQL/de domínio; Exercício passou com
514 verificações HTTP. Esses números registram resultados dessa validação e não
constituem contagens permanentes para versões futuras. As
regressões de autenticação, autorização, Academia, Usuario, Aluno, Instrutor,
vínculo, Plano, Matrícula, lifecycle, self-service e interfaces anteriores passaram.

Após a correção dos findings, a campanha final de mutation testing detectou
24/24 mutantes relevantes em cópia temporária externa ao checkout. As proteções
de elegibilidade de INSERT e UPDATE foram avaliadas separadamente, assim como
a imutabilidade do timestamp em PUT de dados e status. Esse resultado pertence
à validação da TH-44; não representa uma campanha executada continuamente pelo CI.

Na validação inicial, Treino também passou com 611 verificações em cópia temporária externa do código
e dos binários, sem banco persistente. `data/traininghub.db` permaneceu ausente
nessa cópia. O banco original não foi movido ou migrado. Seu SHA-256 permaneceu:

```text
10C935F52AD5FEADA7F2C25D9257CCBB01CC076D7AFD1306518C98F5970BABA8
```

Na validação inicial, uma verificação complementar em SQLite `:memory:` executou os statements
extraídos diretamente de TreinoRepository.cpp. Treze casos confirmaram
ownership perdido, ator inativado, troca/remoção indevida, tenant externo,
referência externa/inativa e retenção histórica. Incluiu responsável removido
após uma pré-leitura hipotética: reatribuir esse responsável já inativo foi
rejeitado pelo UPDATE. Essa prova SQL não simula interleaving HTTP determinístico.

O escopo final da TH-44 contém onze arquivos novos e seis modificados. Frontend,
configuração e módulos
anteriores permaneceram intactos, exceto autorização/build/CI necessários.
Não houve staging, commit ou push. GitHub Actions remoto não foi executado.

## Limites futuros

ID estável e ausência de exclusão permitem referências futuras. Associação a
Aluno ou Exercício, política para itens inativos, séries/repetições, unidades de
carga/descanso e snapshots históricos exigem tarefas e contratos próprios.
Nenhuma dessas funcionalidades está implementada aqui.

Clientes JavaScript futuros devem preservar números int64 acima de
Number.MAX_SAFE_INTEGER. A reserva de porta dinâmica mantém a janela usual
entre liberação do socket de reserva e início do servidor.
