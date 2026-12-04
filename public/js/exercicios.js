import { ApiError, getJson, postJson, putJson, parseId, videoLink } from './api.js';

export const GRUPOS = ['Peitoral', 'Costas', 'Ombros', 'Bíceps', 'Tríceps', 'Antebraços',
  'Abdômen', 'Quadríceps', 'Posteriores de coxa', 'Glúteos', 'Panturrilhas'];
const element = (id) => document.getElementById(id);
const text = (id, value) => { element(id).textContent = value; };
const kinds = ['form', 'status'];
let context;
let initialized = false;
let generation = 0;
let visited = false;
let loading = false;
let writing = false;
let closing = false;
let ready = false;
let denied = false;
let exercicios = new Map();
let dialog = null;
const openers = new Map();
// TH-66: "Ver mais" só aparece quando a descrição passa das 2 linhas do line-clamp. A medida
// (scrollHeight × clientHeight) é feita depois de renderizar e de novo ao redimensionar a janela.
let descriptionToggles = [];
let resizeTimer = null;

function syncDescriptionToggles() {
  for (const { content, toggle } of descriptionToggles) {
    if (!content.isConnected) continue;
    // Aberta, a descrição não está truncada; o controle fica para permitir resumir de novo.
    if (toggle.getAttribute('aria-expanded') === 'true') toggle.hidden = false;
    else toggle.hidden = !(content.scrollHeight > content.clientHeight + 1);
  }
}

// Only these roles manage the catalog. The API remains the authority; this only hides actions.
function canManage() {
  return context?.role === 'ADMIN' || context?.role === 'GESTOR';
}

// Search ignores case, accents and surrounding spaces.
export function normalizar(value) {
  return value.normalize('NFD').replace(/\p{M}/gu, '').toLowerCase().trim();
}

function validExercicio(value) {
  return value && !Array.isArray(value) && Object.keys(value).length === 7
    && parseId(value.id) !== null && value.academia_id === context.academiaId
    && typeof value.nome === 'string' && (value.descricao === null || typeof value.descricao === 'string')
    && GRUPOS.includes(value.grupo_muscular) && typeof value.ativo === 'boolean'
    && typeof value.criado_em === 'string' && value.criado_em.length > 0;
}

function errorMessage(error) {
  return ({ 0: 'Não foi possível conectar ao TrainingHub.',
    400: 'Confira o nome e o grupo muscular.',
    403: 'Sua conta não tem permissão para gerenciar exercícios.',
    404: 'Exercício não disponível. Feche o diálogo e atualize a listagem.',
    409: 'Conflito nos dados. Confira se já existe exercício com esse nome e atualize a listagem.',
    500: 'Não foi possível concluir a operação no servidor.',
    502: 'Resposta incompatível do servidor.' })[error.status]
    || (error.status > 500 ? 'Não foi possível concluir a operação no servidor.' : 'Não foi possível concluir a operação.');
}

function sessionExpired(error) {
  if (error.status !== 401) return false;
  generation++;
  context = null;
  writing = false;
  dialog = null;
  element('authenticated-app').hidden = true;
  for (const kind of kinds) window.bootstrap?.Modal.getInstance(element(`exercicio-${kind}-modal`))?.hide();
  location.replace('/login.html');
  return true;
}

function filters() {
  return { busca: normalizar(element('exercicios-search').value), grupo: element('exercicios-group-filter').value,
    status: element('exercicios-status-filter').value };
}

function filtering() {
  const current = filters();
  return current.busca !== '' || current.grupo !== '' || current.status !== '';
}

function matches(exercicio) {
  const { busca, grupo, status } = filters();
  return (!busca || normalizar(exercicio.nome).includes(busca)) && (!grupo || exercicio.grupo_muscular === grupo)
    && (!status || exercicio.ativo === (status === 'ativos'));
}

