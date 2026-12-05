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
- Luis Gabriel da Silva Araujo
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
- [ ] Vídeos 16:9 e 9:16.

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

## Planejamento dos vídeos

Os dois vídeos usam os dados de demonstração (`tools/dados-demo.json`, importados com
`tools/importar_dados.py`) num banco separado, nunca no banco de desenvolvimento.

| Vídeo | Formato | Duração | Público | Gravação |
| --- | --- | --- | --- | --- |
| Apresentação | 16:9 horizontal, 1920 × 1080 | até 10 min | Banca e professores | Tela do navegador + narração; rosto opcional na abertura |
| Divulgação | 9:16 vertical, 1080 × 1920 | 30 a 60 s | Instagram | Tela do celular (ou DevTools em 390 px) + texto na tela |

Preparação comum:

- [ ] Banco de demonstração novo, com os dados importados e uma recomendação aprovada.
- [ ] Usuários de demonstração por perfil (ADMIN, INSTRUTOR, ALUNO) com senha conhecida.
- [ ] Navegador limpo: sem favoritos, extensões e notificações; zoom 100%.
- [ ] Microfone testado; gravação em ambiente silencioso.
- [ ] Ensaio cronometrado (ver "Modelo de registro do ensaio").

### Vídeo 16:9 — roteiro (até 10 min)

A divisão de falas é uma sugestão inicial; o ensaio confirma ou troca.

| # | Tempo | Bloco | Quem fala | Na tela | Pontos da fala |
| --- | --- | --- | --- | --- | --- |
| 1 | 0:00–0:40 | Abertura | Alessandro | Página de apresentação (`/inicio.html`) | Nome do projeto, grupo, integrantes, slogan. |
| 2 | 0:40–1:40 | Problema | Eduardo | Página de apresentação, seção "O problema" | Cadastros e fichas espalhados; restrições do aluno fora de vista; aluno sem lugar único para o treino. |
| 3 | 1:40–2:40 | Solução e perfis | Eduardo | Login e Dashboard de cada perfil | Uma aplicação, quatro perfis; o que cada um faz. |
| 4 | 2:40–4:00 | Arquitetura | Luis Gabriel | Diagrama de camadas | Controller → Service → Repository → SQLite; multi-tenant (404 para outra academia); sessão de servidor; autorização no backend. |
| 5 | 4:00–4:50 | Tecnologias e qualidade | Gabryella | Lista de tecnologias; execução do CI no GitHub Actions | C++20, Drogon, SQLite, Argon2, Bootstrap local; CTest, 31 suítes Python, CI a cada PR. |
| 6 | 4:50–6:30 | Funcionamento: gestão | Victhor | ADMIN: alunos, instrutores, vínculo, planos (alunos ativos), matrículas, exercícios ("Ver execução"), treinos | Fluxo da academia, do cadastro ao treino montado. |
| 7 | 6:30–8:40 | Componente de otimização | Alessandro | INSTRUTOR: gerar recomendação, rascunho por dia, ajuste em modal, aprovar | Filtro de restrições, combinações equilibradas (até 17.325), pontuação, seleção exaustiva e determinística; instrutor decide. |
| 8 | 8:40–9:20 | Área do aluno | Gabryella | ALUNO no celular: Meu treino, checklist, cronômetro, minhas matrículas | O resultado chega ao aluno. |
| 9 | 9:20–9:50 | Encerramento | Todos (fala final: Luis Gabriel) | Página de apresentação + link do repositório | Resumo, trabalhos futuros, agradecimento. |

Total previsto: 9 min 50 s, com 10 s de folga.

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
| 1 | Abertura | Alessandro Mathews Cardoso Dornelas dos Santos | 0:40 | | |
| 2 | Problema | Eduardo Rafael Silva Santos | 1:00 | | |
| 3 | Solução e perfis | Eduardo Rafael Silva Santos | 1:00 | | |
| 4 | Arquitetura | Luis Gabriel da Silva Araujo | 1:20 | | |
| 5 | Tecnologias e qualidade | Gabryella Tainá Melo Silva | 0:50 | | |
| 6 | Funcionamento: gestão | Victhor Emanuel Soares Brito | 1:40 | | |
| 7 | Componente de otimização | Alessandro Mathews Cardoso Dornelas dos Santos | 2:10 | | |
| 8 | Área do aluno | Gabryella Tainá Melo Silva | 0:40 | | |
| 9 | Encerramento | Luis Gabriel da Silva Araujo (com todos) | 0:30 | | |
| | **Total** | | **9:50** | | |

Falas por integrante:

| Integrante | Blocos | Tempo previsto | Tempo real |
| --- | --- | --- | --- |
| Alessandro Mathews Cardoso Dornelas dos Santos | 1, 7 | 2:50 | |
| Eduardo Rafael Silva Santos | 2, 3 | 2:00 | |
| Gabryella Tainá Melo Silva | 5, 8 | 1:30 | |
| Luis Gabriel da Silva Araujo | 4, 9 | 1:50 | |
| Victhor Emanuel Soares Brito | 6 | 1:40 | |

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
