# PROJECT_CONTEXT.md — TrainingHub

> Documento de handoff para continuidade do projeto em outro chat/conta.
>
> Objetivo: permitir que outro assistente compreenda rapidamente o estado do TrainingHub, respeite os contratos existentes e ajude a finalizar o projeto sem refazer decisões já tomadas ou quebrar funcionalidades implementadas.

## 1. Visão geral

**Projeto:** TrainingHub  
**Curso/Turma:** Ciência da Computação — 8NA  
**Domínio:** Gestão de academias, alunos, instrutores, planos, matrículas, exercícios e treinos.

O TrainingHub é uma aplicação web para gestão de academias. O sistema centraliza funcionalidades administrativas e operacionais, possui arquitetura em camadas, autenticação por sessão, autorização por perfil, isolamento por academia e testes automatizados.

O projeto também prevê um componente computacional avançado em C++ relacionado a processamento/otimização de treinos.

## 2. Equipe

- Alessandro Mathews Cardoso Dornelas dos Santos
- Eduardo Rafael Silva Santos
- Gabryella Tainá Melo Silva
- Luis Gabriel da Silva Araujo
- Victhor Emanuel Soares Brito

## 3. Repositório e ambiente

GitHub:

https://github.com/Alessandro-Mathews/trainingHub

Ambiente local principal:

```text
Windows: C:\Projetos\trainingHub
MSYS2:   /c/Projetos/trainingHub
vcpkg:   C:\Projetos\vcpkg
MSYS2:   C:\msys64
```

Branch principal:

```text
main
```

Fluxo normalmente utilizado:

```text
feature/TH-XX-...
        ↓
implementação
        ↓
testes
        ↓
revisão independente
        ↓
commit
        ↓
push
        ↓
Pull Request
        ↓
GitHub Actions
        ↓
merge
```

## 4. Stack tecnológica

### Backend
- C++20
- Drogon 1.9.13
- SQLite
- Argon2
- REST + JSON

### Frontend
- HTML5
- CSS3
- JavaScript
- Bootstrap 5.3.3 local

### Build e desenvolvimento
- CMake
- Ninja
- GCC/G++ via MSYS2 UCRT64
- vcpkg `x64-mingw-dynamic`

### Qualidade / DevOps
- Git
- GitHub
- GitHub Actions
- CTest
- testes de integração em Python

### Sistema operacional principal
- Windows 11

## 5. Arquitetura

```text
Browser / Interface Web
        ↓
Controllers
        ↓
Services
        ↓
Repositories
        ↓
SQLite
```

Outros componentes relevantes:

```text
Security / Authorization
Database / Migrations
Tests
Optimization
```

Responsabilidades:
- **Controllers:** recebem requisições HTTP e retornam respostas.
- **Services:** concentram regras de negócio.
- **Repositories:** acesso e persistência de dados.
- **Security:** autenticação, autorização e contexto do usuário.
- **Database:** migrations e integração com SQLite.
- **Optimization:** componente computacional avançado relacionado aos treinos.

## 6. Organização do projeto

```text
trainingHub/
├── docs/
├── include/
│   └── traininghub/
│       ├── controllers/
│       ├── models/
│       ├── repositories/
│       ├── services/
│       ├── security/
│       ├── database/
│       └── optimization/
├── src/
│   ├── controllers/
│   ├── models/
│   ├── repositories/
│   ├── services/
│   ├── security/
│   ├── database/
│   └── optimization/
├── public/
├── templates/
├── migrations/
├── tests/
├── data/
├── CMakeLists.txt
├── config.json
└── .gitignore
```

## 7. Regras fundamentais

### 7.1 Multi-tenancy
O sistema é multi-tenant por academia.

Regra fundamental:

> Dados pertencentes a uma academia não podem ser acessados ou alterados por usuários de outra academia.

Nunca ampliar uma consulta sem validar o contexto da academia.

### 7.2 Perfis canônicos

```text
Administrador → ADMIN
Gestor        → GESTOR
Instrutor     → INSTRUTOR
Aluno         → ALUNO
```

Não criar aliases, comparações frouxas ou permissões implícitas sem revisar o contrato existente.

### 7.3 Autenticação
O sistema utiliza **sessões de servidor**, não JWT.

Endpoints:

```text
POST /api/auth/login
GET  /api/auth/me
POST /api/auth/logout
```

A sessão identifica:
- userId
- academiaId
- perfilId

Cookie:

```text
JSESSIONID
HttpOnly
SameSite=Strict
Secure=false em ambiente local
timeout aproximado: 1800s
```

