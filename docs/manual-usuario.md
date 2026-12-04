# Manual do Usuário — TrainingHub

*Sua evolução em um só lugar.*

## 1. Apresentação

O TrainingHub é um sistema para academias. Ele reúne num só lugar:

- o cadastro de alunos e instrutores;
- os planos e as matrículas;
- o catálogo de exercícios e os treinos;
- as recomendações de treino, que o sistema sugere e o instrutor aprova;
- a área do aluno, onde ele vê o treino e as matrículas pelo celular.

Este manual explica, passo a passo, como usar cada tela. Os prints foram feitos em
04/12/2026 com os dados de demonstração (`tools/dados-demo.json`). Nomes, e-mails e
valores são fictícios.

## 2. Para quem é

| Perfil | Quem é | O que faz no sistema |
| --- | --- | --- |
| **Administrador (ADMIN)** | Dono ou responsável pelo sistema na academia | Tudo o que o Gestor faz. Também pode cadastrar gestores, mas só pela API: nesta versão não há tela de usuários. |
| **Gestor (GESTOR)** | Recepção, coordenação ou gerência | Cadastra alunos e instrutores, planos, matrículas e exercícios; monta treinos; gera e aprova recomendações. |
| **Instrutor (INSTRUTOR)** | Professor da academia | Consulta exercícios e treinos; cria e altera os próprios treinos; gera e aprova recomendações para os seus alunos. |
| **Aluno (ALUNO)** | Cliente da academia | Vê o próprio treino e as próprias matrículas. |

Cada pessoa só vê os dados da própria academia.

## 3. Acesso

### 3.1 Endereço

Abra o navegador (Chrome, Edge ou Firefox) no endereço informado pela academia. Na
instalação local, o endereço é <http://127.0.0.1:8080>.

A página de apresentação (`/inicio.html`) mostra o que o TrainingHub faz e tem o botão
para entrar.

![Página de apresentação](img/manual-inicio.png)

### 3.2 Entrar (login)

1. Preencha os três campos:
   - **Código da academia:** o número que a academia informou, por exemplo `1`;
   - **E-mail:** o e-mail cadastrado para você;
   - **Senha:** a senha que você recebeu.
2. Clique em **Entrar**.

![Tela de login](img/manual-login.png)

Se aparecer "Não foi possível entrar. Verifique suas credenciais.", confira os três
campos. Por segurança, o sistema não diz qual deles está errado.

### 3.3 Sair (logout)

Clique em **Sair**, no topo da tela. Use sempre esse botão em computadores
compartilhados.

A sessão também termina sozinha depois de **30 minutos sem uso**. Nesse caso, aparece
"Sua sessão não está disponível. Entre novamente." Basta entrar de novo; nada do que
foi salvo se perde.

### 3.4 Navegação

- **No computador:** o menu fica à esquerda.
- **No celular:** toque no botão de menu, no topo, para abrir a lista de telas.
- O título da tela atual aparece no topo.
- Itens com "Em breve" (Usuários e Perfis) ainda não estão disponíveis.

Cada perfil vê no menu só as telas que pode usar:

| Perfil | Menu |
| --- | --- |
| Administrador | Dashboard, Academias, Alunos, Instrutores, Planos, Matrículas, Exercícios, Treinos, Recomendações |
| Gestor | Os mesmos, sem Academias |
| Instrutor | Dashboard, Exercícios, Treinos, Recomendações |
| Aluno | Minhas matrículas, Meu treino |

Se alguém abrir pelo endereço uma tela fora do seu menu, o sistema volta ao Dashboard
(ou, para o Aluno, a Minhas matrículas).

![Menu e Dashboard](img/manual-dashboard.png)

## 4. Dashboard

É a primeira tela da área administrativa. Ela mostra:

- **Saudação** com o seu nome (Administrador e Gestor).
- **Contadores:**
  - alunos (para o Instrutor, só os vinculados a ele);
  - exercícios;
  - treinos;
  - recomendações em rascunho;
  - academias, só para o Administrador.
