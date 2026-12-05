# Sprint 04 — Primeiro Módulo Completo

**Prazo da Sprint: 26/09/2026.** O repositório começou em 30/09/2026. O primeiro módulo
completo, **Alunos e Instrutores**, foi entregue entre 07/11 e 26/11/2026, **depois do
prazo**.

| Item do enunciado | Onde está atendido | Concluído em |
| --- | --- | --- |
| Descrição do módulo e funcionalidades | Seção abaixo; `docs/TH-26-aluno.md`, `docs/TH-27-instrutor.md`, `docs/TH-30-vinculo-aluno-instrutor.md` | 07/11 a 21/11/2026 |
| Evidências do módulo funcionando | Telas de Alunos e Instrutores (TH-31, TH-32, TH-33) | 16/11 e 21/11/2026 |
| Persistência de dados | Tabelas `aluno` e `instrutor` (migrations 003 a 005) | 07/11 e 09/11/2026 |
| Validações | Servidor (TH-26, TH-27, TH-30, TH-34) e telas | 07/11 a 21/11/2026 |
| Mensagens de erro | Telas de Alunos e Instrutores | 16/11 e 21/11/2026 |
| Navegação entre telas | Menu, Alunos → Cadastrar / Editar / Instrutor responsável | 16/11 e 21/11/2026 |
| Commits organizados | `CONTRIBUTING.md` (TH-23) e histórico do Git | desde 01/10/2026 |
| Link do repositório | <https://github.com/Alessandro-Mathews/trainingHub> | — |

## O módulo: Alunos e Instrutores

O primeiro módulo de negócio organiza as **pessoas da academia**:

| Funcionalidade | API | Tela | TH |
| --- | --- | --- | --- |
| Cadastrar aluno (conta nova ou conta existente com perfil Aluno) | `POST /api/usuarios` + `POST /api/alunos` | Alunos → Cadastrar aluno | TH-26, TH-31 |
| Cadastrar instrutor | `POST /api/usuarios` + `POST /api/instrutores` | Instrutores → Cadastrar instrutor | TH-27, TH-32 |
| Listar e consultar | `GET /api/alunos`, `GET /api/instrutores` | Listas | TH-26, TH-27 |
| Editar nome e e-mail | `PUT /api/usuarios/{id}` | Editar | TH-63 |
| Desativar e reativar a conta | `PUT /api/usuarios/{id}/status` | Desativar conta / Ativar conta | TH-63 |
| Definir o instrutor responsável | `PUT /api/alunos/{id}/instrutor` | Instrutor responsável | TH-30, TH-33 |
| Autorização do módulo | ADMIN e GESTOR | — | TH-34 |
| Testes do módulo | Suítes HTTP e de interface de alunos, instrutores, vínculo e autorização | — | TH-35 |

O vínculo aluno-instrutor é usado depois pelos treinos e pelas recomendações: o
instrutor só atua sobre os seus alunos.

## Evidências do módulo funcionando

![Lista de alunos](../img/sprint04-alunos-lista.png)

![Cadastro de aluno com conta nova](../img/sprint04-aluno-cadastro.png)

![Definição do instrutor responsável](../img/sprint04-aluno-instrutor.png)

![Lista de instrutores](../img/sprint04-instrutores-lista.png)

## Persistência de dados

| Tabela | Migration | Conteúdo |
| --- | --- | --- |
| `aluno` | 003 (07/11/2026) | `usuario_id` único: uma conta, no máximo um cadastro de aluno |
| `instrutor` | 004 (07/11/2026) | `usuario_id` único |
| `aluno.instrutor_id` | 005 (09/11/2026) | Instrutor responsável, opcional (N:1) |

Os dados pessoais (nome, e-mail, situação) ficam em `usuario`. `aluno` e `instrutor`
herdam a academia do usuário. Recarregar a tela mostra os dados gravados no banco.

## Validações

| Validação | Camada | Resposta |
| --- | --- | --- |
| Nome, e-mail e senha preenchidos; e-mail com formato válido | Tela | Mensagem no campo; o formulário não é enviado |
| E-mail único na academia | Servidor (UNIQUE) | 409 |
| A conta precisa ter o perfil certo (Aluno ou Instrutor) e estar ativa | Servidor | 400 |
| Uma conta só pode ter um cadastro de aluno ou de instrutor | Servidor (UNIQUE) | 409 |
| O instrutor responsável precisa estar ativo e na mesma academia | Servidor | 400 / 404 |
| Ninguém desativa a própria conta | Servidor e tela | 403 |
| Aluno ou instrutor de outra academia | Servidor | 404 |
| Perfil sem permissão (INSTRUTOR, ALUNO) | Servidor | 403 |

## Mensagens de erro

Mensagens das telas de Alunos e Instrutores (`public/js/alunos.js`,
`public/js/instrutores.js`):

| Situação | Mensagem |
| --- | --- |
| Dados inválidos | "Confira os dados informados e a elegibilidade da conta." |
| E-mail já usado | "Conflito nos dados. O e-mail ou cadastro pode já existir. Atualize a listagem." |
| Perfil sem permissão | "Sua conta não tem permissão para esta operação." |
| Registro removido por outra pessoa | "Recurso não disponível. Atualize a listagem." |
| Autodesativação | "Você não pode desativar a própria conta." |
| Falha no servidor | "Não foi possível concluir a operação no servidor." |

![Mensagem de e-mail já cadastrado](../img/sprint04-erro-email.png)

## Navegação entre telas

```mermaid
flowchart LR
  login["Login"] --> dash["Dashboard"]
  dash --> alunos["Alunos"]
  dash --> instr["Instrutores"]
  alunos --> cad["Cadastrar aluno"] --> alunos
  alunos --> edit["Editar"] --> alunos
  alunos --> vinc["Instrutor responsável"] --> alunos
  instr --> cadi["Cadastrar instrutor"] --> instr
```

## Commits organizados

O padrão de branches e commits está em `CONTRIBUTING.md` (TH-23, 01/10/2026):

- uma branch por TH;
- mensagem `TH-XX tipo: descrição`;
- um Pull Request por entrega.

Até 04/12/2026 houve 47 Pull Requests.

| Situação | Commits (sem merges) |
| --- | --- |
| No formato `TH-XX tipo: descrição` | 45 |
| Fora do formato, por exemplo `feat(auth): ...` ou `feat: ... TH-46` | 17 |

Os commits fora do formato estão no início do projeto (outubro e começo de novembro),
nas TH-44 a TH-46, em ajustes de CI e em duas correções avulsas (02/12 e 04/12).

![Histórico de Pull Requests no GitHub](../img/sprint04-pull-requests.png)

## Repositório

<https://github.com/Alessandro-Mathews/trainingHub>

## Dificuldades e próximos passos

- **Atraso:** o módulo ficou pronto em novembro, bem depois do prazo de 26/09.
- **Cadastro em duas etapas:** criar a conta e depois o cadastro de aluno pode falhar no
  meio. A tela oferece "Tentar concluir cadastro do aluno" para completar sem duplicar
  a conta (TH-31).
- **Próximo passo, na época:** o módulo comercial, com planos e matrículas (Sprint 5).
