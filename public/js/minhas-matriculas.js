import { ApiError, getJson, parseId, parseCentavos, parseDuracao } from './api.js';
import { formatarValor } from './planos.js';
import { formatMatriculaDate } from './matriculas.js';

const element = (id) => document.getElementById(id);
let context = null;
let initialized = false;
let generation = 0;
let loading = false;
let visited = false;
let ready = false;

function controls() {
  element('minhas-matriculas-panel').setAttribute('aria-busy', String(loading));
  element('refresh-minhas-matriculas').disabled = !context || loading;
  element('retry-minhas-matriculas').disabled = !context || loading;
}

function validMatricula(value) {
  return value && !Array.isArray(value) && Object.keys(value).length === 12
    && ['id', 'academia_id', 'aluno_id', 'plano_id'].every((key) => parseId(value[key]) !== null)
    && value.academia_id === context.academiaId && typeof value.nome_plano_contratado === 'string'
    && parseCentavos(value.valor_contratado_centavos) !== null
    && parseDuracao(value.duracao_contratada_dias) !== null
    && ['data_inicio', 'data_fim', 'criado_em'].every((key) => formatMatriculaDate(value[key]) !== 'Data indisponível')
    && value.data_inicio < value.data_fim && ['ATIVA', 'INATIVA', 'CANCELADA'].includes(value.situacao)
    && (value.cancelado_em === null ? value.situacao !== 'CANCELADA'
      : value.situacao === 'CANCELADA' && formatMatriculaDate(value.cancelado_em) !== 'Data indisponível'
        && value.cancelado_em >= value.data_inicio && value.cancelado_em < value.data_fim);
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

// TH-66: destaque do card (validade e dias restantes). Só apresentação, sobre campos já validados;
// a situação continua sendo a observada no servidor.
const DAY_MS = 86400000;
const utcTime = (value) => Date.parse(`${value.replace(' ', 'T')}Z`);
const plural = (count, one, many) => (count === 1 ? one : many);

function remaining(value) {
  const now = Date.now();
  if (value.situacao === 'CANCELADA') return { label: 'Dias restantes', number: '0', unit: 'cancelada' };
  if (value.situacao === 'ATIVA') {
    const days = Math.max(0, Math.ceil((utcTime(value.data_fim) - now) / DAY_MS));
    return { label: 'Dias restantes', number: String(days), unit: plural(days, 'dia', 'dias') };
  }
  const start = utcTime(value.data_inicio);
  if (start > now) {
    const days = Math.ceil((start - now) / DAY_MS);
    return { label: 'Começa em', number: String(days), unit: plural(days, 'dia', 'dias') };
  }
  return { label: 'Dias restantes', number: '0', unit: 'encerrada' };
}

function stat(className, label, value, unit) {
  const block = document.createElement('div');
  block.className = className;
  const term = document.createElement('p');
  term.className = 'minha-matricula-stat-label';
  term.textContent = label;
  const number = document.createElement('p');
  number.className = 'minha-matricula-stat-value';
  number.textContent = value;
  if (unit) {
    const small = document.createElement('span');
    small.textContent = ` ${unit}`;
    number.append(small);
  }
  block.append(term, number);
  return block;
}

function render(values) {
  const cards = document.createDocumentFragment();
  for (const value of values) {
    const item = document.createElement('li');
    const article = document.createElement('article');
    article.className = 'minha-matricula-card';
    const title = document.createElement('h2');
    title.id = `minha-matricula-title-${value.id}`;
    title.textContent = value.nome_plano_contratado;
    article.setAttribute('aria-labelledby', title.id);
    const badge = document.createElement('span');
    badge.className = `status-badge${value.situacao === 'ATIVA' ? '' : ' inactive'}`;
    badge.setAttribute('data-status', value.situacao); // TH-66: cor por situação
    badge.textContent = value.situacao;
    const fields = document.createElement('dl');
    detail(fields, 'Valor contratado', formatarValor(value.valor_contratado_centavos));
    detail(fields, 'Duração contratada', `${value.duracao_contratada_dias} ${value.duracao_contratada_dias === '1' ? 'dia' : 'dias'}`);
    detail(fields, 'Início', formatMatriculaDate(value.data_inicio));
    detail(fields, 'Fim', formatMatriculaDate(value.data_fim));
    if (value.cancelado_em !== null) detail(fields, 'Cancelamento', formatMatriculaDate(value.cancelado_em));
    detail(fields, 'Criação', formatMatriculaDate(value.criado_em));
    const header = document.createElement('div');
    header.className = 'minha-matricula-header';
    header.append(title, badge);
    const left = remaining(value);
    const highlight = document.createElement('div');
    highlight.className = 'minha-matricula-destaque';
    highlight.append(
      value.situacao === 'CANCELADA'
        ? stat('minha-matricula-stat', 'Cancelada em', formatMatriculaDate(value.cancelado_em).split(' ')[0])
        : stat('minha-matricula-stat', 'Validade', formatMatriculaDate(value.data_fim).split(' ')[0]),
      stat(`minha-matricula-stat minha-matricula-stat-dias${value.situacao === 'ATIVA' ? ' is-active' : ''}`, left.label, left.number, left.unit),
    );
    fields.className = 'minha-matricula-detalhes';
    article.append(header, highlight, fields);
    item.append(article);
    cards.append(item);
  }
  element('minhas-matriculas-list').replaceChildren(cards);
  element('minhas-matriculas-list').hidden = values.length === 0;
  element('minhas-matriculas-state').hidden = values.length !== 0;
  element('minhas-matriculas-state').textContent = 'Você ainda não possui matrículas.';
  element('minhas-matriculas-count').textContent = `${values.length} ${values.length === 1 ? 'matrícula' : 'matrículas'}`;
  element('minhas-matriculas-feedback').textContent = values.length
    ? 'Histórico atualizado. Situações observadas no servidor; datas e horários em UTC.' : 'Você ainda não possui matrículas.';
}

function showError(error) {
  const messages = {
    0: 'Não foi possível conectar ao TrainingHub. A conexão pode ter expirado. Tente novamente.',
    400: 'Não foi possível consultar suas matrículas. Tente atualizar a consulta.',
    403: 'Esta área está disponível somente para alunos com acesso autorizado.',
    404: 'Seu cadastro de aluno está indisponível. Procure a administração.',
    500: 'Não foi possível consultar suas matrículas no servidor. Tente novamente.',
    502: 'Resposta incompatível do servidor. Tente novamente.',
  };
  element('minhas-matriculas-state').hidden = true;
  element('minhas-matriculas-error').hidden = false;
  element('minhas-matriculas-error-title').textContent = error.status === 403 ? 'Área indisponível'
    : error.status === 404 ? 'Cadastro de aluno indisponível' : 'Não foi possível carregar suas matrículas.';
  element('minhas-matriculas-error-message').textContent = messages[error.status] || 'Não foi possível consultar suas matrículas. Tente novamente.';
  element('minhas-matriculas-count').textContent = 'Indisponível';
}

export async function loadMinhasMatriculas() {
  if (!context) return;
  const actor = context;
  const token = ++generation;
  loading = visited = true;
  ready = false;
  element('minhas-matriculas-list').replaceChildren();
  element('minhas-matriculas-list').hidden = true;
  element('minhas-matriculas-error').hidden = true;
  element('minhas-matriculas-state').hidden = false;
  element('minhas-matriculas-feedback').textContent = '';
  element('minhas-matriculas-count').textContent = 'Consultando';
  const spinner = document.createElement('span');
  spinner.className = 'spinner-border spinner-border-sm';
  spinner.setAttribute('aria-hidden', 'true');
  const message = document.createElement('p');
  message.textContent = 'Carregando suas matrículas...';
  element('minhas-matriculas-state').replaceChildren(spinner, message);
  controls();
  try {
    const values = await getJson('/api/me/matriculas');
    if (token !== generation || context !== actor) return;
    if (!Array.isArray(values) || !values.every(validMatricula)
      || new Set(values.map((value) => value.id)).size !== values.length
      || new Set(values.map((value) => value.aluno_id)).size > 1
      || values.some((value, index) => index > 0 && BigInt(values[index - 1].id) >= BigInt(value.id))) throw new ApiError(502);
    render(values);
    ready = true;
  } catch (error) {
    if (token !== generation || context !== actor) return;
    if (error.status === 401) {
      resetMinhasMatriculas();
      element('authenticated-app').hidden = true;
      location.replace('/login.html');
      return;
    }
    showError(error);
  } finally {
    if (token === generation && context === actor) { loading = false; controls(); }
  }
}

export function visitMinhasMatriculas() { if (context && !loading && (!visited || !ready)) return loadMinhasMatriculas(); }

export function leaveMinhasMatriculas() {
  generation++;
  loading = visited = ready = false;
  if (!initialized) return;
  element('minhas-matriculas-list').replaceChildren();
  element('minhas-matriculas-list').hidden = true;
  element('minhas-matriculas-feedback').textContent = '';
  controls();
}

export function resetMinhasMatriculas() {
  context = null;
  leaveMinhasMatriculas();
  if (!initialized) return;
  element('minhas-matriculas-error').hidden = true;
  element('minhas-matriculas-state').hidden = false;
  element('minhas-matriculas-state').textContent = 'Acesse esta seção para consultar suas matrículas.';
  element('minhas-matriculas-count').textContent = 'Não consultado';
}

export function initMinhasMatriculas(authContext) {
  resetMinhasMatriculas();
  context = authContext?.role === 'ALUNO' ? authContext : null;
  if (!initialized) {
    initialized = true;
    element('refresh-minhas-matriculas').addEventListener('click', loadMinhasMatriculas);
    element('retry-minhas-matriculas').addEventListener('click', loadMinhasMatriculas);
  }
  controls();
}