- **Atalhos** para as telas mais usadas pelo seu perfil.
- **Panorama:**
  - recomendações por situação;
  - alunos ativos por plano, só para Administrador e Gestor.
- **Saúde do sistema:** se o servidor e o banco de dados estão respondendo.

Se um contador mostrar "—" e "Indisponível no momento", atualize a página. Se o
servidor ou o banco aparecerem como "Indisponível", avise o responsável técnico.

## 5. Administrador e Gestor

### 5.1 Alunos

Lista as contas de aluno da academia, com o nome, o e-mail, a situação da conta, se
ela já tem o cadastro de aluno concluído e o **instrutor** atual (ou "Sem instrutor").

![Lista de alunos](img/manual-alunos.png)

**Cadastrar um aluno**

1. Clique em **Cadastrar aluno**.
2. Em "Como deseja cadastrar?", escolha uma opção:
   - **Criar nova conta:** preencha nome, e-mail e **senha inicial**;
   - **Vincular usuário existente:** escolha uma conta de aluno que ainda não tenha
     cadastro.
3. Clique em **Cadastrar aluno**.
4. Entregue ao aluno o código da academia, o e-mail e a senha inicial.

Se o cadastro for interrompido entre a criação da conta e a do aluno, o sistema
oferece **Tentar concluir cadastro do aluno**. Use esse botão em vez de começar de novo.

**Editar** — clique em **Editar** na linha do aluno, altere o nome ou o e-mail e
clique em **Salvar alterações**.

**Desativar ou reativar** — abra o menu **⋯** da linha e escolha **Desativar** ou
**Ativar**. O aluno
desativado não consegue entrar, mas o histórico dele é mantido. O sistema não apaga
cadastros.

**Instrutor responsável**

1. Na coluna **Instrutor**, clique em **Vincular** (aluno sem instrutor) ou **Trocar**.
2. Escolha o instrutor e clique em **Definir instrutor** (ou **Alterar instrutor**).

Cada aluno tem no máximo um instrutor responsável. Entre os instrutores, só esse gera
recomendações para ele.

![Definir instrutor responsável](img/manual-aluno-instrutor.png)

### 5.2 Instrutores

Funciona como a tela de Alunos:

- **Cadastrar instrutor:** criando conta nova ou vinculando uma existente;
- **Editar:** nome e e-mail;
- **Desativar conta** / **Ativar conta**.

Você não pode desativar a sua própria conta.

![Lista de instrutores](img/manual-instrutores.png)

### 5.3 Planos

Lista os planos com nome, valor, duração, situação e o número de **alunos ativos** em
cada um.

![Lista de planos](img/manual-planos.png)

**Criar ou editar um plano**

1. Clique em **Novo plano**, ou em **Editar** na linha do plano.
2. Preencha:
   - **Nome:** não pode repetir o de outro plano;
   - **Descrição:** opcional;
   - **Valor:** em reais, por exemplo `99,90`;
   - **Duração:** em dias, por exemplo `30`.
3. Salve.

**Desativar** — um plano desativado não aceita novas matrículas. As matrículas já
feitas continuam valendo.

### 5.4 Matrículas

Lista as matrículas com aluno, plano contratado, valor, início, fim e situação:

- **ATIVA:** dentro da vigência;
- **INATIVA:** vencida;
- **CANCELADA:** cancelada antes do fim.

![Lista de matrículas](img/manual-matriculas.png)

**Nova matrícula**

1. Clique em **Nova matrícula**.
2. Escolha o aluno e o plano. Só aparecem alunos e planos ativos.
3. Clique em **Criar matrícula**.

A matrícula começa na hora e guarda uma cópia do nome, do valor e da duração do plano.
Se o plano mudar depois, a matrícula não muda.

