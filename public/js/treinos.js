import { ApiError, getJson, postJson, putJson, deleteJson, parseId, parseCentavos } from './api.js';
import { groupExercicios } from './meu-treino.js';
import { GRUPOS } from './exercicios.js';

// TH-49: list, create and edit Treinos (TH-44) and build their composition (TH-45)
// with the catalog of Exercícios (TH-43). The API is the authority for every rule;
// this module only hides actions and explains the answers.
const element = (id) => document.getElementById(id);
const text = (id, value) => { element(id).textContent = value; };
const MAX_INT64 = 9223372036854775807n;
const OWN_ONLY = 'Você só pode alterar treinos sob sua responsabilidade.';
const UNCERTAIN = 'Não foi possível confirmar o resultado da operação. Ela pode ter sido concluída. Confira os dados antes de tentar novamente.';

let context = null;
let initialized = false;
let generation = 0;
let visited = false;
let loading = false;
let writing = false;
let ready = false;
let treinos = new Map();
let form = null;          // { id|null, original } while the treino form is open
let compose = null;       // { treino, items, catalog, ready, editing, confirming }

// ---------- permissions ----------

function staff() { return ['ADMIN', 'GESTOR', 'INSTRUTOR'].includes(context?.role); }

// Progressive ownership: when /api/auth/me carries instrutorId (TH-58), INSTRUTOR only sees
// actions on own treinos. Without the field, actions are shown and 403/404 are explained.
function ownershipKnown() { return context?.role === 'INSTRUTOR' && Object.hasOwn(context, 'instrutorId'); }

export function canManage(treino) {
  if (context?.role === 'ADMIN' || context?.role === 'GESTOR') return true;
  if (context?.role !== 'INSTRUTOR') return false;
  if (!ownershipKnown()) return true;
  return context.instrutorId !== null && treino.responsavel_instrutor_id === context.instrutorId;
}

// ---------- validation ----------

function exactKeys(value, count) {
  return value !== null && typeof value === 'object' && !Array.isArray(value) && Object.keys(value).length === count;
}

function validTreino(value) {
  return exactKeys(value, 7) && parseId(value.id) !== null && value.academia_id === context.academiaId
    && typeof value.nome === 'string' && (value.descricao === null || typeof value.descricao === 'string')
    && (value.responsavel_instrutor_id === null || parseId(value.responsavel_instrutor_id) !== null)
    && typeof value.ativo === 'boolean' && typeof value.criado_em === 'string';
}

function validItem(value, treinoId) {
  return exactKeys(value, 8) && parseId(value.id) !== null && value.treino_id === treinoId
    && parseId(value.exercicio_id) !== null && parseId(value.series) !== null && parseId(value.repeticoes) !== null
    && (value.descanso_segundos === null || parseCentavos(value.descanso_segundos) !== null)
    && parseId(value.ordem) !== null && typeof value.criado_em === 'string';
}

function validExercicio(value) {
  return exactKeys(value, 7) && parseId(value.id) !== null && typeof value.nome === 'string'
    && typeof value.grupo_muscular === 'string' && typeof value.ativo === 'boolean';
}

// ---------- messages ----------

function treinoError(error) {
  if ((error.status === 403 || error.status === 404) && context?.role === 'INSTRUTOR') return OWN_ONLY;
  return ({ 0: 'Não foi possível conectar ao TrainingHub.',
    400: 'Confira o nome do treino.',
    403: 'Sua conta não tem permissão para gerenciar treinos.',
    404: 'Treino não disponível. Atualize a listagem.',
    409: 'Conflito ao salvar o treino. Atualize a listagem e tente novamente.',
    502: 'Resposta incompatível do servidor.' })[error.status] || 'Não foi possível concluir a operação no servidor.';
}

