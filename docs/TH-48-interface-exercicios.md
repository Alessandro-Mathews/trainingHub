# TH-48 — Interface do catálogo de Exercícios

## Objetivo e integração

A seção `#exercicios` permite listar, buscar, filtrar, cadastrar, editar e
ativar/desativar os exercícios da academia autenticada. Usa a API da TH-43 sem
alterá-la. Não altera backend, migrations, CMake, `api.js` nem CSS.

`app.js` registra a página em `administrativePages`, inicia o módulo após
`/api/auth/me` e chama `visitExercicios`/`leaveExercicios` na navegação. Sair da
seção invalida leituras em andamento. O item "Exercícios" fica em ADMINISTRAÇÃO,
depois de Matrículas.

| Operação | Endpoint |
| --- | --- |
| Listar | GET `/api/exercicios` |
| Consultar antes de editar ou mudar status | GET `/api/exercicios/{id}` |
| Cadastrar | POST `/api/exercicios` com `nome`, `descricao` e `grupo_muscular` |
| Editar | PUT `/api/exercicios/{id}` com o mesmo objeto |
| Status | PUT `/api/exercicios/{id}/status` com somente `ativo` |

## Perfis

| Perfil | Menu e lista | Cadastro, edição e status |
| --- | --- | --- |
| ADMIN e GESTOR | Sim | Sim |
| INSTRUTOR | Sim, com filtros e inativos | Não: sem botão, sem coluna Ações e funções bloqueadas |
| ALUNO | Não: sem link e redirecionado para `#minhas-matriculas` | Não |

Só os perfis `ADMIN` e `GESTOR` mostram ações de gestão. Isso é apresentação: a
API continua sendo a autoridade e responde 403 a escritas de outros perfis.

## Busca e filtros

A API não aceita parâmetros de consulta e já devolve o catálogo completo, com
ativos e inativos. Por isso, busca e filtros rodam no navegador, sem novas
requisições:

- busca por nome, ignorando maiúsculas, acentos e espaços nas pontas;
- grupo muscular, com os onze valores canônicos;
- status: Todos, Ativos ou Inativos (padrão: Todos).

Os filtros são combinados e continuam aplicados depois de salvar. O contador
mostra "X de Y exercícios" quando há filtro. Sem resultados, a tela oferece
"Limpar filtros". Se um item salvo ficar fora do filtro, a mensagem de sucesso
avisa. Catálogos muito grandes exigiriam paginação e busca na API.

## Formulário e status

- Nome e grupo muscular são obrigatórios. Nome só com espaços é rejeitado antes
  do envio, sem alterar o texto digitado.
- No cadastro, descrição vazia é enviada como `null`.
- O PUT é completo. Na edição, a descrição não alterada é reenviada exatamente
  como veio da API; se o usuário a apagar, é enviada como `null`.
- O status exige confirmação. A desativação explica que o exercício não pode
  entrar em novos treinos, mas continua nos que já o usam (regra da TH-45).
- Editar um exercício inativo não o reativa.

## Erros e escritas sem confirmação

| Status | Comportamento |
| --- | --- |
| 400 | "Confira o nome e o grupo muscular." O formulário continua aberto. |
| 401 | Esconde a aplicação e redireciona ao login. |
| 403 | Na leitura, "Sem permissão para consultar exercícios."; na escrita, bloqueia ações até atualizar. |
| 404 | "Exercício não disponível. Feche o diálogo e atualize a listagem." |
| 409 | Mensagem de conflito, com o formulário aberto. A API usa 409 para nome duplicado e para vínculo indisponível; a tela não distingue os dois. |
| 0, 5xx ou resposta inválida na leitura | Estado de erro com "Tentar novamente". |

Uma escrita sem resposta confirmada (rede, timeout, 5xx ou resposta inválida)
nunca é reenviada. O modal fecha, a tela avisa que a operação pode ter sido
concluída e recarrega a lista. Repetir um cadastro dá 409, e repetir os mesmos
dados ou status não cria outro registro. Uma escrita atrasada ainda pode
terminar depois da recarga. Não há controle de versão: em edições simultâneas,
vale a última.

