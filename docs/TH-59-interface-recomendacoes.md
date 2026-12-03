# TH-59 — Interface de Recomendações

## Objetivo e integração

A seção `#recomendacoes` permite ao Instrutor (e a ADMIN e GESTOR) gerar,
revisar, ajustar, aprovar e rejeitar as recomendações de treino da TH-58. Não
há mudança de backend, migrations nem CMake.

- `public/js/recomendacoes.js`: módulo novo, no estilo de `treinos.js` (TH-49).
- `public/js/app.js`: `recomendacoes` entra em `administrativePages`. ADMIN,
  GESTOR e INSTRUTOR veem "Recomendações" no menu; o ALUNO é redirecionado.
- `public/index.html`: link no menu e a seção.
- `public/css/style.css`: regras `#recomendacoes`/`recomendacao-*`. A lista
  reaproveita `planos-table` e os exercícios reaproveitam `meu-treino-day`,
  `minhas-matriculas-grid` e `minha-matricula-card`.
- `public/js/api.js`:
  - `criado_por_usuario_id` e `decidido_por_usuario_id` são lidos como int64 exato;
  - `treino_id` e `decidido_por_usuario_id` aceitam `null` (rascunho);
  - `serializeBody` aceita `grupos_alvo` como array de textos.

## Tela

| Parte | Requisição |
| --- | --- |
| Lista (filtro de status no navegador; mais novas primeiro) | GET `/api/recomendacoes` |
| Alunos do formulário: INSTRUTOR | GET `/api/me/alunos` (inelegíveis aparecem desabilitados) |
| Alunos do formulário: ADMIN/GESTOR | GET `/api/alunos` + GET `/api/usuarios?academia_id=` (elegível = conta ativa) |
| Grupos restritos do aluno escolhido | GET `/api/alunos/{id}/restricoes` (só o grupo; categoria e descrição nunca aparecem) |
| Gerar rascunho | POST `/api/alunos/{id}/recomendacoes` com `dias_por_semana`, `exercicios_por_dia` e `grupos_alvo` (omitido se nenhum grupo for marcado) |
| Detalhe | GET `/api/recomendacoes/{id}`; em RASCUNHO, também GET `/api/exercicios` e as restrições |
| Ajustar item (séries, repetições, descanso, exercício, dia) | PUT `/api/recomendacoes/{id}/itens/{itemId}` |
| Subir/descer no dia | três PUTs |
| Remover item (confirmação no botão) | DELETE `/api/recomendacoes/{id}/itens/{itemId}` (204) |
| Aprovar (nome opcional, confirmação) | POST `.../aprovar` com `{}` ou `{"nome": ...}` |
| Rejeitar (motivo opcional, confirmação) | POST `.../rejeitar` com `{}` ou `{"motivo": ...}` |

- **Geração.** Com 201, a tela abre o rascunho. Com 200 sem resultado, mostra:
  - o `motivo` (`SEM_EXERCICIOS_COMPATIVEIS` ou `GRUPOS_INSUFICIENTES`);
  - os `grupos_restritos`;
  - o `aviso` do motor.

  Nesse caso nada é salvo, e a tela diz isso.
- **Detalhe.** Mostra:
  - o aluno, a pontuação (da geração), as combinações avaliadas e os parâmetros;
  - o `aviso` e os grupos com restrição ativa;
  - a distribuição por dia, inclusive dias vazios, com séries × repetições,
    descanso e grupo.

  Um item com exercício inativo ou de grupo restrito recebe um aviso.
- **Ajustes.** Só em RASCUNHO:
  - Trocar o exercício: a lista oferece só exercícios ativos, sem uso em outro
    item e fora dos grupos restritos.
  - Mudar o dia: a ordem passa a ser `dia × 100 + próxima posição livre`.
  - Subir e descer: troca com o vizinho do mesmo dia em três PUTs, por uma
    posição livre do dia, porque a API não faz swap.

  Uma recusa no meio é desfeita em ordem reversa, como na TH-49.
- **Aprovada.** Mostra o treino gerado (`treino_id`), atribuído ao aluno.
- **Rejeitada.** Mostra o motivo, ou "Não informado".
- **Fora de RASCUNHO.** Nenhum botão de ação aparece.

## Erros

