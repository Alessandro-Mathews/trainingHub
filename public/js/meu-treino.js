import { ApiError, getJson, parseId, parseCentavos, videoLink } from './api.js';
import { formatMatriculaDate } from './matriculas.js';

// TH-50: read-only view of the authenticated student's current Treino
// (GET /api/me/treino, TH-46). Internal IDs are validated but never shown.
const element = (id) => document.getElementById(id);
const text = (id, value) => { element(id).textContent = value; };
let context = null;
let initialized = false;
let generation = 0;
let loading = false;
let visited = false;
let ready = false;

const TREINO_KEYS = ['id', 'nome', 'descricao', 'ativo', 'atribuido_em', 'exercicios'];
const ITEM_KEYS = ['id', 'exercicio_id', 'nome', 'descricao', 'grupo_muscular', 'ativo',
  'series', 'repeticoes', 'descanso_segundos', 'ordem'];

function controls() {
  element('meu-treino-panel').setAttribute('aria-busy', String(loading));
  element('refresh-meu-treino').disabled = !context || loading;
  element('retry-meu-treino').disabled = !context || loading;
}

function exactKeys(value, keys) {
  return value !== null && typeof value === 'object' && !Array.isArray(value)
    && Object.keys(value).length === keys.length && keys.every((key) => Object.hasOwn(value, key));
}

const optionalText = (value) => value === null || typeof value === 'string';
const requiredText = (value) => typeof value === 'string' && value.trim() !== '';

function validItem(value) {
  return exactKeys(value, ITEM_KEYS) && parseId(value.id) !== null && parseId(value.exercicio_id) !== null
    && requiredText(value.nome) && optionalText(value.descricao) && requiredText(value.grupo_muscular)
    && typeof value.ativo === 'boolean' && parseId(value.series) !== null && parseId(value.repeticoes) !== null
    && parseId(value.ordem) !== null && (value.descanso_segundos === null || parseCentavos(value.descanso_segundos) !== null);
}

// Returns the treino (or null) when the body matches the TH-46 contract; otherwise undefined.
export function validTreinoResponse(body) {
  if (!exactKeys(body, ['treino'])) return undefined;
  const treino = body.treino;
  if (treino === null) return null;
  if (!exactKeys(treino, TREINO_KEYS) || parseId(treino.id) === null || !requiredText(treino.nome)
    || !optionalText(treino.descricao) || typeof treino.ativo !== 'boolean'
    || formatMatriculaDate(treino.atribuido_em) === 'Data indisponível'
    || !Array.isArray(treino.exercicios) || !treino.exercicios.every(validItem)) return undefined;
  const items = treino.exercicios;
  if (new Set(items.map((item) => item.id)).size !== items.length
    || new Set(items.map((item) => item.ordem)).size !== items.length) return undefined;
  return treino;
}

// Motor convention (docs/TH-52-57): only when EVERY ordem is >= 101 the treino is
// split by day, with dia = ordem / 100. Otherwise it is one list by ordem.
export function groupExercicios(items) {
  const sorted = [...items].sort((a, b) => (BigInt(a.ordem) < BigInt(b.ordem) ? -1 : 1));
  const byDay = sorted.length > 0 && sorted.every((item) => BigInt(item.ordem) >= 101n);
  if (!byDay) return [{ dia: null, items: sorted }];
  const groups = [];
  for (const item of sorted) {
    const dia = String(BigInt(item.ordem) / 100n);
    if (groups.at(-1)?.dia !== dia) groups.push({ dia, items: [] });
    groups.at(-1).items.push(item);
  }
  return groups;
}

function formatDescanso(value) {
  return value === '0' ? 'Sem descanso' : `${value} s`;
}

function detail(list, label, value) {
  const group = document.createElement('div');
  const term = document.createElement('dt');
  const description = document.createElement('dd');
  term.textContent = label;
  description.textContent = value;
  group.append(term, description);
  list.append(group);
}

const feitoControls = new Map(); // item.id → { button, article }

function paintFeito(button, done) {
  button.setAttribute('aria-pressed', String(done));
  button.classList.toggle('is-done', done);
  if (done) { button.textContent = 'Feito ✓'; return; }
  const icon = document.createElement('span');
  icon.className = 'th-icon icon-check';
  icon.setAttribute('aria-hidden', 'true');
  button.replaceChildren(icon, 'Marcar como feito');
}

const seriesFeitas = new Map(); // item.id → séries concluídas nesta página

