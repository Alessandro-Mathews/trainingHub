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
| `public/login.html` | Painel da marca + cartão do formulário. O formulário, seus IDs e atributos não mudaram. |
| `public/js/dashboard.js` | Novo. Saudação, contadores e atalhos do Dashboard. Só lê rotas já existentes e escreve com `textContent`. |
| `public/js/app.js` | Menu por perfil (ver abaixo). `loadAcademias()` só para ADMIN. |
| `public/js/recomendacoes.js`, `matriculas.js`, `minhas-matriculas.js` | Uma linha cada: `setAttribute('data-status', ...)` no badge, só para a cor por situação. |
| `tests/interface_web.mjs` | Asserção do GESTOR sobre Academias ajustada (ver "Testes"). |
| `tests/minhas_matriculas_interface.py` | Asserção de navegação do INSTRUTOR ajustada (ver "Testes"). |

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
- Os itens "Em breve" (Usuários, Perfis) ficam ocultos para INSTRUTOR e ALUNO.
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

- Os atalhos têm `data-roles`; o INSTRUTOR vê Recomendações, Treinos e
  Exercícios. ADMIN e GESTOR também veem Alunos, Matrículas e Planos.
- Se um contador falhar, ele mostra "—" e "Indisponível no momento".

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
  fixo sob a topbar. Planos, Matrículas e Recomendações viram cartões abaixo de
  576 px. As demais tabelas rolam dentro do painel.
- **Badges de situação:** cor por `data-status` (Ativa/Aprovada verde, Rascunho
  âmbar, Rejeitada/Cancelada vermelho, Inativa neutro). Sempre com texto e
  marcador; a cor nunca é a única informação.
- **Estados vazios e de erro:** ícone e texto.
- **Formulários e modais:** controles de 44 px, anel de foco verde, botões e
  mensagens padronizados.
- **Treino (aluno e recomendação):** cartão por exercício, grupo muscular em
  destaque, "séries × repetições" grande e dias separados.

## Acessibilidade

- Textos em contraste AA (os valores estão comentados nos tokens).
- Foco visível em todos os controles (`--th-ring` / `outline`).
- `prefers-reduced-motion` desliga transições e animações.
- `forced-colors` mantém bordas e marcadores.

## Telas

| Tela | Print |
| --- | --- |
| Login (1440 px) | ![Login](img/th66-login-1440.png) |
| Login (375 px) | ![Login celular](img/th66-login-375.png) |
| Dashboard do ADMIN | ![Dashboard ADMIN](img/th66-dashboard-admin-1440.png) |
| Dashboard do INSTRUTOR (375 px) | ![Dashboard INSTRUTOR](img/th66-dashboard-instrutor-375.png) |
| Menu do INSTRUTOR (375 px) | ![Menu INSTRUTOR](img/th66-menu-instrutor-375.png) |
| Matrículas | ![Matrículas](img/th66-matriculas-1440.png) |
| Planos (375 px, cartões) | ![Planos celular](img/th66-planos-375.png) |
| Revisão de recomendação | ![Recomendação](img/th66-recomendacao-rascunho-1440.png) |
| Meu treino (375 px) | ![Meu treino](img/th66-meu-treino-375.png) |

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

## Validação local

O build local está bloqueado; a validação usou o pacote
`C:\Projetos\traininghub-bin-58`, copiado para `build/`.

- 29 suítes Python do CI: todas passam.
- Checagem visual em Chrome headless com servidor e banco temporários:
  - 35 capturas, de todas as telas e perfis, a 375 e a 1440 px;
  - sem rolagem horizontal da página;
  - sem erro de JavaScript;
  - sem resposta HTTP de erro, exceto o `/api/auth/me` da tela de login.
- O banco `data/traininghub.db` não foi usado.

## Revisão independente

Feita por um agente que não participou da implementação, sobre o diff completo.
Resultado: **BLOCKER 0, IMPORTANT 0**.

Pontos conferidos:

- `rolePages` contra a matriz real do `AuthorizationService`.
- Cada GET do `dashboard.js` por perfil: nenhum gera 403, e o ALUNO não faz
  nenhum.
- Nenhum `innerHTML` no código novo.
- IDs int64 seguem como texto até a URL.
- Nenhum ID ou `data-*` do `index.html` foi removido ou duplicado (comparado com
  o `HEAD`).
- Nenhum recurso externo é carregado.
- Cabeçalho fixo das tabelas a partir de 1200 px sem rolagem horizontal da
  página.
- `prefers-reduced-motion`, foco visível e contraste AA.

## Fora de escopo

- Telas "Em breve" (Usuários e Perfis).
- Tema escuro.
- Mudanças de backend ou de contrato de API.
