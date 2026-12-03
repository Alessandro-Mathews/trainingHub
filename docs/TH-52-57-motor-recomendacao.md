# TH-52 a TH-57 — Motor de Recomendação de Treinos

## Objetivo e arquitetura

O motor é o componente computacional avançado do TrainingHub. A partir dos
parâmetros informados por um ADMIN, GESTOR ou Instrutor vinculado, ele propõe
uma divisão semanal de treino para um Aluno. A proposta respeita as restrições
ativas da TH-47 e usa os exercícios ativos da academia (TH-43).

O resultado é só uma **proposta**: nada é gravado. A aprovação pelo Instrutor,
a criação do treino e a tela ficam para as TH-58, TH-59 e TH-60.

| TH | Entrega | Arquivos |
|---|---|---|
| TH-52 | Modelo da recomendação | `optimization/RecomendacaoModelo.{h,cpp}` |
| TH-53 | Filtro de exercícios incompatíveis | `optimization/FiltroExercicios.{h,cpp}` |
| TH-54 | Combinações de grupos por dia | `optimization/CombinacoesGrupos.{h,cpp}` |
| TH-55 | Distribuição dos exercícios por dias | `optimization/DistribuicaoDias.{h,cpp}` |
| TH-56 | Pontuação | `optimization/PontuacaoRecomendacao.{h,cpp}` |
| TH-57 | Seleção da melhor e rota da API | `optimization/MotorRecomendacao.{h,cpp}`, Controller, Service e Repository `Recomendacao*` |

Os arquivos de `include/traininghub/optimization/` e `src/optimization/` são
funções puras, sem Drogon nem SQLite. Por isso o CTest `motor_recomendacao`
consegue testá-los sem servidor e sem banco.

A integração segue o padrão do projeto:
AuthenticationFilter → `RecomendacaoController` → `RecomendacaoService` →
`RecomendacaoRepository` → SQLite. O Service chama o motor depois de carregar
os dados.

## Migration

Nenhuma. O motor calcula cada recomendação no momento do pedido e lê somente
as tabelas existentes (001–013).

## Entrada

Body de `POST /api/alunos/{alunoId}/recomendacao-treino`:

```json
{ "dias_por_semana": 3, "exercicios_por_dia": 4, "grupos_alvo": ["Peitoral", "Costas"] }
```

| Campo | Regra |
|---|---|
| dias_por_semana | inteiro de 1 a 6 |
| exercicios_por_dia | inteiro de 1 a 10 |
| grupos_alvo | opcional; array de 1 a 11 grupos canônicos da TH-43, sem repetição, comparação exata. Omitido, vale os onze. |

Do banco, em um único statement (um snapshot):

- a elegibilidade do Aluno;
- os exercícios **ativos** da academia (id, nome, grupo);
- os grupos das restrições **ativas** do Aluno, sem repetição.

A regra das restrições é a da consulta de referência da TH-47: só as ativas,
igualdade exata de grupo e mesmo tenant. A descrição e a categoria não são lidas.

A prescrição sugerida é fixa: 3 séries, 12 repetições e 60 s de descanso. O
Instrutor ajusta esses valores no rascunho, **antes** da aprovação, pelas rotas da
TH-58 (`docs/TH-58-aprovacao-recomendacao.md`). Depois de aprovado, o treino
gerado segue as rotas normais da TH-45.

## Algoritmo

O pipeline é filtro → combinações → distribuição → pontuação → seleção. Todos os
passos são determinísticos: a mesma entrada produz sempre o mesmo resultado, em
qualquer ordem de leitura do banco.

### TH-53 — Filtro

Um exercício é **incompatível** quando o grupo muscular dele tem restrição ativa.
Ele é excluído mesmo que o grupo esteja fora de `grupos_alvo`, e entra na
contagem `exercicios_incompativeis`. Dos que restam, ficam só os de grupos-alvo.

