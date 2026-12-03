import { ApiError, getJson, postJson, putWithoutBody, parseId, parseCentavos, parseDuracao } from './api.js';
import { formatarValor } from './planos.js';

const element = (id) => document.getElementById(id);
const text = (id, value) => { element(id).textContent = value; };
const kinds = ['create', 'cancel'];
let context;
let initialized = false;
let generation = 0;
let visited = false;
let loading = false;
let writingOwner = null;
let checking = false;
let closing = false;
let ready = false;
let denied = false;
let records = new Map();
let alunos = new Map();
let users = new Map();
let dialog = null;
let pending = null;
const openers = new Map();

function isWriting() { return writingOwner !== null; }

function releaseWrite(attempt) {
  if (writingOwner === attempt) writingOwner = null;
}

export function formatMatriculaDate(value) {
  if (typeof value !== 'string') return 'Data indisponível';
  const match = /^(\d{4})-(\d{2})-(\d{2}) (\d{2}):(\d{2}):(\d{2})$/.exec(value);
  if (!match) return 'Data indisponível';
  const [, year, month, day, hour, minute, second] = match;
  const y = Number(year), m = Number(month), d = Number(day);
  const leap = y % 4 === 0 && (y % 100 !== 0 || y % 400 === 0);
  const days = [31, leap ? 29 : 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31];
  if (m < 1 || m > 12 || d < 1 || d > days[m - 1]
    || Number(hour) > 23 || Number(minute) > 59 || Number(second) > 59) return 'Data indisponível';
  return `${day}/${month}/${year} ${hour}:${minute}:${second} UTC`;
}

function validMatricula(value) {
  return value && !Array.isArray(value) && Object.keys(value).length === 12
    && ['id', 'academia_id', 'aluno_id', 'plano_id'].every((key) => parseId(value[key]) !== null)
    && value.academia_id === context.academiaId && typeof value.nome_plano_contratado === 'string'
    && parseCentavos(value.valor_contratado_centavos) !== null
    && parseDuracao(value.duracao_contratada_dias) !== null
    && ['data_inicio', 'data_fim', 'criado_em'].every((key) => formatMatriculaDate(value[key]) !== 'Data indisponível')
    && value.data_fim > value.data_inicio && ['ATIVA', 'INATIVA', 'CANCELADA'].includes(value.situacao)
    && (value.cancelado_em === null ? value.situacao !== 'CANCELADA'
      : value.situacao === 'CANCELADA' && formatMatriculaDate(value.cancelado_em) !== 'Data indisponível'
        && value.cancelado_em >= value.data_inicio && value.cancelado_em < value.data_fim);
}

function validAluno(value) {
  return value && parseId(value.id) !== null && parseId(value.usuario_id) !== null
    && typeof value.criado_em === 'string';
}

function validUser(value) {
  return value && parseId(value.id) !== null && value.academia_id === context.academiaId
    && parseId(value.perfil_id) !== null && typeof value.nome === 'string'
    && typeof value.email === 'string' && typeof value.ativo === 'boolean';
}

function validProfile(value) {
  return value && parseId(value.id) !== null && typeof value.nome === 'string' && [0, 1].includes(value.ativo);
}

function validPlano(value) {
  return value && parseId(value.id) !== null && value.academia_id === context.academiaId
    && typeof value.nome === 'string' && (value.descricao === null || typeof value.descricao === 'string')
    && parseCentavos(value.valor_centavos) !== null && parseDuracao(value.duracao_dias) !== null
    && typeof value.ativo === 'boolean' && typeof value.criado_em === 'string';
}

function collection(values, validate) {
  if (!Array.isArray(values) || !values.every(validate)
    || new Set(values.map((value) => value.id)).size !== values.length) throw new ApiError(502);
  return new Map(values.map((value) => [value.id, value]));
}

function errorMessage(error) {
  return ({ 0: 'Não foi possível conectar ao TrainingHub. A conexão pode ter expirado.',
    400: 'Confira a seleção e a elegibilidade do aluno e do plano. A duração precisa permitir uma vigência válida.',
    403: 'Sua conta não tem permissão para esta operação.',
    404: 'Recurso indisponível. Atualize os dados antes de outra operação.',
    409: 'Os dados ou a situação mudaram. Consulte novamente antes de outra operação.',
    500: 'Não foi possível concluir a operação no servidor.',
    502: 'Resposta incompatível do servidor.' })[error.status] || 'Não foi possível concluir a operação.';
}

