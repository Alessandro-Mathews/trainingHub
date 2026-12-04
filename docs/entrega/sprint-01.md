# Sprint 01 — Planejamento

Esta seção foi reconstruída depois do desenvolvimento, a partir do produto final, dos
documentos das THs e do histórico do Git. As instruções detalhadas das Sprints só
chegaram à equipe no fim do período. Por isso, os requisitos, os casos de uso e o
backlog abaixo descrevem o que foi **efetivamente construído**. Cada entrega traz a
data real em que entrou na `main`. Decisões do planejamento original que não ficaram
registradas no repositório estão marcadas para a equipe preencher.

## Identificação da equipe

| Item | Valor |
| --- | --- |
| Projeto | TrainingHub — gestão de academias |
| Curso / turma | Ciência da Computação — 8NA |
| Grupo | [PREENCHER: número do grupo] |

Integrantes:

- Alessandro Mathews Cardoso Dornelas dos Santos
- Eduardo Rafael Silva Santos
- Gabryella Tainá Melo Silva
- Luis Gabriel da Silva Araujo
- Victhor Emanuel Soares Brito

## Escolha do tema e definição do problema

Tema inicial e motivo da escolha: um integrante da equipe frequenta academia e viu de
perto a dificuldade de controlar alunos, matrículas e treinos. A equipe adotou a gestão de
academias como tema.

Em academias pequenas e médias, informações essenciais ficam espalhadas entre
planilhas, fichas de papel e mensagens:

- o cadastro de alunos, instrutores, planos e matrículas não tem um lugar único;
- a ficha de treino é montada à mão, e as restrições do aluno (lesões, condições)
  nem sempre estão à vista de quem monta;
- o aluno não tem onde consultar o próprio treino e a situação da matrícula;
- dados de academias diferentes precisam ficar isolados entre si.

## Objetivos

**Objetivo geral.** Desenvolver uma aplicação web que centralize a gestão de uma
academia (pessoas, planos, matrículas, exercícios e treinos) e apoie o instrutor na
montagem dos treinos com um componente de otimização.

**Objetivos específicos:**

1. Cadastrar e gerenciar usuários, alunos e instrutores, com quatro perfis de acesso.
2. Controlar planos e matrículas, preservando o histórico do que foi contratado.
3. Manter um catálogo de exercícios e montar treinos com prescrição (séries,
   repetições, descanso e ordem).
4. Registrar restrições do aluno e respeitá-las nas recomendações.
5. Implementar um motor de recomendação que proponha uma divisão semanal de treino,
   sempre sujeita à aprovação do instrutor.
6. Oferecer ao aluno uma área própria com o treino atual e as matrículas.
7. Garantir isolamento entre academias, autenticação segura e testes automatizados.

## Público-alvo

| Público | Perfil no sistema | Necessidade principal |
| --- | --- | --- |
| Dono ou administrador da academia | ADMIN | Visão e controle de toda a academia, inclusive os dados da academia e o cadastro de perfis. |
| Gerente / recepção | GESTOR | Operação do dia a dia: usuários, cadastros, planos, matrículas, catálogo, restrições e treinos. |
| Instrutor / personal | INSTRUTOR | Montar treinos e acompanhar os alunos vinculados. |
| Aluno | ALUNO | Consultar o treino e a matrícula, inclusive pelo celular. |

## Requisitos funcionais