function controls() {
  const busy = loading || writing || closing;
  const manage = canManage();
  const blocked = busy || !ready || denied || !!dialog;
  element('exercicios-panel').setAttribute('aria-busy', String(busy));
  element('refresh-exercicios').disabled = busy || dialog !== null;
  element('retry-exercicios').disabled = busy;
  element('create-exercicio').hidden = !manage;
  element('create-exercicio').disabled = !manage || blocked;
  element('exercicios-actions-header').hidden = false;
  if (element('exercicios-empty-create')) element('exercicios-empty-create').disabled = element('create-exercicio').disabled;
  for (const action of element('exercicios-rows').querySelectorAll('button')) {
    if (action.dataset.manage === 'true') action.disabled = blocked;
  }
  for (const kind of kinds) {
    const modal = element(`exercicio-${kind}-modal`);
    modal.setAttribute('aria-busy', String(writing || (dialog?.kind === kind && dialog.loading)));
    for (const control of modal.querySelectorAll('input, textarea, select, button')) {
      control.disabled = control.dataset.dismiss === 'true' ? writing
        : closing || writing || denied || !dialog || dialog.kind !== kind || dialog.loading || !dialog.loaded || !dialog.shown;
    }
  }
}

function button(label, action, manage = false) {
  const result = document.createElement('button');
  result.type = 'button';
  result.className = 'btn btn-outline-secondary';
  result.textContent = label;
  if (manage) result.dataset.manage = 'true';
  result.addEventListener('click', action);
  return result;
}

// Reuses the stacked mobile layout of Planos; see docs/TH-48-interface-exercicios.md.
function cell(label, value) {
  const td = document.createElement('td');
  const caption = document.createElement('span');
  caption.className = 'planos-mobile-label';
  caption.textContent = label;
  caption.setAttribute('aria-hidden', 'true');
  const content = document.createElement('span');
  content.textContent = value;
  td.append(caption, content);
  return td;
}

function row(exercicio) {
  const tr = document.createElement('tr');
  tr.append(cell('Nome', exercicio.nome));
  const description = cell('Descrição', exercicio.descricao || 'Sem descrição');
  const content = description.children[1];
  content.className = 'planos-description';
  if (exercicio.descricao) {
    content.id = `exercicio-description-${exercicio.id}`;
    const label = (expanded) => `${expanded ? 'Ver menos' : 'Ver mais'}: descrição de ${exercicio.nome}`;
    const expand = button('Ver mais', () => {
      const expanded = expand.getAttribute('aria-expanded') !== 'true';
      content.classList.toggle('is-expanded', expanded);
      expand.setAttribute('aria-expanded', String(expanded));
      expand.setAttribute('aria-label', label(expanded));
      expand.textContent = expanded ? 'Ver menos' : 'Ver mais';
    });
    expand.className = 'btn btn-link planos-description-toggle';
    expand.hidden = true;
    expand.setAttribute('aria-expanded', 'false');
    expand.setAttribute('aria-controls', content.id);
    expand.setAttribute('aria-label', label(false));
    description.append(expand);
    descriptionToggles.push({ content, toggle: expand });
  }
  const status = cell('Status', '');
  const badge = status.children[1];
  badge.className = `status-badge${exercicio.ativo ? '' : ' inactive'}`;
  badge.textContent = exercicio.ativo ? 'Ativo' : 'Inativo';
  tr.append(description, cell('Grupo muscular', exercicio.grupo_muscular), status);
  // TH-66: coluna Ações para todos os perfis. "▶ Vídeo" (TH-67, busca da execução) também para o
  // INSTRUTOR, que só consulta o catálogo; Editar/Desativar só para quem gerencia.
  const actions = cell('Ações', '');
  const group = document.createElement('div');
  group.className = 'd-flex flex-wrap gap-2';
  group.append(videoLink(exercicio.nome));
  actions.append(group);
  tr.append(actions);
  if (canManage()) {
    const edit = button('Editar', () => openExisting('form', exercicio.id, edit), true);
    const change = button(exercicio.ativo ? 'Desativar' : 'Ativar', () => openExisting('status', exercicio.id, change), true);
    edit.setAttribute('aria-label', `Editar exercício ${exercicio.nome}`);
    change.setAttribute('aria-label', `${exercicio.ativo ? 'Desativar' : 'Ativar'} exercício ${exercicio.nome}`);
    group.append(edit, change);
  }
  return tr;
}