O conjunto **G′** reúne os grupos-alvo não restritos que têm ao menos um
exercício compatível. Os exercícios ficam ordenados por (grupo canônico, id).

**Resultado vazio significa "nenhuma incompatibilidade cadastrada", e não
"exercício seguro".** Por isso toda resposta traz o campo `aviso` com esse
texto, inclusive quando `grupos_restritos` está vazio.

### TH-54 — Combinações de grupos musculares por dia

A TH-54 combina **grupos musculares**, e não exercícios. A combinação é feita
primeiro; os exercícios são distribuídos depois, na TH-55.

Uma combinação é uma **partição de G′ em D dias** (D = `dias_por_semana`):

- cada grupo vai para exatamente um dia;
- todo dia recebe ao menos um grupo;
- o número de grupos por dia difere em no máximo 1 (partição equilibrada).

Os dias ainda não têm rótulo nesta etapa, então {A,B}{C} e {C}{A,B} são a mesma
combinação. A enumeração usa a forma canônica (*restricted growth string*): o
grupo i entra em um bloco já aberto ou abre o próximo. Isso gera cada partição
uma única vez, em ordem lexicográfica, sem simetrias.

**Complexidade.** Com n = |G′| grupos e D dias, o número de partições
equilibradas é

```
n! / ( ∏ tamanho_i!  ×  ∏ (quantidade de blocos de mesmo tamanho)! )
```

Com os onze grupos canônicos:

| D | Formato | Combinações |
|---|---|---|
| 1 | 11 | 1 |
| 2 | 6+5 | 462 |
| 3 | 4+4+3 | 5.775 |
| 4 | 3+3+3+2 | 15.400 |
| 5 | 3+2+2+2+2 | **17.325** |
| 6 | 2+2+2+2+2+1 | 10.395 |

O pior caso é **17.325**, com n = 11 e D = 5. O CTest confere que nenhum
n ≤ 11 com D ≤ 6 passa disso. Cada combinação custa O(D × E) na distribuição e
na pontuação, com E ≤ 10, então o pior caso fica perto de 10⁶ operações simples.

O teto `LIMITE_COMBINACOES = 20000` é só uma proteção. Como ele fica acima do
pior caso, a enumeração nunca é cortada com os grupos canônicos. A busca é
**exaustiva**: toda combinação equilibrada possível é avaliada, e a escolhida é
a melhor segundo a pontuação. A resposta informa `combinacoes_avaliadas`.

### TH-55 — Distribuição por dias

Para cada combinação:

1. **Ordem dos dias.** O dia 1 é o bloco que contém o menor grupo canônico. Cada
   dia seguinte é o bloco restante com menos famílias em comum com o dia anterior;
   no empate, vale o primeiro bloco. Essa ordenação é uma heurística gulosa e
   determinística. Ela não testa todas as permutações de dias.
2. **Exercícios.** Cada dia recebe até E exercícios, em rodízio entre os grupos
   do dia (ordem canônica), sempre o próximo id crescente do grupo. Um dia só fica
   com menos de E exercícios quando os grupos dele não têm exercícios suficientes.

Como cada grupo está em um único dia, nenhum exercício se repete na semana. Isso
também atende ao `UNIQUE(treino_id, exercicio_id)` da TH-45 quando a TH-58
transformar a proposta em um treino só.

Famílias usadas na ordenação e na pontuação:

| Família | Grupos |
|---|---|
| Empurrar | Peitoral, Ombros, Tríceps |
| Puxar | Costas, Bíceps, Antebraços |
| Pernas | Quadríceps, Posteriores de coxa, Glúteos, Panturrilhas |
| Core (neutra) | Abdômen |

### TH-56 — Pontuação

Todos os critérios são inteiros, o que deixa a comparação exata:

| Critério | Cálculo | Peso |
|---|---|---|
| cobertura | grupos de G′ que receberam ao menos um exercício | +10 cada |
| preenchimento | vagas preenchidas, no máximo D × E | +5 cada |
| equilibrio | (dia com mais exercícios − dia com menos) | −3 por unidade |
| sinergia | pares de grupos da mesma família no mesmo dia | +4 por par |
| recuperacao | famílias repetidas em dias consecutivos | −8 por família |

Core não soma sinergia nem gera penalidade de recuperação. A pontuação é a soma
dos cinco critérios, e a resposta mostra cada um deles.

### TH-57 — Seleção

Vence a maior pontuação total. No empate, vence a combinação que aparece antes
na ordem canônica da TH-54. A seleção roda em fluxo: guarda só o melhor
candidato até o momento e não materializa as 17.325 combinações.

Sem recomendação possível, a resposta traz `recomendacao: null` e um `motivo`:

- `SEM_EXERCICIOS_COMPATIVEIS`: G′ ficou vazio;
- `GRUPOS_INSUFICIENTES`: |G′| < D, então não há como dar ao menos um grupo a cada dia.

## API

`POST /api/alunos/{alunoId}/recomendacao-treino`, Operation `RecomendacoesGerar`.
A rota não grava nada; usa POST por causa do body JSON estrito.

| Papel | Acesso |
|---|---|
| ADMIN / GESTOR | Alunos da própria academia |
| INSTRUTOR elegível | Somente Alunos com vínculo atual |
| Perfil Instrutor sem cadastro em `instrutor`, ou inelegível | 403 |
| ALUNO / UNKNOWN | 403 |
| Sem sessão válida | 401 |

O Instrutor é resolvido por `instrutor.usuario_id` e pela academia da sessão,
como na TH-46. O statement de leitura repete tenant, vínculo, identidade e
elegibilidade do Instrutor, então uma mudança depois da resolução já vale.
`RecomendacoesGerar` fica no fim do enum, e a matriz de
`tests/authorization_tests.cpp` passa de 5×28 para 5×29.

Resposta 200 (valores ilustrativos):

```json
{
  "aluno_id": 503,
  "parametros": { "dias_por_semana": 3, "exercicios_por_dia": 4, "grupos_alvo": ["Peitoral", "..."] },
  "grupos_restritos": ["Ombros"],
  "exercicios_incompativeis": 2,
  "combinacoes_avaliadas": 2100,
  "aviso": "Recomendacao sujeita a revisao do Instrutor. A ausencia de restricoes cadastradas nao significa que os exercicios sejam seguros para o Aluno.",
  "motivo": null,
  "recomendacao": {
    "pontuacao": 168,
    "criterios": { "cobertura": 100, "preenchimento": 60, "equilibrio": 0, "sinergia": 16, "recuperacao": -8 },
    "dias": [
      {
        "dia": 1,
        "grupos": ["Peitoral", "Tríceps", "Abdômen"],
        "exercicios": [
          { "exercicio_id": 11, "nome": "Supino", "grupo_muscular": "Peitoral",
            "series": 3, "repeticoes": 12, "descanso_segundos": 60, "ordem": 101 }
        ]
      }
    ]
  }
}
```

`grupos_restritos` mostra só os grupos, na ordem canônica. Categoria e descrição
das restrições nunca aparecem, nem para ADMIN/GESTOR. O Instrutor vinculado já
vê os grupos pela projeção reduzida da TH-47. IDs usam `Json::Int64`.

| HTTP | Condição |
|---|---|
| 200 | Recomendação calculada, inclusive com `recomendacao: null` e `motivo` |
| 400 | JSON, content-type, query, path ou domínio inválido; Aluno inelegível |
| 401 | Sessão ausente ou inválida |
| 403 | Papel proibido, ou perfil Instrutor sem cadastro em `instrutor` ou inelegível |
| 404 | Aluno inexistente, de outra academia ou sem vínculo com o Instrutor |
| 500 | Falha inesperada de banco ou do motor |

