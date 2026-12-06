# Sprint 12 — Versão Final

## Identificação

| Item | Valor |
| --- | --- |
| Grupo | 67 |
| Projeto | TrainingHub — gestão de academias |
| Curso / turma | Ciência da Computação — 8NA |
| Repositório | <https://github.com/Alessandro-Mathews/trainingHub> |
| Versão final | tag `v1.0.0` (ver "Code freeze") |

Integrantes:

- Alessandro Mathews Cardoso Dornelas dos Santos
- Eduardo Rafael Silva Santos
- Gabryella Tainá Melo Silva
- Luis Gabriel da Silva Araújo
- Victhor Emanuel Soares Brito

## Descrição da versão final

O TrainingHub é uma aplicação web para gestão de academias. Ele reúne num só lugar
os cadastros administrativos (alunos, instrutores, planos e matrículas), os treinos e
a área do aluno. Também traz um motor de recomendação, que propõe uma divisão semanal
de treino respeitando as restrições do aluno.

### Problema

Em muitas academias, cadastros, matrículas e fichas de treino ficam espalhados entre
planilhas, papel e mensagens. O instrutor monta cada ficha à mão e nem sempre enxerga
as restrições do aluno. O aluno, por sua vez, não tem um lugar único para consultar o
treino e a matrícula.

### Solução

Uma aplicação web única, com quatro perfis de acesso:

| Perfil | O que faz |
| --- | --- |
| ADMIN | Administra a academia inteira, inclusive os dados da academia e os perfis. |
| GESTOR | Cuida da operação: usuários, alunos, instrutores, planos, matrículas, exercícios, restrições e treinos. |
| INSTRUTOR | Monta treinos, gera e aprova recomendações para os alunos vinculados a ele. |
| ALUNO | Consulta o treino atual (com checklist e cronômetro de descanso) e as matrículas. |

### Módulos entregues

| Área | Módulos | THs |
| --- | --- | --- |
| Base e segurança | Perfis, usuários, autenticação por sessão, autorização por perfil, interface web, CI | TH-19 a TH-25, TH-28, TH-29, TH-63 |
| Pessoas | Alunos, instrutores, vínculo aluno–instrutor e as telas administrativas | TH-26, TH-27, TH-30 a TH-35 |
| Comercial | Planos, matrículas, ciclo de vida da matrícula, telas e consulta pelo aluno | TH-36 a TH-42 |
| Treinos | Exercícios, treinos, composição, atribuição ao aluno, restrições, telas e área do aluno | TH-43 a TH-50 |
| Otimização | Motor de recomendação, aprovação pelo instrutor, tela e bateria de validação | TH-51 a TH-61 |
| Experiência final | Cronômetro de descanso, importação de dados de demonstração, ajustes pós-ensaio, exclusão de rascunho e repaginação visual | TH-64 a TH-68 |

### Arquitetura

O backend segue camadas fixas em todos os módulos:

```
Navegador (HTML, CSS, JavaScript)
        ↓  REST + JSON, cookie de sessão
Controller  → HTTP, validação estrita da entrada, autorização da rota
Service     → regras de negócio e segunda checagem de autorização
Repository  → SQL, com academia e vínculo repetidos no próprio SQL
        ↓
SQLite (migrations 001 a 014)
```

Regras que valem para o sistema todo:

- **Multi-tenant por academia:** toda leitura e escrita fica presa à academia da sessão.
  Um registro de outra academia responde 404, como se não existisse.
- **Sessão de servidor** (cookie `JSESSIONID`, `HttpOnly`, `SameSite=Strict`), sem JWT.
- **Autorização no backend**, com uma matriz de operações por perfil testada em C++.
- **JSON estrito:** chaves duplicadas, campos inesperados e tipo de conteúdo errado são
  recusados, exceto em quatro rotas legadas (login, criação de usuário e perfis). IDs são inteiros de 64 bits, preservados no navegador acima de 2^53.
- **Sem exclusão física de entidades de negócio:** desativação por status. A exceção
  documentada é o rascunho de recomendação (TH-68), que ainda não gerou treino.

### Tecnologias

| Camada | Tecnologia |
| --- | --- |
| Backend | C++20, Drogon 1.9.13, SQLite, Argon2 (senhas) |
| Frontend | HTML5, CSS3, JavaScript (módulos ES), Bootstrap 5.3.3 servido localmente |
| Build | CMake, Ninja, GCC do MSYS2 UCRT64, vcpkg (`x64-mingw-dynamic`) |
| Qualidade | CTest (11 testes C++), 32 suítes Python de integração e de interface, GitHub Actions |

