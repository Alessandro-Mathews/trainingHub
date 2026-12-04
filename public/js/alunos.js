import { ApiError, getJson, postJson, putJson, parseId } from './api.js';

const element = (id) => document.getElementById(id);
let context;
let initialized = false;
let visited = false;
let loading = false;
let submitting = false;
let profilesLoading = false;
let snapshotReady = false;
let uncertain = false;
let alunos = [];
let users = new Map();
let profile = null;
let pendingUser = null;
let accountUnconfirmed = false;
let selectedUser = null;
let desiredStatus = false;
let allowHide = false;
const openers = new Map();
let responsavelGeneration = 0;
let responsavel = { aluno: null };
let responsavelClosing = false;
// TH-66: coluna "Instrutor". Os vínculos são lidos depois da listagem (que segue sem N+1), por aluno,
// pela rota já existente GET /api/alunos/{id}/instrutor, no máximo 4 por vez; cada célula é
// atualizada no lugar, sem redesenhar a tabela.
let vinculos = new Map(); // aluno.id → { state: 'loading' | 'ok' | 'error', instrutorId }
let instrutorNomes = null; // instrutor.id → nome (null: listagem de instrutores indisponível)
const vinculoControls = new Map(); // aluno.id → { label, button, name }
let vinculoGeneration = 0;
const unconfirmedResponsaveis = new Map();

function text(id, value) { element(id).textContent = value; }

function sessionExpired(error) {
  if (error.status !== 401) return false;
  document.getElementById('authenticated-app').hidden = true;
  submitting = false;
  element('aluno-create-password').value = '';
  unconfirmedResponsaveis.clear();
  for (const name of ['create', 'edit', 'status', 'responsavel']) hideModal(name);
  location.replace('/login.html');
  return true;
}

function errorMessage(error) {
  return ({ 0: 'Não foi possível conectar ao TrainingHub.',
    400: 'Confira os dados informados e a elegibilidade da conta.',
    403: 'Sua conta não tem permissão para esta operação.',
    404: 'Recurso não disponível. Atualize a listagem.',
    409: 'Conflito nos dados. O e-mail ou cadastro pode já existir. Atualize a listagem.',
    500: 'Não foi possível concluir a operação no servidor.',
    502: 'Resposta incompatível do servidor.' })[error.status] || 'Não foi possível concluir a operação.';
}

const ambiguous = (error) => error.status === 0 || error.status === 502 || error.status >= 500;

function validUser(user) {
  return user && parseId(user.id) !== null && parseId(user.academia_id) !== null
    && user.academia_id === context.academiaId && parseId(user.perfil_id) !== null
    && typeof user.nome === 'string' && typeof user.email === 'string' && typeof user.ativo === 'boolean';
}

function validAluno(aluno) {
  return aluno && parseId(aluno.id) !== null && parseId(aluno.usuario_id) !== null
    && typeof aluno.criado_em === 'string';
}

// Keep the wall-clock representation supplied by SQLite; do not infer a zone.
export function formatAlunoDate(value) {
  if (typeof value !== 'string') return 'Data indisponível';
  const match = /^(\d{4})-(\d{2})-(\d{2}) (\d{2}):(\d{2}):(\d{2})$/.exec(value);
  if (!match) return 'Data indisponível';
  const [, year, month, day, hour, minute, second] = match;
  const y = Number(year), m = Number(month), d = Number(day);
  const leap = y % 4 === 0 && (y % 100 !== 0 || y % 400 === 0);
  const days = [31, leap ? 29 : 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31];
  if (y < 1 || m < 1 || m > 12 || d < 1 || d > days[m - 1]
    || Number(hour) > 23 || Number(minute) > 59 || Number(second) > 59) return 'Data indisponível';
  return `${day}/${month}/${year} ${hour}:${minute}`;
}

function cell(value) {
  const td = document.createElement('td');
  td.textContent = value;
  return td;
}

function button(label, action) {
  const result = document.createElement('button');
  result.type = 'button';
  result.className = 'btn btn-outline-secondary';
  result.textContent = label;
  result.addEventListener('click', action);
  return result;
}

function eligibleUsers() {
  const registered = new Set(alunos.map((aluno) => aluno.usuario_id));
  return [...users.values()].filter((user) => profile && user.ativo === true
    && user.perfil_id === profile.id && !registered.has(user.id));
}

function renderOptions() {
  const select = element('aluno-existing-user');
  const previous = select.value;
  const placeholder = document.createElement('option');
  placeholder.value = '';
  placeholder.textContent = 'Selecione uma conta';
  select.replaceChildren(placeholder);
  const eligible = eligibleUsers();
  for (const user of eligible) {
    const option = document.createElement('option');
    option.value = user.id;
    option.textContent = `${user.nome} — ${user.email}`;
    select.append(option);
  }
  select.value = eligible.some((user) => user.id === previous) ? previous : '';
  text('aluno-existing-help', eligible.length ? 'Contas ativas com perfil Aluno que ainda não possuem cadastro como Aluno.'
    : 'Nenhuma conta elegível disponível. Atualize a listagem ou crie uma nova conta.');
}