Login usa:
- academia_id
- email
- senha

### 7.4 Segurança
As regras de autorização devem ser aplicadas no backend.

Nunca confiar apenas em:
- menu oculto;
- botão desabilitado;
- validação JavaScript.

O backend deve validar:
- autenticação;
- perfil;
- academia;
- vínculo;
- ownership;
- situação do registro;
- regras específicas do módulo.

## 8. Contratos HTTP gerais

Padrões frequentes:

```text
200 — sucesso
400 — entrada/requisição inválida
401 — sessão ausente ou inválida
403 — usuário autenticado sem autorização
404 — recurso não encontrado ou ocultado por regra de segurança
409 — conflito esperado / concorrência
500 — erro interno inesperado
```

Cuidados:
- JSON estrito;
- rejeição de chaves duplicadas;
- validação de content-type;
- rejeição de query params inesperados;
- IDs `int64`;
- cuidado com valores acima de `2^53`;
- não mapear indiscriminadamente erros SQLite para 409;
- autenticação antes de validações que possam vazar dados.

## 9. Banco de dados

Banco principal:

```text
SQLite
```

Arquivo de desenvolvimento:

```text
data/traininghub.db
```

As migrations são incrementais.

**Não alterar migrations antigas já integradas.**

Principais entidades acumuladas:
- academia
- perfil
- usuario
- aluno
- instrutor
- plano
- matricula
- exercicio
- treino
- treino_exercicio
- aluno_treino

## 10. THs concluídas — resumo

### Base / Segurança / Usuários
- TH-23 — Workflow/documentação
- TH-20 — Perfil
- TH-19 — Usuário
- TH-21 — Base Web
- TH-22 — CI
- TH-24 — Autenticação
- TH-25 — Autorização
- TH-26 — Aluno
- TH-27 — Instrutor
- TH-28 — Interface Web de autenticação
- TH-29 — Testes Auth/Authz
- TH-30 — Vínculo Aluno-Instrutor
- TH-63 — Edição/status de usuários
- TH-31 — Interface administrativa de Alunos
- TH-32 — Interface administrativa de Instrutores
- TH-33 — Interface de vínculo Aluno-Instrutor
- TH-34 — Autorização consolidada dos módulos
- TH-35 — Testes Alunos/Instrutores

### Comercial
- TH-36 — Planos
- TH-37 — Matrículas
- TH-38 — Ciclo de vida da Matrícula
- TH-39 — Interface administrativa Planos
- TH-40 — Interface administrativa Matrículas
- TH-41 — Consulta da matrícula pelo Aluno
- TH-42 — Testes de integração comercial

### Exercícios e Treinos
- TH-43 — Exercícios
- TH-44 — Treinos
- TH-45 — Exercícios dentro do Treino
- TH-46 — Atribuição de treino ao aluno

## 11. Base Web — TH-21

Identidade visual:

```text
Primária:      #0F172A
Verde:         #22C55E
Verde escuro:  #16A34A
Cinza:         #94A3B8
Cinza claro:   #E2E8F0
Fundo:         #F7F9FC
```

Logo:

```text
public/images/traininghub-logo.png
```

Slogan:

```text
Sua evolução em um só lugar
```

## 12. Usuários — TH-63

Endpoints:

```text
PUT /api/usuarios/{id}
PUT /api/usuarios/{id}/status
```

Regras importantes:
- tenant validado;
- registro de outra academia retorna 404;
- autoedição permitida;
- autodesativação proibida;
- duplicidade de e-mail no mesmo tenant retorna 409.

## 13. Vínculo Aluno-Instrutor — TH-30

Endpoints:

```text
GET /api/alunos/{alunoId}/instrutor
PUT /api/alunos/{alunoId}/instrutor
```

Relacionamento N:1 opcional.

## 14. Planos — TH-36

Modelo:

```text
id
academia_id
nome
descricao
valor_centavos
duracao_dias
ativo
criado_em
```

Regras:
- `valor_centavos >= 0`
- `duracao_dias > 0`
- UNIQUE `(academia_id, nome)`
- sem DELETE;
- inativos continuam consultáveis/editáveis.

Autorização administrativa:
- ADMIN
- GESTOR

## 15. Matrículas — TH-37/38/41

A matrícula funciona como registro comercial histórico.

Snapshot:
```text
nome_plano_contratado
valor_contratado_centavos
duracao_contratada_dias
```

Situações públicas:

```text
ATIVA
INATIVA
CANCELADA
```

Campo de cancelamento:

```text
cancelado_em
```

Self-service:

```text
GET /api/me/matriculas
```

