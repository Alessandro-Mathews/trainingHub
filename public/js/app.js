import { ApiError, getJson, getAuthContext, logout } from './api.js';
import { loadAcademias } from './academias.js';
import { initAlunos, visitAlunos } from './alunos.js';
import { initInstrutores, visitInstrutores } from './instrutores.js';
import { initPlanos, visitPlanos, leavePlanos } from './planos.js';
import { initMatriculas, visitMatriculas, leaveMatriculas, resetMatriculas } from './matriculas.js';
import { initExercicios, visitExercicios, leaveExercicios } from './exercicios.js';
import { initTreinos, visitTreinos, leaveTreinos } from './treinos.js';
import { initRecomendacoes, visitRecomendacoes, leaveRecomendacoes } from './recomendacoes.js';
import { initMinhasMatriculas, visitMinhasMatriculas, leaveMinhasMatriculas, resetMinhasMatriculas } from './minhas-matriculas.js';
import { initMeuTreino, visitMeuTreino, leaveMeuTreino, resetMeuTreino } from './meu-treino.js';

const administrativePages = ['dashboard', 'academias', 'alunos', 'instrutores', 'planos', 'matriculas', 'exercicios', 'treinos', 'recomendacoes'];
const studentPages = ['minhas-matriculas', 'meu-treino'];
const pages = [...administrativePages, ...studentPages];
// TH-66: cada perfil vê no menu só as áreas que pode usar (matriz do AuthorizationService).
// O backend continua sendo a autorização; isto só evita oferecer telas que respondem 403.
const rolePages = {
  ADMIN: administrativePages,
  GESTOR: administrativePages.filter((page) => page !== 'academias'),
  INSTRUTOR: ['dashboard', 'exercicios', 'treinos', 'recomendacoes'],
  ALUNO: studentPages,
};
let authContext = null;

function navigate(moveFocus = true) {
  const requested = location.hash.slice(1);
  const student = authContext?.role === 'ALUNO';
  const instructor = authContext?.role === 'INSTRUTOR';
  const available = authContext ? rolePages[authContext.role] : administrativePages;
  const page = available.includes(requested) ? requested : student ? 'minhas-matriculas' : 'dashboard';
  for (const name of pages) document.getElementById(name).hidden = name !== page;
  for (const link of document.querySelectorAll('[data-page]')) {
    link.hidden = !available.includes(link.dataset.page);
    const active = link.dataset.page === page;
    link.classList.toggle('active', active);
    if (active) link.setAttribute('aria-current', 'page');
    else link.removeAttribute('aria-current');
  }
  for (const item of document.querySelectorAll('.modules-label, .nav-item.unavailable')) {
    // Os itens "Em breve" (aria-disabled) são de gestão; o INSTRUTOR não os usaria.
    item.hidden = student || (instructor && item.getAttribute('aria-disabled') === 'true');
  }
  for (const label of document.querySelectorAll('.admin-context')) label.textContent = student ? 'Área do aluno' : 'Painel administrativo';
  const title = { dashboard: 'Dashboard', academias: 'Academias', alunos: 'Alunos', instrutores: 'Instrutores', planos: 'Planos', matriculas: 'Matrículas', exercicios: 'Exercícios', treinos: 'Treinos', recomendacoes: 'Recomendações', 'minhas-matriculas': 'Minhas matrículas', 'meu-treino': 'Meu treino' }[page];
  document.getElementById('page-context').textContent = title;
  document.title = `${title} | TrainingHub`;
  const sidebar = document.getElementById('sidebar');
  const drawer = window.bootstrap?.Offcanvas.getInstance(sidebar);
  const focusContent = () => document.getElementById('main-content').focus();
  if (drawer && sidebar.classList.contains('show')) {
    if (moveFocus) sidebar.addEventListener('hidden.bs.offcanvas', focusContent, { once: true });
    drawer.hide();
  } else if (moveFocus) focusContent();
  if (authContext && student) {
    if (page === 'minhas-matriculas') visitMinhasMatriculas();
    else leaveMinhasMatriculas();
    if (page === 'meu-treino') visitMeuTreino();
    else leaveMeuTreino();
    if (requested !== page) location.replace(`#${page}`);
  } else if (authContext) {
    if (requested !== page && pages.includes(requested)) location.replace(`#${page}`);
    leaveMinhasMatriculas();
    leaveMeuTreino();
    if (page === 'alunos') visitAlunos();
    if (page === 'instrutores') visitInstrutores();
    if (page === 'planos') visitPlanos();
    else leavePlanos();
    if (page === 'matriculas') visitMatriculas();
    else leaveMatriculas();
    if (page === 'exercicios') visitExercicios();
    else leaveExercicios();
    if (page === 'treinos') visitTreinos();
    else leaveTreinos();
    if (page === 'recomendacoes') visitRecomendacoes();
    else leaveRecomendacoes();
  }
}

async function loadHealth(path, id, healthy, label) {
  const target = document.getElementById(id);
  try {
    const result = await getJson(path);
    const available = healthy(result);
    target.textContent = available ? label : 'Indisponível';
    target.classList.toggle('available', available);
  } catch {
    target.textContent = 'Indisponível';
  }
}