function sessionExpired(error) {
  if (error.status !== 401) return false;
  resetMatriculas();
  element('authenticated-app').hidden = true;
  location.replace('/login.html');
  return true;
}

function controls() {
  const busy = loading || isWriting() || checking || closing;
  element('matriculas-auxiliary-warning').hidden = !element('matriculas-auxiliary-warning').textContent;
  element('matriculas-panel').setAttribute('aria-busy', String(busy));
  element('refresh-matriculas').disabled = !context || busy || !!dialog;
  element('retry-matriculas').disabled = !context || busy;
  element('create-matricula').disabled = !context || busy || !ready || denied || !!pending || !!dialog;
  if (element('matriculas-empty-create')) element('matriculas-empty-create').disabled = element('create-matricula').disabled;
  for (const action of element('matriculas-rows').querySelectorAll('button')) {
    action.disabled = !context || busy || !ready || denied || !!pending || !!dialog;
  }
  for (const kind of kinds) {
    const modal = element(`matricula-${kind}-modal`);
    modal.setAttribute('aria-busy', String(isWriting() || (dialog?.kind === kind && dialog.loading)));
    for (const control of modal.querySelectorAll('input, select, button')) {
      control.disabled = control.dataset.dismiss === 'true' ? isWriting()
        : !context || closing || isWriting() || !!pending || denied || !dialog || dialog.kind !== kind
          || dialog.loading || !dialog.loaded || !dialog.shown;
    }
  }
  if (dialog?.kind === 'create') element('matricula-create-submit').disabled ||= !selectedOptions(dialog);
  element('matriculas-uncertain').hidden = pending === null;
  element('matriculas-reconcile').disabled = !context || busy || !!dialog;
  element('matriculas-resume').hidden = !pending?.checked;
  element('matriculas-resume').disabled = !context || busy || !!dialog;
}

function button(label, action) {
  const result = document.createElement('button');
  result.type = 'button';
  result.className = 'btn btn-outline-secondary';
  result.textContent = label;
  result.addEventListener('click', action);
  return result;
}

function cell(label, value) {
  const td = document.createElement('td');
  const caption = document.createElement('span');
  caption.className = 'matriculas-mobile-label';
  caption.textContent = label;
  caption.setAttribute('aria-hidden', 'true');
  const content = document.createElement('span');
  content.textContent = value;
  td.append(caption, content);
  return td;
}

function alunoLabel(id, sourceAlunos = alunos, sourceUsers = users) {
  const aluno = sourceAlunos.get(id);
  const user = aluno && sourceUsers.get(aluno.usuario_id);
  return user ? `${user.nome} — ${user.email}` : `Aluno ID ${id} — dados indisponíveis`;
}

function render() {
  const rows = document.createDocumentFragment();
  for (const value of records.values()) {
    const row = document.createElement('tr');
    const label = alunoLabel(value.aluno_id);
    row.append(cell('Aluno', label), cell('Plano contratado', value.nome_plano_contratado),
      cell('Valor', formatarValor(value.valor_contratado_centavos)),
      cell('Duração', `${value.duracao_contratada_dias} ${value.duracao_contratada_dias === '1' ? 'dia' : 'dias'}`),
      cell('Início', formatMatriculaDate(value.data_inicio)), cell('Fim', formatMatriculaDate(value.data_fim)));
    const status = cell('Situação', '');
    const badge = status.children[1];
    badge.className = `status-badge${value.situacao === 'ATIVA' ? '' : ' inactive'}`;
    badge.setAttribute('data-status', value.situacao); // TH-66: cor por situação
    badge.textContent = value.situacao;
    const actions = cell('Ações', '—');
    if (value.situacao === 'ATIVA') {
      actions.children[1].textContent = '';
      const cancel = button('Cancelar matrícula', () => openCancel(value.id, cancel));
      cancel.setAttribute('aria-label', `Cancelar matrícula ${value.id} de ${label}`);
      actions.append(cancel);
    }
    row.append(status, actions);
    rows.append(row);
  }
  element('matriculas-rows').replaceChildren(rows);
  element('matriculas-error').hidden = true;
  element('matriculas-state').hidden = records.size !== 0;
  element('matriculas-table-container').hidden = records.size === 0;
  const empty = document.createElement('p');
  empty.textContent = 'Nenhuma matrícula cadastrada.';
  const create = button('Nova matrícula', () => openCreate(create));
  create.id = 'matriculas-empty-create';
  element('matriculas-state').replaceChildren(empty, create);
  text('matriculas-count', `${records.size} ${records.size === 1 ? 'matrícula' : 'matrículas'}`);
  controls();
}