function paintSerie(id) {
  const control = feitoControls.get(id);
  if (!control) return;
  const total = Number.isSafeInteger(control.total) && control.total > 0 ? control.total : 1;
  // Exercício marcado como feito direto conta como todas as séries concluídas.
  const done = checklist?.feitos?.has(id) ? total : Math.min(seriesFeitas.get(id) ?? 0, total);
  const icon = document.createElement('span');
  icon.className = 'th-icon icon-check';
  icon.setAttribute('aria-hidden', 'true');
  control.serie.replaceChildren(icon, done >= total ? `${total} de ${total} séries` : `Concluir série ${done + 1} de ${total}`);
  control.serie.dataset.done = String(done >= total);
}

function concluirSerie(item, button, next) {
  const control = feitoControls.get(item.id);
  if (!control || button.disabled) return;
  if (context) currentChecklist(); // a page open past midnight restarts the series count first
  const total = Number.isSafeInteger(control.total) && control.total > 0 ? control.total : 1;
  const done = Math.min((seriesFeitas.get(item.id) ?? 0) + 1, total);
  seriesFeitas.set(item.id, done);
  if (done === total) toggleFeito(item.id, true);
  else paintChecklist();
  const label = done === total ? `Série ${done} de ${total} concluída · exercício feito` : `Série ${done} de ${total} concluída · próxima: ${done + 1}`;
  // The last series disables its own button: focus goes to "Feito ✓" of the same card instead.
  const origin = done === total ? control.button : button;
  if (item.descanso_segundos !== null && item.descanso_segundos !== '0') startTimer(item.nome, item.descanso_segundos, origin, next, label);
  else if (done === total) (focusable(origin) ? origin : element('meu-treino-progresso')).focus();
}

function card(item, position, total, headingLevel, next = null) {
  const entry = document.createElement('li');
  const article = document.createElement('article');
  article.className = 'minha-matricula-card meu-treino-card';
  const badge = document.createElement('span');
  badge.className = 'neutral-badge';
  badge.textContent = `${position}º de ${total}`;
  const title = document.createElement(headingLevel);
  title.textContent = item.nome;
  title.id = `meu-treino-item-${item.id}`;
  article.append(badge, title);
  if (!item.ativo) {
    const notice = document.createElement('p');
    notice.className = 'meu-treino-notice';
    notice.textContent = 'Exercício desativado no catálogo da academia.';
    article.append(notice);
  }
  if (item.descricao !== null && item.descricao.trim() !== '') {
    const description = document.createElement('p');
    description.className = 'meu-treino-description';
    description.textContent = item.descricao;
    article.append(description);
  }
  const fields = document.createElement('dl');
  detail(fields, 'Grupo muscular', item.grupo_muscular);
  detail(fields, 'Séries × repetições', `${item.series} × ${item.repeticoes}`);
  if (item.descanso_segundos !== null) detail(fields, 'Descanso', formatDescanso(item.descanso_segundos));
  article.append(fields);
  // TH-66: ações do card numa linha (vídeo e descanso) e, abaixo, o botão "Marcar como feito"
  // (checklist da TH-67, só neste dispositivo). O botão do descanso continua o primeiro <button>.
  const actions = document.createElement('div');
  actions.className = 'meu-treino-actions';
  actions.append(videoLink(item.nome, 'btn btn-outline-secondary btn-sm exercicio-video'));
  if (item.descanso_segundos !== null && item.descanso_segundos !== '0') {
    const start = document.createElement('button');
    start.type = 'button';
    start.className = 'btn btn-outline-secondary btn-sm meu-treino-descanso';
    const icon = document.createElement('span');
    icon.className = 'th-icon icon-relogio';
    icon.setAttribute('aria-hidden', 'true');
    start.append(icon, 'Iniciar descanso');
    start.setAttribute('aria-label', `Iniciar descanso de ${item.descanso_segundos} segundos: ${item.nome}`);
    start.addEventListener('click', () => startTimer(item.nome, item.descanso_segundos, start, next));
    actions.append(start);
  }
  // TH-66: séries. "Concluir série" inicia o descanso (quando há descanso) e, na última série,
  // marca o exercício como feito. A contagem fica só na memória desta página.
  const serie = document.createElement('button');
  serie.type = 'button';
  serie.className = 'btn btn-primary btn-sm meu-treino-serie';
  serie.dataset.serie = item.id;
  serie.setAttribute('aria-describedby', `meu-treino-item-${item.id}`);
  serie.addEventListener('click', () => concluirSerie(item, serie, next));
  actions.append(serie);
  const feito = document.createElement('button');
  feito.type = 'button';
  feito.className = 'btn meu-treino-feito';
  feito.dataset.item = item.id;
  feito.setAttribute('aria-describedby', title.id);
  paintFeito(feito, false);
  feito.addEventListener('click', () => toggleFeito(item.id, feito.getAttribute('aria-pressed') !== 'true'));
  feitoControls.set(item.id, { button: feito, article, serie, total: Number(item.series) });
  paintSerie(item.id);
  article.append(actions, feito);
  entry.append(article);
  return entry;
}