## 16. Exercícios — TH-43

Migration:

```text
009
```

Regras:
- tenant por academia;
- nome único por academia;
- descrição opcional;
- ativo/inativo;
- sem DELETE;
- `grupo_muscular` obrigatório.

Valores canônicos:

```text
Peitoral
Costas
Ombros
Bíceps
Tríceps
Antebraços
Abdômen
Quadríceps
Posteriores de coxa
Glúteos
Panturrilhas
```

Autorização:

```text
ADMIN/GESTOR → read/manage
INSTRUTOR → read
ALUNO → sem acesso administrativo
```

## 17. Treinos — TH-44

Migration:

```text
010
```

Campos:

```text
id
academia_id
nome
descricao
responsavel_instrutor_id
ativo
criado_em
```

Regras:
- Treino pertence à Academia;
- responsável Instrutor é opcional;
- nomes duplicados são permitidos;
- sem DELETE;
- inativos permanecem consultáveis.

Autorização:
- ADMIN/GESTOR: gerenciamento completo;
- INSTRUTOR: leitura tenant-wide;
- INSTRUTOR: cria próprio treino;
- INSTRUTOR: altera/status apenas treino próprio;
- ALUNO: sem acesso administrativo.

## 18. Exercícios dentro do Treino — TH-45

Migration:

```text
011
```

Entidade:

```text
treino_exercicio
```

Campos lógicos:

```text
id
treino_id
exercicio_id
series
repeticoes
descanso_segundos
ordem
```

Constraints:

```text
UNIQUE(treino_id, exercicio_id)
UNIQUE(treino_id, ordem)
```

Regras:
- series > 0
- repeticoes > 0
- descanso >= 0 ou null
- ordem > 0
- gaps permitidos
- exercício inativo existente pode permanecer
- nova associação/swap para exercício inativo é bloqueada
- DELETE físico da associação

Endpoints:

```text
POST   /api/treinos/{treinoId}/exercicios
GET    /api/treinos/{treinoId}/exercicios
PUT    /api/treinos/{treinoId}/exercicios/{id}
DELETE /api/treinos/{treinoId}/exercicios/{id}
```

## 19. Atribuição de treino ao aluno — TH-46

Implementada e revisada independentemente.

Branch usada:

```text
feature/TH-46-atribuicao-treino-aluno
```

Base conhecida da implementação:

```text
596e543f4c23f035022f3fdd7ed639b6c2270339
```

Migration:

```text
012_aluno_treino.sql
```

Tabela:

```text
aluno_treino
```

Campos:

```text
id INTEGER PRIMARY KEY AUTOINCREMENT
aluno_id INTEGER NOT NULL UNIQUE
treino_id INTEGER NOT NULL
atribuido_em DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
```

FKs:
- Aluno RESTRICT
- Treino RESTRICT

Sem `academia_id` redundante.

### Regra principal
Um aluno possui **um único treino atual**.

Sem histórico nesta TH.

Reatribuição atualiza a mesma associação.

### Endpoints

```text
PUT /api/alunos/{alunoId}/treino
GET /api/alunos/{alunoId}/treino
GET /api/me/treino
```

### PUT
Body estrito:

```json
{
  "treino_id": 123
}
```

Idempotência:
- mesmo treino mantém ID;
- mesmo treino mantém `atribuido_em`;
- troca mantém o ID da associação;
- troca atualiza `atribuido_em`.

### Treino inativo
- não pode ser usado em nova atribuição;
- não pode ser novo alvo em troca;
- se já estava atribuído e depois foi inativado, permanece consultável;
- repetir exatamente o mesmo treino inativo já atribuído é permitido.

### Regras do Aluno
Para nova associação/troca, o aluno precisa estar elegível.

Associação existente permanece consultável administrativamente mesmo se posteriormente o aluno deixar de estar elegível.

### Regras do Instrutor
Instrutor pode atribuir treino apenas quando:
1. aluno está atualmente vinculado a ele;
2. treino é atualmente de responsabilidade dele.

Para leitura administrativa:
- precisa continuar vinculado ao aluno;
- não precisa continuar responsável pelo treino já atribuído.

### Autorização

Novas operações:

```text
AlunosTreinoRead
AlunosTreinoManage
TreinosSelfRead
```

Matriz:

```text
ADMIN      Read sim | Manage sim | Self não
GESTOR     Read sim | Manage sim | Self não
INSTRUTOR  Read condicional | Manage condicional | Self não
ALUNO      Read não | Manage não | Self sim
UNKNOWN    tudo negado
```

### Resposta pública