**Cancelar** — clique em **Cancelar matrícula** e confirme. Só matrículas ativas podem
ser canceladas. O cancelamento fica registrado com a data.

### 5.5 Exercícios

É o catálogo de exercícios da academia. Cada exercício tem nome, grupo muscular e
descrição.

![Catálogo de exercícios](img/manual-exercicios.png)

- **Buscar e filtrar:**
  - por nome;
  - por grupo muscular;
  - por situação (ativos ou inativos).

  **Limpar filtros** volta à lista completa.
- **Novo exercício** / **Editar:**
  - informe o nome, que não pode repetir;
  - escolha o grupo muscular entre os 11 da lista;
  - a descrição é opcional.
- **Desativar:**
  - o exercício sai das novas escolhas;
  - continua visível nos treinos que já o usam.
- **▶ Vídeo:** abre, numa nova aba, uma busca de vídeos com o nome do exercício.

Grupos musculares: Peitoral, Costas, Ombros, Bíceps, Tríceps, Antebraços, Abdômen,
Quadríceps, Posteriores de coxa, Glúteos e Panturrilhas.

### 5.6 Treinos

Lista os treinos da academia, com nome, descrição e situação.

![Lista de treinos](img/manual-treinos.png)

**Criar um treino**

1. Clique em **Novo treino**.
2. Informe o nome e, se quiser, uma descrição.
3. Clique em **Criar treino**.

**Montar o treino** — clique em **Montar** (ou **Ver exercícios**) na linha do treino.

1. Clique em **Adicionar exercício**.
2. Preencha:
   - o exercício (só aparecem os ativos);
   - as séries e as repetições;
   - o descanso, em segundos (opcional);
   - a ordem.
3. Clique em **Adicionar ao treino**.

Na lista do treino:

- **↑ Subir** e **↓ Descer** trocam a ordem dos exercícios;
- **Editar** muda a prescrição;
- **Remover** tira o exercício do treino, depois de confirmar.

O mesmo exercício não pode aparecer duas vezes no treino, e duas linhas não podem ter
a mesma ordem.

![Montagem do treino](img/manual-treino-montar.png)

**Treinos divididos por dia** — quando as ordens seguem o padrão 101, 102… (dia 1),
201, 202… (dia 2), o treino aparece separado em "Dia 1", "Dia 2" e assim por diante.
Os treinos gerados por recomendação já vêm assim.

**Desativar** — um treino desativado não pode ser escolhido para novos alunos. Quem já
o tem continua vendo.

### 5.7 Recomendações

O sistema sugere uma divisão semanal de treino para um aluno. Ele:

- respeita as restrições cadastradas do aluno (por exemplo, uma lesão no ombro);
- distribui os grupos musculares pelos dias;
- escolhe a melhor combinação por uma pontuação.

A sugestão vira um **rascunho**. Nada chega ao aluno sem que alguém aprove.

![Lista de recomendações](img/manual-recomendacoes.png)

**Gerar um rascunho**

1. Clique em **Nova recomendação**.
2. Escolha o aluno. Abaixo do campo aparecem os grupos com restrição ativa, que serão
   excluídos.
3. Informe os **dias por semana** (1 a 6) e os **exercícios por dia** (1 a 10).
4. Opcional: marque os **grupos-alvo**. Nenhum marcado significa todos.
5. Clique em **Gerar rascunho**.

Se não houver exercícios suficientes, o sistema explica o motivo e não cria nada.
Exemplos: todos os grupos escolhidos têm restrição, ou há menos grupos do que dias.

![Nova recomendação](img/manual-recomendacao-nova.png)

**Revisar e ajustar**

1. Na lista, clique em **Revisar** (rascunhos) ou **Ver** (decididas). O filtro
   **Status** separa rascunhos, aprovadas e rejeitadas.
2. O rascunho mostra:
   - os parâmetros e a pontuação;
   - os grupos restritos do aluno;
   - os exercícios separados por dia.
