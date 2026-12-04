# TH-67 — Ajustes de experiência pós-ensaio

## Objetivo e escopo

Ajustes de interface pedidos depois do ensaio da apresentação. A entrega é só de
frontend e dados de demonstração: sem mudança em `src/`, `include/` ou `migrations/`, e
sem rota nova no servidor. A exclusão de rascunho usa a rota da TH-68, que é entregue
em outra branch (ver item 1).

Arquivos:

- `public/js/recomendacoes.js`: exclusão de rascunho, modal de ajuste, autoria, motivo
  em destaque, aviso de dia incompleto e link de vídeo.
- `public/js/planos.js`: coluna "Alunos ativos".
- `public/js/meu-treino.js`: checklist do dia e link de vídeo.
- `public/js/exercicios.js`: link de vídeo.
- `public/js/api.js`: `execucaoUrl` e `videoLink`, compartilhados pelos três módulos.
- `public/index.html`: markup mínimo dos itens acima.
- `public/inicio.html`: página de apresentação (nova). `public/login.html`: link para ela.
- `public/css/style.css`: um bloco pequeno no fim do arquivo, marcado "TH-67". A
  repaginação da TH-66 pode absorvê-lo.
- `tools/dados-demo.json` e `docs/importacao-json.md`: catálogo de demonstração ampliado.

## 1. Recomendações: excluir rascunho e filtro inicial

- A listagem abre filtrada em **Rascunho**. Aprovadas e rejeitadas continuam no filtro
  "Status", e "Todos" mostra tudo.
- No detalhe de um RASCUNHO há o botão **"Excluir rascunho"**, separado de "Rejeitar".
  O primeiro clique explica a ação e troca o rótulo para "Confirmar exclusão". O segundo
  envia `DELETE /api/recomendacoes/{id}` (TH-68).

| Resposta | Comportamento |
| --- | --- |
| 204 | Volta à lista com "Rascunho excluído." |
| 409 | Recarrega o detalhe: a recomendação já foi decidida. |
| 405 | "Exclusão indisponível nesta versão do servidor." O rascunho continua aberto. |
| 404 | O detalhe é relido. Se o rascunho continua visível, a rota não existe no servidor: "Exclusão indisponível nesta versão do servidor.". Se não, a mensagem de recomendação indisponível. |
| 0 / 5xx | Recarrega o detalhe com o aviso de resultado incerto. |
| 401 | Login. |

O 404 é ambíguo: pode ser recurso oculto, conforme o contrato da TH-68, ou rota ausente.
Por isso a tela relê o detalhe antes de escolher a mensagem.

**A verificação contra o servidor real depende do merge da TH-68.** Nesta entrega:

- a resposta real do pacote `traininghub-bin-58`, que não tem a rota, foi verificada: o
  servidor responde 404, e a tela mostra "Exclusão indisponível nesta versão do servidor.";
- 204, 404, 405, 409 e 500 foram verificados com respostas simuladas, injetadas no
  fetch da suíte, como a TH-49 fez com a API simulada.

Depois do merge da TH-68, a chamada real passou para o fim do bloco e aceita os dois
servidores. Com a rota (build da `main`), o rascunho é excluído de verdade: a tela volta à
lista com "Rascunho excluído.", e o servidor responde 404 ao detalhe. Em seguida, a suíte
gera um rascunho equivalente, para os blocos seguintes verem os mesmos dados. Sem a rota
(pacote antigo), vale a mensagem "Exclusão indisponível nesta versão do servidor.".

## 2. Ajuste de item em modal

O ajuste de um exercício do rascunho abre um modal do Bootstrap local
(`#rec-item-modal`), em vez do formulário no fim da página. Os campos e as regras não
mudaram.

- O foco vai para "Exercício" ao abrir.
- "Cancelar", o X e Esc fecham o modal. O foco volta ao botão "Ajustar" do mesmo item.
- Durante o envio, o modal não fecha (`hide.bs.modal` é cancelado).
- Um 400 mantém o modal aberto com a mensagem.
- 404, 409 e erros incertos recarregam o detalhe e fecham o modal.

## 3. Autoria

O resumo mostra "Criada por … em …" e, depois da decisão, "Aprovada por …" ou
"Rejeitada por …", com a data. Os IDs vêm de `criado_por_usuario_id` e
`decidido_por_usuario_id` (TH-58), e o detalhe passa a exigir os dois campos.

