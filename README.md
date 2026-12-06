# TrainingHub

**Sua evolução em um só lugar.**

O TrainingHub é uma aplicação web de gestão de academias. Ela reúne num só lugar:

- o cadastro de alunos, instrutores, planos e matrículas;
- o catálogo de exercícios e a montagem dos treinos;
- a área do aluno, com o treino do dia;
- um **motor de recomendação** que propõe uma divisão semanal de treino respeitando as
  restrições de cada aluno, sempre com a aprovação do instrutor.

Projeto acadêmico de Ciência da Computação, turma 8NA (Fábrica de Software e Tópicos
Avançados).

## Objetivo

Resolver um problema comum em academias pequenas e médias:

- cadastros, matrículas e fichas de treino espalhados entre planilhas, papel e mensagens;
- restrições do aluno (lesões, condições) fora de vista de quem monta o treino.

O sistema centraliza esses dados, isolados por academia. Ele também apoia o instrutor
com uma recomendação calculada a partir do catálogo e das restrições do aluno.

## Funcionalidades por perfil

| Perfil | O que pode fazer |
| --- | --- |
| **ADMIN** | Tudo o que o GESTOR faz e mais: criar usuários GESTOR (API), consultar os dados da academia e gerenciar perfis (API). |
| **GESTOR** | Usuários INSTRUTOR e ALUNO: criar; usuários da academia: editar, ativar e desativar. Alunos e instrutores: cadastrar e vincular aluno a instrutor. Planos: cadastrar, editar e ativar/desativar. Matrículas: registrar e cancelar. Exercícios, treinos e composição. Restrições do aluno (API). Atribuição de treino (API; pela tela, via aprovação de recomendação). Gerar, ajustar, aprovar, rejeitar e excluir recomendações. |
| **INSTRUTOR** | Consultar o catálogo de exercícios. Montar e alterar os próprios treinos. Ver os alunos vinculados a ele e as restrições deles (sem a descrição). Atribuir treino (API; pela tela, via aprovação de recomendação). Gerar, ajustar, aprovar, rejeitar e excluir recomendações para os alunos vinculados. |
| **ALUNO** | Consultar o treino atual (Meu treino), com checklist do dia, progresso por dia, contador de séries, cronômetro de descanso (com −30 s / +30 s) e botão "▶ Vídeo". Consultar as próprias matrículas. |

