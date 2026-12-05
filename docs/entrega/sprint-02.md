# Sprint 02 — Arquitetura e Modelagem

Esta seção descreve a arquitetura e os modelos do TrainingHub **como estão no produto
final**. Os diagramas são uma visão simplificada do código (`include/traininghub/`) e
das migrations `001` a `014`: os nomes de atributos seguem as tabelas, e alguns campos
aparecem na classe que os usa, não no struct em que estão. A coluna "Concluído em" de cada tabela informa quando cada
parte passou a existir na `main`. Boa parte do modelo é posterior ao período desta
Sprint.

## Arquitetura

O sistema é uma aplicação web com backend em C++ e frontend estático servido pelo
próprio servidor.

```mermaid
flowchart TB
  browser["Navegador<br/>HTML, CSS, JavaScript (módulos ES), Bootstrap 5.3.3 local"]
  subgraph servidor["Servidor TrainingHub (C++20, Drogon 1.9.13)"]
    filtro["AuthenticationFilter<br/>sessão JSESSIONID"]
    ctrl["Controllers<br/>HTTP, JSON estrito, autorização da rota"]
    svc["Services<br/>regras de negócio, 2ª checagem de autorização"]
    repo["Repositories<br/>SQL com academia e vínculo no próprio SQL"]
    sec["Security<br/>AuthorizationService, SessionManager, PasswordHasher (Argon2)"]
    opt["Optimization<br/>motor de recomendação (funções puras)"]
  end
  db[("SQLite<br/>migrations 001–014")]
  browser -- "REST + JSON" --> filtro --> ctrl --> svc --> repo --> db
  ctrl -.-> sec
  svc -.-> sec
  svc -.-> opt
```

| Decisão | Motivo | Concluído em |
| --- | --- | --- |
| Camadas Controller → Service → Repository | Separar HTTP, regra de negócio e SQL; permitir testar Repository e motor sem servidor. | 30/09/2026 (estrutura inicial); padrão consolidado a partir da TH-19 (27/10/2026) |
| Multi-tenant por academia, com 404 para recurso de outra academia | Isolar os dados de cada academia sem revelar a existência de registros alheios. | TH-19 (27/10/2026) em diante |
| Sessão de servidor (cookie `JSESSIONID`), sem JWT | Revogação imediata no logout e menos superfície de ataque no navegador. | TH-24 (20/10/2026) |
| Perfis canônicos ADMIN, GESTOR, INSTRUTOR, ALUNO e matriz de autorização | Uma única fonte das permissões, testada em C++. | TH-20 (17/10/2026), TH-25 (02/11/2026) |
| Motor de recomendação como funções puras | Testável sem banco e sem servidor; determinístico. | TH-52 a TH-57 (02/12/2026) |

Fontes: `CLAUDE.md`, `docs/TH-28-interface-autenticacao.md`, `docs/TH-25-autorizacao-perfil.md`,
`docs/TH-52-57-motor-recomendacao.md`; datas pelo `git log --merges` da `main`.

## Diagrama de classes

O backend é C++: os *models* são `struct`s, e cada módulo tem Controller, Service e
Repository. Para caber na página, o diagrama está dividido em três partes.

### Modelos de domínio

Os models espelham as tabelas (ver "Modelo relacional"). As associações seguem as
chaves estrangeiras.

