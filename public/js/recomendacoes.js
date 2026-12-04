import { ApiError, getJson, postJson, putJson, deleteJson, parseId, parseCentavos, videoLink } from './api.js';
import { GRUPOS } from './exercicios.js';

// TH-59: review of the recommendations saved by TH-58. The instructor (or ADMIN/GESTOR)
// generates a draft, reviews the distribution by day, adjusts the items and approves or
// rejects it. The API is the authority for every rule; this module only explains answers.
const element = (id) => document.getElementById(id);
const text = (id, value) => { element(id).textContent = value; };
const STATUS = new Map([['RASCUNHO', 'Rascunho'], ['APROVADA', 'Aprovada'], ['REJEITADA', 'Rejeitada']]);
const MOTIVOS = new Map([
  ['SEM_EXERCICIOS_COMPATIVEIS', 'Não há exercícios ativos e compatíveis com as restrições do aluno nos grupos escolhidos.'],
  ['GRUPOS_INSUFICIENTES', 'Há menos grupos musculares disponíveis do que dias por semana. Reduza os dias ou inclua mais grupos.'],
]);
const UNCERTAIN = 'Não foi possível confirmar o resultado da operação. Ela pode ter sido concluída. Confira os dados antes de tentar novamente.';
const DECIDED = 'Esta recomendação já foi aprovada ou rejeitada, possivelmente por outra pessoa. Os dados foram atualizados.';
const GONE = 'Recomendação não disponível: ela não existe ou o aluno não está mais vinculado a você.';
const GERAR = {
  400: 'Confira os parâmetros: dias por semana de 1 a 6 e exercícios por dia de 1 a 10. O aluno precisa estar elegível (conta e perfil ativos).',
  403: 'Sua conta não tem permissão para gerar recomendações.',
  404: 'Aluno não disponível: inexistente ou sem vínculo com você.',
};
const AJUSTE = {
  400: 'Ajuste recusado. Confira séries, repetições, descanso e dia. O exercício precisa estar ativo e fora dos grupos com restrição ativa do aluno.',
  404: 'Recomendação, item ou exercício não disponível. Os dados foram atualizados.',
  409: 'Conflito: a recomendação já foi decidida, ou o exercício ou a posição já está em outro item. Os dados foram atualizados.',
};
const APROVAR = {
  400: 'Aprovação recusada. Confira se o aluno continua elegível, se há ao menos um exercício, se nenhum foi desativado e se nenhum grupo ganhou restrição ativa depois da geração. Os dados foram atualizados.',
  404: GONE,
  409: DECIDED,
};
const REJEITAR = { 400: 'Confira o motivo: até 1000 caracteres, sem ficar em branco.', 404: GONE, 409: DECIDED };
// TH-67/TH-68: DELETE /api/recomendacoes/{id} (RASCUNHO only). A server without the route
// answers 405, or 404 while the draft is still visible.
const EXCLUSAO_INDISPONIVEL = 'Exclusão indisponível nesta versão do servidor.';
const INCOMPLETO = 'Poucos exercícios cadastrados para os grupos deste dia.';

let context = null;
let initialized = false;
let generation = 0;
let formGeneration = 0;
let restricoesGeneration = 0;
let visited = false;
let loading = false;
let writing = false;
let ready = false;
let recomendacoes = [];
let form = null;   // { alunos, ready } while the generation form is open
let view = null;   // { id, rec, catalog, restritos, autores, ready, editing, opener, confirming, decision }

function staff() { return ['ADMIN', 'GESTOR', 'INSTRUTOR'].includes(context?.role); }

// ---------- validation ----------

const plain = (value) => value !== null && typeof value === 'object' && !Array.isArray(value);
const between = (value, min, max) => Number.isInteger(value) && value >= min && value <= max;
const optionalText = (value) => value === null || typeof value === 'string';
const blank = (value) => !/[^ \t\r\n\f\v]/.test(value);

function validResumo(value) {
  return plain(value) && parseId(value.id) !== null && plain(value.aluno) && parseId(value.aluno.id) !== null
    && typeof value.aluno.nome === 'string' && STATUS.has(value.status) && Number.isInteger(value.pontuacao)
    && typeof value.criado_em === 'string' && optionalText(value.decidido_em)
    && (value.treino_id === null || parseId(value.treino_id) !== null)
    && (value.status === 'APROVADA') === (value.treino_id !== null)
    && (value.status === 'RASCUNHO') === (value.decidido_em === null)
    && Number.isInteger(value.total_itens) && value.total_itens >= 0;
}

function validItem(item, dias) {
  return plain(item) && parseId(item.id) !== null && between(item.dia, 1, dias) && between(item.posicao, 1, 99)
    && parseId(item.ordem) === String(item.dia * 100 + item.posicao) && parseId(item.exercicio_id) !== null
    && typeof item.nome === 'string' && typeof item.grupo_muscular === 'string' && typeof item.ativo === 'boolean'
    && parseId(item.series) !== null && parseId(item.repeticoes) !== null
    && (item.descanso_segundos === null || parseCentavos(item.descanso_segundos) !== null);
}

export function validCompleta(value) {
  if (!validResumo(value) || !plain(value.parametros)) return false;
  const { dias_por_semana: dias, exercicios_por_dia: porDia, grupos_alvo: grupos } = value.parametros;
  return between(dias, 1, 6) && between(porDia, 1, 10) && Array.isArray(grupos) && grupos.every((grupo) => typeof grupo === 'string')
    && Number.isInteger(value.combinacoes_avaliadas) && optionalText(value.motivo_rejeicao) && typeof value.aviso === 'string'
    && parseId(value.criado_por_usuario_id) !== null
    && (value.status === 'RASCUNHO' ? value.decidido_por_usuario_id === null : parseId(value.decidido_por_usuario_id) !== null)
    && Array.isArray(value.itens) && value.itens.length === value.total_itens && value.itens.every((item) => validItem(item, dias))
    && new Set(value.itens.map((item) => item.id)).size === value.itens.length
    && new Set(value.itens.map((item) => item.ordem)).size === value.itens.length
    && new Set(value.itens.map((item) => item.exercicio_id)).size === value.itens.length;
}

function validSemResultado(value) {
  return plain(value) && value.recomendacao === null && MOTIVOS.has(value.motivo) && typeof value.aviso === 'string'
    && Array.isArray(value.grupos_restritos) && value.grupos_restritos.every((grupo) => typeof grupo === 'string');
}