function controls() {
  const locked = loading || submitting || responsavelClosing || responsavel.aluno !== null;
  const canCreate = snapshotReady && profile !== null && !profilesLoading;
  element('refresh-alunos').disabled = locked || profilesLoading;
  element('retry-alunos').disabled = locked || profilesLoading;
  element('create-aluno').disabled = locked || (!canCreate && pendingUser === null && !accountUnconfirmed);
  element('alunos-panel').setAttribute('aria-busy', String(loading));
  for (const name of ['create', 'edit']) element(`aluno-${name}-form`).setAttribute('aria-busy', String(submitting));
  element('aluno-status-modal').setAttribute('aria-busy', String(submitting));
  for (const name of ['create', 'edit', 'status']) {
    for (const control of element(`aluno-${name}-modal`).querySelectorAll('button, input, select')) control.disabled = locked;
  }
  const existing = element('aluno-create-mode').value === 'existing';
  const recovery = pendingUser !== null || accountUnconfirmed;
  element('aluno-create-mode').disabled = locked || recovery;
  element('aluno-new-fields').hidden = existing || recovery;
  element('aluno-existing-fields').hidden = !existing || recovery;
  for (const field of ['name', 'email', 'password']) element(`aluno-create-${field}`).disabled = locked || existing || recovery;
  element('aluno-existing-user').disabled = locked || !existing || recovery;
  element('aluno-create-submit').hidden = recovery;
  element('aluno-create-submit').disabled = locked || !canCreate || uncertain
    || (existing && !eligibleUsers().some((user) => user.id === element('aluno-existing-user').value));
  element('aluno-complete').hidden = pendingUser === null;
  element('aluno-complete').disabled = locked || !canCreate;
  element('aluno-end-attempt').hidden = pendingUser === null;
  element('aluno-reconcile').hidden = !accountUnconfirmed && !uncertain;
  element('aluno-edit-submit').disabled = locked || uncertain;
  element('aluno-status-submit').disabled = locked || uncertain;
  if (element('alunos-empty-create')) element('alunos-empty-create').disabled = locked || !canCreate;
  for (const action of element('alunos-rows').querySelectorAll('button')) {
    action.disabled = locked || uncertain || action.dataset.unavailable === 'true';
  }
  responsavelControls();
}

function paintVinculo(alunoId) {
  const control = vinculoControls.get(alunoId);
  if (!control) return;
  const entry = vinculos.get(alunoId) ?? { state: 'loading', instrutorId: null };
  let label = 'Consultando...';
  if (entry.state === 'error') label = 'Indisponível';
  else if (entry.state === 'ok') {
    label = entry.instrutorId === null ? 'Sem instrutor'
      : instrutorNomes === null ? 'Nome indisponível' : (instrutorNomes.get(entry.instrutorId) || 'Instrutor não identificado');
  }
  control.label.textContent = label;
  control.label.classList.toggle('is-empty', entry.state === 'ok' && entry.instrutorId === null);
  const verb = entry.state === 'ok' && entry.instrutorId !== null ? 'Trocar' : 'Vincular';
  const icon = document.createElement('span');
  icon.className = 'th-icon icon-instrutores';
  icon.setAttribute('aria-hidden', 'true');
  control.button.replaceChildren(icon, verb);
  control.button.setAttribute('aria-label', `${verb} instrutor de ${control.name}`);
}

async function loadVinculos() {
  const token = ++vinculoGeneration;
  vinculos = new Map(alunos.map((aluno) => [aluno.id, { state: 'loading', instrutorId: null }]));
  for (const id of vinculoControls.keys()) paintVinculo(id);
  let nomes = null;
  try {
    const lista = await getJson('/api/instrutores');
    if (!Array.isArray(lista)) throw new ApiError(502);
    nomes = new Map(lista.filter((item) => item && parseId(item.id) !== null)
      .map((item) => [item.id, users.get(item.usuario_id)?.nome ?? null]));
  } catch (error) {
    if (sessionExpired(error)) return;
  }
  if (token !== vinculoGeneration) return;
  instrutorNomes = nomes;
  const queue = [...alunos];
  const worker = async () => {
    while (queue.length > 0) {
      const aluno = queue.shift();
      let entry;
      try {
        entry = { state: 'ok', instrutorId: readResponsavel(await getJson(`/api/alunos/${aluno.id}/instrutor`)) };
      } catch (error) {
        if (sessionExpired(error)) { vinculoGeneration++; return; }
        entry = { state: 'error', instrutorId: null };
      }
      if (token !== vinculoGeneration) return;
      // The modal may have confirmed a newer value meanwhile (syncVinculo): keep it.
      if (vinculos.get(aluno.id)?.state !== 'loading') continue;
      vinculos.set(aluno.id, entry);
      paintVinculo(aluno.id);
    }
  };
  await Promise.all(Array.from({ length: Math.min(4, queue.length) }, worker));
}

// Value confirmed by the instructor modal (load, reconciliation or save) also updates the column.
function syncVinculo(state, instrutorId) {
  vinculos.set(state.aluno.id, { state: 'ok', instrutorId });
  const nome = instrutorId === null ? null : state.accounts?.get(state.instrutores?.get(instrutorId)?.usuario_id)?.nome;
  if (nome && instrutorNomes) instrutorNomes.set(instrutorId, nome);
  paintVinculo(state.aluno.id);
}

