// TH-66: boas-vindas, contadores e atalhos do Dashboard. Módulo isolado: não altera
// app.js nem os módulos existentes; só lê rotas que já existem e escreve com textContent.
import { getAuthContext, getJson } from './api.js';

const ROLE_LABELS = { ADMIN: 'Administrador', GESTOR: 'Gestor', INSTRUTOR: 'Instrutor' };
const element = (id) => document.getElementById(id);
let generation = 0;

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
    target.textContent = String(value.length);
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
}

window.addEventListener('hashchange', refreshDashboard);
refreshDashboard();