// TH-67: daily checklist. Stored in localStorage under user + treino + local date, so a new
// day starts empty; older days of the same user are removed. Storage failures (private mode,
// quota, blocked storage) fall back to memory only. Nothing is sent to the server.
const STORAGE_PREFIX = 'traininghub:meu-treino:';
// TH-66: treino dividido por dias. O checklist vale só para o dia escolhido; a escolha e o último
// dia concluído ficam em outra chave (por usuário + treino), que não é apagada na virada da data.
const DIA_PREFIX = 'traininghub:meu-treino-dia:';
let checklist = null; // { key, treinoId, dia, ids, feitos: Set, concluido, persistent }
let currentTreino = null;
let dias = []; // ["1", "2", ...] ou [] para lista simples
let diaEscolhido = null;
let diaItems = new Map(); // dia → Set(item.id)

export function hoje(now = new Date(Date.now())) {
  return `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, '0')}-${String(now.getDate()).padStart(2, '0')}`;
}

export function checklistKey(userId, treinoId, day = hoje(), dia = null) {
  return dia === null ? `${STORAGE_PREFIX}${userId}:${treinoId}:${day}` : `${STORAGE_PREFIX}${userId}:${treinoId}:dia${dia}:${day}`;
}

export function diaKey(userId, treinoId) {
  return `${DIA_PREFIX}${userId}:${treinoId}`;
}

function readDiaPref(treinoId) {
  try {
    const saved = JSON.parse(storage()?.getItem(diaKey(context.userId, treinoId)) ?? 'null');
    return saved && typeof saved === 'object' ? saved : {};
  } catch { return {}; }
}

function saveDiaPref(treinoId, patch) {
  try {
    const store = storage();
    if (store) store.setItem(diaKey(context.userId, treinoId), JSON.stringify({ ...readDiaPref(treinoId), ...patch }));
  } catch { /* só memória */ }
}

// Padrão: o dia escolhido hoje; senão, o dia seguinte ao último concluído neste dispositivo; senão, o 1º.
export function diaPadrao(lista, pref, today = hoje()) {
  if (lista.length === 0) return null;
  if (pref.data === today && lista.includes(pref.escolhido)) return pref.escolhido;
  const last = lista.indexOf(pref.ultimoConcluido);
  return last === -1 ? lista[0] : lista[(last + 1) % lista.length];
}

function storage() {
  try { return globalThis.localStorage ?? null; } catch { return null; }
}

function readChecklist(treino) {
  const key = checklistKey(context.userId, treino.id, hoje(), diaEscolhido);
  const ids = diaEscolhido === null ? new Set(treino.exercicios.map((item) => item.id)) : new Set(diaItems.get(diaEscolhido));
  const state = { key, treinoId: treino.id, dia: diaEscolhido, ids, feitos: new Set(), concluido: false, persistent: true };
  const store = storage();
  if (!store) { state.persistent = false; return state; }
  try {
    const userPrefix = `${STORAGE_PREFIX}${context.userId}:`;
    const stale = [];
    for (let index = 0; index < store.length; index++) {
      const name = store.key(index);
      if (name?.startsWith(userPrefix) && !name.endsWith(`:${key.split(':').at(-1)}`)) stale.push(name);
    }
    for (const name of stale) store.removeItem(name);
    const saved = JSON.parse(store.getItem(key) ?? 'null');
    if (saved && Array.isArray(saved.feitos) && typeof saved.concluido === 'boolean') {
      for (const id of saved.feitos) if (typeof id === 'string' && ids.has(id)) state.feitos.add(id);
      state.concluido = saved.concluido;
    }
  } catch { state.persistent = false; }
  return state;
}

function saveChecklist() {
  const store = storage();
  if (!store) { checklist.persistent = false; return; }
  try {
    store.setItem(checklist.key, JSON.stringify({ feitos: [...checklist.feitos], concluido: checklist.concluido }));
    checklist.persistent = true;
  } catch { checklist.persistent = false; }
}

