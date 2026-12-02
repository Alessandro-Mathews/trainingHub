# TH-47 — Restrições do Aluno

## Objetivo e arquitetura

O módulo registra restrições físicas de um Aluno, cada uma associada a um grupo
muscular canônico. ADMIN e GESTOR cadastram, consultam, atualizam, desativam e
reativam. O Instrutor vinculado consulta uma projeção reduzida. O modelo serve
de base para a TH-53 (filtro de exercícios incompatíveis) e para a TH-58 (fluxo
de aprovação pelo Instrutor). Nenhuma das duas é implementada nesta entrega.

O fluxo segue AuthenticationFilter, AuthorizationService, ValidatedAuthContext,
RestricaoAlunoController, RestricaoAlunoService, RestricaoAlunoRepository e
SQLite. O Controller autoriza antes de interpretar o contrato HTTP. O Service
repete a autorização, valida o domínio, resolve o Instrutor pelo Usuario
autenticado e classifica erros. O Repository usa SQL assíncrono parametrizado,
repete tenant e vínculo no próprio SQL e não conhece HTTP ou Role.

## Migration

Aplicar `013_restricao_aluno.sql` após 001–012 no banco de destino escolhido.
Não existe executor automático de migrations no startup. Esta entrega não
migra o banco persistente de desenvolvimento.

A primeira versão da 013, do commit `341b215`, foi corrigida no próprio arquivo
antes da integração na `main`. Um banco que tenha recebido aquela versão não é
atualizado ao aplicar o arquivo novamente, pois a tabela já existe. Se for
descartável, deve ser recriado com 001–013. Se tiver dados a preservar, precisa
de um plano de migração próprio antes de usar esta versão.

| Campo | Tipo/regra |
|---|---|
| id | INTEGER PRIMARY KEY AUTOINCREMENT; int64 |
| aluno_id | INTEGER NOT NULL; FK Aluno |
| categoria | TEXT NOT NULL; CHECK com quatro valores |
| grupo_muscular | TEXT NOT NULL; CHECK com os onze valores da TH-43 |
| descricao | TEXT opcional; CHECK descrito abaixo |
| ativo | INTEGER NOT NULL DEFAULT 1; CHECK 0/1 |
| criado_por_usuario_id | INTEGER NOT NULL; FK Usuario; interno |
| atualizado_por_usuario_id | INTEGER NOT NULL; FK Usuario; interno |
| criado_em | DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP |
| atualizado_em | DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP |

As três FKs usam ON DELETE RESTRICT e ON UPDATE RESTRICT. Não há academia_id
redundante: o tenant deriva do Usuario do Aluno. Não há UNIQUE de negócio.

O índice `idx_restricao_aluno_filtro (aluno_id, ativo, grupo_muscular)` atende à
consulta de referência da TH-53 como índice de cobertura, o que a suíte verifica
com EXPLAIN QUERY PLAN. Seu prefixo `aluno_id` também atende à listagem, que
ordena por id com uma B-tree temporária.

A migration é aditiva. Em rollback do executável, preservar tabela e dados; não
existe down automático.

## Domínio

Categorias aceitas: `lesao`, `condicao`, `limitacao` e `outra`. Os grupos
musculares são exatamente os da TH-43. A comparação é exata, sem trim,
normalização de caixa ou aliases.

Cada restrição possui um único grupo muscular obrigatório. Uma limitação que
afeta vários grupos exige um registro por grupo. Esses registros são
independentes: cada um é editado e desativado separadamente.

A descrição é opcional:

- omissão e `null` persistem SQL NULL;
- o texto é preservado sem trim;
- o limite é de 1000 code points Unicode, contados da mesma forma no Service e
  pelo `length()` do SQLite;
- texto vazio ou composto somente por `" \t\r\n\f\v"` é inválido;
- U+0000 e UTF-8 inválido são rejeitados com 400 antes do banco. Isso inclui
  formas longas demais, surrogates e valores acima de U+10FFFF. A validação
  ocorre depois do parser; a exceção dos escapes JSON está em Limites conhecidos.

Duplicatas são permitidas, pois duas limitações distintas podem afetar o mesmo
grupo. Desativar uma delas não desativa as demais, e o grupo continua restrito
enquanto houver uma ativa. Não há proteção contra envio duplo: dois POSTs
idênticos criam dois registros.

## Endpoints e JSON

| Método e rota | Operation | Sucesso |
|---|---|---|
| GET /api/alunos/{alunoId}/restricoes | RestricoesRead | 200, array |
| POST /api/alunos/{alunoId}/restricoes | RestricoesManage | 201, registro completo |
| PUT /api/alunos/{alunoId}/restricoes/{id} | RestricoesManage | 200, registro completo |
| PUT /api/alunos/{alunoId}/restricoes/{id}/status | RestricoesManage | 200, registro completo |

