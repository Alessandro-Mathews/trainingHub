# Sprint 11 — Preparação para Entrega

**Prazo da Sprint: 21/11/2026.** Os manuais e a documentação final foram escritos na
TH-62, em dezembro de 2026, **depois do prazo**. As revisões de código acompanharam
cada entrega, como registrado na Sprint 6.

| Item do enunciado | Onde está atendido |
| --- | --- |
| Manual do Usuário | [docs/manual-usuario.md](../manual-usuario.md) |
| Manual Técnico | [docs/manual-tecnico.md](../manual-tecnico.md) |
| Documentação final consolidada | Links abaixo |
| Revisão do código | Seção abaixo; [Sprint 6](sprint-06.md#pré-banca-e-correções) |
| Correções e melhorias | [Registro de correções](sprint-12.md#registro-das-correções-de-bugs) e [Ajustes finais](sprint-12.md#ajustes-finais) |
| Repositório atualizado e organizado | Seção abaixo |
| Pendências e próximos passos | Seção abaixo |

## Manual do Usuário

[docs/manual-usuario.md](../manual-usuario.md) é escrito para quem não participou do
desenvolvimento. Ele cobre:

- apresentação e público-alvo;
- acesso, login, sessão e logout;
- cada tela por perfil, com passo a passo: cadastros, planos e matrículas,
  exercícios, treinos, recomendações, Meu treino e Minhas matrículas;
- mensagens e validações comuns.

As imagens das telas estão marcadas para captura em `docs/img/manual-*.png`.

## Manual Técnico

[docs/manual-tecnico.md](../manual-tecnico.md) cobre os itens do enunciado:

| Item do enunciado | Seção do manual |
| --- | --- |
| Arquitetura | [Visão geral da arquitetura](../manual-tecnico.md#visão-geral-da-arquitetura) |
| Tecnologias e bibliotecas | [Tecnologias e bibliotecas](../manual-tecnico.md#tecnologias-e-bibliotecas) |
| Módulos e componentes | [Organização dos módulos](../manual-tecnico.md#organização-dos-módulos) |
| Banco de dados | [Banco de dados](../manual-tecnico.md#banco-de-dados) |
| Ambiente e dependências | [Requisitos de ambiente](../manual-tecnico.md#requisitos-de-ambiente-e-dependências) |
| Instalação, configuração e variáveis | [Instalação e configuração](../manual-tecnico.md#instalação-e-configuração) |
| Execução | [Execução](../manual-tecnico.md#execução) |
| APIs | [APIs](../manual-tecnico.md#apis) |
| Componente de otimização | [Motor de recomendação](../manual-tecnico.md#motor-de-recomendação) |
| Manutenção | [Manutenção e continuidade](../manual-tecnico.md#manutenção-e-continuidade) |

## Documentação final consolidada

| Documento | Conteúdo |
| --- | --- |
| [README](../../README.md) | Visão geral, instalação, execução, testes, equipe |
| [Sprint 1](sprint-01.md) | Problema, objetivos, requisitos, casos de uso, backlog, cronograma |
| [Sprint 2](sprint-02.md) | Arquitetura, diagramas de classes, MER, modelo relacional |
| [Roteiro de demonstração](../roteiro-demonstracao.md) | Apresentação de 5 a 6 minutos, com as mesmas falas do vídeo 16:9, e plano B |
| [Limitações e roadmap](../limitacoes-e-roadmap.md) | O que falta e os trabalhos futuros |
| [Importação JSON](../importacao-json.md) | Formato e uso de `tools/importar_dados.py` |
| `docs/TH-*.md` | Contrato, testes e revisão de cada entrega |
| `docs/IMPLEMENTATION_STATUS.md` | Estado de cada módulo |
| `CONTRIBUTING.md` | Fluxo de Git, branches e commits |

Na revisão da TH-62, os documentos foram conferidos contra o código da `main`, antes e
depois do merge da TH-66. As divergências encontradas foram corrigidas, por exemplo:

- a contagem de rotas (67) e o formato da resposta de aprovação;
- as quatro rotas legadas sem JSON estrito;
- a falta de tela de restrições e de atribuição manual de treino, registrada nas
  limitações.

## Revisão do código

- **Por entrega:** cada TH passou por revisão independente (BLOCKER, IMPORTANT, MINOR)
  antes do merge. Nenhuma seguiu com BLOCKER ou IMPORTANT aberto. Os resultados estão
  na [Sprint 6](sprint-06.md#pré-banca-e-correções).
- **Organização:** todo módulo segue Controller → Service → Repository. Os módulos
  das TH-43 a TH-46 servem de modelo de estilo.
- **Tratamento de erros:**
  - os erros viram status HTTP previsíveis (400, 401, 403, 404, 409);
  - falhas inesperadas viram 500 genérico, sem SQL nem detalhes internos (CT15).
- **Informações sensíveis:**
  - senhas só como hash Argon2id;
  - nenhuma credencial no repositório;
  - `.gitignore` exclui bancos (`*.db`), `.env`, executáveis e a pasta `build/`;
  - arquivos de contexto de ferramentas foram removidos (PR #33, 02/12/2026).

**Revisão geral (01/12/2026).** Além das revisões por entrega, a equipe fez uma
auditoria completa e somente leitura do sistema antes da reta final. Principais achados:

- banco local sem as migrations 006 a 012, com erro 500 em vários módulos;
- módulos de treino sem telas;
- instrutor sem acesso à lista dos próprios alunos;
- documentação desatualizada (`IMPLEMENTATION_STATUS.md` e divergências nos docs das
  TH-22 e TH-43 a TH-46);
- ausência de README e de procedimento para criar o primeiro ADMIN;
- riscos de segurança: sem limite de tentativas no login e cookie sem `Secure`.

Todos foram tratados nas TH-47 a TH-68 ou registrados em
[limitacoes-e-roadmap.md](../limitacoes-e-roadmap.md).

## Organização do GitHub

| Verificação do enunciado | Situação |
| --- | --- |
| Pastas e arquivos | `include/`, `src/`, `public/`, `migrations/`, `tests/`, `tools/`, `docs/` ([README, Estrutura](../../README.md#estrutura-do-projeto)) |
| Código-fonte atualizado | `main` no commit `a2e60f9` (04/12/2026) |
| README com instruções de execução | [README](../../README.md) |
| Documentação técnica | `docs/` |
| Configuração e dependências | `CMakeLists.txt`, `vcpkg.json`, `config.json`, `.github/workflows/ci.yml` |
| Histórico de commits | 47 Pull Requests; 45 de 62 commits no formato `TH-XX tipo: descrição` (Sprint 4) |
| Sem arquivos desnecessários ou sensíveis | `.gitignore`; banco, build e executáveis fora do Git |
| Integrantes e informações gerais | [README, Equipe](../../README.md#equipe) |

## Pendências e próximos passos

- Capturar os prints marcados no Manual do Usuário e nas Sprints. Feito em 04/12/2026.
- Criar a tag `v1.0.0` com o pacote do CI. Feito em 04/12/2026 (Sprint 12).
- Preencher os campos marcados para a equipe.