function paintChecklist() {
  const box = element('meu-treino-checklist');
  if (!checklist || checklist.ids.size === 0) { box.hidden = true; return; }
  box.hidden = false;
  const total = checklist.ids.size;
  const feitos = checklist.feitos.size;
  const exercicios = (n) => (n === 1 ? 'exercício' : 'exercícios');
  if (checklist.dia === null) {
    text('meu-treino-progresso', checklist.concluido
      ? `Treino do dia concluído: ${feitos} de ${total} ${total === 1 ? 'exercício marcado' : 'exercícios marcados'}.`
      : `${feitos} de ${total} ${total === 1 ? 'exercício feito' : 'exercícios feitos'} hoje.`);
  } else {
    text('meu-treino-progresso', checklist.concluido
      ? `Dia ${checklist.dia} concluído: ${feitos} de ${total} ${total === 1 ? 'exercício marcado' : 'exercícios marcados'}.`
      : `${feitos} de ${total} ${exercicios(total)} do Dia ${checklist.dia} ${total === 1 ? 'feito' : 'feitos'} hoje.`);
  }
  const concluir = element('meu-treino-concluir');
  concluir.textContent = checklist.concluido ? 'Reabrir treino do dia' : 'Concluir treino do dia';
  text('meu-treino-armazenamento', checklist.persistent
    ? 'Progresso salvo neste dispositivo. Ele recomeça no dia seguinte.'
    : 'Não foi possível salvar neste dispositivo: o progresso vale só enquanto esta página estiver aberta.');
  for (const [id, { button, article }] of feitoControls) {
    const inDay = checklist.ids.has(id);
    const done = inDay && checklist.feitos.has(id);
    paintFeito(button, done);
    button.disabled = checklist.concluido || !inDay;
    article.classList.toggle('is-feito', done);
    paintSerie(id);
    const control = feitoControls.get(id);
    control.serie.disabled = checklist.concluido || !inDay || control.serie.dataset.done === 'true';
  }
  paintDias();
}

// Seletor do dia (chips) e dias recolhidos/atenuados. Só em treino dividido por dias.
function paintDias() {
  const chips = element('meu-treino-dias');
  chips.hidden = dias.length === 0;
  for (const chip of chips.querySelectorAll('button')) {
    chip.setAttribute('aria-pressed', String(chip.dataset.dia === diaEscolhido));
  }
  for (const wrapper of element('meu-treino-exercicios').querySelectorAll('div')) {
    if (wrapper.dataset.dia === undefined) continue;
    const other = wrapper.dataset.dia !== diaEscolhido;
    wrapper.classList.toggle('is-other-day', other);
    const toggle = [...wrapper.querySelectorAll('button')].find((node) => node.dataset.action === 'dia-toggle');
    const list = wrapper.querySelectorAll('ul')[0];
    if (!toggle || !list) continue;
    toggle.hidden = !other;
    if (!other) { list.hidden = false; continue; }
    list.hidden = toggle.getAttribute('aria-expanded') !== 'true';
  }
}

function renderDias() {
  const chips = element('meu-treino-dias');
  const buttons = dias.map((dia) => {
    const chip = document.createElement('button');
    chip.type = 'button';
    chip.className = 'dia-chip';
    chip.dataset.dia = dia;
    chip.textContent = `Dia ${dia}`;
    chip.addEventListener('click', () => selectDia(dia));
    return chip;
  });
  chips.replaceChildren(...buttons);
}

function selectDia(dia) {
  if (!context || !currentTreino || !dias.includes(dia) || dia === diaEscolhido) return;
  diaEscolhido = dia;
  saveDiaPref(currentTreino.id, { escolhido: dia, data: hoje() });
  checklist = readChecklist(currentTreino);
  paintChecklist();
}

// A page left open past midnight starts the new day empty.
function currentChecklist() {
  if (checklist && checklist.key !== checklistKey(context.userId, checklist.treinoId, hoje(), checklist.dia)) {
    checklist = { ...checklist, key: checklistKey(context.userId, checklist.treinoId, hoje(), checklist.dia), feitos: new Set(),
      concluido: false, persistent: true };
    seriesFeitas.clear();
  }
  return checklist;
}

function toggleFeito(id, done) {
  if (!context || !currentChecklist() || checklist.concluido || !checklist.ids.has(id)) { paintChecklist(); return; }
  if (done) checklist.feitos.add(id);
  else { checklist.feitos.delete(id); seriesFeitas.delete(id); }
  saveChecklist();
  paintChecklist();
}

function toggleConcluido() {
  if (!context || !currentChecklist()) return;
  checklist.concluido = !checklist.concluido;
  saveChecklist();
  if (checklist.dia !== null) {
    const pref = readDiaPref(checklist.treinoId);
    // Concluir também fixa o dia de hoje: voltar à tela no mesmo dia mostra o dia concluído.
    if (checklist.concluido) saveDiaPref(checklist.treinoId, { ultimoConcluido: checklist.dia, escolhido: checklist.dia, data: hoje() });
    else if (pref.ultimoConcluido === checklist.dia) saveDiaPref(checklist.treinoId, { ultimoConcluido: null });
  }
  paintChecklist();
  celebrate(checklist.concluido);
  element('meu-treino-progresso').focus();
}