POST e PUT de dados aceitam somente estes campos; `descricao` é opcional:

```json
{
  "categoria": "lesao",
  "grupo_muscular": "Ombros",
  "descricao": "Evitar carga acima da cabeça"
}
```

PUT de dados é completo: omitir `descricao` apaga o texto anterior. Ele nunca
altera `ativo`, portanto editar uma restrição inativa não a reativa. POST sempre
cria uma restrição ativa. Status aceita exatamente um booleano:

```json
{"ativo": false}
```

ADMIN e GESTOR recebem exatamente oito campos; IDs e datas são ilustrativos:

```json
{
  "id": 10,
  "aluno_id": 503,
  "categoria": "lesao",
  "grupo_muscular": "Ombros",
  "descricao": null,
  "ativo": true,
  "criado_em": "2026-12-01 19:00:00",
  "atualizado_em": "2026-12-01 19:00:00"
}
```

INSTRUTOR recebe, somente no GET, exatamente três campos:

```json
{"id": 10, "categoria": "lesao", "grupo_muscular": "Ombros"}
```

A listagem é ordenada por id crescente, sem filtros ou paginação. ADMIN e GESTOR
recebem ativas e inativas; INSTRUTOR recebe somente ativas. Um Aluno acessível
sem restrições visíveis retorna `[]`, inclusive para o Instrutor quando todas
estão inativas.

Não existem GET por id, PATCH, DELETE ou `/api/me/restricoes`. A desativação usa
a rota de status, que também reativa, e não remove dados.

## Autorização, vínculo e tenant

`RestricoesRead` e `RestricoesManage` ficam no fim do enum. A matriz passa de
5×26 para 5×28, e as 26 colunas anteriores permanecem intactas.

| Papel | RestricoesRead | RestricoesManage |
|---|---|---|
| ADMIN / GESTOR | Própria academia, registro completo | Própria academia |
| INSTRUTOR elegível | Alunos atualmente vinculados, projeção reduzida | 403 |
| INSTRUTOR inelegível | 403 | 403 |
| ALUNO / UNKNOWN | 403 | 403 |
| Sem sessão válida | 401 | 401 |

O Instrutor é resolvido por `instrutor.usuario_id` e pela academia autenticada,
como na TH-46. A consulta final repete vínculo, tenant, identidade e
elegibilidade. Uma mudança feita depois da resolução inicial já vale nela.
Aluno inexistente, externo ou não vinculado gera o mesmo 404. O acesso do
Instrutor não depende da elegibilidade atual do Aluno.

Nas escritas, um único UPDATE restringe id, Aluno roteado e tenant, e exige que
o Usuario autor pertença à academia autenticada. Restrição inexistente, externa
ou de outro Aluno gera 404. O papel do autor é validado pelo filtro, pelo
Controller e pelo Service; não é repetido no SQL das escritas.

## Elegibilidade e inatividade

POST exige Usuario do Aluno ativo, Perfil ativo com nome canônico Aluno e
Academia ativa. Aluno local inelegível gera 400. O INSERT repete essas condições.
Se elas mudarem após a pré-leitura, nenhuma linha é gravada e a resposta é 409.

PUT de dados e status não exigem Aluno elegível, para que dados incorretos possam
ser corrigidos ou desativados. As consultas também permanecem disponíveis
conforme o papel.

## Privacidade e auditoria

Restrições podem conter dados de saúde. A categoria também é sensível, por isso
o Instrutor só a recebe enquanto o vínculo com o Aluno existir.

- A consulta do Instrutor não seleciona a descrição no banco, e seu tipo de
  resultado não possui esse campo.
- Somente ADMIN e GESTOR recebem o registro completo. No Service, qualquer outro
  leitor autorizado segue pelo caminho reduzido.
- O módulo não escreve a descrição no log nem a inclui em mensagens de erro.
- Os handlers e o filtro de autenticação respondem com Cache-Control: no-store.
- A descrição deve conter somente o necessário. Ela não participa do filtro.

`criado_por_usuario_id` e `atualizado_por_usuario_id` vêm somente da sessão e não
são expostos pela API. Repetir os mesmos dados ou o mesmo status preserva o
último editor e `atualizado_em`. Uma alteração real atualiza ambos e preserva
criador e `criado_em`.

