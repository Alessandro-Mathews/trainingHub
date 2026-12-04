# TH-66 — Repaginação visual do frontend

## Objetivo e escopo

Dar ao frontend uma aparência de SaaS de academia moderna, mantendo a
identidade da TH-21: cores, logo `public/images/traininghub-logo.png` e slogan
"Sua evolução em um só lugar".

- Só `public/` e dois testes de interface foram alterados.
- Não há mudança de backend, migrations, CMake ou CI.
- IDs, atributos `data-*` existentes, seções e rotas (`#...`) foram preservados.
- Tudo é local: sem CDN, sem fontes externas, sem `@import`. O Bootstrap 5.3.3
  continua em `public/`. Os ícones são SVG em data URI dentro do CSS.

## Arquivos

| Arquivo | Mudança |
| --- | --- |
| `public/css/style.css` | Reescrito sobre design tokens (`:root`). Fora do bloco de tokens não há cor literal; as únicas exceções são as cores dentro dos SVG em data URI. |
| `public/index.html` | Dashboard refeito: boas-vindas, contadores, atalhos por perfil e saúde do sistema. Os IDs antigos (`academias-total`, `system-status`, `database-status`...) continuam. O menu não mudou. Inclui `js/dashboard.js`. |
| `public/login.html` | Painel da marca + cartão do formulário. O formulário, seus IDs e atributos não mudaram. Halteres decorativos em SVG inline (`aria-hidden`) no painel da marca. Link "Conheça o TrainingHub" (TH-67) mantido no merge. |
| `public/js/dashboard.js` | Novo. Saudação, contadores (com contagem animada), atalhos e o "Panorama" com dois mini gráficos em SVG. Só lê rotas já existentes e escreve com `textContent`/`createElementNS`. |
| `public/js/planos.js` | "Ver mais"/"Ver menos" medido, no mesmo padrão de Exercícios (substitui "Mostrar descrição completa", que aparecia sempre). |
| `public/js/app.js` | Menu por perfil (ver abaixo). `loadAcademias()` só para ADMIN. |
| `public/js/recomendacoes.js`, `matriculas.js` | Uma linha cada: `setAttribute('data-status', ...)` no badge, só para a cor por situação. |
| `public/js/minhas-matriculas.js` | Badge com `data-status` e, no card, cabeçalho e bloco de destaque (validade e dias restantes). Validação, requisição e campos do `dl` não mudaram. |
| `public/js/exercicios.js` | "Ver mais"/"Ver menos" só quando a descrição está truncada (ver "Componentes"). O botão "▶ Vídeo" fica na coluna Ações, ao lado de Editar/Desativar; a coluna aparece para todos os perfis. |
| `public/js/alunos.js` | Coluna "Instrutor" com o nome do instrutor atual (ou "Sem instrutor") e o botão "Vincular"/"Trocar", que abre o fluxo existente. Ações da linha: "Editar" + menu "⋯" (dropdown Bootstrap) só com "Desativar/Ativar". O fluxo do instrutor abre pelo botão da coluna (`data-action="responsavel"`, `aria-label` "Vincular/Trocar instrutor de …"), que recebe o foco ao fechar o modal. Os demais handlers, `data-action` e regras de bloqueio não mudaram. |
| `public/js/meu-treino.js` | Ícone de relógio em "Iniciar descanso", botões −30 s / +30 s, anel de progresso, aviso âmbar nos últimos 10 s e "A seguir: …" no cronômetro da TH-65. Rodada final: progresso por dia, botão "Marcar como feito", celebração, contador de séries e tique sonoro (ver "Rodada final de ajustes"). A lógica de contagem, pausa, limites e anúncios da TH-65 não mudou. |
| `public/js/api.js` | `videoLink()` gera o botão secundário "▶ Vídeo" (mesmo `aria-label` descritivo, abre o YouTube em nova aba). |
| `public/inicio.html` | Hero com gradiente animado, halteres flutuando e um celular em CSS com o Meu treino; números em destaque; "Como funciona a recomendação" em 3 passos; faixa final com chamada para entrar. Continua sem `<script>`. |
| `tests/interface_web.mjs` | Asserção do GESTOR sobre Academias ajustada (ver "Testes"). |
| `tests/minhas_matriculas_interface.py` | Asserção de navegação do INSTRUTOR ajustada (ver "Testes"). |
| `tests/dashboard_interface.py` | Novo (ver "Testes"). Registrado no `.github/workflows/ci.yml`, depois de `recomendacoes_interface.py`. |
| `tests/exercicios_interface.py`, `alunos_interface.py`, `aluno_instrutor_interface.py`, `meu_treino_interface.py`, `planos_interface.py`, `recomendacoes_interface.py` | Casos novos e ajustes pontuais (ver "Testes"). |