```mermaid
classDiagram
  direction TB
  class Academia {
    +int64 id
    +string nome
    +string cnpj
    +bool ativo
  }
  class Perfil {
    +int64 id
    +string nome
    +int ativo
  }
  class Usuario {
    +int64 id
    +int64 academiaId
    +int64 perfilId
    +string nome
    +string email
    +bool ativo
  }
  class Aluno {
    +int64 id
    +int64 usuarioId
    +optional~int64~ instrutorId
  }
  class Instrutor {
    +int64 id
    +int64 usuarioId
  }
  class Plano {
    +int64 id
    +string nome
    +int64 valorCentavos
    +int duracaoDias
    +bool ativo
  }
  class Matricula {
    +int64 id
    +string nomePlanoContratado
    +int64 valorContratadoCentavos
    +string dataInicio
    +string dataFim
    +optional~string~ canceladoEm
  }
  class Exercicio {
    +int64 id
    +string nome
    +string grupoMuscular
    +bool ativo
  }
  class Treino {
    +int64 id
    +string nome
    +optional~int64~ responsavelInstrutorId
    +bool ativo
  }
  class TreinoExercicio {
    +int64 id
    +int series
    +int repeticoes
    +optional~int~ descansoSegundos
    +int ordem
  }
  class AlunoTreino {
    +int64 id
    +int64 alunoId
    +int64 treinoId
    +string atribuidoEm
  }
  class RestricaoAluno {
    +int64 id
    +string categoria
    +string grupoMuscular
    +bool ativo
  }
  class Recomendacao {
    +int64 id
    +string status
    +int diasPorSemana
    +int exerciciosPorDia
    +int pontuacao
  }
  class RecomendacaoItem {
    +int64 id
    +int series
    +int repeticoes
    +int ordem
  }
  Academia "1" --> "*" Usuario
  Perfil "1" --> "*" Usuario
  Usuario "1" --> "0..1" Aluno
  Usuario "1" --> "0..1" Instrutor
  Instrutor "0..1" --> "*" Aluno : vínculo
  Academia "1" --> "*" Plano
  Aluno "1" --> "*" Matricula
  Plano "1" --> "*" Matricula
  Academia "1" --> "*" Exercicio
  Academia "1" --> "*" Treino
  Treino "1" *-- "*" TreinoExercicio
  Exercicio "1" --> "*" TreinoExercicio
  Aluno "1" --> "0..1" AlunoTreino
  Treino "1" --> "*" AlunoTreino
  Aluno "1" --> "*" RestricaoAluno
  Aluno "1" --> "*" Recomendacao
  Recomendacao "1" *-- "*" RecomendacaoItem
  Recomendacao "0..1" --> "0..1" Treino : gera ao aprovar
```

Os atributos mostrados são os principais; a lista completa está no modelo relacional.

### Camadas por módulo

Cada Controller cria o seu Service; cada Service usa um ou mais Repositories. A tabela
abaixo vem dos membros declarados em `include/traininghub/services/*.h`.

```mermaid
classDiagram
  direction LR
  class AlunoController
  class AlunoService
  class AlunoRepository
  class InstrutorRepository
  class RecomendacaoController
  class RecomendacaoService
  class RecomendacaoRepository
  class TreinoRepository
  class MotorRecomendacao {
    <<optimization>>
    +recomendar(EntradaMotor) ResultadoMotor
  }
  AlunoController ..> AlunoService
  AlunoService --> AlunoRepository
  AlunoService --> InstrutorRepository
  RecomendacaoController ..> RecomendacaoService
  RecomendacaoService --> RecomendacaoRepository
  RecomendacaoService --> TreinoRepository
  RecomendacaoService ..> MotorRecomendacao
```

| Controller | Service | Repositories usados pelo Service |
| --- | --- | --- |
| `AcademiaController` | `AcademiaService` | `AcademiaRepository` |
| `PerfilController` | `PerfilService` | `PerfilRepository` |
| `UsuarioController` | `UsuarioService` | `UsuarioRepository`, `AcademiaRepository`, `PerfilRepository` |
| `AuthController` | `AuthService` | `UsuarioRepository`, `AuthContextRepository`, `TreinoRepository` |
| `AlunoController` | `AlunoService` | `AlunoRepository`, `InstrutorRepository` |
| `InstrutorController` | `InstrutorService` | `InstrutorRepository` |
| `PlanoController` | `PlanoService` | `PlanoRepository` |
| `MatriculaController` | `MatriculaService` | `MatriculaRepository` |
| `ExercicioController` | `ExercicioService` | `ExercicioRepository` |
| `TreinoController` | `TreinoService` | `TreinoRepository` |
| `TreinoExercicioController` | `TreinoExercicioService` | `TreinoExercicioRepository`, `TreinoRepository`, `ExercicioRepository` |
| `AlunoTreinoController` | `AlunoTreinoService` | `AlunoTreinoRepository`, `TreinoRepository` |
| `RestricaoAlunoController` | `RestricaoAlunoService` | `RestricaoAlunoRepository`, `TreinoRepository` |
| `RecomendacaoController` | `RecomendacaoService` | `RecomendacaoRepository`, `TreinoRepository`; chama o motor |
| `HealthController` | — | — |

