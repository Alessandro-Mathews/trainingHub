# Limitações conhecidas e roadmap — TrainingHub

Este documento registra o que a versão final **não** faz, ou faz de forma limitada, e
o caminho proposto para levar o TrainingHub de projeto acadêmico a produto. Cada
limitação foi conferida no código da branch `main`.

## Limitações conhecidas

### Implantação e infraestrutura

| Limitação | Situação atual | Evidência | Consequência |
| --- | --- | --- | --- |
| Execução só local | O servidor escuta em `127.0.0.1:8080`, sem HTTPS. Não existe ambiente publicado. | `config.json` | Uso em rede exige um proxy HTTPS na frente e a troca do endereço. |
| Build só no Windows com MSYS2 | O CMake, o vcpkg (`x64-mingw-dynamic`) e o CI miram Windows + MSYS2 UCRT64. O MSYS2 às vezes falha com erro de *fork*. | `.github/workflows/ci.yml`; README, "Problema conhecido" | Quem não compila usa o pacote do CI. |
| SQLite com uma conexão | `connection_number: 1`, de propósito: serializa as transações de escrita. | `config.json`; TH-52-57 | Adequado a uma academia; não escala para muitas academias com muito acesso simultâneo. |
| Migrations manuais | O servidor não aplica nem versiona o esquema. Banco novo: `tools/inicializar_banco.py`. Banco existente: aplicação manual. | [Manual Técnico](manual-tecnico.md#aplicação-manual-num-banco-existente) | Risco de esquecer uma migration ao atualizar. |
| Logs parciais | Só a inicialização, o login e erros de alguns pontos (academias, health, perfis) usam `LOG_*`. Não há trilha de auditoria de quem alterou o quê. As tabelas guardam só alguns autores: restrições e decisões de recomendação. | `grep LOG_ src/` | Investigar um incidente depende do banco, não de logs. |
| Sem backup automático | O banco é um arquivo; a cópia é manual. | — | Perda de dados se o arquivo se corromper sem cópia. |

### Segurança e privacidade

| Limitação | Situação atual | Consequência |
| --- | --- | --- |
| Sem limite de tentativas de login | `AuthService` não conta falhas nem bloqueia por tempo. | Senhas fracas ficam expostas a tentativa e erro, se o servidor for exposto. |
| Cookie sem `Secure` | O cookie `JSESSIONID` é `HttpOnly` e `SameSite=Strict`, mas sem `Secure`, porque não há HTTPS. | Fora de `localhost`, a sessão trafegaria em claro. |
| Sem troca nem recuperação de senha | A senha é definida na criação do usuário. `PUT /api/usuarios/{id}` altera só nome e e-mail. | Uma senha esquecida exige intervenção no banco. |
| Dados de saúde e LGPD | As restrições guardam lesões e condições (dado pessoal sensível). Há controle de acesso: o INSTRUTOR não vê a descrição. Não há consentimento registrado, política de privacidade, exportação nem eliminação a pedido do titular. | Uso real exige adequação à LGPD antes de cadastrar dados de alunos de verdade. |

### Funcionalidades

| Limitação | Situação atual |
| --- | --- |
| Sem tela de restrições | As restrições existem na API (TH-47) e na importação JSON. A interface só as exibe na tela de Recomendações. |
| Sem telas de Usuários e Perfis | O menu mostra os dois itens como "Em breve". A edição de nome e e-mail, a criação e o status de usuários funcionam pela API e pelas telas de Alunos e Instrutores. |
| Sem tela de atribuição manual de treino | `PUT /api/alunos/{id}/treino` (TH-46) não tem tela. Pela interface, o treino chega ao aluno pela aprovação de uma recomendação; fora dela, pela API ou pela importação JSON. |
| Sem cadastro de academia | A primeira academia é criada por `tools/inicializar_banco.py`. A API só lista a academia da sessão. Não há autocadastro. |
| Sem exportação | Não há exportação para CSV ou PDF dos cadastros e relatórios. A importação JSON existe (`tools/importar_dados.py`). |
| Relatórios simples | O Dashboard (TH-66) mostra contadores, recomendações por situação e alunos ativos por plano. Não há relatórios por período, comparativos nem exportação. |
| Progresso do treino só no aparelho | O checklist do dia e o dia escolhido em Meu treino ficam no `localStorage` do navegador. A contagem de séries vale só enquanto a página está aberta. Nada vai ao servidor, nem para o instrutor. |
| Treino atual sem histórico | `aluno_treino` guarda só o treino atual. Ao atribuir outro, o anterior deixa de constar para o aluno. As recomendações aprovadas ficam registradas. |
| Um instrutor por aluno | O vínculo é N:1 opcional. |
| "▶ Vídeo" depende do YouTube | O botão abre uma busca pelo nome do exercício; não há vídeo próprio. |

### Motor de recomendação

| Limitação | Detalhe |
| --- | --- |
| Critérios só na prévia | O detalhamento da pontuação (cobertura, preenchimento, equilíbrio, sinergia, recuperação) sai só em `POST .../recomendacao-treino`. O rascunho guarda só a pontuação total, e a interface não mostra a prévia. |
| Prescrição fixa | Todo exercício sugerido vem com 3 × 12 e 60 s de descanso. O instrutor ajusta no rascunho. |
| Cada grupo em um só dia | Não há divisões em que um grupo se repete na semana (por exemplo, pernas duas vezes). |
| Ordem dos dias por heurística | A ordem dos dias é gulosa, não otimizada. |
| Filtro pelo grupo principal | A restrição exclui o grupo principal do exercício; músculos secundários não são considerados. |
| Escolha dos exercícios por id | Dentro de um grupo, vence o exercício de menor id, sem considerar nível do aluno, equipamento ou preferência. |

### Documentação e processo

- O repositório começou em 30/09/2026, depois dos prazos das Sprints 1 a 4. A
  documentação dessas Sprints foi reconstruída depois (ver
  [docs/entrega](entrega/README.md)).

## Roadmap

O roadmap tem três fases. Cada uma só começa com a anterior estável.

```mermaid
flowchart LR
  f1["Fase 1<br/>Piloto assistido"] --> f2["Fase 2<br/>Base SaaS"] --> f3["Fase 3<br/>Engajamento e monetização"]
```

### Fase 1 — Piloto assistido

Objetivo: uma academia real usando o sistema, com a equipe por perto.

- Instalação local na academia, com backup diário do arquivo do banco.
- Telas que faltam: restrições do aluno, usuários e perfis.
- Troca de senha pelo próprio usuário e redefinição pelo ADMIN.
- Limite de tentativas de login.
- Termo de consentimento para os dados de saúde.
- Coleta de feedback de instrutores e alunos, para priorizar a Fase 2.

### Fase 2 — Base SaaS

Objetivo: várias academias, sem instalação local.

- **Autocadastro** da academia (com o primeiro ADMIN) e do aluno, por convite.
- **E-mail de confirmação** e recuperação de senha por e-mail.
- **LGPD:** política de privacidade, consentimento registrado, exportação e eliminação
  dos dados a pedido do titular, encarregado definido.
- **PostgreSQL** no lugar do SQLite, com conexões em pool e migrations versionadas e
  aplicadas automaticamente.
- **Deploy com HTTPS**, cookie `Secure`, build Linux em contêiner e backups automáticos.
- **Exportação** de cadastros e relatórios (CSV e PDF).
- **Log de auditoria**: quem alterou o quê e quando, para cadastros, matrículas, treinos
  e restrições.

### Fase 3 — Engajamento e monetização

Objetivo: dar ao aluno motivos para voltar e à academia, uma fonte de receita.

- **Histórico de treinos no servidor**: o checklist sai do aparelho e vira registro.
- **Estatísticas** de frequência e evolução, para o aluno e o instrutor.
- **Ranking** mensal por frequência, com brindes da academia.
- **Eventos e avisos** da academia, com notificações.
- **Vídeos próprios** de execução por exercício, no lugar da busca externa.
- **Pagamentos e renovação** das matrículas, com cobrança recorrente.
- Motor de recomendação com prescrição por nível do aluno, grupos repetidos na semana
  e músculos secundários nas restrições.
