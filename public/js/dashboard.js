// TH-66: boas-vindas, contadores e atalhos do Dashboard. Módulo isolado: não altera
// app.js nem os módulos existentes; só lê rotas que já existem e escreve com textContent.
import { getAuthContext, getJson } from './api.js';

const ROLE_LABELS = { ADMIN: 'Administrador', GESTOR: 'Gestor', INSTRUTOR: 'Instrutor' };
const element = (id) => document.getElementById(id);
const SVG = 'http://www.w3.org/2000/svg';
let generation = 0;

function reducedMotion() {
  return typeof matchMedia === 'function' && matchMedia('(prefers-reduced-motion: reduce)').matches;
}

// TH-66: contagem animada (~600 ms). O aria-live fica desligado durante a animação e o valor
// final é escrito com ele religado, para o leitor de tela anunciar só o número final.
function showCount(target, total, token) {
  if (reducedMotion() || total === 0 || typeof requestAnimationFrame !== 'function') {
    target.textContent = String(total);
    return;
  }
  const started = performance.now();
  target.setAttribute('aria-live', 'off');
  const step = (now) => {
    if (token !== generation) { target.setAttribute('aria-live', 'polite'); return; }
    const progress = Math.min(1, (now - started) / 600);
    if (progress < 1) {
      target.textContent = String(Math.round(total * (1 - (1 - progress) ** 3)));
      requestAnimationFrame(step);
      return;
    }
    target.setAttribute('aria-live', 'polite');
    requestAnimationFrame(() => { if (token === generation) target.textContent = String(total); });
  };
  requestAnimationFrame(step);
}

function svgNode(tag, attributes, text) {
  const node = document.createElementNS(SVG, tag);
  for (const [key, value] of Object.entries(attributes)) node.setAttribute(key, String(value));
  if (text !== undefined) node.textContent = text;
  return node;
}

// TH-66: mini gráfico de barras horizontais em SVG. Os textos entram por textContent; a leitura
// acessível vem do aria-label do SVG (rótulo: valor; ...).
function barChart(rows, summary) {
  const max = Math.max(1, ...rows.map((row) => row.value));
  const rowHeight = 30;
  // Coordenadas em %, sem viewBox: as barras acompanham a largura e o texto mantém o tamanho do CSS.
  const svg = svgNode('svg', { width: '100%', height: rows.length * rowHeight, role: 'img', class: 'bar-chart',
    'aria-label': `${summary}: ${rows.map((row) => `${row.label}, ${row.value}`).join('; ')}.` });
  rows.forEach((row, index) => {
    const y = index * rowHeight;
    const label = row.label.length > 22 ? `${row.label.slice(0, 21)}…` : row.label;
    svg.append(svgNode('text', { x: 0, y: y + 19, class: 'bar-label' }, label));
    svg.append(svgNode('rect', { x: '40%', y: y + 7, width: '50%', height: 16, rx: 4, class: 'bar-track' }));
    const share = row.value ? Math.max(1, Math.round(500 * row.value / max) / 10) : 0;
    svg.append(svgNode('rect', { x: '40%', y: y + 7, width: `${share}%`, height: 16, rx: 4, class: `bar-fill ${row.tone || ''}`.trim() }));
    svg.append(svgNode('text', { x: '100%', y: y + 19, class: 'bar-value', 'text-anchor': 'end' }, String(row.value)));
  });
  return svg;
}

function showChart(name, rows, summary, total, token) {
  if (token !== generation) return;
  const card = element(`dashboard-chart-${name}`);
  if (rows.length === 0) { card.hidden = true; return; }
  element(`dashboard-chart-${name}-body`).replaceChildren(barChart(rows, summary));
  element(`dashboard-chart-${name}-total`).textContent = total;
  card.hidden = false;
  element('dashboard-charts').hidden = false;
}

