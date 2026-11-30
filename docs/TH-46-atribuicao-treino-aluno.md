# TH-46 — Atribuição de Treino ao Aluno

## Objetivo e arquitetura

O módulo atribui um único Treino atual a cada Aluno e oferece consulta
administrativa e self-service com os dados atuais necessários à execução.
Não mantém histórico ou snapshots. Vários alunos podem compartilhar o mesmo
Treino; alterações posteriores no catálogo e na composição aparecem na próxima
consulta de todos os alunos que o utilizam.

O fluxo segue AuthenticationFilter, AuthorizationService, ValidatedAuthContext,
AlunoTreinoController, AlunoTreinoService, AlunoTreinoRepository e SQLite.
O Controller autoriza antes de interpretar o contrato HTTP. O Service repete
autorização, resolve Instrutor pelo Usuario autenticado e classifica referências.
O Repository usa SQL assíncrono parametrizado e não conhece HTTP ou Role.

## Migration e associação atual

Aplicar `012_aluno_treino.sql` após 001–011 no banco de destino escolhido.
Não existe executor automático de migrations no startup. Esta entrega não
migra o banco persistente de desenvolvimento.

| Campo | Tipo/regra |
|---|---|
| id | INTEGER PRIMARY KEY AUTOINCREMENT; int64 interno |
| aluno_id | INTEGER NOT NULL; FK Aluno; UNIQUE |
| treino_id | INTEGER NOT NULL; FK Treino |
| atribuido_em | DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP |

As duas FKs usam ON DELETE RESTRICT e ON UPDATE RESTRICT. Não há academia_id,
ativo, status, instrutor_id, cancelamento, encerramento ou vigência na associação.
UNIQUE(aluno_id) garante um atual. Não existe unicidade por treino_id.

O índice automático de aluno_id atende à consulta da atribuição atual. O índice
`idx_aluno_treino_treino_id` atende à localização de filhos por Treino, inclusive
para verificação referencial. EXPLAIN QUERY PLAN confirmou `SEARCH aluno_treino
USING INDEX idx_aluno_treino_treino_id (treino_id=?)`. Não há índice redundante
apenas por aluno_id.

A migration é aditiva. Testes temporários capturam todos os registros anteriores
de 001–011, aplicam 012 e verificam preservação e foreign_key_check. Em rollback
do executável, preservar tabela e dados; não existe down automático.

## Endpoints e HTTP

| Método e rota | Operação | Sucesso |
|---|---|---|
| PUT /api/alunos/{alunoId}/treino | AlunosTreinoManage | 200, projeção atual |
| GET /api/alunos/{alunoId}/treino | AlunosTreinoRead | 200, projeção atual |
| GET /api/me/treino | TreinosSelfRead | 200, projeção própria |

PUT aceita exatamente:

```json
{"treino_id": 31}
```

O campo é obrigatório e exige token JSON inteiro positivo int64. Não há coerção
de string, booleano, float ou notação científica. Path exige decimal positivo
int64 com parsing completo por from_chars, sem espaços, sinal positivo, sufixo
ou overflow. Serialização usa Json::Int64, sem double ou int32.

PUT exige application/json e aceita charset=utf-8. O parser ECMA-404 rejeita
chaves duplicadas, inclusive equivalentes por escape, raiz não objeto, campos
extras, comentários, trailing comma, JSON malformado e documentos concatenados.
Mantém o limite de profundidade do Drogon. As três rotas rejeitam query não
vazia. GET rejeita body não vazio e não exige Content-Type. Todas as respostas
recebem Cache-Control: no-store.

Não existem POST, DELETE, PATCH, listagem de atribuições, filtros ou paginação.

## Representação pública

Aluno existente sem atribuição retorna exatamente:

```json
{"treino": null}
```

Aluno ausente ou externo retorna 404. Com atribuição, a raiz permanece treino.
IDs e data do exemplo são ilustrativos:

```json
{
  "treino": {
    "id": 31,
    "nome": "Treino A",
    "descricao": null,
    "ativo": true,
    "atribuido_em": "2026-11-30 12:00:00",
    "exercicios": [
      {
        "id": 91,
        "exercicio_id": 71,
        "nome": "Supino",
        "descricao": null,
        "grupo_muscular": "Peitoral",
        "ativo": true,
        "series": 3,
        "repeticoes": 12,
        "descanso_segundos": null,
        "ordem": 1
      }
    ]
  }
}
```

treino.id é Treino.id; o id de cada exercício projetado é TreinoExercicio.id.
AlunoTreino.id não é exposto. Treino vazio usa exercicios: []. Exercício
posteriormente inativado continua presente com ativo=false. NULL e zero de
descanso permanecem distintos. A composição segue ordem ASC e item id ASC.