function render() {
  if (!ready) return;
  const visible = [...exercicios.values()].filter(matches);
  const rows = document.createDocumentFragment();
  descriptionToggles = [];
  for (const exercicio of visible) rows.append(row(exercicio));
  element('exercicios-rows').replaceChildren(rows);
  element('exercicios-error').hidden = true;
  element('exercicios-state').hidden = visible.length !== 0;
  element('exercicios-table-container').hidden = visible.length === 0;
  syncDescriptionToggles();
  const message = document.createElement('p');
  if (exercicios.size === 0) {
    message.textContent = 'Nenhum exercício cadastrado';
    const create = button('Novo exercício', () => openCreate(create));
    create.id = 'exercicios-empty-create';
    element('exercicios-state').replaceChildren(...(canManage() ? [message, create] : [message]));
  } else {
    message.textContent = 'Nenhum exercício corresponde aos filtros.';
    const clear = button('Limpar filtros', clearFilters);
    clear.id = 'exercicios-empty-clear';
    element('exercicios-state').replaceChildren(message, clear);
  }
  const total = `${exercicios.size} ${exercicios.size === 1 ? 'exercício' : 'exercícios'}`;
  text('exercicios-count', filtering() ? `${visible.length} de ${total}` : total);
  controls();
}

function clearFilters() {
  element('exercicios-search').value = '';
  element('exercicios-group-filter').value = '';
  element('exercicios-status-filter').value = '';
  render();
  element('exercicios-search').focus();
}

async function readList() {
  const values = await getJson('/api/exercicios');
  if (!Array.isArray(values) || !values.every(validExercicio)
    || new Set(values.map((value) => value.id)).size !== values.length) throw new ApiError(502);
  return new Map(values.map((value) => [value.id, value]));
}

function listError(error) {
  ready = false;
  denied = error.status === 403;
  element('exercicios-state').hidden = true;
  element('exercicios-table-container').hidden = true;
  element('exercicios-error').hidden = false;
  text('exercicios-error-title', denied ? 'Sem permissão para consultar exercícios.' : 'Não foi possível carregar os exercícios.');
  text('exercicios-error-message', denied ? 'Sua conta não tem acesso ao catálogo de exercícios.' : errorMessage(error));
  text('exercicios-count', denied ? 'Sem permissão' : 'Indisponível');
}

export async function loadExercicios() {
  if (!context || loading || writing || dialog) return;
  const token = ++generation;
  visited = true;
  loading = true;
  ready = false;
  element('exercicios-error').hidden = true;
  element('exercicios-table-container').hidden = true;
  element('exercicios-state').hidden = false;
  const spinner = document.createElement('span');
  spinner.className = 'spinner-border spinner-border-sm';
  spinner.setAttribute('aria-hidden', 'true');
  const message = document.createElement('p');
  message.textContent = 'Carregando exercícios...';
  element('exercicios-state').replaceChildren(spinner, message);
  text('exercicios-count', 'Consultando');
  controls();
  try {
    const records = await readList();
    if (generation !== token) return;
    exercicios = records;
    ready = true;
    denied = false;
    render();
  } catch (error) {
    if (generation === token && !sessionExpired(error)) listError(error);
  } finally {
    if (generation === token) { loading = false; controls(); }
  }
}

export function visitExercicios() { if (context && (!visited || !ready)) return loadExercicios(); }

export function leaveExercicios() {
  if (!initialized || writing) return;
  generation++;
  loading = false;
  visited = false;
  ready = false;
  if (dialog) closeDialog(dialog.kind);
  controls();
}

function showDialog(view, focus) {
  dialog = view;
  openers.set(view.kind, view.opener);
  const modal = element(`exercicio-${view.kind}-modal`);
  modal.addEventListener('shown.bs.modal', () => {
    view.shown = true;
    controls();
    if (dialog === view) element(view.loaded ? view.kind === 'form' ? 'exercicio-name' : 'exercicio-status-submit' : focus).focus();
  }, { once: true });
  window.bootstrap.Modal.getOrCreateInstance(modal).show();
  controls();
}

function closeDialog(kind) {
  const view = dialog;
  if (!view || view.kind !== kind) return;
  dialog = null;
  const node = element(`exercicio-${kind}-modal`);
  const modal = window.bootstrap?.Modal.getInstance(node);
  if (modal && !view.shown) {
    closing = true;
    node.addEventListener('shown.bs.modal', () => modal.hide(), { once: true });
  } else modal?.hide();
  controls();
}

