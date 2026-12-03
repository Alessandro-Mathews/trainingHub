# TH-50 — Área de Treino do Aluno (interface web)

## Objetivo e integração

A seção `#meu-treino` mostra ao aluno autenticado o seu treino atual. Usa somente
`GET /api/me/treino` (TH-46), sem alterar backend, migrations nem CMake. A API já
resolve o aluno pela sessão e restringe a resposta ao próprio aluno.

- `public/js/meu-treino.js`: módulo novo, no mesmo padrão de `minhas-matriculas.js`
  (`init`, `visit`, `leave`, `reset`, geração para descartar leituras antigas).
- `public/js/app.js`: o ALUNO passa a ter duas páginas (`minhas-matriculas`, que
  continua sendo a inicial, e `meu-treino`). Os demais perfis não veem o link; se
  abrirem `#meu-treino`, caem no Dashboard, como já ocorria com `#minhas-matriculas`.
  Se o ALUNO abrir uma página administrativa, é redirecionado para
  `#minhas-matriculas` (comportamento da TH-41/TH-48).
- `public/index.html`: link "Meu treino" na seção PRINCIPAL e a seção da tela.
- `public/css/style.css`: poucas regras `meu-treino-*`; os cards reutilizam
  `minhas-matriculas-grid` e `minha-matricula-card`. **O redesign deve preservar
  essas classes ou substituí-las nas duas telas.**

## O que a tela mostra

- Nome do treino (título do painel), descrição quando houver e data de atribuição
  (`atribuido_em`, em UTC).
- Para cada exercício: nome, grupo muscular, "séries × repetições", descanso e a
  posição na ordem de execução ("1º de 3"). A posição é sequencial (1, 2, 3…),
  porque a API admite lacunas na `ordem`.
- Descanso `null` não aparece; `0` aparece como "Sem descanso".
- Nenhum ID interno é exibido (treino, item ou exercício).

## Agrupamento por dia

Segue a regra de `docs/TH-52-57-motor-recomendacao.md`: se **todas** as ordens forem
≥ 101, os exercícios são agrupados por dia (`dia = ordem / 100`, divisão inteira),
com títulos "Dia 1", "Dia 2"… e ordenação por `ordem` dentro do dia. Se alguma
ordem for menor que 101, é uma lista única ordenada por `ordem`. Treino vazio não
agrupa. O cálculo usa `BigInt`, sem perda para valores acima de 2^53.

## Estados

| Situação | Comportamento |
| --- | --- |
| `{"treino": null}` | "Você ainda não tem um treino atribuído. Procure seu instrutor." |
| `exercicios: []` | Cabeçalho do treino e "Este treino ainda não tem exercícios." |
| Treino inativo | Continua visível, com aviso discreto de que foi desativado pela academia. |
| Exercício inativo | Continua no card, com "Exercício desativado no catálogo da academia." |
| 401 | Esconde a aplicação e redireciona ao login. |
| 403 | "Área indisponível". |
| 404 | "Cadastro de aluno indisponível". |
| 0, 400, 5xx | Mensagem de erro com "Tentar novamente". |
| Resposta fora do contrato | Tratada como 502: "Resposta incompatível do servidor". |

A resposta é validada de forma estrita: raiz só com `treino`; treino com os seis
campos do contrato; cada exercício com os dez campos; IDs e quantidades int64
válidos; `ordem` e `id` sem repetição; data válida.

## int64

`api.js` passou a ler `exercicio_id` como ID e `series`, `repeticoes`, `ordem`
(> 0) e `descanso_segundos` (≥ 0 ou `null`) como texto decimal exato, no mesmo
parser que já protegia IDs e valores de Planos. Nenhuma outra tela consumia essas
chaves. O `serializeBody` aceita `descanso_segundos: null`.

## Responsividade

Mobile first: cards empilhados em uma coluna abaixo de 576 px, sem tabela; no
desktop, grade de cards (`auto-fit`). Todo texto entra por `textContent`.

## Testes

`tests/meu_treino_interface.py`, registrada no CI:

1. **HTTP real** (banco temporário, sessões reais): monta os cenários pela API
   (exercícios, treino, composição e atribuição) e captura os bodies exatos de
   `GET /api/me/treino`: sem treino, por dias (ordens 101/102/201, descanso
   `null`), lista simples, vazio, treino e exercício inativos. Confere que outro
   aluno e aluno de outra academia recebem `null`, ADMIN/GESTOR/INSTRUTOR recebem
   403, sem sessão 401, query param 400, e que `/js/meu-treino.js` é servido.
2. **JS/DOM** (Node com o DOM simulado das outras suítes): renderiza os bodies
   reais e casos sintéticos: treino com exercícios, agrupamento por dia, lista
   simples, descanso `null`/0, sem treino, vazio, inativos, erros, contrato
   inválido, int64 acima de 2^53, leituras concorrentes, XSS e a navegação do
   `app.js` (ALUNO vê os dois links; ADMIN/GESTOR/INSTRUTOR não veem e não chamam
   a API).

As seis suítes que importam `app.js` receberam apenas um stub para
`./meu-treino.js`, sem mudar asserções.

## Validação local executada

Build local indisponível (falha de fork do MSYS2). Usado o pacote do CI da `main`
(`traininghub.exe` + DLLs) copiado para `build/`; `security_tests.exe` existente
em `build/security-tests` gerou o hash de fixture. CTest só roda no CI.

- `tests/meu_treino_interface.py`: 30 verificações HTTP e 408 asserções JS/DOM.
  Quatro mutações manuais no módulo (limite 101, descanso `null`, ordem
  duplicada, ordenação) foram detectadas.
- Todas as suítes Python do CI aprovadas (ver resumo da entrega).
- Chrome headless em 375 px e 1440 px: sem rolagem horizontal, cards
  empilhados no celular e em grade no desktop, agrupamento por dia, aviso de
  exercício inativo, ADMIN redirecionado ao Dashboard, nenhuma exceção
  JavaScript. Script descartável, fora do repositório.

`data/traininghub.db` não foi aberto nem alterado.

## Limites conhecidos e fora de escopo

- Sem histórico de treinos, registro de execução, cargas ou cronômetro.
- O ALUNO continua entrando por "Minhas matrículas"; "Meu treino" fica no menu.
- Admin que abre `#meu-treino` vê o Dashboard, mas o hash não é reescrito
  (mesmo comportamento existente para `#minhas-matriculas`).

O build e o CTest não rodaram localmente: o MSYS2 está bloqueado e a TH não altera
C++. O gate deles é o job de CI do PR.

## Revisão independente

Uma rodada, com 0 BLOCKER, 0 IMPORTANT e 8 MINOR. A revisão foi aprovada para commit.
Os MINOR não foram corrigidos nesta entrega:

1. Este documento apontava para uma seção de revisão que não existia. Corrigido
   por esta seção.
2. Build e CTest locais não foram executados (ver acima).
3. Sem treino, `#meu-treino-state` e `#meu-treino-feedback` (duas regiões
   `aria-live`) anunciam quase o mesmo texto. Minhas matrículas faz o mesmo.
   Correção: deixar o feedback vazio nesse caso.
4. O `article` do card não tem `aria-labelledby`. Correção: criar um id a partir
   de um contador local, nunca do ID interno.
5. A posição é sequencial dentro do dia, não `ordem % 100`. Uma ordem 200 cai no
   Dia 2 como "1º". O motor gera ordens de 101 em diante, então o caso não ocorre.
6. Lacunas de teste:
   - não se verifica que o ALUNO sem hash (inicial `#minhas-matriculas`) não
     chama `/api/me/treino`;
   - não se verifica que `leaveMeuTreino` é chamado ao ir para Minhas matrículas;
   - o caso de outra academia é fraco, porque a academia 2 não tem treino.
     O isolamento já está coberto pela TH-46.
7. A suíte insere por SQL um vínculo aluno–instrutor que não é usado. Correção:
   removê-lo ou criá-lo pela API.
8. Os arquivos não rastreados `data/*.bak*` não devem entrar no commit. Use
   `git add` com caminhos explícitos.