export async function loadMatriculas() {
  if (!context || loading || isWriting() || checking || dialog) return;
  const token = ++generation;
  visited = loading = true;
  ready = false;
  element('matriculas-error').hidden = true;
  element('matriculas-table-container').hidden = true;
  element('matriculas-state').hidden = false;
  const spinner = document.createElement('span');
  spinner.className = 'spinner-border spinner-border-sm';
  spinner.setAttribute('aria-hidden', 'true');
  const message = document.createElement('p');
  message.textContent = 'Carregando matrículas...';
  element('matriculas-state').replaceChildren(spinner, message);
  text('matriculas-count', 'Consultando');
  text('matriculas-auxiliary-warning', '');
  controls();
  const results = await Promise.allSettled([getJson('/api/matriculas'), getJson('/api/alunos'),
    getJson(`/api/usuarios?academia_id=${context.academiaId}`)]);
  if (token !== generation) return;
  try {
    const expired = results.find((result) => result.status === 'rejected' && result.reason.status === 401);
    if (expired) { sessionExpired(expired.reason); return; }
    if (results[0].status === 'rejected') throw results[0].reason;
    records = collection(results[0].value, validMatricula);
    alunos = new Map();
    users = new Map();
    try {
      if (results[1].status === 'rejected') throw results[1].reason;
      alunos = collection(results[1].value, validAluno);
      if (results[2].status === 'rejected') throw results[2].reason;
      users = collection(results[2].value, validUser);
    } catch {
      text('matriculas-auxiliary-warning', 'Nomes dos alunos indisponíveis. O histórico permanece identificado pelo ID do Aluno. Use Atualizar para consultar novamente.');
    }
    ready = true;
    denied = false;
    render();
  } catch (error) {
    if (!sessionExpired(error)) {
      denied = error.status === 403;
      element('matriculas-state').hidden = true;
      element('matriculas-error').hidden = false;
      text('matriculas-error-title', denied ? 'Sem permissão para consultar matrículas.' : 'Não foi possível carregar as matrículas.');
      text('matriculas-error-message', errorMessage(error));
      text('matriculas-count', denied ? 'Sem permissão' : 'Indisponível');
    }
  } finally {
    if (token === generation) { loading = false; controls(); }
  }
}

export function visitMatriculas() { if (context && (!visited || !ready)) return loadMatriculas(); }

export function leaveMatriculas() {
  if (!initialized || isWriting() || checking) return;
  generation++;
  loading = visited = ready = false;
  if (dialog) closeDialog(dialog.kind);
  controls();
}

export function resetMatriculas() {
  generation++;
  context = null;
  writingOwner = null;
  checking = loading = visited = ready = denied = false;
  pending = null;
  records = new Map();
  alunos = new Map();
  users = new Map();
  if (initialized) {
    if (dialog) closeDialog(dialog.kind);
    element('matriculas-rows').replaceChildren();
    controls();
  }
}

function showDialog(view) {
  dialog = view;
  openers.set(view.kind, view.opener);
  const node = element(`matricula-${view.kind}-modal`);
  node.addEventListener('shown.bs.modal', () => {
    view.shown = true;
    controls();
    if (dialog === view) element(view.loaded ? view.kind === 'create'
      ? 'matricula-create-aluno' : 'matricula-cancel-submit' : `matricula-${view.kind}-feedback`).focus();
  }, { once: true });
  window.bootstrap.Modal.getOrCreateInstance(node).show();
  controls();
}

