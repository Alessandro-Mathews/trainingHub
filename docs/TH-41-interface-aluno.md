# TH-41 — Consulta das próprias matrículas pelo Aluno

## Escopo e autorização

A seção `#minhas-matriculas` apresenta o histórico completo do Aluno autenticado.
Cada matrícula possui um card próprio, inclusive contratações repetidas do mesmo
plano e múltiplas matrículas ATIVAS. Não existem ações de contratação, edição,
cancelamento, pagamento ou consulta de colegas nesta área.

`MatriculasSelfRead` foi acrescentada ao final do enum de operações, preservando
os valores anteriores. Somente ALUNO recebe essa permissão. ADMIN, GESTOR,
INSTRUTOR e UNKNOWN não recebem acesso ao endpoint self-service.
`MatriculasRead` e `MatriculasManage` mantêm a matriz administrativa anterior.

## Contrato HTTP e identidade

`GET /api/me/matriculas` exige sessão válida e `MatriculasSelfRead`. Não recebe
ID no caminho, query ou body. Query e body retornam 400 para o Aluno autorizado.
O navegador não envia `usuario_id`, `aluno_id` ou `academia_id` para resolver
propriedade. A resposta JSON usa `Cache-Control: no-store`.

O Controller valida o contrato de leitura. O Service exige a nova operação e
entrega ao Repository apenas o usuário e a academia do `ValidatedAuthContext`.
Uma única consulta SQL resolve `Usuario.id → Aluno.usuario_id → Matricula.aluno_id`,
limitada por `u.id` e `u.academia_id`. O relacionamento também exige consistência
entre os tenants de Usuario, Matricula e Plano. Não há coleção ampla filtrada no
frontend, consultas por matrícula ou uso de `Usuario.id` como `Aluno.id`.

| Resultado | HTTP | Comportamento da interface |
| --- | --- | --- |
| Aluno existente com histórico | 200 | Todos os cards, em ordem crescente de `Matricula.id` |
| Aluno existente sem matrículas | 200, `[]` | “Você ainda não possui matrículas.” |
| Usuário ALUNO sem registro em Aluno | 404 | Cadastro indisponível; não apresenta empty |
| Query ou body | 400 | Erro de consulta com possibilidade de nova tentativa |
| Sessão ausente ou invalidada | 401 | Limpa o estado e redireciona para login |
| Papel sem autorização | 403 | Área indisponível |
| Falha interna | 500 | Mensagem segura, sem SQL, caminho ou detalhes internos |
| Rede, timeout ou resposta incompatível | Erro local | Feedback explícito e nova tentativa |

O array usa os mesmos 12 campos públicos das matrículas administrativas:
`id`, `academia_id`, `aluno_id`, `plano_id`, `nome_plano_contratado`,
`valor_contratado_centavos`, `duracao_contratada_dias`, `data_inicio`, `data_fim`,
`criado_em`, `cancelado_em` e `situacao`.

## Role e navegação

`GET /api/auth/me` acrescenta `role` canônica: ADMIN, GESTOR, INSTRUTOR ou ALUNO.
O valor vem do contexto autenticado revalidado pelo backend. O login preserva
seu contrato de três IDs; não acrescenta role à resposta de login.
`app.js` exige role válida antes de inicializar o painel. Não deduz papel por
`perfilId`, nome digitado ou IDs fixos. A role orienta a navegação; as permissões
continuam sendo impostas pelo backend.

ALUNO entra em `#minhas-matriculas`. Hashes administrativos são normalizados
para essa seção. Links administrativos ficam ocultos e os módulos administrativos
não são inicializados para esse papel. A consulta da área usa somente
`GET /api/me/matriculas`, sem consultar Plano, Aluno, Usuario ou outras coleções.
ADMIN/GESTOR preservam a área administrativa; os demais papéis preservam o fluxo
anterior e continuam sujeitos à autorização do servidor.

## Histórico e representação exata

Os cards usam nome, preço e duração contratados no snapshot da matrícula.
Alterar ou desativar o Plano atual não substitui o histórico contratado.
A situação ATIVA, INATIVA ou CANCELADA vem exclusivamente do servidor, com o
mesmo classificador temporal administrativo. O browser não recalcula vigência.