Essa auditoria não é um histórico. Não são guardadas versões anteriores nem
consultas realizadas. Retenção, exclusão e atendimento a pedidos do titular dos
dados precisam de uma definição da equipe, fora desta entrega.

## Contratos HTTP e erros

Escritas exigem application/json e aceitam charset=utf-8. O parser ECMA-404
rejeita chaves duplicadas, inclusive equivalentes por escape, raiz não objeto,
campos extras, comentários, trailing comma, JSON malformado e documentos
concatenados. Mantém o limite de profundidade do Drogon. As quatro rotas rejeitam
query não vazia. GET rejeita body não vazio e não exige Content-Type.

IDs de path exigem decimal positivo int64 com parsing completo por from_chars.
Respostas usam Json::Int64, sem double. Clientes JavaScript precisam preservar
valores acima de Number.MAX_SAFE_INTEGER.

| HTTP | Condição |
|---|---|
| 200 | Consulta, atualização ou status válido, inclusive repetição |
| 201 | Criação, inclusive de duplicata |
| 400 | Contrato ou domínio inválido, ou POST para Aluno local inelegível |
| 401 | Sessão inválida ou revogada, conforme a infraestrutura existente |
| 403 | Papel proibido ou especialização inelegível do Instrutor |
| 404 | Aluno ou restrição ausente, externo, de outro Aluno ou sem vínculo |
| 409 | POST cuja condição mudou após a pré-leitura, ou violação de FK na escrita |
| 500 | Outra falha de banco, inclusive CHECK, ou de conversão |

Autenticação e permissão do papel precedem a validação da entrada. A
especialização do Instrutor depende do banco e é verificada depois. Erros de
negócio usam `erro`; autenticação e autorização preservam `message`. HTTP não
expõe SQL, schema, paths internos ou credenciais. Erros SQLite inesperados não
são convertidos genericamente em 409.

## Concorrência

A listagem parte do Aluno com LEFT JOIN em uma única consulta. Nenhuma linha
significa Aluno inacessível; uma linha com restrição NULL significa lista vazia.
Para o Instrutor, `ativo=1` fica no JOIN, para não transformar um Aluno com todas
as restrições inativas em 404.

Cada mutação efetiva usa um único statement. Escritas válidas concorrentes sobre
os mesmos campos seguem a última efetivada, sem optimistic locking. PUT de dados
e status alteram campos de negócio diferentes, portanto uma edição atrasada não
reativa a restrição. POSTs concorrentes idênticos criam registros distintos.

## Uso pela TH-53 e pela TH-58

A TH-53 pode comparar `restricao_aluno.grupo_muscular` com
`exercicio.grupo_muscular` por igualdade exata, sem interpretar texto livre. A
consulta de referência, exercitada pela suíte, é:

```sql
SELECT x.id FROM exercicio x
WHERE x.academia_id = :academia AND EXISTS (
    SELECT 1 FROM restricao_aluno r
    JOIN aluno al ON al.id = r.aluno_id
    JOIN usuario u ON u.id = al.usuario_id
    WHERE r.aluno_id = :aluno AND r.ativo = 1
      AND r.grupo_muscular = x.grupo_muscular
      AND u.academia_id = x.academia_id);
```

A TH-53 deve considerar somente restrições ativas, exigir o mesmo tenant e usar
EXISTS, pois duplicatas são permitidas. A consulta acima não verifica a
existência do Aluno nem autoriza o ator: a TH-53 precisa fazer isso antes e
retornar 404 para Aluno inacessível.

**Resultado vazio significa "nenhuma incompatibilidade cadastrada", e não
"exercício seguro".** A interface e a API da TH-53 não devem apresentar a
ausência de resultados como liberação.

Na TH-58, espera-se que as incompatibilidades apoiem a decisão do Instrutor, que
vê categoria e grupo muscular sem a descrição. Elas sinalizam o que revisar e não
substituem a avaliação dele. A ausência de incompatibilidades também não deve
aprovar um treino automaticamente. Rotas, estados e regras de aprovação serão
definidos na própria TH-58.

## Limites conhecidos

- **Condições sem grupo muscular ficam fora da TH-47.** Condições gerais, como
  hipertensão, não podem ser representadas. Não se deve escolher um grupo falso
  para registrá-las: isso bloquearia exercícios sem relação com a condição e
  ocultaria a limitação real. Essas condições continuam exigindo avaliação fora
  do sistema. Suportá-las exigirá grupo opcional e revisão manual na TH-58.
- **O filtro atua por grupo muscular, não por exercício.** Uma restrição alcança
  todos os exercícios do grupo, inclusive os que seriam adequados.
- **Cada exercício possui um único grupo muscular.** O filtro não identifica
  músculos secundários nem articulações envolvidas.