"(API)" marca o que existe no servidor, mas ainda não tem tela; ver
[limitações](docs/limitacoes-e-roadmap.md). A autorização é sempre verificada no
servidor. A matriz completa está no
[Manual Técnico](docs/manual-tecnico.md#autorização).

## Tecnologias

| Camada | Tecnologia |
| --- | --- |
| Backend | C++20, [Drogon](https://github.com/drogonframework/drogon) 1.9.13, SQLite, Argon2 (libargon2) |
| Frontend | HTML5, CSS3, JavaScript (módulos ES), Bootstrap 5.3.3 servido localmente (`public/vendor/`) |
| Build | CMake 3.20+, Ninja, GCC do MSYS2 UCRT64, vcpkg com triplet `x64-mingw-dynamic` |
| Testes | CTest (C++), suítes Python 3 (biblioteca padrão) |
| CI | GitHub Actions (`.github/workflows/ci.yml`) |

As dependências C++ estão em [`vcpkg.json`](vcpkg.json): `drogon` (com `orm` e
`sqlite3`), `sqlite3` e `argon2`. A versão é fixada pelo baseline do vcpkg
`e456309491fd875487bf02b8a0dca76c1b1b00cc`.

## Requisitos

Para **usar** o sistema (início rápido):

- Windows 10 ou 11, 64 bits;
- Python 3.10 ou mais novo, para os scripts de `tools/`;
- um navegador atual.

Para **compilar** (build a partir do código):

- [MSYS2](https://www.msys2.org/) com o ambiente **UCRT64** e os pacotes
  `git`, `mingw-w64-ucrt-x86_64-gcc`, `mingw-w64-ucrt-x86_64-cmake`,
  `mingw-w64-ucrt-x86_64-ninja` e `mingw-w64-ucrt-x86_64-python`;
- Git e PowerShell;
- conexão com a internet no primeiro build, para o vcpkg baixar e compilar as dependências.

## Início rápido (sem compilar)

Use o pacote Windows gerado pelo CI. Ele traz o `traininghub.exe`, as DLLs,
`config.json`, `public/` e `migrations/`.

1. **Baixe o pacote e o código.**
   - Pacote: o artefato `traininghub-windows-x64-<commit>` de uma execução verde do CI
     (aba *Actions*), ou o anexo `TrainingHub-v1.0.0-windows-x64.zip` da
     [release `v1.0.0`](https://github.com/Alessandro-Mathews/trainingHub/releases/tag/v1.0.0). Extraia, por exemplo,
     em `C:\TrainingHub`.
   - Código (para os scripts de `tools/`): `git clone https://github.com/Alessandro-Mathews/trainingHub.git`
     ou o *Source code (zip)* da release.

2. **Crie o banco** com a primeira academia e o primeiro ADMIN. A senha é pedida no
   terminal. O script recusa se o banco já existir.

   ```powershell
   cd C:\caminho\do\trainingHub
   python tools\inicializar_banco.py --banco C:\TrainingHub\data\traininghub.db `
     --argon2 C:\TrainingHub\libargon2.dll `
     --academia "Academia Demo" --admin-nome "Ana Admin" --admin-email admin@exemplo.com
   ```

   O script aplica as migrations da pasta `migrations/` do pacote e mostra o
   **código da academia**: `1` num banco novo.

3. **Suba o servidor** e abra <http://127.0.0.1:8080>:

   ```powershell
   cd C:\TrainingHub
   .\traininghub.exe
   ```

   Entre com o código da academia, o e-mail e a senha do passo 2.

4. **Cadastre os usuários de demonstração** pelas telas:
   - em **Instrutores**, um instrutor (por exemplo, `instrutor@exemplo.com`);
   - em **Alunos**, um aluno com o e-mail **`aluno@exemplo.com`**, que é o usado pelo
     arquivo de demonstração;
   - no aluno, o **instrutor responsável**.

5. **Importe os dados de demonstração**, com o servidor no ar:

   ```powershell
   cd C:\caminho\do\trainingHub
   python tools\importar_dados.py tools\dados-demo.json --url http://127.0.0.1:8080 --academia-id 1 --email admin@exemplo.com
   ```

   A importação cria:
   - 33 exercícios e 3 planos;
   - os treinos "Treino A — Iniciante" e "Treino ABC — 3 dias";
   - uma restrição de Ombros para o aluno;
   - a atribuição do Treino A.

   Detalhes em [docs/importacao-json.md](docs/importacao-json.md).

6. Para ver o fluxo completo, entre como INSTRUTOR, gere uma recomendação para o aluno e
   aprove-a. Depois entre como ALUNO e abra **Meu treino**. O roteiro está em
   [docs/roteiro-demonstracao.md](docs/roteiro-demonstracao.md).

## Build a partir do código

Os passos abaixo repetem os do CI ([`.github/workflows/ci.yml`](.github/workflows/ci.yml)).
O vcpkg roda em **modo manifest**, com um checkout próprio e fixado em `build/vcpkg` e as
dependências instaladas em `build/vcpkg_installed`. Nada é instalado fora da pasta
do projeto.

1. No terminal **MSYS2 UCRT64**, instale as ferramentas e clone o vcpkg fixado:

   ```bash
   pacman -S --needed git mingw-w64-ucrt-x86_64-gcc mingw-w64-ucrt-x86_64-cmake \
     mingw-w64-ucrt-x86_64-ninja mingw-w64-ucrt-x86_64-python
   cd /c/caminho/do/trainingHub
   mkdir -p build
   git clone https://github.com/microsoft/vcpkg.git build/vcpkg
   git -C build/vcpkg checkout --detach e456309491fd875487bf02b8a0dca76c1b1b00cc
   ```

2. No **PowerShell**, na raiz do projeto, faça o bootstrap do vcpkg:

   ```powershell
   & ./build/vcpkg/bootstrap-vcpkg.bat -disableMetrics
   ```

3. De volta ao **UCRT64**, configure e compile a aplicação e os testes C++:

   ```bash
   set -euo pipefail
   test "$MSYSTEM" = UCRT64
   export VCPKG_DEFAULT_TRIPLET=x64-mingw-dynamic VCPKG_DEFAULT_HOST_TRIPLET=x64-mingw-dynamic
   export VCPKG_BINARY_SOURCES=clear VCPKG_DISABLE_METRICS=1 PYTHONUTF8=1
   workspace="$(cygpath -m "$PWD")"
   options=(
     -G Ninja
     -DCMAKE_BUILD_TYPE=Release
     -DCMAKE_C_COMPILER=gcc
     -DCMAKE_CXX_COMPILER=g++
     "-DCMAKE_TOOLCHAIN_FILE=$workspace/build/vcpkg/scripts/buildsystems/vcpkg.cmake"
     -DVCPKG_TARGET_TRIPLET=x64-mingw-dynamic
     -DVCPKG_HOST_TRIPLET=x64-mingw-dynamic
     "-DVCPKG_MANIFEST_DIR=$workspace"
     "-DVCPKG_INSTALLED_DIR=$workspace/build/vcpkg_installed"
   )
   cmake -S . -B build "${options[@]}"
   cmake -S tests -B build/security-tests "${options[@]}"
   cmake --build build --parallel 2
   cmake --build build/security-tests --parallel 2
   ```

   O primeiro configure compila todas as dependências e pode levar dezenas de minutos.

4. Deixe as DLLs no `PATH` para executar e testar:

   ```bash
   installed="$PWD/build/vcpkg_installed/x64-mingw-dynamic"
   export PATH="$installed/bin:$installed/tools/openssl:$PWD/build:$PATH"
   ```

**vcpkg já instalado em outra pasta (modo clássico).** Se você já tem um vcpkg
compartilhado com as dependências instaladas, por exemplo em `C:\Projetos\vcpkg`,
configure com `-DCMAKE_TOOLCHAIN_FILE=C:/Projetos/vcpkg/scripts/buildsystems/vcpkg.cmake`,
`-DVCPKG_TARGET_TRIPLET=x64-mingw-dynamic` e `-DVCPKG_MANIFEST_MODE=OFF`. **Não** combine
o modo manifest com `VCPKG_INSTALLED_DIR` apontando para a árvore compartilhada: isso
apaga e recompila as dependências dela. Veja o incidente em
[docs/TH-52-57-motor-recomendacao.md](docs/TH-52-57-motor-recomendacao.md#build-local-vcpkg).

### Problema conhecido: erro de fork do MSYS2

Em algumas máquinas Windows, o MSYS2 falha ao criar processos, com mensagens como:

```
child_copy: cygheap read copy failed
dofork: child -1 - forked process ... died unexpectedly
```

O erro é intermitente nos comandos simples, e basta repeti-los. No build do vcpkg, ele
derrubou a compilação do OpenSSL e deixou o ambiente local sem Drogon. Alternativas:

- rode o bootstrap e os builds do vcpkg pelo PowerShell, com só o UCRT64 no `PATH`;
- não compile o vcpkg pelo Git Bash;
- **use o pacote do CI** (início rápido): o GitHub Actions compila e testa a cada PR e
  publica o pacote como artefato, sem depender da máquina local.

## Banco de dados e migrations

- Banco SQLite, arquivo definido em `config.json` (`db_clients[0].filename`, padrão
  `./data/traininghub.db`, relativo à pasta de onde o servidor é iniciado).
- O esquema está em `migrations/001_*.sql` a `014_*.sql`. **O servidor não aplica
  migrations sozinho.** Um banco novo é criado por `tools/inicializar_banco.py`, que
  aplica todas em ordem.
- Migrations são incrementais e imutáveis: uma mudança de esquema entra como a próxima
  numeração. Num banco existente, a migration nova é aplicada manualmente, com o
  servidor parado e depois de um backup. O procedimento está no
  [Manual Técnico](docs/manual-tecnico.md#manutenção-e-continuidade).
- As chaves estrangeiras são ligadas em toda conexão (`foreign_keys = ON`).

## Configuração

`config.json` (Drogon):

| Chave | Padrão | Uso |
| --- | --- | --- |
| `listeners[0].address` / `port` | `127.0.0.1` / `8080` | Endereço do servidor |
| `app.document_root` | `./public` | Arquivos do frontend |
| `app.session_timeout` | `1800` | Tempo da sessão, em segundos |
| `app.session_same_site` | `Strict` | Atributo do cookie `JSESSIONID` |
| `db_clients[0].filename` | `./data/traininghub.db` | Arquivo do banco |
| `db_clients[0].connection_number` | `1` | Uma conexão SQLite, que serializa as escritas |

Não há variáveis de ambiente obrigatórias nem credenciais no repositório.

## Executar

```bash
./build/traininghub.exe      # a partir da raiz do projeto, no UCRT64 com o PATH do passo 4
```

Abra <http://127.0.0.1:8080>. A página de apresentação fica em `/inicio.html`.

## Vídeos de apresentação

- **Apresentação completa (16:9, ≈ 5 min 40 s):** <https://youtu.be/LD7jfY3yAm4>
- **Divulgação (9:16, Instagram):** <https://www.instagram.com/reel/Dgl-FlbBQkG/>

Roteiro e planejamento: [Sprint 12, "Vídeos"](docs/entrega/sprint-12.md#vídeos).

## Testes

Com o build feito e o `PATH` do passo 4:

```bash
ctest --test-dir build/security-tests --output-on-failure --no-tests=error
python tests/fluxos_integrados.py       # um exemplo; o CI roda as 32 suítes
```

- **CTest:** 11 testes C++. Cobrem a matriz de autorização, a segurança, as FKs do
  SQLite, o ciclo de vida da matrícula, os Repositories e o motor de recomendação.
- **Python:** 32 suítes em `tests/`, entre integração HTTP, interface e fluxo integrado.
  Cada suíte sobe o servidor com um **banco temporário**; o banco de desenvolvimento
  nunca é usado.
- A lista completa e a ordem estão no `ci.yml`. Não rode Python com `-O`: as suítes
  usam `assert`.

## Estrutura do projeto

```
trainingHub/
├── .github/workflows/ci.yml   CI: build, testes e pacote Windows
├── CMakeLists.txt             build da aplicação
├── vcpkg.json                 dependências C++
├── config.json                configuração do servidor
├── include/traininghub/       cabeçalhos: controllers, services, repositories,
│                              models, security, database, optimization
├── src/                       implementação, na mesma divisão; main.cpp
├── migrations/                001 a 014, esquema SQLite
├── public/                    frontend: index.html, login.html, inicio.html, js/, css/,
│                              images/, vendor/bootstrap
├── tests/                     testes C++ (CTest) e suítes Python
├── tools/                     inicializar_banco.py, importar_dados.py, dados-demo.json,
│                              gerar_pdf_entrega.py
└── docs/                      manuais, documentos por TH (TH-*.md) e docs/entrega/
```

## Documentação

- [Manual do Usuário](docs/manual-usuario.md)
- [Manual Técnico](docs/manual-tecnico.md), com arquitetura, banco, APIs e o motor de recomendação
- [Roteiro de demonstração](docs/roteiro-demonstracao.md)
- [Limitações conhecidas e roadmap](docs/limitacoes-e-roadmap.md)
- [Estado da implementação](docs/IMPLEMENTATION_STATUS.md)
- [Entrega das Sprints](docs/entrega/README.md) (fontes do PDF de entrega)
- Documentos por entrega: `docs/TH-*.md`
- Fluxo de contribuição: [CONTRIBUTING.md](CONTRIBUTING.md)

## Equipe

- Alessandro Mathews Cardoso Dornelas dos Santos
- Eduardo Rafael Silva Santos
- Gabryella Tainá Melo Silva
- Luis Gabriel da Silva Araújo
- Victhor Emanuel Soares Brito