// Comemoração discreta (confete em CSS, cerca de 2 s). Decorativa: o texto do progresso já anuncia.
let celebration = null;
function celebrate(on) {
  const box = element('meu-treino-celebracao');
  clearTimeout(celebration);
  box.classList.remove('is-on');
  box.hidden = !on;
  if (!on) return;
  void box.offsetWidth; // reinicia a animação
  box.classList.add('is-on');
  celebration = setTimeout(() => { box.hidden = true; box.classList.remove('is-on'); }, 2200);
}

// TH-65: rest countdown. One timer at a time; it lives only in this page (nothing is sent
// to the server). The remaining time is always derived from the end instant (Date.now()
// based), so a throttled background tab never accumulates delay.
const TICK_MS = 250;
const ANNOUNCE_EVERY_S = 30;
const ADJUST_MS = 30000;
const MAX_REMAINING_MS = 3600000;
const WARNING_MS = 10000; // TH-66: últimos 10 s em âmbar.
let timer = null;
let audio = null;

export function formatTimer(totalSeconds) {
  const minutes = Math.floor(totalSeconds / 60);
  const seconds = totalSeconds % 60;
  return `${String(minutes).padStart(2, '0')}:${String(seconds).padStart(2, '0')}`;
}

function remainingMs() {
  if (!timer) return 0;
  return timer.paused || timer.finished ? timer.remaining : Math.max(0, timer.endsAt - Date.now());
}

function announce(text) { element('descanso-timer-status').textContent = text; }

function spoken(totalSeconds) {
  const minutes = Math.floor(totalSeconds / 60);
  const seconds = totalSeconds % 60;
  const parts = [];
  if (minutes > 0) parts.push(`${minutes} ${minutes === 1 ? 'minuto' : 'minutos'}`);
  if (seconds > 0 || minutes === 0) parts.push(`${seconds} ${seconds === 1 ? 'segundo' : 'segundos'}`);
  return parts.join(' e ');
}

function stopTicking() {
  if (timer?.interval !== null && timer?.interval !== undefined) clearInterval(timer.interval);
  if (timer) timer.interval = null;
}

function startTicking() {
  stopTicking();
  timer.interval = setInterval(tick, TICK_MS);
}

function paintTimer() {
  const left = remainingMs();
  const seconds = Math.ceil(left / 1000);
  element('descanso-timer-display').textContent = formatTimer(seconds);
  // TH-66: anel de progresso (decorativo; o tempo continua no texto). `span` é a maior duração
  // desde o último início, para o +30 s não passar de uma volta.
  timer.span = Math.max(timer.span || 0, left);
  const fraction = timer.span > 0 ? left / timer.span : 0;
  element('descanso-timer-ring').setAttribute('stroke-dashoffset', String(Math.round((1 - fraction) * 1000) / 10));
  element('descanso-timer').classList.toggle('is-warning', !timer.finished && left > 0 && left <= WARNING_MS);
  const toggle = element('descanso-timer-toggle');
  toggle.textContent = timer.finished ? 'Repetir descanso' : timer.paused ? 'Retomar' : 'Pausar';
  toggle.setAttribute('aria-label', timer.finished ? 'Repetir descanso' : timer.paused ? 'Retomar descanso' : 'Pausar descanso');
  adjustable('descanso-timer-minus', !timer.finished && left > 0);
  adjustable('descanso-timer-plus', left < MAX_REMAINING_MS);
  return seconds;
}

// A button that becomes disabled while focused would drop focus to <body>: move it to the main button first.
function adjustable(id, enabled) {
  const control = element(id);
  if (!enabled && document.activeElement === control) element('descanso-timer-toggle').focus();
  control.disabled = !enabled;
}

// Optional feedback: any missing API or browser refusal is ignored (visual notice only).
function vibrate() {
  try { if (typeof navigator !== 'undefined' && typeof navigator.vibrate === 'function') navigator.vibrate(200); } catch { /* sem suporte */ }
}

function prepareAudio() {
  try {
    if (!audio) {
      const AudioContext = globalThis.AudioContext || globalThis.webkitAudioContext;
      if (typeof AudioContext !== 'function') return;
      audio = new AudioContext();
    }
    // Created/resumed inside the click so autoplay policies allow the beep later.
    if (audio.state === 'suspended') audio.resume()?.catch?.(() => {});
  } catch { audio = null; }
}

