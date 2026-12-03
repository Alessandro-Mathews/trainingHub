"""TH-40: delivered JavaScript/DOM and real HTTP using disposable SQLite only.

Real browser layout, keyboard and Bootstrap proof belongs to interface_web.py --browser.
"""

from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import shutil
import socket
import sqlite3
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request

sys.dont_write_bytecode = True
from auth_fixture import insert_admin, login_client
from planos_interface import Markup, JS as PLANOS_JS

ROOT = Path(__file__).resolve().parents[1]

# Reuse TH-39's delivered-markup DOM and deferred Bootstrap transition double.
# Both suites deliberately keep hide and hidden separate when testing cancellation.
MODAL_FIXTURE = PLANOS_JS[PLANOS_JS.index('class Element {'):PLANOS_JS.index("const academy=")]

JS = r'''
import nativeAssert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
let checks=0;
const assert=new Proxy(nativeAssert,{
  apply(target,self,args){checks++;return Reflect.apply(target,self,args);},
  get(target,key){const value=target[key];return typeof value==='function'?(...args)=>{checks++;return value(...args);}:value;},
});
const markup=__MARKUP__;
const apiSource=await readFile('public/js/api.js','utf8');
const apiURL='data:text/javascript;base64,'+Buffer.from(apiSource).toString('base64');
const api=await import(apiURL);
const planosSource=(await readFile('public/js/planos.js','utf8')).replace("'./api.js'",JSON.stringify(apiURL));
const planosURL='data:text/javascript;base64,'+Buffer.from(planosSource).toString('base64');
const source=(await readFile('public/js/matriculas.js','utf8')).replace("'./api.js'",JSON.stringify(apiURL))
  .replace("'./planos.js'",JSON.stringify(planosURL));
let sequence=0;
const moduleURL=()=> 'data:text/javascript;base64,'+Buffer.from(source+'\n// '+sequence++).toString('base64');
const ids=['9007199254740991','9007199254740992','9007199254740993','9223372036854775806','9223372036854775807'];
const bodies=[];
for(const id of ids){
  for(const key of ['id','academia_id','aluno_id','plano_id','usuario_id','perfil_id','valor_contratado_centavos','duracao_contratada_dias']){
    assert.equal(api.parseJson(`{"${key}":${id}}`)[key],id);
    assert.equal(api.serializeBody({[key]:id}),`{"${key}":${id}}`);
  }
  assert.equal(api.serializeBody({aluno_id:id,plano_id:id}),`{"aluno_id":${id},"plano_id":${id}}`);
}
for(const field of ['plano_id','valor_contratado_centavos','duracao_contratada_dias']){
  for(const token of ['-1','1.0','1e2','"1"','null','true','01','9223372036854775808'])
    assert.throws(()=>api.parseJson(`{"${field}":${token}}`),SyntaxError);
  for(const value of [1,1n,'01','-1','1.5','1e2','1,"injected":true','9223372036854775808'])
    assert.throws(()=>api.serializeBody({[field]:value}),error=>error.status===400);
}
assert.equal(api.parseJson('{"valor_contratado_centavos":0}').valor_contratado_centavos,'0');
assert.throws(()=>api.parseJson('{"duracao_contratada_dias":0}'),SyntaxError);
assert.deepEqual(api.parseJson('{"amount":1.5,"flag":true,"nothing":null,"text":"plano_id"}'),
  {amount:1.5,flag:true,nothing:null,text:'plano_id'});
let transport;
globalThis.fetch=async(path,options)=>{transport={path,...options};return new Response('{}');};
await api.putWithoutBody('/api/matriculas/1/cancelamento');
assert.equal(transport.method,'PUT');assert.equal(Object.hasOwn(transport,'body'),false);
assert.equal(Object.hasOwn(transport.headers,'Content-Type'),false);
assert.equal(transport.credentials,'same-origin');assert.equal(transport.cache,'no-store');
assert(transport.signal instanceof AbortSignal);
''' + MODAL_FIXTURE + r'''
const academy='9007199254740993';
const actor={userId:'100',academiaId:academy,perfilId:'90'};
const profile={id:'47',nome:'Aluno',ativo:1};
const account=(overrides={})=>({id:'201',academia_id:academy,perfil_id:profile.id,nome:'Aluno real',email:'aluno@example.test',ativo:true,...overrides});
const aluno=(overrides={})=>({id:'501',usuario_id:'201',criado_em:'2026-11-28 12:00:00',...overrides});
const plan=(overrides={})=>({id:'601',academia_id:academy,nome:'Plano atual',descricao:null,valor_centavos:'9990',duracao_dias:'30',ativo:true,criado_em:'2026-11-28 12:00:00',...overrides});
const enrollment=(overrides={})=>({id:'301',academia_id:academy,aluno_id:'501',plano_id:'601',nome_plano_contratado:'Plano histórico',
  valor_contratado_centavos:'100',duracao_contratada_dias:'30',data_inicio:'2026-11-28 12:00:00',data_fim:'2026-12-28 12:00:00',
  criado_em:'2026-11-28 12:00:00',cancelado_em:null,situacao:'ATIVA',...overrides});
const response=(value,status=200)=>new Response(typeof value==='string'?value:JSON.stringify(value),{status});
const wire=(value)=>Array.isArray(value)?'['+value.map(wire).join(',')+']':api.serializeBody(value);
let e,module,calls,records,accounts,alunoRecords,profiles,plans,getModes,writeMode,releaseWrite;
const writes=()=>calls.filter(call=>call.method!=='GET');
const cancelButtons=()=>e('matriculas-rows').querySelectorAll('button').filter(button=>button.getAttribute('aria-label'));
async function tick(){for(let index=0;index<8;index++)await new Promise(resolve=>setImmediate(resolve));}
async function setup(values=[enrollment()],visit=true){
  e=fixture();location.hash='#matriculas';calls=[];getModes=new Map();writeMode=null;
  globalThis.deferModalShown=false;globalThis.deferModalHidden=false;
  accounts=[account()];alunoRecords=[aluno()];profiles=[{...profile}];plans=[plan()];
  records=new Map(values.map(value=>[value.id,value]));
  globalThis.fetch=async(url,options)=>{
    calls.push({url,...options});
    if(url.startsWith('/api/usuarios'))assert.equal(url,`/api/usuarios?academia_id=${academy}`);
    else assert(!url.includes('?'),'No enrollment/student/plan tenant query');
    if(options.method==='GET'){
      const mode=getModes.get(url);
      if(mode==='network')throw new TypeError('private SQL');
      if(mode==='invalid')return response('{bad');
      if(typeof mode==='number')return response('private SQL',mode);
      if(url==='/api/matriculas')return response(wire([...records.values()]));
      if(url==='/api/alunos')return response(wire(alunoRecords));
      if(url.startsWith('/api/usuarios'))return response(wire(accounts));
      if(url==='/api/perfis')return response(wire(profiles));
      if(url==='/api/planos')return response(wire(plans));
      const value=records.get(url.split('/')[3]);
      return value?response(wire(value)):response('{}',404);
    }
    if(typeof writeMode==='number')return response('private SQL',writeMode);
    if(writeMode==='network')throw new TypeError('private SQL');
    if(writeMode==='invalid')return response('{bad');
    let saved;
    if(options.method==='POST'){
      const dto=api.parseJson(options.body);
      assert.deepEqual(Object.keys(dto).sort(),['aluno_id','plano_id']);
      const selected=plans.find(item=>item.id===dto.plano_id);
      saved=enrollment({id:'302',...dto,nome_plano_contratado:selected.nome,
        valor_contratado_centavos:selected.valor_centavos,duracao_contratada_dias:selected.duracao_dias});
    }else{
      assert.equal(Object.hasOwn(options,'body'),false);assert.equal(Object.hasOwn(options.headers,'Content-Type'),false);
      const id=url.split('/')[3];saved={...records.get(id),cancelado_em:'2026-11-28 12:00:01',situacao:'CANCELADA'};
    }
    records.set(saved.id,saved);
    if(writeMode==='committed')throw new TypeError('response lost after commit');
    if(writeMode==='hold')await new Promise(resolve=>{releaseWrite=resolve;});
    return response(wire(saved),options.method==='POST'?201:200);
  };
  module=await import(moduleURL());module.initMatriculas(actor);
  if(visit)await module.visitMatriculas();
}
async function fill(alunoId='501',planoId='601'){
  e('matricula-create-aluno').value=alunoId;await e('matricula-create-aluno').fire('change');
  e('matricula-create-plano').value=planoId;await e('matricula-create-plano').fire('change');
}
async function open(kind){return kind==='create'?e('create-matricula').fire('click'):cancelButtons()[0].fire('click');}
const target=(kind)=>e(kind==='create'?'matricula-create-form':'matricula-cancel-submit');
const send=(kind)=>target(kind).fire(kind==='create'?'submit':'click');
async function close(kind){await window.bootstrap.Modal.getInstance(e(`matricula-${kind}-modal`)).hide();await tick();}

await setup([],false);
const underlying=globalThis.fetch;let releaseList;
globalThis.fetch=(url,options)=>url==='/api/matriculas'?new Promise(resolve=>{releaseList=()=>resolve(response('[]'));}):underlying(url,options);
const loading=module.visitMatriculas();await tick();
assert.equal(e('matriculas-panel').getAttribute('aria-busy'),'true');assert.match(e('matriculas-state').textContent,/Carregando/);
assert.equal(e('create-matricula').disabled,true);releaseList();await loading;
assert.match(e('matriculas-state').textContent,/Nenhuma matrícula/);assert.equal(e('matriculas-empty-create').disabled,false);
assert.equal(e('matriculas-error').hidden,true);

await setup([enrollment(),enrollment({id:'302',situacao:'INATIVA'}),
  enrollment({id:'303',situacao:'CANCELADA',cancelado_em:'2026-11-28 12:00:00'})]);
assert.equal(e('matriculas-rows').children.length,3);assert.equal(cancelButtons().length,1);
assert.match(e('matriculas-rows').textContent,/Aluno real/);assert.match(e('matriculas-rows').textContent,/aluno@example.test/);
assert.match(e('matriculas-rows').textContent,/Plano histórico/);assert(!e('matriculas-rows').textContent.includes('Plano atual'));
assert.match(e('matriculas-rows').textContent,/R\$ 1,00/);assert.match(e('matriculas-rows').textContent,/12:00:00 UTC/);
assert.deepEqual(calls.map(call=>call.url).sort(),['/api/matriculas','/api/alunos',`/api/usuarios?academia_id=${academy}`].sort());
assert.equal(calls.some(call=>/\/api\/(?:usuarios|alunos)\//.test(call.url)),false);
for(const values of [[],[account({ativo:false,perfil_id:'999'})]]){
  accounts=values;await e('refresh-matriculas').fire('click');
  assert.equal(e('matriculas-rows').children.length,3);
}
assert.equal(module.formatMatriculaDate('2026-11-28 12:00:09'),'28/11/2026 12:00:09 UTC');
for(const value of ['2026-02-30 12:00:00','2026-11-28T12:00:00Z','invalid',null])assert.equal(module.formatMatriculaDate(value),'Data indisponível');
for(const path of ['/api/alunos',`/api/usuarios?academia_id=${academy}`]){
  await setup();getModes.set(path,500);await e('refresh-matriculas').fire('click');
  assert.equal(e('matriculas-rows').children.length,1);assert.match(e('matriculas-rows').textContent,/Aluno ID 501/);
  assert.match(e('matriculas-auxiliary-warning').textContent,/histórico/);assert.equal(e('matriculas-error').hidden,true);
  assert.equal(e('matriculas-auxiliary-warning').hidden,false);
  getModes.clear();await e('refresh-matriculas').fire('click');
  assert.equal(e('matriculas-auxiliary-warning').hidden,true);
}
for(const failure of [400,401,403,404,409,500,502,'network','invalid']){
  await setup([],false);getModes.set('/api/matriculas',failure);await module.visitMatriculas();
  if(failure===401)assert.deepEqual(location.destinations,['/login.html']);
  else{
    assert.equal(e('matriculas-error').hidden,false);assert.equal(e('matriculas-state').hidden,true);
    assert.equal(e('matriculas-table-container').hidden,true);assert(!root.textContent.includes('private SQL'));
    getModes.clear();await e('retry-matriculas').fire('click');assert.match(e('matriculas-state').textContent,/Nenhuma matrícula/);
  }
}

await setup();await open('create');
assert.equal(e('matricula-create-submit').disabled,true);
assert.equal(e('matricula-create-aluno').children[1].value,'501');assert.notEqual(e('matricula-create-aluno').children[1].value,'201');
assert.match(e('matricula-create-plano').textContent,/Plano atual.*R\$ 99,90.*30 dias/);
await fill();assert.equal(e('matricula-create-submit').disabled,false);await send('create');await tick();
assert.equal(writes().length,1);assert.equal(writes()[0].body,'{"aluno_id":501,"plano_id":601}');
assert.match(e('matriculas-feedback').textContent,/Matrícula criada com sucesso/);bodies.push(writes()[0].body);
for(const id of ids){
  await setup([enrollment({id,aluno_id:id,plano_id:id,valor_contratado_centavos:id,duracao_contratada_dias:id})]);
  accounts=[account({id})];alunoRecords=[aluno({id,usuario_id:id})];plans=[plan({id,valor_centavos:id,duracao_dias:id})];
  await e('refresh-matriculas').fire('click');
  assert(e('matriculas-rows').textContent.includes(id));assert.match(e('matriculas-rows').textContent,/UTC/);
  await open('create');await fill(id,id);await send('create');await tick();
  assert.equal(writes()[0].body,`{"aluno_id":${id},"plano_id":${id}}`);bodies.push(writes()[0].body);
}
for(const value of ['0','9223372036854775807'])for(const duration of ['1','9223372036854775807']){
  await setup([enrollment({valor_contratado_centavos:value,duracao_contratada_dias:duration})]);
  assert.match(e('matriculas-rows').textContent,value==='0'?/R\$ 0,00/:/92\.233\.720\.368\.547\.758,07/);
  assert(e('matriculas-rows').textContent.includes(duration==='1'?'1 dia':'9223372036854775807 dias'));
}
for(const change of ['inactive-user','wrong-profile','inactive-profile','missing-profile','missing-user','inactive-plan','no-alunos','foreign-user','foreign-plan']){
  await setup();
  if(change==='inactive-user')accounts[0].ativo=false;
  if(change==='wrong-profile')profiles[0].nome='Instrutor';
  if(change==='inactive-profile')profiles[0].ativo=0;
  if(change==='missing-profile')profiles=[];
  if(change==='missing-user')accounts=[];
  if(change==='inactive-plan')plans[0].ativo=false;
  if(change==='no-alunos')alunoRecords=[];
  if(change==='foreign-user')accounts[0].academia_id='2';
  if(change==='foreign-plan')plans[0].academia_id='2';
  await open('create');await fill();await send('create');
  assert.equal(writes().length,0,change);assert.equal(e('matriculas-rows').children.length,1);
  assert.equal(e('matricula-create-submit').disabled,true,change);
}
for(const path of ['/api/alunos',`/api/usuarios?academia_id=${academy}`,'/api/perfis','/api/planos']){
  await setup();getModes.set(path,500);await open('create');
  assert.equal(e('matricula-create-submit').disabled,true);assert.equal(e('matriculas-rows').children.length,1);
}
await setup();await open('create');await fill('201','601');await send('create');assert.equal(writes().length,0);
await fill('501','999');await send('create');assert.equal(writes().length,0);

await setup();await open('cancel');assert.equal(e('matricula-cancel-situacao').textContent,'ATIVA');
assert.equal(calls.at(-1).url,'/api/matriculas/301');await send('cancel');await tick();
assert.equal(writes().length,1);assert.equal(writes()[0].url,'/api/matriculas/301/cancelamento');
assert.equal(Object.hasOwn(writes()[0],'body'),false);assert.equal(Object.hasOwn(writes()[0].headers,'Content-Type'),false);
assert.match(e('matriculas-feedback').textContent,/Matrícula cancelada com sucesso/);assert.equal(cancelButtons().length,0);
await setup();records.set('301',enrollment({situacao:'INATIVA'}));await open('cancel');
assert.equal(e('matricula-cancel-submit').disabled,true);await send('cancel');assert.equal(writes().length,0);
await setup();await open('cancel');writeMode=409;
records.set('301',enrollment({situacao:'CANCELADA',cancelado_em:'2026-11-28 12:00:01'}));
await send('cancel');assert.equal(writes().length,1);assert.equal(e('matricula-cancel-situacao').textContent,'CANCELADA');
assert.equal(e('matricula-cancel-submit').disabled,true);await send('cancel');assert.equal(writes().length,1);
for(const kind of ['create','cancel'])for(const status of [400,401,403,404,409]){
  await setup();writeMode=status;await open(kind);if(kind==='create')await fill();
  await send(kind);await tick();assert.equal(writes().length,1);
  if(status===401)assert.deepEqual(location.destinations,['/login.html']);
  else{
    assert(!root.textContent.includes('private SQL'));assert.equal(e('matriculas-uncertain').hidden,true);
    assert.equal(window.bootstrap.Modal.getInstance(e(`matricula-${kind}-modal`)).closing,false);
    if(status===400||status===409){writeMode=null;await send(kind);await tick();assert.equal(writes().length,2);}
  }
}
for(const kind of ['create','cancel'])for(const failure of [500,502,'network','invalid','committed']){
  await setup();writeMode=failure;await open(kind);if(kind==='create')await fill();
  await send(kind);await tick();assert.equal(writes().length,1);assert.equal(e('matriculas-uncertain').hidden,false);
  assert.equal(e('create-matricula').disabled,true);writeMode=null;
  await e('matriculas-reconcile').fire('click');assert.equal(writes().length,1);
  assert.match(e('matriculas-uncertain-message').textContent,/não prova/);assert.equal(e('matriculas-resume').hidden,false);
  await e('matriculas-resume').fire('click');assert.equal(writes().length,1);assert.equal(e('create-matricula').disabled,false);
}
for(const observed of ['ATIVA','INATIVA','CANCELADA','missing']){
  await setup();writeMode='network';await open('cancel');await send('cancel');await tick();
  if(observed==='missing')records.clear();
  else records.set('301',enrollment({situacao:observed,cancelado_em:observed==='CANCELADA'?'2026-11-28 12:00:00':null}));
  await e('matriculas-reconcile').fire('click');assert.equal(writes().length,1);
  assert.equal(e('matriculas-resume').hidden,false);
}

// A delayed 409 recovery belongs to the old attempt, not a later modal's write.
for(const kind of ['create','cancel'])for(const outcome of ['success','network','invalid']){
  await setup([enrollment(),enrollment({id:'303'})]);await open('cancel');
  const originalFetch=globalThis.fetch;
  let holdRecovery=true,releaseRecovery;
  globalThis.fetch=(url,options)=>{
    if(holdRecovery&&options.method==='GET'&&url==='/api/matriculas/301'){
      holdRecovery=false;
      return new Promise((resolve,reject)=>{releaseRecovery=()=>outcome==='network'
        ? reject(new TypeError('old recovery failed'))
        : resolve(response(outcome==='invalid'?'{bad':wire(enrollment())));});
    }
    return originalFetch(url,options);
  };
  writeMode=409;
  const oldAttempt=send('cancel');await tick();assert.equal(typeof releaseRecovery,'function');
  assert.equal(e('matricula-cancel-submit').disabled,true);
  await close('cancel');
  globalThis.deferModalHidden=true;
  await open(kind);if(kind==='create')await fill();
  writeMode='hold';
  const currentAttempt=send(kind);await tick();
  const finishCurrentWrite=releaseWrite;
  const currentWrites=writes().length;
  assert.equal(currentWrites,2);assert.equal(typeof finishCurrentWrite,'function');
  assert.equal(e(`matricula-${kind}-submit`).disabled,true);
  releaseRecovery();await oldAttempt;await tick();
  assert.equal(e(`matricula-${kind}-submit`).disabled,true,`${kind}/${outcome}: old attempt must not release current lock`);
  assert.equal(e('matriculas-panel').getAttribute('aria-busy'),'true');
  assert.equal(e(`matricula-${kind}-modal`).getAttribute('aria-busy'),'true');
  assert.equal(e(`matricula-${kind}-feedback`).textContent,'Salvando...');
  void send(kind);await tick();
  assert.equal(writes().length,currentWrites,`${kind}/${outcome}: no additional write after stale completion`);
  assert.equal(releaseWrite,finishCurrentWrite);
  const modal=window.bootstrap.Modal.getInstance(e(`matricula-${kind}-modal`));
  await modal.hide();assert.equal(modal.shown,true);assert.equal(modal.closing,false);
  finishCurrentWrite();await currentAttempt;await tick();
  assert.equal(writes().length,currentWrites);
  assert.equal(modal.shown,false);assert.equal(modal.closing,true);
  await modal.finishHide();await tick();
  assert.equal(e('matriculas-panel').getAttribute('aria-busy'),'false');
  assert.equal(e('refresh-matriculas').disabled,false);assert.equal(e('create-matricula').disabled,false);
  if(kind==='cancel')assert.match(e('matriculas-rows').textContent,/CANCELADA/);
  writeMode=null;await open(kind);if(kind==='create')await fill();
  await send(kind);await tick();assert.equal(writes().length,currentWrites+1);
  await modal.finishHide();await tick();assert.equal(e('refresh-matriculas').disabled,false);
}

// Each regression attempts submission while hidden is deliberately withheld.
for(const kind of ['create','cancel']){
  await setup();globalThis.deferModalHidden=true;await open(kind);if(kind==='create')await fill();
  const modal=window.bootstrap.Modal.getInstance(e(`matricula-${kind}-modal`));
  await modal.hide();assert.equal(e(`matricula-${kind}-submit`).disabled,true);
  assert.equal(e('matriculas-panel').getAttribute('aria-busy'),'true');await send(kind);assert.equal(writes().length,0);
  module.leaveMatriculas();module.leaveMatriculas();await modal.finishHide();await modal.hide();await module.visitMatriculas();
  assert.equal(e('refresh-matriculas').disabled,false);assert.equal(e('create-matricula').disabled,false);
  await open(kind);if(kind==='create')await fill();await send(kind);await tick();assert.equal(writes().length,1);
  await modal.finishHide();await tick();assert.equal(e('refresh-matriculas').disabled,false);
}
for(const kind of ['create','cancel']){
  await setup();globalThis.deferModalHidden=true;writeMode='hold';await open(kind);if(kind==='create')await fill();
  const sending=send(kind);await tick();await send(kind);assert.equal(writes().length,1);
  const modal=window.bootstrap.Modal.getInstance(e(`matricula-${kind}-modal`));
  await modal.hide();assert.equal(modal.shown,true);assert.equal(modal.closing,false);
  releaseWrite();await sending;await tick();assert.equal(modal.closing,true);
  await modal.finishHide();await tick();assert.equal(e('refresh-matriculas').disabled,false);
}
await setup();globalThis.deferModalShown=true;globalThis.deferModalHidden=true;
await open('create');module.leaveMatriculas();module.leaveMatriculas();
await globalThis.releaseModalShown();await tick();
const opening=window.bootstrap.Modal.getInstance(e('matricula-create-modal'));
assert.equal(opening.closing,true);await opening.finishHide();await module.visitMatriculas();assert.equal(e('create-matricula').disabled,false);

// A cancelled auxiliary read and an old history read cannot populate a later visit.
await setup();let releaseOptions;const fetchOptions=globalThis.fetch;
globalThis.fetch=(url,options)=>url==='/api/planos'?new Promise(resolve=>{releaseOptions=()=>resolve(response(wire([plan()])));}):fetchOptions(url,options);
const optionsOpening=open('create');await tick();await close('create');releaseOptions();await optionsOpening;
assert.equal(e('matricula-create-submit').disabled,true);assert.equal(writes().length,0);
await setup([],false);let releaseStale;const fetchHistory=globalThis.fetch;
globalThis.fetch=(url,options)=>url==='/api/matriculas'?new Promise(resolve=>{releaseStale=()=>resolve(response(wire([enrollment({nome_plano_contratado:'stale'})])));}):fetchHistory(url,options);
const stale=module.visitMatriculas();await tick();module.leaveMatriculas();globalThis.fetch=fetchHistory;
await module.visitMatriculas();releaseStale();await stale;assert.equal(e('matriculas-rows').children.length,0);
await setup();writeMode='hold';await open('create');await fill();const old=send('create');await tick();
module.resetMatriculas();releaseWrite();await old;await tick();assert.equal(e('matriculas-rows').children.length,0);
assert.equal(e('create-matricula').disabled,true);assert(!e('matriculas-feedback').textContent.includes('sucesso'));

// POST has no automatic 409 reread and prevents dismissal while in flight.
// Its equivalent late-response path requires a session reset before another write.
for(const kind of ['create','cancel']){
  await setup();writeMode='hold';await open('create');await fill();
  const oldCreation=send('create');await tick();const finishOldCreation=releaseWrite;
  assert.equal(writes().length,1);
  module.resetMatriculas();await tick();module.initMatriculas({...actor});await module.visitMatriculas();
  await open(kind);if(kind==='create')await fill();
  const currentAttempt=send(kind);await tick();const finishCurrentWrite=releaseWrite;
  assert.notEqual(finishOldCreation,finishCurrentWrite);assert.equal(writes().length,2);
  finishOldCreation();await oldCreation;await tick();
  assert.equal(e(`matricula-${kind}-submit`).disabled,true);
  assert.equal(e(`matricula-${kind}-modal`).getAttribute('aria-busy'),'true');
  assert.equal(e(`matricula-${kind}-feedback`).textContent,'Salvando...');
  assert(!e('matriculas-feedback').textContent.includes('sucesso'));
  void send(kind);await tick();assert.equal(writes().length,2);assert.equal(releaseWrite,finishCurrentWrite);
  const modal=window.bootstrap.Modal.getInstance(e(`matricula-${kind}-modal`));
  await modal.hide();assert.equal(modal.shown,true);assert.equal(modal.closing,false);
  finishCurrentWrite();await currentAttempt;await tick();assert.equal(writes().length,2);
  assert.equal(modal.shown,false);assert.equal(modal.closing,false);
  assert.equal(e('refresh-matriculas').disabled,false);assert.equal(e('create-matricula').disabled,false);
}

const attack='<img src=x onerror=alert(1)><script>alert(1)</script>\"\'><svg/onload=alert(1)>';
await setup([enrollment({nome_plano_contratado:attack})]);accounts=[account({nome:attack,email:attack})];plans=[plan({nome:attack})];
await e('refresh-matriculas').fire('click');assert(e('matriculas-rows').textContent.includes(attack));
assert.equal(e('matriculas-rows').querySelectorAll('img, script, svg').length,0);
await open('create');assert(e('matricula-create-aluno').textContent.includes(attack));assert(e('matricula-create-plano').textContent.includes(attack));
await close('create');await open('cancel');assert(e('matricula-cancel-plano').textContent.includes(attack));assert(e('matricula-cancel-aluno').textContent.includes(attack));

// Import app.js itself: no enrollment read may precede authentication.
for(const status of [200,401,403]){
  fixture();location.hash='#matriculas';const order=[];let releaseAuth;
  globalThis.fetch=async(url)=>{order.push(url);if(url==='/api/auth/me')return new Promise(resolve=>{
    releaseAuth=()=>resolve(response(status===200?api.serializeBody({...actor,role:'ADMIN'}):'{}',status));});
    return response(url==='/api/matriculas'||url==='/api/alunos'||url.startsWith('/api/usuarios')?'[]':'{}');};
  let app=(await readFile('public/js/app.js','utf8')).replace("'./api.js'",JSON.stringify(apiURL))
    .replace("'./matriculas.js'",JSON.stringify(moduleURL()))
    .replace("'./alunos.js'",JSON.stringify('data:text/javascript,export function initAlunos(){};export function visitAlunos(){}'))
    .replace("'./instrutores.js'",JSON.stringify('data:text/javascript,export function initInstrutores(){};export function visitInstrutores(){}'))
    .replace("'./planos.js'",JSON.stringify('data:text/javascript,export function initPlanos(){};export function visitPlanos(){};export function leavePlanos(){}'))
    .replace("'./minhas-matriculas.js'",JSON.stringify('data:text/javascript,export function initMinhasMatriculas(){};export function visitMinhasMatriculas(){};export function leaveMinhasMatriculas(){};export function resetMinhasMatriculas(){}'))
    .replace("'./exercicios.js'",JSON.stringify('data:text/javascript,export function initExercicios(){};export function visitExercicios(){};export function leaveExercicios(){}'))
    .replace("'./meu-treino.js'",JSON.stringify('data:text/javascript,export function initMeuTreino(){};export function visitMeuTreino(){};export function leaveMeuTreino(){};export function resetMeuTreino(){}'))
    .replace("'./treinos.js'",JSON.stringify('data:text/javascript,export function initTreinos(){};export function visitTreinos(){};export function leaveTreinos(){}'))
    .replace("'./recomendacoes.js'",JSON.stringify('data:text/javascript,export function initRecomendacoes(){};export function visitRecomendacoes(){};export function leaveRecomendacoes(){}'))
    .replace("'./academias.js'",JSON.stringify('data:text/javascript,export function loadAcademias(){}'));
  await import('data:text/javascript;base64,'+Buffer.from(app+'\n// '+sequence++).toString('base64'));
  assert.deepEqual(order,['/api/auth/me']);releaseAuth();await tick();
  assert.equal(order.includes('/api/matriculas'),status===200);assert.equal(document.title,'Matrículas | TrainingHub');
  if(status===401)assert.deepEqual(location.destinations,['/login.html']);
}
console.log(JSON.stringify({checks,bodies}));
'''