function closeDialog(kind) {
  const view = dialog;
  if (!view || view.kind !== kind) return;
  dialog = null;
  const node = element(`matricula-${kind}-modal`);
  const modal = window.bootstrap?.Modal.getInstance(node);
  if (modal && !view.shown) {
    closing = true;
    node.addEventListener('shown.bs.modal', () => modal.hide(), { once: true });
  } else modal?.hide();
  controls();
}

function canOpen() { return context && ready && !loading && !isWriting() && !checking && !closing && !pending && !dialog && !denied; }

function options(id, placeholder, values) {
  const first = document.createElement('option');
  first.value = '';
  first.textContent = placeholder;
  const entries = values.map(([value, label]) => {
    const option = document.createElement('option');
    option.value = value;
    option.textContent = label;
    return option;
  });
  element(id).replaceChildren(first, ...entries);
  element(id).value = '';
  element(id).removeAttribute('aria-invalid');
}

function eligibleAluno(view, aluno) {
  const user = aluno && view.users.get(aluno.usuario_id);
  const profile = user && view.profiles.get(user.perfil_id);
  return !!user && user.ativo === true && profile?.ativo === 1 && profile.nome === 'Aluno';
}

function selectedOptions(view) {
  if (!view.loaded) return null;
  const alunoId = parseId(element('matricula-create-aluno').value);
  const planoId = parseId(element('matricula-create-plano').value);
  const aluno = alunoId && view.alunos.get(alunoId);
  const plano = planoId && view.planos.get(planoId);
  return eligibleAluno(view, aluno) && plano?.ativo === true ? { aluno_id: aluno.id, plano_id: plano.id } : null;
}

async function openCreate(opener) {
  if (!canOpen()) return;
  const view = { kind: 'create', opener, loading: true, loaded: false };
  const token = generation;
  options('matricula-create-aluno', 'Selecione um aluno', []);
  options('matricula-create-plano', 'Selecione um plano', []);
  text('matricula-create-help', 'Consultando alunos e planos elegíveis...');
  text('matricula-create-feedback', 'Carregando dados para nova matrícula...');
  showDialog(view);
  const results = await Promise.allSettled([getJson('/api/alunos'),
    getJson(`/api/usuarios?academia_id=${context.academiaId}`), getJson('/api/perfis'), getJson('/api/planos')]);
  if (dialog !== view || token !== generation) return;
  try {
    const failure = results.find((result) => result.status === 'rejected' && result.reason.status === 401)
      || results.find((result) => result.status === 'rejected');
    if (failure) throw failure.reason;
    view.alunos = collection(results[0].value, validAluno);
    view.users = collection(results[1].value, validUser);
    view.profiles = collection(results[2].value, validProfile);
    view.planos = collection(results[3].value, validPlano);
    const candidates = [...view.alunos.values()].filter((aluno) => eligibleAluno(view, aluno));
    const plans = [...view.planos.values()].filter((plano) => plano.ativo);
    options('matricula-create-aluno', 'Selecione um aluno', candidates.map((aluno) => [aluno.id, alunoLabel(aluno.id, view.alunos, view.users)]));
    options('matricula-create-plano', 'Selecione um plano', plans.map((plano) => [plano.id,
      `${plano.nome} — ${formatarValor(plano.valor_centavos)} — ${plano.duracao_dias} ${plano.duracao_dias === '1' ? 'dia' : 'dias'}`]));
    view.loaded = true;
    text('matricula-create-feedback', '');
    text('matricula-create-help', !candidates.length ? 'Nenhum aluno elegível disponível. O histórico permanece disponível.'
      : !plans.length ? 'Nenhum plano ativo disponível. O histórico permanece disponível.'
        : 'Selecione aluno e plano. O servidor confirma elegibilidade e gera snapshot e datas em UTC.');
  } catch (error) {
    if (!sessionExpired(error)) text('matricula-create-feedback', `${errorMessage(error)} Feche e abra novamente para atualizar as opções.`);
  } finally {
    if (dialog === view) {
      view.loading = false;
      controls();
      if (view.shown) element(view.loaded ? 'matricula-create-aluno' : 'matricula-create-feedback').focus();
    }
  }
}