O `TreinoRepository` aparece em vários Services porque concentra a consulta da
identidade do Instrutor da sessão, usada nas checagens de vínculo.

### Segurança e otimização

```mermaid
classDiagram
  direction LR
  class AuthenticationFilter {
    +doFilter()
  }
  class SessionManager
  class AuthSession
  class ValidatedAuthContext {
    +int64 usuarioId
    +int64 academiaId
    +Role role
  }
  class Role {
    <<enumeration>>
    ADMIN
    GESTOR
    INSTRUTOR
    ALUNO
    UNKNOWN
  }
  class AuthorizationService {
    +allows(Role, Operation)$ bool
  }
  class AuthorizationGuard
  class PasswordHasher {
    <<Argon2id>>
  }
  AuthenticationFilter ..> SessionManager
  SessionManager --> AuthSession
  AuthorizationGuard ..> AuthorizationService
  AuthorizationGuard ..> ValidatedAuthContext
  ValidatedAuthContext --> Role

  class FiltroExercicios {
    +filtrarExercicios() ResultadoFiltro
  }
  class CombinacoesGrupos {
    +gerarCombinacoes() ResultadoCombinacoes
  }
  class DistribuicaoDias {
    +distribuirPorDias() DiaDistribuido[]
  }
  class PontuacaoRecomendacao {
    +pontuar() CriteriosPontuacao
  }
  class MotorRecomendacao {
    +recomendar(EntradaMotor) ResultadoMotor
    +selecionarMelhor()
  }
  MotorRecomendacao ..> FiltroExercicios
  MotorRecomendacao ..> CombinacoesGrupos
  MotorRecomendacao ..> DistribuicaoDias
  MotorRecomendacao ..> PontuacaoRecomendacao
```

Os módulos de `optimization/` são funções livres (não classes) em C++; no diagrama,
cada arquivo aparece como uma "classe" para mostrar as dependências. A enumeração
`Operation` do `AuthorizationService` tem uma entrada por operação protegida
(32 na versão final, segundo `docs/TH-58-aprovacao-recomendacao.md`).

## MER (modelo entidade-relacionamento)

Modelo conceitual: entidades e relacionamentos, sem tipos.

```mermaid
erDiagram
  ACADEMIA ||--o{ USUARIO : "tem"
  PERFIL ||--o{ USUARIO : "classifica"
  USUARIO ||--o| ALUNO : "é"
  USUARIO ||--o| INSTRUTOR : "é"
  INSTRUTOR |o--o{ ALUNO : "acompanha"
  ACADEMIA ||--o{ PLANO : "oferece"
  ACADEMIA ||--o{ MATRICULA : "registra"
  ALUNO ||--o{ MATRICULA : "contrata"
  PLANO ||--o{ MATRICULA : "origina"
  ACADEMIA ||--o{ EXERCICIO : "cataloga"
  ACADEMIA ||--o{ TREINO : "tem"
  INSTRUTOR |o--o{ TREINO : "é responsável"
  TREINO ||--o{ TREINO_EXERCICIO : "compõe"
  EXERCICIO ||--o{ TREINO_EXERCICIO : "aparece em"
  ALUNO ||--o| ALUNO_TREINO : "segue"
  TREINO ||--o{ ALUNO_TREINO : "atribuído em"
  ALUNO ||--o{ RESTRICAO_ALUNO : "tem"
  USUARIO ||--o{ RESTRICAO_ALUNO : "registra"
  ALUNO ||--o{ RECOMENDACAO : "recebe"
  USUARIO ||--o{ RECOMENDACAO : "gera / decide"
  RECOMENDACAO ||--o{ RECOMENDACAO_ITEM : "contém"
  EXERCICIO ||--o{ RECOMENDACAO_ITEM : "sugerido em"
  RECOMENDACAO |o--o| TREINO : "vira, se aprovada"
```

Leitura do modelo:

- **Academia** é a raiz do tenant. `Aluno` e `Instrutor` não têm `academia_id`: herdam a
  academia do `Usuario` (especialização 1:0..1 de usuário).
- Um aluno tem **no máximo um instrutor** e **no máximo um treino atual**
  (`ALUNO_TREINO` com `UNIQUE(aluno_id)`).
- **Matrícula** guarda um *snapshot* do plano contratado (nome, valor e duração), para
  que mudar o plano não altere contratos antigos.
