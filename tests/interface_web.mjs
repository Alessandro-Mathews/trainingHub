// Optional UI acceptance checks. Uses installed Chrome and Node's native CDP WebSocket; no npm dependencies.
import assert from 'node:assert/strict';
import { spawn } from 'node:child_process';
import { readFile, mkdir, writeFile } from 'node:fs/promises';
import { setTimeout as delay } from 'node:timers/promises';
import path from 'node:path';

const [base, chrome, profile] = process.argv.slice(2);
assert(base && chrome && profile, 'Run through python tests/interface_web.py --browser');
const browser = spawn(chrome, ['--headless=new', '--disable-gpu', '--in-process-gpu', '--no-first-run',
  '--no-default-browser-check', '--remote-debugging-port=0', `--user-data-dir=${profile.replaceAll('\\', '/')}`, 'about:blank'],
  { stdio: ['ignore', 'ignore', 'pipe'], windowsHide: true });
let browserLog = '';
browser.stderr.on('data', (data) => { browserLog += data; });
let socket;
try {
  let port;
  for (let i = 0; i < 100; i++) {
    try { port = (await readFile(path.join(profile, 'DevToolsActivePort'), 'utf8')).split('\n')[0]; break; }
    catch { await delay(100); }
  }
  assert(port, `Chrome debugging port unavailable (exit ${browser.exitCode}): ${browserLog}`);
  const targets = await (await fetch(`http://127.0.0.1:${port}/json/list`, { signal: AbortSignal.timeout(10000) })).json();
  socket = new WebSocket(targets.find((target) => target.type === 'page').webSocketDebuggerUrl);
  await new Promise((resolve, reject) => {
    const timer = setTimeout(() => reject(new Error('Chrome WebSocket connection timed out')), 10000);
    socket.onopen = () => { clearTimeout(timer); resolve(); };
    socket.onerror = (error) => { clearTimeout(timer); reject(error); };
  });
  let sequence = 0;
  const pending = new Map();
  const events = new Map();
  const errors = [];
  const requests = [];
  socket.onmessage = ({ data }) => {
    const message = JSON.parse(data);
    if (message.id) {
      const entry = pending.get(message.id);
      if (!entry) return;
      pending.delete(message.id);
      if (message.error) entry.reject(new Error(JSON.stringify(message.error)));
      else entry.resolve(message.result);
    } else {
      for (const handler of events.get(message.method) ?? []) handler(message.params);
    }
  };
  function call(method, params = {}) {
    return new Promise((resolve, reject) => {
      const id = ++sequence;
      const timer = setTimeout(() => { pending.delete(id); reject(new Error(`CDP timeout: ${method}`)); }, 10000);
      pending.set(id, {
        resolve: (result) => { clearTimeout(timer); resolve(result); },
        reject: (error) => { clearTimeout(timer); reject(error); },
      });
      socket.send(JSON.stringify({ id, method, params }));
    });
  }
  function on(event, handler) { events.set(event, [...(events.get(event) ?? []), handler]); }
  async function evaluate(expression) {
    const result = await call('Runtime.evaluate', { expression, returnByValue: true, awaitPromise: true });
    assert(!result.exceptionDetails, JSON.stringify(result.exceptionDetails));
    return result.result.value;
  }
  async function until(expression) {
    for (let i = 0; i < 100; i++) { if (await evaluate(expression)) return; await delay(100); }
    throw new Error(`Timed out: ${expression}`);
  }
  async function click(selector) { await evaluate(`document.querySelector(${JSON.stringify(selector)}).click()`); }
  async function viewport(width, height = 1000) {
    await call('Emulation.setDeviceMetricsOverride', { width, height, deviceScaleFactor: 1, mobile: false });
  }
  const screenshotDirectory = path.resolve('build/th21-screenshots');
  await mkdir(screenshotDirectory, { recursive: true });
  async function screenshot(name) {
    const { data } = await call('Page.captureScreenshot', { format: 'png', captureBeyondViewport: false });
    await writeFile(path.join(screenshotDirectory, `${name}.png`), Buffer.from(data, 'base64'));
  }
  await call('Page.enable');
  await call('Runtime.enable');
  await call('Network.enable');
  on('Runtime.exceptionThrown', (event) => errors.push(event.exceptionDetails));
  on('Network.requestWillBeSent', (event) => requests.push(event.request.url));
  const password = 'TH24-test-password';
  async function fillLogin(code = '1', email = 'interface@example.test', secret = password) {
    await evaluate(`(() => {
      for (const [id, value] of ${JSON.stringify([['academia-code', code], ['login-email', email], ['login-password', secret]])}) {
        const input = document.getElementById(id);
        input.value = value;
        input.dispatchEvent(new Event('input', { bubbles: true }));
      }
    })()`);
  }
  async function loginReady() {
    await until(`location.pathname === '/login.html' && document.querySelector('#login-submit')?.disabled === false`);
  }
  async function dashboardReady() {
    await until(`location.pathname === '/index.html' && document.querySelector('#authenticated-app')?.hidden === false`);
  }
  // Start without a fixture cookie: the real page must establish its own session.
  await call('Page.navigate', { url: `${base}/index.html` });
  await loginReady();
  assert.equal(await evaluate(`document.querySelector('#login-password').type`), 'password');
  for (const width of [1440, 375]) {
    await viewport(width);
    assert.equal(await evaluate(`document.documentElement.scrollWidth <= innerWidth`), true);
    await screenshot(`login-${width}`);
  }
  await evaluate(`document.querySelector('#academia-code').focus()`);
  await call('Input.dispatchKeyEvent', { type: 'keyDown', key: 'Tab', code: 'Tab', windowsVirtualKeyCode: 9 });
  await call('Input.dispatchKeyEvent', { type: 'keyUp', key: 'Tab', code: 'Tab', windowsVirtualKeyCode: 9 });
  assert.equal(await evaluate(`document.activeElement.id`), 'login-email');
  for (const code of ['0', '-1', '1.5', 'abc', '9223372036854775808']) {
    await fillLogin(code);
    await click('#login-submit');
    assert.equal(await evaluate(`document.querySelector('#academia-code').validity.valid`), false);
  }
  await fillLogin('1', 'invalid-email');
  await click('#login-submit');
  assert.equal(await evaluate(`document.querySelector('#login-email').validity.valid`), false);
  await fillLogin('1', 'interface@example.test', '');
  await click('#login-submit');
  assert.equal(await evaluate(`document.querySelector('#login-password').validity.valid`), false);
  await fillLogin('1', 'interface@example.test', 'wrong');
  await click('#login-submit');
  await until(`document.querySelector('#login-feedback')?.textContent === 'Não foi possível entrar. Verifique suas credenciais.' && !document.querySelector('#login-submit').disabled`);
  assert.equal(await evaluate(`document.querySelector('#login-password').value`), '');

  let loginMode = 'hold';
  let heldLogin;
  let interceptedLogins = 0;
  const loginInterceptionErrors = [];
  on('Fetch.requestPaused', async ({ requestId, request }) => {
    if (request.url !== `${base}/api/auth/login`) return;
    try {
      interceptedLogins++;
      if (loginMode === 'hold') { heldLogin = requestId; return; }
      if (loginMode === 'network') {
        await call('Fetch.failRequest', { requestId, errorReason: 'ConnectionFailed' });
      } else {
        await call('Fetch.fulfillRequest', { requestId, responseCode: Number(loginMode),
          responseHeaders: [{ name: 'Content-Type', value: 'application/json' }],
          body: Buffer.from(JSON.stringify({ message: '<img src=x onerror="window.injected=true"> SQL internal detail' })).toString('base64') });
      }
    } catch (error) { loginInterceptionErrors.push(error); }
  });
  await call('Fetch.enable', { patterns: [{ urlPattern: `${base}/api/auth/login`, requestStage: 'Request' }] });
  for (const [mode, text] of [['400', 'Confira os dados informados.'],
                            ['500', 'Não foi possível entrar agora. Tente novamente.'],
                            ['network', 'Não foi possível conectar ao TrainingHub.']]) {
    loginMode = mode;
    await fillLogin();
    await click('#login-submit');
    await until(`document.querySelector('#login-feedback')?.textContent === ${JSON.stringify(text)} && !document.querySelector('#login-submit').disabled`);
    assert.equal(await evaluate(`document.querySelector('#login-feedback img') === null && window.injected !== true`), true);
  }
  loginMode = 'hold';
  await fillLogin();
  const attemptsBefore = interceptedLogins;
  await click('#login-submit');
  await until(`document.querySelector('#login-form').getAttribute('aria-busy') === 'true'`);
  assert.equal(await evaluate(`document.querySelector('#login-submit').disabled`), true);
  assert.equal(await evaluate(`document.querySelector('#login-submit-text').textContent`), 'Entrando...');
  await evaluate(`document.querySelector('#login-form').dispatchEvent(new Event('submit', { bubbles: true, cancelable: true }))`);
  for (let i = 0; !heldLogin && i < 100; i++) await delay(20);
  assert(heldLogin);
  await delay(100);
  assert.equal(interceptedLogins - attemptsBefore, 1, 'Double submit issued another request');
  await screenshot('login-loading-375');
  await call('Fetch.continueRequest', { requestId: heldLogin });
  await dashboardReady();
  await call('Fetch.disable');
  assert.deepEqual(loginInterceptionErrors, []);
  assert.equal(await evaluate(`localStorage.length === 0 && sessionStorage.length === 0`), true);
  assert.equal(requests.some((url) => url.includes(password) || url.includes('senha=')), false);
  await call('Page.navigate', { url: `${base}/login.html` });
  await dashboardReady();
  await click('#logout-button');
  await loginReady();
  await fillLogin('1', 'gestor@example.test');
  await click('#login-submit');
  await dashboardReady();
  // TH-66: GESTOR não tem AcademiasRead; o menu não oferece Academias e a tela não consulta a rota.
  await until(`document.querySelector('[data-page="academias"]').hidden && !document.querySelector('[data-page="alunos"]').hidden`);
  assert.equal(await evaluate(`document.querySelector('#academias-count').textContent`), 'Consultando');
  await evaluate(`location.hash = 'academias'`);
  await until(`!document.querySelector('#dashboard').hidden && location.hash === '#dashboard'`);
  assert.equal(await evaluate(`location.pathname`), '/index.html');
  await click('#logout-button');
  await loginReady();
  await fillLogin('1', 'unknown@example.test');
  await click('#login-submit');
  await until(`document.querySelector('#login-feedback')?.textContent === 'Sua conta não tem permissão para acessar esta área.' && !document.querySelector('#login-submit').disabled`);
  assert.equal(await evaluate(`location.pathname`), '/login.html');
  await call('Page.navigate', { url: `${base}/index.html` });
  await until(`document.querySelector('#session-title')?.textContent === 'Acesso indisponível'`);
  assert.equal(await evaluate(`document.querySelector('#authenticated-app').hidden`), true);
  await click('#session-logout');
  await loginReady();
  await fillLogin();
  await click('#login-submit');
  await dashboardReady();
  console.log('TH-28 Chrome passed: real form/session/logout, validation, keyboard, mobile/desktop, loading/double submit, HTTP/network errors, 401 redirects, 403 without loop, no storage or credential URL.');
  await viewport(1440);
  await until(`document.querySelector('#academias-total')?.textContent === '1' && document.querySelector('#database-status')?.textContent === 'Conectado'`);
  assert.equal(await evaluate(`document.querySelector('#system-status').textContent`), 'Operacional');
  assert.equal(await evaluate(`document.querySelector('#brand-logo').naturalWidth > 0`), true);
  await screenshot('dashboard-1440');
  await click('[data-page="academias"]');
  await until(`!document.querySelector('#academias').hidden`);
  assert.equal(await evaluate(`document.title`), 'Academias | TrainingHub');
  assert.equal(await evaluate(`document.querySelectorAll('#academias-rows tr').length`), 1);
  assert.match(await evaluate(`document.querySelector('#academias-rows').textContent`), /Academia Centro/);
  assert.equal(await evaluate(`document.querySelector('#academias-rows').textContent.includes('Studio Evolução')`), false);
  assert.equal(await evaluate(`document.activeElement.id`), 'main-content');

  for (const width of [1440, 1024, 768, 375]) {
    await viewport(width);
    await delay(200);
    assert.equal(await evaluate(`document.documentElement.scrollWidth <= innerWidth`), true, `Overflow at ${width}`);
    await screenshot(`academias-${width}`);
    if (width < 992) {
      assert.equal(await evaluate(`getComputedStyle(document.querySelector('.menu-toggle')).display !== 'none'`), true);
      await click('.menu-toggle');
      await until(`document.querySelector('#sidebar').classList.contains('show')`);
      await delay(400);
      await screenshot(`menu-${width}`);
      await call('Input.dispatchKeyEvent', { type: 'keyDown', key: 'Escape', code: 'Escape', windowsVirtualKeyCode: 27 });
      await call('Input.dispatchKeyEvent', { type: 'keyUp', key: 'Escape', code: 'Escape', windowsVirtualKeyCode: 27 });
      await until(`!document.querySelector('#sidebar').classList.contains('show') && !document.querySelector('.offcanvas-backdrop')`);
      await click('.menu-toggle');
      await until(`document.querySelector('#sidebar').classList.contains('show')`);
      await delay(400);
      await click('[data-page="dashboard"]');
      await until(`!document.querySelector('#dashboard').hidden && !document.querySelector('.offcanvas-backdrop')`);
      assert.equal(await evaluate(`document.activeElement.id`), 'main-content');
      assert.equal(await evaluate(`document.documentElement.scrollWidth <= innerWidth`), true);
      await screenshot(`dashboard-${width}`);
      await evaluate(`location.hash = 'academias'`);
      await until(`!document.querySelector('#academias').hidden`);
    }
  }
  // Intercept only this browser's reads. The backend and development data remain untouched.
  let mode = 'loading';
  let heldRequest;
  const interceptionErrors = [];
  on('Fetch.requestPaused', async ({ requestId }) => {
    try {
      if (mode === 'loading') { heldRequest = requestId; return; }
      if (mode === 'real') { await call('Fetch.continueRequest', { requestId }); return; }
      if (mode === 'network') { await call('Fetch.failRequest', { requestId, errorReason: 'ConnectionFailed' }); return; }
      const body = mode === 'empty' ? [] : mode === 'invalid' ? { data: [] } : mode === 'nullable-inactive' ?
        [{ id: 1, nome: 'Academia Centro', ativo: true, cnpj: '12345678000190', email: 'centro@example.test', telefone: '(11) 99999-0000' },
         { id: 2, nome: 'Studio Evolução', ativo: false, cnpj: null, email: null, telefone: null }] : mode === 'xss' ?
        [{ id: 9, nome: '<img src=x onerror="window.injected=true">', ativo: true, cnpj: null, email: null, telefone: null }] :
        { message: 'SQL internal detail must not appear' };
      const status = mode === 'error' ? 500 : mode === 'unauthenticated' ? 401 : mode === 'forbidden' ? 403 : 200;
      await call('Fetch.fulfillRequest', { requestId, responseCode: status,
        responseHeaders: [{ name: 'Content-Type', value: 'application/json' }],
        body: Buffer.from(JSON.stringify(body)).toString('base64') });
    } catch (error) { interceptionErrors.push(error); }
  });
  await call('Fetch.enable', { patterns: [{ urlPattern: `${base}/api/academias`, requestStage: 'Request' }] });
  await click('#refresh-academias');
  await until(`document.querySelector('#academias-panel').getAttribute('aria-busy') === 'true'`);
  assert.match(await evaluate(`document.querySelector('#academias-state').textContent`), /Carregando academias/);
  assert.equal(await evaluate(`document.querySelector('#refresh-academias').disabled`), true);
  await screenshot('loading-375');
  for (let i = 0; !heldRequest && i < 100; i++) await delay(20);
  assert(heldRequest);
  mode = 'empty';
  await call('Fetch.fulfillRequest', { requestId: heldRequest, responseCode: 200,
    responseHeaders: [{ name: 'Content-Type', value: 'application/json' }], body: Buffer.from('[]').toString('base64') });
  await until(`document.querySelector('#academias-total').textContent === '0'`);
  assert.match(await evaluate(`document.querySelector('#academias-state').textContent`), /Nenhuma academia cadastrada/);
  await screenshot('empty-375');
  for (mode of ['error', 'forbidden', 'network', 'invalid']) {
    await click('#refresh-academias');
    await until(`!document.querySelector('#academias-error').hidden && document.querySelector('#academias-panel').getAttribute('aria-busy') === 'false'`);
    assert.equal(await evaluate(`document.querySelector('#academias-total').textContent`), '—');
    assert.equal(await evaluate(`document.body.innerText.includes('SQL internal detail')`), false);
  }
  await screenshot('error-375');
  mode = 'real';
  await click('#retry-academias');
  await until(`document.querySelector('#academias-total').textContent === '1'`);
  // Preserve legacy NULL/inactive rendering coverage with browser-only data;
  // the authenticated API must never expose another Academia to this tenant.
  mode = 'nullable-inactive';
  await click('#refresh-academias');
  await until(`document.querySelector('#academias-total').textContent === '2'`);
  assert.equal(await evaluate(`document.querySelectorAll('#academias-rows tr').length`), 2);
  assert.match(await evaluate(`document.querySelector('#academias-rows').textContent`), /Não informado/);
  assert.match(await evaluate(`document.querySelector('#academias-rows').textContent`), /Inativa/);
  mode = 'xss';
  await click('#refresh-academias');
  await until(`document.querySelector('#academias-total').textContent === '1'`);
  assert.equal(await evaluate(`document.querySelectorAll('#academias-rows img').length`), 0);
  assert.equal(await evaluate(`window.injected === true`), false);
  assert.match(await evaluate(`document.querySelector('#academias-rows').textContent`), /<img src=x/);
  // A real session revocation makes both the resource and /me return 401.
  // This replaces the old generic-error assertion with the approved login redirect.
  await evaluate(`import('/js/api.js').then(api => api.logout())`);
  mode = 'unauthenticated';
  await click('#refresh-academias');
  await loginReady();
  await call('Fetch.disable');
  await fillLogin();
  await click('#login-submit');
  await dashboardReady();
  await evaluate(`document.querySelector('#brand-logo').src = '/images/not-present.png'`);
  await until(`document.querySelector('#brand-logo').hidden`);
  assert.equal(await evaluate(`document.querySelector('.brand').textContent.includes('TrainingHub')`), true);
  await evaluate(`location.hash = 'unknown'`);
  await until(`!document.querySelector('#dashboard').hidden`);
  assert.equal(await evaluate(`document.querySelectorAll('[aria-current="page"]').length`), 1);

  // TH-31 exercises the delivered modules against this suite's isolated server.
  await call('Page.navigate', { url: `${base}/index.html#alunos` });
  await until(`!document.querySelector('#alunos-table-container').hidden && !document.querySelector('#create-aluno').disabled`);
  assert.equal(await evaluate('document.title'), 'Alunos | TrainingHub');
  for (const [width, height] of [[1440, 1000], [375, 812]]) {
    await viewport(width, height);
    assert.equal(await evaluate('document.documentElement.scrollWidth <= innerWidth'), true);
    await screenshot(`alunos-${width}`);
    await click('#create-aluno');
    await until(`document.querySelector('#aluno-create-modal').classList.contains('show') && document.activeElement.id === 'aluno-create-mode'`);
    assert.equal(await evaluate(`document.querySelector('#aluno-create-modal').scrollWidth <= innerWidth`), true);
    await screenshot(`alunos-cadastro-${width}`);
    await call('Input.dispatchKeyEvent', { type: 'keyDown', key: 'Escape', code: 'Escape', windowsVirtualKeyCode: 27 });
    await call('Input.dispatchKeyEvent', { type: 'keyUp', key: 'Escape', code: 'Escape', windowsVirtualKeyCode: 27 });
    await until(`!document.querySelector('.modal-backdrop') && document.activeElement.id === 'create-aluno'`);
  }
  await click('#create-aluno');
  await until(`document.activeElement.id === 'aluno-create-mode'`);
  await evaluate(`(() => {
    document.querySelector('#aluno-create-name').value = 'Aluno com nome longo para validar cadastro e responsividade';
    document.querySelector('#aluno-create-email').value = 'aluno.th31.browser@example.test';
    document.querySelector('#aluno-create-password').value = 'TH31-browser-password';
  })()`);
  await click('#aluno-create-submit');
  await until(`!document.querySelector('.modal-backdrop') && document.querySelector('#alunos-rows').children.length === 2`);
  assert.equal(await evaluate(`document.querySelector('#aluno-create-password').value`), '');
  await click('#alunos-rows tr:last-child button:first-child');
  await until(`document.activeElement.id === 'aluno-edit-name'`);
  const maliciousName = '<img src=x onerror="window.th31Injected=true"> Nome longo para validação';
  await evaluate(`document.querySelector('#aluno-edit-name').value = ${JSON.stringify(maliciousName)}`);
  await screenshot('alunos-edicao-375');
  await click('#aluno-edit-submit');
  await until(`!document.querySelector('.modal-backdrop') && document.querySelector('#alunos-rows').textContent.includes(${JSON.stringify(maliciousName)})`);
  assert.equal(await evaluate(`document.querySelector('#alunos-rows img') === null && window.th31Injected !== true`), true);
  await click('#alunos-rows tr:last-child button[data-action="status"]');
  await until(`document.activeElement.id === 'aluno-status-submit'`);
  assert.equal(await evaluate(`document.querySelector('#aluno-status-question img') === null`), true);
  assert.match(await evaluate(`document.querySelector('#aluno-status-explanation').textContent`), /impede.*login/);
  await screenshot('alunos-status-375');
  await click('#aluno-status-submit');
  await until(`!document.querySelector('.modal-backdrop') && document.querySelector('#alunos-rows tr:last-child').textContent.includes('Inativo')`);
  await click('#alunos-rows tr:last-child button[data-action="status"]');
  await until(`document.activeElement.id === 'aluno-status-submit'`);
  await click('#aluno-status-submit');
  await until(`!document.querySelector('.modal-backdrop') && !document.querySelector('#alunos-rows tr:last-child').textContent.includes('Inativo')`);
  const beforeRefresh = requests.length;
  await click('#refresh-alunos');
  await until(`document.querySelector('#alunos-panel').getAttribute('aria-busy') === 'false' && !document.querySelector('#create-aluno').disabled`);
  assert.equal(requests.slice(beforeRefresh).filter(url => url === base + '/api/alunos').length, 1);
  assert.equal(requests.slice(beforeRefresh).filter(url => url.startsWith(base + '/api/usuarios?')).length, 1);
  assert.equal(requests.slice(beforeRefresh).some(url => url.startsWith(base + '/api/usuarios/')), false);

  events.set('Fetch.requestPaused', []);
  let alunoMode = 'empty';
  let releaseAlunos;
  on('Fetch.requestPaused', async ({requestId}) => {
    if (alunoMode === 'hold') { releaseAlunos = requestId; return; }
    await call('Fetch.fulfillRequest', { requestId, responseCode: alunoMode === 'error' ? 500 : 200,
      responseHeaders: [{name:'Content-Type',value:'application/json'}],
      body:Buffer.from(alunoMode === 'empty' ? '[]' : '{}').toString('base64') });
  });
  await call('Fetch.enable', { patterns: [{urlPattern:`${base}/api/alunos`,requestStage:'Request'}] });
  await click('#refresh-alunos');
  await until(`document.querySelector('#alunos-state').textContent.includes('Nenhum aluno cadastrado.') && !document.querySelector('#create-aluno').disabled`);
  await screenshot('alunos-vazio-375');
  alunoMode = 'error';
  await click('#refresh-alunos');
  await until(`!document.querySelector('#alunos-error').hidden && !document.querySelector('#refresh-alunos').disabled`);
  await screenshot('alunos-erro-375');
  alunoMode = 'hold';
  await click('#retry-alunos');
  await until(`document.querySelector('#alunos-panel').getAttribute('aria-busy') === 'true'`);
  assert.match(await evaluate(`document.querySelector('#alunos-state').textContent`), /Carregando alunos/);
  await screenshot('alunos-loading-375');
  for(let i=0;!releaseAlunos && i<100;i++) await delay(20);
  assert(releaseAlunos);
  await call('Fetch.continueRequest', {requestId:releaseAlunos});
  await until(`!document.querySelector('#alunos-table-container').hidden`);
  await call('Fetch.disable');
  assert.equal(await evaluate(`document.documentElement.scrollWidth <= innerWidth`), true);
  assert.equal(await evaluate(`localStorage.length === 0 && sessionStorage.length === 0`), true);
  console.log('TH-31 Chrome passed: direct hash, list/join/no N+1, real create/edit/deactivate/reactivate, XSS, modal focus/Escape/return, loading/empty/error/retry, desktop and 375x812 without global overflow.');
  {
  // TH-32 exercises the delivered modules against this suite's isolated server.
  await call('Page.navigate', { url: `${base}/index.html#instrutores` });
  await until(`!document.querySelector('#instrutores-table-container').hidden && !document.querySelector('#create-instrutor').disabled`);
  assert.equal(await evaluate('document.title'), 'Instrutores | TrainingHub');
  for (const [width, height] of [[1440, 1000], [375, 812]]) {
    await viewport(width, height);
    assert.equal(await evaluate('document.documentElement.scrollWidth <= innerWidth'), true);
    await screenshot(`instrutores-${width}`);
    await click('#create-instrutor');
    await until(`document.querySelector('#instrutor-create-modal').classList.contains('show') && document.activeElement.id === 'instrutor-create-mode'`);
    assert.equal(await evaluate(`document.querySelector('#instrutor-create-modal').scrollWidth <= innerWidth`), true);
    await screenshot(`instrutores-cadastro-${width}`);
    await call('Input.dispatchKeyEvent', { type: 'keyDown', key: 'Escape', code: 'Escape', windowsVirtualKeyCode: 27 });
    await call('Input.dispatchKeyEvent', { type: 'keyUp', key: 'Escape', code: 'Escape', windowsVirtualKeyCode: 27 });
    await until(`!document.querySelector('.modal-backdrop') && document.activeElement.id === 'create-instrutor'`);
  }
  await click('#create-instrutor');
  await until(`document.activeElement.id === 'instrutor-create-mode'`);
  await evaluate(`(() => {
    document.querySelector('#instrutor-create-name').value = 'Instrutor com nome longo para validar cadastro e responsividade';
    document.querySelector('#instrutor-create-email').value = 'instrutor.th32.browser@example.test';
    document.querySelector('#instrutor-create-password').value = 'TH32-browser-password';
  })()`);
  await click('#instrutor-create-submit');
  await until(`!document.querySelector('.modal-backdrop') && document.querySelector('#instrutores-rows').children.length === 2`);
  assert.equal(await evaluate(`document.querySelector('#instrutor-create-password').value`), '');
  await click('#instrutores-rows tr:last-child button:first-child');
  await until(`document.activeElement.id === 'instrutor-edit-name'`);
  const maliciousName = '<img src=x onerror="window.th32Injected=true"> Nome longo para validação';
  await evaluate(`document.querySelector('#instrutor-edit-name').value = ${JSON.stringify(maliciousName)}`);
  await screenshot('instrutores-edicao-375');
  await click('#instrutor-edit-submit');
  await until(`!document.querySelector('.modal-backdrop') && document.querySelector('#instrutores-rows').textContent.includes(${JSON.stringify(maliciousName)})`);
  assert.equal(await evaluate(`document.querySelector('#instrutores-rows img') === null && window.th32Injected !== true`), true);
  await click('#instrutores-rows tr:last-child button:last-child');
  await until(`document.activeElement.id === 'instrutor-status-submit'`);
  assert.equal(await evaluate(`document.querySelector('#instrutor-status-question img') === null`), true);
  assert.match(await evaluate(`document.querySelector('#instrutor-status-explanation').textContent`), /impede.*login/);
  await screenshot('instrutores-status-375');
  await click('#instrutor-status-submit');
  await until(`!document.querySelector('.modal-backdrop') && document.querySelector('#instrutores-rows tr:last-child').textContent.includes('Inativo')`);
  await click('#instrutores-rows tr:last-child button:last-child');
  await until(`document.activeElement.id === 'instrutor-status-submit'`);
  await click('#instrutor-status-submit');
  await until(`!document.querySelector('.modal-backdrop') && !document.querySelector('#instrutores-rows tr:last-child').textContent.includes('Inativo')`);
  const beforeRefresh = requests.length;
  await click('#refresh-instrutores');
  await until(`document.querySelector('#instrutores-panel').getAttribute('aria-busy') === 'false' && !document.querySelector('#create-instrutor').disabled`);
  assert.equal(requests.slice(beforeRefresh).filter(url => url === base + '/api/instrutores').length, 1);
  assert.equal(requests.slice(beforeRefresh).filter(url => url.startsWith(base + '/api/usuarios?')).length, 1);
  assert.equal(requests.slice(beforeRefresh).some(url => url.startsWith(base + '/api/usuarios/')), false);

  events.set('Fetch.requestPaused', []);
  let instrutorMode = 'empty';
  let releaseInstrutores;
  on('Fetch.requestPaused', async ({requestId}) => {
    if (instrutorMode === 'hold') { releaseInstrutores = requestId; return; }
    await call('Fetch.fulfillRequest', { requestId, responseCode: instrutorMode === 'error' ? 500 : 200,
      responseHeaders: [{name:'Content-Type',value:'application/json'}],
      body:Buffer.from(instrutorMode === 'empty' ? '[]' : '{}').toString('base64') });
  });
  await call('Fetch.enable', { patterns: [{urlPattern:`${base}/api/instrutores`,requestStage:'Request'}] });
  await click('#refresh-instrutores');
  await until(`document.querySelector('#instrutores-state').textContent.includes('Nenhum instrutor cadastrado.') && !document.querySelector('#create-instrutor').disabled`);
  await screenshot('instrutores-vazio-375');
  instrutorMode = 'error';
  await click('#refresh-instrutores');
  await until(`!document.querySelector('#instrutores-error').hidden && !document.querySelector('#refresh-instrutores').disabled`);
  await screenshot('instrutores-erro-375');
  instrutorMode = 'hold';
  await click('#retry-instrutores');
  await until(`document.querySelector('#instrutores-panel').getAttribute('aria-busy') === 'true'`);
  assert.match(await evaluate(`document.querySelector('#instrutores-state').textContent`), /Carregando instrutores/);
  await screenshot('instrutores-loading-375');
  for(let i=0;!releaseInstrutores && i<100;i++) await delay(20);
  assert(releaseInstrutores);
  await call('Fetch.continueRequest', {requestId:releaseInstrutores});
  await until(`!document.querySelector('#instrutores-table-container').hidden`);
  await call('Fetch.disable');
  assert.equal(await evaluate(`document.documentElement.scrollWidth <= innerWidth`), true);
  assert.equal(await evaluate(`localStorage.length === 0 && sessionStorage.length === 0`), true);
  console.log('TH-32 Chrome passed: direct hash, list/join/no N+1, real create/edit/deactivate/reactivate, XSS, modal focus/Escape/return, loading/empty/error/retry, desktop and 375x812 without global overflow.');
  }
  // TH-33 uses the same isolated server and records created by TH-31/TH-32.
  await call('Page.navigate', { url: `${base}/index.html#alunos` });
  await until(`!document.querySelector('#alunos-table-container').hidden && !document.querySelector('#create-aluno').disabled`);
  const th33Instructors = await evaluate(`import('/js/api.js').then(api => api.getJson('/api/instrutores'))`);
  assert(th33Instructors.length >= 2);
  const th33Action = '#alunos-rows tr:first-child button[data-action="responsavel"]';
  const setInstructor = async (id) => evaluate(`(() => {
    const select = document.querySelector('#aluno-responsavel-select');
    select.value = ${JSON.stringify(id)}; select.dispatchEvent(new Event('change', {bubbles:true}));
  })()`);
  for (const [width, height] of [[1440, 1000], [375, 812]]) {
    await viewport(width, height);
    const beforeModal = requests.length;
    await evaluate(`window.th33Opener = document.querySelector(${JSON.stringify(th33Action)})`);
    await click(th33Action);
    await until(`document.querySelector('#aluno-responsavel-modal').classList.contains('show') && document.querySelector('#aluno-responsavel-form').getAttribute('aria-busy') === 'false' && document.activeElement.id === 'aluno-responsavel-cancel'`);
    assert.equal(requests.slice(beforeModal).filter(url => url.startsWith(base+'/api/')).length, 4);
    assert.equal(requests.slice(beforeModal).filter(url => /\/alunos\/[^/]+\/instrutor$/.test(url)).length, 1);
    assert.match(await evaluate(`document.querySelector('#aluno-responsavel-current').textContent`), /Nenhum instrutor definido/);
    assert.equal(await evaluate(`document.documentElement.scrollWidth <= innerWidth && document.querySelector('#aluno-responsavel-modal').scrollWidth <= innerWidth`), true);
    await screenshot(`aluno-instrutor-${width}`);
    await evaluate(`document.querySelector('#aluno-responsavel-select').focus()`);
    await call('Input.dispatchKeyEvent', {type:'keyDown',key:'Tab',code:'Tab',windowsVirtualKeyCode:9});
    await call('Input.dispatchKeyEvent', {type:'keyUp',key:'Tab',code:'Tab',windowsVirtualKeyCode:9});
    assert.equal(await evaluate(`document.activeElement.id`), 'aluno-responsavel-refresh');
    await call('Input.dispatchKeyEvent', {type:'keyDown',key:'Tab',code:'Tab',windowsVirtualKeyCode:9,modifiers:8});
    await call('Input.dispatchKeyEvent', {type:'keyUp',key:'Tab',code:'Tab',windowsVirtualKeyCode:9,modifiers:8});
    assert.equal(await evaluate(`document.activeElement.id`), 'aluno-responsavel-select');
    await call('Input.dispatchKeyEvent', {type:'keyDown',key:'Escape',code:'Escape',windowsVirtualKeyCode:27});
    await call('Input.dispatchKeyEvent', {type:'keyUp',key:'Escape',code:'Escape',windowsVirtualKeyCode:27});
    await until(`!document.querySelector('.modal-backdrop') && document.activeElement === window.th33Opener`);
  }
  // I1: an enabled opener during Bootstrap's hide transition used to start a
  // load whose show() was ignored, leaving the section permanently locked.
  await click(th33Action);
  await until(`document.activeElement.id === 'aluno-responsavel-cancel' && document.querySelector('#aluno-responsavel-form').getAttribute('aria-busy') === 'false'`);
  const beforeClosing = requests.length;
  const closingState = await evaluate(`(() => {
    const modal=document.querySelector('#aluno-responsavel-modal');
    window.th33TransitionOpener=document.querySelector(${JSON.stringify(th33Action)});
    document.querySelector('#aluno-responsavel-cancel').click();
    const next=document.querySelector('#alunos-rows tr:last-child button[data-action="responsavel"]');
    const state={transitioning:window.bootstrap.Modal.getInstance(modal)._isTransitioning,
      nextDisabled:next.disabled,refreshDisabled:document.querySelector('#refresh-alunos').disabled};
    next.click();return state;
  })()`);
  assert.equal(closingState.transitioning,true);
  assert.equal(closingState.nextDisabled,true);
  assert.equal(closingState.refreshDisabled,true);
  await until(`!document.querySelector('.modal-backdrop') && !document.querySelector('#refresh-alunos').disabled`);
  assert.equal(requests.length,beforeClosing,'I1: closing must not start B GETs');
  assert.equal(await evaluate(`document.activeElement === window.th33TransitionOpener && document.querySelector('#aluno-responsavel-form').getAttribute('aria-busy') === 'false'`),true);
  const th33StudentB=await evaluate(`document.querySelector('#alunos-rows tr:last-child td:first-child').textContent`);
  const beforeReopen=requests.length;
  await click('#alunos-rows tr:last-child button[data-action="responsavel"]');
  await until(`document.activeElement.id === 'aluno-responsavel-cancel' && document.querySelector('#aluno-responsavel-form').getAttribute('aria-busy') === 'false'`);
  assert.equal(requests.length,beforeReopen+4);
  assert.equal(await evaluate(`document.querySelector('#aluno-responsavel-aluno').textContent`),th33StudentB);
  assert.equal(await evaluate(`document.querySelector('#aluno-responsavel-modal').classList.contains('show')`),true);
  await click('#aluno-responsavel-modal .btn-close');
  await until(`!document.querySelector('.modal-backdrop') && !document.querySelector('#refresh-alunos').disabled`);
  await click(th33Action);
  await until(`document.querySelector('#aluno-responsavel-form').getAttribute('aria-busy') === 'false'`);
  await setInstructor(th33Instructors[0].id);
  const beforeDefine = requests.length;
  await click('#aluno-responsavel-submit');
  await until(`document.querySelector('#aluno-responsavel-feedback').textContent.includes('definido com sucesso')`);
  assert.equal(requests.length, beforeDefine+1, 'Successful definition adds only one PUT');
  await setInstructor(th33Instructors[0].id);
  assert.equal(await evaluate(`document.querySelector('#aluno-responsavel-submit').disabled`), true);
  await click('#aluno-responsavel-cancel');
  await until(`!document.querySelector('.modal-backdrop')`);
  const th33HistoricalUser=await evaluate(`import('/js/api.js').then(api => api.getJson('/api/usuarios/${th33Instructors[0].usuario_id}?academia_id=1'))`);
  assert.notEqual(th33Instructors[0].id,th33HistoricalUser.id);
  await evaluate(`import('/js/api.js').then(api => api.putJson('/api/usuarios/${th33Instructors[0].usuario_id}/status', {ativo:false}))`);
  await click(th33Action);
  await until(`document.querySelector('#aluno-responsavel-form').getAttribute('aria-busy') === 'false'`);
  assert.match(await evaluate(`document.querySelector('#aluno-responsavel-history').textContent`), /Indisponível para nova seleção/);
  assert.equal(await evaluate(`Array.from(document.querySelector('#aluno-responsavel-select').options).some(option => option.value === ${JSON.stringify(th33Instructors[0].id)})`), false);
  assert.equal(await evaluate(`document.querySelector('#aluno-responsavel-current').textContent.includes('Nenhum')`), false);
  assert.equal(await evaluate(`document.querySelector('#aluno-responsavel-current').textContent`),`${th33HistoricalUser.nome} — ${th33HistoricalUser.email}`);
  assert.equal(await evaluate(`Array.from(document.querySelector('#aluno-responsavel-select').options).some(option => option.value === ${JSON.stringify(th33Instructors[1].id)})`),true);
  await screenshot('aluno-instrutor-historico-375');
  await setInstructor(th33Instructors[1].id);
  await click('#aluno-responsavel-submit');
  await until(`document.querySelector('#aluno-responsavel-feedback').textContent.includes('alterado com sucesso')`);
  assert.equal(await evaluate(`document.querySelector('#aluno-responsavel-modal img') === null && window.th32Injected !== true`), true);
  assert.equal(await evaluate(`document.documentElement.scrollWidth <= innerWidth && document.querySelector('#aluno-responsavel-modal').scrollWidth <= innerWidth`), true);
  await screenshot('aluno-instrutor-alterado-375');
  await click('#aluno-responsavel-cancel');
  await until(`!document.querySelector('.modal-backdrop')`);
  await evaluate(`import('/js/api.js').then(api => api.putJson('/api/usuarios/${th33Instructors[0].usuario_id}/status', {ativo:true}))`);
  await click(th33Action);
  await until(`document.querySelector('#aluno-responsavel-form').getAttribute('aria-busy') === 'false'`);
  await setInstructor(th33Instructors[0].id);
  events.set('Fetch.requestPaused', []);
  let th33Write;
  on('Fetch.requestPaused', async ({requestId}) => { th33Write=requestId; });
  await call('Fetch.enable', {patterns:[{urlPattern:`${base}/api/alunos/*/instrutor`,requestStage:'Request'}]});
  await click('#aluno-responsavel-submit');
  await until(`document.querySelector('#aluno-responsavel-submit').disabled && document.querySelector('#aluno-responsavel-feedback').textContent === 'Salvando...'`);
  const beforeDouble = requests.length;
  await click('#aluno-responsavel-submit');
  assert.equal(requests.length,beforeDouble);
  await call('Input.dispatchKeyEvent', {type:'keyDown',key:'Escape',code:'Escape',windowsVirtualKeyCode:27});
  await call('Input.dispatchKeyEvent', {type:'keyUp',key:'Escape',code:'Escape',windowsVirtualKeyCode:27});
  assert.equal(await evaluate(`document.querySelector('#aluno-responsavel-modal').classList.contains('show') && document.querySelector('#aluno-responsavel-cancel').disabled`), true);
  for(let index=0; !th33Write && index<100; index++) await delay(20);
  assert(th33Write);
  await call('Fetch.continueRequest', {requestId:th33Write});
  await until(`document.querySelector('#aluno-responsavel-feedback').textContent.includes('alterado com sucesso')`);
  await call('Fetch.disable');
  await click('#aluno-responsavel-cancel');
  await until(`!document.querySelector('.modal-backdrop')`);
  console.log('TH-33 Chrome passed: closing/hidden/reopen lifecycle, real definition/replacement/historical identity, four-GET modal, one-PUT save, XSS, double-submit/Escape write lock, keyboard/focus return, desktop and 375x812 without global overflow.');
  // TH-39 uses the delivered forms and the real Planos API in this isolated database.
  await viewport(1440);
  await click('[data-page="planos"]');
  await until(`!document.querySelector('#planos').hidden && document.querySelector('#planos-panel').getAttribute('aria-busy') === 'false'`);
  assert.equal(await evaluate(`document.title`), 'Planos | TrainingHub');
  assert.equal(await evaluate(`document.activeElement.id`), 'main-content');
  assert.match(await evaluate(`document.querySelector('#planos-state').textContent`), /Nenhum plano cadastrado/);
  await evaluate(`(() => {
    window.th39ModalWrites = [];
    window.th39OriginalFetch = window.fetch;
    window.fetch = function(input, options) {
      if (['POST','PUT'].includes(options?.method) && String(input).startsWith('/api/planos')) window.th39ModalWrites.push(options.method);
      return window.th39OriginalFetch.apply(this, arguments);
    };
  })()`);
  async function cancelPlanoDuringTransition(kind, opener, escape = false) {
    await click(opener);
    await until(`!document.querySelector('#plano-${kind}-submit').disabled`);
    const before = await evaluate(`window.th39ModalWrites.length`);
    await evaluate(`(() => {
      const kind = ${JSON.stringify(kind)}, modal = document.getElementById('plano-'+kind+'-modal');
      if (kind === 'create') {
        for (const [field,value] of [['name','Cancelado'],['value','99,90'],['duration','30']]) document.getElementById('plano-create-'+field).value=value;
      }
      window.th39DuringHide = null;
      modal.addEventListener('hide.bs.modal', () => queueMicrotask(() => {
        const submit = document.getElementById('plano-'+kind+'-submit');
        window.th39DuringHide = {disabled:submit.disabled, visible:modal.style.display !== 'none'};
        const target = kind === 'status' ? submit : document.getElementById('plano-'+kind+'-form');
        target.dispatchEvent(new Event(kind === 'status' ? 'click' : 'submit', {bubbles:true,cancelable:true}));
      }), {once:true});
    })()`);
    if (escape) {
      await call('Input.dispatchKeyEvent', {type:'keyDown',key:'Escape',code:'Escape',windowsVirtualKeyCode:27});
      await call('Input.dispatchKeyEvent', {type:'keyUp',key:'Escape',code:'Escape',windowsVirtualKeyCode:27});
    } else await click(`#plano-${kind}-modal .modal-footer [data-bs-dismiss="modal"]`);
    await until(`!document.querySelector('.modal-backdrop') && document.querySelector('#planos-panel').getAttribute('aria-busy') === 'false'`);
    assert.deepEqual(await evaluate(`window.th39DuringHide`), {disabled:true,visible:true});
    assert.equal(await evaluate(`window.th39ModalWrites.length`), before, `${kind} wrote after cancellation`);
    assert.equal(await evaluate(`document.querySelector('#refresh-planos').disabled || document.querySelector('#create-plano').disabled`), false);
    assert.equal(await evaluate(`document.activeElement === document.querySelector(${JSON.stringify(opener)})`), true);
  }
  await cancelPlanoDuringTransition('create', '#create-plano');
  await cancelPlanoDuringTransition('create', '#create-plano', true);
  await click('#create-plano');
  await until(`document.querySelector('#plano-create-modal').classList.contains('show') && document.activeElement.id === 'plano-create-name'`);
  await call('Input.dispatchKeyEvent', {type:'keyDown',key:'Tab',code:'Tab',windowsVirtualKeyCode:9});
  await call('Input.dispatchKeyEvent', {type:'keyUp',key:'Tab',code:'Tab',windowsVirtualKeyCode:9});
  assert.equal(await evaluate(`document.activeElement.id`), 'plano-create-description');
  const th39Name = '<img src=x onerror="window.th39Injected=true"> Plano TH39';
  const th39Description = '<script>window.th39Injected=true</script> Descrição completa\n' + 'conteúdo '.repeat(90);
  await evaluate(`(() => {
    for (const [field,value] of ${JSON.stringify([['name',th39Name],['description',th39Description],['value','99,90'],['duration','30']])}) {
      const input=document.getElementById('plano-create-'+field); input.value=value; input.dispatchEvent(new Event('input',{bubbles:true}));
    }
  })()`);
  await click('#plano-create-submit');
  await until(`!document.querySelector('.modal-backdrop') && document.querySelector('#planos-feedback').textContent.includes('cadastrado com sucesso') && document.querySelector('#planos-panel').getAttribute('aria-busy') === 'false'`);
  assert.equal(await evaluate(`document.querySelectorAll('#planos-rows tr').length`), 1);
  assert.equal(await evaluate(`document.querySelectorAll('#planos-rows img, #planos-rows script').length`), 0);
  assert.equal(await evaluate(`window.th39Injected === undefined`), true);
  assert.match(await evaluate(`document.querySelector('#planos-rows').textContent`), /R\$ 99,90/);
  await cancelPlanoDuringTransition('edit', '#planos-rows button[aria-label^="Editar plano"]');
  await cancelPlanoDuringTransition('edit', '#planos-rows button[aria-label^="Editar plano"]', true);
  await cancelPlanoDuringTransition('status', '#planos-rows button[aria-label^="Desativar plano"]');
  await cancelPlanoDuringTransition('status', '#planos-rows button[aria-label^="Desativar plano"]', true);
  await click('#planos-rows button[aria-label^="Desativar plano"]');
  await until(`!document.querySelector('#plano-status-submit').disabled && document.querySelector('#plano-status-modal').classList.contains('show')`);
  await click('#plano-status-submit');
  await until(`!document.querySelector('.modal-backdrop') && document.querySelector('#planos-feedback').textContent.includes('desativado com sucesso') && !document.querySelector('#planos-rows button[aria-label^="Editar plano"]').disabled`);
  await click('#planos-rows button[aria-label^="Editar plano"]');
  await until(`!document.querySelector('#plano-edit-submit').disabled && document.activeElement.id === 'plano-edit-name'`);
  assert.equal(await evaluate(`document.querySelector('#plano-edit-description').value`), th39Description);
  await evaluate(`document.querySelector('#plano-edit-value').value='92233720368547758,07';document.querySelector('#plano-edit-duration').value='9223372036854775807';`);
  await click('#plano-edit-submit');
  await until(`!document.querySelector('.modal-backdrop') && document.querySelector('#planos-feedback').textContent.includes('atualizado com sucesso') && document.querySelector('#planos-panel').getAttribute('aria-busy') === 'false'`);
  assert.match(await evaluate(`document.querySelector('#planos-rows').textContent`), /92\.233\.720\.368\.547\.758,07/);
  assert.match(await evaluate(`document.querySelector('#planos-rows').textContent`), /9223372036854775807 dias/);
  await click('#planos-rows button[aria-label^="Ativar plano"]');
  await until(`!document.querySelector('#plano-status-submit').disabled`);
  await click('#plano-status-submit');
  await until(`!document.querySelector('.modal-backdrop') && document.querySelector('#planos-feedback').textContent.includes('ativado com sucesso') && document.querySelector('#planos-panel').getAttribute('aria-busy') === 'false'`);
  for(const width of [1440,1024,768,375]){
    await viewport(width); await delay(150);
    assert.equal(await evaluate(`document.documentElement.scrollWidth <= innerWidth`),true,`Planos overflow at ${width}`);
    assert.equal(await evaluate(`getComputedStyle(document.querySelector('#planos-rows td')).display`),width<576?'block':'table-cell');
    await screenshot(`planos-${width}`);
  }
  await click('#planos-rows button[aria-label^="Editar plano"]');
  await until(`document.activeElement.id === 'plano-edit-name'`);
  await call('Input.dispatchKeyEvent',{type:'keyDown',key:'Escape',code:'Escape',windowsVirtualKeyCode:27});
  await call('Input.dispatchKeyEvent',{type:'keyUp',key:'Escape',code:'Escape',windowsVirtualKeyCode:27});
  await until(`!document.querySelector('.modal-backdrop')`);
  assert.match(await evaluate(`document.activeElement.getAttribute('aria-label')`),/^Editar plano/);
  await evaluate(`window.fetch = window.th39OriginalFetch`);
  console.log('TH-39 Chrome passed: navigation/title/focus, real create/edit/status, full description, XSS, exact int64, keyboard/Escape/focus return and stacked mobile at 375px.');
  // TH-40 contracts use the same isolated database and the delivered Bootstrap modals.
  const th40Name = '<img src=x onerror="window.th40Injected=true"> Aluno TH40';
  const th40PlanName = '<script>window.th40Injected=true</script> Plano TH40';
  const th40Fixtures = await evaluate(`(async () => {
    const api = await import('/js/api.js');
    const profile = (await api.getJson('/api/perfis')).find(value => value.nome === 'Aluno' && value.ativo === 1);
    const account = await api.postJson('/api/usuarios', {academia_id:'1',perfil_id:profile.id,
      nome:${JSON.stringify(th40Name)},email:'th40-browser@example.test',senha:'TH40-browser-secret'});
    const aluno = await api.postJson('/api/alunos', {usuario_id:account.id});
    const plano = await api.postJson('/api/planos', {nome:${JSON.stringify(th40PlanName)},descricao:null,
      valor_centavos:'9223372036854775807',duracao_dias:'1'});
    return {account,aluno,plano};
  })()`);
  assert.notEqual(th40Fixtures.aluno.id, th40Fixtures.account.id, 'Aluno.id differs from Usuario.id');
  await viewport(1440);
  const th40BeforeList = requests.length;
  await click('[data-page="matriculas"]');
  await until(`!document.querySelector('#matriculas').hidden && !document.querySelector('#create-matricula').disabled`);
  assert.equal(await evaluate(`document.title`), 'Matrículas | TrainingHub');
  assert.equal(await evaluate(`document.activeElement.id`), 'main-content');
  assert.match(await evaluate(`document.querySelector('#matriculas-state').textContent`), /Nenhuma matrícula/);
  assert.deepEqual(requests.slice(th40BeforeList).filter(url=>url.startsWith(base+'/api/')).map(url=>url.slice(base.length)).sort(),
    ['/api/alunos','/api/matriculas','/api/usuarios?academia_id=1'].sort(), 'Collection joins, no N+1');
  await evaluate(`(() => {
    window.th40Writes = [];
    window.th40OriginalFetch = window.fetch;
    window.fetch = async function(input, options) {
      const write = ['POST','PUT'].includes(options?.method) && String(input).startsWith('/api/matriculas');
      if (write) window.th40Writes.push({url:String(input),method:options.method,
        hasBody:Object.hasOwn(options,'body'),body:options.body,contentType:options.headers['Content-Type'] || null});
      if (window.th40FailUsers && String(input).startsWith('/api/usuarios?')) return new Response('{}',{status:503});
      const response = await window.th40OriginalFetch.apply(this, arguments);
      if (write && window.th40HoldWrite) await new Promise(resolve => {window.th40ReleaseWrite=resolve;});
      return response;
    };
  })()`);
  const th40Select = async () => evaluate(`(() => {
    for (const [id,value] of ${JSON.stringify([['matricula-create-aluno',th40Fixtures.aluno.id],['matricula-create-plano',th40Fixtures.plano.id]])}) {
      const select=document.getElementById(id);select.value=value;select.dispatchEvent(new Event('change',{bubbles:true}));
    }
  })()`);
  const th40CancelAction = '#matriculas-rows button[aria-label^="Cancelar matrícula"]';
  async function th40CancelTransition(kind, escape) {
    const opener = kind === 'create' ? '#create-matricula' : th40CancelAction;
    await evaluate(`window.th40Opener=document.querySelector(${JSON.stringify(opener)})`);
    await click(opener);
    await until(`document.querySelector('#matricula-${kind}-modal').getAttribute('aria-busy') === 'false' && document.querySelector('#matricula-${kind}-modal').classList.contains('show')`);
    if (kind === 'create') await th40Select();
    await until(`!document.querySelector('#matricula-${kind}-submit').disabled`);
    const before = await evaluate(`window.th40Writes.length`);
    await evaluate(`(() => {
      const modal=document.getElementById('matricula-${kind}-modal');
      window.th40DuringHide=null;
      modal.addEventListener('hide.bs.modal',()=>queueMicrotask(()=>{
        const target=document.getElementById('${kind === 'create' ? 'matricula-create-form' : 'matricula-cancel-submit'}');
        window.th40DuringHide={disabled:document.getElementById('matricula-${kind}-submit').disabled,visible:modal.style.display!=='none'};
        target.dispatchEvent(new Event('${kind === 'create' ? 'submit' : 'click'}',{bubbles:true,cancelable:true}));
      }),{once:true});
    })()`);
    if (escape) {
      await call('Input.dispatchKeyEvent',{type:'keyDown',key:'Escape',code:'Escape',windowsVirtualKeyCode:27});
      await call('Input.dispatchKeyEvent',{type:'keyUp',key:'Escape',code:'Escape',windowsVirtualKeyCode:27});
    } else await click(`#matricula-${kind}-modal .modal-footer [data-bs-dismiss="modal"]`);
    await until(`!document.querySelector('.modal-backdrop') && !document.querySelector('#refresh-matriculas').disabled`);
    assert.deepEqual(await evaluate(`window.th40DuringHide`),{disabled:true,visible:true});
    assert.equal(await evaluate(`window.th40Writes.length`),before,`${kind} wrote after hide`);
    assert.equal(await evaluate(`document.activeElement === window.th40Opener`),true);
  }
  await th40CancelTransition('create',false);
  await th40CancelTransition('create',true);
  await click('#create-matricula');
  await until(`!document.querySelector('#matricula-create-aluno').disabled && document.activeElement.id === 'matricula-create-aluno'`);
  await call('Input.dispatchKeyEvent',{type:'keyDown',key:'Tab',code:'Tab',windowsVirtualKeyCode:9});
  await call('Input.dispatchKeyEvent',{type:'keyUp',key:'Tab',code:'Tab',windowsVirtualKeyCode:9});
  assert.equal(await evaluate(`document.activeElement.id`),'matricula-create-plano');
  await th40Select();
  await evaluate(`window.th40HoldWrite=true;document.querySelector('#matricula-create-form').dispatchEvent(new Event('submit',{bubbles:true,cancelable:true}));document.querySelector('#matricula-create-form').dispatchEvent(new Event('submit',{bubbles:true,cancelable:true}));`);
  await until(`!!window.th40ReleaseWrite`);
  await evaluate(`bootstrap.Modal.getInstance(document.getElementById('matricula-create-modal')).hide()`);
  assert.equal(await evaluate(`document.querySelector('#matricula-create-modal').classList.contains('show')`),true);
  assert.equal(await evaluate(`window.th40Writes.length`),1);
  assert.equal(await evaluate(`window.th40Writes[0].body`),`{"aluno_id":${th40Fixtures.aluno.id},"plano_id":${th40Fixtures.plano.id}}`);
  await evaluate(`window.th40HoldWrite=false;window.th40ReleaseWrite();window.th40ReleaseWrite=null;`);
  await until(`!document.querySelector('.modal-backdrop') && !document.querySelector('#refresh-matriculas').disabled`);
  assert.match(await evaluate(`document.querySelector('#matriculas-feedback').textContent`),/Matrícula criada com sucesso/);
  assert.equal(await evaluate(`document.querySelectorAll('#matriculas-rows tr').length`),1);
  assert.match(await evaluate(`document.querySelector('#matriculas-rows').textContent`),/92\.233\.720\.368\.547\.758,07/);
  assert.equal(await evaluate(`document.querySelectorAll('#matriculas-rows img, #matriculas-rows script').length`),0);
  assert.equal(await evaluate(`window.th40Injected === undefined`),true);
  await evaluate(`(async () => {
    const api=await import('/js/api.js');
    await api.putJson('/api/planos/${th40Fixtures.plano.id}',{nome:'Plano atual alterado',descricao:null,valor_centavos:'1',duracao_dias:'30'});
    await api.putJson('/api/planos/${th40Fixtures.plano.id}/status',{ativo:false});
    await api.putJson('/api/usuarios/${th40Fixtures.account.id}/status',{ativo:false});
  })()`);
  await click('#refresh-matriculas');
  await until(`!document.querySelector('#refresh-matriculas').disabled`);
  assert.equal(await evaluate(`document.querySelector('#matriculas-rows').textContent.includes(${JSON.stringify(th40PlanName)})`),true);
  assert.equal(await evaluate(`document.querySelector('#matriculas-rows').textContent.includes('Plano atual alterado')`),false);
  assert.match(await evaluate(`document.querySelector('#matriculas-rows').textContent`),/UTC/);
  await evaluate(`window.th40FailUsers=true`);
  await click('#refresh-matriculas');
  await until(`!document.querySelector('#refresh-matriculas').disabled`);
  assert.equal(await evaluate(`document.querySelector('#matriculas-auxiliary-warning').hidden`),false);
  assert.match(await evaluate(`document.querySelector('#matriculas-rows').textContent`),/Aluno ID/);
  assert.equal(await evaluate(`document.querySelectorAll('#matriculas-rows tr').length`),1,'Auxiliary failure preserves history');
  await evaluate(`window.th40FailUsers=false`);
  await click('#refresh-matriculas');
  await until(`!document.querySelector('#refresh-matriculas').disabled`);
  assert.equal(await evaluate(`document.querySelector('#matriculas-auxiliary-warning').hidden`),true);
  assert.equal(await evaluate(`document.querySelector('#matriculas-rows').textContent.includes(${JSON.stringify(th40Name)})`),true);
  for (const width of [1440,1024,768,375]) {
    await viewport(width,1000);await delay(150);
    assert.equal(await evaluate(`document.documentElement.scrollWidth <= innerWidth`),true,`Matrículas overflow at ${width}`);
    assert.equal(await evaluate(`getComputedStyle(document.querySelector('#matriculas-rows td')).display`),width<576?'block':'table-cell');
    assert.equal(await evaluate(`document.querySelector('#matriculas-rows button').getBoundingClientRect().height >= 44`),true);
    await screenshot(`matriculas-${width}`);
  }
  await th40CancelTransition('cancel',false);
  await th40CancelTransition('cancel',true);
  await click(th40CancelAction);
  await until(`!document.querySelector('#matricula-cancel-submit').disabled && document.activeElement.id === 'matricula-cancel-submit'`);
  assert.equal(await evaluate(`document.querySelector('#matricula-cancel-modal').scrollWidth <= innerWidth`),true);
  await screenshot('matricula-cancel-375');
  await evaluate(`window.th40HoldWrite=true;document.querySelector('#matricula-cancel-submit').click();document.querySelector('#matricula-cancel-submit').dispatchEvent(new Event('click',{bubbles:true}));`);
  await until(`!!window.th40ReleaseWrite`);
  await evaluate(`bootstrap.Modal.getInstance(document.getElementById('matricula-cancel-modal')).hide()`);
  assert.equal(await evaluate(`document.querySelector('#matricula-cancel-modal').classList.contains('show')`),true);
  assert.deepEqual(await evaluate(`window.th40Writes.map(value=>({method:value.method,hasBody:value.hasBody,contentType:value.contentType}))`),
    [{method:'POST',hasBody:true,contentType:'application/json'},{method:'PUT',hasBody:false,contentType:null}]);
  await evaluate(`window.th40HoldWrite=false;window.th40ReleaseWrite();window.th40ReleaseWrite=null;`);
  await until(`!document.querySelector('.modal-backdrop') && !document.querySelector('#refresh-matriculas').disabled`);
  assert.match(await evaluate(`document.querySelector('#matriculas-feedback').textContent`),/Matrícula cancelada com sucesso/);
  assert.match(await evaluate(`document.querySelector('#matriculas-rows .status-badge').textContent`),/^CANCELADA$/);
  assert.equal(await evaluate(`document.querySelectorAll('#matriculas-rows button').length`),0);
  await evaluate(`window.fetch=window.th40OriginalFetch`);
  console.log('TH-40 Chrome passed: collection joins, exact numeric POST/bodyless PUT, historical snapshot/inactive parents, XSS, create/cancel, asynchronous cancellation and write lock, keyboard/focus, UTC, 1440/1024/768/375px and touch targets.');
  // TH-41 uses authenticated students and their real, isolated enrollment history.
  const th41PlanName = '<img src=x onerror="window.th41Injected=true"> Plano contratado TH41';
  const th41Fixture = await evaluate(`(async () => {
    const api=await import('/js/api.js');
    const profile=(await api.getJson('/api/perfis')).find(value=>value.nome==='Aluno'&&value.ativo===1);
    const students=[];
    for(const suffix of ['a','empty','peer']){
      const account=await api.postJson('/api/usuarios',{academia_id:'1',perfil_id:profile.id,
        nome:'Aluno TH41 '+suffix,email:'th41-'+suffix+'@example.test',senha:${JSON.stringify(password)}});
      const aluno=await api.postJson('/api/alunos',{usuario_id:account.id});students.push({account,aluno});
    }
    const plan=await api.postJson('/api/planos',{nome:${JSON.stringify(th41PlanName)},descricao:null,
      valor_centavos:'9007199254740993',duracao_dias:'1'});
    const contracts=[];
    for(let index=0;index<3;index++)contracts.push(await api.postJson('/api/matriculas',{aluno_id:students[0].aluno.id,plano_id:plan.id}));
    await api.putWithoutBody('/api/matriculas/'+contracts[2].id+'/cancelamento');
    await api.postJson('/api/matriculas',{aluno_id:students[2].aluno.id,plano_id:plan.id});
    await api.putJson('/api/planos/'+plan.id,{nome:'Catálogo atual TH41',descricao:null,valor_centavos:'0',duracao_dias:'30'});
    await api.putJson('/api/planos/'+plan.id+'/status',{ativo:false});
    return {students};
  })()`);
  assert.notEqual(th41Fixture.students[0].account.id,th41Fixture.students[0].aluno.id);
  const th41BeforeStudent = requests.length;
  await click('#logout-button');await loginReady();
  await fillLogin('1','th41-a@example.test');await click('#login-submit');
  await until(`location.hash==='#minhas-matriculas' && !document.querySelector('#refresh-minhas-matriculas')?.disabled && document.querySelectorAll('#minhas-matriculas-list > li').length===3`);
  assert.equal(await evaluate(`document.title`),'Minhas matrículas | TrainingHub');
  assert.equal(await evaluate(`document.activeElement.id`),'main-content');
  assert.equal(await evaluate(`document.querySelector('.admin-context').textContent`),'Área do aluno');
  assert.deepEqual(await evaluate(`[...document.querySelectorAll('[data-page]')].filter(value=>!value.hidden).map(value=>value.dataset.page)`),['minhas-matriculas']);
  assert.deepEqual(await evaluate(`[...document.querySelectorAll('#minhas-matriculas-list .status-badge')].map(value=>value.textContent)`),['ATIVA','ATIVA','CANCELADA']);
  assert.equal(await evaluate(`document.querySelector('#minhas-matriculas-list').textContent.includes(${JSON.stringify(th41PlanName)})`),true);
  assert.equal(await evaluate(`document.querySelector('#minhas-matriculas-list').textContent.includes('Catálogo atual TH41')`),false);
  assert.match(await evaluate(`document.querySelector('#minhas-matriculas-list').textContent`),/R\$ 90\.071\.992\.547\.409,93/);
  assert.match(await evaluate(`document.querySelector('#minhas-matriculas-list').textContent`),/Cancelamento/);
  assert.match(await evaluate(`document.querySelector('#minhas-matriculas-list').textContent`),/\d{2}:\d{2}:\d{2} UTC/);
  assert.equal(await evaluate(`document.querySelectorAll('#minhas-matriculas-list img, #minhas-matriculas-list script').length`),0);
  assert.equal(await evaluate(`window.th41Injected===undefined`),true);
  assert.equal(await evaluate(`document.querySelectorAll('#minhas-matriculas button').length`),2,'Only refresh and retry controls');
  const th41Own = await evaluate(`import('/js/api.js').then(api=>api.getJson('/api/me/matriculas'))`);
  assert.equal(th41Own.length,3);assert(th41Own.every(value=>value.aluno_id===th41Fixture.students[0].aluno.id));
  for(const width of [1440,1024,768,375]){
    await viewport(width,1000);await delay(150);
    assert.equal(await evaluate(`document.documentElement.scrollWidth<=innerWidth`),true,`Student overflow at ${width}`);
    assert.equal(await evaluate(`[...document.querySelectorAll('.minha-matricula-card')].every(value=>value.getBoundingClientRect().width<=innerWidth&&value.scrollWidth<=value.clientWidth)`),true);
    assert.equal(await evaluate(`document.querySelector('#refresh-minhas-matriculas').getBoundingClientRect().height>=44`),true);
    await screenshot(`minhas-matriculas-${width}`);
  }
  const th41BeforeKeyboard=requests.filter(url=>url===base+'/api/me/matriculas').length;
  await evaluate(`document.getElementById('refresh-minhas-matriculas').focus()`);
  await call('Input.dispatchKeyEvent',{type:'keyDown',key:'Enter',code:'Enter',text:'\r',unmodifiedText:'\r',windowsVirtualKeyCode:13,nativeVirtualKeyCode:13});
  await call('Input.dispatchKeyEvent',{type:'keyUp',key:'Enter',code:'Enter',windowsVirtualKeyCode:13});
  for(let attempt=0;attempt<100&&requests.filter(url=>url===base+'/api/me/matriculas').length===th41BeforeKeyboard;attempt++)await delay(25);
  await until(`!document.querySelector('#refresh-minhas-matriculas').disabled`);
  assert.equal(requests.filter(url=>url===base+'/api/me/matriculas').length,th41BeforeKeyboard+1);
  await evaluate(`location.hash='#matriculas'`);
  await until(`location.hash==='#minhas-matriculas' && !document.querySelector('#minhas-matriculas').hidden`);
  await evaluate(`(() => {
    const original=window.fetch;
    window.th41OriginalFetch=original;window.th41HoldRead=true;
    window.fetch=async function(input,options){const result=await original.apply(this,arguments);
      if(String(input)==='/api/me/matriculas'&&window.th41HoldRead){window.th41HoldRead=false;
        await new Promise(resolve=>{window.th41ReleaseRead=resolve;});}return result;};
  })()`);
  await click('#refresh-minhas-matriculas');
  await until(`document.querySelector('#minhas-matriculas-panel').getAttribute('aria-busy')==='true' && !!window.th41ReleaseRead`);
  await click('#logout-button');await loginReady();
  await fillLogin('1','th41-empty@example.test');await click('#login-submit');
  await until(`location.hash==='#minhas-matriculas' && !document.querySelector('#refresh-minhas-matriculas')?.disabled`);
  assert.equal(await evaluate(`window.th41ReleaseRead===undefined`),true,'Logout discarded the previous page and its pending read');
  assert.match(await evaluate(`document.querySelector('#minhas-matriculas-state').textContent`),/Você ainda não possui matrículas/);
  assert.equal(await evaluate(`document.querySelector('#minhas-matriculas-list').children.length`),0);
  assert.equal(await evaluate(`document.querySelector('#minhas-matriculas-error').hidden`),true);
  await screenshot('minhas-matriculas-empty-375');
  await click('#logout-button');await loginReady();
  await fillLogin('1','th41-a@example.test');await click('#login-submit');
  await until(`document.querySelectorAll('#minhas-matriculas-list > li').length===3 && !document.querySelector('#refresh-minhas-matriculas').disabled`);
  const th41StudentRequests=requests.slice(th41BeforeStudent).filter(url=>url.startsWith(base+'/api/')).map(url=>url.slice(base.length));
  assert(th41StudentRequests.every(url=>['/api/auth/login','/api/auth/logout','/api/auth/me','/api/me/matriculas'].includes(url)),JSON.stringify(th41StudentRequests));
  await click('#logout-button');await loginReady();
  await fillLogin();await click('#login-submit');await dashboardReady();
  assert.equal(await evaluate(`document.querySelector('[data-page="minhas-matriculas"]').hidden`),true);
  assert.equal(await evaluate(`document.querySelector('[data-page="matriculas"]').hidden`),false);
  console.log('TH-41 Chrome passed: real ALUNO login/role navigation, only self GETs, own-only multiple ATIVA/history, snapshot/int64/UTC, safe DOM, keyboard refresh, logout during pending read/relogin isolation, empty, admin return and 1440/1024/768/375px cards.');
  assert.equal(requests.some((url) => /^https?:/.test(url) && !url.startsWith(base + '/')), false, 'External request');
  assert.deepEqual(errors, [], 'Browser runtime exceptions');
  assert.deepEqual(interceptionErrors, [], 'Interception failures');
  console.log('TH-21 Chrome passed: real list, NULL/inactive, loading, empty, HTTP/network/contract errors, retry, XSS, logo fallback, navigation, focus, offcanvas/Escape, 1440/1024/768/375px, no external requests.');
  console.log(`Screenshots: ${screenshotDirectory}`);
} catch (error) {
  console.error(browserLog.slice(-5000));
  throw error;
} finally {
  socket?.close();
  browser.kill();
  await new Promise((resolve) => { if (browser.exitCode !== null) resolve(); else browser.once('exit', resolve); });
  await delay(500);
}
