# TH-65 — Cronômetro de descanso no "Meu treino"

## Objetivo e integração

Na seção `#meu-treino` (TH-50), cada card de exercício com `descanso_segundos` > 0
ganha o botão "Iniciar descanso", que abre um cronômetro regressivo com o descanso
daquele exercício. A mudança é só de frontend: sem backend, sem rota nova, sem
migration e sem dado salvo no servidor.

- `public/js/meu-treino.js`: botão no card e o cronômetro (estado em memória da página).
- `public/index.html`: painel `#descanso-timer` dentro da seção `#meu-treino`.
- `public/css/style.css`: poucas regras `descanso-timer-*` e `meu-treino-descanso`.
  Os botões reutilizam `btn-primary` e `btn-outline-secondary` e a altura mínima de
  44 px de `#meu-treino .btn`.

## Regras

| Situação | Comportamento |
| --- | --- |
| `descanso_segundos` `null` ou `0` | Sem botão. |
| Início | Painel aparece com o nome do exercício e o tempo em `mm:ss`; o foco vai para o botão principal. |
| Botão principal | "Pausar" ou "Retomar"; depois de zerar, "Repetir descanso". |
| Reiniciar | Volta ao tempo total do exercício e continua contando. |
| Fechar | Esconde o painel, para a contagem e devolve o foco ao botão do card (ou ao "Atualizar", se o card não existir mais). |
| Outro "Iniciar descanso" | Substitui o cronômetro atual. Só um fica ativo. |
| Chegada a zero | Aviso destacado ("Descanso concluído: …"), fundo verde-claro e, se houver suporte, vibração de 200 ms e bip de 880 Hz por 0,25 s. |
| Sair da área ou logout | O cronômetro é fechado. |
| "Atualizar" o treino | O cronômetro continua. |

Minutos acima de 99 aparecem sem corte (`100:00`).

## Tempo

O cronômetro guarda o horário de término (`Date.now()` + duração) e recalcula o
restante a cada 250 ms. Com a aba em segundo plano, o navegador reduz os ticks, mas
o próximo tick mostra o tempo certo e não acumula atraso. Na pausa, o restante é
guardado. Ao retomar, o término é recalculado a partir dele.

## Vibração e som

Os dois são opcionais e protegidos por `try/catch`. Sem `navigator.vibrate`, sem
`AudioContext` ou com erro do navegador, só o aviso visual aparece. O
`AudioContext` é criado (ou retomado) no clique de iniciar ou reiniciar, porque as
políticas de autoplay só liberam áudio a partir de um gesto do usuário. O som é
gerado por um oscilador, sem arquivo externo.

## Acessibilidade e layout

- O tempo grande usa `role="timer"`. O anúncio vai para uma região `aria-live="polite"`
  separada: no início, na pausa, na retomada, no reinício e a cada 30 s. Isso evita
  um anúncio por segundo. A conclusão usa `role="alert"`.
- Mobile (375 px): painel fixo na parte de baixo, na largura toda, com cerca de
  150 px (230 px com o aviso de conclusão). Enquanto ele está aberto, a seção recebe
  240 px de espaço inferior, para que o último card possa rolar para cima dele. Ao
  fechar, o espaço some.
- Desktop (≥ 992 px): cartão de 360 px no canto inferior direito.

## Testes

`tests/meu_treino_interface.py`, bloco 13, usa relógio simulado (`Date.now` e
`setInterval` falsos) e dublês de `navigator.vibrate` e `AudioContext`. Ele cobre:

- botão só com descanso > 0;
- início, com foco, anúncio e um único intervalo;
- contagem e aba em segundo plano (salto de 20 s com um tick só);
- pausa e retomada, com o tempo congelado durante a pausa;
- reinício;
- chegada a zero com aviso, uma vibração, um bip e o intervalo parado, sem repetir
  a vibração e o bip depois;
- "Repetir descanso" e pausa no instante final;
- troca de cronômetro;
- fechar com devolução do foco, saída da área, e "Atualizar" mantendo o cronômetro
  sem chamada extra ao servidor;
- ausência de `vibrate` e de `AudioContext`, APIs que lançam erro, `navigator`
  indefinido e oscilador com falha: só o aviso visual, sem erro.

O bloco 1 agora espera o botão "Iniciar descanso" no card.

Validação desta entrega (build local bloqueado): servidor do pacote
`traininghub-bin-58` com banco temporário (migrations 001–014) em porta livre.

- `meu_treino_interface.py`: 30 verificações HTTP e 538 asserções JS.
- Regressões verdes: `treinos_interface`, `recomendacoes_interface`,
  `minhas_matriculas_interface`, `exercicios_interface`, `matriculas_interface`,
  `planos_interface`, `alunos_interface`, `instrutores_interface`,
  `aluno_instrutor_interface` e `authorization_integration`.
- Verificação visual no Chrome headless, em 375 × 812 e em 1366 × 800: posição
  fixa, sem rolagem horizontal, último card acima do painel, foco, pausa,
  conclusão com vibração registrada, fechar e nenhum erro no console.

## Limites conhecidos

- O cronômetro não sobrevive a recarregar a página ou trocar de área (nada é salvo).
- Em alguns navegadores móveis, com a tela bloqueada, a vibração e o bip podem não
  tocar no instante exato. O tempo exibido continua correto ao voltar.
- iOS Safari não implementa `navigator.vibrate`: lá só há o aviso visual e o bip.
- MINOR da revisão independente, sem correção nesta TH:
  - Com um nome de exercício muito longo, o aviso de conclusão pode passar dos
    240 px reservados e cobrir parte do último card enquanto o painel estiver aberto.
  - Um `descanso_segundos` irreal, perto de 2^63, gera um contador muito largo para
    375 px, porque o backend não tem limite superior.
  - Se o painel for fechado durante um "Atualizar" em andamento, o foco volta para o
    botão "Atualizar", que está desabilitado nesse momento, e acaba no `body`.
