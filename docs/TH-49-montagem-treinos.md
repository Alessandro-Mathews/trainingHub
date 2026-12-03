# TH-49 — Interface de montagem de Treinos

## Objetivo e integração

A seção `#treinos` permite listar, criar e editar treinos e montar a sua
composição com os exercícios cadastrados. A tela usa as APIs da TH-44 (treinos),
da TH-45 (`/api/treinos/{id}/exercicios`) e da TH-43 (catálogo de exercícios), sem
alterar backend, migrations nem CMake.

- `public/js/treinos.js`: módulo novo, no estilo de `exercicios.js` (TH-48).
  Reaproveita `groupExercicios` de `meu-treino.js` (TH-50) e `GRUPOS` de
  `exercicios.js`.
- `public/js/app.js`: `treinos` entra em `administrativePages`. Por isso
  ADMIN, GESTOR e INSTRUTOR veem "Treinos" no menu, e o ALUNO é redirecionado para
  `#minhas-matriculas`.
- `public/index.html`: link "Treinos" depois de Exercícios e a seção da tela.
- `public/css/style.css`: duas regras. A lista usa `planos-table` (linhas
  empilhadas abaixo de 576 px) e os itens usam `minhas-matriculas-grid` e
  `minha-matricula-card`. **O redesign deve preservar essas classes.**
- `public/js/api.js`: `treino_id`, `responsavel_instrutor_id` e `instrutorId`
  passam a ser lidos como int64 exato (`responsavel_instrutor_id` e `instrutorId`
  aceitam `null`). `serializeBody` aceita `responsavel_instrutor_id: null`.
  `requestJson` devolve `null` para 204, e há um novo `deleteJson`.

## Fluxo

| Ação | Requisição |
| --- | --- |
| Listar (busca por nome e filtro de status no navegador) | GET `/api/treinos` |
| Criar treino | POST `/api/treinos` com `nome` e `descricao` |
| Editar treino | PUT `/api/treinos/{id}` com `nome`, `descricao` e o `responsavel_instrutor_id` atual (o PUT é completo e uma omissão removeria o responsável) |
| Ativar/desativar (caixa "Treino ativo" na edição) | PUT `/api/treinos/{id}/status` |
| Abrir a composição | GET `/api/treinos/{id}/exercicios` e GET `/api/exercicios` |
| Adicionar exercício | POST `.../exercicios` |
| Editar séries, repetições, descanso, ordem ou exercício | PUT `.../exercicios/{itemId}` (completo; descanso vazio vira `null`) |
| Subir/descer | três PUTs (ver abaixo) |
| Remover (pede confirmação no próprio botão) | DELETE `.../exercicios/{itemId}` (204) |

Cada operação é salva na hora; "Salvar treino" grava nome, descrição e status.
Depois de criar um treino, a tela abre a composição dele.

**Seleção de exercício:** busca por nome (sem acento e sem diferenciar maiúsculas)
e filtro por grupo muscular. Só aparecem exercícios ativos que ainda não estão no
treino. Ao editar um item, o exercício atual continua na lista, mesmo inativo.

**Ordem:** a tela sugere `maior ordem + 1` e aceita qualquer inteiro > 0. Subir e
descer trocam a ordem com o vizinho. Como `UNIQUE(treino_id, ordem)` impede a
troca direta, a tela faz três PUTs: o item vai para uma ordem livre temporária
(`maior + 1`), o vizinho recebe a ordem do item, e o item recebe a ordem do
vizinho. Se a API recusar um passo (400/403/404/409), a tela desfaz em ordem
reversa os PUTs já aplicados: devolve o vizinho e depois o item às ordens
originais. Em seguida recarrega a composição e avisa que a ordem anterior foi
restaurada. Se o próprio desfazer falhar, a mensagem avisa que a ordem pode ter
ficado alterada. Se a resposta não for confirmada (rede/5xx), a tela não desfaz
nem reenvia: recarrega e mostra o aviso de incerteza.

**Convenção do motor:** se todas as ordens forem ≥ 101, a composição aparece
agrupada por dia (`dia = ordem / 100`). Subir e descer só trocam itens do mesmo
dia, então os valores 1xx e 2xx são preservados.

## Perfis e ownership

| Perfil | Lista | Criar | Editar treino e composição |
| --- | --- | --- | --- |
| ADMIN e GESTOR | Todos | Sim | Todos |
| INSTRUTOR | Todos | Sim (o servidor o define como responsável) | Só os próprios |
| ALUNO | Não: sem link, redirecionado | Não | Não |

O frontend não tem como saber o `Instrutor.id` do INSTRUTOR logado:
`/api/auth/me` não o informa, e `GET /api/instrutores` dá 403 a esse perfil.
A solução é progressiva:

- Se `/api/auth/me` trouxer `instrutorId`, a tela mostra ações só nos treinos
  com `responsavel_instrutor_id` igual a ele. Com `instrutorId: null`, não mostra
  ações em nenhum treino. Treinos alheios mostram "Ver exercícios", em modo
  somente leitura.
- Sem o campo (backend atual), a tela mostra as ações em todos os treinos.
  403/404 numa escrita do INSTRUTOR vira "Você só pode alterar treinos sob sua
  responsabilidade.", e a tela continua funcionando. A segurança é do backend.

**O campo `instrutorId` no `/api/auth/me` será adicionado na TH-58.**

## Erros

| Status | Treino | Composição |
| --- | --- | --- |
| 400 | "Confira o nome do treino." | "Confira séries, repetições, descanso e ordem. Exercícios inativos não podem ser adicionados." |
| 403/404 (INSTRUTOR) | Mensagem de responsabilidade, com o formulário aberto | Mensagem de responsabilidade |
| 404 (demais) | "Treino não disponível. Atualize a listagem." | "Treino, item ou exercício não disponível. Atualize a composição." |
| 409 | Conflito, com o formulário aberto | "Conflito: este exercício já está no treino ou a ordem já está ocupada." |
| 401 | Redireciona ao login | Redireciona ao login |
| 0, 5xx | Aviso de que a operação pode ter sido concluída, sem reenvio, e recarga | Igual |

Os valores numéricos são validados antes do envio: séries, repetições e ordem
> 0, descanso ≥ 0 ou vazio. Todo texto entra por `textContent`.

## Testes

`tests/treinos_interface.py`, registrada no CI:

1. **JS/DOM:** o módulo real roda em Node com o DOM simulado e uma API em memória
   que aplica as regras da TH-44/45 (UNIQUE de ordem e de exercício, inativo,
   ownership, 204). A suíte cobre:
   - lista, busca e filtro;
   - criar, selecionar, adicionar, editar e validar localmente;
   - 409 e 400 exibidos;
   - reordenar em lista simples e por dia, inclusive com falha no meio;
   - remover com confirmação e editar treino e status;
   - INSTRUTOR com `instrutorId` (próprio, alheio, `null`) e sem `instrutorId`;
   - ALUNO, erros de leitura, 401, escrita incerta e XSS;
   - navegação do `app.js` para os quatro perfis.
2. **HTTP real** (banco temporário): os bodies gerados pela tela são enviados ao
   servidor e aceitos. A suíte reproduz a troca de ordem e confere 409, DELETE
   204, INSTRUTOR com 404 em treino alheio e ALUNO com 403.

As oito suítes que importam `app.js` receberam só um stub para `./treinos.js`.

## Validação local executada

Branch `feature/TH-49-montagem-treinos`, criada a partir da
`feature/TH-50-area-treino-aluno`. O build local estava bloqueado; foi usado o
pacote do CI (`C:\Projetos\traininghub-bin`) copiado para `build/`. O CTest só
roda no CI.

- `tests/treinos_interface.py`: 151 asserções JS/DOM e 22 verificações HTTP.
  Seis mutações manuais no módulo foram detectadas: responsável omitido no PUT,
  troca entre dias, fallback de ownership, mensagem de responsabilidade, filtro
  de ativos e confirmação de remoção.
- Chrome headless em 375 px e 1440 px: sem rolagem horizontal; lista e cards
  empilhados no celular; grade no desktop; dias agrupados; botões de subir e
  descer desabilitados nas bordas do dia; nenhuma exceção JavaScript.

`data/traininghub.db` não foi aberto nem alterado.

## Limites e fora de escopo

- O INSTRUTOR ainda vê no menu itens que dão 403 (Academias, Alunos,
  Instrutores, Planos, Matrículas). Esta TH só garante Treinos e Exercícios para
  ele.
- O nome do responsável não é exibido, porque o INSTRUTOR não lê
  `/api/instrutores`. ADMIN e GESTOR não trocam o responsável por esta tela.
- Sem arrastar e soltar, sem duplicar treino, sem DELETE de treino (regra do
  projeto) e sem atribuição ao aluno (TH-46/58).

## Revisão independente

Uma rodada, restrita a BLOCKER/IMPORTANT. Resultado: 0 BLOCKER e 1 IMPORTANT.

- **Falha parcial na troca de ordem** (`move` em `public/js/treinos.js`): não
  havia como desfazer. Quando um PUT intermediário era recusado, o item ficava na
  ordem temporária, possivelmente em outro dia da convenção do motor. **Corrigido:**
  agora há o desfazer em ordem reversa descrito em "Fluxo". A suíte cobre a recusa
  no 2º PUT, a recusa no 3º PUT e a falha do próprio desfazer.

A revisão não apontou regressões no `api.js` (novas chaves, 204, `null` no body)
nem no `app.js`.