| ID | Requisito | Perfis | TH | Concluído em |
| --- | --- | --- | --- | --- |
| RF01 | Autenticar por academia, e-mail e senha; consultar a sessão; sair | todos | TH-24, TH-28 | 20/10/2026 (API), 08/11/2026 (tela) |
| RF02 | Consultar os perfis canônicos | ADMIN, GESTOR | TH-20, TH-25 | 02/11/2026 |
| RF03 | Cadastrar, editar, ativar e desativar usuários da academia | ADMIN, GESTOR | TH-19, TH-63 | 27/10/2026, 10/11/2026 |
| RF04 | Cadastrar e consultar alunos e instrutores | ADMIN, GESTOR | TH-26, TH-27, TH-31, TH-32 | 07/11/2026 (API), 16 e 21/11/2026 (telas) |
| RF05 | Vincular um aluno a um instrutor | ADMIN, GESTOR | TH-30, TH-33 | 09/11/2026 (API), 21/11/2026 (tela) |
| RF06 | Instrutor consultar os próprios alunos vinculados | INSTRUTOR | TH-58 | 03/12/2026 |
| RF07 | Cadastrar, editar, ativar e desativar planos | ADMIN, GESTOR | TH-36, TH-39 | 26/11/2026 (API), 28/11/2026 (tela) |
| RF08 | Registrar matrícula com snapshot do plano e cancelar matrícula | ADMIN, GESTOR | TH-37, TH-38, TH-40 | 26 e 28/11/2026 |
| RF09 | Aluno consultar as próprias matrículas | ALUNO | TH-41 | 29/11/2026 |
| RF10 | Manter catálogo de exercícios por grupo muscular | ADMIN, GESTOR (INSTRUTOR lê) | TH-43, TH-48 | 29/11/2026 (API), 02/12/2026 (tela) |
| RF11 | Montar treinos e compor exercícios com prescrição | ADMIN, GESTOR, INSTRUTOR (os próprios) | TH-44, TH-45, TH-49 | 30/11/2026 (API), 03/12/2026 (tela) |
| RF12 | Atribuir um treino atual ao aluno | ADMIN, GESTOR, INSTRUTOR vinculado | TH-46 | 30/11/2026 |
| RF13 | Aluno consultar o treino atual, com checklist e cronômetro de descanso | ALUNO | TH-46, TH-50, TH-65, TH-67 | 30/11/2026 (API), 03/12/2026 (tela) |
| RF14 | Registrar restrições do aluno | ADMIN, GESTOR (INSTRUTOR vinculado só consulta, sem a descrição) | TH-47 | 02/12/2026 |
| RF15 | Gerar recomendação de treino respeitando as restrições | ADMIN, GESTOR, INSTRUTOR vinculado | TH-52 a TH-57 | 02/12/2026 |
| RF16 | Ajustar, aprovar, rejeitar ou excluir o rascunho da recomendação | ADMIN, GESTOR, INSTRUTOR vinculado | TH-58, TH-59, TH-68 | 03/12/2026 |
| RF17 | Importar dados de demonstração por arquivo JSON | ADMIN (ferramenta) | TH-64 | 03/12/2026 |
| RF18 | Exportar dados | — | — | **Não implementado** (ver Sprint 7) |

## Requisitos não funcionais

| ID | Requisito | Como foi atendido | Concluído em |
| --- | --- | --- | --- |
| RNF01 | Isolamento entre academias (multi-tenant) | `academia_id` da sessão em toda consulta, repetido no SQL; 404 para recurso de outra academia | TH-19 em diante (27/10/2026) |
| RNF02 | Segurança de autenticação | Sessão de servidor `JSESSIONID` (`HttpOnly`, `SameSite=Strict`), senhas com Argon2id, sem JWT | 20/10/2026 |
| RNF03 | Autorização no backend | Matriz de operações por perfil (`AuthorizationService`), checada no Controller e de novo no Service | 02/11/2026 em diante |
| RNF04 | Integridade dos dados | FKs `RESTRICT`, CHECKs no banco, desativação em vez de exclusão física | 30/09/2026 em diante |
| RNF05 | Entrada estrita | JSON sem chaves duplicadas, content-type exato, campos e parâmetros inesperados recusados | TH-26 em diante e nos PUT de usuário (TH-63); login, criação de usuário e perfis usam o parser padrão (legado) |
| RNF06 | IDs de 64 bits | IDs `int64` no backend; o frontend preserva valores acima de 2^53 | TH-31 em diante |
| RNF07 | Status HTTP consistentes | 400, 401, 403, 404 e 409 com significado fixo | TH-19 em diante |
| RNF08 | Testabilidade e CI | CTest (C++), 32 suítes Python, GitHub Actions em cada PR | TH-22 (31/10/2026) em diante |
| RNF09 | Desempenho do motor | Busca exaustiva limitada a 17.325 combinações no pior caso | 02/12/2026 |
| RNF10 | Uso em celular | Telas responsivas, verificadas em 375 px | TH-21 em diante |
| RNF11 | Execução local sem dependências externas | Bootstrap servido localmente, sem CDN | TH-21 (28/10/2026) |