function beep(frequency = 880, length = 0.25) {
  try {
    if (!audio) return;
    const oscillator = audio.createOscillator();
    const gain = audio.createGain();
    oscillator.type = 'sine';
    oscillator.frequency.value = frequency;
    gain.gain.value = 0.2;
    oscillator.connect(gain);
    gain.connect(audio.destination);
    oscillator.start();
    oscillator.stop(audio.currentTime + length);
  } catch { /* sem suporte */ }
}

function finish() {
  stopTicking();
  timer.finished = true;
  timer.paused = false;
  timer.remaining = 0;
  paintTimer();
  element('descanso-timer').classList.add('is-finished');
  element('descanso-timer-alert').textContent = `Descanso concluído: ${timer.nome}. Hora da próxima série.`;
  announce('');
  vibrate();
  beep();
}

function tick() {
  if (!timer || timer.paused || timer.finished) return;
  if (remainingMs() <= 0) { finish(); return; }
  const seconds = paintTimer();
  if (seconds !== timer.lastSecond) {
    timer.lastSecond = seconds;
    if (seconds >= 1 && seconds <= 3) beep(660, 0.08); // TH-66: tique nos 3 últimos segundos
    if (seconds % ANNOUNCE_EVERY_S === 0) announce(`Restam ${spoken(seconds)}.`);
  }
}

function run(durationMs) {
  timer.paused = timer.finished = false;
  timer.endsAt = Date.now() + durationMs;
  timer.lastSecond = Math.ceil(durationMs / 1000);
  element('descanso-timer').classList.remove('is-finished');
  element('descanso-timer-alert').textContent = '';
  paintTimer();
  startTicking();
}

function startTimer(nome, descanso, origin, next = null, serie = '') {
  closeTimer(false);
  prepareAudio();
  const duration = Number(descanso) * 1000;
  timer = { nome, duration, endsAt: 0, remaining: duration, paused: false, finished: false,
    interval: null, lastSecond: null, origin, span: duration };
  element('descanso-timer-exercicio').textContent = nome;
  element('descanso-timer-proximo').textContent = next ? `A seguir: ${next}` : 'Último exercício desta lista.';
  element('descanso-timer-serie').textContent = serie;
  element('descanso-timer').hidden = false;
  element('meu-treino').classList.add('has-descanso-timer');
  run(duration);
  announce(`${serie ? `${serie}. ` : ''}Descanso de ${spoken(Math.ceil(duration / 1000))} iniciado: ${nome}.`);
  element('descanso-timer-toggle').focus();
}

function toggleTimer() {
  if (!timer) return;
  if (timer.finished) { restartTimer(); return; }
  if (timer.paused) {
    run(timer.remaining);
    announce(`Descanso retomado. Restam ${spoken(Math.ceil(timer.remaining / 1000))}.`);
    return;
  }
  timer.remaining = remainingMs();
  timer.paused = true;
  stopTicking();
  if (timer.remaining <= 0) { finish(); return; }
  paintTimer();
  announce(`Descanso pausado. Restam ${spoken(Math.ceil(timer.remaining / 1000))}.`);
}

// TH-66: −30 s / +30 s. Moves the end instant (or the paused remainder), clamped to
// [0, 1 h]. Reaching 0 finishes the rest; +30 s after it finished starts a 30 s rest.
function adjustTimer(deltaMs) {
  if (!timer) return;
  if (timer.finished) {
    if (deltaMs <= 0) return;
    timer.span = ADJUST_MS;
    run(ADJUST_MS);
    announce(`Descanso estendido. Restam ${spoken(ADJUST_MS / 1000)}.`);
    return;
  }
  const next = Math.min(MAX_REMAINING_MS, Math.max(0, remainingMs() + deltaMs));
  if (timer.paused) timer.remaining = next;
  else timer.endsAt = Date.now() + next;
  if (next <= 0) { finish(); return; }
  timer.lastSecond = paintTimer();
  announce(`Descanso ajustado. Restam ${spoken(timer.lastSecond)}.`);
}

function restartTimer() {
  if (!timer) return;
  prepareAudio();
  timer.span = timer.duration;
  run(timer.duration);
  announce(`Descanso reiniciado: ${spoken(Math.ceil(timer.duration / 1000))}.`);
  element('descanso-timer-toggle').focus();
}

// Disabled or collapsed (another day, concluded day) controls cannot take focus.
function focusable(node) {
  return !!node?.isConnected && !node.disabled && !node.closest?.('[hidden]');
}