3. Para mudar um exercício, clique em **Ajustar**:
   - troque o exercício, as séries, as repetições, o descanso ou o dia;
   - a lista de troca só mostra exercícios ativos e fora dos grupos restritos;
   - clique em **Salvar ajuste**.
4. Para tirar um exercício, clique em **Remover** e confirme.

Se algum dia ficar sem exercícios, o sistema avisa.

![Rascunho por dia e ajuste](img/manual-recomendacao-rascunho.png)

**Decidir**

- **Aprovar:**
  - dê um nome ao treino (opcional) e confirme;
  - o sistema cria o treino, com os mesmos exercícios e dias;
  - o treino passa a ser o **treino atual** do aluno, no lugar do anterior.
- **Rejeitar:** escreva o motivo (opcional) e confirme. O motivo fica em destaque na
  recomendação.
- **Excluir rascunho:** apaga o rascunho, depois de confirmar. Só rascunhos podem ser
  excluídos.

Aprovadas e rejeitadas ficam guardadas, com quem decidiu e quando. Elas não podem mais
ser alteradas.

![Recomendação aprovada](img/manual-recomendacao-aprovada.png)

> **Importante:** quando o aluno não tem restrições cadastradas, isso **não**
> significa que todos os exercícios são seguros para ele. Revise sempre o rascunho.

### 5.8 Restrições do aluno

As restrições (lesões, condições ou limitações por grupo muscular) são cadastradas
pelo Administrador ou pelo Gestor. Nesta versão, isso é feito pela importação de
dados ou pela API, pelo responsável técnico. A tela de Recomendações mostra os grupos
restritos de cada aluno.

## 6. Instrutor

O menu do Instrutor tem Dashboard, Exercícios, Treinos e Recomendações. Nessas telas,
ele tem estes limites:

| Tela | O que o Instrutor pode fazer |
| --- | --- |
| Dashboard | Contadores dos seus alunos vinculados, exercícios, treinos e rascunhos; atalhos. |
| Exercícios | Consultar o catálogo e usar "▶ Vídeo". |
| Treinos | Ver todos os treinos da academia. Criar treinos, dos quais fica responsável. Editar, montar e desativar **só os seus**. Nos treinos de outros, os botões de alteração não aparecem. |
| Recomendações | Gerar, ajustar, aprovar, rejeitar e excluir rascunhos **só para os alunos vinculados a ele**. O treino aprovado fica sob a responsabilidade dele. |
| Alunos, Instrutores, Planos, Matrículas, Academias | Não aparecem no menu; o servidor também recusa o acesso. |

As restrições aparecem para o Instrutor só como grupo muscular e categoria, sem a
descrição.

## 7. Aluno

### 7.1 Meu treino

Mostra o **treino atual**: nome, descrição, data de atribuição e exercícios.

![Meu treino no celular](img/manual-meu-treino.png)

- **Escolher o dia:** se o treino for dividido por dia, toque em **Dia 1**, **Dia 2**
  etc. no topo.
  - O sistema já sugere o dia seguinte ao último que você concluiu neste aparelho.
  - Os outros dias ficam recolhidos; **Mostrar exercícios** abre a lista deles.
- **Exercício:** cada cartão mostra:
  - o grupo muscular;
  - as séries × repetições;
  - o descanso;
  - o botão **▶ Vídeo**.
- **Séries:** toque em **Concluir série 1 de 3** ao terminar cada série. O botão:
  - conta a série;
  - inicia o descanso, se houver;
  - na última série, marca o exercício como feito.
- **Checklist do dia:**
  - **Marcar como feito** marca o exercício inteiro; ele vira **Feito ✓**, em verde;
  - o topo mostra quantos exercícios do dia já foram feitos;
  - no fim, toque em **Concluir treino do dia**;
  - **Reabrir treino do dia** desfaz a conclusão.