Nome, descrição, atividade, grupo muscular, séries, repetições, descanso e ordem
são lidos das entidades atuais. Nenhum dado de catálogo/composição é copiado
para a associação. O endpoint TH-45 continua negado ao ALUNO.

## Autorização e ownership

As três novas operações foram acrescentadas ao fim do enum. A matriz passou de
5×23 para 5×26; os 23 conjuntos de permissões anteriores permanecem intactos.

| Papel | Consulta administrativa | Atribuição | Self-service |
|---|---|---|---|
| ADMIN | Qualquer Aluno local | Qualquer Aluno/Treino local elegível | 403 |
| GESTOR | Qualquer Aluno local | Qualquer Aluno/Treino local elegível | 403 |
| INSTRUTOR elegível | Aluno atualmente vinculado | Aluno vinculado e Treino próprio | 403 |
| ALUNO | 403 | 403 | Somente próprio |
| UNKNOWN | 403 | 403 | 403 |
| Sem sessão válida | 401 | 401 | 401 |

Instrutor é resolvido por instrutor.usuario_id e academia autenticada.
Usuario.id, Aluno.id e Instrutor.id são identidades distintas. Especialização
ausente/inelegível gera 403, conforme os módulos de Treino anteriores.

PUT do Instrutor exige vínculo do Aluno e responsabilidade do Treino no estado
atual, inclusive quando repete o mesmo treino. Falta de vínculo/ownership gera
404. GET administrativo exige apenas vínculo atual do Aluno; não exige que o
Treino atribuído continue sob responsabilidade do ator.

ADMIN/GESTOR não dependem da elegibilidade atual do responsável histórico do
Treino. Responsável nulo ou local inativo não bloqueia caminhos administrativos.
Referência de responsável transferida externamente para outro tenant não é
exposta como recurso local válido.

## Tenant, elegibilidade e inatividade

Tenant do Aluno deriva de Usuario; Treino possui academia_id próprio. Ambos
precisam pertencer à Academia autenticada. A associação não recebe tenant do
cliente e FKs simples não substituem as verificações SQL de igualdade.

PUT exige Usuario do Aluno ativo, Perfil ativo com nome canônico Aluno e Academia
ativa. Registro especializado existente não prova elegibilidade. Aluno local
inelegível gera 400. Leituras administrativas preservam associação após
inativação do Usuario ou mudança de Perfil.

Nova atribuição/troca exige Treino ativo. Se o Treino atual for posteriormente
inativado, a associação e suas consultas permanecem. PUT do mesmo ID inativo
é permitido, mantendo todas as outras condições de autorização/elegibilidade.
Trocar para outro treino inativo ou associá-lo inicialmente gera 400.
Não existe exigência de quantidade mínima de exercícios.

Self-service resolve Aluno somente pelo userId e academia do contexto validado.
Não aceita identidades alternativas em body/query. A sessão continua sujeita à
revalidação existente de Usuario, Perfil e Academia. Ausência da especialização
Aluno retorna 404; Aluno existente sem treino retorna 200/null.

## Idempotência, timestamp e concorrência

A primeira atribuição cria uma linha. PUT do mesmo treino preserva id e
atribuido_em. Troca preserva id e atualiza atribuido_em para CURRENT_TIMESTAMP,
sem criar histórico. O timestamp possui a resolução usual de segundos do SQLite;
trocas dentro do mesmo segundo podem produzir a mesma representação temporal.

Um UPSERT condicionado repete tenant de ambos os alvos, igualdade de tenant,
elegibilidade do Aluno, atividade/retenção histórica e vínculo/ownership do
Instrutor na escrita efetiva. A exceção de treino inativo compara com a
associação realmente persistida naquele instante, nunca com um ID anterior do
cliente ou somente com o resultado da pré-leitura.

A especialização do ator participa do SQL com Instrutor.id, Usuario.id
autenticado, tenant, atividade e Perfil canônico. Se instrutor.usuario_id for
alterado por outra conexão após a resolução inicial, o ator antigo perde acesso
na escrita e na consulta efetivas.

O INSERT reutiliza explicitamente o ID já persistido para aluno_id antes do
ON CONFLICT. Isso evita uma alocação AUTOINCREMENT desnecessária em atualizações
e mantém PUT funcional mesmo quando a associação existente usa INT64_MAX.

Consultas obtêm Aluno, associação atual, Treino, composição e Exercícios em um
único SELECT ordenado. Não há N+1. Vínculo do Instrutor e tenant são repetidos
nesse SELECT. Referências externamente inconsistentes não atravessam o tenant.

