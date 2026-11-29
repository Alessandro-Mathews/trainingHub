# TH-40 — Interface administrativa de Matrículas

## Escopo e integração

A seção `#matriculas` permite consultar o histórico, criar contratações e cancelar
matrículas ativas. Usa os módulos ES, HTML, CSS e Bootstrap locais do projeto.
Não altera backend, autorização, migrations, CMake ou contratos HTTP existentes.
Não oferece edição, exclusão, reativação, troca de plano, ajuste de datas ou
snapshot, financeiro, pagamentos ou self-service do aluno.

`app.js` inicializa `matriculas.js` depois da confirmação de `/api/auth/me`.
A navegação integra hash, título, item ativo, foco no conteúdo e offcanvas mobile.
O módulo mantém estado próprio. Saída invalida leituras anteriores; logout e
expiração da sessão descartam estado local, sem repetir ou cancelar silenciosamente
uma escrita já enviada. Respostas de uma sessão anterior não atualizam a atual.

## APIs e autorização

| Operação | Request | Resposta de sucesso |
| --- | --- | --- |
| Listar | GET `/api/matriculas`, sem query/body | 200, array direto |
| Criar | POST `/api/matriculas`, somente `aluno_id` e `plano_id` | 201, objeto completo |
| Consultar | GET `/api/matriculas/{id}`, sem query/body | 200, objeto completo |
| Histórico por Aluno, disponível no backend | GET `/api/alunos/{alunoId}/matriculas` | 200, array direto |
| Cancelar | PUT `/api/matriculas/{id}/cancelamento`, sem query/body | 200, objeto completo |

ADMIN/GESTOR possuem autorização. A interface não deduz Role por números de
Perfil. Backend continua responsável por sessão, permissão, tenant, elegibilidade,
vigência e transições. Respostas de Matrícula e recursos com `academia_id` são
validadas contra a academia da sessão.

O helper `putWithoutBody` reutiliza o transporte de `api.js`: PUT sem propriedade
`body`, sem Content-Type JSON, com os mesmos cookies, timeout, cache e parser.
Não envia `{}`, `null`, timestamp ou situação para cancelar.

## Alunos, nomes e seleção

A listagem consulta três coleções, independentemente do número de matrículas:

- GET `/api/matriculas`;
- GET `/api/alunos`;
- GET `/api/usuarios?academia_id=<academia da sessão>`.

O join em memória percorre `Matricula.aluno_id → Aluno.id → Aluno.usuario_id →
Usuario.id`. O identificador contratado e enviado no POST é sempre **Aluno.id**,
nunca Usuario.id. Nome e e-mail atuais servem à identificação do aluno, enquanto
os dados comerciais vêm exclusivamente da própria Matrícula.

A query de academia em **Usuarios** é a exceção expressamente aprovada para esta
leitura auxiliar, exigida pelo contrato atual dessa API. Seu valor vem somente da
sessão autenticada. Não existe seletor de academia ou tenant arbitrário. Matrícula,
Aluno e Plano não recebem academia por query.

Falhas auxiliares não apagam histórico válido. A tabela usa identificação explícita
por Aluno.id quando não consegue resolver o usuário e informa indisponibilidade
dos nomes. Erro da consulta de Matrículas permanece separado de lista vazia.

Ao abrir Nova matrícula, o módulo consulta novamente Alunos, Usuarios, Perfis e
Planos. Os selects nativos apresentam nome/e-mail do aluno e nome/preço/duração do
plano. Candidatos exigem Usuario local ativo e Perfil existente, ativo (`1`), com
nome canônico exatamente `Aluno`; Planos exigem `ativo === true` e estrutura válida.
Seleção é revalidada nos mapas em memória antes do envio, incluindo IDs manipulados
no DOM. Ausência de candidatos bloqueia envio, preservando a consulta histórica.

Essas observações podem ficar obsoletas. O servidor continua autoridade final e
pode rejeitar criação por 400, 404 ou 409. Não há limite de duração inventado pelo
frontend: um Plano ativo com duração int64 irrepresentável como data final recebe
400 do backend de Matrícula.