function render() {
  const rows = document.createDocumentFragment();
  vinculoControls.clear();
  for (const aluno of alunos) {
    const user = users.get(aluno.usuario_id);
    const row = document.createElement('tr');
    const name = user ? user.nome : 'Dados do usuário indisponíveis';
    row.append(cell(name), cell(user ? user.email : 'Indisponível'));
    const status = cell('');
    if (user) {
      const badge = document.createElement('span');
      badge.className = `status-badge${user.ativo ? '' : ' inactive'}`;
      badge.textContent = user.ativo ? 'Ativo' : 'Inativo';
      status.append(badge);
    } else status.textContent = 'Indisponível';
    row.append(status, cell(formatAlunoDate(aluno.criado_em)));
    const actions = cell('');
    // TH-66: ações numa linha só. "Editar" fica visível; as demais vão para um menu
    // (dropdown Bootstrap local, navegável por teclado). Ao fechar o modal, o foco
    // volta para o botão do menu, já que o item some com o menu fechado.
    const group = document.createElement('div');
    group.className = 'row-actions';
    const more = document.createElement('button');
    more.type = 'button';
    more.className = 'btn btn-sm btn-outline-secondary row-actions-more';
    more.dataset.action = 'menu';
    more.setAttribute('data-bs-toggle', 'dropdown');
    more.setAttribute('data-bs-popper-config', '{"strategy":"fixed"}');
    more.setAttribute('aria-expanded', 'false');
    more.setAttribute('aria-label', `Mais ações para ${name}`);
    more.textContent = '⋯';
    const edit = button('Editar', () => openEdit(user, edit));
    edit.className = 'btn btn-sm btn-outline-secondary';
    const change = button(user?.ativo === false ? 'Ativar' : 'Desativar', () => openStatus(user, more));
    change.className = 'dropdown-item';
    change.dataset.action = 'status';
    // Instrutor atual visível na linha; o botão abre o fluxo do vínculo (TH-33) e recebe o foco de volta.
    const vinculo = cell('');
    vinculo.className = 'aluno-vinculo';
    const vinculoLabel = document.createElement('span');
    vinculoLabel.className = 'aluno-vinculo-nome';
    const instructor = button('Vincular', () => openResponsavel(aluno, instructor));
    instructor.className = 'btn btn-sm btn-outline-secondary aluno-vinculo-acao';
    instructor.dataset.action = 'responsavel';
    vinculo.append(vinculoLabel, instructor);
    vinculoControls.set(aluno.id, { label: vinculoLabel, button: instructor, name });
    paintVinculo(aluno.id);
    edit.setAttribute('aria-label', `Editar conta de ${name}`);
    change.setAttribute('aria-label', `${user?.ativo === false ? 'Ativar' : 'Desativar'} conta de ${name}`);
    edit.dataset.unavailable = String(!user);
    const self = user?.ativo === true && user.id === context.userId;
    change.dataset.unavailable = String(!user || self);
    const menu = document.createElement('ul');
    menu.className = 'dropdown-menu dropdown-menu-end';
    const entry = (...children) => {
      const li = document.createElement('li');
      li.append(...children);
      menu.append(li);
    };
    entry(change);
    if (self) {
      const explanation = document.createElement('span');
      explanation.id = `aluno-self-${aluno.id}`;
      explanation.className = 'dropdown-item-text small';
      explanation.textContent = 'Você não pode desativar a própria conta.';
      change.setAttribute('aria-describedby', explanation.id);
      entry(explanation);
    }
    const dropdown = document.createElement('div');
    dropdown.className = 'dropdown';
    dropdown.append(more, menu);
    group.append(edit, dropdown);
    actions.append(group);
    row.append(vinculo, actions);
    rows.append(row);
  }
  element('alunos-rows').replaceChildren(rows);
  text('alunos-count', `${alunos.length} ${alunos.length === 1 ? 'aluno' : 'alunos'}`);
  element('alunos-error').hidden = true;
  element('alunos-state').hidden = alunos.length !== 0;
  element('alunos-table-container').hidden = alunos.length === 0;
  const empty = document.createElement('p');
  empty.textContent = 'Nenhum aluno cadastrado.';
  element('alunos-state').replaceChildren(empty);
  if (profile && snapshotReady) {
    const create = button('Cadastrar aluno', () => openCreate(create));
    create.id = 'alunos-empty-create';
    element('alunos-state').append(create);
  }
  renderOptions();
  controls();
}

async function snapshot() {
  const results = await Promise.allSettled([
    getJson('/api/alunos'), getJson(`/api/usuarios?academia_id=${context.academiaId}`),
  ]);
  // Keep the load locked until both reads settle, even when one fails early.
  const failed = results.find((result) => result.status === 'rejected' && result.reason.status === 401)
    || results.find((result) => result.status === 'rejected');
  if (failed) throw failed.reason;
  const [records, accounts] = results.map((result) => result.value);
  if (!Array.isArray(records) || !records.every(validAluno) || !Array.isArray(accounts) || !accounts.every(validUser)
    || new Set(records.map((record) => record.id)).size !== records.length
    || new Set(records.map((record) => record.usuario_id)).size !== records.length
    || new Set(accounts.map((account) => account.id)).size !== accounts.length) throw new ApiError(502);
  alunos = records;
  users = new Map(accounts.map((user) => [user.id, user]));
  snapshotReady = true;
  uncertain = false;
  render();
}