function closeTimer(restoreFocus = true) {
  if (!timer) return;
  const origin = timer.origin;
  stopTicking();
  timer = null;
  element('descanso-timer').hidden = true;
  element('descanso-timer').classList.remove('is-finished', 'is-warning');
  element('meu-treino').classList.remove('has-descanso-timer');
  element('descanso-timer-alert').textContent = '';
  announce('');
  if (restoreFocus) {
    const fallback = element('meu-treino-checklist').hidden ? element('refresh-meu-treino') : element('meu-treino-progresso');
    (focusable(origin) ? origin : fallback).focus();
  }
}

function render(treino) {
  const content = element('meu-treino-content');
  currentTreino = treino;
  feitoControls.clear();
  seriesFeitas.clear();
  const groups = treino === null || treino.exercicios.length === 0 ? [] : groupExercicios(treino.exercicios);
  dias = groups.length > 0 && groups[0].dia !== null ? groups.map((group) => group.dia) : [];
  diaItems = new Map(groups.filter((group) => group.dia !== null).map((group) => [group.dia, group.items.map((item) => item.id)]));
  diaEscolhido = treino === null ? null : diaPadrao(dias, readDiaPref(treino.id));
  renderDias();
  checklist = treino === null ? null : readChecklist(treino);
  celebrate(false);
  if (treino === null) {
    paintChecklist();
    content.hidden = true;
    element('meu-treino-summary').replaceChildren();
    element('meu-treino-exercicios').replaceChildren();
    element('meu-treino-name').textContent = 'Seu treino atual';
    element('meu-treino-state').hidden = false;
    element('meu-treino-state').textContent = 'Você ainda não tem um treino atribuído. Procure seu instrutor.';
    element('meu-treino-count').textContent = 'Sem treino';
    element('meu-treino-feedback').textContent = 'Você ainda não tem um treino atribuído.';
    return;
  }
  element('meu-treino-name').textContent = treino.nome;
  const summary = document.createDocumentFragment();
  if (!treino.ativo) {
    const notice = document.createElement('p');
    notice.className = 'meu-treino-notice';
    notice.textContent = 'Este treino foi desativado pela academia, mas continua atribuído a você.';
    summary.append(notice);
  }
  if (treino.descricao !== null && treino.descricao.trim() !== '') {
    const description = document.createElement('p');
    description.className = 'meu-treino-description';
    description.textContent = treino.descricao;
    summary.append(description);
  }
  const assigned = document.createElement('p');
  assigned.className = 'meu-treino-assigned';
  assigned.textContent = `Atribuído em ${formatMatriculaDate(treino.atribuido_em)}`;
  summary.append(assigned);
  element('meu-treino-summary').replaceChildren(summary);

  const total = treino.exercicios.length;
  const blocks = document.createDocumentFragment();
  if (total === 0) {
    const empty = document.createElement('p');
    empty.className = 'list-state';
    empty.textContent = 'Este treino ainda não tem exercícios.';
    blocks.append(empty);
  } else {
    for (const group of groups) {
      const wrapper = document.createElement('div');
      wrapper.className = 'meu-treino-day';
      const list = document.createElement('ul');
      list.className = 'minhas-matriculas-grid';
      if (group.dia !== null) {
        wrapper.dataset.dia = group.dia;
        const header = document.createElement('div');
        header.className = 'meu-treino-day-header';
        const heading = document.createElement('h3');
        heading.textContent = `Dia ${group.dia}`;
        list.id = `meu-treino-dia-${group.dia}`;
        const toggle = document.createElement('button');
        toggle.type = 'button';
        toggle.className = 'btn btn-link btn-sm meu-treino-day-toggle';
        toggle.dataset.action = 'dia-toggle';
        toggle.setAttribute('aria-controls', list.id);
        toggle.setAttribute('aria-expanded', 'false');
        toggle.textContent = 'Mostrar exercícios';
        toggle.setAttribute('aria-label', `Mostrar exercícios do Dia ${group.dia}`);
        toggle.addEventListener('click', () => {
          const open = toggle.getAttribute('aria-expanded') !== 'true';
          toggle.setAttribute('aria-expanded', String(open));
          toggle.textContent = open ? 'Ocultar exercícios' : 'Mostrar exercícios';
          toggle.setAttribute('aria-label', `${toggle.textContent} do Dia ${group.dia}`);
          paintDias();
        });
        header.append(heading, toggle);
        wrapper.append(header);
        list.setAttribute('aria-label', `Exercícios do dia ${group.dia}`);
      } else {
        list.setAttribute('aria-label', 'Exercícios na ordem de execução');
      }
      group.items.forEach((item, index) => list.append(card(item, index + 1, group.items.length, group.dia === null ? 'h3' : 'h4',
        group.items[index + 1]?.nome ?? null)));
      wrapper.append(list);
      blocks.append(wrapper);
    }
  }
  element('meu-treino-exercicios').replaceChildren(blocks);
  paintChecklist();
  element('meu-treino-state').hidden = true;
  content.hidden = false;
  element('meu-treino-count').textContent = `${total} ${total === 1 ? 'exercício' : 'exercícios'}`;
  element('meu-treino-feedback').textContent = 'Treino atualizado. Data e horário em UTC.';
}