- **ADMIN/GESTOR:** os nomes vêm de `GET /api/usuarios?academia_id={academia da sessão}`
  (TH-19; o query param é obrigatório). O próprio usuário aparece como "Nome (você)". Se a
  listagem falhar, aparece "Usuário não identificado", sem impedir o detalhe.
- **INSTRUTOR:** não tem acesso a usuários. Vê "Você" quando o ID é o dele e "Outro
  usuário" nos demais casos. A tela não chama `/api/usuarios` para esse perfil.

## 4. Motivo da rejeição em destaque

Em uma recomendação REJEITADA, o motivo aparece em uma caixa de alerta logo abaixo do
título, com o texto "Motivo da rejeição: …". Sem motivo, aparece "não informado.". O
item "Motivo da rejeição" saiu do resumo.

## 5. Dia incompleto

Quando um dia tem menos exercícios que `exercicios_por_dia`, aparece embaixo dele o
aviso: "Poucos exercícios cadastrados para os grupos deste dia."

Isso acontece por causa da regra do motor (`docs/TH-52-57-motor-recomendacao.md`):

- os grupos-alvo, sem os grupos com restrição ativa do aluno, são **divididos entre os
  dias**, e **cada grupo fica em um único dia**;
- cada dia recebe só exercícios **ativos** dos seus próprios grupos, distribuídos em
  rodízio, **sem repetir exercício** na recomendação;
- se os grupos de um dia têm menos exercícios ativos que o pedido, o motor não completa o
  dia com exercícios de outros grupos nem repete exercícios. O dia fica mais curto.

Exemplo: com 1 dia, 3 exercícios por dia e só "Peitoral", e 2 exercícios ativos de
Peitoral no catálogo, o dia fica com 2. A solução é cadastrar mais exercícios para esses
grupos, incluir outros grupos ou reduzir exercícios por dia.

O aviso também aparece depois que o instrutor remove itens e o dia fica abaixo do
pedido.

## 6. Planos: alunos ativos

A tabela de Planos ganhou a coluna **"Alunos ativos"**.

- O valor conta, por plano, os alunos distintos com matrícula `ATIVA` na listagem
  `GET /api/matriculas` (TH-37/38), que ADMIN e GESTOR já acessam. Matrículas INATIVA e
  CANCELADA não contam.
- A leitura só começa depois que a lista de planos chega e nunca bloqueia a tela.
  Enquanto ela não termina, a coluna mostra "Consultando...". Se falhar, mostra
  "Indisponível".

## 7. Dados de demonstração

`tools/dados-demo.json` passou de 16 para **33 exercícios**, três por grupo muscular, cada
um com nome, grupo e descrição de uma linha. Os 16 anteriores foram mantidos.

O "Treino ABC — 3 dias" ganhou "Supino inclinado com halteres" (106) e "Remada baixa na
polia" (205). O "Treino A — Iniciante" não mudou. Ele continua sem Ombros, por causa da
restrição de exemplo.

## 8. Meu treino: checklist do dia

- Cada exercício tem a caixa **"Feito"**. O bloco acima da lista mostra o progresso
  ("1 de 6 exercícios feitos hoje.") e o botão **"Concluir treino do dia"**.
- O botão alterna para "Reabrir treino do dia". Com o treino do dia concluído, as caixas
  ficam travadas.
- **O progresso fica em `localStorage`, na chave
  `traininghub:meu-treino:{userId}:{treinoId}:{AAAA-MM-DD}`** (data local do aparelho), e
  aparece a nota "Progresso salvo neste dispositivo.".
- Em um novo dia, a chave é outra e o checklist começa vazio. Ao abrir a tela, as chaves
  de dias anteriores do mesmo usuário são apagadas. Com a página aberta depois da
  meia-noite, a próxima ação já usa o novo dia.
- Se o armazenamento estiver indisponível, bloqueado, cheio ou corrompido, o estado fica
  só na memória, com a nota "o progresso vale só enquanto esta página estiver aberta".
  Nada é enviado ao servidor.
- O checklist e o cronômetro de descanso (TH-65) são independentes. Sair da área fecha os
  dois.

## 9. Vídeos de execução

Cada exercício em Meu treino, Exercícios (inclusive para INSTRUTOR) e nos cards de
Recomendações tem o link **"Ver execução"**.

