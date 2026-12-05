# Sprint 09 — Testes Completos

Prazo da Sprint: 07/11/2026. Até essa data, a `main` tinha 3 testes C++ (autorização,
segurança e FKs do SQLite), as suítes HTTP de autenticação, autorização, perfil,
usuário, aluno e instrutor, a primeira suíte de interface e o CI (TH-22, 31/10). A maior parte da
bateria descrita aqui entrou depois, junto com cada módulo, até a consolidação de
03/12/2026. As datas de cada suíte estão no histórico do Git.

## Testes funcionais realizados

Os testes foram escritos junto com cada TH, e não numa fase separada. Cada TH entrega
testes de Repository em C++ e uma suíte HTTP em Python. A suíte HTTP cobre:

- isolamento entre academias;
- permissões por perfil;
- registros inativos;
- IDs grandes;
- JSON inválido.

As telas têm suítes de interface, que executam o JavaScript real contra o servidor
real. A consolidação final foi a TH-51/60/61 (03/12/2026), descrita em
`docs/TH-51-60-61-validacao.md`.

| Nível | Ferramenta | Quantidade na versão final | O que cobre |
| --- | --- | --- | --- |
| Unidade e Repository (C++) | CTest | 11 testes (`tests/CMakeLists.txt`) | Matriz de autorização, segurança de senha e sessão, FKs do SQLite, ciclo de vida da matrícula, Repositories com SQLite real, motor de recomendação sem servidor |
| Integração HTTP (Python) | servidor real + banco temporário | 19 suítes `*_integration.py` | Contratos HTTP de cada módulo, tenant, perfis, JSON estrito, concorrência |
| Interface (Python + Node) | módulos JavaScript reais contra o servidor real | 12 suítes de interface (11 `*_interface.py` e `interface_web.py`) | Telas: estados, mensagens, navegação, falhas injetadas, XSS |
| Fluxo integrado (E2E) | `fluxos_integrados.py` | 1 suíte, 192 checagens HTTP | Do cadastro ao treino aprovado, com duas academias |
| Cenários do motor | `recomendacao_cenarios_integration.py` + oráculo Python | 112 cenários, 118 checagens | O motor devolve exatamente a melhor combinação |
| CI | GitHub Actions | em todo PR | Build, CTest e as 32 suítes Python |

Regras seguidas em todos os testes:

- o banco de desenvolvimento (`data/traininghub.db`) nunca é usado;
- cada suíte cria um banco temporário, e algumas conferem que o banco real ficou
  intacto (guard de SHA-256);
- os vínculos são criados pela API, e o SQL direto fica restrito ao bootstrap.

## Casos de teste

"Obtido" registra o resultado da última execução completa. Há duas fontes:

- a execução local de 03/12/2026, com as 31 suítes Python e 0 falhas
  (`docs/TH-51-60-61-validacao.md`);
- o CI da `main` no commit `95813bf` (04/12/2026):
  <https://github.com/Alessandro-Mathews/trainingHub/actions/runs/47331451579>.

Os testes C++ rodam só no CI, porque o build local ficou bloqueado depois do incidente
do vcpkg (Sprint 12).

### Autenticação, autorização e isolamento

