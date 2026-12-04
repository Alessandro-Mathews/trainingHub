# Importação de dados via JSON

`tools/importar_dados.py` cadastra exercícios, planos, treinos, restrições e
atribuições a partir de um arquivo JSON. Ele serve para carregar dados de
demonstração e para recriar um ambiente.

O script usa **somente a API existente**, com login, sessão por cookie,
permissões e validações normais. Ele não acessa o banco diretamente e não
altera o backend. Precisa só de Python 3, com a biblioteca padrão.

## Uso

```powershell
python tools/importar_dados.py tools/dados-demo.json --url http://127.0.0.1:8080 --academia-id 1 --email admin@exemplo.com
python tools/importar_dados.py tools/dados-demo.json --url http://127.0.0.1:8080 --academia-id 1 --email admin@exemplo.com --dry-run
```

- A senha é pedida no terminal (`getpass`). Ela nunca é impressa nem salva.
- Para automação, `--senha-stdin` lê a senha da primeira linha da entrada padrão.
- O usuário precisa ser **ADMIN ou GESTOR** da academia informada. Com outro
  perfil, a API responde 403 e o script para.
- `--dry-run` faz login, valida o arquivo, consulta a API e mostra o que seria
  criado, reutilizado ou substituído. Nada é gravado.

Códigos de saída:

| Código | Situação |
|---|---|
| 0 | Sucesso, ou dry-run sem problemas |
| 1 | Erro de leitura do arquivo, de login, de conexão ou da API |
| 2 | Erro de validação do arquivo; nada foi enviado |
| 3 | Referência inexistente ou ambígua; nada foi gravado |

## Formato do arquivo

Todas as seções são opcionais e são processadas nesta ordem. Campos fora desta
lista, seções desconhecidas e chaves JSON duplicadas são recusados.

| Seção | Campos (obrigatórios em **negrito**) | API |
|---|---|---|
| `exercicios` | **nome**, **grupo_muscular**, descricao | `POST /api/exercicios` (TH-43) |
| `planos` | **nome**, descricao, **valor_centavos** (≥ 0), **duracao_dias** (≥ 1) | `POST /api/planos` (TH-36) |
| `treinos` | **nome**, descricao, exercicios | `POST /api/treinos` (TH-44) |
| `treinos[].exercicios` | **exercicio** (nome), **series** (≥ 1), **repeticoes** (≥ 1), descanso_segundos (≥ 0 ou null), **ordem** (≥ 1) | `POST /api/treinos/{id}/exercicios` (TH-45) |
| `restricoes` | **aluno_email**, **categoria** (`lesao`, `condicao`, `limitacao`, `outra`), **grupo_muscular**, descricao (até 1000 caracteres) | `POST /api/alunos/{id}/restricoes` (TH-47) |
| `atribuicoes` | **aluno_email**, **treino** (nome) | `PUT /api/alunos/{id}/treino` (TH-46) |

- `grupo_muscular` precisa ser exatamente um dos onze grupos da TH-43:
  Peitoral, Costas, Ombros, Bíceps, Tríceps, Antebraços, Abdômen, Quadríceps,
  Posteriores de coxa, Glúteos, Panturrilhas.
- Números precisam ser inteiros JSON: `3.0`, `"3"` e `true` são recusados.
- Os treinos são criados sem instrutor responsável.
- Para dividir um treino por dias, use `ordem = dia × 100 + posição`
  (101, 102…, 201…), a convenção do motor de recomendação
  (`docs/TH-52-57-motor-recomendacao.md`). Ordens 1, 2, 3… formam uma lista simples.

As referências usam nome ou e-mail, e o script resolve os IDs pela API:

- exercício e treino pelo nome, no arquivo ou já cadastrado na academia;
- aluno pelo e-mail. Como `GET /api/alunos` não traz e-mail, o script cruza
  `GET /api/usuarios?academia_id=…` (e-mail → usuário) com `GET /api/alunos`
  (usuário → aluno).

O exemplo `tools/dados-demo.json` traz:
- 33 exercícios, três por grupo muscular (TH-67), e 3 planos (Mensal, Trimestral, Anual);
- "Treino A — Iniciante", uma lista simples com ordens 1 a 6;
- "Treino ABC — 3 dias", com ordens 101…, 201… e 301…;
- uma restrição (lesão, Ombros) e uma atribuição.

**O exemplo usa `aluno@exemplo.com`. Troque pelo e-mail de um Aluno real da
academia antes de importar.**

## Validação e idempotência

Antes de qualquer escrita, o script:

1. valida o arquivo inteiro: estrutura, tipos, grupos canônicos, categorias e
   repetições dentro do próprio arquivo. Todos os erros são listados com a
   posição do item, por exemplo `treinos[1] ('Treino X').exercicios[2]`;
2. consulta a API e resolve todas as referências: exercício ou treino
   inexistente, nome de treino ambíguo, e-mail sem usuário ou sem cadastro de
   Aluno, exercício inativo em composição nova, ordem já ocupada no treino e
   treino inativo em atribuição nova. Qualquer problema aqui interrompe a
   importação **sem gravar nada**.

O script pode rodar mais de uma vez sem duplicar dados:

| Item | Reutilizado quando |
|---|---|
| Exercício, plano | Já existe um com o mesmo nome na academia, mesmo inativo. Os dados existentes não são alterados |
| Treino | Já existe **um** treino com o mesmo nome. Só os exercícios que faltam na composição são adicionados; os itens existentes não são alterados |
| Restrição | Já existe uma com o mesmo aluno, categoria, grupo e descrição, ativa ou inativa. Uma inativa não é reativada |
| Atribuição | O aluno já está com o mesmo treino. Se ele estiver com outro, a atribuição é **substituída**, com aviso |

## Erros e limites

- **Sem transação.** Se a API recusar um item no meio da importação (por
  exemplo, Aluno inativo), o script para e mostra o item, o status HTTP e a
  mensagem. O que já foi criado permanece. Depois de corrigir, rode de novo: o
  que já existe é reutilizado e o restante é completado.
- Os dados de itens existentes nunca são atualizados. Por exemplo, mudar as
  séries de um exercício no arquivo não altera a composição já gravada.
- Nomes de treino repetidos na academia tornam a referência ambígua; o script
  recusa em vez de escolher um.
- E-mails e nomes são comparados exatamente, sem ignorar maiúsculas ou espaços.
- Não importa usuários, alunos, instrutores nem matrículas.
- Execuções simultâneas do script contra a mesma academia podem criar treinos
  com o mesmo nome, porque a API permite nomes repetidos de treino.

## Teste executado

O script foi testado contra o `traininghub.exe` do pacote do CI, em porta
dinâmica, com banco temporário criado pelas migrations 001–013. Cenários:

- dry-run sem escrita;
- importação completa do exemplo: 16 exercícios, 3 planos, 2 treinos, 21 itens
  de composição, 1 restrição e 1 atribuição;
- segunda execução, com GESTOR, sem nenhuma alteração;
- composição incompleta sendo completada;
- arquivo com dez erros de validação e arquivo com chave duplicada;
- referências inexistentes, sem nenhuma gravação;
- erro da API no meio (Aluno inativo), com o item já criado preservado e
  reutilizado na nova execução;
- INSTRUTOR recebendo 403;
- senha errada;
- isolamento entre academias.

Em nenhum cenário a senha apareceu na saída, e o banco de desenvolvimento não
foi aberto. O teste usou um script temporário e não foi incluído no repositório
nem no CI.