409 não é usado, porque a rota não escreve. Autenticação e papel vêm antes da
validação do body. O Aluno inelegível só gera 400 depois de confirmado o acesso
a ele, então um Aluno inacessível sempre responde 404. A resposta tem
`Cache-Control: no-store`.

JSON estrito, como nas outras rotas: `application/json`, ECMA-404,
`rejectDupKeys`, `stackLimit`, raiz objeto, sem campos extras, sem query. Os
inteiros precisam ser inteiros JSON (`3.0`, `"3"` e `true` são rejeitados).

## Uso pela TH-58 — um treino com a ordem indicando o dia

A TH-46 permite um único treino atual por Aluno, e `treino_exercicio` não tem
coluna de dia. Para não mudar esses contratos, a proposta já sai com a ordem
que a TH-58 vai gravar:

```
ordem = dia × 100 + posição      (101, 102, …, 201, 202, …, 601, …)
```

A TH-45 só exige `ordem` int64 > 0 (`migrations/011_treino_exercicio.sql` e
`TreinoExercicioService.cpp`). Não há teto, gaps são permitidos, e por isso
601 em diante funciona. Com E ≤ 10, a posição nunca chega a 100.

**Regra de interpretação:** um treino só é lido como dividido por dias se
**todas** as ordens dele forem ≥ 101. Nesse caso o dia é `ordem / 100`
(divisão inteira) e a posição é `ordem % 100`. Se qualquer ordem for menor que
101, o treino é uma lista simples na ordem crescente. Assim os treinos manuais
com 1, 2, 3… continuam funcionando como hoje. A TH-59 deve aplicar essa regra
ao exibir o treino.

A ausência de restrições não aprova nada automaticamente. A TH-58 deve exigir a
decisão do Instrutor.

## Limites conhecidos

- **Ordem 400 × 403 para o Instrutor.** O cadastro em `instrutor` só é resolvido
  depois da validação do body. Um usuário de perfil Instrutor sem esse cadastro
  que envie body inválido recebe 400, e não 403. Nenhum dado vaza; é o mesmo
  comportamento da TH-47.

- **Cada grupo aparece em um só dia.** O motor não gera treinos *full body* nem
  divisões que repitam um grupo na semana. Com D dias e |G′| grupos, cada grupo
  é treinado uma vez por semana.
- **Ordem dos dias por heurística.** A busca é exaustiva sobre as combinações, mas
  a ordem dos dias dentro de cada combinação é gulosa. Uma permutação diferente
  poderia, em alguns casos, ter menos sobreposição de famílias.
- **Prescrição fixa.** Séries, repetições e descanso não variam com o objetivo do
  Aluno.
- **Filtro por grupo, não por exercício**, e só pelo grupo principal do exercício.
  Valem os limites da TH-47: músculos secundários, articulações e condições sem
  grupo muscular ficam de fora.
- **Exercícios escolhidos por id.** Dentro de um grupo, o motor pega os menores
  ids. Não há critério de dificuldade ou equipamento.
- **Sem persistência.** Uma recomendação calculada não fica guardada. Se exercícios
  ou restrições mudarem, um novo cálculo pode dar outro resultado.

## Testes

- `tests/motor_recomendacao/` (CTest `motor_recomendacao`), um arquivo por TH:
  filtro (restrições, ordem, comparação exata), combinações (contagens exatas da
  tabela acima, pior caso 17.325, unicidade, limite), distribuição (rodízio, ordem
  gulosa, dia incompleto, sem repetição), pontuação (valores calculados à mão) e
  seleção (empate, validação, motivos, busca exaustiva conferida contra uma
  seleção independente, determinismo, `ordem = dia × 100 + posição`).
- `tests/recomendacao_repository_tests.cpp` (CTest `recomendacao_repository`):
  Repository compilado com SQLite real, tenant, vínculo e identidade do
  Instrutor, mudanças por uma segunda conexão, exercícios e restrições ativas,
  int64 máximo e falha de banco.
