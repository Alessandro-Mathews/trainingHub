# Manual Técnico — TrainingHub

Este manual descreve a estrutura, a configuração, a execução e a manutenção do
TrainingHub. Ele reflete o código da branch `main`. Em caso de dúvida, valem o código,
as migrations e os testes. Os documentos `docs/TH-*.md` detalham cada entrega.

Sumário:

1. [Visão geral da arquitetura](#visão-geral-da-arquitetura)
2. [Tecnologias e bibliotecas](#tecnologias-e-bibliotecas)
3. [Organização dos módulos](#organização-dos-módulos)
4. [Banco de dados](#banco-de-dados)
5. [Requisitos de ambiente e dependências](#requisitos-de-ambiente-e-dependências)
6. [Instalação e configuração](#instalação-e-configuração)
7. [Execução](#execução)
8. [Autenticação](#autenticação)
9. [Autorização](#autorização)
10. [Multi-tenancy](#multi-tenancy)
11. [APIs](#apis)
12. [Motor de recomendação](#motor-de-recomendação)
13. [Testes e CI](#testes-e-ci)
14. [Manutenção e continuidade](#manutenção-e-continuidade)

## Visão geral da arquitetura

O TrainingHub é um servidor HTTP em C++ que expõe uma API REST/JSON e serve o
frontend estático (HTML, CSS e JavaScript) da pasta `public/`. O navegador conversa só
com essa API. O banco é um arquivo SQLite local.

```mermaid
flowchart TB
  browser["Navegador<br/>public/: HTML, CSS, JS (módulos ES), Bootstrap 5.3.3 local"]
  subgraph servidor["traininghub.exe (C++20, Drogon 1.9.13)"]
    filtro["AuthenticationFilter<br/>valida a sessão JSESSIONID"]
    ctrl["Controllers<br/>HTTP, JSON estrito, 1ª checagem de autorização"]
    svc["Services<br/>regras de negócio, 2ª checagem de autorização"]
    repo["Repositories<br/>SQL parametrizado; academia, vínculo e ownership repetidos no SQL"]
    sec["security/<br/>AuthorizationService, AuthorizationGuard, SessionManager, PasswordHasher"]
    opt["optimization/<br/>motor de recomendação (funções puras)"]
  end
  db[("SQLite<br/>data/traininghub.db, migrations 001–014")]
  browser -- "REST + JSON, cookie de sessão" --> filtro --> ctrl --> svc --> repo --> db
  ctrl -.-> sec
  svc -.-> sec
  svc -. "RecomendacaoService" .-> opt
```

Regras de cada camada:

| Camada | Responsabilidade | Não faz |
| --- | --- | --- |
| Controller | Parsing estrito do JSON, path e query; autorização da rota; mapeamento de erros para status HTTP | Regra de negócio, SQL |
| Service | Regras de negócio; segunda checagem de autorização; validação de domínio | HTTP, SQL |
| Repository | SQL com parâmetros; `academia_id` da sessão, vínculo e ownership repetidos no `WHERE`; escritas condicionadas | Decidir permissão sozinho |
| optimization | Cálculo da recomendação, sem Drogon e sem SQLite | Acesso a banco ou HTTP |

O componente de otimização é chamado pelo `RecomendacaoService` depois de carregar,
num único statement, os exercícios ativos e as restrições ativas do aluno.

## Tecnologias e bibliotecas

| Item | Versão / origem | Uso |
| --- | --- | --- |
| C++ | C++20 (`CMAKE_CXX_STANDARD 20`) | Backend |
| GCC | MSYS2 UCRT64 (`mingw-w64-ucrt-x86_64-gcc`) | Compilador |
| CMake | 3.20 ou mais novo | Build |
| Ninja | MSYS2 UCRT64 | Gerador do build |
| vcpkg | commit `e456309491fd875487bf02b8a0dca76c1b1b00cc`, triplet `x64-mingw-dynamic` | Dependências C++ |
| Drogon | 1.9.13 (vcpkg, features `orm` e `sqlite3`) | Servidor HTTP, sessões, ORM/SQLite |
| trantor, jsoncpp, OpenSSL, c-ares, brotli, zlib | dependências do Drogon no vcpkg | Rede, JSON, criptografia |
| SQLite | `sqlite3` do vcpkg | Banco |
| Argon2 | `argon2` do vcpkg (`unofficial-argon2`) | Hash de senha (Argon2id) |
| Bootstrap | 5.3.3, em `public/vendor/bootstrap/` | Componentes de interface |
| JavaScript | módulos ES, sem framework e sem build | Frontend |
| Python | 3.x, só biblioteca padrão | Testes de integração e ferramentas de `tools/` |
| Node.js | usado pelas suítes de interface para executar os módulos JS | Testes |
| GitHub Actions | `windows-2022` | CI |

## Organização dos módulos

```
include/traininghub/   e   src/
├── controllers/   Academia, Auth, Health, Perfil, Usuario, Aluno, Instrutor, Plano,
│                  Matricula, Exercicio, Treino, TreinoExercicio, AlunoTreino,
│                  RestricaoAluno, Recomendacao
├── services/      um Service por módulo (mesmos nomes)
├── repositories/  um Repository por módulo + AuthContextRepository
├── models/        structs que espelham as tabelas
├── security/      AuthenticationFilter, AuthSession, SessionManager, ValidatedAuthContext,
│                  Role, AuthorizationService, AuthorizationGuard, PasswordHasher
├── database/      SqliteConfig (liga foreign_keys e busy_timeout em toda conexão)
└── optimization/  RecomendacaoModelo, FiltroExercicios, CombinacoesGrupos,
                   DistribuicaoDias, PontuacaoRecomendacao, MotorRecomendacao
public/
├── index.html, login.html, inicio.html
├── js/      api.js (fetch, JSON e int64), app.js (menu por perfil e navegação),
│            dashboard.js, um módulo por tela
├── css/style.css
└── vendor/bootstrap/
```

| Módulo | Controller → Service → Repository(ies) | TH |
| --- | --- | --- |
| Academias | `AcademiaController` → `AcademiaService` → `AcademiaRepository` | estrutura inicial |
| Autenticação | `AuthController` → `AuthService` → `UsuarioRepository`, `AuthContextRepository`, `TreinoRepository` | TH-24, TH-28 |
| Perfis | `PerfilController` → `PerfilService` → `PerfilRepository` | TH-20 |
| Usuários | `UsuarioController` → `UsuarioService` → `UsuarioRepository`, `AcademiaRepository`, `PerfilRepository` | TH-19, TH-63 |
| Alunos | `AlunoController` → `AlunoService` → `AlunoRepository`, `InstrutorRepository` | TH-26, TH-30 |
| Instrutores | `InstrutorController` → `InstrutorService` → `InstrutorRepository` | TH-27 |
| Planos | `PlanoController` → `PlanoService` → `PlanoRepository` | TH-36 |
| Matrículas | `MatriculaController` → `MatriculaService` → `MatriculaRepository` | TH-37, TH-38, TH-41 |
| Exercícios | `ExercicioController` → `ExercicioService` → `ExercicioRepository` | TH-43 |
| Treinos | `TreinoController` → `TreinoService` → `TreinoRepository` | TH-44 |
| Composição | `TreinoExercicioController` → `TreinoExercicioService` → `TreinoExercicioRepository`, `TreinoRepository`, `ExercicioRepository` | TH-45 |
| Atribuição | `AlunoTreinoController` → `AlunoTreinoService` → `AlunoTreinoRepository`, `TreinoRepository` | TH-46 |
| Restrições | `RestricaoAlunoController` → `RestricaoAlunoService` → `RestricaoAlunoRepository`, `TreinoRepository` | TH-47 |
| Recomendações | `RecomendacaoController` → `RecomendacaoService` → `RecomendacaoRepository`, `TreinoRepository` + `optimization/` | TH-52 a TH-58, TH-68 |
| Saúde | `HealthController` (sem Service) | estrutura inicial |

O `TreinoRepository` aparece em vários Services porque resolve a identidade do
Instrutor da sessão, usada nas checagens de vínculo e de ownership.

## Banco de dados

SQLite, um arquivo (`data/traininghub.db` por padrão). O esquema é criado pelas
migrations `001` a `014`, em ordem. As chaves estrangeiras recusam a exclusão de um
registro referenciado: `ON DELETE RESTRICT` a partir da 003; na 001, o padrão do SQLite,
que tem o mesmo efeito,
e são ligadas em toda conexão. O servidor recusa iniciar o banco sem
`foreign_keys = ON` (`src/database/SqliteConfig.cpp`).

```mermaid
erDiagram
  academia ||--o{ usuario : ""
  perfil ||--o{ usuario : ""
  usuario ||--o| aluno : ""
  usuario ||--o| instrutor : ""
  instrutor |o--o{ aluno : "vínculo"
  academia ||--o{ plano : ""
  academia ||--o{ matricula : ""
  aluno ||--o{ matricula : ""
  plano ||--o{ matricula : ""
  academia ||--o{ exercicio : ""
  academia ||--o{ treino : ""
  instrutor |o--o{ treino : "responsável"
  treino ||--o{ treino_exercicio : ""
  exercicio ||--o{ treino_exercicio : ""
  aluno ||--o| aluno_treino : "treino atual"
  treino ||--o{ aluno_treino : ""
  aluno ||--o{ restricao_aluno : ""
  usuario ||--o{ restricao_aluno : "criou / atualizou"
  aluno ||--o{ recomendacao : ""
  usuario ||--o{ recomendacao : "gerou / decidiu"
  recomendacao ||--o{ recomendacao_item : ""
  exercicio ||--o{ recomendacao_item : ""
  recomendacao |o--o| treino : "gerado ao aprovar"
```

As colunas completas, com tipos e chaves, estão no modelo relacional da
[Sprint 2](entrega/sprint-02.md#modelo-relacional).

| Tabela | Migration | Conteúdo | Regras principais |
| --- | --- | --- | --- |
| `academia` | 001 | A academia (tenant) | Raiz do isolamento; `cnpj` único quando informado |
| `perfil` | 001, 002 | Administrador, Gestor, Instrutor, Aluno | `nome` único; 002 insere os quatro perfis canônicos |
| `usuario` | 001 | Conta de acesso | `UNIQUE(academia_id, email)`; senha só como hash Argon2id; `ativo` 0/1 |
| `aluno` | 003, 005 | Especialização do usuário com perfil Aluno | `usuario_id` único; `instrutor_id` opcional (vínculo, 005) |
| `instrutor` | 004 | Especialização do usuário com perfil Instrutor | `usuario_id` único |
| `plano` | 006 | Plano comercial | `valor_centavos >= 0`, `duracao_dias > 0`, `UNIQUE(academia_id, nome)` |
| `matricula` | 007, 008 | Contrato do aluno com um plano | Snapshot do plano (nome, valor, duração); datas canônicas; `cancelado_em` dentro da vigência; situação derivada (ATIVA, INATIVA, CANCELADA) |
| `exercicio` | 009 | Catálogo | `grupo_muscular` entre 11 valores canônicos; `UNIQUE(academia_id, nome)` |
| `treino` | 010 | Treino da academia | `responsavel_instrutor_id` opcional; nomes repetidos permitidos |
| `treino_exercicio` | 011 | Composição do treino | `series > 0`, `repeticoes > 0`, `descanso_segundos >= 0` ou nulo, `ordem > 0`; `UNIQUE(treino_id, ordem)` e `UNIQUE(treino_id, exercicio_id)` |
| `aluno_treino` | 012 | Treino atual do aluno | `UNIQUE(aluno_id)`: um treino atual; sem histórico |
| `restricao_aluno` | 013 | Lesão, condição ou limitação por grupo muscular | `categoria` em lesao, condicao, limitacao, outra; descrição até 1000 caracteres; autor e data de criação e atualização |
| `recomendacao` | 014 | Resultado salvo do motor | `status` RASCUNHO, APROVADA ou REJEITADA, com CHECK que amarra decisão, motivo e `treino_id`; `treino_id` único |
| `recomendacao_item` | 014 | Exercícios do rascunho | `ordem = dia × 100 + posição`; `UNIQUE(recomendacao_id, ordem)` e `UNIQUE(recomendacao_id, exercicio_id)` |

Grupos musculares canônicos: Peitoral, Costas, Ombros, Bíceps, Tríceps, Antebraços,
Abdômen, Quadríceps, Posteriores de coxa, Glúteos, Panturrilhas.

## Requisitos de ambiente e dependências

| Para | Precisa de |
| --- | --- |
| Executar (pacote) | Windows 10/11 x64. O pacote do CI já traz todas as DLLs fora de `C:\Windows`. |
| Criar banco e importar dados | Python 3.10+ (só biblioteca padrão) |
| Compilar | MSYS2 UCRT64 (`git`, `gcc`, `cmake`, `ninja`, `python`), PowerShell, Git, internet no primeiro build |
| Rodar as suítes de interface | Node.js no `PATH` |

## Instalação e configuração

A instalação passo a passo, com e sem compilação, está no [README](../README.md).
Resumo:

1. Obter o pacote do CI ou compilar (README, "Build a partir do código").
2. Criar o banco com `tools/inicializar_banco.py`. Ele aplica as migrations e cria a
   primeira academia e o primeiro ADMIN; a senha é pedida no terminal.
3. Opcional: importar os dados de demonstração com `tools/importar_dados.py`.

`config.json` (lido pelo Drogon na pasta de onde o servidor é iniciado):

```json
{
  "app": { "document_root": "./public", "enable_session": true, "session_timeout": 1800, "session_same_site": "Strict" },
  "listeners": [ { "address": "127.0.0.1", "port": 8080 } ],
  "db_clients": [ { "name": "default", "rdbms": "sqlite3", "filename": "./data/traininghub.db", "is_fast": false, "connection_number": 1 } ]
}
```

- **Não há variáveis de ambiente obrigatórias nem credenciais em arquivos.** Senhas
  existem só como hash no banco. O arquivo do banco é ignorado pelo Git (`*.db`).
- `connection_number: 1` é proposital: uma conexão serializa as transações
  `BEGIN IMMEDIATE` dos fluxos de escrita.
- Para expor fora de `127.0.0.1`, é preciso HTTPS na frente do servidor; ver
  [limitações](limitacoes-e-roadmap.md).

## Execução

```powershell
cd C:\TrainingHub          # pasta do pacote (ou a raiz do projeto, com build/traininghub.exe)
.\traininghub.exe
```

- Aplicação: <http://127.0.0.1:8080>. Login: `/login.html`. Apresentação: `/inicio.html`.
- Saúde: `GET /api/health` e `GET /api/health/database`, sem sessão.
- Para parar, use Ctrl+C no terminal.

## Autenticação

- `POST /api/auth/login` com `{"academia_id": 1, "email": "...", "senha": "..."}`.
  Sucesso: 200 e cookie `JSESSIONID` (`HttpOnly`, `SameSite=Strict`, expira após
  1800 s sem uso). Falha: 401 com mensagem genérica.
- A sessão guarda `userId`, `academiaId` e `perfilId`. A cada requisição, o
  `AuthenticationFilter` revalida no banco se o usuário, o perfil e a academia
  continuam ativos (`AuthContextRepository`). Usuário ou academia inativos, ou sessão
  que não confere: 401. Perfil desativado: 403.
- `GET /api/auth/me` devolve o contexto, o perfil canônico (`role`) e, para o
  Instrutor, o `instrutorId`. `POST /api/auth/logout` encerra a sessão.
- Senhas: Argon2id, 3 iterações, 64 MiB, paralelismo 1, salt aleatório de 16 bytes,
  hash de 32 bytes (`src/security/PasswordHasher.cpp`).
- **Sem JWT.** A sessão fica no servidor, e o logout a invalida na hora.

## Autorização

Perfis canônicos: **ADMIN, GESTOR, INSTRUTOR, ALUNO** (mais UNKNOWN, sempre negado).
Cada rota exige uma `Operation`, checada pelo `AuthorizationGuard` no Controller e de
novo no Service. A tabela vem de `AuthorizationService::allows`
(`src/security/AuthorizationService.cpp`) e é testada por inteiro em
`tests/authorization_tests.cpp` (5 perfis × 32 operações).

| Operation | ADMIN | GESTOR | INSTRUTOR | ALUNO |
| --- | :-: | :-: | :-: | :-: |
| ContextRead | ✔ | ✔ | ✔ | ✔ |
| AcademiasRead, PerfisManage | ✔ | — | — | — |
| PerfisRead, UsuariosRead, UsuariosCreate, UsuariosUpdate, UsuariosManageStatus | ✔ | ✔ | — | — |
| AlunosRead, AlunosCreate, InstrutoresRead, InstrutoresCreate | ✔ | ✔ | — | — |
| AlunosInstrutorRead, AlunosInstrutorManage | ✔ | ✔ | — | — |
| PlanosRead, PlanosManage, MatriculasRead, MatriculasManage | ✔ | ✔ | — | — |
| ExerciciosManage, RestricoesManage | ✔ | ✔ | — | — |
| ExerciciosRead, TreinosRead, TreinosManage | ✔ | ✔ | ✔ | — |
| AlunosTreinoRead, AlunosTreinoManage, RestricoesRead | ✔ | ✔ | ✔ | — |
| RecomendacoesGerar, RecomendacoesRead, RecomendacoesManage | ✔ | ✔ | ✔ | — |
| AlunosVinculadosSelfRead | — | — | ✔ | — |
| MatriculasSelfRead, TreinosSelfRead | — | — | — | ✔ |

Regras além da matriz, aplicadas nos Services e repetidas no SQL:

- **Criação de usuários** (`canAssign`): o GESTOR cria só INSTRUTOR e ALUNO; o ADMIN
  cria também GESTOR. Ninguém cria ADMIN pela API. Ninguém desativa a si mesmo (403).
- **INSTRUTOR:** precisa ter cadastro em `instrutor` e estar ativo. Só atua sobre alunos
  com **vínculo atual** com ele. Só altera treinos **sob sua responsabilidade**: escrita
  fora do ownership responde 404. Vê as restrições do aluno sem a descrição.
- **ALUNO:** só as rotas `/api/me/...`, sempre sobre o próprio cadastro.

Na interface (TH-66), o menu mostra a cada perfil só as telas que a matriz permite:

- **ADMIN:** todas as telas administrativas;
- **GESTOR:** as mesmas, sem Academias;
- **INSTRUTOR:** Dashboard, Exercícios, Treinos e Recomendações;
- **ALUNO:** Minhas matrículas e Meu treino.

Uma rota fora da lista volta ao início do perfil. O menu só evita oferecer telas que
responderiam 403: a proteção é sempre a do servidor.

## Multi-tenancy

- Toda leitura e escrita usa a `academiaId` **da sessão**. Nenhuma rota aceita a
  academia do corpo ou da query como fonte de verdade. `GET /api/usuarios` exige
  `academia_id`, que precisa ser igual à da sessão.
- `aluno` e `instrutor` herdam a academia do `usuario`. `treino_exercicio`,
  `aluno_treino`, `restricao_aluno` e `recomendacao*` herdam do treino ou do aluno. O
  Repository faz o JOIN até a academia em cada statement.
- Recurso de outra academia responde **404**, igual a um inexistente. Escritas
  cruzadas também respondem 404 e não alteram nada; isso é testado nos dois sentidos
  em `tests/fluxos_integrados.py`.

## APIs

### Convenções

- Base: `http://127.0.0.1:8080`. Todas as rotas, exceto login, logout e health, exigem
  sessão.
- Corpo: JSON estrito. `Content-Type` exatamente `application/json`; chaves
  duplicadas, campos e parâmetros de query inesperados são recusados (400). Inteiros
  precisam ser inteiros JSON: `3.0`, `"3"` e `true` são recusados.
- **Exceção (legado das TH-19, TH-20 e TH-24):** `POST /api/auth/login`,
  `POST /api/usuarios`, `POST /api/perfis` e `PUT /api/perfis/{id}` usam o parser padrão
  do Drogon. Eles validam os campos que usam, mas não recusam chaves duplicadas nem
  campos extras.
- IDs: inteiros de 64 bits, positivos. Valores acima de 2^53 saem exatos no JSON.
- Datas: texto `AAAA-MM-DD HH:MM:SS`, em UTC.
- Erros: `{"erro": "..."}` na maioria dos módulos; `{"message": "..."}` em autenticação,
  academias e saúde; `{"mensagem": "..."}` em perfis. Nunca com detalhes internos.
- Rotas de escrita e as de recomendação respondem com `Cache-Control: no-store`.

| Status | Significado |
| --- | --- |
| 200 / 201 / 204 | Sucesso; 201 na criação, 204 na remoção sem corpo |
| 400 | Entrada inválida: JSON, tipos, domínio, ou referência inativa/inelegível |
| 401 | Sem sessão, sessão expirada, ou usuário/academia desativados |
| 403 | Perfil sem permissão para a operação |
| 404 | Inexistente, de outra academia, ou fora do vínculo/ownership |
| 409 | Conflito esperado: duplicidade (UNIQUE), recomendação já decidida, condição alterada durante a escrita |
| 500 | Falha inesperada, com mensagem genérica |

A autenticação e o perfil são verificados antes de qualquer validação que pudesse
revelar dados.

Legenda dos perfis: **A** ADMIN, **G** GESTOR, **I** INSTRUTOR, **Al** ALUNO. "I\*"
indica INSTRUTOR com a condição de vínculo ou ownership.

### Autenticação e sistema

| Método | Rota | Perfis | Entrada | Sucesso | Erros específicos |
| --- | --- | --- | --- | --- | --- |
| POST | `/api/auth/login` | público | `{"academia_id", "email", "senha"}` | 200 `{"userId", "academiaId", "perfilId"}` + cookie | 400 corpo inválido; 401 credenciais |
| GET | `/api/auth/me` | todos | — | 200 contexto + `role` + `instrutorId` | 401 |
| POST | `/api/auth/logout` | público | — | 200 | — |
| GET | `/api/health` | público | — | 200 | — |
| GET | `/api/health/database` | público | — | 200 se o banco responde | 500 |
| GET | `/api/academias` | A | — | 200 só a academia da sessão | 403 |

### Perfis e usuários

| Método | Rota | Perfis | Entrada | Sucesso | Erros específicos |
| --- | --- | --- | --- | --- | --- |
| GET | `/api/perfis` | A, G | — | 200 lista, inclusive inativos | — |
| GET | `/api/perfis/{id}` | A, G | — | 200 perfil | 404 |
| POST | `/api/perfis` | A | `{"nome", "descricao"?, "ativo"? (0/1)}` | 201 | 409 nome repetido |
| PUT | `/api/perfis/{id}` | A | `{"nome", "ativo", "descricao"}` | 200 | 404, 409 |
| DELETE | `/api/perfis/{id}` | A | — | 200 | 409 perfil em uso (FK) |
| GET | `/api/usuarios?academia_id={id}` | A, G | query obrigatória = academia da sessão | 200 lista | 400 sem query |
| GET | `/api/usuarios/{id}?academia_id={id}` | A, G | idem | 200 usuário público | 404 |
| POST | `/api/usuarios` | A, G | `{"academia_id", "perfil_id", "nome", "email", "senha"}` | 201 usuário público | 403 perfil não atribuível; 409 e-mail repetido |
| PUT | `/api/usuarios/{id}` | A, G | `{"nome", "email"}` | 200 | 404, 409 e-mail repetido |
| PUT | `/api/usuarios/{id}/status` | A, G | `{"ativo": true\|false}` | 200 | 403 autodesativação |

### Alunos, instrutores e vínculo

| Método | Rota | Perfis | Entrada | Sucesso | Erros específicos |
| --- | --- | --- | --- | --- | --- |
| GET | `/api/alunos` | A, G | — | 200 lista | — |
| GET | `/api/alunos/{id}` | A, G | — | 200 aluno | 404 |
| POST | `/api/alunos` | A, G | `{"usuario_id"}` (usuário com perfil Aluno) | 201 | 400 perfil errado ou inativo; 409 já cadastrado |
| GET | `/api/instrutores` | A, G | — | 200 lista | — |
| GET | `/api/instrutores/{id}` | A, G | — | 200 instrutor | 404 |
| POST | `/api/instrutores` | A, G | `{"usuario_id"}` (perfil Instrutor) | 201 | 400, 409 |
| GET | `/api/alunos/{alunoId}/instrutor` | A, G | — | 200 `{"instrutor_id": id\|null}` | 404 |
| PUT | `/api/alunos/{alunoId}/instrutor` | A, G | `{"instrutor_id": id\|null}` | 200 | 400 instrutor inativo ou inelegível; 404 |
| GET | `/api/me/alunos` | I | — | 200 alunos vinculados ao Instrutor da sessão | 403 sem cadastro de instrutor |

### Planos e matrículas

| Método | Rota | Perfis | Entrada | Sucesso | Erros específicos |
| --- | --- | --- | --- | --- | --- |
| GET | `/api/planos` | A, G | — | 200 lista, inclusive inativos | — |
| GET | `/api/planos/{id}` | A, G | — | 200 plano | 404 |
| POST | `/api/planos` | A, G | `{"nome", "descricao"?, "valor_centavos" ≥ 0, "duracao_dias" > 0}` | 201 | 409 nome repetido |
| PUT | `/api/planos/{id}` | A, G | os mesmos campos, todos | 200 | 404, 409 |
| PUT | `/api/planos/{id}/status` | A, G | `{"ativo": bool}` | 200 | 404 |
| GET | `/api/matriculas` | A, G | — | 200 lista com `situacao` e `cancelado_em` | — |
| GET | `/api/matriculas/{id}` | A, G | — | 200 | 404 |
| GET | `/api/alunos/{alunoId}/matriculas` | A, G | — | 200 lista do aluno | 404 |
| POST | `/api/matriculas` | A, G | `{"aluno_id", "plano_id"}` | 201 matrícula com snapshot do plano, início imediato | 400 aluno ou plano inelegível; 404 |
| PUT | `/api/matriculas/{id}/cancelamento` | A, G | sem corpo | 200 `situacao: "CANCELADA"` | 409 matrícula não ativa |
| GET | `/api/me/matriculas` | Al | — | 200 matrículas do próprio aluno | 404 usuário sem cadastro de aluno |

### Exercícios, treinos, composição e atribuição

| Método | Rota | Perfis | Entrada | Sucesso | Erros específicos |
| --- | --- | --- | --- | --- | --- |
| GET | `/api/exercicios` | A, G, I | — | 200 lista, inclusive inativos | — |
| GET | `/api/exercicios/{id}` | A, G, I | — | 200 | 404 |
| POST | `/api/exercicios` | A, G | `{"nome", "grupo_muscular", "descricao"?}` | 201 | 400 grupo inválido; 409 nome repetido |
| PUT | `/api/exercicios/{id}` | A, G | os mesmos campos | 200 | 404, 409 |
| PUT | `/api/exercicios/{id}/status` | A, G | `{"ativo": bool}` | 200 | 404 |
| GET | `/api/treinos` | A, G, I | — | 200 lista da academia | — |
| GET | `/api/treinos/{id}` | A, G, I | — | 200 | 404 |
| POST | `/api/treinos` | A, G, I | `{"nome", "descricao"?, "responsavel_instrutor_id"?}`; o INSTRUTOR cria como responsável | 201 | 400 instrutor inelegível |
| PUT | `/api/treinos/{id}` | A, G, I\* | `{"nome", "descricao", "responsavel_instrutor_id"}` | 200 | 403 instrutor trocando a própria responsabilidade; 404 fora do ownership |
| PUT | `/api/treinos/{id}/status` | A, G, I\* | `{"ativo": bool}` | 200 | 404 |
| GET | `/api/treinos/{treinoId}/exercicios` | A, G, I | — | 200 itens com dados do exercício | 404 |
| POST | `/api/treinos/{treinoId}/exercicios` | A, G, I\* | `{"exercicio_id", "series" > 0, "repeticoes" > 0, "descanso_segundos"? ≥ 0, "ordem" > 0}` | 201 | 400 exercício inativo; 409 exercício ou ordem repetidos |
| PUT | `/api/treinos/{treinoId}/exercicios/{itemId}` | A, G, I\* | os mesmos campos | 200 | 400, 404, 409 |
| DELETE | `/api/treinos/{treinoId}/exercicios/{itemId}` | A, G, I\* | — | 204 | 404 |
| GET | `/api/alunos/{alunoId}/treino` | A, G, I\* | — | 200 `{"treino": {...}\|null}` | 404 |
| PUT | `/api/alunos/{alunoId}/treino` | A, G, I\* (aluno vinculado e treino próprio) | `{"treino_id"}` | 200; repetir o mesmo treino mantém `id` e `atribuido_em` | 400 treino inativo como novo alvo; 404 |
| GET | `/api/me/treino` | Al | — | 200 `{"treino": {..., "exercicios": [...]}\|null}`, estado atual do treino | 404 sem cadastro de aluno |

### Restrições

| Método | Rota | Perfis | Entrada | Sucesso | Erros específicos |
| --- | --- | --- | --- | --- | --- |
| GET | `/api/alunos/{alunoId}/restricoes` | A, G, I\* | — | 200; para o INSTRUTOR, só `id`, `categoria` e `grupo_muscular`, das restrições ativas | 404 |
| POST | `/api/alunos/{alunoId}/restricoes` | A, G | `{"categoria", "grupo_muscular", "descricao"?}` | 201 | 400 aluno inelegível |
| PUT | `/api/alunos/{alunoId}/restricoes/{id}` | A, G | os mesmos campos (omitir `descricao` a apaga) | 200 | 404 |
| PUT | `/api/alunos/{alunoId}/restricoes/{id}/status` | A, G | `{"ativo": bool}` | 200 | 404 |

### Recomendações

| Método | Rota | Perfis | Entrada | Sucesso | Erros específicos |
| --- | --- | --- | --- | --- | --- |
| POST | `/api/alunos/{alunoId}/recomendacao-treino` | A, G, I\* | `{"dias_por_semana" 1–6, "exercicios_por_dia" 1–10, "grupos_alvo"? [...]}` | 200 prévia com `criterios` da pontuação; **não grava** | 400, 404 |
| POST | `/api/alunos/{alunoId}/recomendacoes` | A, G, I\* | o mesmo corpo | 201 rascunho completo, ou 200 com `recomendacao: null` e `motivo` | 400, 404 |
| GET | `/api/recomendacoes[?status=RASCUNHO\|APROVADA\|REJEITADA]` | A, G, I\* | query opcional | 200 resumos, do mais novo ao mais antigo | 400 query inválida |
| GET | `/api/alunos/{alunoId}/recomendacoes` | A, G, I\* | — | 200 resumos do aluno | 404 |
| GET | `/api/recomendacoes/{id}` | A, G, I\* | — | 200 recomendação completa, com itens | 404 |
| PUT | `/api/recomendacoes/{id}/itens/{itemId}` | A, G, I\* | `{"exercicio_id", "series", "repeticoes", "descanso_segundos"?, "ordem" 101–699}` | 200 recomendação completa | 400 exercício inativo ou restrito; 409 já decidida, exercício ou ordem repetidos |
| DELETE | `/api/recomendacoes/{id}/itens/{itemId}` | A, G, I\* | — | 204 | 404, 409 |
| POST | `/api/recomendacoes/{id}/aprovar` | A, G, I\* | `{}` ou `{"nome"}` | 200 `{"recomendacao", "atribuicao"}`: treino criado (`recomendacao.treino_id`) e atribuído ao aluno | 400 sem itens, exercício inativo ou restrito; 409 já decidida |
| POST | `/api/recomendacoes/{id}/rejeitar` | A, G, I\* | `{}` ou `{"motivo"}` (até 1000 caracteres) | 200 recomendação REJEITADA | 409 já decidida |
| DELETE | `/api/recomendacoes/{id}` | A, G, I\* | — | 204: rascunho e itens excluídos | 409 APROVADA ou REJEITADA |

Exemplo de uso com `curl.exe` (PowerShell), guardando o cookie da sessão:

```powershell
curl.exe -c cookie.txt -H "Content-Type: application/json" `
  -d '{\"academia_id\":1,\"email\":\"instrutor@exemplo.com\",\"senha\":\"<senha>\"}' `
  http://127.0.0.1:8080/api/auth/login
curl.exe -b cookie.txt -H "Content-Type: application/json" `
  -d '{\"dias_por_semana\":3,\"exercicios_por_dia\":4}' `
  http://127.0.0.1:8080/api/alunos/1/recomendacoes
```

Os contratos completos, com todos os casos de status, estão nos documentos de cada TH:
TH-19, TH-20, TH-28 (que também descreve o login da TH-24), TH-26, TH-27, TH-30, TH-36, TH-37, TH-38, TH-41, TH-43 a TH-47,
TH-52-57 e TH-58.

## Motor de recomendação

O motor (TH-52 a TH-57, `src/optimization/`) é o componente computacional avançado.
Ele propõe uma divisão semanal de treino para um aluno. Todas as funções são puras e
determinísticas: a mesma entrada produz sempre a mesma saída.

### Entrada

- `dias_por_semana` **D**, de 1 a 6;
- `exercicios_por_dia` **E**, de 1 a 10;
- `grupos_alvo`, opcional: de 1 a 11 grupos canônicos; sem ele, valem os 11;
- lidos do banco num único statement:
  - os exercícios **ativos** da academia;
  - os grupos das restrições **ativas** do aluno.

### Pipeline

1. **Filtro (TH-53).** Exclui todo exercício de grupo com restrição ativa, mesmo fora
   dos grupos-alvo. Dos que restam, ficam os de grupos-alvo. **G′** é o conjunto dos
   grupos-alvo não restritos com ao menos um exercício. Sem G′, o motivo é
   `SEM_EXERCICIOS_COMPATIVEIS`. Com |G′| < D, o motivo é `GRUPOS_INSUFICIENTES`.
2. **Combinações (TH-54).** Enumera todas as partições **equilibradas** de G′ em D dias:
   - cada grupo fica em um único dia;
   - todo dia tem ao menos um grupo;
   - os tamanhos diferem em no máximo 1.

   A enumeração usa *restricted growth strings*, que geram cada partição uma única
   vez, sem simetrias.
3. **Distribuição (TH-55).** Para cada combinação:
   - o dia 1 é o bloco com o menor grupo canônico;
   - cada dia seguinte é o bloco com menos "famílias" em comum com o anterior. As
     famílias são Empurrar, Puxar, Pernas e Core. Essa ordem é gulosa.
   - cada dia recebe até E exercícios, em rodízio entre os seus grupos, pelo menor id;
   - nenhum exercício se repete na semana.
4. **Pontuação (TH-56).** Soma inteira de cinco critérios:

   | Critério | Cálculo | Peso |
   | --- | --- | --- |
   | cobertura | grupos de G′ com ao menos um exercício | +10 cada |
   | preenchimento | vagas preenchidas, até D × E | +5 cada |
   | equilíbrio | dia mais cheio − dia mais vazio | −3 por unidade |
   | sinergia | pares de grupos da mesma família no mesmo dia | +4 por par |
   | recuperação | famílias repetidas em dias consecutivos | −8 por família |

   Core não soma sinergia nem penaliza recuperação.
5. **Seleção (TH-57).** Vence a maior pontuação. No empate, vence a combinação que
   aparece antes na ordem canônica. A busca é **exaustiva** e guarda só o melhor
   candidato, sem materializar a lista.

### Complexidade

O número de partições equilibradas de n grupos em D dias é
`n! / (∏ tamanhoᵢ! × ∏ (blocos de mesmo tamanho)!)`. Com os 11 grupos:

| D | 1 | 2 | 3 | 4 | 5 | 6 |
| --- | --- | --- | --- | --- | --- | --- |
| Combinações | 1 | 462 | 5.775 | 15.400 | **17.325** | 10.395 |

O pior caso é **17.325** combinações (11 grupos, 5 dias). Cada uma custa O(D × E), então
o total fica perto de 10⁶ operações simples. O teto de proteção
`LIMITE_COMBINACOES = 20000` nunca é atingido com os grupos canônicos; o CTest confere.

### Saída e convenção de ordem

Cada exercício sugerido recebe 3 séries, 12 repetições e 60 s de descanso. A ordem
codifica o dia:

```
ordem = dia × 100 + posição     (101, 102, …, 201, …, 601, …)
```

Um treino é lido como dividido por dias quando **todas** as ordens são ≥ 101. Nesse caso,
o dia é `ordem / 100` e a posição é `ordem % 100`. Treinos manuais com ordens 1, 2, 3…
continuam sendo uma lista simples.

### Fluxo da recomendação

```mermaid
stateDiagram-v2
  [*] --> RASCUNHO: POST /api/alunos/{id}/recomendacoes (motor + gravação)
  RASCUNHO --> RASCUNHO: ajustar ou remover item
  RASCUNHO --> APROVADA: aprovar (cria o treino e o atribui ao aluno)
  RASCUNHO --> REJEITADA: rejeitar (motivo opcional)
  RASCUNHO --> [*]: excluir rascunho (DELETE, TH-68)
  APROVADA --> [*]
  REJEITADA --> [*]
```

- **Prévia** (`/recomendacao-treino`): calcula e devolve os critérios da pontuação, sem
  gravar.
- **Rascunho:** grava cabeçalho e itens numa transação. Os critérios detalhados não são
  guardados, só a pontuação total.
- **Ajuste:** troca o exercício, a prescrição ou a ordem. O servidor recusa exercício
  inativo, exercício de grupo restrito e dia fora de `dias_por_semana`.
- **Aprovação**, numa transação:
  1. revalida tudo;
  2. cria o treino. O responsável é o Instrutor que aprova; se quem aprova é ADMIN ou
     GESTOR, é o instrutor vinculado ao aluno, quando houver;
  3. copia os itens com as mesmas ordens;
  4. atribui o treino ao aluno, substituindo o atual;
  5. marca APROVADA.
- **Rejeição:** marca REJEITADA com o motivo. **Exclusão:** só de RASCUNHO; decididas
  respondem 409.
- Toda decisão grava quem decidiu e quando.

A recomendação **nunca** é aplicada sem uma decisão humana. A resposta sempre traz o
aviso de que a falta de restrições cadastradas não significa que os exercícios sejam
seguros.

## Testes e CI

| Tipo | Onde | Quantidade |
| --- | --- | --- |
| C++ (CTest) | `tests/*.cpp`, `tests/motor_recomendacao/` | 11 testes: `authorization`, `security`, `sqlite_foreign_keys`, `matricula_ciclo_vida`, `treino_repository`, `treino_exercicio_repository`, `aluno_treino_repository`, `restricao_aluno_repository`, `motor_recomendacao`, `recomendacao_repository`, `recomendacao_aprovacao_repository` |
| Integração HTTP | `tests/*_integration.py` | 19 suítes |
| Interface | `tests/*_interface.py`, `tests/interface_web.py` | 12 suítes (Node executa os módulos JS reais contra o servidor real) |
| Fluxo integrado | `tests/fluxos_integrados.py` | 1 suíte, duas academias |

- Cada suíte Python sobe o `build/traininghub.exe` com um banco **temporário**, criado
  pelas migrations. O banco de desenvolvimento nunca é aberto para escrita.
- O CI (`.github/workflows/ci.yml`) roda em cada PR e em cada push na `main`, em
  `windows-2022` com MSYS2 UCRT64:
  1. compila com o vcpkg fixado;
  2. roda o CTest e as 32 suítes;
  3. monta o **pacote Windows** com o `.exe`, as DLLs, `config.json`, `public/` e
     `migrations/`;
  4. faz um teste de fumaça do pacote sem MSYS2 no `PATH`;
  5. publica o pacote como artefato `traininghub-windows-x64-<commit>`, retido por 14
     dias.

## Manutenção e continuidade

### Nova migration

1. Crie o próximo arquivo, por exemplo `migrations/015_descricao.sql`. **Nunca** altere
   uma migration já integrada.
2. Escreva SQL compatível com bancos existentes: `ALTER TABLE ... ADD COLUMN`, tabela
   nova, índice novo. Mantenha `ON DELETE RESTRICT` e CHECKs no padrão do projeto.
3. Atualize os testes de Repository e as suítes que criam bancos temporários (elas já
   aplicam todas as migrations em ordem).
4. `tools/inicializar_banco.py` aplica automaticamente as novas em bancos novos.

### Aplicação manual num banco existente

O servidor não controla versão de esquema. Para aplicar uma migration nova:

1. pare o servidor;
2. faça backup do arquivo do banco;
3. confira a integridade: `PRAGMA integrity_check;` e `PRAGMA foreign_key_check;`;
4. aplique só a migration nova, por exemplo com
   `python -c "import sqlite3; c=sqlite3.connect('data/traininghub.db'); c.executescript(open('migrations/015_x.sql', encoding='utf-8').read())"`;
5. repita a conferência de integridade e suba o servidor.

### Novo módulo

Siga o padrão Controller → Service → Repository das TH-43 a TH-46:

- uma `Operation` nova no `AuthorizationService`, com a linha correspondente na matriz de
  `tests/authorization_tests.cpp`;
- tenant e vínculo repetidos no SQL;
- JSON estrito;
- testes de Repository e uma suíte HTTP registrados no CMake e no CI;
- um documento `docs/TH-XX-*.md`.

### Limitações

As limitações conhecidas e o roadmap estão em [limitacoes-e-roadmap.md](limitacoes-e-roadmap.md).