| ID | Módulo | Cenário | Esperado | Obtido | Suíte / arquivo |
| --- | --- | --- | --- | --- | --- |
| CT01 | Autenticação | Login com academia, e-mail e senha corretos | 200; cookie `JSESSIONID` `HttpOnly`, `SameSite=Strict` | Conforme esperado | `auth_integration.py` |
| CT02 | Autenticação | Senha errada ou academia errada | 401, sem revelar qual campo errou | Conforme esperado | `auth_integration.py`, `fluxos_integrados.py` |
| CT03 | Autenticação | Rota protegida sem sessão, ou depois do logout | 401 | Conforme esperado | `auth_integration.py`, `fluxos_integrados.py` |
| CT04 | Segurança | Hash e verificação de senha com Argon2id; sessão | Senha nunca armazenada em claro | Conforme esperado | `security` (CTest) |
| CT05 | Autorização | Matriz completa perfil × operação (5 perfis × 32 operações) | Só as combinações previstas são permitidas | Conforme esperado | `authorization_tests.cpp` (CTest) |
| CT06 | Autorização | ALUNO ou perfil sem permissão em rota administrativa | 403 | Conforme esperado | `authorization_integration.py`, `alunos_instrutores_authorization_integration.py` |
| CT07 | Multi-tenant | Ler recurso de outra academia | 404, indistinguível de inexistente | Conforme esperado | todas as suítes de integração; `fluxos_integrados.py` (14 recursos × 4 perfis) |
| CT08 | Multi-tenant | Nove escritas da academia B sobre recursos da academia A | 404 em todas; dados de A inalterados | Conforme esperado | `fluxos_integrados.py` |
| CT09 | Páginas públicas | Abrir `/login.html` e `/inicio.html` sem sessão | 200; demais áreas exigem sessão | Conforme esperado | `authorization_integration.py`, `interface_web.py` |

### Entrada estrita

| ID | Módulo | Cenário | Esperado | Obtido | Suíte / arquivo |
| --- | --- | --- | --- | --- | --- |
| CT10 | JSON | Corpo com chave duplicada | 400 | Conforme esperado | suítes de integração HTTP dos módulos (ex.: `exercicio_integration.py`) |
| CT11 | JSON | `Content-Type` diferente de `application/json` | 400 | Conforme esperado | idem |
| CT12 | JSON | Campo ou parâmetro de query inesperado | 400 | Conforme esperado | idem |
| CT13 | IDs | ID inválido ou acima do limite de `int64` | 400 | Conforme esperado | idem |
| CT14 | IDs | Registros com ID acima de 2^53 | ID preservado sem perda na API e na tela | Conforme esperado | `fluxos_integrados.py`, `recomendacoes_interface.py` |
| CT15 | Erros | Falha inesperada de banco | 500 genérico, sem SQL nem detalhes internos | Conforme esperado | suítes de integração HTTP |

### Usuários, alunos e instrutores

| ID | Módulo | Cenário | Esperado | Obtido | Suíte / arquivo |
| --- | --- | --- | --- | --- | --- |
| CT16 | Usuários | E-mail repetido na mesma academia | 409 | Conforme esperado | `usuario_integration.py` |
| CT17 | Usuários | Usuário tenta desativar a si mesmo | 403 | Conforme esperado | `usuario_integration.py` (TH-63) |
| CT18 | Usuários | Valor de `ativo` fora de 0/1 gravado no banco | 500 controlado; nunca concede acesso | Conforme esperado | `usuario_integration.py`, `aluno_instrutor_integration.py` |
| CT19 | Vínculo | Vincular aluno a usuário inativo ou de perfil errado | 400 | Conforme esperado | `aluno_instrutor_integration.py` |
| CT20 | Alunos | Cadastro, listagem e tela de alunos por ADMIN e GESTOR | 201/200; tela lista e filtra | Conforme esperado | `aluno_integration.py`, `alunos_interface.py` |

### Comercial