### Componente de otimização: motor de recomendação

O motor (TH-52 a TH-57) é o componente computacional avançado do projeto. A partir de
dias por semana, exercícios por dia e grupos musculares desejados, ele propõe uma
divisão semanal para o aluno:

1. **Filtro:** remove os exercícios dos grupos com restrição ativa do aluno.
2. **Combinações:** enumera todas as partições equilibradas dos grupos entre os dias,
   cada uma uma única vez. O pior caso é 17.325 combinações (11 grupos em 5 dias).
3. **Distribuição:** ordena os dias e distribui os exercícios ativos sem repeti-los.
4. **Pontuação:** soma critérios inteiros (cobertura, preenchimento, equilíbrio,
   sinergia entre grupos e recuperação entre dias consecutivos).
5. **Seleção:** a busca é exaustiva e determinística; vence a maior pontuação.

O resultado é um **rascunho**. O instrutor ajusta, aprova (o que cria o treino e o
atribui ao aluno), rejeita com motivo ou exclui o rascunho (TH-58, TH-59, TH-68). O
motor é testado sem servidor (CTest `motor_recomendacao`) e com uma bateria de
cenários comparada a um oráculo independente (TH-51/60/61).

### Estado na data de redação

Situação no code freeze (04/12/2026, 16:01, commit `a2e60f9`):