function showError(error) {
  const messages = {
    0: 'Não foi possível conectar ao TrainingHub. A conexão pode ter expirado. Tente novamente.',
    400: 'Não foi possível consultar seu treino. Tente atualizar a consulta.',
    403: 'Esta área está disponível somente para alunos com acesso autorizado.',
    404: 'Seu cadastro de aluno está indisponível. Procure a administração.',
    500: 'Não foi possível consultar seu treino no servidor. Tente novamente.',
    502: 'Resposta incompatível do servidor. Tente novamente.',
  };
  element('meu-treino-state').hidden = true;
  element('meu-treino-content').hidden = true;
  element('meu-treino-error').hidden = false;
  element('meu-treino-error-title').textContent = error.status === 403 ? 'Área indisponível'
    : error.status === 404 ? 'Cadastro de aluno indisponível' : 'Não foi possível carregar seu treino.';
  element('meu-treino-error-message').textContent = messages[error.status] || 'Não foi possível consultar seu treino. Tente novamente.';
  element('meu-treino-count').textContent = 'Indisponível';
}

function clearContent() {
  checklist = null;
  currentTreino = null;
  feitoControls.clear();
  element('meu-treino-checklist').hidden = true;
  element('meu-treino-content').hidden = true;
  element('meu-treino-summary').replaceChildren();
  element('meu-treino-exercicios').replaceChildren();
  element('meu-treino-name').textContent = 'Seu treino atual';
}

export async function loadMeuTreino() {
  if (!context) return;
  const actor = context;
  const token = ++generation;
  loading = visited = true;
  ready = false;
  clearContent();
  element('meu-treino-error').hidden = true;
  element('meu-treino-state').hidden = false;
  element('meu-treino-feedback').textContent = '';
  element('meu-treino-count').textContent = 'Consultando';
  const spinner = document.createElement('span');
  spinner.className = 'spinner-border spinner-border-sm';
  spinner.setAttribute('aria-hidden', 'true');
  const message = document.createElement('p');
  message.textContent = 'Carregando seu treino...';
  element('meu-treino-state').replaceChildren(spinner, message);
  controls();
  try {
    const body = await getJson('/api/me/treino');
    if (token !== generation || context !== actor) return;
    const treino = validTreinoResponse(body);
    if (treino === undefined) throw new ApiError(502);
    render(treino);
    ready = true;
  } catch (error) {
    if (token !== generation || context !== actor) return;
    if (error.status === 401) {
      resetMeuTreino();
      element('authenticated-app').hidden = true;
      location.replace('/login.html');
      return;
    }
    showError(error);
  } finally {
    if (token === generation && context === actor) { loading = false; controls(); }
  }
}

export function visitMeuTreino() { if (context && !loading && (!visited || !ready)) return loadMeuTreino(); }

export function leaveMeuTreino() {
  generation++;
  loading = visited = ready = false;
  if (!initialized) return;
  closeTimer(false);
  clearContent();
  element('meu-treino-feedback').textContent = '';
  controls();
}

export function resetMeuTreino() {
  context = null;
  leaveMeuTreino();
  if (!initialized) return;
  element('meu-treino-error').hidden = true;
  element('meu-treino-state').hidden = false;
  element('meu-treino-state').textContent = 'Acesse esta seção para consultar seu treino.';
  element('meu-treino-count').textContent = 'Não consultado';
}

export function initMeuTreino(authContext) {
  resetMeuTreino();
  context = authContext?.role === 'ALUNO' ? authContext : null;
  if (!initialized) {
    initialized = true;
    element('refresh-meu-treino').addEventListener('click', loadMeuTreino);
    element('retry-meu-treino').addEventListener('click', loadMeuTreino);
    element('meu-treino-concluir').addEventListener('click', toggleConcluido);
    element('descanso-timer-toggle').addEventListener('click', toggleTimer);
    element('descanso-timer-restart').addEventListener('click', restartTimer);
    element('descanso-timer-minus').addEventListener('click', () => adjustTimer(-ADJUST_MS));
    element('descanso-timer-plus').addEventListener('click', () => adjustTimer(ADJUST_MS));
    element('descanso-timer-close').addEventListener('click', () => closeTimer());
  }
  controls();
}