- **Cronômetro de descanso:**
  - toque em **Iniciar descanso** no exercício, ou conclua uma série;
  - o tempo do descanso daquele exercício começa a contar, com um anel de progresso;
  - o painel mostra o próximo exercício ("A seguir: …");
  - **−30 s** e **+30 s** ajustam o tempo;
  - use **Pausar** / **Retomar**, **Reiniciar** ou **Fechar**;
  - nos últimos 10 s, o anel fica âmbar;
  - ao terminar, o celular vibra e toca um aviso, quando o aparelho permite.

![Cronômetro de descanso](img/manual-cronometro.png)

O checklist e o dia escolhido ficam **guardados só neste aparelho e navegador**, e o
checklist recomeça a cada dia. A contagem de séries vale só enquanto a página está
aberta. O instrutor não vê o checklist.

Mensagens que podem aparecer:

| Mensagem | O que significa |
| --- | --- |
| "Você ainda não tem um treino atribuído. Procure seu instrutor." | Nenhum treino foi atribuído ainda. |
| "Este treino foi desativado pela academia, mas continua atribuído a você." | O treino continua valendo até o instrutor trocar. |
| "Exercício desativado no catálogo da academia." | Aquele exercício saiu do catálogo; fale com o instrutor. |

### 7.2 Minhas matrículas

Mostra as suas matrículas, com:

- o plano contratado, o valor e a duração;
- o início e o fim;
- a situação (ativa, inativa ou cancelada) e, se for o caso, a data do cancelamento.

![Minhas matrículas](img/manual-minhas-matriculas.png)

## 8. Mensagens e validações comuns

| Mensagem (ou parecida) | Causa | O que fazer |
| --- | --- | --- |
| "Não foi possível entrar. Verifique suas credenciais." | Código da academia, e-mail ou senha errados, ou conta desativada | Confira os dados; se persistir, procure a administração. |
| "Sua sessão não está disponível. Entre novamente." | 30 minutos sem uso, ou saída em outra aba | Entre de novo. |
| "Sua conta não tem permissão para esta operação." / "Sem permissão" | O seu perfil não pode usar essa função | Peça a quem tem o perfil adequado. |
| "Conflito nos dados. O e-mail ou cadastro pode já existir." | E-mail já usado na academia | Use outro e-mail ou procure o cadastro existente. |
| "Confira se já existe plano com esse nome" / "... exercício com esse nome" | Nome repetido | Escolha outro nome. |
| "Conflito: este exercício já está no treino ou a ordem já está ocupada." | Exercício ou ordem repetidos no treino | Mude a ordem ou escolha outro exercício. |
| "Os dados mudaram. Atualize antes de tentar novamente." | Outra pessoa alterou o mesmo registro | Clique em **Atualizar** e repita. |
| "Você não pode desativar a própria conta." | Tentativa de autodesativação | Peça a outro Administrador ou Gestor. |
| "Aluno não disponível: inexistente ou sem vínculo com você." | O aluno não está vinculado ao Instrutor | Peça ao Gestor para definir você como instrutor responsável. |
| "Ajuste recusado..." / "Aprovação recusada..." | Exercício inativo ou de grupo restrito, ou o aluno ficou inativo | Leia a mensagem, atualize a tela e ajuste o rascunho. |
| "Não foi possível conectar ao TrainingHub." | Servidor fora do ar ou sem rede | Tente de novo; se persistir, avise o responsável técnico. |

Validações dos formulários:

- **Campos obrigatórios:** a tela avisa antes de enviar, por exemplo "Informe um nome."
  ou "Informe um e-mail válido.".
- **Valores em reais:** sem separador de milhar e com até duas casas, por exemplo
  `1500,00`.
- **Números inteiros:** séries, repetições, ordem, dias e duração precisam ser inteiros
  positivos. O descanso pode ser 0.
- O servidor confere tudo de novo. Mesmo que a tela aceite, ele recusa dados inválidos
  e mostra uma mensagem.