function resetForm() {
  element('exercicio-form').reset();
  for (const field of ['name', 'group']) {
    element(`exercicio-${field}`).setCustomValidity('');
    element(`exercicio-${field}`).removeAttribute('aria-invalid');
  }
  text('exercicio-form-feedback', '');
}

function openCreate(opener) {
  if (!canManage() || !ready || loading || writing || closing || dialog || denied) return;
  resetForm();
  text('exercicio-form-title', 'Novo exercício');
  text('exercicio-form-submit', 'Cadastrar exercício');
  showDialog({ kind: 'form', opener, loaded: true }, 'exercicio-name');
}

async function openExisting(kind, id, opener) {
  if (!canManage() || !ready || loading || writing || closing || dialog || denied) return;
  if (kind === 'form') {
    resetForm();
    text('exercicio-form-title', 'Editar exercício');
    text('exercicio-form-submit', 'Salvar alterações');
  } else text('exercicio-status-question', 'Consultando exercício...');
  text(`exercicio-${kind}-feedback`, 'Consultando exercício...');
  const view = { kind, id, opener, loading: true, loaded: false };
  const token = generation;
  showDialog(view, `exercicio-${kind}-feedback`);
  try {
    const exercicio = await getJson(`/api/exercicios/${id}`);
    if (dialog !== view || token !== generation) return;
    if (!validExercicio(exercicio) || exercicio.id !== id) throw new ApiError(502);
    view.original = exercicio;
    view.loaded = true;
    if (kind === 'form') {
      element('exercicio-name').value = exercicio.nome;
      element('exercicio-group').value = exercicio.grupo_muscular;
      element('exercicio-description').value = exercicio.descricao ?? '';
    } else {
      view.desiredStatus = !exercicio.ativo;
      text('exercicio-status-question', `${view.desiredStatus ? 'Ativar' : 'Desativar'} o exercício ${exercicio.nome}?`);
      text('exercicio-status-explanation', view.desiredStatus
        ? 'O exercício voltará a poder ser incluído em novos treinos.'
        : 'O exercício não poderá ser incluído em novos treinos. Os treinos que já o utilizam continuam com ele.');
      text('exercicio-status-submit', view.desiredStatus ? 'Ativar exercício' : 'Desativar exercício');
    }
    text(`exercicio-${kind}-feedback`, '');
  } catch (error) {
    if (dialog === view && token === generation && !sessionExpired(error)) {
      denied = error.status === 403;
      text(`exercicio-${kind}-feedback`, errorMessage(error));
    }
  } finally {
    if (dialog === view) {
      view.loading = false;
      controls();
      element(view.loaded ? kind === 'form' ? 'exercicio-name' : 'exercicio-status-submit' : `exercicio-${kind}-feedback`).focus();
    }
  }
}

function formData(view) {
  const name = element('exercicio-name');
  const group = element('exercicio-group');
  name.setCustomValidity(/[^ \t\r\n\f\v]/.test(name.value) ? '' : 'Informe um nome.');
  group.setCustomValidity(GRUPOS.includes(group.value) ? '' : 'Selecione um grupo muscular.');
  for (const input of [name, group]) input.setAttribute('aria-invalid', String(!input.validity.valid));
  if (!element('exercicio-form').reportValidity()) return null;
  const description = element('exercicio-description').value;
  // PUT replaces the description, so an untouched field keeps the original value exactly.
  return { nome: name.value, descricao: view.id && !view.descriptionTouched
    ? view.original.descricao : description === '' ? null : description, grupo_muscular: group.value };
}