PUT faz pré-validação para classificar erros, executa o UPSERT com RETURNING e
consulta a projeção em um SELECT coerente após a escrita. Sob reatribuições
válidas concorrentes, a resposta pode refletir uma escrita válida mais recente.
Não há optimistic locking; permanece uma única atribuição atual por Aluno.
Não há promessa de revogação retroativa de operações administrativas depois do
snapshot da autenticação. Cada mutação efetiva usa um único statement.

## Erros

| HTTP | Condição |
|---|---|
| 200 | PUT inicial, repetição, troca ou GET válido; inclui treino=null |
| 400 | Contrato inválido, Aluno local inelegível ou nova referência a Treino inativo |
| 401 | Sessão inválida/revogada conforme infraestrutura existente |
| 403 | Papel proibido ou especialização inelegível do Instrutor ator |
| 404 | Aluno/Treino ausente/externo, vínculo ou ownership negado |
| 409 | Condição perdida na escrita efetiva ou constraint UNIQUE/FK esperada |
| 500 | Falha inesperada de banco/conversão |

Erros de negócio usam erro; autenticação/autorização preservam message. HTTP não
expõe SQL, schema, paths internos ou credenciais. Erros SQLite inesperados não
são convertidos genericamente em 409.

## Testes e integração

`tests/aluno_treino_integration.py` usa HTTP real, sessões reais, configuração,
SQLite/log temporários e porta dinâmica. O cleanup encerra e aguarda o processo,
com fallback de kill. O guard em finally compara existência/SHA-256 do banco
persistente. Fixtures cobrem migration incremental, constraints isoladas,
int64, papéis, tenant, histórico inativo, projeção viva e reatribuição concorrente.
Datas antigas conhecidas tornam observáveis idempotência e mudança do timestamp.

`tests/aluno_treino_repository_tests.cpp` chama o Repository compilado e usa
bindings/callbacks/RETURNING reais. Uma segunda conexão altera tenant,
elegibilidade, vínculo, ownership, atividade e especialização após pré-leitura.
As verificações comparam todos os campos retornados com persistência independente.
Não se utiliza SQL copiado como prova principal da implementação.

CMake registra três fontes novas de produção e o novo teste Repository.
Há sete CTests registrados. O workflow inclui a nova suíte após TreinoExercicio,
totalizando 22 suítes Python, preservando PYTHONUTF8=1.

## Validação local executada

Na branch `feature/TH-46-atribuicao-treino-aluno`, base
`596e543f4c23f035022f3fdd7ed639b6c2270339`, aplicação e testes foram
reconfigurados e compilados com limpeza prévia no ambiente MSYS2 UCRT64/vcpkg.
CTest passou 7/7. Todas as 22 suítes Python registradas no CI passaram localmente;
a execução remota do GitHub Actions não faz parte desta validação.

Contagens HTTP observadas: TH-43 514, TH-44 611, TH-45 625 e TH-46 292.
Authorization passou 247 verificações; Aluno 147; Aluno-Instrutor 212;
self-service Matrícula 104. As 23 colunas anteriores da matriz de autorização
permaneceram idênticas à base.

A campanha de mutação ocorreu somente em cópias temporárias externas.
O teste Repository detectou 21/21 variantes não equivalentes. Uma verificação
adicional da suíte HTTP detectou a remoção de UNIQUE(aluno_id) por inserção
SQLite direta, antes da inicialização da aplicação. Isso distingue a prova da
constraint de uma eventual falha do UPSERT sem índice UNIQUE. Resultado total:
22/22 variantes não equivalentes detectadas, cobrindo M1–M18, sem sobreviventes
reais ou falhas de compilação contadas como detecção.

Uma variante adicional foi comprovadamente equivalente, sem ser contada como
detectada: remover somente `t.academia_id=u.academia_id` não relaxa a consulta,
pois `u.academia_id=e.academia` e `t.academia_id=e.academia` continuam presentes.
Uma variante não equivalente da condição entre tenants também foi detectada.
Baselines externos passaram antes/depois da campanha. O baseline HTTP externo
também preservou a ausência de banco persistente.

Evidências temporárias desta execução:

- `C:/Users/Aline/AppData/Local/Temp/th46-repository-mutations-ch3f_iiz/summary.json`
- `C:/Users/Aline/AppData/Local/Temp/th46-http-mutations-wtlfmo_k/results.json`

O banco persistente não recebeu migrations nem escrita. SHA-256 antes/depois:
`10C935F52AD5FEADA7F2C25D9257CCBB01CC076D7AFD1306518C98F5970BABA8`.
Escopo final: 11 arquivos novos e seis modificados; staging vazio.
Não houve commit, push ou abertura de PR.

## Fora de escopo

Não há histórico, DELETE/desatribuição, cancelamento, execução registrada,
progresso, conclusão, carga executada, check-in, feedback, avaliação,
recomendação, otimização, frontend, notificações ou snapshot.