## Casos de uso

```mermaid
flowchart LR
  admin(["ADMIN"])
  gestor(["GESTOR"])
  instrutor(["INSTRUTOR"])
  aluno(["ALUNO"])
  subgraph sistema["TrainingHub"]
    uc1(["UC01 Entrar e sair"])
    uc2(["UC02 Gerenciar usuários"])
    uc3(["UC03 Gerenciar alunos e instrutores"])
    uc4(["UC04 Vincular aluno a instrutor"])
    uc5(["UC05 Gerenciar planos"])
    uc6(["UC06 Gerenciar matrículas"])
    uc7(["UC07 Manter catálogo de exercícios"])
    uc8(["UC08 Montar treino"])
    uc9(["UC09 Atribuir treino ao aluno"])
    uc10(["UC10 Registrar restrições"])
    uc11(["UC11 Gerar recomendação"])
    uc12(["UC12 Ajustar e decidir recomendação"])
    uc13(["UC13 Consultar meu treino"])
    uc14(["UC14 Consultar minhas matrículas"])
  end
  admin --- uc1 & uc2 & uc3 & uc4 & uc5 & uc6 & uc7 & uc8 & uc9 & uc10 & uc11 & uc12
  gestor --- uc1 & uc2 & uc3 & uc4 & uc5 & uc6 & uc7 & uc8 & uc9 & uc10 & uc11 & uc12
  instrutor --- uc1 & uc7 & uc8 & uc9 & uc11 & uc12
  aluno --- uc1 & uc13 & uc14
  uc11 -. "«include» respeita" .-> uc10
  uc12 -. "«include» aprovar cria e atribui" .-> uc9
```

Observações:

- O INSTRUTOR só lê o catálogo (UC07) e só atua sobre alunos vinculados a ele e treinos
  sob sua responsabilidade (UC08 a UC12).
- O INSTRUTOR não registra restrições (UC10): ele as vê de forma reduzida, sem a descrição, e o motor as aplica.
- ADMIN e GESTOR têm as mesmas permissões de gestão; só o ADMIN consulta os dados da academia e gerencia perfis.

| UC | Ator principal | Fluxo principal resumido | Telas |
| --- | --- | --- | --- |
| UC11 Gerar recomendação | INSTRUTOR | Escolhe o aluno, dias por semana, exercícios por dia e grupos; o motor gera o rascunho por dia. | Recomendações |
| UC12 Ajustar e decidir | INSTRUTOR | Ajusta itens no modal; aprova (cria o treino e atribui ao aluno), rejeita com motivo ou exclui o rascunho. | Recomendações |
| UC13 Consultar meu treino | ALUNO | Vê os exercícios do dia, marca "Feito", usa o cronômetro de descanso e o link "Ver execução". | Meu treino |

## Product backlog

Backlog derivado das THs (tickets do Jira). As datas são as do merge na `main`.