async function submit(event) {
  event?.preventDefault();
  const view = dialog;
  if (!view || !view.loaded || !view.shown || view.loading || closing || writing || loading || denied || !canManage()) return;
  const dto = view.kind === 'status' ? { ativo: view.desiredStatus } : formData(view);
  if (!dto) return;
  const actor = context;
  writing = true;
  text(`exercicio-${view.kind}-feedback`, 'Salvando...');
  controls();
  try {
    const saved = !view.id ? await postJson('/api/exercicios', dto)
      : await putJson(`/api/exercicios/${view.id}${view.kind === 'status' ? '/status' : ''}`, dto);
    if (context !== actor) return;
    if (!validExercicio(saved) || (view.id && saved.id !== view.id)
      || !Object.entries(dto).every(([key, value]) => saved[key] === value)) throw new ApiError(502);
    writing = false;
    closeDialog(view.kind);
    element('exercicios-uncertain').hidden = true;
    const done = !view.id ? 'Exercício cadastrado com sucesso.' : view.kind === 'form'
      ? 'Exercício atualizado com sucesso.' : saved.ativo ? 'Exercício ativado com sucesso.' : 'Exercício desativado com sucesso.';
    text('exercicios-feedback', done);
    await loadExercicios();
    if (ready && exercicios.has(saved.id) && !matches(exercicios.get(saved.id)))
      text('exercicios-feedback', `${done} Ele não aparece com os filtros atuais.`);
  } catch (error) {
    if (context !== actor || sessionExpired(error)) return;
    if (error.status === 0 || error.status >= 500) {
      // The write may have been applied. It is never resent; the list shows the current state.
      writing = false;
      closeDialog(view.kind);
      element('exercicios-uncertain').hidden = false;
      text('exercicios-uncertain', 'Não foi possível confirmar o resultado da operação. Ela pode ter sido concluída. Confira a listagem antes de tentar novamente.');
      element('exercicios-uncertain').focus();
      await loadExercicios();
    } else {
      denied = error.status === 403;
      text(`exercicio-${view.kind}-feedback`, errorMessage(error));
      element(`exercicio-${view.kind}-feedback`).focus();
    }
  } finally {
    if (context === actor) { writing = false; controls(); }
  }
}

export function initExercicios(authContext) {
  generation++;
  context = authContext;
  visited = loading = writing = closing = ready = denied = false;
  exercicios = new Map();
  dialog = null;
  if (!initialized) {
    initialized = true;
    window.addEventListener('resize', () => {
      clearTimeout(resizeTimer);
      resizeTimer = setTimeout(syncDescriptionToggles, 150);
    });
    const options = document.createDocumentFragment();
    for (const grupo of GRUPOS) {
      for (const target of ['filter', 'form']) {
        const option = document.createElement('option');
        option.value = option.textContent = grupo;
        (target === 'filter' ? element('exercicios-group-filter') : element('exercicio-group')).append(option);
      }
    }
    element('refresh-exercicios').addEventListener('click', loadExercicios);
    element('retry-exercicios').addEventListener('click', loadExercicios);
    element('create-exercicio').addEventListener('click', (event) => openCreate(event.currentTarget));
    element('exercicios-search').addEventListener('input', render);
    for (const id of ['exercicios-group-filter', 'exercicios-status-filter']) element(id).addEventListener('change', render);
    element('exercicio-form').addEventListener('submit', submit);
    element('exercicio-status-submit').addEventListener('click', submit);
    for (const field of ['name', 'group', 'description']) {
      element(`exercicio-${field}`).addEventListener('input', (event) => {
        if (field === 'description' && dialog?.kind === 'form') dialog.descriptionTouched = true;
        event.target.setCustomValidity('');
        event.target.removeAttribute('aria-invalid');
      });
    }
    for (const kind of kinds) {
      const modal = element(`exercicio-${kind}-modal`);
      modal.addEventListener('hide.bs.modal', (event) => {
        if (writing) { event.preventDefault(); return; }
        closing = true;
        if (dialog?.kind === kind) {
          dialog.shown = false;
          dialog = null;
        }
        controls();
      });
      modal.addEventListener('hidden.bs.modal', () => {
        closing = false;
        if (dialog?.kind === kind) dialog = null;
        controls();
        const opener = openers.get(kind);
        (opener?.isConnected && !opener.disabled ? opener : element('refresh-exercicios')).focus();
      });
    }
  }
  // A new session starts with no previous data, filters or messages.
  element('exercicios-search').value = '';
  element('exercicios-group-filter').value = '';
  element('exercicios-status-filter').value = '';
  element('exercicios-rows').replaceChildren();
  element('exercicios-uncertain').hidden = true;
  text('exercicios-feedback', '');
  element('exercicios-table-container').hidden = true;
  element('exercicios-error').hidden = true;
  element('exercicios-state').hidden = false;
  text('exercicios-count', 'Não consultado');
  controls();
}