async function loadProfiles() {
  if (profilesLoading) return;
  profilesLoading = true;
  profile = null;
  text('alunos-registration-info', 'Consultando disponibilidade do cadastro...');
  controls();
  try {
    const profiles = await getJson('/api/perfis');
    if (!Array.isArray(profiles) || profiles.some((item) => !item || parseId(item.id) === null
      || typeof item.nome !== 'string' || ![0, 1].includes(item.ativo))) throw new ApiError(502);
    profile = profiles.find((item) => item.nome === 'Aluno' && item.ativo === 1) || null;
    text('alunos-registration-info', profile ? 'Cadastro disponível para novas contas e usuários elegíveis.'
      : 'Cadastro indisponível: o perfil Aluno está ausente ou inativo. Procure a administração.');
  } catch (error) {
    if (!sessionExpired(error)) text('alunos-registration-info', `Cadastro indisponível. ${errorMessage(error)} Use Atualizar listagem para consultar novamente.`);
  } finally {
    profilesLoading = false;
    if (snapshotReady) render();
    controls();
  }
}

export async function loadAlunos() {
  if (!context || loading || submitting || profilesLoading || responsavel.aluno) return;
  visited = true;
  loading = true;
  snapshotReady = false;
  element('alunos-error').hidden = true;
  element('alunos-table-container').hidden = true;
  element('alunos-state').hidden = false;
  const spinner = document.createElement('span');
  spinner.className = 'spinner-border spinner-border-sm';
  spinner.setAttribute('aria-hidden', 'true');
  const message = document.createElement('p');
  message.textContent = 'Carregando alunos...';
  element('alunos-state').replaceChildren(spinner, message);
  text('alunos-count', 'Consultando');
  text('alunos-feedback', '');
  controls();
  // Profile failures must not determine the result of the independent listing.
  const metadata = loadProfiles();
  let links = null;
  try {
    await snapshot();
    links = loadVinculos();
    if (accountUnconfirmed) {
      accountUnconfirmed = false;
      element('aluno-create-mode').value = 'existing';
      element('aluno-existing-user').value = '';
      text('aluno-create-feedback', 'Dados atualizados. Confira as contas elegíveis e selecione explicitamente a conta desejada.');
    }
  } catch (error) {
    if (!sessionExpired(error)) {
      text('alunos-error-title', error.status === 403 ? 'Sem permissão para consultar alunos.' : 'Não foi possível carregar os alunos.');
      text('alunos-error-message', errorMessage(error));
      text('alunos-count', error.status === 403 ? 'Sem permissão' : 'Indisponível');
      element('alunos-state').hidden = true;
      element('alunos-error').hidden = false;
    }
  } finally {
    loading = false;
    controls();
    await metadata;
    await links;
  }
}

export function visitAlunos() {
  if (context && !visited) return loadAlunos();
}

function showModal(name, opener, focus) {
  const recovering = name === 'create' && (pendingUser !== null || accountUnconfirmed);
  if (loading || submitting || (responsavel.aluno && name !== 'responsavel') || (!snapshotReady && !recovering)) return;
  openers.set(name, opener);
  const modal = element(`aluno-${name}-modal`);
  modal.addEventListener('shown.bs.modal', () => element(focus).focus(), { once: true });
  window.bootstrap.Modal.getOrCreateInstance(modal).show();
}

function hideModal(name) {
  allowHide = true;
  window.bootstrap?.Modal.getInstance(element(`aluno-${name}-modal`))?.hide();
  allowHide = false;
}

function openCreate(opener) {
  if (!profile && pendingUser === null && !accountUnconfirmed) return;
  if (!pendingUser && !accountUnconfirmed) {
    text('aluno-create-feedback', uncertain ? 'Atualize os dados antes de realizar outra escrita.' : '');
  }
  renderOptions();
  controls();
  showModal('create', opener, pendingUser ? (element('aluno-complete').disabled ? 'aluno-end-attempt' : 'aluno-complete') : accountUnconfirmed || uncertain
    ? 'aluno-reconcile' : 'aluno-create-mode');
}

function openEdit(user, opener) {
  if (!user || uncertain || submitting || loading) return;
  selectedUser = user.id;
  element('aluno-edit-name').value = user.nome;
  element('aluno-edit-email').value = user.email;
  for (const field of ['name', 'email']) element(`aluno-edit-${field}`).removeAttribute('aria-invalid');
  text('aluno-edit-feedback', '');
  showModal('edit', opener, 'aluno-edit-name');
}

function openStatus(user, opener) {
  if (!user || uncertain || submitting || loading || (user.ativo && user.id === context.userId)) return;
  selectedUser = user.id;
  desiredStatus = !user.ativo;
  text('aluno-status-question', `${desiredStatus ? 'Ativar' : 'Desativar'} a conta de ${user.nome}?`);
  text('aluno-status-explanation', desiredStatus ? 'A conta voltará a permitir autenticação conforme as regras do servidor.'
    : 'Desativar a conta impede que o usuário faça login. O cadastro como Aluno será preservado.');
  text('aluno-status-feedback', '');
  text('aluno-status-submit', desiredStatus ? 'Ativar conta' : 'Desativar conta');
  showModal('status', opener, 'aluno-status-submit');
}

