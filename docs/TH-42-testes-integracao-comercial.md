# TH-42 — Testes de integração dos módulos comerciais

## Objetivo e escopo

A TH-42 complementa as suítes existentes de Plano, Matrícula e lifecycle para
fechar cinco lacunas da auditoria da base
`111e68cccbf44e43247bb6197744b7fadc4cc411`, após o merge da TH-41.
Os critérios são CRUD/regras de Planos, criação de Matrícula, cancelamento,
validações, autorização, isolamento entre academias, cenários inválidos e banco
isolado. As matrizes anteriores continuam nas suítes responsáveis.

Não existe uma nova suíte `comercial_integration.py`. A entrega modifica somente
`tests/plano_integration.py`, `tests/matricula_integration.py` e
`tests/matricula_ciclo_vida_tests.cpp`, além deste documento. Não altera produção,
interface, permissões, contratos, migrations, CMake ou workflow.

## Infraestrutura e categorias de prova

As suítes Python de domínio iniciam a aplicação real e exercitam o caminho
HTTP → Controller → Service → Repository → SQLite. Cada execução possui
`TemporaryDirectory`, banco SQLite e configuração próprios, porta dinâmica em
127.0.0.1 e sessões autenticadas reais. O filename do banco é absoluto; o servidor
carrega a configuração a partir do diretório temporário. O teardown encerra e
aguarda o processo, usando kill como fallback, e remove os arquivos temporários.

O executável C++ existente `matricula_ciclo_vida_tests` combina oito casos
determinísticos do classificador do Service com integrações do Repository usando
SQLite `:memory:`. As guardas de criação novas aplicam as migrations reais
001–008, usam uma conexão e aguardam callbacks com limite de cinco segundos.
O leitor da fixture ignora comentários de linha antes de separar os statements,
incluindo o comentário com ponto e vírgula da migration 002.

Esses testes C++ não são provas HTTP. Testes DOM e Chrome também não substituem
as integrações backend. TH-39 e TH-40 possuem partes DOM e HTTP reais separadas;
TH-41 possui uma suíte backend própria e uma suíte DOM própria.

## Cinco lacunas fechadas

### 1. Ciclo comercial iniciado pela API de Plano

Em `matricula_integration.py`, uma sessão GESTOR cria um Plano por
`POST /api/planos`. O teste resolve o Aluno proprietário pelo `usuario_id`
retornado no contexto autenticado e pela coleção administrativa de Alunos.
Exige que `Usuario.id` e `Aluno.id` sejam diferentes. O Plano e as Matrículas
usam os IDs retornados pela API.

O fluxo cria uma Matrícula, verifica snapshot, persistência e situação ATIVA,
consulta detalhe/coleção/histórico administrativo e confirma a mesma Matrícula
em `GET /api/me/matriculas` com a sessão ALUNO. Depois do cancelamento
administrativo, o mesmo registro aparece como CANCELADA nas duas áreas.

O teste principal anterior de edição/inativação de Plano e imutabilidade do
snapshot permanece intacto. O novo fluxo comprova os termos do Plano criado
pela API e sua preservação durante o cancelamento, sem copiar essa matriz.

### 2. Cancelamento sem efeitos colaterais

O fluxo cria uma segunda Matrícula ATIVA para o mesmo Aluno e o mesmo Plano.
Antes do cancelamento, captura explicitamente:

- o DTO do Plano relacionado e o catálogo completo no SQLite;
- a outra Matrícula e todas as linhas de Matrícula exceto o alvo;
- os Planos e Matrículas do tenant B;
- o Plano e uma Matrícula de B por HTTP;
- o histórico completo retornado ao Aluno proprietário.

Depois, exige que somente o registro alvo passe a CANCELADA. Os campos
anteriores da contratação, incluindo `data_fim` e snapshot, ficam iguais.
DTOs e linhas de controle permanecem idênticos. No histórico self-service, a
única substituição permitida é o alvo pela sua versão cancelada.

As provas anteriores de cancelamento terminal, matrícula futura/vencida e
concorrência permanecem. Duas tentativas concorrentes continuam produzindo
exatamente um 200 e um 409.

### 3. Contratos lexicais de Plano