const logo = document.getElementById('brand-logo');
function useTextLogo() {
  logo.hidden = true;
  logo.closest('.brand').classList.add('logo-missing');
}
logo.addEventListener('error', useTextLogo);
if (logo.complete && logo.naturalWidth === 0) useTextLogo();

window.addEventListener('hashchange', () => navigate());
for (const link of document.querySelectorAll('.sidebar a[href^="#"]')) {
  link.addEventListener('click', () => {
    if (location.hash === link.hash) navigate();
  });
}
document.getElementById('refresh-academias').addEventListener('click', loadAcademias);
document.getElementById('retry-academias').addEventListener('click', loadAcademias);
navigate(false);

const authenticatedApp = document.getElementById('authenticated-app');
const sessionState = document.getElementById('session-state');
const sessionTitle = document.getElementById('session-title');
const sessionMessage = document.getElementById('session-message');
const retrySession = document.getElementById('retry-session');
const sessionLogout = document.getElementById('session-logout');
const logoutButton = document.getElementById('logout-button');
let checkingSession = false;
let loggingOut = false;

async function checkSession() {
  if (checkingSession || loggingOut) return;
  checkingSession = true;
  authContext = null;
  resetMinhasMatriculas();
  resetMeuTreino();
  resetMatriculas();
  authenticatedApp.hidden = true;
  sessionState.hidden = false;
  sessionState.setAttribute('aria-busy', 'true');
  sessionTitle.textContent = 'Verificando sessão...';
  sessionMessage.textContent = 'Aguarde para acessar seu painel.';
  retrySession.hidden = true;
  sessionLogout.hidden = true;
  try {
    const identity = await getAuthContext();
    if (!['ADMIN', 'GESTOR', 'INSTRUTOR', 'ALUNO'].includes(identity.role)) throw new ApiError(502);
    authContext = identity;
    initMinhasMatriculas(authContext);
    initMeuTreino(authContext);
    if (authContext.role !== 'ALUNO') {
      initAlunos(authContext);
      initInstrutores(authContext);
      initPlanos(authContext);
      initMatriculas(authContext);
      initExercicios(authContext);
      initTreinos(authContext);
      initRecomendacoes(authContext);
    }
    sessionState.hidden = true;
    authenticatedApp.hidden = false;
    navigate(authContext.role === 'ALUNO');
    if (authContext.role !== 'ALUNO') {
      if (authContext.role === 'ADMIN') loadAcademias();
      loadHealth('/api/health', 'system-status', (data) => data?.status === 'ok' && data.application === 'TrainingHub', 'Operacional');
      loadHealth('/api/health/database', 'database-status', (data) => data?.status === 'ok' && data.database === 'connected', 'Conectado');
    }
  } catch (error) {
    if (error.status === 401) {
      location.replace('/login.html');
      return;
    }
    sessionTitle.textContent = error.status === 403 ? 'Acesso indisponível' : 'Não foi possível acessar o painel.';
    sessionMessage.textContent = error.status === 403 ? 'Sua conta não tem permissão para acessar esta área.'
      : error.status === 0 ? 'Não foi possível conectar ao TrainingHub.' : 'Tente novamente em instantes.';
    retrySession.hidden = false;
    sessionLogout.hidden = false;
  } finally {
    sessionState.setAttribute('aria-busy', 'false');
    checkingSession = false;
  }
}

async function endSession() {
  if (loggingOut || checkingSession) return;
  loggingOut = true;
  authContext = null;
  resetMinhasMatriculas();
  resetMeuTreino();
  resetMatriculas();
  logoutButton.disabled = sessionLogout.disabled = true;
  authenticatedApp.hidden = true;
  sessionState.hidden = false;
  sessionState.setAttribute('aria-busy', 'true');
  sessionTitle.textContent = 'Encerrando sessão...';
  sessionMessage.textContent = 'Aguarde...';
  retrySession.hidden = true;
  sessionLogout.hidden = false;
  try {
    await logout();
    location.replace('/login.html');
  } catch (error) {
    sessionTitle.textContent = 'Não foi possível sair.';
    sessionMessage.textContent = error.status === 0 ? 'Não foi possível conectar ao TrainingHub.'
      : 'Não foi possível sair agora. Tente novamente.';
    retrySession.hidden = false;
    sessionMessage.focus();
  } finally {
    loggingOut = false;
    logoutButton.disabled = sessionLogout.disabled = false;
    sessionState.setAttribute('aria-busy', 'false');
  }
}

retrySession.addEventListener('click', checkSession);
logoutButton.addEventListener('click', endSession);
sessionLogout.addEventListener('click', endSession);
window.addEventListener('pagehide', () => { authenticatedApp.hidden = true; authContext = null; resetMatriculas(); resetMinhasMatriculas(); resetMeuTreino(); });
window.addEventListener('pageshow', (event) => {
  if (event.persisted) location.reload();
});
checkSession();