- O link abre em nova aba a busca do YouTube por `"<nome do exercício> execução"`, com
  `target="_blank"` e `rel="noopener noreferrer"`. O nome vai codificado com
  `encodeURIComponent`.
- A página não faz nenhuma requisição ao YouTube; só o clique do usuário abre a busca.

## 10. Página de apresentação

`public/inicio.html` é estática, sem JavaScript, e segue a identidade da TH-21 (cores,
logo e slogan). Ela apresenta:

- o problema;
- os recursos;
- o motor de recomendação;
- os perfis.

Os botões "Entrar" levam a `/`. O login ganhou o link "Conheça o TrainingHub". O que `/`
serve não mudou.

## Testes

Validação feita com o pacote `traininghub-bin-58`, porque o build local está bloqueado.
O servidor e o banco foram temporários, em porta livre.

- `recomendacoes_interface.py` (API real e falhas injetadas):
  - filtro inicial Rascunho;
  - modal: abre, foca, cancela, fecha pelo X, 400 mantém aberto, 409 fecha;
  - autoria para INSTRUTOR ("Você", "Outro usuário", sem chamar `/api/usuarios`) e para
    ADMIN (nomes, "(você)", `academia_id` na query);
  - motivo no alerta;
  - dia incompleto real (Peitoral com 3 por dia);
  - links de vídeo;
  - exclusão: rota ausente no bin-58, mais 204, 404 (visível e oculto), 405, 409 e 500
    simulados.
- `planos_interface.py`: contagem por plano e por aluno distinto; leitura das matrículas
  depois da lista; "Consultando..." e "Indisponível".
- `meu_treino_interface.py`:
  - checklist: chave, persistência, restauração, conclusão e reabertura, troca de dia,
    limpeza de dias antigos e armazenamento ausente, com erro ou corrompido;
  - convivência com o cronômetro;
  - links.
- `exercicios_interface.py`: links para ADMIN e INSTRUTOR.
- `interface_web.py`: link do login e conteúdo de `inicio.html`.
- `authorization_integration.py`: `/inicio.html` é servido sem sessão.

Resultado: as 31 suítes Python do CI passaram. As suítes alteradas fecharam com:

| Suíte | Asserções JS |
| --- | --- |
| `recomendacoes_interface.py` | 248 |
| `planos_interface.py` | 614, mais 62 verificações HTTP |
| `meu_treino_interface.py` | 625, mais 30 verificações HTTP |
| `exercicios_interface.py` | 157 |

Duas diferenças em relação ao CI:

- localmente foi preciso `PYTHONUTF8=1`, que o CI já define;
- em `auth_integration.py`, o executável C++ `security_tests` não rodou, porque não há
  build local. A parte HTTP rodou inteira.

A verificação visual usou Chrome headless em 375 × 812 e 1366 × 860, com os dados de
`tools/dados-demo.json` importados pela ferramenta da TH-64. Foram conferidos:

- página de apresentação e link no login;
- Planos com 1 aluno ativo;
- lista aberta em Rascunho;
- dia incompleto;
- modal com foco, e Esc devolvendo o foco a "Ajustar";
- exclusão indisponível;
- motivo em destaque e autoria para ADMIN e INSTRUTOR;
- checklist persistido e restaurado, junto com o cronômetro.

Não houve rolagem horizontal nem erro de console. Um erro de console encontrado nessa
passada foi corrigido: `NodeList` não tem `.find`, e o dublê dos testes usa arrays.

## Limites conhecidos

A revisão independente apontou dois itens MINOR, mantidos sem correção nesta entrega:

- O `hidden.bs.modal` dispara depois da animação. Se um recarregamento rápido fechar o
  modal, o foco pode sair do título e ir para a mensagem de retorno.
- O aviso de dia incompleto também aparece quando o próprio instrutor remove itens e o
  dia fica abaixo do pedido. Esse comportamento foi mantido de propósito (item 5).

## Trabalhos futuros

- Ranking de alunos com mimos mensais.
- Eventos e alertas da academia, inclusive feriados e horários especiais.
- Auto-cadastro com e-mail de confirmação, recuperação e troca de senha.
- Pagamentos e renovação de matrículas.
- Estatísticas de frequência e registro do treino concluído no servidor (hoje o checklist
  fica só no aparelho).
- Vídeos próprios por exercício, gravados pela academia, no lugar da busca no YouTube.