function responsavelError(error) {
  return ({ 400: 'Seleção ou cadastro não está elegível. Atualize os dados.',
    403: 'Sua conta não tem permissão para esta operação.',
    404: 'Aluno ou instrutor indisponível. Atualize os dados.',
    409: 'Os dados mudaram. Atualize antes de tentar novamente.' })[error.status] || errorMessage(error);
}

function readResponsavel(data) {
  if (!data || Array.isArray(data) || Object.keys(data).length !== 1
    || !Object.hasOwn(data, 'instrutor_id')
    || (data.instrutor_id !== null && parseId(data.instrutor_id) === null)) throw new ApiError(502);
  return data.instrutor_id;
}

function eligibleResponsavelUser(state, user, role) {
  const perfil = user && state.profiles.get(user.perfil_id);
  return !!user && validUser(user) && user.ativo === true
    && perfil?.ativo === 1 && perfil.nome === role;
}

function selectedResponsavel(state) {
  const id = parseId(element('aluno-responsavel-select').value);
  const candidate = id && state.candidates?.get(id);
  return candidate && candidate.id === id && state.instrutores.get(id) === candidate
    && eligibleResponsavelUser(state, state.accounts.get(candidate.usuario_id), 'Instrutor') ? candidate : null;
}

function responsavelControls() {
  const state = responsavel;
  const pending = !!state.aluno && unconfirmedResponsaveis.has(state.aluno.id);
  const locked = submitting || !!state.loading || responsavelClosing;
  const ready = !!state.ready && state.current !== undefined && state.eligible && !state.needsRefresh && !pending;
  element('aluno-responsavel-form').setAttribute('aria-busy', String(locked));
  for (const control of element('aluno-responsavel-modal').querySelectorAll('button')) control.disabled = submitting || responsavelClosing;
  element('aluno-responsavel-refresh').disabled = locked || pending;
  element('aluno-responsavel-reconcile').hidden = !pending;
  element('aluno-responsavel-reconcile').disabled = locked;
  element('aluno-responsavel-select').disabled = locked || !ready || !state.candidates?.size;
  const selected = state.aluno && selectedResponsavel(state);
  element('aluno-responsavel-submit').disabled = locked || !ready || !selected || selected.id === state.current;
  text('aluno-responsavel-submit', state.current === null ? 'Definir instrutor' : 'Alterar instrutor');
}

function renderResponsavel() {
  const state = responsavel;
  if (!state.aluno) return;
  const current = state.instrutores?.get(state.current);
  const account = current && state.accounts?.get(current.usuario_id);
  const aluno = state.accounts?.get(state.aluno.usuario_id);
  if (aluno) text('aluno-responsavel-aluno', aluno.nome);
  text('aluno-responsavel-current', state.current === undefined ? 'Responsável não disponível.'
    : state.current === null ? 'Nenhum instrutor definido' : account ? `${account.nome} — ${account.email}`
      : 'Dados do responsável indisponíveis.');
  text('aluno-responsavel-history', state.current && state.ready && !state.candidates.has(state.current)
    ? 'Indisponível para nova seleção' : '');
  const placeholder = document.createElement('option');
  placeholder.value = '';
  placeholder.textContent = 'Selecione um instrutor';
  const options = [placeholder];
  for (const candidate of state.candidates?.values() || []) {
    const user = state.accounts.get(candidate.usuario_id);
    const option = document.createElement('option');
    option.value = candidate.id;
    option.textContent = `${user.nome} — ${user.email}`;
    options.push(option);
  }
  element('aluno-responsavel-select').replaceChildren(...options);
  element('aluno-responsavel-select').value = '';
  text('aluno-responsavel-help', !state.ready ? 'Lista de instrutores indisponível. Atualize os dados.'
    : !state.eligible ? 'O cadastro do aluno não está elegível para alteração do responsável.'
      : !state.candidates.size ? 'Nenhum instrutor válido disponível.'
        : 'Selecione um instrutor ativo da academia. Não é possível remover o responsável.');
  controls();
}

function clearResponsavel() {
  responsavelGeneration++;
  responsavel = { aluno: null };
  responsavelClosing = false;
  element('aluno-responsavel-select').replaceChildren();
  element('aluno-responsavel-select').value = '';
  for (const field of ['aluno', 'current', 'history', 'help', 'feedback']) text(`aluno-responsavel-${field}`, '');
  controls();
}

function openResponsavel(aluno, opener) {
  if (loading || submitting || responsavelClosing || uncertain || !snapshotReady || responsavel.aluno) return;
  responsavel = { aluno: { id: aluno.id, usuario_id: aluno.usuario_id }, generation: ++responsavelGeneration,
    current: undefined, ready: false, candidates: new Map() };
  text('aluno-responsavel-aluno', users.get(aluno.usuario_id)?.nome || 'Dados do aluno indisponíveis');
  text('aluno-responsavel-current', 'Carregando responsável...');
  text('aluno-responsavel-history', '');
  text('aluno-responsavel-help', 'Carregando instrutores...');
  text('aluno-responsavel-feedback', '');
  element('aluno-responsavel-select').replaceChildren();
  element('aluno-responsavel-select').value = '';
  showModal('responsavel', opener, 'aluno-responsavel-cancel');
  return loadResponsavel(true);
}