| Prioridade | Item | THs | Situação | Concluído em |
| --- | --- | --- | --- | --- |
| 1 | Fluxo de Git e documentação | TH-23 | Concluído | 01/10/2026 |
| 2 | Perfis | TH-20 | Concluído | 17/10/2026 (ajustes em 25/10/2026) |
| 3 | Autenticação | TH-24 | Concluído | 20/10/2026 |
| 4 | Usuários | TH-19 | Concluído | 27/10/2026 |
| 5 | Base web | TH-21 | Concluído | 28/10/2026 |
| 6 | Integração contínua | TH-22 | Concluído | 31/10/2026 |
| 7 | Autorização por perfil | TH-25 | Concluído | 02/11/2026 |
| 8 | Aluno e Instrutor | TH-26, TH-27 | Concluído | 07/11/2026 |
| 9 | Interface de autenticação | TH-28 | Concluído | 08/11/2026 |
| 10 | Testes de autenticação e autorização | TH-29 | Concluído | 09/11/2026 |
| 11 | Vínculo aluno–instrutor | TH-30 | Concluído | 09/11/2026 |
| 12 | Edição e status de usuários | TH-63 | Concluído | 10/11/2026 |
| 13 | Telas de alunos, instrutores e vínculo | TH-31, TH-32, TH-33 | Concluído | 16 e 21/11/2026 |
| 14 | Autorização e testes de alunos/instrutores | TH-34, TH-35 | Concluído | 21 e 26/11/2026 |
| 15 | Planos e matrículas (API) | TH-36, TH-37, TH-38 | Concluído | 26 e 28/11/2026 |
| 16 | Telas comerciais e área do aluno | TH-39, TH-40, TH-41 | Concluído | 28 e 29/11/2026 |
| 17 | Testes de integração comercial | TH-42 | Concluído | 29/11/2026 |
| 18 | Exercícios, treinos, composição e atribuição | TH-43 a TH-46 | Concluído | 29 e 30/11/2026 |
| 19 | Restrições do aluno | TH-47 | Concluído | 02/12/2026 |
| 20 | Tela de exercícios | TH-48 | Concluído | 02/12/2026 |
| 21 | Motor de recomendação | TH-52 a TH-57 | Concluído | 02/12/2026 |
| 22 | Montagem de treinos, área do aluno e importação | TH-49, TH-50, TH-64 | Concluído | 03/12/2026 |
| 23 | Aprovação e tela de recomendações | TH-58, TH-59 | Concluído | 03/12/2026 |
| 24 | Testes e validação integrada | TH-51, TH-60, TH-61 | Concluído | 03/12/2026 |
| 25 | Cronômetro, ajustes pós-ensaio, exclusão de rascunho | TH-65, TH-67, TH-68 | Concluído | 03/12/2026 |
| 26 | Repaginação visual | TH-66 | Concluído | 04/12/2026 |
| 27 | Documentação final | TH-62 | Em andamento | — |
| 28 | Exportação de dados | — | Não iniciado | — |

## Cronograma

Os prazos são os dos enunciados da disciplina. A última coluna mostra o que já estava
na `main` em cada prazo, segundo o Git. **O repositório só começou em 30/09/2026**,
depois dos prazos das Sprints 1 a 4. As entregas atrasaram em relação ao calendário
desde o início, e a documentação das Sprints foi reconstruída no fim do período.

| Sprint | Tema | Prazo | Entregas que entraram na `main` até o prazo (desde o prazo anterior) |
| --- | --- | --- | --- |
| 01 | Planejamento | 05/09 | Nenhuma: o repositório ainda não existia. |
| 02 | Arquitetura e Modelagem | 19/09 | Nenhuma. |
| 03 | Estrutura Inicial Funcionando | 19/09 | Nenhuma. |
| 04 | Primeiro Módulo Completo | 26/09 | Nenhuma. |
| 05 | Segundo Módulo Funcionando | 03/10 | Estrutura inicial do backend (30/09); TH-23 Fluxo de Git (01/10). |
| 06 | Aprimoramento | 17/10 | TH-20 Perfil (17/10). |
| 07 | Sistema Quase Completo | 24/10 | TH-24 Autenticação (20/10). |
| 08 | Sistema Praticamente Concluído | 31/10 | TH-20 ajustes, TH-19 Usuário, TH-21 Interface web, TH-22 CI (25 a 31/10). |
| 09 | Testes Completos | 07/11 | TH-25 Autorização, TH-26 Aluno, TH-27 Instrutor (02 a 07/11). |
| 10 | Release Candidate | 14/11 | TH-28 Interface de autenticação, TH-29 Testes, TH-30 Vínculo, TH-63 Usuários (08 a 10/11). |
| 11 | Preparação para Entrega | 21/11 | TH-31 a TH-34: telas de alunos, instrutores e vínculo; autorização consolidada (16 a 21/11). |
| 12 | Versão Final | 28/11 | TH-35 a TH-40: testes de pessoas, planos, matrículas e suas telas (26 a 28/11). |
| — | Depois do prazo da Sprint 12 | — | TH-41 a TH-68: área do aluno, exercícios, treinos, restrições, motor de recomendação, testes integrados, ajustes finais, repaginação visual (TH-66) e documentação (29/11 a 04/12). |

Linha do tempo real do repositório (merges de PR na `main`; autores conforme o Git):