function validExercicio(value) {
  return plain(value) && parseId(value.id) !== null && typeof value.nome === 'string'
    && typeof value.grupo_muscular === 'string' && typeof value.ativo === 'boolean';
}

// ---------- messages ----------

function explain(error, specific = {}) {
  return specific[error.status] || ({ 0: 'Não foi possível conectar ao TrainingHub.',
    403: 'Sua conta não tem permissão para esta ação.',
    502: 'Resposta incompatível do servidor.' })[error.status] || 'Não foi possível concluir a operação no servidor.';
}

const uncertain = (error) => error.status === 0 || error.status >= 500;

function sessionExpired(error) {
  if (error?.status !== 401) return false;
  generation++;
  formGeneration++;
  context = null;
  writing = loading = false;
  hideItemModal();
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

function paragraph(value, className) {
  const result = document.createElement('p');
  if (className) result.className = className;
  result.textContent = value;
  return result;
}

// SQLite CURRENT_TIMESTAMP text, in UTC; no time zone is inferred.
export function formatDate(value) {
  const match = /^(\d{4})-(\d{2})-(\d{2}) (\d{2}):(\d{2}):\d{2}$/.exec(typeof value === 'string' ? value : '');
  return match ? `${match[3]}/${match[2]}/${match[1]} ${match[4]}:${match[5]} UTC` : 'Data indisponível';
}

function descanso(value) {
  if (value === null) return 'Não definido';
  return value === '0' ? 'Sem descanso' : `${value} s`;
}

function restritosText(grupos) {
  return grupos.length ? `Grupos com restrição ativa do aluno: ${grupos.join(', ')}.`
    : 'Nenhuma restrição ativa cadastrada para o aluno. Isso não significa que os exercícios sejam seguros para ele.';
}

// ---------- list ----------

function controls() {
  const busy = loading || writing;
  element('recomendacoes-panel').setAttribute('aria-busy', String(busy));
  element('refresh-recomendacoes').disabled = busy;
  element('retry-recomendacoes').disabled = busy;
  element('create-recomendacao').hidden = !staff();
  element('create-recomendacao').disabled = busy || !staff() || form !== null || view !== null;
  for (const action of element('recomendacoes-rows').querySelectorAll('button')) action.disabled = busy;
  for (const control of element('recomendacao-form').querySelectorAll('input, select, button')) {
    control.disabled = writing || !form?.ready;
  }
  element('recomendacao-form-cancel').disabled = writing;
  if (view) {
    const locked = busy || !view.ready;
    element('recomendacao-detalhe-panel').setAttribute('aria-busy', String(locked));
    element('recomendacao-voltar').disabled = writing;
    for (const action of element('recomendacao-itens').querySelectorAll('button')) {
      action.disabled = locked || action.dataset.blocked === 'true';
    }
    for (const control of element('rec-item-form').querySelectorAll('input, select, button')) control.disabled = locked;
    for (const control of element('recomendacao-decisao').querySelectorAll('input, textarea, button')) {
      control.disabled = locked || control.dataset.blocked === 'true';
    }
  }
}

function row(rec) {
  const tr = document.createElement('tr');
  tr.append(cell('Aluno', rec.aluno.nome));
  const status = cell('Status', STATUS.get(rec.status));
  status.children[1].className = `status-badge${rec.status === 'APROVADA' ? '' : ' inactive'}`;
  status.children[1].setAttribute('data-status', rec.status); // TH-66: cor por situação
  tr.append(status, cell('Pontuação', String(rec.pontuacao)), cell('Criada em', formatDate(rec.criado_em)));
  const actions = cell('Ações', '');
  const label = rec.status === 'RASCUNHO' ? 'Revisar' : 'Ver';
  const open = button(label, () => openDetail(rec.id));
  open.setAttribute('aria-label', `${label} recomendação #${rec.id} de ${rec.aluno.nome}`);
  open.dataset.action = 'open';
  actions.append(open);
  tr.append(actions);
  return tr;
}

function render() {
  if (!ready) return;
  const status = element('recomendacoes-status-filter').value;
  const visible = recomendacoes.filter((rec) => !status || rec.status === status);
  const rows = document.createDocumentFragment();
  for (const rec of visible) rows.append(row(rec));
  element('recomendacoes-rows').replaceChildren(rows);
  element('recomendacoes-error').hidden = true;
  element('recomendacoes-state').hidden = visible.length !== 0;
  element('recomendacoes-table-container').hidden = visible.length === 0;
  text('recomendacoes-state', recomendacoes.length === 0 ? 'Nenhuma recomendação gerada.' : 'Nenhuma recomendação com este status.');
  const total = `${recomendacoes.length} ${recomendacoes.length === 1 ? 'recomendação' : 'recomendações'}`;
  text('recomendacoes-count', status ? `${visible.length} de ${total}` : total);
  controls();
}

export async function loadRecomendacoes() {
  if (!context || loading || writing) return;
  const token = ++generation;
  visited = loading = true;
  ready = false;
  element('recomendacoes-error').hidden = true;
  element('recomendacoes-table-container').hidden = true;
  element('recomendacoes-state').hidden = false;
  text('recomendacoes-state', 'Carregando recomendações...');
  text('recomendacoes-count', 'Consultando');
  controls();
  try {
    const values = await getJson('/api/recomendacoes');
    if (token !== generation) return;
    if (!Array.isArray(values) || !values.every(validResumo)
      || new Set(values.map((value) => value.id)).size !== values.length) throw new ApiError(502);
    recomendacoes = values;
    ready = true;
    render();
  } catch (error) {
    if (token !== generation || sessionExpired(error)) return;
    element('recomendacoes-state').hidden = true;
    element('recomendacoes-error').hidden = false;
    text('recomendacoes-error-title', error.status === 403 ? 'Sem permissão para consultar recomendações.' : 'Não foi possível carregar as recomendações.');
    text('recomendacoes-error-message', error.status === 403
      ? 'Sua conta não tem acesso às recomendações. Para instrutores, o cadastro de instrutor precisa estar ativo.'
      : explain({ status: error.status === 404 ? 500 : error.status }));
    text('recomendacoes-count', 'Indisponível');
  } finally {
    if (token === generation) { loading = false; controls(); }
  }
}

// ---------- generation form ----------

async function readAlunos() {
  if (context.role === 'INSTRUTOR') {
    const values = await getJson('/api/me/alunos');
    if (!Array.isArray(values) || !values.every((value) => plain(value) && parseId(value.id) !== null
      && typeof value.nome === 'string' && typeof value.elegivel === 'boolean')) throw new ApiError(502);
    return values;
  }
  // ADMIN/GESTOR: the existing listing (TH-26) joined with the accounts (TH-19), as alunos.js does.
  const results = await Promise.allSettled([getJson('/api/alunos'), getJson(`/api/usuarios?academia_id=${context.academiaId}`)]);
  const failed = results.find((result) => result.status === 'rejected' && result.reason?.status === 401)
    || results.find((result) => result.status === 'rejected');
  if (failed) throw failed.reason;
  const [records, accounts] = results.map((result) => result.value);
  if (!Array.isArray(records) || !records.every((record) => plain(record) && parseId(record.id) !== null && parseId(record.usuario_id) !== null)
    || !Array.isArray(accounts) || !accounts.every((user) => plain(user) && parseId(user.id) !== null
      && typeof user.nome === 'string' && typeof user.ativo === 'boolean')) throw new ApiError(502);
  const users = new Map(accounts.map((user) => [user.id, user]));
  return records.map((record) => {
    const user = users.get(record.usuario_id);
    return { id: record.id, nome: user?.nome ?? `Aluno #${record.id}`, elegivel: user?.ativo === true };
  }).sort((a, b) => a.nome.localeCompare(b.nome, 'pt-BR') || (BigInt(a.id) < BigInt(b.id) ? -1 : 1));
}

// Only the muscle groups of the active restrictions are used; category and description never appear.
async function readRestritos(alunoId) {
  const values = await getJson(`/api/alunos/${alunoId}/restricoes`);
  if (!Array.isArray(values) || !values.every((value) => plain(value) && GRUPOS.includes(value.grupo_muscular)
    && (!Object.hasOwn(value, 'ativo') || typeof value.ativo === 'boolean'))) throw new ApiError(502);
  const active = new Set(values.filter((value) => value.ativo !== false).map((value) => value.grupo_muscular));
  return GRUPOS.filter((grupo) => active.has(grupo));
}

function renderAlunos() {
  const select = element('recomendacao-aluno');
  const options = document.createDocumentFragment();
  const placeholder = document.createElement('option');
  placeholder.value = '';
  placeholder.textContent = form.alunos.length ? 'Selecione o aluno' : 'Nenhum aluno disponível';
  options.append(placeholder);
  for (const aluno of form.alunos) {
    const option = document.createElement('option');
    option.value = aluno.id;
    option.textContent = aluno.elegivel ? aluno.nome : `${aluno.nome} (inelegível)`;
    option.disabled = !aluno.elegivel;
    options.append(option);
  }
  select.replaceChildren(options);
  select.value = '';
}

async function openForm() {
  if (!ready || writing || !staff() || form || view) return;
  const token = ++formGeneration;
  form = { alunos: [], ready: false };
  element('recomendacao-form').reset();
  element('recomendacao-dias').value = '3';
  element('recomendacao-exercicios').value = '4';
  for (const input of element('recomendacao-grupos-list').querySelectorAll('input')) input.checked = false;
  element('recomendacao-aluno').replaceChildren();
  element('recomendacao-resultado').hidden = true;
  element('recomendacao-resultado').replaceChildren();
  text('recomendacao-aluno-help', 'Carregando alunos...');
  text('recomendacao-form-feedback', '');
  element('recomendacao-form-panel').hidden = false;
  controls();
  try {
    const alunos = await readAlunos();
    if (token !== formGeneration || !form) return;
    form.alunos = alunos;
    form.ready = true;
    renderAlunos();
    text('recomendacao-aluno-help', alunos.length ? 'Ao escolher o aluno, os grupos com restrição ativa aparecem aqui.'
      : context.role === 'INSTRUTOR' ? 'Nenhum aluno está vinculado a você.' : 'Nenhum aluno cadastrado.');
    element('recomendacao-aluno').focus();
  } catch (error) {
    if (token !== formGeneration || sessionExpired(error)) return;
    text('recomendacao-aluno-help', '');
    text('recomendacao-form-feedback', error.status === 403 && context?.role === 'INSTRUTOR'
      ? 'Seu cadastro de instrutor não está ativo. Procure a administração.'
      : `Não foi possível carregar os alunos. ${explain(error)}`);
  } finally {
    if (token === formGeneration) controls();
  }
}

function closeForm() {
  formGeneration++;
  form = null;
  element('recomendacao-form-panel').hidden = true;
  text('recomendacao-form-feedback', '');
  controls();
}

async function alunoChanged() {
  const id = element('recomendacao-aluno').value;
  element('recomendacao-resultado').hidden = true;
  const token = ++restricoesGeneration;
  if (!form?.ready || parseId(id) === null) return;
  text('recomendacao-aluno-help', 'Consultando restrições do aluno...');
  try {
    const grupos = await readRestritos(id);
    if (token !== restricoesGeneration || !form) return;
    text('recomendacao-aluno-help', `${restritosText(grupos)} O motor exclui esses grupos.`);
  } catch (error) {
    if (token !== restricoesGeneration || !form || sessionExpired(error)) return;
    text('recomendacao-aluno-help', 'Não foi possível consultar as restrições do aluno. O motor exclui os grupos restritos mesmo assim.');
  }
}

function showSemResultado(result) {
  const box = element('recomendacao-resultado');
  box.replaceChildren(paragraph(MOTIVOS.get(result.motivo)),
    paragraph(restritosText(result.grupos_restritos)), paragraph(result.aviso, 'meu-treino-notice'));
  box.hidden = false;
}

async function submitForm(event) {
  event?.preventDefault();
  if (!form?.ready || writing || !context) return;
  const alunoId = element('recomendacao-aluno').value;
  const dias = element('recomendacao-dias').value.trim();
  const porDia = element('recomendacao-exercicios').value.trim();
  const problems = [];
  if (parseId(alunoId) === null) problems.push('selecione o aluno');
  if (!/^[1-6]$/.test(dias)) problems.push('dias por semana deve ser um inteiro de 1 a 6');
  if (!/^(?:[1-9]|10)$/.test(porDia)) problems.push('exercícios por dia deve ser um inteiro de 1 a 10');
  if (problems.length) {
    text('recomendacao-form-feedback', `Confira: ${problems.join('; ')}.`);
    element('recomendacao-form-feedback').focus();
    return;
  }
  const grupos = [...element('recomendacao-grupos-list').querySelectorAll('input')].filter((input) => input.checked)
    .map((input) => input.dataset.grupo);
  const dto = { dias_por_semana: Number(dias), exercicios_por_dia: Number(porDia), ...(grupos.length ? { grupos_alvo: grupos } : {}) };
  const actor = context;
  writing = true;
  element('recomendacao-resultado').hidden = true;
  text('recomendacao-form-feedback', 'Gerando recomendação...');
  controls();
  try {
    const result = await postJson(`/api/alunos/${alunoId}/recomendacoes`, dto);
    if (context !== actor) return;
    if (validCompleta(result) && result.status === 'RASCUNHO' && result.aluno.id === alunoId) {
      writing = false;
      closeForm();
      await openDetail(result.id, result, 'Rascunho salvo. Revise os exercícios e a distribuição antes de aprovar ou rejeitar.');
      return;
    }
    if (!validSemResultado(result)) throw new ApiError(502);
    showSemResultado(result);
    text('recomendacao-form-feedback', 'Nenhuma recomendação possível com esses parâmetros. Nada foi salvo.');
  } catch (error) {
    if (context !== actor || sessionExpired(error)) return;
    writing = false;
    if (uncertain(error)) {
      closeForm();
      text('recomendacoes-feedback', UNCERTAIN);
      await loadRecomendacoes();
    } else {
      text('recomendacao-form-feedback', explain(error, GERAR));
      element('recomendacao-form-feedback').focus();
    }
  } finally {
    if (context === actor) { writing = false; controls(); }
  }
}

// ---------- detail ----------

async function readSupport(rec) {
  const [catalog, restricoes] = await Promise.allSettled([getJson('/api/exercicios'), readRestritos(rec.aluno.id)]);
  for (const result of [catalog, restricoes]) if (result.status === 'rejected' && result.reason?.status === 401) throw result.reason;
  const valid = catalog.status === 'fulfilled' && Array.isArray(catalog.value) && catalog.value.every(validExercicio);
  return { catalog: valid ? new Map(catalog.value.map((value) => [value.id, value])) : null,
    restritos: restricoes.status === 'fulfilled' ? restricoes.value : null };
}

// TH-67: authors. ADMIN/GESTOR resolve names through the TH-19 listing (academia_id is
// required in the query). INSTRUTOR has no access to accounts: only "Você" or "Outro usuário".
async function readAutores() {
  if (context.role === 'INSTRUTOR') return null;
  try {
    const values = await getJson(`/api/usuarios?academia_id=${context.academiaId}`);
    if (!Array.isArray(values) || !values.every((user) => plain(user) && parseId(user.id) !== null
      && typeof user.nome === 'string')) return null;
    return new Map(values.map((user) => [user.id, user.nome]));
  } catch (error) {
    if (error?.status === 401) throw error;
    return null;
  }
}

export function autor(id, actor, autores) {
  if (id === null) return null;
  if (actor?.role === 'INSTRUTOR') return id === actor.userId ? 'Você' : 'Outro usuário';
  const nome = autores?.get(id) ?? 'Usuário não identificado';
  return id === actor?.userId ? `${nome} (você)` : nome;
}

export async function openDetail(id, preset = null, message = '') {
  if (writing || !context) return;
  const token = ++generation;
  loading = false;
  view = { id, rec: null, catalog: null, restritos: null, autores: null, ready: false, editing: null, opener: null,
    confirming: null, decision: null };
  if (form) closeForm();
  element('recomendacoes-panel').hidden = true;
  element('recomendacao-detalhe-panel').hidden = false;
  element('recomendacao-nome').value = '';
  element('recomendacao-motivo').value = '';
  text('recomendacao-feedback', 'Carregando recomendação...');
  text('recomendacao-decisao-feedback', '');
  renderDetail();
  try {
    const rec = preset ?? await getJson(`/api/recomendacoes/${id}`);
    if (token !== generation) return;
    if (!validCompleta(rec) || rec.id !== id) throw new ApiError(502);
    view.rec = rec;
    const [support, autores] = await Promise.all([rec.status === 'RASCUNHO' && staff() ? readSupport(rec) : {},
      readAutores()]);
    if (token !== generation) return;
    Object.assign(view, support, { autores });
    view.ready = true;
    renderDetail();
    text('recomendacao-feedback', message);
    element('recomendacao-titulo').focus();
  } catch (error) {
    if (token !== generation || sessionExpired(error)) return;
    view.rec = null;
    renderDetail();
    text('recomendacao-feedback', error.status === 404 ? GONE : explain(error));
  } finally {
    if (token === generation) controls();
  }
}

function reloadDetail(message) {
  if (!view) return undefined;
  writing = false;
  return openDetail(view.id, null, message);
}

function closeDetail() {
  if (writing) return;
  generation++;
  view = null;
  hideItemModal();
  element('recomendacao-detalhe-panel').hidden = true;
  element('recomendacao-itens').replaceChildren();
  element('recomendacoes-panel').hidden = false;
  text('recomendacao-feedback', '');
  if (context) loadRecomendacoes();
}

function renderResumo(rec) {
  const list = document.createDocumentFragment();
  const { dias_por_semana: dias, exercicios_por_dia: porDia, grupos_alvo: grupos } = rec.parametros;
  detail(list, 'Aluno', rec.aluno.nome);
  detail(list, 'Status', STATUS.get(rec.status));
  detail(list, 'Pontuação', `${rec.pontuacao} (calculada na geração; ajustes não a recalculam)`);
  detail(list, 'Critérios da pontuação', 'Não disponíveis: o rascunho salvo guarda só a pontuação total.');
  detail(list, 'Combinações avaliadas', String(rec.combinacoes_avaliadas));
  detail(list, 'Parâmetros', `${dias} ${dias === 1 ? 'dia' : 'dias'} por semana · ${porDia} ${porDia === 1 ? 'exercício' : 'exercícios'} por dia`);
  detail(list, 'Grupos-alvo', grupos.length ? grupos.join(', ') : 'Todos');
  detail(list, 'Criada por', `${autor(rec.criado_por_usuario_id, context, view.autores)} em ${formatDate(rec.criado_em)}`);
  if (rec.decidido_em !== null) {
    detail(list, rec.status === 'APROVADA' ? 'Aprovada por' : 'Rejeitada por',
      `${autor(rec.decidido_por_usuario_id, context, view.autores)} em ${formatDate(rec.decidido_em)}`);
  }
  if (rec.status === 'APROVADA') detail(list, 'Treino gerado', `Treino #${rec.treino_id}, atribuído ao aluno como treino atual. Consulte-o em Treinos.`);
  element('recomendacao-resumo').replaceChildren(list);
  // TH-67: the rejection reason stands out at the top of the detail.
  const alerta = element('recomendacao-motivo-alerta');
  alerta.hidden = rec.status !== 'REJEITADA';
  if (rec.status === 'REJEITADA') {
    const label = document.createElement('strong');
    label.textContent = 'Motivo da rejeição: ';
    alerta.replaceChildren(label, rec.motivo_rejeicao ?? 'não informado.');
  } else alerta.replaceChildren();
}

function itemCard(item, index, total, editable) {
  const entry = document.createElement('li');
  const article = document.createElement('article');
  article.className = 'minha-matricula-card meu-treino-card';
  const badge = document.createElement('span');
  badge.className = 'neutral-badge';
  badge.textContent = `${index}º de ${total}`;
  const title = document.createElement('h4');
  title.textContent = item.nome;
  article.append(badge, title);
  if (!item.ativo) article.append(paragraph('Exercício desativado no catálogo: troque ou remova antes de aprovar.', 'meu-treino-notice'));
  if (view.restritos?.includes(item.grupo_muscular)) {
    article.append(paragraph('Grupo com restrição ativa do aluno: troque ou remova antes de aprovar.', 'meu-treino-notice'));
  }
  const fields = document.createElement('dl');
  detail(fields, 'Grupo muscular', item.grupo_muscular);
  detail(fields, 'Séries × repetições', `${item.series} × ${item.repeticoes}`);
  detail(fields, 'Descanso', descanso(item.descanso_segundos));
  article.append(fields, videoLink(item.nome));
  if (editable) {
    const group = document.createElement('div');
    group.className = 'd-flex flex-wrap gap-2 mt-3';
    const up = button('↑ Subir', () => move(item, -1));
    const down = button('↓ Descer', () => move(item, 1));
    up.setAttribute('aria-label', `Subir ${item.nome} no dia ${item.dia}`);
    down.setAttribute('aria-label', `Descer ${item.nome} no dia ${item.dia}`);
    up.dataset.action = 'up';
    down.dataset.action = 'down';
    if (!neighbour(view.rec.itens, item, -1)) up.dataset.blocked = 'true';
    if (!neighbour(view.rec.itens, item, 1)) down.dataset.blocked = 'true';
    const edit = button('Ajustar', () => editItem(item));
    edit.setAttribute('aria-label', `Ajustar ${item.nome}`);
    edit.dataset.action = 'edit';
    edit.dataset.item = item.id;
    const confirming = view.confirming === item.id;
    const remove = button(confirming ? 'Confirmar remoção' : 'Remover', () => removeItem(item),
      confirming ? 'btn btn-danger' : 'btn btn-outline-danger');
    remove.setAttribute('aria-label', `${confirming ? 'Confirmar remoção de' : 'Remover'} ${item.nome}`);
    remove.dataset.action = 'remove';
    group.append(up, down, edit, remove);
    article.append(group);
  }
  entry.append(article);
  return entry;
}

// The distribution: one block per day of the recommendation, empty days included.
function renderItens(rec, editable) {
  const blocks = document.createDocumentFragment();
  for (let dia = 1; dia <= rec.parametros.dias_por_semana; dia++) {
    const items = rec.itens.filter((item) => item.dia === dia).sort((a, b) => a.posicao - b.posicao);
    const wrapper = document.createElement('div');
    wrapper.className = 'meu-treino-day';
    const heading = document.createElement('h3');
    heading.textContent = `Dia ${dia} · ${items.length} ${items.length === 1 ? 'exercício' : 'exercícios'}`;
    const grupos = [...new Set(items.map((item) => item.grupo_muscular))];
    wrapper.append(heading, paragraph(grupos.length ? `Grupos: ${grupos.join(', ')}` : 'Nenhum exercício neste dia.',
      'meu-treino-summary meu-treino-description'));
    if (items.length < rec.parametros.exercicios_por_dia) {
      const aviso = paragraph(INCOMPLETO, 'meu-treino-summary meu-treino-notice recomendacao-dia-incompleto');
      aviso.dataset.incompleto = 'true';
      wrapper.append(aviso);
    }
    if (items.length) {
      const list = document.createElement('ul');
      list.className = 'minhas-matriculas-grid';
      list.setAttribute('aria-label', `Exercícios do dia ${dia}`);
      items.forEach((item, index) => list.append(itemCard(item, index + 1, items.length, editable)));
      wrapper.append(list);
    }
    blocks.append(wrapper);
  }
  element('recomendacao-itens').replaceChildren(blocks);
}

function renderDecisao(rec, editable) {
  element('recomendacao-decisao').hidden = !editable;
  if (!editable) return;
  const aprovar = element('recomendacao-aprovar');
  const rejeitar = element('recomendacao-rejeitar');
  aprovar.textContent = view.decision === 'aprovar' ? 'Confirmar aprovação' : 'Aprovar';
  rejeitar.textContent = view.decision === 'rejeitar' ? 'Confirmar rejeição' : 'Rejeitar';
  aprovar.className = view.decision === 'aprovar' ? 'btn btn-success mt-2' : 'btn btn-primary mt-2';
  rejeitar.className = view.decision === 'rejeitar' ? 'btn btn-danger mt-2' : 'btn btn-outline-danger mt-2';
  const excluir = element('recomendacao-excluir');
  excluir.textContent = view.decision === 'excluir' ? 'Confirmar exclusão' : 'Excluir rascunho';
  excluir.className = view.decision === 'excluir' ? 'btn btn-danger' : 'btn btn-outline-danger';
  if (rec.itens.length === 0) aprovar.dataset.blocked = 'true';
  else delete aprovar.dataset.blocked;
  text('recomendacao-aprovar-help', rec.itens.length === 0
    ? 'Sem exercícios, o rascunho não pode ser aprovado. Rejeite-o e gere outro.'
    : 'Deixe vazio para usar "Recomendação #id — data". A aprovação cria o treino e o atribui ao aluno, substituindo o treino atual dele.');
}

function renderDetail() {
  if (!view) return;
  const rec = view.rec;
  if (!rec) {
    element('recomendacao-motivo-alerta').hidden = true;
    text('recomendacao-titulo', 'Recomendação');
    text('recomendacao-status-badge', view.ready ? 'Indisponível' : 'Consultando');
    element('recomendacao-status-badge').setAttribute('data-status', '');
    element('recomendacao-resumo').replaceChildren();
    element('recomendacao-itens').replaceChildren();
    element('recomendacao-aviso').hidden = true;
    element('recomendacao-restricoes').hidden = true;
    element('recomendacao-decisao').hidden = true;
    controls();
    return;
  }
  const editable = rec.status === 'RASCUNHO' && staff();
  text('recomendacao-titulo', `Recomendação #${rec.id} · ${rec.aluno.nome}`);
  text('recomendacao-status-badge', STATUS.get(rec.status));
  element('recomendacao-status-badge').setAttribute('data-status', rec.status); // TH-66: cor por situação
  renderResumo(rec);
  text('recomendacao-aviso', rec.aviso);
  element('recomendacao-aviso').hidden = false;
  element('recomendacao-restricoes').hidden = rec.status !== 'RASCUNHO';
  text('recomendacao-restricoes', view.restritos === null
    ? 'Não foi possível consultar as restrições atuais do aluno. A API confere as restrições no ajuste e na aprovação.'
    : restritosText(view.restritos));
  renderItens(rec, editable && view.ready);
  renderDecisao(rec, editable);
  if (editable && view.ready && view.editing) renderItemForm(view.editing);
  else hideItemModal();
  controls();
}

// ---------- item modal (TH-67) ----------

function hideItemModal() {
  if (!initialized) return;
  window.bootstrap?.Modal.getInstance(element('rec-item-modal'))?.hide();
}

// Focus returns to the "Ajustar" button of the same item (cards are re-rendered), else to the feedback.
function itemModalHidden() {
  const id = view?.editing?.id ?? view?.opener;
  if (view) { view.editing = null; view.opener = null; }
  text('rec-item-feedback', '');
  controls();
  if (!view) return;
  const edit = [...element('recomendacao-itens').querySelectorAll('button')]
    .find((node) => node.dataset.action === 'edit' && node.dataset.item === id);
  (edit && !edit.disabled ? edit : element('recomendacao-feedback')).focus();
}

// ---------- item adjustments (RASCUNHO only) ----------

// Neighbour for ↑/↓ inside the same day; moves never cross days.
export function neighbour(itens, item, direction) {
  const day = itens.filter((value) => value.dia === item.dia).sort((a, b) => a.posicao - b.posicao);
  return day[day.findIndex((value) => value.id === item.id) + direction] ?? null;
}

// Free position (1–99) in a day, ignoring one item: after the last one, else the first gap.
export function freePosition(itens, dia, ignore = null) {
  const used = new Set(itens.filter((value) => value.dia === dia && value.id !== ignore).map((value) => value.posicao));
  const last = Math.max(0, ...used);
  if (last < 99) return last + 1;
  for (let position = 1; position <= 99; position++) if (!used.has(position)) return position;
  return null;
}

function renderItemForm(item) {
  const form = element('rec-item-form');
  form.hidden = false;
  text('rec-item-title', `Ajustar ${item.nome} (dia ${item.dia})`);
  const select = element('rec-item-exercicio');
  const used = new Set(view.rec.itens.filter((value) => value.id !== item.id).map((value) => value.exercicio_id));
  const blocked = new Set(view.restritos ?? []);
  const options = document.createDocumentFragment();
  const current = document.createElement('option');
  current.value = item.exercicio_id;
  current.textContent = `${item.nome} · ${item.grupo_muscular} (atual)`;
  options.append(current);
  let count = 0;
  for (const exercicio of view.catalog?.values() ?? []) {
    if (exercicio.id === item.exercicio_id || !exercicio.ativo || used.has(exercicio.id) || blocked.has(exercicio.grupo_muscular)) continue;
    const option = document.createElement('option');
    option.value = exercicio.id;
    option.textContent = `${exercicio.nome} · ${exercicio.grupo_muscular}`;
    options.append(option);
    count++;
  }
  const previous = select.value;
  select.replaceChildren(options);
  select.value = [...select.querySelectorAll('option')].some((option) => option.value === previous) ? previous : item.exercicio_id;
  text('rec-item-exercicio-help', view.catalog === null
    ? 'Catálogo indisponível: só é possível ajustar a prescrição e o dia.'
    : `${count} ${count === 1 ? 'exercício ativo disponível' : 'exercícios ativos disponíveis'} para troca, fora dos grupos restritos.`);
  const dia = element('rec-item-dia');
  const previousDia = dia.value;
  const days = document.createDocumentFragment();
  for (let value = 1; value <= view.rec.parametros.dias_por_semana; value++) {
    const option = document.createElement('option');
    option.value = String(value);
    option.textContent = `Dia ${value}`;
    days.append(option);
  }
  dia.replaceChildren(days);
  dia.value = previousDia || String(item.dia);
}

function editItem(item) {
  if (!view?.ready || writing) return;
  view.editing = item;
  view.opener = item.id;
  view.confirming = null;
  view.decision = null;
  element('rec-item-exercicio').value = '';
  element('rec-item-dia').value = '';
  text('rec-item-feedback', '');
  text('recomendacao-decisao-feedback', '');
  renderDetail();
  element('rec-item-series').value = item.series;
  element('rec-item-repeticoes').value = item.repeticoes;
  element('rec-item-descanso').value = item.descanso_segundos ?? '';
  const modal = element('rec-item-modal');
  modal.addEventListener('shown.bs.modal', () => { if (view?.editing === item) element('rec-item-exercicio').focus(); }, { once: true });
  window.bootstrap.Modal.getOrCreateInstance(modal).show();
}

function cancelEdit() {
  if (!view || writing) return;
  hideItemModal();
}

function itemData(item) {
  const exercicio = element('rec-item-exercicio').value;
  const series = element('rec-item-series').value.trim();
  const repeticoes = element('rec-item-repeticoes').value.trim();
  const pausa = element('rec-item-descanso').value.trim();
  const dia = Number(element('rec-item-dia').value);
  const problems = [];
  if (parseId(exercicio) === null) problems.push('selecione um exercício');
  if (parseId(series) === null) problems.push('séries deve ser um inteiro maior que zero');
  if (parseId(repeticoes) === null) problems.push('repetições deve ser um inteiro maior que zero');
  if (pausa !== '' && parseCentavos(pausa) === null) problems.push('descanso deve ser um inteiro maior ou igual a zero');
  let ordem = item.ordem;
  if (!between(dia, 1, view.rec.parametros.dias_por_semana)) problems.push('escolha um dia válido');
  else if (dia !== item.dia) {
    const position = freePosition(view.rec.itens, dia, item.id);
    if (position === null) problems.push('o dia escolhido não tem posição livre');
    else ordem = String(dia * 100 + position);
  }
  if (problems.length) return { error: `Confira: ${problems.join('; ')}.` };
  return { dto: { exercicio_id: exercicio, series, repeticoes, descanso_segundos: pausa === '' ? null : pausa, ordem } };
}

function applyRec(rec, message) {
  view.rec = rec;
  view.editing = null;
  view.confirming = null;
  view.decision = null;
  renderDetail();
  text('recomendacao-feedback', message);
}

const itemPath = (current, item) => `/api/recomendacoes/${current.id}/itens/${item.id}`;

async function submitItem(event) {
  event?.preventDefault();
  if (!view?.ready || !view.editing || writing || !context) return;
  const editing = view.editing;
  const { dto, error: invalid } = itemData(editing);
  if (invalid) {
    text('rec-item-feedback', invalid);
    element('rec-item-feedback').focus();
    return;
  }
  const actor = context;
  const current = view;
  writing = true;
  text('rec-item-feedback', 'Salvando...');
  controls();
  try {
    const saved = await putJson(itemPath(current, editing), dto);
    if (context !== actor || view !== current) return;
    if (!validCompleta(saved) || saved.id !== current.id || saved.status !== 'RASCUNHO'
      || !saved.itens.some((item) => item.id === editing.id && item.ordem === dto.ordem && item.exercicio_id === dto.exercicio_id)) {
      throw new ApiError(502);
    }
    writing = false;
    text('rec-item-feedback', '');
    applyRec(saved, 'Exercício ajustado.');
  } catch (error) {
    if (context !== actor || sessionExpired(error)) return;
    writing = false;
    if (uncertain(error)) await reloadDetail(UNCERTAIN);
    else if (error.status === 400) {
      text('rec-item-feedback', explain(error, AJUSTE));
      element('rec-item-feedback').focus();
    } else await reloadDetail(explain(error, AJUSTE));
  } finally {
    if (context === actor) { writing = false; controls(); }
  }
}

function body(item, ordem) {
  return { exercicio_id: item.exercicio_id, series: item.series, repeticoes: item.repeticoes,
    descanso_segundos: item.descanso_segundos, ordem };
}

// Swaps two positions of the same day with three complete PUTs: UNIQUE(recomendacao_id, ordem)
// forbids a direct swap (no automatic swap, as in TH-45), so the item passes through a free position.
async function move(item, direction) {
  if (!view?.ready || writing || !context || view.rec.status !== 'RASCUNHO') return;
  const other = neighbour(view.rec.itens, item, direction);
  const position = freePosition(view.rec.itens, item.dia);
  if (!other || position === null) return;
  const temporary = String(item.dia * 100 + position);
  const actor = context;
  const current = view;
  writing = true;
  view.confirming = null;
  text('recomendacao-feedback', 'Reordenando...');
  controls();
  let applied = 0;
  try {
    await putJson(itemPath(current, item), body(item, temporary));
    applied = 1;
    await putJson(itemPath(current, other), body(other, item.ordem));
    applied = 2;
    const saved = await putJson(itemPath(current, item), body(item, other.ordem));
    applied = 3;
    if (context !== actor || view !== current) return;
    if (!validCompleta(saved) || saved.id !== current.id) throw new ApiError(502);
    writing = false;
    applyRec(saved, 'Ordem atualizada.');
  } catch (error) {
    if (context !== actor || sessionExpired(error)) return;
    let message = uncertain(error) ? UNCERTAIN : `Não foi possível reordenar. ${explain(error, AJUSTE)}`;
    // A confirmed refusal after a partial swap is undone in reverse order (best effort).
    if (!uncertain(error) && applied > 0) {
      try {
        if (applied === 2) await putJson(itemPath(current, other), body(other, other.ordem));
        await putJson(itemPath(current, item), body(item, item.ordem));
        message += ' A ordem anterior foi restaurada.';
      } catch (rollback) {
        if (context !== actor || sessionExpired(rollback)) return;
        message = 'Não foi possível reordenar, e a ordem pode ter ficado alterada. Confira a distribuição antes de continuar.';
      }
    }
    await reloadDetail(message);
  } finally {
    if (context === actor) { writing = false; controls(); }
  }
}

async function removeItem(item) {
  if (!view?.ready || writing || !context) return;
  if (view.confirming !== item.id) {
    view.confirming = item.id;
    view.decision = null;
    renderDetail();
    text('recomendacao-feedback', 'Clique em "Confirmar remoção" para retirar o exercício da recomendação.');
    return;
  }
  const actor = context;
  const current = view;
  writing = true;
  text('recomendacao-feedback', 'Removendo...');
  controls();
  try {
    await deleteJson(itemPath(current, item));
    if (context !== actor || view !== current) return;
    await reloadDetail('Exercício removido da recomendação.');
  } catch (error) {
    if (context !== actor || sessionExpired(error)) return;
    await reloadDetail(uncertain(error) ? UNCERTAIN : explain(error, AJUSTE));
  } finally {
    if (context === actor) { writing = false; controls(); }
  }
}

// ---------- decision ----------

async function decide(kind) {
  if (!view?.ready || writing || !context || view.rec?.status !== 'RASCUNHO') return;
  const approving = kind === 'aprovar';
  const value = element(approving ? 'recomendacao-nome' : 'recomendacao-motivo').value;
  if (value !== '' && blank(value)) {
    text('recomendacao-decisao-feedback', approving
      ? 'O nome não pode ficar em branco. Deixe o campo vazio para usar o nome automático.'
      : 'O motivo não pode ficar em branco. Deixe o campo vazio para rejeitar sem motivo.');
    return;
  }
  if (!approving && [...value].length > 1000) {
    text('recomendacao-decisao-feedback', 'O motivo deve ter no máximo 1000 caracteres.');
    return;
  }
  if (view.decision !== kind) {
    view.decision = kind;
    view.confirming = null;
    view.editing = null;
    renderDetail();
    text('recomendacao-decisao-feedback', approving
      ? 'A aprovação cria um treino com estes exercícios e o atribui ao aluno, substituindo o treino atual dele. Clique em "Confirmar aprovação" para continuar.'
      : 'A rejeição é definitiva e não cria treino. Clique em "Confirmar rejeição" para continuar.');
    return;
  }
  const dto = value === '' ? {} : { [approving ? 'nome' : 'motivo']: value };
  const actor = context;
  const current = view;
  writing = true;
  text('recomendacao-decisao-feedback', approving ? 'Aprovando...' : 'Rejeitando...');
  controls();
  try {
    const result = await postJson(`/api/recomendacoes/${current.id}/${kind}`, dto);
    if (context !== actor || view !== current) return;
    const rec = approving ? result?.recomendacao : result;
    if (!validCompleta(rec) || rec.id !== current.id || rec.status !== (approving ? 'APROVADA' : 'REJEITADA')
      || (approving && !(plain(result.atribuicao) && result.atribuicao.treino_id === rec.treino_id
        && result.atribuicao.aluno_id === rec.aluno.id))) throw new ApiError(502);
    writing = false;
    text('recomendacao-decisao-feedback', '');
    applyRec(rec, approving
      ? `Recomendação aprovada. O treino #${rec.treino_id} foi criado e atribuído a ${rec.aluno.nome}.`
      : 'Recomendação rejeitada. Nenhum treino foi criado.');
  } catch (error) {
    if (context !== actor || sessionExpired(error)) return;
    writing = false;
    if (uncertain(error)) await reloadDetail(UNCERTAIN);
    else if (error.status === 400 && !approving) text('recomendacao-decisao-feedback', explain(error, REJEITAR));
    else await reloadDetail(explain(error, approving ? APROVAR : REJEITAR));
  } finally {
    if (context === actor) { writing = false; controls(); }
  }
}

// TH-67: deleting a draft (TH-68 route). Two clicks, like the other decisions; success goes
// back to the list. 404 is ambiguous (hidden draft or route missing), so the detail is read again.
async function excluir() {
  if (!view?.ready || writing || !context || view.rec?.status !== 'RASCUNHO') return;
  if (view.decision !== 'excluir') {
    view.decision = 'excluir';
    view.confirming = null;
    renderDetail();
    text('recomendacao-decisao-feedback', 'A exclusão apaga este rascunho e seus exercícios. Nenhum treino é criado nem alterado. Clique em "Confirmar exclusão" para continuar.');
    return;
  }
  const actor = context;
  const current = view;
  writing = true;
  text('recomendacao-decisao-feedback', 'Excluindo...');
  controls();
  try {
    await deleteJson(`/api/recomendacoes/${current.id}`);
    if (context !== actor || view !== current) return;
    writing = false;
    closeDetail();
    text('recomendacoes-feedback', 'Rascunho excluído.');
    element('recomendacoes-feedback').focus();
  } catch (error) {
    if (context !== actor || sessionExpired(error)) return;
    writing = false;
    if (error.status === 405) {
      current.decision = null;
      renderDetail();
      text('recomendacao-decisao-feedback', EXCLUSAO_INDISPONIVEL);
    } else if (error.status === 404) {
      await reloadDetail('');
      if (view === null || context !== actor) return;
      text('recomendacao-feedback', view.rec?.status === 'RASCUNHO' ? EXCLUSAO_INDISPONIVEL : GONE);
    } else if (uncertain(error)) await reloadDetail(UNCERTAIN);
    else await reloadDetail(explain(error, { 409: DECIDED }));
  } finally {
    if (context === actor) { writing = false; controls(); }
  }
}

// ---------- lifecycle ----------

export function visitRecomendacoes() { if (context && !view && (!visited || !ready)) return loadRecomendacoes(); }

export function leaveRecomendacoes() {
  if (!initialized || writing) return;
  generation++;
  formGeneration++;
  loading = visited = ready = false;
  view = form = null;
  hideItemModal();
  element('recomendacao-detalhe-panel').hidden = true;
  element('recomendacao-itens').replaceChildren();
  element('recomendacao-form-panel').hidden = true;
  element('recomendacoes-panel').hidden = false;
  controls();
}

export function initRecomendacoes(authContext) {
  generation++;
  formGeneration++;
  context = ['ADMIN', 'GESTOR', 'INSTRUTOR'].includes(authContext?.role) ? authContext : null;
  visited = loading = writing = ready = false;
  recomendacoes = [];
  form = view = null;
  hideItemModal();
  if (!initialized) {
    initialized = true;
    element('refresh-recomendacoes').addEventListener('click', loadRecomendacoes);
    element('retry-recomendacoes').addEventListener('click', loadRecomendacoes);
    element('create-recomendacao').addEventListener('click', openForm);
    element('recomendacoes-status-filter').addEventListener('change', render);
    element('recomendacao-form').addEventListener('submit', submitForm);
    element('recomendacao-form-cancel').addEventListener('click', () => { if (!writing) closeForm(); });
    element('recomendacao-aluno').addEventListener('change', alunoChanged);
    element('recomendacao-voltar').addEventListener('click', closeDetail);
    element('rec-item-form').addEventListener('submit', submitItem);
    element('rec-item-cancel').addEventListener('click', cancelEdit);
    element('rec-item-close').addEventListener('click', cancelEdit);
    element('rec-item-modal').addEventListener('hide.bs.modal', (event) => { if (writing) event.preventDefault(); });
    element('rec-item-modal').addEventListener('hidden.bs.modal', itemModalHidden);
    element('recomendacao-aprovar').addEventListener('click', () => decide('aprovar'));
    element('recomendacao-rejeitar').addEventListener('click', () => decide('rejeitar'));
    element('recomendacao-excluir').addEventListener('click', excluir);
    GRUPOS.forEach((grupo, index) => {
      const wrapper = document.createElement('div');
      wrapper.className = 'form-check';
      const input = document.createElement('input');
      input.className = 'form-check-input';
      input.type = 'checkbox';
      input.id = `recomendacao-grupo-${index}`;
      input.dataset.grupo = grupo;
      const label = document.createElement('label');
      label.className = 'form-check-label';
      label.setAttribute('for', input.id);
      label.textContent = grupo;
      wrapper.append(input, label);
      element('recomendacao-grupos-list').append(wrapper);
    });
  }
  // TH-67: drafts first; approved and rejected ones stay reachable through the filter.
  element('recomendacoes-status-filter').value = 'RASCUNHO';
  element('recomendacoes-rows').replaceChildren();
  element('recomendacao-itens').replaceChildren();
  element('recomendacao-detalhe-panel').hidden = true;
  element('recomendacao-form-panel').hidden = true;
  element('recomendacoes-panel').hidden = false;
  element('recomendacoes-table-container').hidden = true;
  element('recomendacoes-error').hidden = true;
  element('recomendacoes-state').hidden = false;
  text('recomendacoes-state', 'Acesse esta seção para consultar as recomendações.');
  text('recomendacoes-feedback', '');
  text('recomendacoes-count', 'Não consultado');
  controls();
}