async function readCancellation(view, prefix = '') {
  view.loading = true;
  view.loaded = false;
  text('matricula-cancel-feedback', 'Consultando situação atual...');
  controls();
  try {
    const value = await getJson(`/api/matriculas/${view.id}`);
    if (dialog !== view) return;
    if (!validMatricula(value) || value.id !== view.id) throw new ApiError(502);
    view.original = value;
    view.loaded = value.situacao === 'ATIVA';
    const previous = records.get(value.id);
    const changed = !previous || Object.entries(value).some(([key, field]) => previous[key] !== field);
    records.set(value.id, value);
    text('matricula-cancel-aluno', alunoLabel(value.aluno_id));
    text('matricula-cancel-plano', value.nome_plano_contratado);
    text('matricula-cancel-situacao', value.situacao);
    text('matricula-cancel-feedback', `${prefix}${view.loaded ? '' : 'Esta matrícula não está ativa e não pode ser cancelada.'}`);
    if (changed) render();
  } catch (error) {
    if (dialog === view && !sessionExpired(error)) text('matricula-cancel-feedback', errorMessage(error));
  } finally {
    if (dialog === view) {
      view.loading = false;
      controls();
      if (view.shown) element(view.loaded ? 'matricula-cancel-submit' : 'matricula-cancel-feedback').focus();
    }
  }
}

function openCancel(id, opener) {
  if (!canOpen() || records.get(id)?.situacao !== 'ATIVA') return;
  const view = { kind: 'cancel', id, opener, loading: true, loaded: false };
  for (const field of ['aluno', 'plano', 'situacao']) text(`matricula-cancel-${field}`, 'Consultando...');
  showDialog(view);
  return readCancellation(view);
}

async function submit(event) {
  event?.preventDefault();
  const view = dialog;
  if (!context || !view || !view.loaded || !view.shown || view.loading
    || closing || isWriting() || loading || checking || pending || denied) return;
  const dto = view.kind === 'create' ? selectedOptions(view) : null;
  if (view.kind === 'create' && !dto) {
    for (const field of ['aluno', 'plano']) element(`matricula-create-${field}`).setAttribute('aria-invalid', 'true');
    text('matricula-create-feedback', 'Selecione aluno e plano elegíveis nas opções disponíveis.');
    return;
  }
  if (view.kind === 'cancel' && view.original.situacao !== 'ATIVA') return;
  const actor = context;
  const attempt = {};
  writingOwner = attempt;
  text(`matricula-${view.kind}-feedback`, 'Salvando...');
  controls();
  try {
    const saved = view.kind === 'create' ? await postJson('/api/matriculas', dto)
      : await putWithoutBody(`/api/matriculas/${view.id}/cancelamento`);
    if (context !== actor || writingOwner !== attempt) return;
    if (!validMatricula(saved) || (view.kind === 'create'
      ? saved.aluno_id !== dto.aluno_id || saved.plano_id !== dto.plano_id
      : saved.id !== view.id || saved.situacao !== 'CANCELADA'
        || !Object.entries(view.original).every(([key, value]) => ['situacao', 'cancelado_em'].includes(key) || saved[key] === value))) throw new ApiError(502);
    releaseWrite(attempt);
    closeDialog(view.kind);
    text('matriculas-feedback', view.kind === 'create' ? 'Matrícula criada com sucesso.' : 'Matrícula cancelada com sucesso.');
    await loadMatriculas();
  } catch (error) {
    if (context !== actor || writingOwner !== attempt || sessionExpired(error)) return;
    if (error.status === 0 || error.status === 502 || error.status >= 500) {
      pending = { kind: view.kind, id: view.id, dto, checked: false };
      releaseWrite(attempt);
      closeDialog(view.kind);
      text('matriculas-uncertain-message', 'O resultado da escrita não pôde ser confirmado. Ela pode ter sido concluída. Verifique os dados antes de decidir por outra tentativa.');
    } else if (error.status === 409 && view.kind === 'cancel') {
      releaseWrite(attempt);
      await readCancellation(view, 'A situação mudou. Nenhum cancelamento foi repetido. ');
    } else {
      denied = error.status === 403;
      text(`matricula-${view.kind}-feedback`, errorMessage(error));
      element(`matricula-${view.kind}-feedback`).focus();
    }
  } finally {
    if (context === actor && writingOwner === attempt) { releaseWrite(attempt); controls(); }
  }
}