## Snapshot, situação e datas

POST contém apenas dois tokens numéricos JSON: `aluno_id` e `plano_id`. Backend copia
`nome_plano_contratado`, `valor_contratado_centavos` e `duracao_contratada_dias`, e
gera início/fim/criação atomicamente. Nenhum desses campos é editável na interface.

A tabela usa o snapshot histórico, mesmo após alteração ou inativação do Plano,
do Usuario ou do Perfil. Não substitui preço, duração ou nome contratado por valores
atuais do catálogo de Planos.

Situação vem exclusivamente da API, sem cálculo com relógio do navegador:

- `ATIVA`: pode oferecer cancelamento;
- `INATIVA`: não oferece cancelamento;
- `CANCELADA`: não oferece cancelamento.

Servidor deriva situação de cancelamento e intervalo de vigência, com precedência
de cancelamento. Atualizar obtém uma nova observação. O modal de cancelamento
consulta detalhe antes de confirmar e informa o efeito terminal. Uma transição
concorrente ou expiração ainda pode provocar 409; nesse caso a interface consulta
novamente, sem repetir o PUT.

Datas SQLite são strings UTC `YYYY-MM-DD HH:MM:SS`, sem offset. A apresentação
valida e reorganiza componentes textuais em `DD/MM/YYYY HH:MM:SS UTC`, preservando
segundos. Não usa `new Date` nem desloca horários pelo fuso do navegador.

## Precisão int64

IDs permanecem strings decimais exatas internamente. `api.js` acrescenta `plano_id`
ao caminho existente de IDs, e os campos de snapshot aos validadores já usados
por Plano: centavos de zero a INT64_MAX e duração de um a INT64_MAX.

Parser trata esses lexemas antes de Number. Serializer emite IDs validados como
tokens JSON numéricos sem aspas, sem converter para Number. Os campos da TH-39,
IDs anteriores e demais tipos JSON mantêm o contrato existente. Formatação de
preço reutiliza `formatarValor` de Planos e manipula dígitos exatamente.

## Estados, feedback e escritas ambíguas

Listagem e refresh autoritativo apresentam loading, `aria-busy` e bloqueio dos
dados anteriores. Empty só aparece após resposta válida `[]`. Falhas de nomes
mostram fallback explícito; falhas de Perfis/Planos afetam a preparação do cadastro.
Preparação do modal, detalhe, escrita e reconciliação têm bloqueios próprios.

Erros 400 orientam seleção/elegibilidade/vigência; 403 informa falta de permissão;
404 não distingue recurso externo de inexistente; 409 indica mudança de dados ou
situação. 401 limpa estado e segue login. Mensagens internas, SQL ou conteúdo bruto
de erro não são exibidos. GET admite retry explícito. Escritas nunca têm retry
automático. Sucessos usam regiões `aria-live` e atualizam a listagem; falha posterior
da leitura não invalida uma escrita já confirmada.

Status 0, timeout/rede, 502, 5xx ou resposta incompatível após envio são ambíguos.
O módulo fecha o diálogo e impede novas escritas até consulta e decisão explícitas.

Para POST, Verificar dados consulta a coleção atual. Matrículas semelhantes não
provam autoria ou conclusão: backend admite duplicidades legítimas para o mesmo
Aluno/Plano. Uma leitura imediata também não exclui escrita ainda em processamento.
A interface mostra observações e exige encerrar explicitamente a tentativa antes
de outra contratação.

Para cancelamento, a consulta é GET individual. `CANCELADA` representa estado
atualmente observado, sem atribuir autoria à tentativa anterior. `ATIVA`, `INATIVA`
ou 404 não disparam PUT. O usuário decide explicitamente depois da reconciliação.

## Lifecycle, acessibilidade e segurança

Os dois modais usam a proteção consolidada da TH-39. Submit exige diálogo aberto,
abertura concluída e dados válidos. `hide.bs.modal` válido invalida o diálogo e
bloqueia submit imediatamente; `hidden.bs.modal` finaliza transição e libera
controles. Fechamento durante escrita é impedido sem marcar estado falsamente
fechado. `closeDialog` não depende de outro hidden quando diálogo já foi encerrado.
Leituras obsoletas e respostas de sessões anteriores são descartadas.