- **Treino** é composto por exercícios por meio de `TREINO_EXERCICIO`, com prescrição
  (séries, repetições, descanso e ordem).
- **Recomendação** é gerada pelo motor como rascunho com itens; ao ser aprovada, gera
  exatamente um treino (`treino_id UNIQUE`).

## Modelo relacional

Tabelas, colunas, chaves e restrições, extraídos das migrations. Legenda: PK = chave
primária, FK = chave estrangeira, UK = única.

### Pessoas e comercial

```mermaid
erDiagram
  academia {
    INTEGER id PK
    TEXT nome
    TEXT cnpj UK
    TEXT email
    TEXT telefone
    INTEGER ativo
    DATETIME criado_em
  }
  perfil {
    INTEGER id PK
    TEXT nome UK
    TEXT descricao
    INTEGER ativo
    DATETIME criado_em
  }
  usuario {
    INTEGER id PK
    INTEGER academia_id FK
    INTEGER perfil_id FK
    TEXT nome
    TEXT email "UK com academia_id"
    TEXT senha_hash
    INTEGER ativo
    DATETIME criado_em
  }
  aluno {
    INTEGER id PK
    INTEGER usuario_id FK,UK
    INTEGER instrutor_id FK
    DATETIME criado_em
  }
  instrutor {
    INTEGER id PK
    INTEGER usuario_id FK,UK
    DATETIME criado_em
  }
  plano {
    INTEGER id PK
    INTEGER academia_id FK
    TEXT nome "UK com academia_id"
    TEXT descricao
    INTEGER valor_centavos
    INTEGER duracao_dias
    INTEGER ativo
    DATETIME criado_em
  }
  matricula {
    INTEGER id PK
    INTEGER academia_id FK
    INTEGER aluno_id FK
    INTEGER plano_id FK
    TEXT nome_plano_contratado
    INTEGER valor_contratado_centavos
    INTEGER duracao_contratada_dias
    DATETIME data_inicio
    DATETIME data_fim
    DATETIME cancelado_em
    DATETIME criado_em
  }
  academia ||--o{ usuario : ""
  perfil ||--o{ usuario : ""
  usuario ||--o| aluno : ""
  usuario ||--o| instrutor : ""
  instrutor |o--o{ aluno : ""
  academia ||--o{ plano : ""
  academia ||--o{ matricula : ""
  aluno ||--o{ matricula : ""
  plano ||--o{ matricula : ""
```

### Exercícios, treinos e restrições

```mermaid
erDiagram
  exercicio {
    INTEGER id PK
    INTEGER academia_id FK
    TEXT nome "UK com academia_id"
    TEXT descricao
    TEXT grupo_muscular
    INTEGER ativo
    DATETIME criado_em
  }
  treino {
    INTEGER id PK
    INTEGER academia_id FK
    TEXT nome
    TEXT descricao
    INTEGER responsavel_instrutor_id FK
    INTEGER ativo
    DATETIME criado_em
  }
  treino_exercicio {
    INTEGER id PK
    INTEGER treino_id FK
    INTEGER exercicio_id FK
    INTEGER series
    INTEGER repeticoes
    INTEGER descanso_segundos
    INTEGER ordem
    DATETIME criado_em
  }
  aluno_treino {
    INTEGER id PK
    INTEGER aluno_id FK,UK
    INTEGER treino_id FK
    DATETIME atribuido_em
  }
  restricao_aluno {
    INTEGER id PK
    INTEGER aluno_id FK
    TEXT categoria
    TEXT grupo_muscular
    TEXT descricao
    INTEGER ativo
    INTEGER criado_por_usuario_id FK
    INTEGER atualizado_por_usuario_id FK
    DATETIME criado_em
    DATETIME atualizado_em
  }
  academia {
    INTEGER id PK "ver outro grupo"
  }
  instrutor {
    INTEGER id PK "ver outro grupo"
  }
  aluno {
    INTEGER id PK "ver outro grupo"
  }
  usuario {
    INTEGER id PK "ver outro grupo"
  }
  academia ||--o{ exercicio : ""
  academia ||--o{ treino : ""
  instrutor |o--o{ treino : ""
  aluno ||--o| aluno_treino : ""
  aluno ||--o{ restricao_aluno : ""
  usuario ||--o{ restricao_aluno : ""
  treino ||--o{ treino_exercicio : ""
  exercicio ||--o{ treino_exercicio : ""
  treino ||--o{ aluno_treino : ""
```