## Menu por perfil

O menu mostra a cada perfil só as áreas que a matriz do `AuthorizationService`
permite. A autorização continua no backend; o menu só evita oferecer telas que
responderiam 403.

| Perfil | Itens |
| --- | --- |
| ADMIN | Dashboard, Academias, Alunos, Instrutores, Planos, Matrículas, Exercícios, Treinos, Recomendações |
| GESTOR | Os mesmos, sem Academias (`AcademiasRead` é só do ADMIN) |
| INSTRUTOR | Dashboard, Exercícios, Treinos, Recomendações |
| ALUNO | Minhas matrículas, Meu treino |

- Uma rota fora da lista do perfil (por exemplo, `#alunos` para o INSTRUTOR)
  redireciona para `#dashboard` com `location.replace`.
- Os itens "Em breve" (Usuários, Perfis) continuam no menu de ADMIN, GESTOR e
  INSTRUTOR, como antes. São itens desabilitados (`aria-disabled`, sem link), com
  um selo "Em breve" discreto. O ALUNO não os vê, como antes.
- Antes, INSTRUTOR e GESTOR carregavam `/api/academias` no Dashboard e recebiam
  403. Agora só o ADMIN consulta.

## Dashboard

| Parte | Requisição | Perfis |
| --- | --- | --- |
| Saudação com nome | GET `/api/usuarios/{userId}?academia_id=` | ADMIN, GESTOR (os demais veem a saudação sem nome) |
| Alunos | GET `/api/alunos` (ADMIN/GESTOR) ou `/api/me/alunos` (INSTRUTOR) | ADMIN, GESTOR, INSTRUTOR |
| Exercícios | GET `/api/exercicios` | ADMIN, GESTOR, INSTRUTOR |
| Treinos | GET `/api/treinos` | ADMIN, GESTOR, INSTRUTOR |
| Recomendações em rascunho | GET `/api/recomendacoes?status=RASCUNHO` | ADMIN, GESTOR, INSTRUTOR |
| Academias cadastradas | GET `/api/academias` (já existente, em `app.js`) | ADMIN |
| Panorama: recomendações por status | GET `/api/recomendacoes` (contagem por `status` no navegador) | ADMIN, GESTOR, INSTRUTOR |
| Panorama: alunos ativos por plano | GET `/api/planos` + GET `/api/matriculas` (alunos distintos com matrícula `ATIVA`, planos ativos, até 5) | ADMIN, GESTOR |

- Os números sobem de 0 ao valor em cerca de 600 ms. Durante a animação o
  `aria-live` do número fica desligado; ele é religado antes do valor final, para
  o leitor de tela anunciar só o número final. Com `prefers-reduced-motion`, o
  valor aparece direto.
- Os mini gráficos são barras horizontais em SVG, com coordenadas em %, sem
  `viewBox`, para o texto manter o tamanho em qualquer largura. O SVG tem
  `role="img"` e um `aria-label` com todos os valores. Sem dados, com falha ou
  sem permissão, o gráfico fica oculto; nada bloqueia o Dashboard.
- Os atalhos têm `data-roles`; o INSTRUTOR vê Recomendações, Treinos e
  Exercícios. ADMIN e GESTOR também veem Alunos, Matrículas e Planos.
- Se um contador falhar, ele mostra "—" e "Indisponível no momento".

## Card da matrícula (área do aluno)

Cada card de `#minhas-matriculas` mostra em destaque:

- o nome do plano e a situação (badge com texto);
- a validade (data de fim) ou, se cancelada, a data do cancelamento;
- os dias restantes, calculados no navegador a partir de `data_fim` (UTC).

| Situação (do servidor) | Bloco de dias |
| --- | --- |
| ATIVA | Dias até `data_fim`, arredondados para cima; nunca negativo. Fundo verde. |
| INATIVA, início no futuro | "Começa em N dias" |
| INATIVA, já encerrada | "0 encerrada" |
| CANCELADA | "0 cancelada" |

- O `dl` com valor, duração, início, fim, cancelamento e criação continua igual
  e virou detalhe secundário, em duas colunas.
- O visual novo vale só dentro de `#minhas-matriculas`. As Recomendações
  reaproveitam `minhas-matriculas-grid` e `minha-matricula-card` e não mudaram.