- `tests/authorization_tests.cpp`: matriz 5×29.
- `tests/recomendacao_integration.py`: servidor real com SQLite temporário, restrição
  criada pela API da TH-47, os quatro papéis, vínculo, tenant com 404
  indistinguível, Aluno inelegível, motivos, limites, JSON estrito, int64 acima de
  2^53, ausência de escrita, descrição da restrição nunca exposta, erro 500 seguro
  e guard de SHA-256 do banco persistente.

## Build local (vcpkg)

Configure sempre com o vcpkg em **modo clássico**, como a worktree principal:

```sh
cmake -S . -B build -G Ninja -DCMAKE_BUILD_TYPE=Release \
  -DCMAKE_TOOLCHAIN_FILE=C:/Projetos/vcpkg/scripts/buildsystems/vcpkg.cmake \
  -DVCPKG_TARGET_TRIPLET=x64-mingw-dynamic -DVCPKG_MANIFEST_MODE=OFF
cmake -S tests -B build/security-tests <mesmas opções>
```

**Incidente durante esta entrega.** Um configure feito sem
`-DVCPKG_MANIFEST_MODE=OFF`, mas com `VCPKG_INSTALLED_DIR=C:/Projetos/vcpkg/installed`,
fez o vcpkg rodar em modo manifest sobre a árvore compartilhada. Ele removeu e
tentou recompilar Drogon, trantor, openssl, jsoncpp, c-ares, brotli, argon2,
sqlite3 e zlib. O openssl falhou porque o build foi disparado pelo Git Bash
(`perl ... child_copy: cygheap read copy failed`). Uma segunda tentativa, em modo
clássico pelo PowerShell, com somente o MSYS2 UCRT64 no PATH, no mesmo checkout
do vcpkg (`e456309`, baseline do `vcpkg.json` e do CI) e com o port do Drogon
1.9.13, reinstalou brotli, c-ares e jsoncpp. O openssl falhou de novo com o mesmo
erro de fork (`make ... child_copy: cygheap read copy failed`). Até o fechamento
desta entrega, openssl, trantor e Drogon continuavam ausentes da árvore
compartilhada, e o ambiente estava sendo investigado à parte. Para não repetir:

- não use `VCPKG_INSTALLED_DIR` apontando para `C:/Projetos/vcpkg/installed` com o modo manifest ativo;
- não rode build do vcpkg pelo Git Bash.

## Validação

**Ainda não executada.** O build local ficou bloqueado durante esta entrega
(veja "Build local"), então nada desta TH foi compilado nem testado na máquina
de desenvolvimento. A validação do build, do CTest (10 testes) e das 24 suítes
Python fica a cargo do GitHub Actions no PR. Esta seção deve ser atualizada com
o resultado do CI antes do merge.

Revisão independente (só leitura, sem compilar): 2 BLOCKER, 0 IMPORTANT e
5 MINOR. Os dois BLOCKER foram corrigidos: uma conversão de `std::optional` para
`bool` que não compilava no teste de Repository, e uma asserção da suíte HTTP que
procurava a descrição da restrição na resposta 201 da própria API da TH-47.
Os MINOR ficaram registrados neste documento:

- o termo "Instrutor sem especialização" foi trocado por "perfil Instrutor sem
  cadastro em `instrutor`";
- a ordem 400 × 403 está em Limites conhecidos;
- a suíte HTTP não desativa uma restrição pela API nem desativa o Instrutor. Os
  dois casos são cobertos só pelo teste de Repository;
- o incidente do vcpkg ficou neste documento por pedido do usuário, mas a
  revisão sugere levá-lo para o Manual Técnico;
- esta seção de validação ainda depende do CI.

## Fora de escopo

Aprovação, persistência e estados da recomendação (TH-58), tela (TH-59), bateria
ampliada do motor (TH-60), prescrição variável, treinos full body, critérios por
exercício e condições sem grupo muscular.