Em `plano_integration.py`, payloads literais em bytes enviam `1e2` separadamente
em `valor_centavos` e `duracao_dias`, tanto no POST quanto no PUT. Todos retornam
400. Snapshots da tabela comprovam que nenhuma linha foi criada ou alterada.
Os tokens não passam por `json.dumps`, que poderia mudar sua representação.

Payloads literais também caracterizam chaves duplicadas em POST e PUT de dados,
e em `PUT /api/planos/{id}/status`. A resposta, a leitura posterior e a
persistência usam o último valor. Campos imutáveis e campos fora da alteração
de status permanecem preservados.

**Limitação contratual:** Plano atualmente usa parser permissivo para chaves
JSON duplicadas e considera o último valor. A TH-42 caracteriza esse
comportamento; não recomenda nem altera essa política. Uma futura rejeição de
duplicatas deve ser tratada como mudança funcional separada. Matrícula mantém
sua rejeição explícita de chaves duplicadas e o teste HTTP anterior dessa regra.

### 4. Revogação da Academia nos endpoints comerciais

Cada suíte HTTP cria uma sessão dedicada, inativa sua Academia após o login e
envia um POST comercial válido. `POST /api/planos` e `POST /api/matriculas`
retornam 401 pelo AuthenticationFilter real. A tabela correspondente deve
permanecer igual ao snapshot anterior. A Academia é restaurada em `finally`.

A suíte de Plano também prova que restaurar a Academia não recupera a sessão
revogada; um novo login permite uma criação válida. As sessões utilizadas pelos
demais cenários não são substituídas pela sessão dedicada.

### 5. Elegibilidade no instante efetivo da criação

O C++ acrescenta uma fixture completa de criação no mesmo executável existente.
Antes de cada negativa, `Repository::verificarCriacao` precisa retornar todos os
requisitos elegíveis. O teste guarda esse resultado, altera um requisito e chama
`Repository::criar` com o nome de Perfil obtido na pré-leitura.

| Alteração entre pré-leitura e escrita | Resultado exigido |
|---|---|
| Plano fica inativo | Retorno vazio e quantidade de Matrículas inalterada |
| Usuario do Aluno fica inativo | Retorno vazio e quantidade inalterada |
| Perfil fica inativo | Retorno vazio e quantidade inalterada |
| Nome do Perfil deixa de ser `Aluno` | Retorno vazio e quantidade inalterada |
| Academia fica inativa | Retorno vazio e quantidade inalterada |

Existem controles positivos antes e depois das cinco negativas. A criação
elegível precisa persistir; as duas inserções possuem IDs distintos. O primeiro
controle também verifica identidade e snapshot. Assim, retorno vazio causado
por uma fixture quebrada não basta para aprovar o teste.

## Matriz Jira → testes

| Critério | Testes e comportamento comprovado |
|---|---|
| CRUD/regras de Planos | `plano_integration.py`: criar, listar, consultar, editar, ativar/desativar, nome/descrição, valores/duração int64, UNIQUE e contratos lexicais |
| Criação de Matrícula | `matricula_integration.py`: criação HTTP, snapshot, vigência e ciclo iniciado por Plano HTTP; C++: elegibilidade efetiva |
| Cancelamento | `matricula_integration.py`: transição, terminalidade, concorrência e controles sem efeitos colaterais; C++: limites temporais e escrita condicionada |
| Validações | Matrizes preservadas de Plano/Matrícula; novos payloads científicos literais e caracterização de duplicatas |
| Autorização | Matrizes HTTP existentes para ADMIN/GESTOR/INSTRUTOR/ALUNO/UNKNOWN; revogação direta nos POSTs comerciais |
| Isolamento entre academias | Negativas bidirecionais existentes; comparação explícita do tenant B durante o novo ciclo |
| Cenários inválidos | Contratos, tipos, elegibilidade, recursos externos, lifecycle, erros seguros e cinco complementos TH-42 |
| Banco isolado | Fixtures temporárias e `:memory:`, teardown, guards SHA/existência e execução com banco persistente existente/ausente |

`minhas_matriculas_integration.py` permanece como regressão da TH-41 para
propriedade, colega do mesmo tenant, cross-tenant, role em `/api/auth/me`,
`MatriculasSelfRead`, revalidação, histórico e int64. O novo ciclo apenas fecha
a observação self-service de escritas administrativas reais.