function responsavelOperation(state) {
  const generation = state.generation;
  const alunoId = state.aluno.id;
  return () => responsavelGeneration === generation && responsavel === state && responsavel.aluno?.id === alunoId;
}

function observedResponsavel(state, observed, desired) {
  state.current = observed;
  syncVinculo(state, observed);
  unconfirmedResponsaveis.delete(state.aluno.id);
  state.needsRefresh = observed !== desired;
  renderResponsavel();
  text('aluno-responsavel-feedback', observed === desired
    ? 'Responsável atual confirmado após consulta.'
    : 'O responsável observado é diferente do solicitado. Atualize os dados e escolha novamente antes de salvar.');
}

async function loadResponsavel(opening = false) {
  const state = responsavel;
  if (!state.aluno || state.loading || submitting || responsavelClosing || (unconfirmedResponsaveis.has(state.aluno.id) && !opening)) return;
  const active = responsavelOperation(state);
  state.loading = true;
  state.ready = false;
  state.needsRefresh = true;
  state.instrutores = new Map();
  state.accounts = new Map();
  state.profiles = new Map();
  state.candidates = new Map();
  text('aluno-responsavel-current', 'Carregando responsável...');
  text('aluno-responsavel-help', 'Carregando instrutores...');
  text('aluno-responsavel-feedback', '');
  element('aluno-responsavel-select').replaceChildren();
  element('aluno-responsavel-select').value = '';
  controls();
  const results = await Promise.allSettled([
    getJson(`/api/alunos/${state.aluno.id}/instrutor`), getJson('/api/instrutores'),
    getJson(`/api/usuarios?academia_id=${context.academiaId}`), getJson('/api/perfis'),
  ]);
  if (!active()) return;
  try {
    const expired = results.find((item) => item.status === 'rejected' && item.reason.status === 401);
    if (expired) { sessionExpired(expired.reason); return; }
    let failure;
    state.current = undefined;
    try {
      if (results[0].status === 'rejected') throw results[0].reason;
      state.current = readResponsavel(results[0].value);
    } catch (error) { failure = error; }
    try {
      const metadata = results.slice(1);
      const rejected = metadata.find((item) => item.status === 'rejected');
      if (rejected) throw rejected.reason;
      const [records, accounts, profiles] = metadata.map((item) => item.value);
      if (!Array.isArray(records) || !records.every((item) => item && parseId(item.id) !== null
        && parseId(item.usuario_id) !== null && typeof item.criado_em === 'string')
        || !Array.isArray(accounts) || !accounts.every(validUser)
        || !Array.isArray(profiles) || !profiles.every((item) => item && parseId(item.id) !== null
          && typeof item.nome === 'string' && [0, 1].includes(item.ativo))
        || [records, accounts, profiles].some((items) => new Set(items.map((item) => item.id)).size !== items.length)
        || new Set(records.map((item) => item.usuario_id)).size !== records.length) throw new ApiError(502);
      state.instrutores = new Map(records.map((item) => [item.id, item]));
      state.accounts = new Map(accounts.map((item) => [item.id, item]));
      state.profiles = new Map(profiles.map((item) => [item.id, item]));
      state.candidates = new Map(records.filter((item) => eligibleResponsavelUser(state,
        state.accounts.get(item.usuario_id), 'Instrutor')).map((item) => [item.id, item]));
      state.eligible = eligibleResponsavelUser(state, state.accounts.get(state.aluno.usuario_id), 'Aluno');
      state.ready = true;
    } catch (error) { failure ||= error; }
    state.needsRefresh = !!failure;
    if (state.current !== undefined) syncVinculo(state, state.current);
    renderResponsavel();
    if (failure) text('aluno-responsavel-feedback', responsavelError(failure));
    else if (unconfirmedResponsaveis.has(state.aluno.id)) {
      observedResponsavel(state, state.current, unconfirmedResponsaveis.get(state.aluno.id));
    }
  } finally {
    if (active()) { state.loading = false; controls(); }
  }
}

async function reconcileResponsavel(state = responsavel) {
  const active = responsavelOperation(state);
  const desired = unconfirmedResponsaveis.get(state.aluno.id);
  try {
    const observed = readResponsavel(await getJson(`/api/alunos/${state.aluno.id}/instrutor`));
    if (active()) observedResponsavel(state, observed, desired);
  } catch (error) {
    if (active() && !sessionExpired(error)) {
      state.needsRefresh = true;
      text('aluno-responsavel-feedback', `Não foi possível confirmar a alteração. Consulte o responsável atual. ${responsavelError(error)}`);
    }
  }
}

async function retryResponsavel() {
  if (!responsavel.aluno || submitting || responsavelClosing || responsavel.loading || !unconfirmedResponsaveis.has(responsavel.aluno.id)) return;
  const state = responsavel;
  const active = responsavelOperation(state);
  submitting = true;
  controls();
  text('aluno-responsavel-feedback', 'Consultando o responsável atual...');
  try { await reconcileResponsavel(state); }
  finally { if (active()) { submitting = false; controls(); } }
}