### Recomendações

```mermaid
erDiagram
  recomendacao {
    INTEGER id PK
    INTEGER aluno_id FK
    TEXT status
    INTEGER dias_por_semana
    INTEGER exercicios_por_dia
    TEXT grupos_alvo
    INTEGER pontuacao
    INTEGER combinacoes_avaliadas
    INTEGER criado_por_usuario_id FK
    DATETIME criado_em
    INTEGER decidido_por_usuario_id FK
    DATETIME decidido_em
    TEXT motivo_rejeicao
    INTEGER treino_id FK,UK
  }
  recomendacao_item {
    INTEGER id PK
    INTEGER recomendacao_id FK
    INTEGER exercicio_id FK
    INTEGER series
    INTEGER repeticoes
    INTEGER descanso_segundos
    INTEGER ordem
  }
  aluno {
    INTEGER id PK "ver outro grupo"
  }
  usuario {
    INTEGER id PK "ver outro grupo"
  }
  exercicio {
    INTEGER id PK "ver outro grupo"
  }
  treino {
    INTEGER id PK "ver outro grupo"
  }
  aluno ||--o{ recomendacao : ""
  usuario ||--o{ recomendacao : ""
  exercicio ||--o{ recomendacao_item : ""
  recomendacao |o--o| treino : ""
  recomendacao ||--o{ recomendacao_item : ""
```

Restrições de integridade que o diagrama não mostra:

| Tabela | Restrição | Migration |
| --- | --- | --- |
| todas | `PRAGMA foreign_keys = ON`; FKs com `ON DELETE RESTRICT` a partir da 003 e o padrão do SQLite (NO ACTION) na 001; nenhuma exclusão em cascata | 001 e seguintes |
| `plano` | `valor_centavos >= 0`, `duracao_dias > 0`, `ativo IN (0,1)`, `UNIQUE(academia_id, nome)` | 006 |
| `matricula` | datas canônicas de 19 caracteres, `data_fim > data_inicio`; `cancelado_em` dentro da vigência | 007, 008 |
| `exercicio` | `grupo_muscular` entre os 11 grupos canônicos; `UNIQUE(academia_id, nome)` | 009 |
| `treino_exercicio` | `series > 0`, `repeticoes > 0`, `descanso_segundos >= 0` ou nulo, `ordem > 0`; `UNIQUE(treino_id, ordem)` e `UNIQUE(treino_id, exercicio_id)` | 011 |
| `aluno_treino` | `UNIQUE(aluno_id)`: um treino atual por aluno | 012 |
| `restricao_aluno` | `categoria` em lesao, condicao, limitacao, outra; descrição até 1000 caracteres | 013 |
| `recomendacao` | `status` em RASCUNHO, APROVADA, REJEITADA, com CHECK que amarra decisão, motivo e `treino_id` a cada status; dias de 1 a 6, exercícios por dia de 1 a 10 | 014 |
| `recomendacao_item` | `ordem = dia × 100 + posição` (dia de 1 a 6); `UNIQUE(recomendacao_id, ordem)` e `UNIQUE(recomendacao_id, exercicio_id)` | 014 |

Evolução do esquema (data de entrada na `main`):

| Migration | Conteúdo | TH | Concluído em |
| --- | --- | --- | --- |
| 001 | academia, perfil, usuario | estrutura inicial | 30/09/2026 |
| 002 | perfis canônicos (ADMIN, GESTOR, INSTRUTOR, ALUNO) | TH-25 | 02/11/2026 |
| 003, 004 | aluno, instrutor | TH-26, TH-27 | 07/11/2026 |
| 005 | vínculo aluno–instrutor | TH-30 | 09/11/2026 |
| 006 | plano | TH-36 | 26/11/2026 |
| 007 | matricula | TH-37 | 26/11/2026 |
| 008 | cancelamento de matrícula | TH-38 | 28/11/2026 |
| 009 | exercicio | TH-43 | 29/11/2026 |
| 010 | treino | TH-44 | 30/11/2026 |
| 011 | treino_exercicio | TH-45 | 30/11/2026 |
| 012 | aluno_treino | TH-46 | 30/11/2026 |
| 013 | restricao_aluno | TH-47 | 02/12/2026 |
| 014 | recomendacao, recomendacao_item | TH-58 | 03/12/2026 |