## int64, segurança e acessibilidade

`id` e `academia_id` já são lidos como texto exato por `api.js`. O `id` vai para
a URL sem passar por `Number`. A resposta é validada (sete campos, grupo
canônico e academia da sessão). Todo texto entra no DOM por `textContent`.
Os estados usam `aria-busy` e `aria-live`, e os modais devolvem o foco ao
acionador.

## Responsividade

A tabela reutiliza as classes de Planos (`planos-table`, `planos-mobile-label`,
`planos-description` e `planos-description-toggle`). Abaixo de 576 px, as
linhas ficam empilhadas com rótulos, sem rolagem horizontal. **O redesign deve
preservar essas classes ou substituí-las nas duas telas.** Os filtros usam a
grade do Bootstrap e ocupam a largura total no celular.

## Testes

`tests/exercicios_interface.py` executa o módulo real com Node e um DOM
simulado. Cobre listagem, catálogo vazio, erros de leitura, cadastro, edição,
status, busca e filtros, 409, escrita sem confirmação e a visão de cada perfil
pelo `app.js`. Em seguida, envia os bodies gerados pela tela a um servidor real
com banco temporário e confere leitura do INSTRUTOR, escrita negada a ele e
leitura negada ao ALUNO. Está registrada no CI.

Seis suítes de interface que importam `app.js` receberam apenas um stub para
`./exercicios.js`, sem mudar asserções.

## Validação local executada

Na branch `feature/TH-48-interface-catalogo-exercicios`, sobre `0d73400`, em
cópia externa, com banco temporário:

- build Release de aplicação e testes, sem warnings; CTest 8/8;
- 24 suítes Python do CI aprovadas; TH-48 com 151 asserções JS/DOM e 9
  verificações HTTP;
- Chrome headless em 1440 px e 375 px, com ADMIN, INSTRUTOR e ALUNO: sem
  rolagem horizontal, linhas empilhadas e filtros em largura total no celular,
  modal dentro da tela, foco inicial, ausência de ações para o INSTRUTOR,
  redirecionamento do ALUNO e nenhuma exceção JavaScript.

O script do Chrome foi descartável e não faz parte do repositório.
`data/traininghub.db` não foi aberto nem alterado.

## Limites conhecidos

- O banco de desenvolvimento local precisa das migrations até a 009 para a tela
  funcionar; sem a tabela `exercicio`, a listagem mostra erro do servidor.
- Em desktop, a área da tabela mostra uma barra de rolagem vertical interna. O
  mesmo acontece em Planos; vem do CSS compartilhado e fica para o redesign.
- Fora de escopo: alterações de API, exclusão, paginação, ordenação por coluna
  e correção do menu para os demais perfis.

## Revisão independente

Uma rodada, com 0 BLOCKER, 0 IMPORTANT e 3 MINOR. Os MINOR não foram corrigidos
nesta entrega:

1. **Mensagens contraditórias.** Depois de uma escrita confirmada, uma escrita
   seguinte sem confirmação mostra o aviso de incerteza, mas a mensagem de
   sucesso anterior continua visível. Correção: limpar `exercicios-feedback`
   antes de mostrar o aviso (`public/js/exercicios.js`, ramo de escrita sem
   confirmação em `submit`).
2. **Foco do aviso de incerteza.** O aviso recebe o foco, mas o evento
   `hidden.bs.modal` chega depois e o move para o acionador ou para "Atualizar".
   Se esse botão estiver desabilitado pela recarga, o foco vai para o `body`.
   Planos tem o mesmo comportamento. Correção: marcar o foco pendente e
   aplicá-lo no `hidden.bs.modal`.
3. **Aviso de incerteza permanente.** Ele só some após uma escrita confirmada ou
   em uma nova sessão. "Atualizar" e voltar à página não o limpam. É coerente
   com o texto do aviso, mas pode ser substituído por um botão de dispensar.

Observação para o redesign: `exercicio-form-feedback`,
`exercicio-status-feedback` e `exercicio-status-question` não estão nas regras de
`overflow-wrap: anywhere` de `style.css`. Um nome longo sem espaços pode exceder
a largura do modal em 375 px.
