import { ApiError, getJson, parseId, parseCentavos } from './api.js';
import { formatMatriculaDate } from './matriculas.js';

// TH-50: read-only view of the authenticated student's current Treino
// (GET /api/me/treino, TH-46). Internal IDs are validated but never shown.
const element = (id) => document.getElementById(id);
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

function card(item, position, total, headingLevel) {
  const entry = document.createElement('li');
  const article = document.createElement('article');
  article.className = 'minha-matricula-card meu-treino-card';
  const badge = document.createElement('span');
  badge.className = 'neutral-badge';
  badge.textContent = `${position}º de ${total}`;
  const title = document.createElement(headingLevel);
  title.textContent = item.nome;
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
  entry.append(article);
  return entry;
}

function render(treino) {
  const content = element('meu-treino-content');
  if (treino === null) {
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
    for (const group of groupExercicios(treino.exercicios)) {
      const wrapper = document.createElement('div');
      wrapper.className = 'meu-treino-day';
      const list = document.createElement('ul');
      list.className = 'minhas-matriculas-grid';
      if (group.dia !== null) {
        const heading = document.createElement('h3');
        heading.textContent = `Dia ${group.dia}`;
        wrapper.append(heading);
        list.setAttribute('aria-label', `Exercícios do dia ${group.dia}`);
      } else {
        list.setAttribute('aria-label', 'Exercícios na ordem de execução');
      }
      group.items.forEach((item, index) => list.append(card(item, index + 1, group.items.length, group.dia === null ? 'h3' : 'h4')));
      wrapper.append(list);
      blocks.append(wrapper);
    }
  }
  element('meu-treino-exercicios').replaceChildren(blocks);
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
  }
  controls();
}