| Situação | Mensagem |
| --- | --- |
| 400 na geração | Parâmetros fora do intervalo ou aluno inelegível |
| 404 na geração | Aluno inexistente ou sem vínculo |
| 400 no ajuste | Exercício inativo ou de grupo restrito, ou dia inválido. O formulário continua aberto. |
| 409 no ajuste | Decidida, ou exercício/posição em outro item. A tela recarrega. |
| 400 na aprovação | Aluno inelegível, sem itens, exercício inativo ou **restrição nova**. A tela recarrega e marca os itens afetados. |
| 409 na decisão | "Já foi aprovada ou rejeitada, possivelmente por outra pessoa". A tela recarrega e mostra o estado real. |
| 404 | Recomendação inexistente ou aluno sem vínculo atual |
| 401 | Redireciona ao login |
| 0 e 5xx | Aviso de que a operação pode ter sido concluída. Não reenvia e recarrega. |

Antes de enviar, a tela valida:

- dias de 1 a 6;
- exercícios por dia de 1 a 10;
- séries e repetições > 0;
- descanso ≥ 0 ou vazio;
- nome em branco;
- motivo em branco ou com mais de 1000 caracteres.

Todo texto entra por `textContent`.

## Divergência registrada

A TH-59 pedia "pontuação e critérios" no detalhe. A TH-58 grava só a
`pontuacao` total: `criterios` existe apenas na prévia da TH-57 e não está na
recomendação salva. A tela mostra a pontuação e informa que os critérios não
estão disponíveis. Para exibi-los, o backend precisaria persisti-los (fora do
escopo).

## Testes

`tests/recomendacoes_interface.py`, registrada no CI. O módulo real roda em Node
com o DOM simulado, mas o `fetch` vai para o **servidor real**:

- `build/traininghub.exe`;
- SQLite temporário com as migrations 001–014;
- `connection_number: 1`;
- sessões reais de ADMIN, GESTOR, dois instrutores e ALUNO.

A suíte cobre:

- formulário por perfil, inelegível desabilitado, privacidade da restrição;
- validação local;
- 200 sem resultado (os dois motivos), sem gravação;
- geração com IDs acima de 2^53 (o `sqlite_sequence` é semeado);
- distribuição por dia;
- ajuste de prescrição, troca de exercício e opções filtradas;
- 400 reais (grupo restrito, exercício inativo) e 409 real (exercício repetido);
- mudança de dia, reordenação em três PUTs, remoção com 204;
- aprovação com nome, conferida em `GET /api/alunos/{id}/treino`;
- decisão tomada por outro usuário (409 real);
- restrição criada depois do rascunho bloqueando a aprovação (400 real);
- rejeição com motivo, filtro de status;
- XSS;
- outro instrutor (lista vazia, 404 no detalhe);
- ADMIN pela listagem de alunos, com aprovação sem nome;
- ALUNO sem requisições (403 na API);
- navegação do `app.js` com `/me` real.

Só são **simulados**, por não serem reproduzíveis sob demanda:

- falha de rede;
- 5xx;
- resposta malformada;
- 401.

No fim, a suíte confere no banco temporário:

- os status;
- o treino atribuído;
- que só aprovações criaram treinos;
- `foreign_key_check`.

As nove suítes que importam `app.js` receberam só um stub de `./recomendacoes.js`.

## Validação local

Branch `feature/TH-59-interface-recomendacoes`, atualizada com `origin/main`
(TH-49 e TH-58) por fast-forward. O build local está bloqueado; foi usado o
pacote do CI com a TH-58 copiado para `build/`. O CTest só roda no CI.

- `tests/recomendacoes_interface.py`: 182 asserções contra o servidor real.
- As 29 suítes Python do CI passaram, incluindo as da TH-58 e `interface_web.py`
  com `instrutorId` no `/me`.
- Chrome headless em 375 px e 1440 px, com servidor e banco temporários.
  Telas conferidas: lista, rascunho, ajuste, rejeitada e formulário.
  - Sem rolagem horizontal e sem exceções JavaScript.
  - No celular, cards empilhados; no desktop, grade por dia.
  - Botões de subir e descer desabilitados nas bordas do dia.

`data/traininghub.db` não foi aberto nem alterado.

## Revisão independente

Uma rodada, restrita a BLOCKER/IMPORTANT: 0 BLOCKER e 0 IMPORTANT. A revisão
conferiu contra o código C++ o contrato, o int64, a regressão no `api.js`, os
estados do módulo, o desfazer da reordenação, XSS, a privacidade das restrições
e as asserções da suíte. O risco residual apontado (espera curta entre
requisições na suíte, possível intermitência em CI lento) foi reduzido com uma
espera mais longa.

## Limites e fora de escopo

- Os critérios da pontuação não são exibidos (ver Divergência).
- Não há rota para acrescentar item ao rascunho (TH-58), então a tela só troca,
  move ou remove itens.
- O INSTRUTOR ainda vê no menu itens que dão 403 (herdado da TH-49).
- Fora de escopo: recalcular a pontuação, histórico, expiração de rascunhos e
  edição do treino aprovado (feita em Treinos, TH-49).