async function charts(context, token) {
  element('dashboard-charts').hidden = true;
  element('dashboard-chart-recomendacoes').hidden = true;
  element('dashboard-chart-planos').hidden = true;
  const tasks = [getJson('/api/recomendacoes').then((list) => {
    if (!Array.isArray(list) || list.length === 0) return;
    const count = (status) => list.filter((rec) => rec?.status === status).length;
    showChart('recomendacoes', [
      { label: 'Rascunho', value: count('RASCUNHO'), tone: 'tone-warning' },
      { label: 'Aprovada', value: count('APROVADA'), tone: 'tone-success' },
      { label: 'Rejeitada', value: count('REJEITADA'), tone: 'tone-danger' },
    ], 'Recomendações por status', `${list.length} no total`, token);
  })];
  // Planos e matrículas: só ADMIN e GESTOR (TH-36/37). Conta alunos distintos com matrícula ATIVA.
  if (context.role === 'ADMIN' || context.role === 'GESTOR') {
    tasks.push(Promise.all([getJson('/api/planos'), getJson('/api/matriculas')]).then(([planos, matriculas]) => {
      if (!Array.isArray(planos) || !Array.isArray(matriculas) || planos.length === 0) return;
      const alunos = new Map();
      for (const matricula of matriculas) {
        if (matricula?.situacao !== 'ATIVA') continue;
        const key = String(matricula.plano_id);
        if (!alunos.has(key)) alunos.set(key, new Set());
        alunos.get(key).add(String(matricula.aluno_id));
      }
      const rows = planos.filter((plano) => plano?.ativo === true && typeof plano.nome === 'string')
        .map((plano) => ({ label: plano.nome, value: alunos.get(String(plano.id))?.size ?? 0 }))
        .sort((a, b) => b.value - a.value);
      const total = rows.reduce((sum, row) => sum + row.value, 0);
      showChart('planos', rows.slice(0, 5), 'Alunos ativos por plano', `${total} ${total === 1 ? 'aluno' : 'alunos'}`, token);
    }));
  }
  // Falhas e falta de permissão só escondem o gráfico: nada bloqueia o Dashboard.
  await Promise.allSettled(tasks);
}

function onDashboard() {
  const hash = location.hash.slice(1);
  return hash === '' || hash === 'dashboard';
}

function counter(name, path, token) {
  const target = element(`dashboard-count-${name}`);
  const note = element(`dashboard-note-${name}`);
  target.textContent = '—';
  target.closest('.metric-card').setAttribute('aria-busy', 'true');
  getJson(path).then((value) => {
    if (token !== generation) return;
    if (!Array.isArray(value)) throw new Error('Invalid list');
    showCount(target, value.length, token);
    note.textContent = note.dataset.ok;
  }).catch(() => {
    if (token !== generation) return;
    target.textContent = '—';
    note.textContent = 'Indisponível no momento';
  }).finally(() => {
    if (token === generation) target.closest('.metric-card').setAttribute('aria-busy', 'false');
  });
}

async function greet(context, token) {
  const greeting = element('dashboard-greeting');
  const role = ROLE_LABELS[context.role];
  if (context.role !== 'ADMIN' && context.role !== 'GESTOR') return;
  try {
    const usuario = await getJson(`/api/usuarios/${context.userId}?academia_id=${context.academiaId}`);
    if (token !== generation || typeof usuario?.nome !== 'string' || !usuario.nome.trim()) return;
    greeting.textContent = `Olá, ${usuario.nome}. Você está no painel de ${role}.`;
  } catch {
    // Mantém a saudação por perfil.
  }
}

async function refreshDashboard() {
  if (!onDashboard()) return;
  const token = ++generation;
  let context;
  try {
    context = await getAuthContext();
  } catch {
    return; // app.js trata sessão ausente, 403 e falhas.
  }
  if (token !== generation || !ROLE_LABELS[context.role]) return;
  const role = ROLE_LABELS[context.role];
  const chip = element('dashboard-role');
  chip.textContent = `Perfil: ${role}`;
  chip.hidden = false;
  element('dashboard-greeting').textContent = `Olá! Você está no painel de ${role}.`;
  for (const link of document.querySelectorAll('#dashboard-shortcuts [data-roles]')) {
    link.hidden = !link.dataset.roles.split(' ').includes(context.role);
  }
  const instructor = context.role === 'INSTRUTOR';
  element('dashboard-label-alunos').textContent = instructor ? 'Meus alunos' : 'Alunos';
  element('dashboard-note-alunos').dataset.ok = instructor ? 'Vinculados a você' : 'Cadastrados na academia';
  // Só o ADMIN consulta academias (TH-25); para os demais o card só diria "sem permissão".
  element('academias-total').closest('.col-md-4').hidden = context.role !== 'ADMIN';
  counter('alunos', instructor ? '/api/me/alunos' : '/api/alunos', token);
  counter('exercicios', '/api/exercicios', token);
  counter('treinos', '/api/treinos', token);
  counter('rascunhos', '/api/recomendacoes?status=RASCUNHO', token);
  greet(context, token);
  charts(context, token);
}

window.addEventListener('hashchange', refreshDashboard);
refreshDashboard();