def check_javascript():
    node = shutil.which('node') or 'C:/Program Files/nodejs/node.exe'
    markup = Markup()
    markup.feed((ROOT / 'public/index.html').read_text(encoding='utf-8'))
    script = JS.replace('__MARKUP__', json.dumps(markup.root, ensure_ascii=True))
    result = subprocess.run([node, '--input-type=module', '-'], input=script, text=True,
                            encoding='utf-8', cwd=ROOT, capture_output=True)
    if result.returncode:
        raise RuntimeError(result.stderr[:3000] + result.stderr[-1200:])
    report = json.loads(result.stdout)
    print(f"TH-40 JavaScript/DOM: {report['checks']} assertions passed; exact int64, historical joins, eligibility, bodyless cancellation, ambiguity, lifecycle, XSS and auth ordering.", flush=True)
    return report['bodies']


def check_http(bodies):
    env = dict(os.environ)
    env['PATH'] = str(ROOT / 'build') + os.pathsep + env['PATH']
    encoded = subprocess.check_output([str(ROOT / 'build/security-tests/security_tests.exe'), '--fixture-hash'], env=env, text=True).strip()
    checked = 0
    maximum = 2**63 - 1
    with tempfile.TemporaryDirectory(prefix='th40-', dir=ROOT / 'build') as temporary:
        directory = Path(temporary)
        database = directory / 'matriculas.db'

        def sql(statement, values=()):
            with closing(sqlite3.connect(database)) as db:
                rows = db.execute(statement, values).fetchall()
                db.commit()
                return rows

        with closing(sqlite3.connect(database)) as db:
            for migration in sorted((ROOT / 'migrations').glob('*.sql')):
                db.executescript(migration.read_text(encoding='utf-8'))
            db.executemany('INSERT INTO academia(id,nome) VALUES(?,?)', [(1,'A'),(2,'B')])
            insert_admin(db, encoded)
            insert_admin(db, encoded, 2, 110, 'b@example.test')
            student_profile = db.execute("SELECT id FROM perfil WHERE nome='Aluno'").fetchone()[0]
            db.execute('INSERT INTO usuario(id,academia_id,perfil_id,nome,email,senha_hash) VALUES(201,1,?,\'Aluno\',\'aluno@example.test\',?)', (student_profile,encoded))
            db.execute('INSERT INTO aluno(id,usuario_id) VALUES(501,201)')
            db.execute("INSERT INTO plano(id,academia_id,nome,valor_centavos,duracao_dias) VALUES(601,1,'Plano inicial',0,30)")
            for index, body in enumerate(bodies[1:]):
                identity = json.loads(body)['aluno_id']
                db.execute('INSERT INTO usuario(id,academia_id,perfil_id,nome,email,senha_hash) VALUES(?,1,?,\'Limite\',?,?)',
                           (identity,student_profile,f'limit{index}@example.test',encoded))
                db.execute('INSERT INTO aluno(id,usuario_id) VALUES(?,?)', (identity,identity))
                db.execute("INSERT INTO plano(id,academia_id,nome,valor_centavos,duracao_dias) VALUES(?,1,?,?,1)",
                           (identity,f'Plano limite {index}',maximum))
            db.commit()
        with socket.socket() as sock:
            sock.bind(('127.0.0.1', 0))
            port = sock.getsockname()[1]
        config = json.loads((ROOT / 'config.json').read_text(encoding='utf-8'))
        config['listeners'] = [{'address':'127.0.0.1','port':port}]
        config['db_clients'][0]['filename'] = database.as_posix()
        config['app']['document_root'] = (ROOT / 'public').as_posix()
        (directory / 'config.json').write_text(json.dumps(config), encoding='utf-8')
        base = f'http://127.0.0.1:{port}'
        with (directory / 'server.log').open('w+b') as log:
            server = subprocess.Popen([str(ROOT / 'build/traininghub.exe')], cwd=directory, env=env,
                                      stdout=log, stderr=log, creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
            try:
                for _ in range(100):
                    try:
                        with urllib.request.urlopen(base+'/api/health', timeout=1):
                            break
                    except OSError:
                        assert server.poll() is None
                        time.sleep(.05)
                else:
                    raise RuntimeError('TH-40 server unavailable')
                client = login_client(base)
                other = login_client(base, 2, 'b@example.test')

                def request(method, path, body=None, status=200, actor=None):
                    nonlocal checked
                    data = body.encode() if isinstance(body,str) else json.dumps(body).encode() if body is not None else None
                    headers = {'Content-Type':'application/json'} if body is not None else {}
                    req = urllib.request.Request(base+path, method=method, data=data, headers=headers)
                    try:
                        result = (actor or client).open(req,timeout=15)
                    except urllib.error.HTTPError as error:
                        result = error
                    with result:
                        content = result.read()
                        assert result.code == status, (method,path,result.code,status,content)
                        if 'matriculas' in path:
                            assert result.headers.get('Cache-Control') == 'no-store'
                        assert b'senha_hash' not in content and b'$argon2' not in content
                        checked += 1
                        return json.loads(content)

                assert request('GET','/api/matriculas') == []
                students = request('GET','/api/alunos')
                accounts_http = request('GET','/api/usuarios?academia_id=1')
                assert next(item for item in students if item['id']==501)['usuario_id'] == 201
                assert next(item for item in accounts_http if item['id']==201)['nome'] == 'Aluno'
                assert request('GET','/api/perfis')
                assert request('GET','/api/planos')
                saved_values = []
                for body in bodies:
                    dto = json.loads(body)
                    assert set(dto) == {'aluno_id','plano_id'}
                    saved = request('POST','/api/matriculas',body,201)
                    assert saved['aluno_id'] == dto['aluno_id'] and saved['plano_id'] == dto['plano_id']
                    assert saved['valor_contratado_centavos'] == (0 if dto['plano_id']==601 else maximum)
                    assert saved['situacao'] == 'ATIVA' and saved['cancelado_em'] is None
                    assert request('GET',f'/api/matriculas/{saved["id"]}') == saved
                    assert saved in request('GET',f'/api/alunos/{dto["aluno_id"]}/matriculas')
                    request('GET',f'/api/matriculas/{saved["id"]}',status=404,actor=other)
                    saved_values.append(saved)
                first = saved_values[0]
                sql("UPDATE plano SET nome='Plano alterado',valor_centavos=12990,duracao_dias=45,ativo=0 WHERE id=601")
                sql('UPDATE usuario SET ativo=0 WHERE id=201')
                assert request('GET',f'/api/matriculas/{first["id"]}') == first
                assert first in request('GET','/api/matriculas')
                request('POST','/api/matriculas',bodies[0],400)
                sql('UPDATE usuario SET ativo=1 WHERE id=201')
                request('POST','/api/matriculas',bodies[0],400)
                sql('UPDATE plano SET ativo=1 WHERE id=601')
                changed = request('POST','/api/matriculas',bodies[0],201)
                assert changed['nome_plano_contratado']=='Plano alterado' and changed['valor_contratado_centavos']==12990
                for original in saved_values:
                    path = f'/api/matriculas/{original["id"]}/cancelamento'
                    request('PUT',path,{},400)
                    request('PUT',path,'null',400)
                    request('PUT',path,status=404,actor=other)
                    cancelled = request('PUT',path)
                    assert cancelled['situacao']=='CANCELADA' and cancelled['cancelado_em']
                    assert {key:value for key,value in cancelled.items() if key not in {'situacao','cancelado_em'}} == {
                        key:value for key,value in original.items() if key not in {'situacao','cancelado_em'}}
                    request('PUT',path,status=409)
                    assert request('GET',f'/api/matriculas/{original["id"]}') == cancelled
                sql('UPDATE plano SET duracao_dias=? WHERE id=601', (maximum,))
                request('POST','/api/matriculas',bodies[0],400)
                sql('UPDATE plano SET duracao_dias=1 WHERE id=601')
                request('POST','/api/matriculas',{'aluno_id':201,'plano_id':601},404)
                for body in ({'aluno_id':501,'plano_id':'601'}, {'aluno_id':'501','plano_id':601},
                             {'aluno_id':501,'plano_id':601,'academia_id':1}):
                    request('POST','/api/matriculas',body,400)
                request('POST','/api/matriculas',{'aluno_id':501,'plano_id':99999},404)
                request('PUT','/api/matriculas/99999/cancelamento',status=404)
                request('POST','/api/matriculas',bodies[0],404,actor=other)
                student = login_client(base, 1, 'aluno@example.test')
                anonymous = urllib.request.build_opener()
                for denied_actor, denied_status in ((student,403),(anonymous,401)):
                    request('GET','/api/matriculas',status=denied_status,actor=denied_actor)
                    request('POST','/api/matriculas',bodies[0],denied_status,actor=denied_actor)
                    request('PUT',f'/api/matriculas/{changed["id"]}/cancelamento',status=denied_status,actor=denied_actor)
                expired = request('POST','/api/matriculas',bodies[0],201)
                sql("UPDATE matricula SET data_inicio='2020-01-01 00:00:00',data_fim='2020-01-02 00:00:00' WHERE id=?",(expired['id'],))
                assert request('GET',f'/api/matriculas/{expired["id"]}')['situacao']=='INATIVA'
                request('PUT',f'/api/matriculas/{expired["id"]}/cancelamento',status=409)
                assert request('GET','/api/matriculas',actor=other) == []
                # Max identity is assigned only after all creates, avoiding AUTOINCREMENT exhaustion.
                sql('UPDATE matricula SET id=? WHERE id=?', (maximum,changed['id']))
                assert request('GET',f'/api/matriculas/{maximum}')['id']==maximum
                assert sql('PRAGMA foreign_key_check') == []
                with urllib.request.urlopen(base+'/js/matriculas.js') as result:
                    assert result.code == 200 and result.read()
            finally:
                if server.poll() is None:
                    server.terminate()
                try:
                    server.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    server.kill()
                    server.wait(timeout=5)
    print(f'TH-40 real HTTP: {checked} checks passed; JS-generated int64 bodies, snapshot history, eligibility, bodyless cancellation, lifecycle conflicts, UTC and tenant isolation.', flush=True)


def run():
    development = ROOT / 'data/traininghub.db'
    development_exists_before = development.exists()
    if development_exists_before:
        before = hashlib.sha256(development.read_bytes()).digest()
    try:
        check_http(check_javascript())
    finally:
        if development_exists_before:
            assert development.exists(), 'Development database removed'
            assert hashlib.sha256(development.read_bytes()).digest() == before, 'Development database changed'
        else:
            assert not development.exists(), 'Development database created'
    print('TH-40 development database unchanged.' if development_exists_before
          else 'TH-40 development database remained absent.')


if __name__ == '__main__':
    run()