- [x] Módulos de backend das TH-19 a TH-61, TH-63, TH-65, TH-67 e TH-68 integrados à `main`.
- [x] CI da `main` verde depois da correção pós-TH-67 (PR #46).
- [x] Repaginação visual (TH-66) integrada à `main` (PR #47).
- [x] README, Manual do Usuário e Manual Técnico, escritos na TH-62 (só documentação e
  ferramentas; entram na `main` com o merge da TH-62).
- [x] Tag `v1.0.0` e release publicadas em 04/12/2026, depois do code freeze, no merge da
  TH-62 (`dee7f12`, PR #48).
- [x] Vídeos 16:9 e 9:16 gravados e publicados, depois da release (ver "Vídeos").

## Evidências dos módulos

Os prints abaixo foram capturados em 04/12/2026 com o Chrome headless, depois do merge
da TH-66. A captura usou o pacote do CI com o `public/` da `main` (`a2e60f9`) e um banco
temporário. O banco foi criado por `tools/inicializar_banco.py`, com os dados de
demonstração (`tools/dados-demo.json`) e cadastros feitos pela API. Os prints próprios da
TH-66 (`docs/img/th66-*`) usam os dados de teste da suíte de interface e estão no
[documento da TH-66](../TH-66-repaginacao-frontend.md).

### Acesso

![Login (desktop)](../img/manual-login.png)

![Página de apresentação (TH-67)](../img/entrega-inicio-1440.png)

### Dashboard

![Dashboard do ADMIN (desktop)](../img/manual-dashboard.png)

![Dashboard do INSTRUTOR (celular)](../img/entrega-dashboard-instrutor-375.png)

### Pessoas

![Alunos com a coluna Instrutor (desktop)](../img/manual-alunos.png)

![Ações do aluno no menu da linha (desktop)](../img/entrega-alunos-menu-1440.png)

![Instrutores (desktop)](../img/manual-instrutores.png)

### Comercial

![Planos com a coluna "Alunos ativos" (desktop)](../img/manual-planos.png)

![Matrículas (desktop)](../img/manual-matriculas.png)

![Minhas matrículas, visão do ALUNO (celular)](../img/manual-minhas-matriculas.png)

### Exercícios e treinos

![Catálogo de exercícios (desktop)](../img/manual-exercicios.png)

![Lista de treinos (desktop)](../img/manual-treinos.png)

![Montagem de um treino (desktop)](../img/manual-treino-montar.png)

### Motor de recomendação

![Lista de recomendações (desktop)](../img/manual-recomendacoes.png)

![Rascunho de recomendação (desktop)](../img/manual-recomendacao-rascunho.png)

![Recomendação aprovada (desktop)](../img/entrega-recomendacao-aprovada-1440.png)

### Área do aluno

![Meu treino (celular)](../img/manual-meu-treino.png)

![Meu treino com o cronômetro de descanso (celular)](../img/manual-cronometro.png)

### Qualidade

![CI do commit da tag v1.0.0 (dee7f12, merge do PR #48), com todos os passos verdes](../img/entrega-ci-v1.0.0.png)

![Release v1.0.0 no GitHub, com o pacote Windows anexado](../img/entrega-release-v1.0.0.png)

## Registro das correções de bugs

Correções feitas ao longo do projeto, com a fonte de cada uma.

| Data | Onde | Problema | Causa | Correção | Fonte |
| --- | --- | --- | --- | --- | --- |
| 21/11/2026 | Usuários (TH-33) | Um valor de `ativo` diferente de 0 e 1 no banco era lido como ativo. | Conversão permissiva no Repository de usuário. | O mapper passou a aceitar só 0 e 1; outros valores dão erro 500 controlado e nunca concedem acesso. | commit `118fdaf`; `docs/TH-19-usuario.md` |
| 02/12/2026 | Motor (TH-52 a TH-57) | Revisão independente: 2 BLOCKER. | Conversão de `std::optional` para `bool` que não compilava no teste de Repository; asserção da suíte HTTP que procurava a descrição da restrição na resposta da API da TH-47. | Os dois foram corrigidos antes do merge. | `docs/TH-52-57-motor-recomendacao.md` |
| 02/12/2026 | Matrículas (TH-37) | Teste instável de `data_inicio` em `matricula_integration.py`. | Os limites do teste vinham do relógio do Python, que no Windows pode virar o segundo antes do relógio do SQLite que preenche `data_inicio`. | Os limites passaram a vir de `SELECT CURRENT_TIMESTAMP` no próprio SQLite. | PR #34, commit `9b7c61d` |
| 03/12/2026 | Montagem de treinos (TH-49) | Revisão independente: 1 IMPORTANT. Uma troca de ordem com falha no meio deixava o item numa posição temporária. | Não havia desfazer na troca de ordem em várias etapas. | Desfazer em ordem reversa, coberto por testes de falha no 2º e 3º PUT e de falha do próprio desfazer. | `docs/TH-49-montagem-treinos.md` |
| 03/12/2026 | Validação do motor (TH-51/60/61) | Revisão independente: 1 IMPORTANT. A documentação atribuía casos de JSON inválido também às suítes de interface. | Texto impreciso. | Documento corrigido para citar só as suítes HTTP. | `docs/TH-51-60-61-validacao.md` |
| 03/12/2026 | Ajustes pós-ensaio (TH-67) | Erro no navegador ao fechar o modal de ajuste. | O código chamava `.find` numa `NodeList`; o dublê de DOM dos testes usa arrays e não acusava. | Conversão para array antes do `.find`. Achado na verificação visual com Chrome. | `docs/TH-67-ajustes-experiencia.md` |
| 04/12/2026 | CI da `main` após a TH-67 | `recomendacoes_interface.py` falhou com `missing route` na `main`. | O teste da TH-67 esperava a rota de exclusão ausente; com a TH-68 integrada, o rascunho era excluído de verdade. A tela estava certa. | A suíte passou a aceitar os dois servidores e a recriar o rascunho excluído. | PR #46, commit `4685511` |

### Incidente do vcpkg (ambiente de build)

Durante a entrega do motor (TH-52 a TH-57), um configure do CMake feito sem
`-DVCPKG_MANIFEST_MODE=OFF`, mas apontando `VCPKG_INSTALLED_DIR` para a árvore
compartilhada `C:/Projetos/vcpkg/installed`, fez o vcpkg rodar em modo manifest sobre
ela. Ele removeu e tentou recompilar Drogon, trantor, openssl e outras dependências. O
openssl falhou duas vezes com erro de fork do MSYS2 (`child_copy: cygheap read copy
failed`), e openssl, trantor e Drogon ficaram fora da árvore.

Consequências e contorno:

- o build local ficou bloqueado; a validação passou a ser feita pelo GitHub Actions;
- o CI passou a publicar o pacote Windows compilado como artefato (commit `df3c3b3`), e
  as entregas seguintes (TH-65, TH-67 e o fix pós-TH-67) foram testadas localmente com
  esse pacote, em servidor e banco temporários;
- regras registradas para não repetir: não usar `VCPKG_INSTALLED_DIR` na árvore
  compartilhada com o modo manifest ativo e não rodar build do vcpkg pelo Git Bash.

Situação do ambiente local no code freeze: restaurado em 04/12/2026. Os testes C++ foram
compilados e executados localmente com MSYS2 UCRT64 (CTest 11/11, sem warnings).

Fonte: `docs/TH-52-57-motor-recomendacao.md`, seção "Build local (vcpkg)".

## Code freeze

| Item | Valor |
| --- | --- |
| Data do code freeze | 04/12/2026, 16:01 |
| Commit do code freeze | `a2e60f9300b72e8db364722a2ce6320d5d93a911` (`main` depois da TH-66) |
| CI do commit do code freeze | Verde: <https://github.com/Alessandro-Mathews/trainingHub/actions/runs/47403965658> |
| Tag | `v1.0.0`, no merge da TH-62 na `main` (mesmo código de `a2e60f9`, com README e manuais) |
| Commit da tag | `dee7f127e80e3c67c3548a56b79b180c22dd9c1b` (merge do PR #48, TH-62) |
| Execução do CI no commit da tag | Verde: <https://github.com/Alessandro-Mathews/trainingHub/actions/runs/47460028666> |
| Release no GitHub | <https://github.com/Alessandro-Mathews/trainingHub/releases/tag/v1.0.0>, publicada em 04/12/2026, com o pacote `TrainingHub-v1.0.0-windows-x64.zip` |

Depois do code freeze, só entram correções de bugs críticos, cada uma em PR próprio,
registrada na tabela de correções acima.

Comandos de referência para criar a tag (com a `main` atualizada e o CI verde):

```powershell
git -C C:\Projetos\trainingHub fetch origin
git -C C:\Projetos\trainingHub tag -a v1.0.0 origin/main -m "TrainingHub v1.0.0 - versao final"
git -C C:\Projetos\trainingHub push origin v1.0.0
git -C C:\Projetos\trainingHub rev-parse v1.0.0^{commit}
```

O último comando mostra o hash registrado na tabela.

## Repositório

<https://github.com/Alessandro-Mathews/trainingHub>

- Código-fonte, migrations e testes: branch `main`, tag `v1.0.0`.
- [README](../../README.md): instalação, execução e testes.
- [Manual do Usuário](../manual-usuario.md) e [Manual Técnico](../manual-tecnico.md).
- [Roteiro de demonstração](../roteiro-demonstracao.md) e
  [Limitações e roadmap](../limitacoes-e-roadmap.md).
- Documentação técnica por entrega: `docs/TH-*.md`.
- Esta entrega: `docs/entrega/`. O PDF é gerado por `tools/gerar_pdf_entrega.py`.

## Vídeos

**Situação: concluído.** Os dois vídeos foram gravados e publicados.

| Vídeo | Formato | Duração | Onde | Link |
| --- | --- | --- | --- | --- |
| Apresentação completa | 16:9 horizontal | ≈ 5 min 40 s | YouTube | [youtu.be/LD7jfY3yAm4](https://youtu.be/LD7jfY3yAm4) |
| Divulgação | 9:16 vertical | 30 a 60 s | Instagram | [instagram.com/reel/Dgl-FlbBQkG](https://www.instagram.com/reel/Dgl-FlbBQkG/) |

### Planejamento e gravação

Os dois vídeos usam os dados de demonstração (`tools/dados-demo.json`, importados com
`tools/importar_dados.py`) num banco separado, nunca no banco de desenvolvimento.

| Vídeo | Formato | Duração | Público | Gravação |
| --- | --- | --- | --- | --- |
| Apresentação | 16:9 horizontal, 1920 × 1080 | 5 a 6 min (limite: 10 min) | Banca e professores | Cenas animadas em HTML (intro + uma por integrante), gravadas em tela cheia; gravações de tela real do sistema; narração de cada integrante, um arquivo por passo |
| Divulgação | 9:16 vertical, 1080 × 1920 | 30 a 60 s | Instagram | Tela do celular (ou DevTools em 390 px) + texto na tela |

Preparação comum:

- [x] Banco de demonstração novo, com os dados importados e uma recomendação aprovada.
- [x] Usuários de demonstração por perfil (ADMIN, INSTRUTOR, ALUNO) com senha conhecida.
- [x] Navegador limpo: sem favoritos, extensões e notificações; zoom 100%.
- [x] Microfone testado; gravação em ambiente silencioso.
- [x] Cenas animadas do 16:9 (intro + uma por integrante) gravadas em tela cheia, a
  1920 × 1080.
- [x] Telas reais gravadas com o pacote da release `v1.0.0` e os dados de demonstração:
  Alunos e Planos (bloco 3), Meu treino no modo celular (bloco 4), geração, ajuste e
  aprovação da recomendação (bloco 5).
- [ ] Ensaio cronometrado (ver "Modelo de registro do ensaio").

### Vídeo 16:9 — roteiro (5 a 6 min)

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

#### 1. Alessandro Mathews — Problema e solução

| Passo | Fala | Na tela |
| --- | --- | --- |
| 1 | "O gerenciamento de uma academia envolve muito mais do que apenas cadastrar alunos." | "O desafio" |
| 2 | "É necessário organizar usuários, instrutores, planos, matrículas, exercícios e treinos, mantendo todas essas informações integradas e seguras." | Módulos surgindo |
| 3 | "Quando esses dados ficam espalhados entre planilhas, anotações ou sistemas diferentes, o acompanhamento das atividades pode se tornar mais difícil." | Módulos espalhados, ligações quebradas |
| 4 | "Foi a partir desse problema que surgiu o TrainingHub." | Módulos convergem para o hub |
| 5 | "O TrainingHub é uma aplicação web desenvolvida para centralizar a gestão de academias em um único ambiente." | Ligações verdes |
| 6 | "Através do sistema, é possível trabalhar com usuários, alunos, instrutores, planos, matrículas, exercícios e treinos, além de aplicar diferentes níveis de acesso de acordo com o perfil de cada usuário." | Módulos acesos + perfis |
| 7 | "A proposta é tornar a gestão mais organizada e facilitar tanto o trabalho administrativo quanto o acompanhamento dos alunos." | Benefícios |

#### 2. Eduardo Rafael — Tecnologias e arquitetura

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

#### 3. Gabryella Tainá — Perfis, isolamento, gestão e restrições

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

#### 4. Luis Gabriel — Exercícios, treinos e área do aluno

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

#### 5. Victhor Emanuel — Motor de recomendação, qualidade e encerramento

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

#### Diferenças em relação ao rascunho inicial da narração

- **Victhor, passo 1:** o rascunho dizia que o projeto "prevê" um componente computacional. O motor de recomendação está implementado, integrado e testado; o texto foi corrigido e detalhado (passos 1 a 7), porque o enunciado da Sprint 12 exige demonstrar esse componente.
- **Luis, passos 7 a 9:** o rascunho tratava a consulta do treino pelo aluno como algo futuro ("posteriormente"). A área Meu treino está implementada, com dias, séries, cronômetro e conclusão do dia.
- **Gabryella, passos 8 e 9:** acrescentadas as restrições do aluno, base do filtro do motor.
- **Eduardo, passos 2 e 10:** acrescentados o Argon2 e a ligação dos Services com o motor (opcionais).
- **Victhor, passos 8 e 9:** acrescentados os números reais de testes e a menção à release.

### Vídeo 9:16 — roteiro (30 a 60 s)

Ritmo rápido: cortes a cada 3 a 6 s, texto grande na tela, música sem letra.

| Cena | Tempo | Na tela (celular) | Texto na tela |
| --- | --- | --- | --- |
| 1 | 0–3 s | Logo do TrainingHub | "Sua evolução em um só lugar" |
| 2 | 3–8 s | Login do aluno | "Seu treino no bolso" |
| 3 | 8–16 s | Meu treino: chips do dia; "Marcar como feito" em dois exercícios; progresso do dia | "Marque o que já fez" |
| 4 | 16–24 s | Toque em "Concluir série 1 de 3": o descanso começa; toque em +30 s | "Cronômetro de descanso" |
| 5 | 24–28 s | Toque em "▶ Vídeo" (abre a busca do vídeo) | "Dúvida? Veja a execução" |
| 6 | 28–38 s | INSTRUTOR: gerar recomendação; rascunho dividido por dia | "Treino sugerido pelo motor, respeitando restrições" |
| 7 | 38–45 s | Aprovar: status "Aprovada" | "O instrutor aprova" |
| 8 | 45–50 s | De volta ao aluno: Meu treino atualizado | "E o treino chega ao aluno" |
| 9 | 50–55 s | Logo + nome do projeto e do grupo | "TrainingHub — Ciência da Computação 8NA" |

Legenda sugerida para o Instagram:

> Conheça o TrainingHub 💪 Gestão de academias com treino no celular, checklist do
> dia, cronômetro de descanso e um motor que sugere a divisão semanal respeitando as
> restrições de cada aluno — sempre com a aprovação do instrutor.
> Projeto do Grupo 67 — Ciência da Computação, 8NA — UNINASSAU.
> @pryscillabgoncalves @antenorparnaiba
> #TrainingHub #CienciaDaComputacao #ProjetoIntegrador #Academia #Cpp

## Modelo de registro do ensaio

Preencher um quadro por ensaio. Cronometrar cada bloco em separado.

| Item | Registro |
| --- | --- |
| Data / horário | |
| Local / formato | presencial / chamada |
| Versão ensaiada | commit ou tag |
| Vídeo ou apresentação | 16:9 / 9:16 / banca |

Sequência e tempos:

| # | Bloco | Quem fala | Tempo previsto | Tempo real | Observações |
| --- | --- | --- | --- | --- | --- |
| 0 | Vinheta de abertura (intro) | — | 0:06 | | |
| 1 | Problema e solução | Alessandro Mathews Cardoso Dornelas dos Santos | 0:50 | | |
| 2 | Tecnologias e arquitetura | Eduardo Rafael Silva Santos | 0:55 | | |
| 3 | Perfis, isolamento, gestão e restrições | Gabryella Tainá Melo Silva | 1:00 | | |
| 4 | Exercícios, treinos e área do aluno | Luis Gabriel da Silva Araújo | 1:00 | | |
| 5 | Motor de recomendação, qualidade e encerramento | Victhor Emanuel Soares Brito | 1:45 | | |
| 6 | Logo final e link do repositório | — | 0:06 | | |
| | **Total** | | **≈ 5:40** | | |

Falas por integrante:

| Integrante | Blocos | Tempo previsto | Tempo real |
| --- | --- | --- | --- |
| Alessandro Mathews Cardoso Dornelas dos Santos | 1 | 0:50 | |
| Eduardo Rafael Silva Santos | 2 | 0:55 | |
| Gabryella Tainá Melo Silva | 3 | 1:00 | |
| Luis Gabriel da Silva Araújo | 4 | 1:00 | |
| Victhor Emanuel Soares Brito | 5 | 1:45 | |

Problemas encontrados:

| # | Bloco | Problema | Tipo (fala / sistema / dados / tempo) | Ação | Responsável | Resolvido? |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | | | | | | |
| 2 | | | | | | |
| 3 | | | | | | |

Decisões para o próximo ensaio:

- 

### Ensaio já realizado

Em 03/12/2026, a equipe testou o fluxo completo da demonstração, sem cronometrar:
importação, recomendação com restrição, ajuste, aprovação e Meu treino. Os ajustes de
experiência encontrados viraram a TH-67 (ver "Ajustes finais"). O ensaio completo
cronometrado será registrado no quadro acima.

## Ajustes finais

Mudanças feitas depois do sistema funcional completo, para a versão final:

| Entrega | O que mudou | PR |
| --- | --- | --- |
| TH-65 | Cronômetro de descanso em Meu treino, com aviso por vibração e som. | #43 |
| TH-68 | Exclusão de rascunho de recomendação (`DELETE /api/recomendacoes/{id}`), só para RASCUNHO. | #44 |
| TH-67 | Ajustes pós-ensaio: exclusão de rascunho e ajuste em modal nas recomendações, autoria e motivo da rejeição em destaque, aviso de dia incompleto, alunos ativos por plano, catálogo de demonstração com 33 exercícios, checklist do dia no Meu treino, links "Ver execução", página de apresentação. | #45 |
| Fix pós-TH-67 | Suíte de interface ajustada ao servidor com a TH-68. | #46 |
| TH-66 | Repaginação visual do frontend: identidade da TH-21 sobre design tokens, Dashboard novo, menu por perfil, coluna Instrutor, séries e progresso por dia, −30 s / +30 s, "▶ Vídeo". | #47 |
| TH-62 | Documentação final: README, Manual do Usuário, Manual Técnico, roteiro de demonstração, limitações e roadmap, `tools/inicializar_banco.py` e as seções das Sprints. | #48 |

Nenhuma correção de código entrou depois do code freeze (`a2e60f9`).