## Protótipos de interface

**Não houve protótipo em Figma ou ferramenta equivalente.** A interface foi
prototipada direto no código, em HTML, CSS e JavaScript, e evoluiu em etapas
versionadas no Git:

| Etapa | O que mudou | TH | Concluído em |
| --- | --- | --- | --- |
| Base web | Identidade visual (cores, logo, slogan), layout e página inicial | TH-21 | 28/10/2026 |
| Autenticação | Tela de login e sessão no navegador | TH-28 | 08/11/2026 |
| Telas administrativas | Alunos, instrutores, vínculo, planos, matrículas, exercícios, treinos | TH-31 a TH-33, TH-39, TH-40, TH-48, TH-49 | 16/11 a 03/12/2026 |
| Área do aluno | Minhas matrículas, Meu treino | TH-41, TH-50 | 29/11 e 03/12/2026 |
| Recomendações | Tela do motor de recomendação | TH-59 | 03/12/2026 |
| Ajustes pós-ensaio | Modal, checklist, cronômetro, página de apresentação | TH-65, TH-67 | 03/12/2026 |
| Repaginação visual | Design tokens, Dashboard, menu por perfil | TH-66 | 04/12/2026 |

Justificativa: por causa do prazo, a equipe prototipou direto em HTML e CSS e validou
as telas no navegador. Além disso, as instruções das Sprints só foram conhecidas no fim
do período, quando a interface já existia em código.

Os dois primeiros prints mostram o `public/` dos merges da TH-21 (`948046c`, 28/10/2026)
e da TH-28 (`00bec5f`, 08/11/2026). Os arquivos foram extraídos com `git archive` e
servidos pelo backend atual, com um banco temporário, porque o binário daquela época não
foi guardado. O visual é o da época; os dados vêm do banco de demonstração.

![Primeira versão da interface (TH-21)](../img/sprint02-th21-inicio.png)

![Login na primeira versão (TH-28)](../img/sprint02-th28-login.png)

![Login na versão final (TH-66)](../img/manual-login.png)

![Dashboard na versão final (TH-66)](../img/manual-dashboard.png)


## Banco de dados criado

O banco é um arquivo SQLite criado pelas migrations de `migrations/`, aplicadas em
ordem. A primeira (`001_initial_schema.sql`, com academia, perfil e usuário) entrou
no commit inicial, em **30/09/2026**, depois do prazo desta Sprint (19/09). As demais
seguiram a evolução dos módulos, conforme a tabela "Evolução do esquema" acima.

- **Conexão:** o servidor abre o banco por `config.json` (`db_clients`). Ele liga
  `PRAGMA foreign_keys = ON` em toda conexão e recusa iniciar sem isso
  (`src/database/SqliteConfig.cpp`).
- **Prova de conexão:** `GET /api/health/database` responde 200 quando o banco está
  acessível (estrutura inicial, 30/09/2026).
- **Criação de um banco novo:** `tools/inicializar_banco.py` (TH-62) aplica as 14
  migrations e cria a primeira academia e o primeiro ADMIN.
- **Integridade:** as suítes de teste criam bancos temporários com as mesmas migrations;
  a suíte `fluxos_integrados.py` termina com `integrity_check` e `foreign_key_check`.

![Banco criado: tabelas no SQLite](../img/sprint02-banco-tabelas.png)

## Projeto estruturado no GitHub

Repositório: <https://github.com/Alessandro-Mathews/trainingHub>

O commit inicial (30/09/2026) já trouxe a estrutura em camadas: `CMakeLists.txt`,
`config.json`, `include/traininghub/` e `src/` com controllers, services, repositories
e models, a primeira migration e `docs/IMPLEMENTATION_STATUS.md`. A organização final
das pastas está no [README](../../README.md#estrutura-do-projeto).

O fluxo de trabalho veio com a TH-23 (01/10/2026), em `CONTRIBUTING.md`:

- uma branch por TH (`feature/TH-XX-...`, `fix/...`, `docs/...`);
- commits no formato `TH-XX tipo: descrição`;
- Pull Request antes do merge na `main`; o CI no GitHub Actions entrou com a TH-22
  (31/10/2026).