| ID | Módulo | Cenário | Esperado | Obtido | Suíte / arquivo |
| --- | --- | --- | --- | --- | --- |
| CT21 | Planos | Dois cadastros simultâneos com o mesmo nome | Exatamente um 201, um 409 e uma linha gravada | Conforme esperado | `plano_integration.py` |
| CT22 | Planos | Valor negativo ou duração zero | 400 | Conforme esperado | `plano_integration.py` |
| CT23 | Matrículas | Alterar o plano depois da matrícula | Matrícula mantém o snapshot (nome, valor, duração) | Conforme esperado | `matricula_integration.py`, `fluxos_integrados.py` |
| CT24 | Matrículas | Situação ATIVA, INATIVA e CANCELADA em instantes fixos | Situação derivada correta; cancelamento é terminal | Conforme esperado | `matricula_ciclo_vida` (CTest) |
| CT25 | Matrículas | `data_inicio` gravada pelo SQLite | Entre os limites lidos do mesmo relógio | Conforme esperado | `matricula_integration.py` (corrigido no PR #34) |
| CT26 | Área do aluno | ALUNO consulta as próprias matrículas | Só as dele; usuário ALUNO sem cadastro de aluno recebe 404 | Conforme esperado | `minhas_matriculas_integration.py`, `minhas_matriculas_interface.py` |
| CT27 | Planos (tela) | Coluna "Alunos ativos" | Conta alunos distintos com matrícula ATIVA; "Indisponível" se a leitura falhar | Conforme esperado | `planos_interface.py` |

### Exercícios e treinos

| ID | Módulo | Cenário | Esperado | Obtido | Suíte / arquivo |
| --- | --- | --- | --- | --- | --- |
| CT28 | Exercícios | Os 11 grupos musculares com acentos; grupo fora da lista | 201 para os 11; 400 para outro valor | Conforme esperado | `exercicio_integration.py` |
| CT29 | Treinos | INSTRUTOR altera treino de outro instrutor | 404 (fora do ownership) | Conforme esperado | `treino_integration.py` |
| CT30 | Composição | Mesmo exercício duas vezes no treino, ou ordem repetida | 409 | Conforme esperado | `treino_exercicio_integration.py` |
| CT31 | Composição | Nova associação com exercício inativo | 400; associação antiga continua visível | Conforme esperado | `treino_exercicio_integration.py` |
| CT32 | Atribuição | Repetir a atribuição do mesmo treino | 200; mantém o ID e `atribuido_em` | Conforme esperado | `aluno_treino_integration.py` |
| CT33 | Atribuição | Atribuir treino inativo como novo alvo | 400 | Conforme esperado | `aluno_treino_integration.py` |
| CT34 | Meu treino | Renomear o treino, mudar a prescrição e inativar um exercício, tudo pela API | `/api/me/treino` reflete as mudanças; o exercício inativo aparece com `ativo: false` | Conforme esperado | `aluno_treino_integration.py` (bloco da TH-51) |
| CT35 | Restrições | INSTRUTOR vinculado consulta restrições do aluno | Vê grupo e categoria, nunca a descrição | Conforme esperado | `restricao_aluno_integration.py` |

### Motor de recomendação

| ID | Módulo | Cenário | Esperado | Obtido | Suíte / arquivo |
| --- | --- | --- | --- | --- | --- |
| CT36 | Motor | 112 cenários (1 a 6 dias, 1 a 10 exercícios por dia, com e sem restrições, 5 objetivos) | A API devolve exatamente a combinação de maior pontuação calculada por um oráculo independente | Conforme esperado | `recomendacao_cenarios_integration.py` |
| CT37 | Motor | Aluno com restrição ativa | Nenhum exercício do grupo restrito na recomendação | Conforme esperado | `recomendacao_integration.py`, `motor_recomendacao/filtro_tests.cpp` (CTest `motor_recomendacao`) |
| CT38 | Motor | Todos os grupos-alvo restritos | 200 sem recomendação, motivo `SEM_EXERCICIOS_COMPATIVEIS` | Conforme esperado | `recomendacao_cenarios_integration.py` |
| CT39 | Motor | Poucos exercícios cadastrados para os grupos de um dia | Dia mais curto, sem repetir exercício; a tela mostra o aviso | Conforme esperado | `recomendacao_cenarios_integration.py`, `recomendacoes_interface.py` |
| CT40 | Motor | Mesma entrada duas vezes; preview | Mesmo resultado; a preview não grava nada | Conforme esperado | `recomendacao_integration.py`, `motor_recomendacao/selecao_tests.cpp` (CTest `motor_recomendacao`) |
| CT41 | Motor | Pior caso de combinações (11 grupos em 5 dias) | 17.325 combinações, abaixo do teto de 20.000 | Conforme esperado | `motor_recomendacao` (CTest) |
| CT42 | Aprovação | Aprovar um rascunho | Status APROVADA; treino criado e atribuído ao aluno | Conforme esperado | `recomendacao_aprovacao_integration.py`, `fluxos_integrados.py` |
| CT43 | Aprovação | Aprovar ou rejeitar uma recomendação já decidida | 409 | Conforme esperado | `recomendacao_aprovacao_integration.py` |
| CT44 | Exclusão | Excluir RASCUNHO; excluir APROVADA ou REJEITADA | 204; 409 | Conforme esperado | `recomendacao_aprovacao_integration.py` (TH-68) |
| CT45 | Exclusão | Excluir e aprovar o mesmo rascunho ao mesmo tempo | Exatamente um vence (`[200, 409]` ou `[204, 404]`) | Conforme esperado | `recomendacao_aprovacao_integration.py` |

### Interface

| ID | Módulo | Cenário | Esperado | Obtido | Suíte / arquivo |
| --- | --- | --- | --- | --- | --- |
| CT46 | Recomendações | Nome do aluno com HTML malicioso | Exibido como texto; nenhum script executa | Conforme esperado | `recomendacoes_interface.py` |
| CT47 | Recomendações | Ajuste de item no modal; falha 400 e 409 | Foco correto; 400 mantém o modal aberto; 409 recarrega | Conforme esperado | `recomendacoes_interface.py` |
| CT48 | Meu treino | Marcar exercícios como feitos, recarregar a página, virar o dia | Progresso restaurado no mesmo dia; vazio no dia seguinte | Conforme esperado | `meu_treino_interface.py` |
| CT49 | Meu treino | Cronômetro de descanso: iniciar, pausar, retomar, reiniciar, −30 s / +30 s e ir até o fim | Contagem correta, limites de 0 e 60:00 e aviso ao terminar | Conforme esperado | `meu_treino_interface.py` |
| CT50 | Navegação | Menu e telas por perfil; sessão expirada durante o uso | Cada perfil vê no menu só as telas permitidas; rota fora da lista volta ao início; 401 leva ao login | Conforme esperado | `interface_web.py` e suítes de interface |

### Fluxo integrado e banco

| ID | Módulo | Cenário | Esperado | Obtido | Suíte / arquivo |
| --- | --- | --- | --- | --- | --- |
| CT51 | E2E | ADMIN cadastra; INSTRUTOR monta treino, gera, ajusta e aprova recomendação; ALUNO vê o treino e a matrícula | Todos os passos com o status esperado; o aluno vê o treino aprovado com o ajuste | Conforme esperado | `fluxos_integrados.py` |
| CT52 | Banco | Ao fim do fluxo integrado | `integrity_check` e `foreign_key_check` sem erros; contagens por academia corretas | Conforme esperado | `fluxos_integrados.py` |
| CT53 | Banco | FKs ativas no SQLite | Inserção órfã é recusada | Conforme esperado | `sqlite_foreign_keys` (CTest) |

## Qualidade dos próprios testes

- **Prova de mutação.** Na TH-47, alterações propositais no código foram detectadas pelos
  testes: 15 pela suíte HTTP, cinco pelo teste de Repository e duas por erro de
  compilação. Na TH-60, três mutantes do oráculo foram mortos:
  - empate ficando com o último;
  - peso de recuperação alterado;
  - desempate da ordem dos dias.
- **Correções de teste.** O teste instável de `data_inicio` (PR #34) e a suíte de
  recomendações depois da TH-68 (PR #46) estão no registro de correções da Sprint 12.

## Evidências da execução

![CI da main no commit 95813bf (04/12/2026), com todos os passos verdes](../img/sprint09-ci-verde.png)

Os dois prints abaixo são da execução local em 04/12/2026, com o código da `main`
(`a2e60f9`). Os testes C++ foram compilados em MSYS2 UCRT64, sem warnings. A suíte
Python rodou contra o `traininghub.exe` do pacote do CI. No GitHub, o log do CTest só
aparece para quem está logado.

![Saída do CTest: 11 de 11 testes C++ aprovados](../img/sprint09-ctest.png)

![Saída de uma suíte Python (fluxos_integrados.py)](../img/sprint09-fluxos-integrados.png)

## Correção de bugs

Os bugs encontrados pelos testes, pelas revisões e pela verificação visual estão no
[registro de correções da Sprint 12](sprint-12.md#registro-das-correções-de-bugs),
com data, causa, correção e fonte. Os que vieram dos próprios testes:

- o teste instável de `data_inicio` (PR #34, 02/12/2026);
- o valor inválido de `ativo` lido como ativo (TH-33, 21/11/2026);
- a troca de ordem sem desfazer na montagem de treinos (TH-49, 03/12/2026);
- a suíte de interface após a TH-68 (PR #46, 04/12/2026).

Não há bug conhecido em aberto nos fluxos principais. As limitações conhecidas estão em
[limitacoes-e-roadmap.md](../limitacoes-e-roadmap.md).

## Testes de validação

Validam a entrada em duas camadas:

- **Servidor:** JSON estrito, tipos, limites e regras de domínio. Casos CT10 a CT15
  (entrada estrita) e os casos 400 e 409 de cada módulo, por exemplo:
  - CT21 a CT27: valores e durações de plano, matrícula ativa;
  - CT28 a CT35: séries, repetições, ordem, exercício inativo;
  - CT36 a CT45: parâmetros do motor, exercício restrito no ajuste e na aprovação.
- **Telas:** as suítes de interface conferem as mensagens de erro de cada formulário
  e que a tela não envia dados inválidos ao servidor.

![Validação de formulário na tela](../img/sprint09-validacao.png)

## Testes de navegação

As suítes de interface executam o JavaScript real das telas contra o servidor real.
Elas conferem:

- o menu por perfil (CT50);
- a troca de telas pelo menu e pelos links;
- o foco depois de cada ação, para quem usa teclado ou leitor de tela;
- a volta ao login quando a sessão expira;
- os fluxos de várias telas, como Treinos → Montar → Voltar e Recomendações →
  Revisar → Voltar.

Também houve verificação manual no Chrome, em 375 px e em desktop, nas TH-65 e TH-67.

## Atualização da documentação

| Documento | O que mudou | Quando |
| --- | --- | --- |
| `docs/TH-*.md` | Um documento por TH, com contrato, testes e revisão | Com cada TH |
| `docs/TH-51-60-61-validacao.md` | Consolidação dos testes e da validação do motor | 03/12/2026 |
| [README](../../README.md), [Manual do Usuário](../manual-usuario.md), [Manual Técnico](../manual-tecnico.md) | Instalação, uso, arquitetura, APIs e testes | TH-62 |
| [Roteiro de demonstração](../roteiro-demonstracao.md), [Limitações e roadmap](../limitacoes-e-roadmap.md) | Apresentação e trabalhos futuros | TH-62 |
| `docs/IMPLEMENTATION_STATUS.md` | Estado real de cada módulo | TH-62 |

## Repositório

<https://github.com/Alessandro-Mathews/trainingHub>. Os testes ficam em `tests/` e o CI
em `.github/workflows/ci.yml`.

## Dificuldades e próximos passos

- **Build local bloqueado** pelo incidente do vcpkg (Sprint 12). Os testes C++ passaram
  a rodar só no CI, e as suítes Python, com o pacote gerado pelo CI.
- **Testes de interface sem navegador real:** o dublê de DOM não pegou um erro de
  `NodeList`, achado só na verificação visual (TH-67). Próximo passo: testes com um
  navegador automatizado.
- **Tempo:** boa parte dos módulos entrou nos últimos dias. Os testes acompanharam cada
  entrega, mas não houve uma rodada de testes com usuários reais.