Labels, ajuda, placeholders, `aria-describedby`, `aria-invalid`, `aria-live` e
`aria-busy` acompanham as operações. Há foco inicial e retorno ao acionador ou
controle disponível, Escape e saída “Voltar”, distinta de “Cancelar matrícula”.
Dados da API usam createElement/textContent e atributos controlados, sem HTML bruto.

Desktop usa tabela com Aluno, Plano contratado, Valor, Duração, Início, Fim, Situação
e Ações. No mobile, as mesmas linhas são empilhadas com rótulos, sem perda de dados
críticos. Ações e selects têm alvos de toque de pelo menos 44 px. Badges contêm
situação textual, sem depender somente de cor.

## Testes e operação

`tests/matriculas_interface.py` executa JavaScript real com Node/DOM double e
servidor HTTP com SQLite temporário. Cobre joins, histórico, elegibilidade, precisão,
contratos, falhas, reconciliação, XSS, resposta obsoleta e os dois sentidos do
lifecycle assíncrono. HTTP verifica os tokens gerados pelo JavaScript e persistência.

`tests/interface_web.mjs`, via `python tests/interface_web.py --browser`, usa Chrome
real/CDP para navegação, cadastro, cancelamento, snapshot, precisão, foco, teclado,
XSS, cancelamento durante animação e bloqueio durante escrita. Valida larguras
1440/1024/768/375 px. Screenshots ficam em `build/th21-screenshots/matriculas-*`.

Harnesses que importam app.js receberam somente o stub do novo módulo. CI adiciona
`python tests/matriculas_interface.py` imediatamente após TH-39, preservando gates.

Banco persistente nunca recebe migrations ou escritas dessas suítes. Se existia,
deve continuar presente com SHA-256 idêntico; se ausente, deve continuar ausente.
A proteção executa também em exceções. Configurações, logs e SQLite HTTP ficam
em diretórios temporários. Operação/migration do ambiente real continua separada.

Não há chave idempotente, paginação ou filtro backend novo. Listas completas e
selects nativos são limites da API/escopo atuais. O frontend não promete autoria
de escritas sem resposta nem elimina concorrência depois de uma leitura.

## Validação realizada

Em 2026-11-28, na branch `feature/TH-40-interface-matriculas`, base `99d27d2`:

- TH-40: 1089 assertions JavaScript/DOM e 89 verificações HTTP reais aprovadas.
- Suíte completa também aprovada em cópia controlada sem banco persistente;
  o arquivo permaneceu ausente. Verificações negativas rejeitaram criação,
  remoção e alteração indevidas; uma exceção original sem violação foi preservada.
- CTest 4/4 e sequência das 16 suítes Python do workflow aprovados.
- Frontend: TH-28/21 aprovadas; TH-31 386 assertions/26 HTTP; TH-32 473/42;
  TH-33 257 assertions e oito mutações rejeitadas; TH-39 523 assertions/62 HTTP.
- Backend: Usuario/TH-63 379 HTTP, Perfil 138, Authorization 247, Aluno 147,
  Instrutor 155, vínculo 212, TH-34 865, Plano 397 e Matrícula TH-37/38 324.
  Auth e seus testes auxiliares também aprovados.
- Chrome/CDP consolidado aprovado após a última alteração de produção. TH-40
  verificou as quatro larguras, teclado/foco, XSS, snapshots após inativação dos
  pais, falha auxiliar com histórico preservado, POST numérico, PUT sem corpo,
  fechamento durante animação e tentativa de fechar durante escrita.
- Chrome precisou executar fora do sandbox: no sandbox, Page.enable excedeu o
  timeout. As fixtures HTTP/browser continuaram usando SQLite temporário.

SHA-256 do banco persistente antes e depois:
`10C935F52AD5FEADA7F2C25D9257CCBB01CC076D7AFD1306518C98F5970BABA8`.
Não houve mudança backend, migration ou CMake. Staging permaneceu vazio.