function itemError(error) {
  if ((error.status === 403 || error.status === 404) && context?.role === 'INSTRUTOR') return OWN_ONLY;
  return ({ 0: 'Não foi possível conectar ao TrainingHub.',
    400: 'Confira séries, repetições, descanso e ordem. Exercícios inativos não podem ser adicionados.',
    403: 'Sua conta não tem permissão para alterar este treino.',
    404: 'Treino, item ou exercício não disponível. Atualize a composição.',
    409: 'Conflito: este exercício já está no treino ou a ordem já está ocupada.',
    502: 'Resposta incompatível do servidor.' })[error.status] || 'Não foi possível concluir a operação no servidor.';
}

const uncertain = (error) => error.status === 0 || error.status >= 500;

function sessionExpired(error) {
  if (error.status !== 401) return false;
  generation++;
  context = null;
  writing = loading = false;
  element('authenticated-app').hidden = true;
  location.replace('/login.html');
  return true;
}

// ---------- small DOM helpers ----------

function button(label, action, className = 'btn btn-outline-secondary') {
  const result = document.createElement('button');
  result.type = 'button';
  result.className = className;
  result.textContent = label;
  result.addEventListener('click', action);
  return result;
}

function cell(label, value) {
  const td = document.createElement('td');
  const caption = document.createElement('span');
  caption.className = 'planos-mobile-label';
  caption.setAttribute('aria-hidden', 'true');
  caption.textContent = label;
  const content = document.createElement('span');
  content.textContent = value;
  td.append(caption, content);
  return td;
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

export function normalizar(value) {
  return value.normalize('NFD').replace(/\p{M}/gu, '').toLowerCase().trim();
}

// ---------- list ----------

function controls() {
  const busy = loading || writing;
  element('treinos-panel').setAttribute('aria-busy', String(busy));
  element('refresh-treinos').disabled = busy;
  element('retry-treinos').disabled = busy;
  element('create-treino').hidden = !staff();
  element('create-treino').disabled = busy || !ready || !staff();
  for (const action of element('treinos-rows').querySelectorAll('button')) action.disabled = busy;
  for (const control of element('treino-form').querySelectorAll('input, textarea, button')) control.disabled = writing;
  if (compose) {
    element('composicao-panel').setAttribute('aria-busy', String(busy || !compose.ready));
    for (const action of element('composicao-items').querySelectorAll('button')) {
      action.disabled = busy || !compose.ready || action.dataset.blocked === 'true';
    }
    for (const control of element('item-form').querySelectorAll('input, select, button')) {
      control.disabled = busy || !compose.ready;
    }
  }
}

function matches(treino) {
  const busca = normalizar(element('treinos-search').value);
  const status = element('treinos-status-filter').value;
  return (!busca || normalizar(treino.nome).includes(busca)) && (!status || treino.ativo === (status === 'ativos'));
}

function row(treino) {
  const tr = document.createElement('tr');
  tr.append(cell('Nome', treino.nome), cell('Descrição', treino.descricao || 'Sem descrição'));
  const status = cell('Status', '');
  status.children[1].className = `status-badge${treino.ativo ? '' : ' inactive'}`;
  status.children[1].textContent = treino.ativo ? 'Ativo' : 'Inativo';
  tr.append(status);
  const actions = cell('Ações', '');
  const group = document.createElement('div');
  group.className = 'd-flex flex-wrap gap-2';
  const manage = canManage(treino);
  const open = button(manage ? 'Montar' : 'Ver exercícios', () => openComposition(treino.id));
  open.setAttribute('aria-label', `${manage ? 'Montar' : 'Ver exercícios do'} treino ${treino.nome}`);
  open.dataset.action = 'compose';
  group.append(open);
  if (manage) {
    const edit = button('Editar', () => openForm(treino.id));
    edit.setAttribute('aria-label', `Editar treino ${treino.nome}`);
    edit.dataset.action = 'edit';
    group.append(edit);
  }
  actions.append(group);
  tr.append(actions);
  return tr;
}

function render() {
  if (!ready) return;
  const visible = [...treinos.values()].filter(matches);
  const rows = document.createDocumentFragment();
  for (const treino of visible) rows.append(row(treino));
  element('treinos-rows').replaceChildren(rows);
  element('treinos-error').hidden = true;
  element('treinos-state').hidden = visible.length !== 0;
  element('treinos-table-container').hidden = visible.length === 0;
  text('treinos-state', treinos.size === 0 ? 'Nenhum treino cadastrado.' : 'Nenhum treino corresponde aos filtros.');
  const total = `${treinos.size} ${treinos.size === 1 ? 'treino' : 'treinos'}`;
  const filtered = element('treinos-search').value.trim() !== '' || element('treinos-status-filter').value !== '';
  text('treinos-count', filtered ? `${visible.length} de ${total}` : total);
  controls();
}

export async function loadTreinos() {
  if (!context || loading || writing) return;
  const token = ++generation;
  visited = loading = true;
  ready = false;
  element('treinos-error').hidden = true;
  element('treinos-table-container').hidden = true;
  element('treinos-state').hidden = false;
  text('treinos-state', 'Carregando treinos...');
  text('treinos-count', 'Consultando');
  controls();
  try {
    const values = await getJson('/api/treinos');
    if (token !== generation) return;
    if (!Array.isArray(values) || !values.every(validTreino)
      || new Set(values.map((value) => value.id)).size !== values.length) throw new ApiError(502);
    treinos = new Map(values.map((value) => [value.id, value]));
    ready = true;
    render();
  } catch (error) {
    if (token !== generation || sessionExpired(error)) return;
    element('treinos-state').hidden = true;
    element('treinos-error').hidden = false;
    text('treinos-error-title', error.status === 403 ? 'Sem permissão para consultar treinos.' : 'Não foi possível carregar os treinos.');
    text('treinos-error-message', error.status === 403 ? 'Sua conta não tem acesso aos treinos.' : treinoError({ status: error.status === 404 ? 500 : error.status }));
    text('treinos-count', 'Indisponível');
  } finally {
    if (token === generation) { loading = false; controls(); }
  }
}

// ---------- treino form (create / edit: nome, descrição, status) ----------

function openForm(id = null) {
  if (!ready || writing || !staff()) return;
  const original = id === null ? null : treinos.get(id);
  if (original && !canManage(original)) return;
  form = { id, original };
  element('treino-form').reset();
  text('treino-form-title', original ? 'Editar treino' : 'Novo treino');
  text('treino-form-submit', original ? 'Salvar treino' : 'Criar treino');
  text('treino-form-feedback', '');
  element('treino-nome').value = original?.nome ?? '';
  element('treino-descricao').value = original?.descricao ?? '';
  element('treino-ativo').checked = original ? original.ativo : true;
  element('treino-ativo-group').hidden = !original;
  element('treino-form-panel').hidden = false;
  element('treino-nome').focus();
  controls();
}

function closeForm() {
  form = null;
  element('treino-form-panel').hidden = true;
  text('treino-form-feedback', '');
  controls();
}

async function submitTreino(event) {
  event?.preventDefault();
  if (!form || writing || !context) return;
  const nome = element('treino-nome').value;
  if (!/[^ \t\r\n\f\v]/.test(nome)) {
    text('treino-form-feedback', 'Informe o nome do treino.');
    element('treino-nome').setAttribute('aria-invalid', 'true');
    element('treino-nome').focus();
    return;
  }
  element('treino-nome').removeAttribute('aria-invalid');
  const descricao = element('treino-descricao').value === '' ? null : element('treino-descricao').value;
  const view = form;
  const actor = context;
  writing = true;
  text('treino-form-feedback', 'Salvando...');
  controls();
  let saved = null;
  try {
    if (!view.original) {
      saved = await postJson('/api/treinos', { nome, descricao });
    } else {
      const ativo = element('treino-ativo').checked;
      saved = view.original;
      if (nome !== view.original.nome || descricao !== view.original.descricao) {
        // PUT is complete: the current responsible is sent back unchanged (TH-44).
        saved = await putJson(`/api/treinos/${view.id}`,
          { nome, descricao, responsavel_instrutor_id: view.original.responsavel_instrutor_id });
        // If the status write below fails, a retry only resends the status.
        if (context === actor && validTreino(saved)) { view.original = saved; treinos.set(saved.id, saved); }
      }
      if (context === actor && ativo !== view.original.ativo) {
        saved = await putJson(`/api/treinos/${view.id}/status`, { ativo });
      }
    }
    if (context !== actor) return;
    if (!validTreino(saved) || saved.nome !== nome || saved.descricao !== descricao) throw new ApiError(502);
    writing = false;
    closeForm();
    text('treinos-feedback', view.original ? 'Treino salvo com sucesso.' : 'Treino criado com sucesso. Adicione os exercícios.');
    await loadTreinos();
    if (!view.original && treinos.has(saved.id)) await openComposition(saved.id);
  } catch (error) {
    if (context !== actor || sessionExpired(error)) return;
    writing = false;
    if (uncertain(error)) {
      closeForm();
      text('treinos-feedback', UNCERTAIN);
      await loadTreinos();
    } else {
      text('treino-form-feedback', treinoError(error));
      element('treino-form-feedback').focus();
    }
  } finally {
    if (context === actor) { writing = false; controls(); }
  }
}

// ---------- composition ----------

function sortedItems() {
  return [...compose.items].sort((a, b) => (BigInt(a.ordem) < BigInt(b.ordem) ? -1 : BigInt(a.ordem) > BigInt(b.ordem) ? 1 : 0));
}

function byDay(items) { return items.length > 0 && items.every((item) => BigInt(item.ordem) >= 101n); }

export function nextOrdem(items) {
  if (items.length === 0) return '1';
  const max = items.reduce((value, item) => (BigInt(item.ordem) > value ? BigInt(item.ordem) : value), 0n);
  return max < MAX_INT64 ? String(max + 1n) : '';
}

// Neighbour for ↑/↓. In the day convention (all ordem >= 101) moves stay inside the day.
export function neighbour(items, item, direction) {
  const sorted = [...items].sort((a, b) => (BigInt(a.ordem) < BigInt(b.ordem) ? -1 : 1));
  const index = sorted.findIndex((value) => value.id === item.id);
  const other = sorted[index + direction];
  if (!other) return null;
  if (byDay(sorted) && BigInt(other.ordem) / 100n !== BigInt(item.ordem) / 100n) return null;
  return other;
}

function itemCard(item, position, total, manage, headingLevel) {
  const exercicio = compose.catalog.get(item.exercicio_id);
  const entry = document.createElement('li');
  const article = document.createElement('article');
  article.className = 'minha-matricula-card meu-treino-card';
  const badge = document.createElement('span');
  badge.className = 'neutral-badge';
  badge.textContent = `${position}º de ${total}`;
  const title = document.createElement(headingLevel);
  title.textContent = exercicio?.nome ?? 'Exercício indisponível';
  article.append(badge, title);
  if (exercicio && !exercicio.ativo) {
    const notice = document.createElement('p');
    notice.className = 'meu-treino-notice';
    notice.textContent = 'Exercício desativado no catálogo.';
    article.append(notice);
  }
  const fields = document.createElement('dl');
  if (exercicio) detail(fields, 'Grupo muscular', exercicio.grupo_muscular);
  detail(fields, 'Séries × repetições', `${item.series} × ${item.repeticoes}`);
  detail(fields, 'Descanso', item.descanso_segundos === null ? 'Não definido'
    : item.descanso_segundos === '0' ? 'Sem descanso' : `${item.descanso_segundos} s`);
  detail(fields, 'Ordem', item.ordem);
  article.append(fields);
  if (manage) {
    const name = exercicio?.nome ?? 'exercício';
    const group = document.createElement('div');
    group.className = 'd-flex flex-wrap gap-2 mt-3';
    const up = button('↑ Subir', () => move(item, -1));
    const down = button('↓ Descer', () => move(item, 1));
    up.setAttribute('aria-label', `Subir ${name}`);
    down.setAttribute('aria-label', `Descer ${name}`);
    up.dataset.action = 'up';
    down.dataset.action = 'down';
    if (!neighbour(compose.items, item, -1)) up.dataset.blocked = 'true';
    if (!neighbour(compose.items, item, 1)) down.dataset.blocked = 'true';
    const edit = button('Editar', () => editItem(item));
    edit.setAttribute('aria-label', `Editar ${name}`);
    edit.dataset.action = 'edit';
    const confirming = compose.confirming === item.id;
    const remove = button(confirming ? 'Confirmar remoção' : 'Remover', () => removeItem(item),
      confirming ? 'btn btn-danger' : 'btn btn-outline-danger');
    remove.setAttribute('aria-label', `${confirming ? 'Confirmar remoção de' : 'Remover'} ${name}`);
    remove.dataset.action = 'remove';
    group.append(up, down, edit, remove);
    article.append(group);
  }
  entry.append(article);
  return entry;
}

function renderComposition() {
  if (!compose) return;
  const { treino } = compose;
  const manage = canManage(treino);
  text('composicao-title', treino.nome);
  text('composicao-info', `${treino.ativo ? 'Treino ativo' : 'Treino inativo'}${manage ? '' : ' · Somente leitura: o treino é de outro responsável.'}`);
  element('item-form').hidden = !manage;
  const blocks = document.createDocumentFragment();
  if (!compose.ready) {
    element('composicao-items').replaceChildren();
    controls();
    return;
  }
  if (compose.items.length === 0) {
    const empty = document.createElement('p');
    empty.className = 'list-state';
    empty.textContent = 'Este treino ainda não tem exercícios.';
    blocks.append(empty);
  } else {
    for (const group of groupExercicios(compose.items)) {
      const wrapper = document.createElement('div');
      wrapper.className = 'meu-treino-day';
      const list = document.createElement('ul');
      list.className = 'minhas-matriculas-grid';
      if (group.dia !== null) {
        const heading = document.createElement('h3');
        heading.textContent = `Dia ${group.dia}`;
        wrapper.append(heading);
        list.setAttribute('aria-label', `Exercícios do dia ${group.dia}`);
      } else list.setAttribute('aria-label', 'Exercícios na ordem de execução');
      group.items.forEach((item, index) => list.append(itemCard(item, index + 1, group.items.length, manage,
        group.dia === null ? 'h3' : 'h4')));
      wrapper.append(list);
      blocks.append(wrapper);
    }
  }
  element('composicao-items').replaceChildren(blocks);
  text('composicao-count', `${compose.items.length} ${compose.items.length === 1 ? 'exercício' : 'exercícios'}`);
  renderOptions();
  controls();
}

// Only active exercises for a new association; the edited item keeps its current exercise.
function renderOptions() {
  if (!compose) return;
  const select = element('item-exercicio');
  const previous = select.value;
  const busca = normalizar(element('item-busca').value);
  const grupo = element('item-grupo').value;
  const current = compose.editing?.exercicio_id ?? null;
  const used = new Set(compose.items.map((item) => item.exercicio_id));
  const options = document.createDocumentFragment();
  const placeholder = document.createElement('option');
  placeholder.value = '';
  placeholder.textContent = 'Selecione um exercício';
  options.append(placeholder);
  let count = 0;
  for (const exercicio of compose.catalog.values()) {
    const isCurrent = exercicio.id === current;
    if (!isCurrent && (!exercicio.ativo || used.has(exercicio.id))) continue;
    if (!isCurrent && ((busca && !normalizar(exercicio.nome).includes(busca)) || (grupo && exercicio.grupo_muscular !== grupo))) continue;
    const option = document.createElement('option');
    option.value = exercicio.id;
    option.textContent = `${exercicio.nome} · ${exercicio.grupo_muscular}${exercicio.ativo ? '' : ' (inativo)'}`;
    options.append(option);
    count++;
  }
  select.replaceChildren(options);
  select.value = [...select.querySelectorAll('option')].some((option) => option.value === previous) ? previous : '';
  text('item-exercicio-help', count === 0 ? 'Nenhum exercício ativo disponível com esses filtros.' : `${count} ${count === 1 ? 'exercício disponível' : 'exercícios disponíveis'}.`);
}

function resetItemForm() {
  if (!compose) return;
  compose.editing = null;
  element('item-form').reset();
  element('item-busca').value = '';
  element('item-grupo').value = '';
  text('item-form-title', 'Adicionar exercício');
  text('item-form-submit', 'Adicionar ao treino');
  element('item-form-cancel').hidden = true;
  element('item-ordem').value = nextOrdem(compose.items);
  renderOptions();
}

async function readComposition(treino) {
  const [items, catalog] = await Promise.all([getJson(`/api/treinos/${treino.id}/exercicios`), getJson('/api/exercicios')]);
  if (!Array.isArray(items) || !items.every((item) => validItem(item, treino.id))
    || new Set(items.map((item) => item.id)).size !== items.length
    || new Set(items.map((item) => item.ordem)).size !== items.length
    || !Array.isArray(catalog) || !catalog.every(validExercicio)) throw new ApiError(502);
  return { items, catalog: new Map(catalog.map((value) => [value.id, value])) };
}

export async function openComposition(id) {
  const treino = treinos.get(id);
  if (!treino || writing || !context) return;
  const token = ++generation;
  compose = { treino, items: [], catalog: new Map(), ready: false, editing: null, confirming: null };
  element('treinos-panel').hidden = true;
  element('treino-form-panel').hidden = true;
  form = null;
  element('composicao-panel').hidden = false;
  text('composicao-feedback', 'Carregando composição...');
  text('composicao-count', 'Consultando');
  renderComposition();
  try {
    const result = await readComposition(treino);
    if (token !== generation || compose?.treino !== treino) return;
    Object.assign(compose, result, { ready: true });
    text('composicao-feedback', '');
    resetItemForm();
    renderComposition();
    element('composicao-title').focus();
  } catch (error) {
    if (token !== generation || sessionExpired(error)) return;
    text('composicao-feedback', error.status === 404 ? 'Treino não disponível. Volte e atualize a listagem.' : itemError(error));
    text('composicao-count', 'Indisponível');
  } finally {
    if (token === generation) controls();
  }
}

async function reloadComposition(message) {
  if (!compose) return;
  const treino = compose.treino;
  const token = ++generation;
  compose.ready = false;
  compose.confirming = null;
  controls();
  try {
    const result = await readComposition(treino);
    if (token !== generation || compose?.treino !== treino) return;
    Object.assign(compose, result, { ready: true });
    resetItemForm();
    renderComposition();
    if (message !== undefined) text('composicao-feedback', message);
  } catch (error) {
    if (token !== generation || sessionExpired(error)) return;
    text('composicao-feedback', itemError(error));
  } finally {
    if (token === generation) controls();
  }
}

function closeComposition() {
  generation++;
  compose = null;
  element('composicao-panel').hidden = true;
  element('composicao-items').replaceChildren();
  element('treinos-panel').hidden = false;
  text('composicao-feedback', '');
  if (context) loadTreinos();
}

function editItem(item) {
  if (!compose?.ready || writing) return;
  compose.editing = item;
  compose.confirming = null;
  text('item-form-title', 'Editar exercício do treino');
  text('item-form-submit', 'Salvar exercício');
  element('item-form-cancel').hidden = false;
  element('item-busca').value = '';
  element('item-grupo').value = '';
  renderOptions();
  element('item-exercicio').value = item.exercicio_id;
  element('item-series').value = item.series;
  element('item-repeticoes').value = item.repeticoes;
  element('item-descanso').value = item.descanso_segundos ?? '';
  element('item-ordem').value = item.ordem;
  text('item-form-feedback', '');
  renderComposition();
  element('item-exercicio').focus();
}

function itemData() {
  const values = { exercicio_id: element('item-exercicio').value, series: element('item-series').value.trim(),
    repeticoes: element('item-repeticoes').value.trim(), ordem: element('item-ordem').value.trim() };
  const descanso = element('item-descanso').value.trim();
  const problems = [];
  if (parseId(values.exercicio_id) === null) problems.push('selecione um exercício');
  if (parseId(values.series) === null) problems.push('séries deve ser um inteiro maior que zero');
  if (parseId(values.repeticoes) === null) problems.push('repetições deve ser um inteiro maior que zero');
  if (descanso !== '' && parseCentavos(descanso) === null) problems.push('descanso deve ser um inteiro maior ou igual a zero');
  if (parseId(values.ordem) === null) problems.push('ordem deve ser um inteiro maior que zero');
  if (problems.length) return { error: `Confira: ${problems.join('; ')}.` };
  return { dto: { ...values, descanso_segundos: descanso === '' ? null : descanso } };
}

async function submitItem(event) {
  event?.preventDefault();
  if (!compose?.ready || writing || !context) return;
  const { dto, error: invalid } = itemData();
  if (invalid) {
    text('item-form-feedback', invalid);
    element('item-form-feedback').focus();
    return;
  }
  const actor = context;
  const view = compose;
  const editing = view.editing;
  writing = true;
  text('item-form-feedback', 'Salvando...');
  controls();
  try {
    const path = `/api/treinos/${view.treino.id}/exercicios`;
    const saved = editing ? await putJson(`${path}/${editing.id}`, dto) : await postJson(path, dto);
    if (context !== actor || compose !== view) return;
    if (!validItem(saved, view.treino.id) || saved.exercicio_id !== dto.exercicio_id || saved.ordem !== dto.ordem) throw new ApiError(502);
    writing = false;
    text('item-form-feedback', '');
    await reloadComposition(editing ? 'Exercício atualizado.' : 'Exercício adicionado ao treino.');
  } catch (error) {
    if (context !== actor || sessionExpired(error)) return;
    writing = false;
    if (uncertain(error)) {
      text('item-form-feedback', '');
      await reloadComposition(UNCERTAIN);
    } else {
      text('item-form-feedback', itemError(error));
      element('item-form-feedback').focus();
    }
  } finally {
    if (context === actor) { writing = false; controls(); }
  }
}

function body(item, ordem) {
  return { exercicio_id: item.exercicio_id, series: item.series, repeticoes: item.repeticoes,
    descanso_segundos: item.descanso_segundos, ordem };
}

// Swaps two positions with three complete PUTs: UNIQUE(treino_id, ordem) forbids a direct swap,
// so the first item passes through a free temporary ordem (max + 1).
async function move(item, direction) {
  if (!compose?.ready || writing || !context) return;
  const other = neighbour(compose.items, item, direction);
  const temporary = nextOrdem(compose.items);
  if (!other || temporary === '') return;
  const actor = context;
  const view = compose;
  const path = `/api/treinos/${view.treino.id}/exercicios`;
  writing = true;
  text('composicao-feedback', 'Reordenando...');
  controls();
  let applied = 0;
  try {
    await putJson(`${path}/${item.id}`, body(item, temporary));
    applied = 1;
    await putJson(`${path}/${other.id}`, body(other, item.ordem));
    applied = 2;
    await putJson(`${path}/${item.id}`, body(item, other.ordem));
    applied = 3;
    if (context !== actor || compose !== view) return;
    writing = false;
    await reloadComposition('Ordem atualizada.');
  } catch (error) {
    if (context !== actor || sessionExpired(error)) return;
    let message = uncertain(error) ? UNCERTAIN : `Não foi possível reordenar. ${itemError(error)}`;
    // A confirmed refusal after a partial swap is undone in reverse order (best effort), so the
    // item never stays on the temporary order or in another day of the motor convention.
    if (!uncertain(error) && applied > 0) {
      try {
        if (applied === 2) await putJson(`${path}/${other.id}`, body(other, other.ordem));
        await putJson(`${path}/${item.id}`, body(item, item.ordem));
        message += ' A ordem anterior foi restaurada.';
      } catch (rollback) {
        if (context !== actor || sessionExpired(rollback)) return;
        message = 'Não foi possível reordenar, e a ordem pode ter ficado alterada. Confira a composição antes de continuar.';
      }
    }
    writing = false;
    await reloadComposition(message);
  } finally {
    if (context === actor) { writing = false; controls(); }
  }
}

async function removeItem(item) {
  if (!compose?.ready || writing || !context) return;
  if (compose.confirming !== item.id) {
    compose.confirming = item.id;
    text('composicao-feedback', 'Clique em "Confirmar remoção" para retirar o exercício do treino.');
    renderComposition();
    return;
  }
  const actor = context;
  const view = compose;
  writing = true;
  text('composicao-feedback', 'Removendo...');
  controls();
  try {
    await deleteJson(`/api/treinos/${view.treino.id}/exercicios/${item.id}`);
    if (context !== actor || compose !== view) return;
    writing = false;
    await reloadComposition('Exercício removido do treino.');
  } catch (error) {
    if (context !== actor || sessionExpired(error)) return;
    writing = false;
    await reloadComposition(uncertain(error) ? UNCERTAIN : itemError(error));
  } finally {
    if (context === actor) { writing = false; controls(); }
  }
}

// ---------- lifecycle ----------

export function visitTreinos() { if (context && !compose && (!visited || !ready)) return loadTreinos(); }

export function leaveTreinos() {
  if (!initialized || writing) return;
  generation++;
  loading = visited = ready = false;
  compose = null;
  form = null;
  element('composicao-panel').hidden = true;
  element('composicao-items').replaceChildren();
  element('treino-form-panel').hidden = true;
  element('treinos-panel').hidden = false;
  controls();
}

export function initTreinos(authContext) {
  generation++;
  context = ['ADMIN', 'GESTOR', 'INSTRUTOR'].includes(authContext?.role) ? authContext : null;
  visited = loading = writing = ready = false;
  treinos = new Map();
  form = compose = null;
  if (!initialized) {
    initialized = true;
    element('refresh-treinos').addEventListener('click', loadTreinos);
    element('retry-treinos').addEventListener('click', loadTreinos);
    element('create-treino').addEventListener('click', () => openForm(null));
    element('treinos-search').addEventListener('input', render);
    element('treinos-status-filter').addEventListener('change', render);
    element('treino-form').addEventListener('submit', submitTreino);
    element('treino-form-cancel').addEventListener('click', closeForm);
    element('composicao-voltar').addEventListener('click', closeComposition);
    element('item-form').addEventListener('submit', submitItem);
    element('item-form-cancel').addEventListener('click', () => { resetItemForm(); text('item-form-feedback', ''); renderComposition(); });
    element('item-busca').addEventListener('input', renderOptions);
    element('item-grupo').addEventListener('change', renderOptions);
    for (const grupo of GRUPOS) {
      const option = document.createElement('option');
      option.value = option.textContent = grupo;
      element('item-grupo').append(option);
    }
  }
  element('treinos-search').value = '';
  element('treinos-status-filter').value = '';
  element('treinos-rows').replaceChildren();
  element('composicao-items').replaceChildren();
  element('composicao-panel').hidden = true;
  element('treino-form-panel').hidden = true;
  element('treinos-panel').hidden = false;
  element('treinos-table-container').hidden = true;
  element('treinos-error').hidden = true;
  element('treinos-state').hidden = false;
  text('treinos-state', 'Acesse esta seção para consultar os treinos.');
  text('treinos-feedback', '');
  text('treinos-count', 'Não consultado');
  controls();
}