async function submitResponsavel(event) {
  event.preventDefault();
  const state = responsavel;
  if (!state.aluno || submitting || state.loading || !state.ready || state.needsRefresh
    || responsavelClosing || state.current === undefined || unconfirmedResponsaveis.has(state.aluno.id)
    || !eligibleResponsavelUser(state, state.accounts.get(state.aluno.usuario_id), 'Aluno')) return;
  const candidate = selectedResponsavel(state);
  if (!candidate) { operationFeedback('responsavel', 'Selecione um instrutor válido da lista.'); return; }
  if (candidate.id === state.current) return;
  const active = responsavelOperation(state);
  const previous = state.current;
  submitting = true;
  unconfirmedResponsaveis.set(state.aluno.id, candidate.id);
  controls();
  text('aluno-responsavel-feedback', 'Salvando...');
  try {
    const saved = readResponsavel(await putJson(`/api/alunos/${state.aluno.id}/instrutor`, { instrutor_id: candidate.id }));
    if (!active()) return;
    if (saved !== candidate.id) throw new ApiError(502);
    state.current = saved;
    unconfirmedResponsaveis.delete(state.aluno.id);
    syncVinculo(state, saved);
    renderResponsavel();
    operationFeedback('responsavel', previous === null ? 'Instrutor definido com sucesso.' : 'Instrutor alterado com sucesso.');
  } catch (error) {
    if (!active() || sessionExpired(error)) return;
    if (ambiguous(error)) {
      text('aluno-responsavel-feedback', 'Não foi possível confirmar a alteração. Consulte o responsável atual.');
      await reconcileResponsavel(state);
    } else {
      unconfirmedResponsaveis.delete(state.aluno.id);
      state.needsRefresh = true;
      operationFeedback('responsavel', responsavelError(error));
    }
  } finally { if (active()) { submitting = false; controls(); } }
}

function validFields(prefix, password = false) {
  const fields = ['name', 'email', ...(password ? ['password'] : [])];
  for (const field of fields) {
    const input = element(`aluno-${prefix}-${field}`);
    input.setCustomValidity(field === 'name' && !input.value.trim() ? 'Informe um nome.' : '');
    input.setAttribute('aria-invalid', String(!input.validity.valid));
  }
  return element(`aluno-${prefix}-form`).reportValidity();
}

function operationFeedback(name, message) {
  text(`aluno-${name}-feedback`, message);
  element(`aluno-${name}-feedback`).focus();
}

function completed(aluno) {
  if (!validAluno(aluno) || aluno.usuario_id !== pendingUser) throw new ApiError(502);
  if (!alunos.some((item) => item.id === aluno.id)) alunos.push(aluno);
  // A new Aluno has no instructor yet; without this the column would stay "Consultando...".
  if (!vinculos.has(aluno.id)) vinculos.set(aluno.id, { state: 'ok', instrutorId: null });
  pendingUser = null;
  accountUnconfirmed = false;
  uncertain = false;
  element('aluno-create-form').reset();
  render();
  hideModal('create');
  text('alunos-feedback', 'Aluno cadastrado com sucesso.');
}

async function createAlunoRecord() {
  try {
    const aluno = await postJson('/api/alunos', { usuario_id: pendingUser });
    completed(aluno);
  } catch (error) {
    if (sessionExpired(error)) return;
    uncertain = ambiguous(error) || error.status === 409;
    operationFeedback('create', `Conta de usuário confirmada: ${users.get(pendingUser)?.nome || 'Conta'} (ID ${pendingUser}). O cadastro como Aluno não foi confirmado. ${errorMessage(error)} Use Tentar concluir cadastro do aluno; os dados serão consultados antes de uma nova tentativa.`);
  }
}

async function submitCreate(event) {
  event.preventDefault();
  if (submitting || loading || uncertain || !profile || !snapshotReady || pendingUser || accountUnconfirmed) return;
  const existing = element('aluno-create-mode').value === 'existing';
  if (!existing && !validFields('create', true)) return;
  const chosen = element('aluno-existing-user').value;
  if (existing && !eligibleUsers().some((user) => user.id === chosen)) {
    operationFeedback('create', 'Selecione uma conta elegível.');
    return;
  }
  submitting = true;
  controls();
  text('aluno-create-feedback', 'Cadastrando aluno...');
  try {
    if (existing) pendingUser = chosen;
    else {
      // The password exists only in the input and this request DTO. Clear the
      // input immediately after dispatch, including synchronous validation errors.
      let request;
      try {
        request = postJson('/api/usuarios', { academia_id: context.academiaId, perfil_id: profile.id,
          nome: element('aluno-create-name').value, email: element('aluno-create-email').value,
          senha: element('aluno-create-password').value });
      } finally { element('aluno-create-password').value = ''; }
      const user = await request;
      if (!validUser(user)) throw new ApiError(502);
      users.set(user.id, user);
      pendingUser = user.id;
    }
    await createAlunoRecord();
  } catch (error) {
    if (!sessionExpired(error)) {
      accountUnconfirmed = ambiguous(error);
      uncertain = accountUnconfirmed;
      operationFeedback('create', accountUnconfirmed
        ? 'O resultado da criação da conta não pôde ser confirmado. Atualize os dados antes de tentar novamente.' : errorMessage(error));
    }
  } finally {
    element('aluno-create-password').value = '';
    submitting = false;
    controls();
  }
}

