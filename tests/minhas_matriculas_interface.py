"""TH-41: actual self-service modules and application navigation with a delivered-DOM double.

Real API isolation is covered by minhas_matriculas_integration.py; Chrome/CDP by interface_web.py --browser.
"""

import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys

sys.dont_write_bytecode = True
from planos_interface import Markup
from matriculas_interface import MODAL_FIXTURE

ROOT = Path(__file__).resolve().parents[1]

JS = r'''
import nativeAssert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
let checks=0;
const assert=new Proxy(nativeAssert,{
  apply(target,self,args){checks++;return Reflect.apply(target,self,args);},
  get(target,key){const value=target[key];return typeof value==='function'?(...args)=>{checks++;return value(...args);}:value;},
});
const markup=__MARKUP__;
const dataURL=source=>'data:text/javascript;base64,'+Buffer.from(source).toString('base64');
const apiURL=dataURL(await readFile('public/js/api.js','utf8'));
const api=await import(apiURL);
const planosURL=dataURL((await readFile('public/js/planos.js','utf8')).replace("'./api.js'",JSON.stringify(apiURL)));
const matriculasURL=dataURL((await readFile('public/js/matriculas.js','utf8')).replace("'./api.js'",JSON.stringify(apiURL))
  .replace("'./planos.js'",JSON.stringify(planosURL)));
const source=(await readFile('public/js/minhas-matriculas.js','utf8')).replace("'./api.js'",JSON.stringify(apiURL))
  .replace("'./planos.js'",JSON.stringify(planosURL)).replace("'./matriculas.js'",JSON.stringify(matriculasURL));
let sequence=0;
const moduleURL=()=>dataURL(source+'\n// '+sequence++);
const actor={userId:'103',academiaId:'9007199254740993',perfilId:'9223372036854775807',role:'ALUNO'};
const enrollment=(overrides={})=>({id:'301',academia_id:actor.academiaId,aluno_id:'503',plano_id:'601',
  nome_plano_contratado:'Plano contratado histórico',valor_contratado_centavos:'9990',duracao_contratada_dias:'30',
  data_inicio:'2000-01-01 12:00:09',data_fim:'2000-01-31 12:00:09',criado_em:'2000-01-01 12:00:09',
  cancelado_em:null,situacao:'ATIVA',...overrides});
const response=(value,status=200)=>new Response(typeof value==='string'?value:JSON.stringify(value),{status});
const wire=values=>'['+values.map(value=>api.serializeBody(value)).join(',')+']';
''' + MODAL_FIXTURE + r'''
let e,module,calls,values,mode;
async function tick(){for(let index=0;index<8;index++)await new Promise(resolve=>setImmediate(resolve));}
function selfFetch(url,options){
  calls.push({url,...options});
  assert.equal(url,'/api/me/matriculas');assert.equal(options.method,'GET');
  assert.equal(Object.hasOwn(options,'body'),false);assert.equal(Object.hasOwn(options.headers,'Content-Type'),false);
  assert.equal(options.credentials,'same-origin');assert.equal(options.cache,'no-store');
  assert(options.signal instanceof AbortSignal);
  if(mode==='network')throw new TypeError('private SQL');
  if(mode==='timeout')throw new DOMException('private timeout','TimeoutError');
  if(mode==='abort')throw new DOMException('private abort','AbortError');
  if(mode==='invalid')return response('{bad');
  if(typeof mode==='number')return response('private SQL',mode);
  return response(wire(values));
}
async function setup(initial=[enrollment()],visit=true,identity=actor){
  e=fixture();calls=[];values=initial;mode=null;
  globalThis.fetch=async(url,options)=>selfFetch(url,options);
  module=await import(moduleURL());module.initMinhasMatriculas(identity);
  if(visit)await module.visitMinhasMatriculas();
}
function cards(){return e('minhas-matriculas-list').children;}

// The response describes observations from the server; dates deliberately precede the local clock.
await setup();
assert.equal(calls.length,1);assert.equal(cards().length,1);assert.equal(cards()[0].tagName,'li');
assert.equal(cards()[0].children[0].tagName,'article');
assert.equal(cards()[0].children[0].getAttribute('aria-labelledby'),'minha-matricula-title-301');
assert.equal(cards()[0].querySelectorAll('h2').length,1);assert.equal(cards()[0].querySelectorAll('dl').length,1);
assert.equal(cards()[0].querySelectorAll('dt').length,5);assert.equal(cards()[0].querySelectorAll('dd').length,5);
assert.match(e('minhas-matriculas-list').textContent,/Plano contratado histórico/);
assert.match(e('minhas-matriculas-list').textContent,/R\$ 99,90/);
assert.match(e('minhas-matriculas-list').textContent,/30 dias/);
assert.match(e('minhas-matriculas-list').textContent,/01\/01\/2000 12:00:09 UTC/);
assert.match(e('minhas-matriculas-list').textContent,/ATIVA/);
assert.equal(cards()[0].querySelectorAll('button, input, select, form').length,0);
assert.equal(e('minhas-matriculas-panel').getAttribute('aria-busy'),'false');
assert.equal(e('minhas-matriculas-feedback').getAttribute('aria-live'),'polite');
assert.equal(e('minhas-matriculas-list').tagName,'ul');

await setup([]);assert.equal(cards().length,0);assert.equal(e('minhas-matriculas-state').hidden,false);
assert.match(e('minhas-matriculas-state').textContent,/Você ainda não possui matrículas/);
assert.equal(e('minhas-matriculas-error').hidden,true);assert.equal(e('minhas-matriculas-list').hidden,true);
await setup([enrollment(),enrollment({id:'302',situacao:'ATIVA'}),enrollment({id:'303',situacao:'INATIVA'}),
  enrollment({id:'304',situacao:'CANCELADA',cancelado_em:'2000-01-02 12:00:09'})]);
assert.equal(cards().length,4);assert.equal(cards().filter(card=>card.textContent.includes('ATIVA')&&!card.textContent.includes('INATIVA')).length,2);
assert.equal(cards()[3].querySelectorAll('dt').length,6);assert.match(cards()[3].textContent,/Cancelamento02\/01\/2000 12:00:09 UTC/);
assert.deepEqual(cards().map(card=>card.children[0].getAttribute('aria-labelledby')),
  ['minha-matricula-title-301','minha-matricula-title-302','minha-matricula-title-303','minha-matricula-title-304']);

for(const role of ['ADMIN','GESTOR','INSTRUTOR','UNKNOWN',undefined]){
  await setup([],true,{...actor,role});assert.equal(calls.length,0);assert.equal(e('refresh-minhas-matriculas').disabled,true);
}
for(const id of ['9007199254740991','9007199254740992','9007199254740993','9223372036854775806','9223372036854775807']){
  await setup([enrollment({id,aluno_id:id,plano_id:id,valor_contratado_centavos:id,duracao_contratada_dias:id})]);
  assert.equal(cards().length,1);assert.equal(cards()[0].children[0].getAttribute('aria-labelledby'),`minha-matricula-title-${id}`);
  assert(cards()[0].textContent.includes(id+' dias'));
  assert.equal(api.parseJson(`{"id":${id},"academia_id":${id},"aluno_id":${id},"plano_id":${id},"valor_contratado_centavos":${id},"duracao_contratada_dias":${id}}`).valor_contratado_centavos,id);
}
for(const cents of ['0','9007199254740993','9223372036854775807'])for(const days of ['1','9223372036854775807']){
  await setup([enrollment({valor_contratado_centavos:cents,duracao_contratada_dias:days})]);
  assert.match(cards()[0].textContent,cents==='0'?/R\$ 0,00/:cents==='9007199254740993'?/R\$ 90\.071\.992\.547\.409,93/:/R\$ 92\.233\.720\.368\.547\.758,07/);
  assert(cards()[0].textContent.includes(days==='1'?'1 dia':'9223372036854775807 dias'));
}

// Loading and refresh remove the old observation until the authoritative read finishes.
await setup();let releaseLoading;
globalThis.fetch=(url,options)=>{selfFetch(url,options);return new Promise(resolve=>{releaseLoading=()=>resolve(response('[]'));});};
const loading=module.loadMinhasMatriculas();
assert.equal(cards().length,0);assert.equal(e('minhas-matriculas-list').hidden,true);
assert.equal(e('minhas-matriculas-panel').getAttribute('aria-busy'),'true');
assert.equal(e('refresh-minhas-matriculas').disabled,true);assert.equal(e('retry-minhas-matriculas').disabled,true);
assert.match(e('minhas-matriculas-state').textContent,/Carregando suas matrículas/);
releaseLoading();await loading;assert.equal(e('refresh-minhas-matriculas').disabled,false);
await module.visitMinhasMatriculas();assert.equal(calls.length,2,'A ready visit does not issue another GET');

for(const failure of [400,401,403,404,409,500,502,'network','timeout','abort','invalid']){
  await setup();mode=failure;await e('refresh-minhas-matriculas').fire('click');
  assert.equal(cards().length,0);assert.equal(e('minhas-matriculas-list').hidden,true);
  assert(!e('minhas-matriculas-feedback').textContent.includes('atualizado'));
  assert(!root.textContent.includes('private SQL'));assert(!root.textContent.includes('private timeout'));
  if(failure===401){
    assert.deepEqual(location.destinations,['/login.html']);assert.equal(e('authenticated-app').hidden,true);
    assert.equal(e('refresh-minhas-matriculas').disabled,true);
  }else{
    assert.equal(e('minhas-matriculas-error').hidden,false);assert.equal(e('minhas-matriculas-state').hidden,true);
    if(failure===404)assert.match(e('minhas-matriculas-error-title').textContent,/Cadastro de aluno indisponível/);
    if(failure===403)assert.match(e('minhas-matriculas-error-title').textContent,/Área indisponível/);
    const before=calls.length;mode=null;values=[];await e('retry-minhas-matriculas').fire('click');
    assert.equal(calls.length,before+1);assert.equal(e('minhas-matriculas-error').hidden,true);
    assert.match(e('minhas-matriculas-state').textContent,/Você ainda não possui matrículas/);
  }
}
for(const invalid of [null,{},[enrollment(),enrollment()],
  [enrollment({id:'302'}),enrollment({id:'301'})],[enrollment(),enrollment({id:'302',aluno_id:'504'})],
  [enrollment({academia_id:'2'})],[enrollment({situacao:'PENDENTE'})],
  [enrollment({situacao:'CANCELADA'})],[enrollment({cancelado_em:'2000-01-02 12:00:09'})],
  [enrollment({data_inicio:'2000-02-30 12:00:09'})],[enrollment({data_fim:'1999-01-01 12:00:09'})],
  [enrollment({extra:'unexpected'})]]){
  await setup([],false);
  globalThis.fetch=async()=>response(Array.isArray(invalid)?wire(invalid):invalid===null?'null':JSON.stringify(invalid));
  await module.loadMinhasMatriculas();assert.equal(cards().length,0);
  assert.equal(e('minhas-matriculas-error').hidden,false);assert.equal(e('minhas-matriculas-state').hidden,true);
  assert.match(e('minhas-matriculas-error-message').textContent,/Resposta incompatível/);
}

// Only the newest read owns its result, busy state and session-error handling.
for(const staleOutcome of ['success','401','network']){
  await setup([],false);let releaseOld,releaseNew;
  let reads=0;
  globalThis.fetch=(url,options)=>{selfFetch(url,options);return new Promise((resolve,reject)=>{
    const finish=()=>staleOutcome==='network'?reject(new TypeError('old network'))
      :resolve(staleOutcome==='401'?response('{}',401):response(wire([enrollment({nome_plano_contratado:'stale'})])));
    if(reads++===0)releaseOld=finish;else releaseNew=()=>resolve(response(wire([enrollment({nome_plano_contratado:'newest'})])));
  });};
  const old=module.loadMinhasMatriculas(),current=module.loadMinhasMatriculas();
  releaseNew();await current;assert.match(e('minhas-matriculas-list').textContent,/newest/);
  releaseOld();await old;assert.match(e('minhas-matriculas-list').textContent,/newest/);
  assert.equal(e('minhas-matriculas-panel').getAttribute('aria-busy'),'false');
  assert.equal(e('minhas-matriculas-error').hidden,true);assert.deepEqual(location.destinations,[]);
}
await setup([],false);let releaseLeave;
globalThis.fetch=()=>new Promise(resolve=>{releaseLeave=()=>resolve(response(wire([enrollment({nome_plano_contratado:'left page'})])));});
const leaving=module.loadMinhasMatriculas();module.leaveMinhasMatriculas();releaseLeave();await leaving;
assert.equal(cards().length,0);assert.equal(e('minhas-matriculas-panel').getAttribute('aria-busy'),'false');
await setup([],false);let releaseSession;
globalThis.fetch=()=>new Promise(resolve=>{releaseSession=()=>resolve(response(wire([enrollment({nome_plano_contratado:'old session'})])));});
const oldSession=module.loadMinhasMatriculas();module.resetMinhasMatriculas();
const nextActor={...actor,userId:'777',academiaId:'2'};module.initMinhasMatriculas(nextActor);
globalThis.fetch=async()=>response(wire([enrollment({academia_id:'2',aluno_id:'888',nome_plano_contratado:'new session'})]));
await module.loadMinhasMatriculas();releaseSession();await oldSession;
assert.match(e('minhas-matriculas-list').textContent,/new session/);assert(!e('minhas-matriculas-list').textContent.includes('old session'));
module.resetMinhasMatriculas();assert.equal(cards().length,0);assert.equal(e('refresh-minhas-matriculas').disabled,true);

const attack='<img src=x onerror="globalThis.th41Injected=true"><script>globalThis.th41Injected=true</script><svg/onload=alert(1)>';
await setup([enrollment({nome_plano_contratado:attack})]);assert(cards()[0].textContent.includes(attack));
assert.equal(cards()[0].querySelectorAll('img, script, svg').length,0);assert.equal(globalThis.th41Injected,undefined);

// Application tests use the actual self module and actual API parser, with only unrelated modules stubbed.
function nodes(){const result=[];function walk(node){if(typeof node==='string')return;result.push(node);node.children.forEach(walk);}walk(root);return result;}
function enhanceAppFixture(){
  const all=nodes();
  const hasClass=(node,name)=>(node.attributes.class||'').split(/\s+/).includes(name);
  const inSidebar=node=>{for(let parent=node.parent;parent;parent=parent.parent)if(parent.id==='sidebar')return true;return false;};
  document.querySelectorAll=selector=>{
    if(selector==='[data-page]')return all.filter(node=>node.dataset.page);
    if(selector==='.sidebar a[href^="#"]')return all.filter(node=>node.tagName==='a'&&inSidebar(node)&&(node.attributes.href||'').startsWith('#'));
    if(selector==='.admin-context')return all.filter(node=>hasClass(node,'admin-context'));
    if(selector==='.nav-label')return all.filter(node=>hasClass(node,'nav-label'));
    if(selector==='.nav-item.unavailable')return all.filter(node=>hasClass(node,'nav-item')&&hasClass(node,'unavailable'));
    if(selector==='.modules-label, .nav-item.unavailable')return all.filter(node=>hasClass(node,'modules-label')||hasClass(node,'nav-item')&&hasClass(node,'unavailable'));
    return [];
  };
  document.querySelector=selector=>document.querySelectorAll(selector)[0]||null;
  for(const node of all){node.hash=(node.attributes.href||'').startsWith('#')?node.attributes.href:'';}
  const windowEvents=new Map();
  window.addEventListener=(name,callback)=>{const entries=windowEvents.get(name)||[];entries.push(callback);windowEvents.set(name,entries);};
  location.replace=path=>{location.destinations.push(path);if(path.startsWith('#'))location.hash=path;};
  globalThis.history={calls:[],replaceState(state,title,url){this.calls.push(url);if(String(url).includes('#'))location.hash=String(url).slice(String(url).indexOf('#'));}};
  return windowEvents;
}
function stubModule(exports){return dataURL(exports.map(name=>`export function ${name}(value){globalThis.appEvents.push([${JSON.stringify(name)},value?.role]);}`).join('\n'));}
async function setupApp(role,hash='',holdSelf=false){
  e=fixture();const events=enhanceAppFixture();location.hash=hash;
  globalThis.appEvents=[];const order=[];let releaseAuth,releaseSelf;
  globalThis.fetch=async(url,options)=>{
    order.push(url);
    if(url==='/api/auth/me')return new Promise(resolve=>{releaseAuth=()=>resolve(response(role===401||role===403?'{}':api.serializeBody({
      userId:actor.userId,academiaId:actor.academiaId,perfilId:role==='ALUNO'?'1':'9223372036854775806',
      ...(typeof role==='string'?{role}:{})}),typeof role==='number'?role:200));});
    if(url==='/api/me/matriculas'){
      assert.equal(options.method,'GET');assert.equal(Object.hasOwn(options,'body'),false);
      if(holdSelf)return new Promise(resolve=>{releaseSelf=()=>resolve(response(wire([enrollment()])));});
      return response(wire([enrollment()]));
    }
    if(url==='/api/auth/logout')return response({message:'Sessao encerrada.'});
    if(url==='/api/health')return response({status:'ok',application:'TrainingHub'});
    if(url==='/api/health/database')return response({status:'ok',database:'connected'});
    throw new Error('Unexpected app request: '+url);
  };
  const selfURL=moduleURL();
  const wrappedSelf=dataURL(`import * as target from ${JSON.stringify(selfURL)};\n`+
    ['initMinhasMatriculas','visitMinhasMatriculas','leaveMinhasMatriculas','resetMinhasMatriculas'].map(name=>
      `export function ${name}(value){globalThis.appEvents.push([${JSON.stringify(name)},value?.role]);return target.${name}(value);}`).join('\n'));
  let app=(await readFile('public/js/app.js','utf8')).replace("'./api.js'",JSON.stringify(apiURL))
    .replace("'./academias.js'",JSON.stringify(stubModule(['loadAcademias'])))
    .replace("'./alunos.js'",JSON.stringify(stubModule(['initAlunos','visitAlunos'])))
    .replace("'./instrutores.js'",JSON.stringify(stubModule(['initInstrutores','visitInstrutores'])))
    .replace("'./planos.js'",JSON.stringify(stubModule(['initPlanos','visitPlanos','leavePlanos'])))
    .replace("'./matriculas.js'",JSON.stringify(stubModule(['initMatriculas','visitMatriculas','leaveMatriculas','resetMatriculas'])))
    .replace("'./exercicios.js'",JSON.stringify(stubModule(['initExercicios','visitExercicios','leaveExercicios'])))
    .replace("'./meu-treino.js'",JSON.stringify(stubModule(['initMeuTreino','visitMeuTreino','leaveMeuTreino','resetMeuTreino'])))
    .replace("'./treinos.js'",JSON.stringify(stubModule(['initTreinos','visitTreinos','leaveTreinos'])))
    .replace("'./recomendacoes.js'",JSON.stringify(stubModule(['initRecomendacoes','visitRecomendacoes','leaveRecomendacoes'])))
    .replace("'./minhas-matriculas.js'",JSON.stringify(wrappedSelf));
  await import(dataURL(app+'\n// app '+sequence++));
  assert.deepEqual(order,['/api/auth/me'],'No resource reads before authentication');
  releaseAuth();await tick();
  return {events,order,releaseSelf:()=>releaseSelf?.()};
}

for(const hash of ['', '#dashboard','#alunos','#planos','#matriculas','#minhas-matriculas']){
  const app=await setupApp('ALUNO',hash);
  assert.deepEqual(app.order,['/api/auth/me','/api/me/matriculas']);
  assert.equal(location.hash,'#minhas-matriculas');assert.equal(document.title,'Minhas matrículas | TrainingHub');
  assert.equal(e('authenticated-app').hidden,false);assert.equal(e('minhas-matriculas').hidden,false);
  for(const page of ['dashboard','academias','alunos','instrutores','planos','matriculas']){
    assert.equal(e(page).hidden,true);assert.equal(document.querySelectorAll('[data-page]').find(link=>link.dataset.page===page).hidden,true);
  }
  const selfLink=document.querySelectorAll('[data-page]').find(link=>link.dataset.page==='minhas-matriculas');
  assert.equal(selfLink.hidden,false);assert.equal(selfLink.getAttribute('aria-current'),'page');
  assert.equal(document.activeElement.id,'main-content');
  assert.equal(document.querySelector('.admin-context').textContent,'Área do aluno');
  for(const item of document.querySelectorAll('.modules-label, .nav-item.unavailable'))assert.equal(item.hidden,true);
  assert.equal(appEvents.some(([name])=>['initAlunos','initInstrutores','initPlanos','initMatriculas','loadAcademias'].includes(name)),false);
  assert.equal(cards().length,1);
  const before=app.order.length;
  location.hash='#alunos';for(const callback of app.events.get('hashchange')||[])await callback();await tick();
  assert.equal(location.hash,'#minhas-matriculas');assert.equal(e('alunos').hidden,true);
  assert.equal(app.order.slice(before).some(path=>path.startsWith('/api/alunos')||path.startsWith('/api/planos')||path.startsWith('/api/usuarios')),false);
}
// TH-66: o menu segue a matriz de autorização; INSTRUTOR não tem Alunos e volta ao Dashboard.
{
  const app=await setupApp('INSTRUTOR','#alunos');
  assert.equal(e('authenticated-app').hidden,false);assert.equal(e('alunos').hidden,true);assert.equal(e('dashboard').hidden,false);
  assert.equal(location.hash,'#dashboard');
  assert.equal(app.order.includes('/api/me/matriculas'),false);
  assert.equal(appEvents.some(([name])=>name==='visitAlunos'),false);
  for(const page of ['academias','alunos','instrutores','planos','matriculas','minhas-matriculas','meu-treino'])
    assert.equal(document.querySelectorAll('[data-page]').find(link=>link.dataset.page===page).hidden,true);
  for(const page of ['dashboard','exercicios','treinos','recomendacoes'])
    assert.equal(document.querySelectorAll('[data-page]').find(link=>link.dataset.page===page).hidden,false);
  assert.equal(document.querySelector('.admin-context').textContent,'Painel administrativo');
  for(const item of document.querySelectorAll('.modules-label, .nav-item.unavailable'))assert.equal(item.hidden,item.getAttribute('aria-disabled')==='true');
}
for(const role of ['ADMIN','GESTOR']){
  const app=await setupApp(role,'#alunos');
  assert.equal(e('authenticated-app').hidden,false);assert.equal(e('alunos').hidden,false);
  assert.equal(app.order.includes('/api/me/matriculas'),false);
  assert(appEvents.some(([name])=>name==='initAlunos'));assert(appEvents.some(([name])=>name==='visitAlunos'));
  assert.equal(document.querySelectorAll('[data-page]').find(link=>link.dataset.page==='alunos').hidden,false);
  assert.equal(document.querySelectorAll('[data-page]').find(link=>link.dataset.page==='minhas-matriculas').hidden,true);
  assert.equal(document.querySelector('.admin-context').textContent,'Painel administrativo');
  for(const item of document.querySelectorAll('.modules-label, .nav-item.unavailable'))assert.equal(item.hidden,false);
}
for(const role of [401,403,'UNKNOWN',undefined]){
  const app=await setupApp(role,'#minhas-matriculas');assert.equal(e('authenticated-app').hidden,true);
  assert.equal(app.order.length,1);assert.equal(cards().length,0);
  if(role===401)assert.deepEqual(location.destinations,['/login.html']);
}
const drawerApp=await setupApp('ALUNO','#minhas-matriculas');
let hiddenDrawer=0;
const sidebar=e('sidebar');sidebar.classList.contains=name=>name==='show';
window.bootstrap.Offcanvas.getInstance=()=>({hide(){hiddenDrawer++;}});
e('brand-logo').focus();
for(const callback of drawerApp.events.get('hashchange')||[])await callback();
assert.equal(hiddenDrawer,1);assert.equal(document.activeElement.id,'brand-logo');
await sidebar.fire('hidden.bs.offcanvas');assert.equal(document.activeElement.id,'main-content');
assert.deepEqual(drawerApp.order,['/api/auth/me','/api/me/matriculas']);
const logoutApp=await setupApp('ALUNO','#minhas-matriculas',true);
const resetsBefore=appEvents.filter(([name])=>name==='resetMinhasMatriculas').length;
await e('logout-button').fire('click');await tick();logoutApp.releaseSelf();await tick();
assert(appEvents.filter(([name])=>name==='resetMinhasMatriculas').length>resetsBefore);
assert.equal(cards().length,0);assert.equal(e('authenticated-app').hidden,true);
assert.deepEqual(location.destinations,['/login.html']);
assert.equal(logoutApp.order.filter(path=>path==='/api/auth/logout').length,1);
console.log(JSON.stringify({checks}));
'''