## Força das assertions diante de mutações

| Mutação hipotética | Assertion que deve falhar |
|---|---|
| Remover Plano ativo do INSERT | Negativa C++ de Plano: retorno vazio e COUNT inalterado |
| Remover Usuario ativo | Negativa C++ de Usuario |
| Remover Perfil ativo ou nome elegível | Negativas C++ distintas de atividade e nome |
| Remover Academia ativa | Negativa C++ de Academia |
| Cancelar outra Matrícula | DTO do segundo contrato, snapshot das demais linhas ou histórico self-service esperado |
| Cancelar alterando Plano | DTO do Plano ou snapshot completo do catálogo |
| Cancelar alterando tenant B | DTOs HTTP e snapshots de Plano/Matrícula de B |
| Aceitar notação científica | Status 400 ou snapshot de persistência |
| Rejeitar duplicatas ou considerar o primeiro valor | Status/DTO esperado, leitura posterior e persistência do último valor |
| Omitir a contratação administrativa do self-service | Presença do objeto ATIVA antes e histórico exato CANCELADA depois |

Essa tabela descreve a força comportamental dos testes. A entrega não modifica
produção para executar mutações.

## Comandos e resultados

No ambiente UCRT64 com as dependências instaladas:

```sh
cmake --build build --parallel 2
cmake --build build/security-tests --parallel 2
python tests/plano_integration.py
python tests/matricula_integration.py
./build/security-tests/matricula_ciclo_vida_tests.exe
ctest --test-dir build/security-tests --output-on-failure --no-tests=error
```

| Prova | Antes da TH-42 | Depois da TH-42 |
|---|---|---|
| Plano HTTP | 397 verificações | 412 verificações |
| Matrícula HTTP | 324 verificações | 348 verificações |
| Classificador Service C++ | 8 casos | 8 casos preservados |
| Guardas de criação C++ | Sem casos dedicados | 5 negativas e 2 positivos |
| Guardas anteriores de cancelamento C++ | Expiração após pré-leitura, tenant e cancelamento imutável | Preservadas |
| CTest | 4 testes registrados | 4/4 aprovados |
| Python no gate completo | 18 suítes | 18/18 aprovadas |

Contagens HTTP medem chamadas verificadas, incluindo autenticação/infraestrutura;
assertions adicionais de domínio e SQL não são somadas como novas chamadas.
Há 15 casos entre os oito do classificador e os sete de criação, além das
guardas anteriores de cancelamento. Não foram acrescentados alvos ao CTest.

A regressão completa mantém Auth, Authorization, Perfil, Usuario, Aluno,
Instrutor, vínculo, TH-34, Plano, Matrícula, TH-41 e interfaces anteriores.
As suítes modificadas também são executadas individualmente e em ordem diferente
na cópia sem banco persistente.

## Banco, CI e limites

O SHA-256 inicial real de `data/traininghub.db` é
`10C935F52AD5FEADA7F2C25D9257CCBB01CC076D7AFD1306518C98F5970BABA8`.
O arquivo deve permanecer com o mesmo hash após a execução. No cenário de
checkout limpo, as suítes usam uma cópia sem esse arquivo e devem mantê-lo
ausente. As fixtures de integração não usam o banco de desenvolvimento.

O workflow permanece byte a byte intacto: já executa CTest,
`plano_integration.py` e `matricula_integration.py`. Não há nova suíte para
registrar. Migrations 001–008, `CMakeLists.txt`, `tests/CMakeLists.txt`, `src/`,
`include/` e `public/` permanecem intactos.

Os testes C++ novos comprovam mudanças determinísticas entre pré-leitura e
escrita do Repository. Não alegam forçar a janela exata de concorrência via
HTTP. A concorrência real de cancelamento continua coberta separadamente pela
suíte HTTP. Não foram introduzidos sleeps de negócio ou hooks de produção.

Não houve nova validação visual: a entrega não altera interface. Os testes DOM
existentes continuam no gate. GitHub Actions remoto depende de publicação
posterior; esta entrega mantém staging vazio, sem commit ou push.