async function completePending() {
  if (submitting || loading || !pendingUser || !profile) return;
  submitting = true;
  controls();
  text('aluno-create-feedback', 'Consultando o cadastro antes de concluir...');
  try {
    await snapshot();
    const existing = alunos.find((aluno) => aluno.usuario_id === pendingUser);
    if (existing) completed(existing);
    else if (!eligibleUsers().some((user) => user.id === pendingUser)) {
      operationFeedback('create', 'A conta não está mais elegível. Procure a administração.');
    } else await createAlunoRecord();
  } catch (error) {
    if (!sessionExpired(error)) operationFeedback('create', `Não foi possível reconciliar o cadastro. ${errorMessage(error)}`);
  } finally { submitting = false; controls(); }
}

function endPendingAttempt() {
  if (submitting || loading || pendingUser === null) return;
  // Ending an attempt discards only local registration state. The confirmed
  // account remains intact, and an uncertain write still requires a refresh.
  pendingUser = null;
  accountUnconfirmed = false;
  element('aluno-create-form').reset();
  element('aluno-create-mode').value = 'new';
  element('aluno-existing-user').value = '';
  element('aluno-create-password').value = '';
  for (const field of ['name', 'email', 'password']) {
    element(`aluno-create-${field}`).setCustomValidity('');
    element(`aluno-create-${field}`).removeAttribute('aria-invalid');
  }
  text('aluno-create-feedback', uncertain
    ? 'Tentativa encerrada. A conta de usuário permanece intacta. Atualize os dados antes de outra escrita.'
    : 'Tentativa encerrada. A conta de usuário permanece intacta.');
  renderOptions();
  controls();
  element('aluno-create-mode').focus();
}

async function updateUser(name, dto) {
  if (submitting || loading || uncertain || !selectedUser || !snapshotReady) return;
  const userId = selectedUser;
  submitting = true;
  controls();
  text(`aluno-${name}-feedback`, 'Salvando...');
  try {
    const user = await putJson(`/api/usuarios/${userId}${name === 'status' ? '/status' : ''}`, dto);
    if (!validUser(user) || user.id !== userId) throw new ApiError(502);
    users.set(user.id, user);
    render();
    hideModal(name);
    text('alunos-feedback', name === 'edit' ? 'Dados da conta atualizados.' : 'Situação da conta atualizada.');
  } catch (error) {
    if (!sessionExpired(error)) {
      uncertain = ambiguous(error);
      const message = uncertain ? 'O resultado da alteração não pôde ser confirmado. Feche este diálogo e atualize a listagem antes de tentar novamente.'
        : errorMessage(error);
      operationFeedback(name, message);
      if (uncertain) text('alunos-feedback', message);
    }
  } finally { submitting = false; controls(); }
}

export function initAlunos(authContext) {
  context = authContext;
  if (initialized) return;
  initialized = true;
  element('refresh-alunos').addEventListener('click', loadAlunos);
  element('retry-alunos').addEventListener('click', loadAlunos);
  element('create-aluno').addEventListener('click', (event) => openCreate(event.currentTarget));
  element('aluno-create-mode').addEventListener('change', () => {
    element('aluno-existing-user').value = '';
    controls();
  });
  element('aluno-existing-user').addEventListener('change', controls);
  element('aluno-create-form').addEventListener('submit', submitCreate);
  element('aluno-complete').addEventListener('click', completePending);
  element('aluno-end-attempt').addEventListener('click', endPendingAttempt);
  element('aluno-reconcile').addEventListener('click', loadAlunos);
  element('aluno-edit-form').addEventListener('submit', (event) => {
    event.preventDefault();
    if (submitting || !validFields('edit')) return;
    return updateUser('edit', { nome: element('aluno-edit-name').value, email: element('aluno-edit-email').value });
  });
  element('aluno-status-submit').addEventListener('click', () => updateUser('status', { ativo: desiredStatus }));
  element('aluno-responsavel-select').addEventListener('change', responsavelControls);
  element('aluno-responsavel-form').addEventListener('submit', submitResponsavel);
  element('aluno-responsavel-refresh').addEventListener('click', () => loadResponsavel());
  element('aluno-responsavel-reconcile').addEventListener('click', retryResponsavel);
  for (const name of ['create', 'edit', 'status', 'responsavel']) {
    const modal = element(`aluno-${name}-modal`);
    modal.addEventListener('hide.bs.modal', (event) => {
      if (submitting && !allowHide) event.preventDefault();
      else if (name === 'responsavel') {
        responsavelClosing = true;
        responsavelGeneration++;
        controls();
      }
    });
    modal.addEventListener('hidden.bs.modal', () => {
      if (name === 'responsavel') clearResponsavel();
      element('aluno-create-password').value = '';
      const opener = openers.get(name);
      (opener?.isConnected && !opener.disabled ? opener : element('create-aluno').disabled
        ? element('refresh-alunos') : element('create-aluno')).focus();
    });
  }
  for (const prefix of ['create', 'edit']) {
    for (const field of ['name', 'email']) element(`aluno-${prefix}-${field}`).addEventListener('input', (event) => {
      event.target.setCustomValidity('');
      event.target.removeAttribute('aria-invalid');
    });
  }
  window.addEventListener('pagehide', () => { element('aluno-create-password').value = ''; });
}