| Data do merge | PR | Entrega | Autor(es) dos commits |
| --- | --- | --- | --- |
| 30/09/2026 | — | Estrutura inicial do backend (commit direto) | Victhor Soares |
| 01/10/2026 | #1 | TH-23 Fluxo de Git | Victhor Soares |
| 17/10/2026 | #2 | TH-20 Perfil | Alessandro-Mathews |
| 20/10/2026 | #3 | TH-24 Autenticação | Victhor Soares |
| 25/10/2026 | #4 | TH-20 Ajustes de perfil | Victhor Soares |
| 27/10/2026 | #5 | TH-19 Usuário | Victhor Soares |
| 28/10/2026 | #6 | TH-21 Interface web | Victhor Soares |
| 31/10/2026 | #7 | TH-22 GitHub Actions | Victhor Soares |
| 02/11/2026 | #8 | TH-25 Autorização por perfil | Victhor Soares |
| 07/11/2026 | #9, #10 | TH-26 Aluno, TH-27 Instrutor | Victhor Soares |
| 08/11/2026 | #11 | TH-28 Interface de autenticação | Victhor Soares |
| 09/11/2026 | #12, #13 | TH-29 Testes auth, TH-30 Vínculo | Victhor Soares |
| 10/11/2026 | #14 | TH-63 Edição e status de usuários | Victhor Soares |
| 16/11/2026 | #15 | TH-31 Interface de alunos | Victhor Soares |
| 21/11/2026 | #16 a #18 | TH-32, TH-33, TH-34 | Victhor Soares |
| 26/11/2026 | #19 a #21 | TH-35, TH-36, TH-37 | Victhor Soares |
| 28/11/2026 | #22 a #24 | TH-38, TH-39, TH-40 | Victhor Soares |
| 29/11/2026 | #25 a #27 | TH-41, TH-42, TH-43 | Victhor Soares |
| 30/11/2026 | #28 a #30 | TH-44, TH-45, TH-46 | Victhor Soares |
| 02/12/2026 | #31 | TH-47 Restrições do aluno | Alessandro-Mathews, Victhor Soares |
| 02/12/2026 | #32 a #36 | TH-48, limpeza de arquivos, fix `data_inicio`, TH-52 a TH-57 | Victhor Soares |
| 03/12/2026 | #37 a #45 | TH-50, TH-64, TH-49, TH-58, TH-59, TH-51/60/61, TH-65, TH-68, TH-67 | Victhor Soares |
| 04/12/2026 | #46 | Fix da suíte de interface pós-TH-67 | Victhor Soares |
| 04/12/2026 | #47 | TH-66 Repaginação visual | Victhor Soares |

O Git registra quem fez cada commit, não toda a contribuição. Atividades fora do
repositório (Jira, revisão, testes manuais, documentação acadêmica, ensaios) devem ser
descritas pela equipe:

| Integrante | Papel | Contribuições |
| --- | --- | --- |
| Victhor Emanuel Soares Brito | Tech Lead | Arquitetura; implementação da maior parte do backend e do frontend; motor de recomendação; CI; revisões de código. |
| Alessandro Mathews Cardoso Dornelas dos Santos | Scrum Master | Gestão do Jira e do repositório; implementação inicial da TH-47 (restrições do aluno); publicação da release e envio da entrega. |
| Gabryella Tainá Melo Silva | Documentação e vídeos | Documentação (manuais, PDF das Sprints); produção e edição dos vídeos 16:9 e 9:16. |
| Eduardo Rafael Silva Santos | Interface Web | Responsável pela área de Interface Web (TH-49, TH-50 e TH-59 designadas no Jira); validação manual das telas; apresentação do tour do sistema. |
| Luis Gabriel da Silva Araujo | Testes e Qualidade | Responsável pela área de Testes e Qualidade (TH-51, TH-55 e TH-58 designadas no Jira); condução do checklist do ensaio; apresentação dos testes. |

Na fase final, a implementação concentrou-se no Tech Lead. Os demais integrantes
assumiram documentação, validação, vídeos, ensaio e entrega.

## Repositório GitHub

<https://github.com/Alessandro-Mathews/trainingHub>

O fluxo de trabalho (uma branch por TH, Pull Request, CI e merge) está em
`CONTRIBUTING.md` (TH-23, 01/10/2026).