IDs, centavos e dias permanecem strings decimais exatas no JavaScript, usando os
parsers existentes de `api.js`. `BigInt` verifica a ordenação dos IDs sem perda
acima de `Number.MAX_SAFE_INTEGER`. A apresentação monetária reutiliza
`formatarValor`; zero e limites int64 mantêm precisão. Não há conversão desses
inteiros para `Number`.

Datas reutilizam `formatMatriculaDate`, com segundos e indicação UTC explícita.
O módulo não usa `new Date`, `Date.parse`, timezone local ou relógio do cliente.
Exibe início, fim, criação e cancelamento quando presente.

## Estado, segurança e acessibilidade

O módulo possui loading, contador, empty, erro e nova tentativa. Loading usa
spinner, texto e `aria-busy`, desabilitando os controles enquanto a consulta está
pendente. Uma resposta inválida não se transforma em histórico vazio.

Cada leitura captura a geração e a identidade do contexto. Reset, saída, logout,
nova sessão e uma leitura posterior invalidam respostas antigas, inclusive erros
401 antigos. A validação ocorre antes de renderizar, tratar erros ou alterar os
controles. A navegação não duplica uma leitura que já esteja em andamento.

Nome e demais dados são inseridos com `textContent` e nós DOM. Não há HTML remoto
interpolado. Cards usam lista, `article`, título associado e `dl`/`dt`/`dd`.
Situação possui texto, sem depender apenas de cor. Navegação mantém título da
página, foco no conteúdo, offcanvas e controles operáveis por teclado. Botões
possuem alvo mínimo de 44px. A grade quebra nomes longos sem overflow global.

## Testes e execução

Com a aplicação e os testes C++ compilados, execute no ambiente UCRT64:

```sh
ctest --test-dir build/security-tests --output-on-failure --no-tests=error
python tests/minhas_matriculas_integration.py
python tests/minhas_matriculas_interface.py
python tests/interface_web.py --browser
```

A suíte backend executa 104 verificações HTTP reais com SQLite temporário:
matriz de papéis, revalidação da sessão, rejeição de IDs/query/body, identidade
distinta de Aluno, isolamento entre colegas e academias, relacionamentos
inconsistentes, empty versus 404, múltiplas ATIVAS, snapshot, situações, int64 e
falhas seguras. Compara os dados para comprovar ausência de escrita no domínio.

A suíte frontend executa 905 assertions JavaScript/DOM sobre o módulo e sua
integração com `app.js`: navegação por role, somente GET próprio, estados e erros,
int64/UTC, XSS, cards semânticos, leituras concorrentes e respostas antigas após
reset/logout/troca de sessão. Essa suíte não substitui a validação visual.

O harness Chrome existente inclui login real como Aluno, cards próprios,
múltiplas ATIVAS, cancelamento histórico, snapshot após alteração do catálogo,
precisão monetária, XSS, atualização por teclado, hash administrativo, logout
durante leitura pendente, nova sessão vazia e retorno ao administrador. Verifica
1440, 1024, 768 e 375px e salva capturas em `build/th21-screenshots`.

As duas suítes novas preservam o banco de desenvolvimento em `finally`, tanto
quando existe quanto quando não existe. Também foram executadas em uma cópia
limpa sem `data/traininghub.db`, mantendo o arquivo ausente. Os testes não usam
o banco persistente como fixture.

CI inclui o frontend TH-41 após TH-40 e o backend TH-41 após a integração de
Matrícula, mantendo as regressões existentes. Chrome continua sendo a validação
local opcional já oferecida pelo harness. A execução remota do GitHub Actions
depende de publicação posterior, fora desta entrega sem commit ou push.

## Limites e revisão

Não houve alteração de model, schema, migration, CMake ou transporte `api.js`.
A lista nominal autorizada contém quatro arquivos novos e 22 modificados,
totalizando 26; a soma de 27 indicada no pedido não corresponde à lista nominal.
Não foi incluído arquivo adicional para completar essa contagem.

Paginação, detalhes de colegas, novas ações de escrita, financeiro e cobrança
permanecem fora do escopo. Staging deve permanecer vazio para a revisão final
antes do commit.
