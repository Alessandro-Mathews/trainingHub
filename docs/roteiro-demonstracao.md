# Roteiro de demonstração — TrainingHub

Roteiro da apresentação ao vivo (cerca de 10 minutos). Segue os mesmos blocos do
vídeo 16:9 ([Sprint 12, "Planejamento dos vídeos"](entrega/sprint-12.md#planejamento-dos-vídeos)),
para que vídeo e banca contem a mesma história. A demonstração usa um banco novo, com
os dados de demonstração. **Nunca use o banco de desenvolvimento.**

## Preparação (na véspera)

### 1. Banco e dados

Siga o [Início rápido do README](../README.md#início-rápido-sem-compilar) numa pasta
só para a demonstração, por exemplo `C:\TrainingHub-demo`:

1. Extraia o pacote da versão final em `C:\TrainingHub-demo`: o anexo da release
   `v1.0.0` ou, até ela existir, o artefato do CI da `main`.
2. Crie o banco com `tools\inicializar_banco.py`:
   - academia "Academia Demo";
   - ADMIN `admin@exemplo.com`.
3. Suba o servidor e entre como ADMIN.
4. Pela tela **Instrutores**, crie `instrutor@exemplo.com`.
5. Pela tela **Alunos**, crie `aluno@exemplo.com` e defina o instrutor responsável.
6. Importe os dados, com o servidor no ar:
   `python tools\importar_dados.py tools\dados-demo.json --url http://127.0.0.1:8080 --academia-id 1 --email admin@exemplo.com`.
   A importação cria:
   - 33 exercícios e 3 planos;
   - 2 treinos;
   - a restrição de **Ombros** (lesão) do aluno;
   - a atribuição do "Treino A — Iniciante".
7. Pela tela **Matrículas**, matricule o aluno no plano "Mensal".
8. Pare o servidor (Ctrl+C) e copie o banco:
   `data\traininghub.db` → `data\traininghub-demo-pronto.db`. Essa cópia é o plano B.

Senhas: use as mesmas nos três usuários e anote-as fora do material projetado.

### 2. Máquina e navegador

- [ ] Servidor iniciado em `C:\TrainingHub-demo` e <http://127.0.0.1:8080> abrindo.
- [ ] Três janelas, ou perfis, do navegador, cada uma já no login:
  - ADMIN;
  - INSTRUTOR;
  - ALUNO, com a janela estreita (DevTools em 390 px) para simular o celular.

  O cookie de sessão é único por perfil de navegador. Uma janela anônima serve como
  segunda sessão.
- [ ] Zoom 100%, notificações desligadas, sem favoritos nem extensões visíveis.
- [ ] Abas auxiliares abertas:
  - `/inicio.html`;
  - o diagrama de camadas do [Manual Técnico](manual-tecnico.md#visão-geral-da-arquitetura);
  - a última execução verde do CI no GitHub Actions.
- [ ] Vídeo 16:9 gravado, no computador e num pendrive (plano B).

## Roteiro (cerca de 10 min)

| # | Tempo | Bloco | Quem | Perfil / tela | O que fazer | O que dizer |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | 0:00–0:40 | Abertura | Alessandro | `/inicio.html` | Mostrar a página de apresentação | Projeto, grupo, integrantes; "Sua evolução em um só lugar". |
| 2 | 0:40–1:40 | Problema | Eduardo | `/inicio.html`, seção "O problema" | Rolar até o problema | Fichas e cadastros espalhados; restrições do aluno esquecidas; aluno sem lugar único para o treino. |
| 3 | 1:40–2:40 | Solução e perfis | Eduardo | Login | Entrar como ADMIN e mostrar o Dashboard (contadores e Panorama) e o menu | Uma aplicação, quatro perfis. Cada perfil vê no menu só o que pode usar, e o servidor confere cada pedido de novo. |
| 4 | 2:40–4:00 | Arquitetura | Luis Gabriel | Diagrama do Manual Técnico | Mostrar o diagrama de camadas | Controller → Service → Repository → SQLite; sessão de servidor; cada academia isolada (recurso de outra academia responde 404); autorização no servidor, duas vezes. |
| 5 | 4:00–4:50 | Tecnologias e qualidade | Gabryella | Aba do GitHub Actions | Mostrar a execução verde | C++20, Drogon, SQLite, Argon2, Bootstrap local; 11 testes CTest e 32 suítes Python a cada PR; pacote Windows gerado pelo CI. |
| 6 | 4:50–6:30 | Gestão | Victhor | ADMIN | Ver o roteiro do bloco 6 abaixo | Fluxo da academia, do cadastro ao treino montado. |
| 7 | 6:30–8:40 | Motor de recomendação | Alessandro | INSTRUTOR, tela Recomendações | Ver o roteiro do bloco 7 abaixo | Filtro, combinações, pontuação, seleção; o instrutor decide. |
| 8 | 8:40–9:20 | Área do aluno | Gabryella | ALUNO, janela estreita | Ver o roteiro do bloco 8 abaixo | O resultado chega ao aluno. |
| 9 | 9:20–9:50 | Encerramento | Luis Gabriel (com todos) | `/inicio.html` | Voltar à página de apresentação | Resumo, trabalhos futuros ([roadmap](limitacoes-e-roadmap.md#roadmap)), agradecimento. |

### Bloco 6 — Gestão (ADMIN)

1. **Alunos:** mostrar a coluna **Instrutor** do aluno de demonstração e o botão
   **Trocar**.
2. **Instrutores:** mostrar a lista.
3. **Planos:**
   - mostrar os 3 planos e a contagem de alunos ativos por plano;
   - dizer: "o plano não é apagado, é desativado, para preservar o histórico".
4. **Matrículas:**
   - mostrar a matrícula do aluno;
   - dizer: "a matrícula guarda uma cópia do plano contratado; mudar o preço do plano
     não altera contratos antigos".
5. **Exercícios:**
   - filtrar por grupo;
   - clicar em **▶ Vídeo** num exercício: abre uma busca no YouTube em nova aba
     (precisa de internet).
6. **Treinos:** abrir o "Treino ABC — 3 dias" e mostrar a composição dividida por dia.

### Bloco 7 — Motor de recomendação (INSTRUTOR)

1. Entrar como INSTRUTOR. Abrir **Recomendações** → **Nova recomendação**.
2. Escolher o aluno de demonstração, com 3 dias por semana e 4 exercícios por dia, sem
   grupos-alvo. Clicar em **Gerar rascunho**.
3. No rascunho, mostrar e dizer:
   - **a restrição de Ombros:** nenhum exercício de Ombros aparece. "O filtro remove os
     grupos com restrição ativa antes de qualquer cálculo";
   - **a divisão por dia e a pontuação:** "O motor testa todas as divisões equilibradas
     dos grupos em dias. No pior caso são 17.325. Cada uma recebe uma nota por cobertura,
     preenchimento, equilíbrio, sinergia e recuperação. Vence a maior. O resultado é
     determinístico: a mesma entrada dá sempre o mesmo treino";
   - **o aviso:** a falta de restrições cadastradas não garante segurança, e por isso o
     instrutor revisa.
4. Ajustar um item no modal (por exemplo, trocar as repetições). Mostrar que a lista de
   troca só oferece exercícios ativos fora dos grupos restritos. O servidor também
   recusaria um exercício de Ombros enviado direto pela API.
5. **Aprovar**, com o nome "Treino recomendado — demonstração". Mostrar o status
   **Aprovada**: "a aprovação cria o treino e o atribui ao aluno, numa única operação".
6. Opcional, se houver tempo: gerar outro rascunho e mostrar **Excluir rascunho**, ou
   rejeitar com motivo.

### Bloco 8 — Área do aluno (ALUNO)

1. Entrar como ALUNO na janela estreita.
2. **Meu treino:**
   - o treino aprovado, com os chips **Dia 1 · Dia 2 · Dia 3**;
   - tocar em **Concluir série 1 de 3** num exercício: o descanso começa sozinho;
   - marcar outro exercício com **Marcar como feito** e mostrar o progresso do dia;
   - no cronômetro, mostrar **−30 s** / **+30 s**, o anel de progresso e "A seguir: …";
     ao terminar, ele avisa por vibração e som.
3. **Minhas matrículas:** a matrícula ativa.
4. Dizer: "o menu do aluno só tem a área dele; e o servidor bloqueia a área
   administrativa mesmo que alguém tente o endereço".

## Perguntas prováveis da banca

| Pergunta | Resposta curta | Onde mostrar |
| --- | --- | --- |
| Como garantem que uma academia não vê a outra? | A academia vem da sessão, e cada SQL repete o filtro. Recurso de outra academia responde 404, testado nos dois sentidos. | [Manual Técnico, Multi-tenancy](manual-tecnico.md#multi-tenancy); `tests/fluxos_integrados.py` |
| Por que não JWT? | A sessão no servidor pode ser invalidada na hora, no logout ou na desativação, e o cookie é HttpOnly. | [Manual Técnico, Autenticação](manual-tecnico.md#autenticação) |
| O motor é "inteligência artificial"? | Não. É uma busca exaustiva com pontuação explícita, determinística e explicável. | [Manual Técnico, Motor](manual-tecnico.md#motor-de-recomendação) |
| E se o motor sugerir algo perigoso? | Nada é aplicado sem aprovação do instrutor. O servidor bloqueia exercício de grupo restrito também no ajuste e na aprovação. | Bloco 7, passo 4 |
| Onde se cadastram as restrições? | Pela API (ADMIN ou GESTOR) ou pela importação JSON. Ainda não há tela própria. | [Limitações](limitacoes-e-roadmap.md#limitações-conhecidas) |
| Qual a complexidade? | No pior caso, 11 grupos em 5 dias, 17.325 combinações de custo O(D × E). | [Manual Técnico, Complexidade](manual-tecnico.md#complexidade) |
| O que falta para uso real? | HTTPS, PostgreSQL, LGPD, autocadastro e recuperação de senha. | [Limitações e roadmap](limitacoes-e-roadmap.md) |

## Plano B

| Problema | Ação |
| --- | --- |
| Servidor não sobe (porta ocupada) | Fechar o outro processo `traininghub.exe` no Gerenciador de Tarefas, ou mudar a porta em `config.json` e reabrir as janelas. |
| Banco em estado estranho (rascunho a mais, dado apagado) | Parar o servidor, copiar `traininghub-demo-pronto.db` sobre `traininghub.db` e subir de novo (cerca de 30 s). |
| Sessão expirada (30 min sem uso) | Entrar de novo; os dados não se perdem. |
| Motor responde "grupos insuficientes" | Reduzir os dias por semana, ou tirar os grupos-alvo. |
| Computador ou projetor falha | Exibir o vídeo 16:9 gravado (pendrive) e narrar por cima. |
| Sem tempo | Pular o passo 6 do bloco 7 e os passos 2 a 4 do bloco 6; manter o motor e a área do aluno. |