```json
{
  "treino": {
    "id": 1,
    "nome": "Treino A",
    "descricao": null,
    "ativo": true,
    "atribuido_em": "2026-...",
    "exercicios": [
      {
        "id": 10,
        "exercicio_id": 4,
        "nome": "Supino",
        "descricao": null,
        "grupo_muscular": "Peitoral",
        "ativo": true,
        "series": 4,
        "repeticoes": 10,
        "descanso_segundos": 60,
        "ordem": 1
      }
    ]
  }
}
```

Sem treino:

```json
{
  "treino": null
}
```

### Referência viva
Não existe snapshot do treino.

As consultas usam:
- estado atual do Treino;
- composição atual;
- dados atuais dos Exercícios.

Exercício posteriormente inativado permanece visível com `"ativo": false`.

Treino vazio retorna:

```json
"exercicios": []
```

### Revisão independente
Resultado:

```text
BLOCKER:   0
IMPORTANT: 0
MINOR:     0
APPROVED FOR COMMIT: SIM
```

Validações repetidas:

```text
CTest: 7/7
TH-46 HTTP: 292 verificações
```

## 20. Testes e qualidade

O projeto possui testes em C++ e Python para:
- autenticação;
- autorização;
- usuários;
- alunos;
- instrutores;
- vínculo aluno-instrutor;
- planos;
- matrículas;
- ciclo de vida;
- exercícios;
- treinos;
- composição de treinos;
- atribuição de treino ao aluno.

Também já foram utilizados:
- integração real;
- Repository compilado;
- bindings/callbacks reais;
- segunda conexão SQLite;
- probes adversariais;
- mutation testing;
- validação de migrations;
- proteção do banco persistente.

## 21. Execução local

No MSYS2 UCRT64:

```bash
cd /c/Projetos/trainingHub
cmake --build build
./build/traininghub.exe
```

Endereço local usual:

```text
http://127.0.0.1:8080
```

Configuração:

```text
config.json
```

## 22. Política Git

Não executar automaticamente sem autorização explícita:

```text
git add
git commit
git push
git merge
git rebase
```

O usuário executa os comandos manualmente.

Antes de liberar commit:
1. revisar diff;
2. executar testes;
3. fazer revisão independente;
4. corrigir findings;
5. repetir gate;
6. só então liberar staging/commit.

## 23. Forma recomendada de trabalhar

### Antes de implementar
- ler a TH;
- ler documentação relacionada;
- inspecionar código real;
- identificar migrations;
- identificar testes;
- listar contratos;
- listar riscos de regressão.

### Depois
Definir explicitamente:
- endpoints;
- autorização;
- modelo;
- status HTTP;
- validações;
- registros inativos;
- tenant;
- concorrência;
- escopo;
- fora de escopo.

### Validação
Rodar:
- testes focais;
- CTest;
- suítes Python relevantes;
- regressões de módulos dependentes.

### Revisão independente
Classificar findings em:
- BLOCKER
- IMPORTANT
- MINOR

## 24. Regras para outro assistente

1. Leia os arquivos reais antes de implementar.
2. Não confie apenas neste documento.
3. Use `docs/`, migrations e testes como fontes principais.
4. Não invente contratos.
5. Não simplifique autorização.
6. Não remova validações por conveniência.
7. Não altere migrations antigas.
8. Não introduza JWT.
9. Não remova isolamento por academia.
10. Não transforme IDs em `double`.
11. Não exponha registros cross-tenant.
12. Não faça commit/push/merge sem autorização.
13. Preserve MSYS2 UCRT64.
14. Preserve vcpkg `x64-mingw-dynamic`.
15. Em divergência entre documentação e código, reporte antes de alterar.

## 25. Documentação acadêmica / Sprints

As instruções detalhadas das Sprints foram conhecidas pela equipe apenas no final do período.

A documentação está sendo reconstruída retrospectivamente com base no que foi realmente desenvolvido.

Regra:

> Não afirmar que uma funcionalidade estava concluída em determinada Sprint se ela não estava.

Sprints já estruturadas:
- Sprint 01 — Planejamento
- Sprint 02 — Arquitetura e Modelagem
- Sprint 03 — Estrutura Inicial Funcionando
- Sprint 04 — Primeiro Módulo Completo
- Sprint 05 — Segundo Módulo Funcionando
- Sprint 06 — Aprimoramento
- Sprint 07 — Sistema Quase Completo
- Sprint 08 — Sistema Praticamente Concluído
- Sprint 09 — Testes Completos
- Sprint 10 — Release Candidate
- Sprint 11 — Preparação para Entrega
- Sprint 12 — Versão Final

