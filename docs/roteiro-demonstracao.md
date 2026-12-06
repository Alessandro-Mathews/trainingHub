# Roteiro de demonstração — TrainingHub

Roteiro da apresentação ao vivo (5 a 6 minutos). Segue os mesmos blocos e falas do
vídeo 16:9 ([Sprint 12, "Vídeos"](entrega/sprint-12.md#vídeos)), para que vídeo e banca
contem a mesma história. O vídeo publicado está em <https://youtu.be/LD7jfY3yAm4>. A
demonstração usa um banco novo, com os dados de demonstração. **Nunca use o banco de desenvolvimento.**

## Preparação (na véspera)

### 1. Banco e dados

Siga o [Início rápido do README](../README.md#início-rápido-sem-compilar) numa pasta
só para a demonstração, por exemplo `C:\TrainingHub-demo`:

1. Extraia o pacote da versão final em `C:\TrainingHub-demo`: o anexo
   `TrainingHub-v1.0.0-windows-x64.zip` da release `v1.0.0`.
2. Crie o banco com `tools\inicializar_banco.py`:
   - academia "Academia Demo";
   - ADMIN `admin@exemplo.com`.
3. Suba o servidor e entre como ADMIN.
4. Pela tela **Instrutores**, crie `instrutor@exemplo.com`.
5. Pela tela **Alunos**, crie a aluna Ana (`aluno@exemplo.com`), citada nas falas, e
   defina o instrutor responsável.
6. Importe os dados, com o servidor no ar:
   `python tools\importar_dados.py tools\dados-demo.json --url http://127.0.0.1:8080 --academia-id 1 --email admin@exemplo.com`.
   A importação cria:
   - 33 exercícios e 3 planos;
   - 2 treinos;
   - a restrição de **Ombros** (lesão) do aluno;
   - a atribuição do "Treino A — Iniciante".
7. Pela tela **Matrículas**, matricule o aluno no plano "Mensal".
8. Pare o servidor (Ctrl+C) e copie o banco:
   `data\traininghub.db` → `data\traininghub-demo-pronto.db`. Essa cópia é o plano B.

Senhas: use as mesmas nos três usuários e anote-as fora do material projetado.

### 2. Máquina e navegador

- [ ] Servidor iniciado em `C:\TrainingHub-demo` e <http://127.0.0.1:8080> abrindo.
- [ ] Três janelas, ou perfis, do navegador, cada uma já no login:
  - ADMIN;
  - INSTRUTOR;
  - ALUNO, com a janela estreita (DevTools em 390 px) para simular o celular.

  O cookie de sessão é único por perfil de navegador. Uma janela anônima serve como
  segunda sessão.
- [ ] Zoom 100%, notificações desligadas, sem favoritos nem extensões visíveis.
- [ ] Cenas animadas (arquivos HTML: intro, Alessandro, Eduardo, Gabryella, Luis,
  Victhor) abertas na ordem dos blocos, prontas para tela cheia.
- [ ] Aba auxiliar com a última execução verde do CI no GitHub Actions, para perguntas.
- [ ] Vídeo 16:9 gravado, no computador e num pendrive (plano B).

## Roteiro (5 a 6 min)

É o mesmo roteiro do vídeo 16:9: mesma divisão por integrante, mesmas falas e mesmos
tempos. Ao vivo, as cenas animadas são exibidas em tela cheia e as telas reais são
mostradas no sistema, nos blocos 3, 4 e 5.

Duração alvo: 5 a 6 minutos (limite: 10 minutos). As telas reais entram por cima da
narração, sem aumentar o tempo.

- **Narração:** gravada por cada integrante, um arquivo por passo (`NN-nome-pN.m4a`).
- **Cenas animadas:** arquivos HTML (intro, Alessandro, Eduardo, Gabryella, Luis,
  Victhor), gravados em tela cheia a 1920 × 1080.
- **Telas reais:** gravações do sistema (pacote da release `v1.0.0`, dados de
  demonstração importados).

| Bloco | Quem fala | Tempo aprox. | Visual |
| --- | --- | --- | --- |
| 0 | — | 0:06 | Vinheta de abertura (intro) |
| 1 | Alessandro Mathews | 0:50 | Cenas "Problema e Solução" |
| 2 | Eduardo Rafael | 0:55 | Cenas "Arquitetura" |
| 3 | Gabryella Tainá | 1:00 | Cenas "Perfis e Gestão", alternando com telas reais de Alunos e Planos |
| 4 | Luis Gabriel | 1:00 | Cenas "Exercícios e Treinos", alternando com o Meu treino real no modo celular |
| 5 | Victhor Emanuel | 1:45 | Cenas "Motor e Qualidade", alternando com a geração e aprovação real da recomendação |
| 6 | — | 0:06 | Logo final e link do repositório |
| | **Total** | **≈ 5:40** | |

### 1. Alessandro Mathews — Problema e solução

| Passo | Fala | Na tela |
| --- | --- | --- |
| 1 | "O gerenciamento de uma academia envolve muito mais do que apenas cadastrar alunos." | "O desafio" |
| 2 | "É necessário organizar usuários, instrutores, planos, matrículas, exercícios e treinos, mantendo todas essas informações integradas e seguras." | Módulos surgindo |
| 3 | "Quando esses dados ficam espalhados entre planilhas, anotações ou sistemas diferentes, o acompanhamento das atividades pode se tornar mais difícil." | Módulos espalhados, ligações quebradas |
| 4 | "Foi a partir desse problema que surgiu o TrainingHub." | Módulos convergem para o hub |
| 5 | "O TrainingHub é uma aplicação web desenvolvida para centralizar a gestão de academias em um único ambiente." | Ligações verdes |
| 6 | "Através do sistema, é possível trabalhar com usuários, alunos, instrutores, planos, matrículas, exercícios e treinos, além de aplicar diferentes níveis de acesso de acordo com o perfil de cada usuário." | Módulos acesos + perfis |
| 7 | "A proposta é tornar a gestão mais organizada e facilitar tanto o trabalho administrativo quanto o acompanhamento dos alunos." | Benefícios |

### 2. Eduardo Rafael — Tecnologias e arquitetura

| Passo | Fala | Na tela |
| --- | --- | --- |
| 1 | "O TrainingHub foi desenvolvido principalmente utilizando C++20 no backend, com o framework Drogon responsável pela estrutura da aplicação web e pelas APIs HTTP." | Backend |
| 2 | "Para persistência dos dados, utilizamos SQLite, e as senhas são protegidas com Argon2." | Dados |
| 3 | "A interface foi construída utilizando HTML, CSS, JavaScript e Bootstrap." | Interface |
| 4 | "Também utilizamos CMake e Ninja na compilação, vcpkg para as dependências, Git para controle de versão e GitHub para organização e integração contínua." | Ferramentas |
| 5 | "A arquitetura do sistema foi organizada em camadas." | Cinco camadas |
| 6 | "A interface envia as requisições para os Controllers…" | Seta 1 |
| 7 | "…que encaminham as operações para os Services, onde ficam as principais regras de negócio." | Seta 2 |
| 8 | "Os Services utilizam os Repositories…" | Seta 3 |
| 9 | "…para acessar e persistir os dados no SQLite." | Seta 4 |
| 10 | "É também nos Services que o motor de recomendação é usado." | Requisição percorre as camadas + motor |
| 11 | "Essa separação permitiu manter o projeto mais organizado e facilitar a implementação e a manutenção dos módulos." | Frase final |

### 3. Gabryella Tainá — Perfis, isolamento, gestão e restrições

| Passo | Fala | Na tela |
| --- | --- | --- |
| 1 | "O sistema possui autenticação baseada em sessão e trabalha com diferentes perfis de usuário: Administrador, Gestor, Instrutor e Aluno." | Quatro perfis |
| 2 | "Cada perfil possui permissões específicas, e essas regras são verificadas diretamente no backend." | Permissões + selo |
| 3 | "Além disso, o TrainingHub trabalha com separação dos dados por academia, impedindo que usuários de uma academia tenham acesso aos registros de outra." | Duas academias, acesso negado |
| 4 | "No módulo de gestão, é possível cadastrar e consultar alunos e instrutores, além de definir qual instrutor será responsável pelo acompanhamento de determinado aluno." | Instrutor + alunos → tela real de Alunos |
| 5 | "O sistema também possui um módulo comercial, onde podem ser cadastrados planos com valor e duração." | Planos → tela real de Planos |
| 6 | "A partir desses planos, é possível realizar matrículas para os alunos e acompanhar a situação delas, que pode ser ativa, inativa ou cancelada." | Matrícula e estados |
| 7 | "Essas funcionalidades são integradas ao banco de dados e seguem as regras de negócio definidas para o projeto." | Frase final |
| 8 | "O sistema também registra as restrições do aluno, como lesões ou limitações, associadas a grupos musculares." | Ana com lesão em Ombros |
| 9 | "Essas informações são usadas pelo motor de recomendação, que deixa de fora os exercícios incompatíveis." | Exercícios de Ombros riscados |

### 4. Luis Gabriel — Exercícios, treinos e área do aluno

| Passo | Fala | Na tela |
| --- | --- | --- |
| 1 | "Outro módulo importante do TrainingHub é o gerenciamento de exercícios e treinos." | Título |
| 2 | "O sistema possui um catálogo de exercícios organizados por grupos musculares, como peitoral, costas, ombros, bíceps, tríceps, abdômen e membros inferiores." | 11 grupos + exercícios |
| 3 | "A partir desses exercícios, é possível criar treinos e montar sua composição." | Ficha do treino |
| 4 | "Para cada exercício adicionado ao treino, podem ser definidos o número de séries, repetições, tempo de descanso e a ordem de execução." | Linhas da ficha |
| 5 | "Depois que um treino é criado, ele pode ser atribuído a um aluno." | Treino → Ana |
| 6 | "Durante essa operação, o sistema verifica regras como a academia do aluno, o treino selecionado, a situação dos registros e as permissões do usuário responsável." | Quatro verificações |
| 7 | "Depois de atribuído, o treino aparece para o aluno na área Meu treino, pensada para o celular." | Celular |
| 8 | "Ele vê os exercícios organizados por dia, conclui cada série e usa o cronômetro de descanso…" | Concluir série + cronômetro → tela real no modo celular |
| 9 | "…e marca o treino do dia como concluído." | Treino do dia concluído |

### 5. Victhor Emanuel — Motor de recomendação, qualidade e encerramento

| Passo | Fala | Na tela |
| --- | --- | --- |
| 1 | "Como parte da integração com a disciplina de Tópicos Avançados, desenvolvemos em C++ um motor próprio de recomendação de treinos, já integrado ao sistema." | Pipeline do motor |
| 2 | "O instrutor informa quantos dias por semana e quantos exercícios por dia o aluno vai treinar." | Entrada |
| 3 | "Primeiro, o motor filtra os exercícios incompatíveis com as restrições do aluno: uma lesão no ombro, por exemplo, exclui todos os exercícios desse grupo." | Ombros riscado |
| 4 | "Depois, ele gera as combinações de grupos musculares por dia…" | 2.100 combinações |
| 5 | "…distribui os exercícios e pontua cada alternativa, considerando cobertura dos grupos, preenchimento dos dias, sinergia entre músculos e tempo de recuperação…" | Três opções pontuadas |
| 6 | "…e seleciona a melhor. A mesma entrada sempre gera o mesmo resultado." | Melhor opção → tela real gerando a recomendação da Ana |
| 7 | "A recomendação não substitui o treino automaticamente: ela vira um rascunho, que o instrutor pode ajustar, aprovar ou rejeitar. Só depois de aprovada ela se torna o treino do aluno." | Fluxo de aprovação → tela real: ajuste no modal e aprovação |
| 8 | "Além do desenvolvimento das funcionalidades, também tivemos uma preocupação importante com a qualidade: são mais de 30 suítes automatizadas, e o motor foi validado em 112 cenários comparando o resultado com uma implementação independente." | Números de qualidade |
| 9 | "Também utilizamos integração contínua através do GitHub Actions para validar cada mudança, até a release final." | Push → Build → Testes → Pacote → Release |
| 10 | "Entre os principais desafios estiveram o uso de C++ para uma aplicação web completa, a configuração do Drogon e de suas dependências, o controle de autorização entre perfis, o isolamento dos dados entre academias e a integração progressiva dos módulos. Outro desafio foi garantir que novas funcionalidades não quebrassem comportamentos já existentes, o que tornou os testes e as revisões de código uma parte importante do desenvolvimento." | Seis desafios |
| 11 | "O resultado foi o TrainingHub, uma aplicação integrada para gerenciamento de academias, utilizando C++ desde o backend até o componente de otimização. Com o projeto, conseguimos aplicar conhecimentos de desenvolvimento web, arquitetura de software, banco de dados, segurança, testes, integração e trabalho em equipe." | Aprendizados |
| 12 | "Esse é o TrainingHub: sua evolução em um só lugar." | Logo final |

### Diferenças em relação ao rascunho inicial da narração

- **Victhor, passo 1:** o rascunho dizia que o projeto "prevê" um componente computacional. O motor de recomendação está implementado, integrado e testado; o texto foi corrigido e detalhado (passos 1 a 7), porque o enunciado da Sprint 12 exige demonstrar esse componente.
- **Luis, passos 7 a 9:** o rascunho tratava a consulta do treino pelo aluno como algo futuro ("posteriormente"). A área Meu treino está implementada, com dias, séries, cronômetro e conclusão do dia.
- **Gabryella, passos 8 e 9:** acrescentadas as restrições do aluno, base do filtro do motor.
- **Eduardo, passos 2 e 10:** acrescentados o Argon2 e a ligação dos Services com o motor (opcionais).
- **Victhor, passos 8 e 9:** acrescentados os números reais de testes e a menção à release.

## Telas reais ao vivo

As telas reais entram por cima da narração, sem aumentar o tempo.

### Bloco 3 — Gabryella (ADMIN)

1. **Alunos:** mostrar a coluna **Instrutor** da aluna de demonstração e o botão
   **Trocar** (passo 4 da fala).
2. **Planos:** mostrar os 3 planos e a contagem de alunos ativos por plano (passo 5).

### Bloco 4 — Luis Gabriel (ALUNO, modo celular)

1. Entrar como ALUNO na janela estreita.
2. **Meu treino** (passos 8 e 9 da fala):
   - o treino aprovado, com os chips **Dia 1 · Dia 2 · Dia 3**;
   - tocar em **Concluir série 1 de 3** num exercício: o descanso começa sozinho;
   - no cronômetro, mostrar **−30 s** / **+30 s**, o anel de progresso e "A seguir: …";
   - marcar os exercícios do dia e mostrar o dia concluído.

### Bloco 5 — Victhor (INSTRUTOR)

1. Entrar como INSTRUTOR. Abrir **Recomendações** → **Nova recomendação**.
2. Escolher a aluna de demonstração, com 3 dias por semana e 4 exercícios por dia, sem
   grupos-alvo. Clicar em **Gerar rascunho** (passo 6 da fala).
3. No rascunho, mostrar que nenhum exercício de Ombros aparece (restrição ativa) e a
   divisão por dia.
4. Ajustar um item no modal (por exemplo, trocar as repetições). A lista de troca só
   oferece exercícios ativos fora dos grupos restritos; o servidor também recusaria um
   exercício de Ombros enviado direto pela API (passo 7).
5. **Aprovar**, com o nome "Treino recomendado — demonstração". Mostrar o status
   **Aprovada**: a aprovação cria o treino e o atribui à aluna, numa única operação.

### Se a banca pedir mais

- **Instrutores:** a lista e o vínculo com os alunos.
- **Matrículas:** a matrícula guarda uma cópia do plano contratado; mudar o preço do
  plano não altera contratos antigos.
- **Exercícios:** filtrar por grupo e clicar em **▶ Vídeo** (abre uma busca no YouTube em
  nova aba; precisa de internet).
- **Treinos:** abrir o "Treino ABC — 3 dias" e mostrar a composição dividida por dia.
- **Excluir rascunho** ou **Rejeitar** com motivo, numa recomendação nova.

## Perguntas prováveis da banca

| Pergunta | Resposta curta | Onde mostrar |
| --- | --- | --- |
| Como garantem que uma academia não vê a outra? | A academia vem da sessão, e cada SQL repete o filtro. Recurso de outra academia responde 404, testado nos dois sentidos. | [Manual Técnico, Multi-tenancy](manual-tecnico.md#multi-tenancy); `tests/fluxos_integrados.py` |
| Por que não JWT? | A sessão no servidor pode ser invalidada na hora, no logout ou na desativação, e o cookie é HttpOnly. | [Manual Técnico, Autenticação](manual-tecnico.md#autenticação) |
| O motor é "inteligência artificial"? | Não. É uma busca exaustiva com pontuação explícita, determinística e explicável. | [Manual Técnico, Motor](manual-tecnico.md#motor-de-recomendação) |
| E se o motor sugerir algo perigoso? | Nada é aplicado sem aprovação do instrutor. O servidor bloqueia exercício de grupo restrito também no ajuste e na aprovação. | Telas reais do bloco 5, passo 4 |
| Onde se cadastram as restrições? | Pela API (ADMIN ou GESTOR) ou pela importação JSON. Ainda não há tela própria. | [Limitações](limitacoes-e-roadmap.md#limitações-conhecidas) |
| Qual a complexidade? | No pior caso, 11 grupos em 5 dias, 17.325 combinações de custo O(D × E). | [Manual Técnico, Complexidade](manual-tecnico.md#complexidade) |
| O que falta para uso real? | HTTPS, PostgreSQL, LGPD, autocadastro e recuperação de senha. | [Limitações e roadmap](limitacoes-e-roadmap.md) |

## Plano B

| Problema | Ação |
| --- | --- |
| Servidor não sobe (porta ocupada) | Fechar o outro processo `traininghub.exe` no Gerenciador de Tarefas, ou mudar a porta em `config.json` e reabrir as janelas. |
| Banco em estado estranho (rascunho a mais, dado apagado) | Parar o servidor, copiar `traininghub-demo-pronto.db` sobre `traininghub.db` e subir de novo (cerca de 30 s). |
| Sessão expirada (30 min sem uso) | Entrar de novo; os dados não se perdem. |
| Motor responde "grupos insuficientes" | Reduzir os dias por semana, ou tirar os grupos-alvo. |
| Computador ou projetor falha | Exibir o vídeo 16:9 gravado (pendrive) e narrar por cima. |
| Sem tempo | Encurtar as telas reais dos blocos 3 e 4; manter as falas e a aprovação da recomendação do bloco 5. |