def check_javascript():
    node = shutil.which('node') or 'C:/Program Files/nodejs/node.exe'
    markup = Markup()
    markup.feed((ROOT / 'public/index.html').read_text(encoding='utf-8'))
    script = JS.replace('__MARKUP__', json.dumps(markup.root, ensure_ascii=True))
    result = subprocess.run([node, '--input-type=module', '-'], input=script, text=True,
                            encoding='utf-8', cwd=ROOT, capture_output=True)
    if result.returncode:
        diagnostic = '\n'.join(line if 'data:text/javascript' not in line else '<data URL module>'
                               for line in result.stderr.splitlines())
        raise RuntimeError(diagnostic[:3500] + diagnostic[-1500:])
    report = json.loads(result.stdout)
    print(f"TH-41 JavaScript/DOM: {report['checks']} assertions passed; own-only GET, role navigation, history/cards, exact int64/UTC, error/empty, stale reads/reset, XSS and accessibility structure.", flush=True)


def run():
    development = ROOT / 'data/traininghub.db'
    existed = development.exists()
    if existed:
        before = hashlib.sha256(development.read_bytes()).digest()
    try:
        check_javascript()
    finally:
        if existed:
            assert development.exists(), 'Development database removed'
            assert hashlib.sha256(development.read_bytes()).digest() == before, 'Development database changed'
        else:
            assert not development.exists(), 'Development database created'
    print('TH-41 frontend development database unchanged.' if existed
          else 'TH-41 frontend development database remained absent.')


if __name__ == '__main__':
    run()