- **Pares de escape JSON malformados podem mudar a descrição.** O JsonCpp combina
  um high surrogate com o escape `\u` seguinte sem verificar se ele é um low
  surrogate. Por exemplo, `"\ud800A"` é aceito e vira U+10041. O texto
  resultante é UTF-8 válido, por isso o Service não detecta a troca. O parser é
  o mesmo da TH-43, e uma correção deve abranger todos os módulos que o usam.
  Surrogates isolados no fim do texto são rejeitados.

## Testes e integração

`tests/restricao_aluno_integration.py` usa HTTP e sessões reais, configuração,
SQLite e log temporários, porta dinâmica e três conexões. As restrições dos
fluxos são criadas pela API, e a troca de vínculo também usa a API. SQL direto
fica para fixtures, constraints, mudanças de elegibilidade, datas e IDs
conhecidos, falhas controladas e conferência da persistência. O guard em finally
compara existência e SHA-256 do banco persistente.

A suíte cobre migration incremental com registros nas onze tabelas anteriores,
constraints, ciclo de vida, auditoria, papéis nas quatro rotas, vínculo, projeção
reduzida, tenant bidirecional com 404 indistinguível e Aluno inelegível. Também
cobre JSON e UTF-8 estritos, limites Unicode, int64, concorrência, a consulta de
referência da TH-53, erros seguros e ausência da descrição em erros e no log.

`tests/restricao_aluno_repository_tests.cpp` chama o Repository compilado. Uma
segunda conexão altera elegibilidade, tenant, vínculo e especialização após as
pré-leituras. É esse teste que comprova as condições repetidas no INSERT e na
consulta do Instrutor. Também verifica que uma falha de mapeamento chama somente
o callback de erro, uma única vez.

`tests/authorization_tests.cpp` relaciona as dimensões da matriz às listas de
papéis e operações com `static_assert`. Um switch sem default, com `-Wswitch`
tratado como erro, impede compilar o teste se uma nova Operation não for incluída.

CMake registra o novo Service e o novo teste Repository. Há oito CTests. O
workflow executa a nova suíte após AlunoTreino, totalizando 23 suítes Python.

Com MSYS2 UCRT64, dependências no PATH e PYTHONUTF8=1:

```sh
cmake -S . -B build
cmake -S tests -B build/security-tests
cmake --build build --parallel 2
cmake --build build/security-tests --parallel 2
ctest --test-dir build/security-tests --output-on-failure --no-tests=error
python -B tests/restricao_aluno_integration.py
```

## Validação local executada

Na branch `test/TH-47-implementacao-restricao-aluno`, sobre `341b215`, aplicação
e testes foram compilados do zero em uma cópia externa, em Release, com MSYS2
UCRT64 e as dependências vcpkg existentes, sem warnings do compilador. CTest
passou 8/8. Todas as 23 suítes Python registradas no CI passaram. A execução
remota do GitHub Actions não faz parte desta validação.

Contagens HTTP observadas: TH-43 514, TH-44 611, TH-45 625, TH-46 292 e TH-47 673.
Authorization passou 247 verificações; Aluno 147; Instrutor 155; Aluno-Instrutor
212. Esses números descrevem esta execução, não contagens permanentes.

A campanha de mutação ocorreu somente em cópia externa e detectou 22/22
variantes: 15 pela suíte HTTP, cinco pelo teste Repository e duas por erro de
compilação do teste de autorização. Com o código restaurado, build, CTest e a
suíte da TH-47 voltaram a passar.

Uma revisão independente encontrou 0 BLOCKER, 0 IMPORTANT e 2 MINOR. A lacuna de
teste do 409 no POST foi coberta. O tratamento de pares de escape malformados
foi documentado em Limites conhecidos. Na revisão, duas variantes sem efeito nos
fluxos HTTP normais não foram detectadas pelos testes: remover a segunda
autorização do Service na criação e mover o callback de sucesso para dentro do
try. Esses dois pontos foram conferidos por leitura.

O banco persistente não foi aberto pela aplicação nem pelos testes e não foi
migrado. Seu SHA-256 permaneceu igual antes e depois:

```text
F276011F537327C19DBDBA859459B6CE86AD84F0CACE61A2121BEC2D38A56542
```

## Fora de escopo

Esta entrega não implementa telas, consulta pelo próprio Aluno, escrita pelo
Instrutor, filtro da TH-53, aprovação da TH-58, condições sem grupo muscular,
associação com exercícios específicos, histórico de versões ou de consultas,
política de retenção e proteção contra envio duplo.