async function reconcile() {
  if (!context || !pending || loading || isWriting() || checking || closing || dialog) return;
  const attempt = pending;
  const actor = context;
  checking = true;
  text('matriculas-uncertain-message', 'Consultando estado atual. Nenhuma escrita será repetida.');
  controls();
  try {
    const value = await getJson(attempt.kind === 'create' ? '/api/matriculas' : `/api/matriculas/${attempt.id}`);
    if (context !== actor || pending !== attempt) return;
    if (attempt.kind === 'create') {
      records = collection(value, validMatricula);
      ready = true;
      render();
      const matching = [...records.values()].filter((item) => item.aluno_id === attempt.dto.aluno_id && item.plano_id === attempt.dto.plano_id).length;
      text('matriculas-uncertain-message', `${matching} matrícula(s) observada(s) para o aluno e plano selecionados. Duplicidades são permitidas: isso não prova autoria ou conclusão desta tentativa. A escrita ainda pode estar em processamento. Confira antes de decidir por outra contratação.`);
    } else {
      if (!validMatricula(value) || value.id !== attempt.id) throw new ApiError(502);
      records.set(value.id, value);
      render();
      text('matriculas-uncertain-message', `Situação atualmente observada: ${value.situacao}. Esta consulta não prova que a tentativa atual causou esse estado. Nenhum cancelamento foi repetido.`);
    }
    attempt.checked = true;
  } catch (error) {
    if (context !== actor || pending !== attempt || sessionExpired(error)) return;
    attempt.checked = attempt.kind === 'cancel' && error.status === 404;
    text('matriculas-uncertain-message', `${errorMessage(error)} O resultado da escrita anterior continua sem confirmação. Nenhuma escrita foi repetida.`);
  } finally {
    if (context === actor && pending === attempt) { checking = false; controls(); }
  }
}

export function initMatriculas(authContext) {
  resetMatriculas();
  context = authContext;
  if (initialized) { controls(); return; }
  initialized = true;
  element('refresh-matriculas').addEventListener('click', loadMatriculas);
  element('retry-matriculas').addEventListener('click', loadMatriculas);
  element('create-matricula').addEventListener('click', (event) => openCreate(event.currentTarget));
  element('matricula-create-form').addEventListener('submit', submit);
  element('matricula-cancel-submit').addEventListener('click', submit);
  element('matriculas-reconcile').addEventListener('click', reconcile);
  element('matriculas-resume').addEventListener('click', async () => {
    if (!pending?.checked || isWriting() || loading || checking || closing || dialog) return;
    pending = null;
    text('matriculas-feedback', 'Tentativa anterior encerrada por sua decisão. Confira a listagem antes de outra operação.');
    controls();
    await loadMatriculas();
  });
  for (const field of ['aluno', 'plano']) element(`matricula-create-${field}`).addEventListener('change', (event) => {
    event.target.removeAttribute('aria-invalid');
    controls();
  });
  for (const kind of kinds) {
    const node = element(`matricula-${kind}-modal`);
    node.addEventListener('hide.bs.modal', (event) => {
      if (isWriting()) { event.preventDefault(); return; }
      if (event.defaultPrevented) return;
      closing = true;
      if (dialog?.kind === kind) { dialog.shown = false; dialog = null; }
      controls();
    });
    node.addEventListener('hidden.bs.modal', () => {
      closing = false;
      if (dialog?.kind === kind) dialog = null;
      controls();
      const opener = openers.get(kind);
      const target = pending ? element('matriculas-uncertain-message')
        : opener?.isConnected && !opener.disabled ? opener : !element('create-matricula').disabled
          ? element('create-matricula') : !element('refresh-matriculas').disabled
            ? element('refresh-matriculas') : element('main-content');
      target.focus();
    });
  }
  controls();
}