A equipe não participou da Pré-Banca prevista na Sprint 06.

## 26. Pendências para a entrega final

### Documentação
- criar README completo;
- finalizar Manual do Usuário;
- finalizar Manual Técnico;
- revisar documentação final;
- revisar diagramas;
- consolidar documentação das Sprints.

### Frontend
Algumas telas administrativas ainda podem estar em desenvolvimento.

Antes de afirmar que uma tela está pronta:
- verificar arquivo real;
- executar o sistema;
- validar navegação.

### Componente avançado
É necessário verificar o estado real do componente:

```text
processamento / otimização
```

A Sprint 12 exige que esse componente esteja integrado ao produto final.

Essa é uma das principais pendências a auditar.

### Release final
Antes do Code Freeze:
- concluir funcionalidades essenciais;
- executar todos os testes;
- corrigir findings;
- concluir documentação;
- atualizar README;
- criar tag/release;
- preparar dados de demonstração;
- preparar vídeos;
- ensaiar apresentação.

## 27. README ainda pendente

No momento da criação deste arquivo, o projeto ainda não possuía README completo.

Conteúdo necessário:
- nome;
- descrição;
- objetivo;
- tecnologias;
- requisitos;
- dependências;
- instalação;
- vcpkg;
- MSYS2;
- CMake;
- Ninja;
- banco;
- migrations;
- build;
- execução;
- testes;
- estrutura;
- integrantes.

## 28. Manual do Usuário

Deve abordar:
- apresentação;
- público-alvo;
- acesso;
- login;
- Dashboard;
- Alunos;
- Instrutores;
- Planos;
- Matrículas;
- Exercícios;
- Treinos;
- atribuição do treino;
- consulta pelo aluno;
- mensagens;
- validações;
- logout.

Usar prints reais.

## 29. Manual Técnico

Deve abordar:
- arquitetura;
- tecnologias;
- dependências;
- estrutura;
- banco;
- migrations;
- autenticação;
- autorização;
- APIs;
- configuração;
- build;
- execução;
- testes;
- CI;
- manutenção;
- processamento/otimização.

## 30. Sprint 12 — requisitos críticos

Verificar antes de considerar concluído:
- sistema finalizado;
- bugs críticos corrigidos;
- Code Freeze;
- tag/release;
- README;
- manuais;
- componente avançado integrado;
- vídeo horizontal 16:9;
- vídeo vertical 9:16;
- ensaio da apresentação.

## 31. Primeira auditoria recomendada no novo chat

A primeira tarefa deve ser READ-ONLY.

Ordem sugerida:

```text
1. Git/status/branch/base
2. docs/
3. migrations/
4. autenticação
5. autorização
6. usuários
7. alunos/instrutores
8. planos/matrículas
9. exercícios
10. treinos
11. treino_exercicio
12. aluno_treino
13. frontend
14. tests/
15. CI
16. optimization/
17. README
18. documentação final
```

## 32. Prompt inicial sugerido

```text
Estou finalizando um projeto acadêmico chamado TrainingHub.

O repositório contém documentação das THs, regras de negócio, migrations e testes.

Leia primeiro o arquivo PROJECT_CONTEXT.md e depois confirme cada ponto importante consultando os arquivos reais do projeto.

Não implemente nada ainda.

Quero uma auditoria READ-ONLY do estado atual.

Regras:
- não assuma funcionalidades;
- não altere migrations antigas;
- preserve multi-tenancy por academia;
- preserve autenticação por sessão;
- preserve autorização atual;
- não faça git add/commit/push/merge;
- não altere arquivos nesta primeira etapa;
- trate testes existentes como evidência, mas revise também se eles cobrem os contratos;
- quando documentação e código divergirem, reporte a divergência.

Entregue:
1. branch/base/status;
2. módulos concluídos;
3. módulos incompletos;
4. frontend realmente disponível;
5. endpoints existentes;
6. migrations existentes;
7. testes existentes e estado;
8. documentação existente;
9. estado do componente optimization;
10. estado do README;
11. pendências críticas para a entrega final;
12. riscos;
13. ordem recomendada para concluir o projeto.

Não implemente nada até eu aprovar o plano.
```

## 33. Observação final

Este arquivo é um **handoff de contexto**.

Ele não substitui:
- código-fonte;
- documentação específica das THs;
- migrations;
- testes.

Em caso de divergência:
1. confirmar no código atual;
2. consultar a documentação da TH;
3. consultar migration;
4. consultar testes;
5. somente então decidir a correção.

O objetivo é **continuar o projeto, não recomeçá-lo**.