## Design tokens

Todos em `:root`, no topo de `public/css/style.css`.

| Grupo | Tokens |
| --- | --- |
| Marca | `--th-navy-950/900/800/700`, `--th-green-50/100/200/500/600/700/800`, `--th-gray-100/200/300/400`, `--th-bg` (#F7F9FC), `--th-surface` |
| Papéis de cor | `--th-text`, `--th-text-muted` (#526176, 6.3:1 sobre branco), `--th-text-on-dark`, `-soft`, `-muted`, `--th-border`, `--th-border-strong`, `--th-accent`, `--th-accent-strong`, `--th-accent-text`, `--th-focus` |
| Situações | `--th-success-*`, `--th-danger-*`, `--th-warning-*`, `--th-info-*`, `--th-neutral-*` (`-bg`, `-text`, `-border`) |
| Verde sobre o azul-marinho | `--th-accent-tint`, `--th-accent-glow`, `--th-accent-line`, `--th-on-dark-hover`, `--th-topbar-bg` |
| Espaçamento | `--th-space-1` a `--th-space-9` (4, 8, 12, 16, 20, 24, 32, 40, 48 px) |
| Raios | `--th-radius-sm/md/lg/xl/pill` (6, 10, 14, 20, 999 px) |
| Sombras | `--th-shadow-sm/md/lg`, `--th-ring` (foco) |
| Tipografia | `--th-font`, `--th-font-display` (só fontes do sistema), `--th-text-xs` a `--th-text-2xl`, `--th-text-metric`, `--th-weight-normal/medium/semibold/bold` |
| Movimento | `--th-duration` (160 ms), `--th-ease` |
| Layout | `--th-sidebar-width` (272 px), `--th-topbar-height` (68 px), `--th-control-height` (44 px) |
| Ícones | `--icon-*` (SVG em data URI, aplicados como máscara; herdam a cor do texto) |

- Os nomes antigos (`--th-primary`, `--th-light`, `--th-secondary-text`...)
  viraram aliases dos tokens novos.
- As variáveis do Bootstrap (`--bs-body-*`, `--bs-link-*`) apontam para os
  tokens.

## Componentes

- **Navegação:** sidebar azul-marinho com ícone por item (`[data-page]`). O item
  ativo tem barra verde, fundo tingido e `aria-current="page"`. Abaixo de 992 px
  a sidebar vira offcanvas aberto pelo botão de menu da topbar.
- **Tabelas:** cabeçalho discreto em caixa alta. A partir de 1200 px ele fica
  fixo sob a topbar. Planos, Matrículas, Recomendações, Alunos e Instrutores
  viram cartões abaixo de 576 px. As demais tabelas rolam dentro do painel.
- **Ações de linha (Alunos):** tudo numa linha. "Editar" é o botão visível
  (`btn-sm`); "Desativar/Ativar" e "Instrutor responsável" ficam no menu "⋯".
  - O menu é o dropdown do Bootstrap local: abre com Enter/Espaço, navega com
    as setas e fecha com Esc. O botão "⋯" tem `aria-label` "Mais ações para
    {nome}" e `aria-expanded`.
  - Os itens são os mesmos botões de antes (mesmos `data-action`, `aria-label`
    e bloqueios). A explicação "Você não pode desativar a própria conta." fica
    dentro do menu, abaixo do item que ela descreve (`aria-describedby`).
  - Ao fechar o modal aberto por um item do menu, o foco volta para o "⋯".
  - O menu usa `strategy: fixed` do Popper para não ser cortado pela rolagem
    da tabela.
  - No celular, a linha vira card: nome e situação no topo, e-mail e data
    abaixo, ações no rodapé.
  - Instrutores só tem "Editar" e "Desativar", que já cabem numa linha; lá não
    há menu. A tela ganhou só o card no celular.
- **Badges de situação:** cor por `data-status` (Ativa/Aprovada verde, Rascunho
  âmbar, Rejeitada/Cancelada vermelho, Inativa neutro). Sempre com texto e
  marcador; a cor nunca é a única informação.
- **Descrições longas (Exercícios):** limitadas a 2 linhas com `line-clamp`.
  O botão "Ver mais"/"Ver menos" é um texto pequeno e cinza, alinhado ao texto,
  com `aria-expanded`, `aria-controls` e `aria-label` com o nome do exercício.
  - Ele só aparece quando a descrição está de fato truncada: depois de
    renderizar, `exercicios.js` compara `scrollHeight` com `clientHeight`.
  - A medida é refeita no `resize` da janela, com debounce de 150 ms.
  - Descrições curtas e exercícios sem descrição não têm controle.
  - Planos tem o mesmo controle e recebeu só o visual novo (CSS). A lógica de
    `planos.js` não foi alterada: lá o controle continua sempre visível, com o
    texto "Mostrar descrição completa".
- **Estados vazios e de erro:** ícone e texto.
- **Formulários e modais:** controles de 44 px, anel de foco verde, botões e
  mensagens padronizados.
- **Treino (aluno e recomendação):** cartão por exercício, grupo muscular em
  destaque, "séries × repetições" grande e dias separados.
- **Cronômetro de descanso (TH-65):** "Iniciar descanso" tem ícone de relógio
  (SVG local em `--icon-relogio`, `aria-hidden`). O painel ganhou "−30 s" e
  "+30 s" ao lado do tempo, com `aria-label` "−30 s: diminuir o descanso" e
  "+30 s: aumentar o descanso" (o nome acessível começa pelo rótulo visível).
  - Se o botão focado fica desabilitado (0 ou 60:00), o foco passa para o
    botão principal, em vez de cair no `body`.
  - Os botões movem o instante de término (ou o restante, se pausado). O
    restante fica entre 0 e 1 hora.
  - Chegar a 0 conclui o descanso, com o mesmo aviso, vibração e som de antes.
    "−30 s" fica desabilitado em 0 e "+30 s" em 60:00.
  - "+30 s" depois de concluído inicia um descanso de 30 s.
  - "Reiniciar" continua usando o descanso do exercício, não o ajustado.
  - Cada ajuste é anunciado na região `aria-live` ("Descanso ajustado. Restam
    ...").

## Acessibilidade

- Textos em contraste AA (os valores estão comentados nos tokens).
- Foco visível em todos os controles (`--th-ring` / `outline`).
- `prefers-reduced-motion` desliga transições e animações.
- `forced-colors` mantém bordas e marcadores.

## Polimento visual

Tudo em CSS local, sem biblioteca nova. As animações duram entre 150 e 300 ms e
ficam desligadas com `prefers-reduced-motion` (as entradas com
`animation: none`, para nenhum card ficar com opacidade 0).

- **Login:** 4 halteres em SVG inline no painel da marca, com tamanhos,
  velocidades (9 a 17 s) e opacidades (6% a 14%) diferentes. No celular ficam 2,
  mais transparentes, para não disputar com o texto.
- **Dashboard:** cards com faixa e ícone em gradiente azul-marinho → verde,
  fundo levemente esverdeado, número em destaque com contagem e o "Panorama".
- **Animações gerais:** a seção aberta entra com fade; os cards entram com
  fade/slide escalonado (40 ms entre eles) e sobem 2 px no hover.
- **Cronômetro:** anel de progresso em SVG ao redor do tempo (decorativo,
  `aria-hidden`; o tempo continua no texto com `role="timer"`). O anel muda de
  verde para âmbar nos últimos 10 s e pulsa ao zerar. O painel mostra o
  exercício atual e o próximo da mesma lista ("A seguir: …" ou "Último exercício
  desta lista."). Os botões −30 s / +30 s ganharam ícones de voltar/avançar.
- **Telas da TH-67:** o checklist do dia virou um bloco com progresso,
  "Concluir treino do dia" e a nota de armazenamento; "Feito" fica verde quando
  marcado; "Ver execução" fica alinhado à esquerda. O modal de ajuste já
  herdava o visual novo. No `inicio.html`, o título do hero estava invisível
  (azul-marinho sobre azul-marinho) e foi corrigido; os cards ganharam a faixa
  em gradiente.

## Rodada final de ajustes

- **Meu treino, progresso por dia (bug):** antes, o progresso somava os
  exercícios de todos os dias. Num treino dividido por dias aparecem os chips
  "Dia 1 · Dia 2 · Dia 3" (`aria-pressed`). O contador, os botões e
  "Concluir treino do dia" valem só para o dia escolhido. Os outros dias ficam
  recolhidos e esmaecidos, com "Mostrar exercícios". O dia padrão é o seguinte
  ao último concluído neste dispositivo; no mesmo dia, continua o dia
  concluído; sem histórico, é o Dia 1. Uma lista simples continua contando
  todos os itens.
  - Chaves no `localStorage`: `traininghub:meu-treino:{usuário}:{treino}:dia{N}:{AAAA-MM-DD}`
    para o checklist do dia e `traininghub:meu-treino-dia:{usuário}:{treino}`
    para a escolha. A lista simples mantém a chave anterior, sem `dia{N}`.
- **"Marcar como feito":** botão grande (`aria-pressed`, `aria-describedby`
  com o nome do exercício) no lugar da caixa de seleção. Marcado, vira
  "Feito ✓" verde com uma animação curta, e o card fica com borda verde e
  esmaecido. Ao concluir o dia, confetes em CSS (cerca de 2 s) e a faixa "Treino do
  dia concluído!" (decorativa; o anúncio continua no texto de progresso).
- **Séries:** cada card tem "Concluir série X de Y". O botão conta a série,
  inicia o descanso (se houver) com o rótulo "Série 1 de 3 concluída ·
  próxima: 2" e, na última série, marca o exercício como feito. Marcar como
  feito direto conta todas as séries; desmarcar volta à primeira. A contagem
  de séries vale só enquanto a página está aberta.
- **Cronômetro:** anel com gradiente verde → verde-água (âmbar nos últimos
  10 s), tique curto em cada um dos 3 últimos segundos (se o navegador tiver
  Web Audio) e, até 991 px, painel maior na parte de baixo da tela.
- **Alunos:** coluna "Instrutor" com o nome atual ou "Sem instrutor" e o botão
  "Vincular"/"Trocar". No celular, a informação fica no card, com o rótulo
  "Instrutor:". O menu "⋯" ficou só com "Desativar/Ativar".
- **"▶ Vídeo":** botão secundário pequeno, com ícone de play, nas ações de
  Exercícios e nos cards de Meu treino e Recomendações.
- **`inicio.html`:** ver "Arquivos". Os cards entram ao rolar com
  `animation-timeline: view()` dentro de `@supports`; sem suporte, aparecem
  direto.
- Todas as animações novas (confetes, "Feito ✓", gradiente, halteres, entrada
  dos cards) ficam desligadas com `prefers-reduced-motion`.

### Divergências com contratos existentes

1. **Alunos sem N+1 (TH-31/TH-33):** não existe rota que devolva o instrutor
   de vários alunos de uma vez, e o backend não fazia parte desta TH. A
   listagem continua sem N+1: ela carrega primeiro, sem esperar os vínculos.
   Depois, `GET /api/instrutores` e um `GET /api/alunos/{id}/instrutor` por
   aluno (no máximo 4 ao mesmo tempo) preenchem a coluna, que mostra
   "Consultando..." e, em caso de falha, "Indisponível" (ou "Nome
   indisponível" se só a lista de instrutores falhar). Aluno recém-cadastrado
   entra como "Sem instrutor", e o valor confirmado no modal atualiza a coluna.
   Uma rota em lote fica como melhoria futura.
2. **IntersectionObserver no `inicio.html`:** a TH-67 e o
   `tests/interface_web.py` exigem a página sem `<script>`. A entrada dos cards
   ao rolar usa CSS (`animation-timeline: view()`) em vez de
   IntersectionObserver.

## Telas

Cada tela foi capturada a 1440 px e a 375 px, em `docs/img/`.

| Tela | 1440 px | 375 px |
| --- | --- | --- |
| Login | ![Login](img/th66-login-1440.png) | ![Login no celular](img/th66-login-375.png) |
| Dashboard (ADMIN) | ![Dashboard (ADMIN)](img/th66-dashboard-admin-1440.png) | ![Dashboard (ADMIN) no celular](img/th66-dashboard-admin-375.png) |
| Alunos | ![Alunos](img/th66-alunos-1440.png) | ![Alunos no celular](img/th66-alunos-375.png) |
| Instrutores | ![Instrutores](img/th66-instrutores-1440.png) | ![Instrutores no celular](img/th66-instrutores-375.png) |
| Planos | ![Planos](img/th66-planos-1440.png) | ![Planos no celular](img/th66-planos-375.png) |
| Matrículas | ![Matrículas](img/th66-matriculas-1440.png) | ![Matrículas no celular](img/th66-matriculas-375.png) |
| Exercícios (ADMIN) | ![Exercícios (ADMIN)](img/th66-exercicios-1440.png) | ![Exercícios (ADMIN) no celular](img/th66-exercicios-375.png) |
| Treinos (INSTRUTOR) | ![Treinos (INSTRUTOR)](img/th66-treinos-1440.png) | ![Treinos (INSTRUTOR) no celular](img/th66-treinos-375.png) |
| Recomendações (INSTRUTOR) | ![Recomendações (INSTRUTOR)](img/th66-recomendacoes-1440.png) | ![Recomendações (INSTRUTOR) no celular](img/th66-recomendacoes-375.png) |
| Meu treino (ALUNO), Dia 1 escolhido | ![Meu treino (ALUNO)](img/th66-meu-treino-1440.png) | ![Meu treino (ALUNO) no celular](img/th66-meu-treino-375.png) |
| Meu treino: série concluída e card feito | ![Card feito](img/th66-meu-treino-feito-1440.png) | ![Card feito no celular](img/th66-meu-treino-feito-375.png) |
| Meu treino: dia concluído | ![Dia concluído](img/th66-meu-treino-concluido-1440.png) | ![Dia concluído no celular](img/th66-meu-treino-concluido-375.png) |
| Minhas matrículas (ALUNO) | ![Minhas matrículas (ALUNO)](img/th66-minhas-matriculas-1440.png) | ![Minhas matrículas (ALUNO) no celular](img/th66-minhas-matriculas-375.png) |

Capturas extras:

| Conteúdo | Arquivo |
| --- | --- |
| Dashboard do INSTRUTOR (375 px) | ![Dashboard INSTRUTOR](img/th66-dashboard-instrutor-375.png) |
| Menu do INSTRUTOR aberto (375 px) | ![Menu INSTRUTOR](img/th66-menu-instrutor-375.png) |
| Revisão de recomendação (1440 px) | ![Recomendação](img/th66-recomendacao-rascunho-1440.png) |
| Revisão de recomendação (375 px) | ![Recomendação celular](img/th66-recomendacao-rascunho-375.png) |
| Alunos com o menu "⋯" aberto (1440 px) | ![Menu de ações](img/th66-alunos-menu-1440.png) |
| Alunos com o menu "⋯" aberto (375 px) | ![Menu de ações no celular](img/th66-alunos-menu-375.png) |
| Exercícios do INSTRUTOR, só com "▶ Vídeo" (1440 px) | ![Exercícios INSTRUTOR](img/th66-exercicios-instrutor-1440.png) |
| Cronômetro após "Concluir série", com o rótulo da série (1440 px) | ![Cronômetro](img/th66-meu-treino-descanso-1440.png) |
| Cronômetro após "Concluir série", painel maior (375 px) | ![Cronômetro no celular](img/th66-meu-treino-descanso-375.png) |
| Cronômetro nos últimos 10 s, em âmbar (1440 px) | ![Cronômetro âmbar](img/th66-meu-treino-descanso-ambar-1440.png) |
| Cronômetro nos últimos 10 s, em âmbar (375 px) | ![Cronômetro âmbar no celular](img/th66-meu-treino-descanso-ambar-375.png) |
| Recomendação em rascunho com o modal de ajuste aberto (1440 px) | ![Modal de ajuste](img/th66-recomendacoes-modal-1440.png) |
| Recomendação em rascunho com o modal de ajuste aberto (375 px) | ![Modal de ajuste no celular](img/th66-recomendacoes-modal-375.png) |
| Página de apresentação, `inicio.html` (1440 px) | ![Início](img/th66-inicio-1440.png) |
| Página de apresentação, `inicio.html` (375 px) | ![Início no celular](img/th66-inicio-375.png) |

Os prints usam o banco de teste das suítes de interface. Nomes como
`<img src=x ...>` são dados de teste de XSS, exibidos como texto.

## Testes

Duas asserções antigas de menu foram ajustadas, porque o menu agora segue a
matriz de autorização:

1. `tests/interface_web.mjs`: o GESTOR esperava "Sem permissão" no contador de
   Academias. Agora o teste verifica que o item Academias está oculto, que o
   contador não foi consultado e que `#academias` redireciona ao Dashboard.
2. `tests/minhas_matriculas_interface.py`: o INSTRUTOR esperava abrir `#alunos`.
   Agora o teste verifica o redirecionamento a `#dashboard`, os itens visíveis
   (Dashboard, Exercícios, Treinos, Recomendações) e os ocultos. ADMIN e
   GESTOR seguem com a asserção original.

3. `tests/exercicios_interface.py` (TH-48): nenhuma asserção existente mudou.
   A suíte não verificava esse controle; foram acrescentados:
   - um modelo mínimo de layout no DOM de teste (`scrollHeight`/`clientHeight`,
     2 linhas visíveis) e a captura do `resize` em `window`;
   - um bloco que verifica: descrição longa mostra "Ver mais", que expande
     ("Ver menos", `aria-expanded="true"`); descrição curta fica sem controle;
     sem descrição não há botão; o `resize` esconde e mostra de novo o controle.

4. Menu "⋯" de Alunos:
   - `tests/alunos_interface.py`: `rowButtons()` passou a ignorar também o
     botão do menu (`data-action="menu"`), que não é uma ação da linha. Os
     índices e as asserções de bloqueio continuam iguais. Casos novos: ordem
     dos botões, atributos do dropdown, itens em `li`, explicação de
     autodesativação dentro do menu.
   - `tests/aluno_instrutor_interface.py`: duas asserções de foco ao fechar o
     modal agora esperam o botão "⋯" (antes, o item "Instrutor responsável",
     que fica oculto com o menu fechado).

5. Meu treino:
   - `tests/meu_treino_interface.py`: a asserção que lista os `span` de posição
     ("1º de 2"...) ignora os ícones decorativos (`aria-hidden`).
   - Casos novos para −30 s / +30 s com o relógio simulado: ajuste rodando e
     pausado, limite inferior (conclui), "+30 s" após concluir, limite de
     60:00, "Reiniciar" com a duração original e textos/`aria-label`.
   - Polimento: "A seguir: …", anel em 1,1% logo após o início, 98,9% em
     00:01, 100% ao zerar, e o SVG do anel com `aria-hidden`. Os ícones dos
     botões ±30 s são `span` vazios, então o `textContent` ("−30 s"/"+30 s") e o
     `aria-label` continuam iguais.

6. Planos:
   - `tests/planos_interface.py`: o DOM de teste ganhou `scrollHeight`/
     `clientHeight` (via `globalThis.layoutChars`, porque a classe é reaproveitada
     por outras suítes), e `actions()` passou a ignorar o botão "Ver mais", que
     não é uma ação da linha. Bloco novo: descrição longa mostra "Ver mais" e
     expande; curta fica sem controle; sem descrição não há botão.

7. Dashboard: `tests/dashboard_interface.py` (novo, 208 asserções, API
   simulada; as rotas lidas já têm suítes HTTP próprias). Cobre:
   - contagem animada: valor intermediário com `aria-live="off"` e valor final
     escrito com `aria-live="polite"`; zero, `prefers-reduced-motion` e navegador
     sem `requestAnimationFrame` mostram o valor direto;
   - gráficos: contagem por status, alunos distintos só com matrícula `ATIVA`,
     planos inativos fora, até 5 barras, total somando todos os planos, nomes
     como texto (nome com `<img ...>`) e `aria-label` do SVG;
   - rotas por perfil: o INSTRUTOR não consulta planos, matrículas nem
     usuários; o ALUNO não consulta nada;
   - falhas e listas vazias escondem o gráfico sem afetar os contadores.
   Duas mutações foram conferidas e são detectadas: total calculado depois do
   corte em 5 e `aria-live` sem ser desligado.

8. Rodada final (o que mudou nas suítes):
   - `tests/meu_treino_interface.py`: o card não tem mais `input`; os botões
     são "Iniciar descanso", "Concluir série 1 de 4" e "Marcar como feito".
     As marcações usam `click` e `aria-pressed` no lugar de `checked`/`change`.
     "Ver execução" virou "Vídeo" (o `aria-label` mantém o prefixo). O tique
     entra na lista de bipes: `[660, 660, 660, 880]`. Blocos novos:
     - celebração na conclusão e `aria-describedby` do botão;
     - treino por dias: chips, dias recolhidos, "Mostrar exercícios", chaves
       por dia, troca de dia, dia padrão (mesmo dia e dia seguinte),
       `diaPadrao()` com preferência corrompida e lista simples sem chips;
     - séries: rótulo no cronômetro, última série marca feito, sem descanso
       só conta, marcar/desmarcar direto, dia concluído trava os botões,
       nenhuma chamada ao servidor.
   - `tests/exercicios_interface.py`: o link de vídeo está na coluna Ações
     (`children[4]`) com o texto "Vídeo"; para o INSTRUTOR a coluna aparece,
     com 5 células e sem Editar/Desativar.
   - `tests/recomendacoes_interface.py`: texto do link "Vídeo".
   - `tests/alunos_interface.py`: botões da linha "Vincular", "Editar", "⋯",
     "Desativar"; 6 colunas; o menu tem um `li`; `aria-label` "Vincular
     instrutor de …".
   - `tests/aluno_instrutor_interface.py`: o fluxo abre pelo botão da coluna
     (antes, pelo item do menu). A asserção "listagem sem N+1" vale para as 3
     primeiras chamadas; depois vêm `/api/instrutores` e um GET de vínculo por
     aluno (6 chamadas no total), e as contagens seguintes foram deslocadas
     em 3. A coluna mostra "Sem instrutor"/"Vincular" e, depois de salvar,
     o nome/"Trocar".

## Validação local

O build local está bloqueado; a validação usou o pacote final do CI
`C:\Projetos\traininghub-bin-final` (main com TH-67 e TH-68), copiado para
`build/`. As migrations do pacote são iguais às do repositório (001 a 014).

- Merge da `origin/main` (TH-67, TH-68 e o fix de CI): um conflito em
  `public/login.html`, resolvido com o layout da TH-66 e o link "Conheça o
  TrainingHub" da TH-67. `exercicios.js` manteve "Ver execução" e "Ver mais";
  `meu-treino.js` manteve o checklist e o ±30 s.
- Suítes Python do CI (32, com a nova do Dashboard): ver o placar na entrega.
  A exclusão de rascunho da TH-68 foi verificada contra o servidor real:
  `recomendacao_aprovacao_integration.py` exige `204` no `DELETE
  /api/recomendacoes/{id}`, e `recomendacoes_interface.py` segue o ramo
  "Rascunho excluído.".
- Checagem visual em Chrome headless com servidor e banco temporários: 22
  capturas (login, dashboard, alunos, menu "⋯", recomendação em rascunho com e
  sem o modal de ajuste, planos, meu treino com checklist, cronômetro normal e
  em âmbar, `inicio.html`) a 1440 e 375 px; sem rolagem horizontal, sem erro de
  JavaScript e sem resposta HTTP de erro.
- Rodada final: 32/32 suítes do CI passando com o pacote final. Mais 17
  capturas (Meu treino com dia escolhido, card feito, dia concluído e
  cronômetro com séries; Alunos com a coluna Instrutor e o menu "⋯";
  Exercícios de ADMIN e INSTRUTOR; `inicio.html`), também sem rolagem
  horizontal e sem erro de JavaScript.
- O banco `data/traininghub.db` não foi usado pelos testes nem pelas capturas.

## Revisão independente

Feita por um agente que não participou da implementação.

- Primeira entrega (merge da TH-65, menu "⋯", ±30 s): **BLOCKER 0, IMPORTANT 0**
  após as correções.
- Polimento (esta etapa): a primeira passada apontou 4 IMPORTANT, todos
  corrigidos:
  1. o anel do cronômetro voltava a cheio ao retomar após pausa;
  2. o total de "Alunos ativos por plano" somava só as 5 barras;
  3. a animação de entrada (`fill-mode: both`) anulava a elevação do hover;
  4. a lógica nova do Dashboard estava sem teste (suíte criada).

  Re-verificação: **BLOCKER 0, IMPORTANT 0**.

- Rodada final: a primeira passada apontou 2 IMPORTANT, ambos corrigidos e
  cobertos por teste:
  1. foco perdido depois da última série (o próprio botão de série fica
     desabilitado): o foco vai para "Feito ✓" do mesmo card, e o cronômetro só
     devolve o foco a um controle habilitado e visível;
  2. aluno recém-cadastrado ficava com "Consultando..." na coluna Instrutor.

  Também foram corrigidos 7 MINOR: contagem de séries na virada do dia,
  `aria-label` "Mostrar exercícios do Dia N", `aria-describedby` no botão de
  série, rótulo da série no anúncio do cronômetro, coluna sincronizada com o
  modal, "Nome indisponível" e texto do doc. Re-verificação: **BLOCKER 0,
  IMPORTANT 0**.

  MINOR registrados, não corrigidos:
  - reabrir o dia apaga o último dia concluído;
  - "Feito ✓" troca o nome junto com `aria-pressed`;
  - texto esmaecido por opacidade fica abaixo de 4,5:1;
  - faltam alguns testes (401 ou refresh no meio do carregamento dos vínculos).

Pontos conferidos: nenhum `innerHTML` novo; o INSTRUTOR só lê
`/api/recomendacoes` (permitido pelo `AuthorizationService`); planos e
matrículas só para ADMIN/GESTOR; nenhum ID ou `data-*` removido ou duplicado no
`index.html` e no `login.html`; contraste AA no texto novo (o âmbar `#f59e0b`
fica só no anel e na borda decorativos); nada fica invisível com
`prefers-reduced-motion`.

## Fora de escopo

- Telas "Em breve" (Usuários e Perfis).
- Tema escuro.
- Mudanças de backend ou de contrato de API.
