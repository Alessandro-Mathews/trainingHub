# Sprint 10 — Release Candidate

**Prazo da Sprint: 14/11/2026.** No prazo, a `main` tinha o acesso (login, perfis,
autorização), usuários, alunos, instrutores e o vínculo entre eles. **Não houve uma
versão candidata marcada nessa data.** A versão que cumpre o papel de Release Candidate
é a `main` no commit `a2e60f9` (PR #47, TH-66, 04/12/2026): todos os módulos integrados,
a interface repaginada e o CI verde. A versão final recebe a tag `v1.0.0` (Sprint 12).

| Item do enunciado | Onde está atendido | Concluído em |
| --- | --- | --- |
| Descrição da Release Candidate | Seção abaixo | 04/12/2026 |
| Sistema estável e fluxos principais | CI verde; fluxo integrado; validação do Início rápido | 03/12 e 04/12/2026 |
| Interface final | Telas da `main` com a repaginação visual (TH-66) | 04/12/2026 |
| Estrutura final do banco | [Manual Técnico, Banco de dados](../manual-tecnico.md#banco-de-dados); [Sprint 2](sprint-02.md#modelo-relacional) | 03/12/2026 (migration 014) |
| Documentação das APIs | [Manual Técnico, APIs](../manual-tecnico.md#apis) | TH-62 |
| README atualizado | [README.md](../../README.md) | TH-62 |
| Correções e ajustes | [Registro de correções da Sprint 12](sprint-12.md#registro-das-correções-de-bugs) | até 04/12/2026 |
| Pendências e próximos passos | Seção abaixo | — |

## A Release Candidate

| Item | Valor |
| --- | --- |
| Commit | `a2e60f9` na `main` (merge do PR #47, 04/12/2026) |
| Módulos | Acesso, Pessoas, Comercial, Exercícios e Treinos, Restrições, Motor de recomendação, Área do aluno |
| Esquema | 14 migrations, 14 tabelas |
| API | 67 rotas REST/JSON |
| Testes | 11 testes CTest e 32 suítes Python no CI |
| Pacote | `traininghub-windows-x64-<commit>`, gerado pelo CI |

## Sistema estável

- **CI verde** na `main` (build, CTest e 32 suítes) no commit `a2e60f9` (04/12/2026, merge
  da TH-66): <https://github.com/Alessandro-Mathews/trainingHub/actions/runs/47403965658>.
- **Fluxo integrado** (`tests/fluxos_integrados.py`): do cadastro à recomendação
  aprovada, com duas academias, terminando com `integrity_check` e `foreign_key_check`
  sem erros.
- **Início rápido do README** seguido do zero, numa pasta temporária, com o pacote do
  CI. Resultado registrado em `docs/IMPLEMENTATION_STATUS.md`.
- **Bugs conhecidos em aberto nos fluxos principais:** nenhum. As limitações estão em
  [limitacoes-e-roadmap.md](../limitacoes-e-roadmap.md).

![CI da main no commit a2e60f9 (04/12/2026), com todos os passos verdes](../img/sprint10-ci-verde.png)

## Interface final

A interface da `main` cobre todas as telas: login, Dashboard, Academias, Alunos, Instrutores,
Planos, Matrículas, Exercícios, Treinos, Recomendações, Minhas matrículas e Meu treino.
A **repaginação visual (TH-66, PR #47, 04/12/2026)** fechou a interface:

- identidade da TH-21 (cores, logo e slogan) sobre design tokens;
- Dashboard com contadores, atalhos e Panorama;
- menu por perfil;
- coluna Instrutor em Alunos;
- séries, progresso por dia e −30 s / +30 s em Meu treino;
- botão "▶ Vídeo";
- tabelas que viram cartões no celular.

![Login na versão final](../img/sprint10-login.png)

![Recomendações na versão final](../img/sprint10-recomendacoes.png)

![Meu treino no celular](../img/sprint10-meu-treino.png)

## Estrutura final do banco de dados

São 14 tabelas, criadas pelas migrations `001` a `014`:

- **Acesso:** academia, perfil, usuario.
- **Pessoas:** aluno, instrutor.
- **Comercial:** plano, matricula.
- **Treinos:** exercicio, treino, treino_exercicio, aluno_treino.
- **Restrições:** restricao_aluno.
- **Recomendações:** recomendacao, recomendacao_item.

Regras da estrutura:

- nenhuma FK apaga em cascata: `ON DELETE RESTRICT` a partir da 003 e o padrão do
  SQLite na 001;
- as regras de domínio são CHECKs e UNIQUEs no próprio banco.

Onde estão os detalhes:

- o diagrama ER e a função de cada tabela, no
  [Manual Técnico](../manual-tecnico.md#banco-de-dados);
- as colunas, as chaves e as restrições, no
  [modelo relacional da Sprint 2](sprint-02.md#modelo-relacional).

## APIs documentadas

A documentação das APIs está no
[Manual Técnico, seção APIs](../manual-tecnico.md#apis):

- convenções: JSON estrito, IDs int64, datas, formato de erro;
- tabela de status HTTP;
- uma tabela por módulo, com rota, método, perfis, entrada, sucesso e erros;
- autenticação por sessão e exemplo de uso com `curl.exe`.

Os contratos detalhados de cada módulo estão nos `docs/TH-*.md`.

## README

O [README](../../README.md) traz tudo o que o enunciado pede:

- nome, descrição e objetivo;
- tecnologias e requisitos;
- instalação sem compilar (pacote do CI) e a partir do código;
- configuração do banco e das migrations;
- execução e testes;
- estrutura de pastas;
- integrantes.

## Correções e ajustes

As correções, com data, causa e fonte, estão no
[registro de correções da Sprint 12](sprint-12.md#registro-das-correções-de-bugs). Os
ajustes finais (TH-65, TH-67, TH-68 e o fix pós-TH-67) estão em
[Ajustes finais](sprint-12.md#ajustes-finais).

## Pendências e próximos passos

- Criar a tag `v1.0.0` e anexar o pacote do CI à release. Feito em 04/12/2026 (Sprint 12).
- Preencher os campos marcados para a equipe neste documento.
- Gravar os vídeos (Sprint 12). Feito: vídeos publicados (ver Sprint 12, "Vídeos").
