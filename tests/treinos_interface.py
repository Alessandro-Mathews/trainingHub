"""TH-49: Treino assembly interface (public/js/treinos.js) with the real app.js navigation.

The module runs in Node with the delivered-DOM double against an in-memory API double that
applies the TH-44/45 rules (UNIQUE ordem/exercicio, inactive exercise, ownership). The bodies the
interface produced are then sent to the real server (temporary database, real sessions).
"""

import hashlib
import json
import os
from contextlib import closing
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
from auth_fixture import login_client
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
const meuTreinoURL=dataURL((await readFile('public/js/meu-treino.js','utf8')).replace("'./api.js'",JSON.stringify(apiURL))
  .replace("'./matriculas.js'",JSON.stringify(matriculasURL)));
const exerciciosURL=dataURL((await readFile('public/js/exercicios.js','utf8')).replace("'./api.js'",JSON.stringify(apiURL)));
const source=(await readFile('public/js/treinos.js','utf8')).replace("'./api.js'",JSON.stringify(apiURL))
  .replace("'./meu-treino.js'",JSON.stringify(meuTreinoURL)).replace("'./exercicios.js'",JSON.stringify(exerciciosURL));
let sequence=0;
const moduleURL=()=>dataURL(source+'\n// '+sequence++);
const academy='9007199254740993';
const large='9223372036854775807';
const admin={userId:'100',academiaId:academy,perfilId:'1',role:'ADMIN'};
''' + MODAL_FIXTURE + r'''
// ---------- in-memory API double with the TH-44/45 rules ----------
let e,module,server;
const response=(value,status=200)=>new Response(status===204?null:value,{status});
const encode=value=>Array.isArray(value)?'['+value.map(api.serializeBody).join(',')+']':api.serializeBody(value);
function makeServer(actor,{ownInstrutor='501'}={}){
  const s={calls:[],writes:[],fail:null,nextTreino:10n,nextItem:100n,
    catalog:[['71','Supino reto','Peitoral',true],['72','Remada curvada','Costas',true],['73','Agachamento','Quadríceps',true],
      ['74','Crucifixo antigo','Peitoral',false],['75','Rosca direta','Bíceps',true]].map(([id,nome,grupo_muscular,ativo])=>
      ({id,academia_id:academy,nome,descricao:null,grupo_muscular,ativo,criado_em:'2026-01-01 00:00:00'})),
    treinos:new Map(),items:new Map()};
  const treino=(id,nome,responsavel,ativo=true)=>{s.treinos.set(id,{id,academia_id:academy,nome,descricao:null,
    responsavel_instrutor_id:responsavel,ativo,criado_em:'2026-01-01 00:00:00'});s.items.set(id,[]);};
  s.treino=treino;
  const owns=t=>actor.role!=='INSTRUTOR'||t.responsavel_instrutor_id===ownInstrutor;
  s.handle=async(url,options)=>{
    const method=options.method;s.calls.push({url,method,body:options.body});
    if(method!=='GET')s.writes.push({url,method,body:options.body??null});
    if(s.fail&&s.fail.match(url,method)){const status=s.fail.status;if(s.fail.once)s.fail=null;
      if(status===0)throw new TypeError('private network');return response('{"erro":"private SQL"}',status);}
    const dto=options.body?api.parseJson(options.body):null;
    if(url==='/api/exercicios')return response(encode(s.catalog));
    if(url==='/api/treinos'&&method==='GET')return response(encode([...s.treinos.values()]));
    if(url==='/api/treinos'&&method==='POST'){
      const id=String(s.nextTreino++);treino(id,dto.nome,actor.role==='INSTRUTOR'?ownInstrutor:null);
      s.treinos.get(id).descricao=dto.descricao;return response(encode(s.treinos.get(id)),201);}
    let match=/^\/api\/treinos\/(\d+)(\/status)?$/.exec(url);
    if(match){const t=s.treinos.get(match[1]);if(!t||!owns(t))return response('{}',404);
      if(match[2])t.ativo=dto.ativo;else Object.assign(t,{nome:dto.nome,descricao:dto.descricao,responsavel_instrutor_id:dto.responsavel_instrutor_id});
      return response(encode(t));}
    match=/^\/api\/treinos\/(\d+)\/exercicios(?:\/(\d+))?$/.exec(url);
    if(match){
      const t=s.treinos.get(match[1]);if(!t)return response('{}',404);
      const list=s.items.get(match[1]);
      if(method==='GET')return response(encode([...list].sort((a,b)=>BigInt(a.ordem)<BigInt(b.ordem)?-1:1)));
      if(!owns(t))return response('{}',404);
      const current=match[2]?list.find(item=>item.id===match[2]):null;
      if(match[2]&&!current)return response('{}',404);
      if(method==='DELETE'){list.splice(list.indexOf(current),1);return response('',204);}
      const exercise=s.catalog.find(value=>value.id===dto.exercicio_id);
      if(!exercise)return response('{}',404);
      if(!exercise.ativo&&current?.exercicio_id!==dto.exercicio_id)return response('{}',400);
      if(list.some(item=>item!==current&&(item.ordem===dto.ordem||item.exercicio_id===dto.exercicio_id)))return response('{"erro":"conflito"}',409);
      const saved={id:current?.id??String(s.nextItem++),treino_id:t.id,exercicio_id:dto.exercicio_id,series:dto.series,
        repeticoes:dto.repeticoes,descanso_segundos:dto.descanso_segundos??null,ordem:dto.ordem,criado_em:'2026-01-01 00:00:00'};
      if(current)Object.assign(current,saved);else list.push(saved);
      return response(encode(saved),current?200:201);
    }
    throw new Error('Unexpected request '+method+' '+url);
  };
  return s;
}
async function tick(){for(let index=0;index<12;index++)await new Promise(resolve=>setImmediate(resolve));}
async function setup(actor=admin,seed=()=>{},options){
  e=fixture();server=makeServer(actor,options);seed(server);
  globalThis.fetch=async(url,options)=>server.handle(url,options);
  module=await import(moduleURL());module.initTreinos(actor);await module.visitTreinos();await tick();
}
const rows=()=>e('treinos-rows').children;
const rowButtons=index=>rows()[index].querySelectorAll('button');
const label=node=>node.getAttribute('aria-label')||node.textContent;
const cards=()=>e('composicao-items').querySelectorAll('article');
const cardNames=()=>cards().map(card=>card.querySelectorAll('h3').concat(card.querySelectorAll('h4'))[0].textContent);
const cardButton=(index,action)=>cards()[index].querySelectorAll('button').find(button=>button.dataset.action===action);
const options=()=>e('item-exercicio').querySelectorAll('option').map(option=>option.value);
async function click(node){await node.fire('click');await tick();}
async function submit(id){await e(id).fire('submit');await tick();}
async function addItem(exercicio,series,repeticoes,descanso,ordem){
  e('item-exercicio').value=exercicio;e('item-series').value=series;e('item-repeticoes').value=repeticoes;
  e('item-descanso').value=descanso;if(ordem!==undefined)e('item-ordem').value=ordem;await submit('item-form');
}
const bodies={};

// 1. List with search and status filter; ADMIN has actions on every treino.
await setup(admin,s=>{s.treino(large,'Treino A',null);s.treino('2','Hipertrofia',null,false);});
assert.equal(rows().length,2);assert.equal(e('treinos-count').textContent,'2 treinos');
assert.equal(e('create-treino').hidden,false);assert.equal(e('create-treino').disabled,false);
assert.deepEqual(rowButtons(0).map(button=>button.textContent),['Montar','Editar']);
e('treinos-search').value='hiper';await e('treinos-search').fire('input');
assert.equal(rows().length,1);assert.equal(e('treinos-count').textContent,'1 de 2 treinos');
e('treinos-search').value='';e('treinos-status-filter').value='ativos';await e('treinos-status-filter').fire('change');
assert.equal(rows().length,1);assert.match(rows()[0].textContent,/Treino A/);
e('treinos-status-filter').value='';await e('treinos-status-filter').fire('change');

// 2. Create treino: blank name is rejected locally; the POST body is exact; composition opens.
await click(e('create-treino'));assert.equal(e('treino-form-panel').hidden,false);assert.equal(e('treino-ativo-group').hidden,true);
e('treino-nome').value='   ';await submit('treino-form');assert.equal(server.writes.length,0);
assert.match(e('treino-form-feedback').textContent,/Informe o nome/);
e('treino-nome').value='Treino manual';e('treino-descricao').value='';await submit('treino-form');
assert.deepEqual(server.writes[0],{url:'/api/treinos',method:'POST',body:'{"nome":"Treino manual","descricao":null}'});
bodies.createTreino=server.writes[0].body;
assert.equal(e('composicao-panel').hidden,false);assert.equal(e('treinos-panel').hidden,true);
assert.equal(e('composicao-title').textContent,'Treino manual');assert.match(e('composicao-items').textContent,/ainda não tem exercícios/);
assert.equal(e('item-form').hidden,false);assert.equal(e('item-ordem').value,'1');

// 3. Exercise selection: only active and not yet used; search by name and group.
assert.deepEqual(options(),['','71','72','73','75']);
e('item-busca').value='REMADA';await e('item-busca').fire('input');assert.deepEqual(options(),['','72']);
e('item-busca').value='';await e('item-busca').fire('input');
e('item-grupo').value='Peitoral';await e('item-grupo').fire('change');assert.deepEqual(options(),['','71']);
e('item-grupo').value='';await e('item-grupo').fire('change');

// 4. Add exercises with series, repetitions, optional rest and order.
await addItem('71','4','10','','1');
assert.deepEqual(server.writes.at(-1),{url:'/api/treinos/10/exercicios',method:'POST',
  body:'{"exercicio_id":71,"series":4,"repeticoes":10,"ordem":1,"descanso_segundos":null}'});
bodies.addItem=server.writes.at(-1).body;
assert.match(e('composicao-feedback').textContent,/adicionado/);assert.deepEqual(cardNames(),['Supino reto']);
assert.equal(e('item-ordem').value,'2','Next order is suggested');assert.deepEqual(options(),['','72','73','75']);
await addItem('72','3','12','60');await addItem('73','5','5','90');
assert.deepEqual(cardNames(),['Supino reto','Remada curvada','Agachamento']);
assert.match(cards()[0].textContent,/Séries × repetições4 × 10/);assert.match(cards()[0].textContent,/DescansoNão definido/);
assert.match(cards()[1].textContent,/Descanso60 s/);assert.match(cards()[2].textContent,/Ordem3/);
// Local validation: no request for invalid numbers.
const before=server.writes.length;await addItem('75','0','x','-1','0');
assert.equal(server.writes.length,before);assert.match(e('item-form-feedback').textContent,/séries deve ser um inteiro/);

// 5. 409 from the API (order already used) is shown next to the form; nothing is lost.
await addItem('75','3','12','','2');
assert.equal(server.writes.at(-1).method,'POST');
assert.match(e('item-form-feedback').textContent,/Conflito: este exercício já está no treino ou a ordem já está ocupada/);
assert.equal(e('item-series').value,'3');assert.equal(cards().length,3);
// 400 (inactive exercise) and 404 messages for ADMIN.
server.fail={match:(url,method)=>method==='POST',status:400,once:true};await addItem('75','3','12','','4');
assert.match(e('item-form-feedback').textContent,/Exercícios inativos não podem ser adicionados/);

// 6. Edit an item (complete PUT; rest cleared to null).
await click(cardButton(1,'edit'));assert.equal(e('item-form-cancel').hidden,false);assert.equal(e('item-exercicio').value,'72');
assert.equal(e('item-series').value,'3');e('item-series').value='4';e('item-descanso').value='';await submit('item-form');
const putItem=server.writes.at(-1);assert.equal(putItem.method,'PUT');assert.match(putItem.url,/\/api\/treinos\/10\/exercicios\/\d+$/);
assert.equal(putItem.body,'{"exercicio_id":72,"series":4,"repeticoes":12,"ordem":2,"descanso_segundos":null}');
bodies.putItem=putItem.body;assert.match(e('composicao-feedback').textContent,/atualizado/);
assert.match(cards()[1].textContent,/4 × 12/);

// 7. Reorder: ↓ on the first swaps with the second through a temporary order (3 PUTs).
assert.equal(cardButton(0,'up').disabled,true);assert.equal(cardButton(2,'down').disabled,true);
let writesBefore=server.writes.length;await click(cardButton(0,'down'));
const moves=server.writes.slice(writesBefore);assert.equal(moves.length,3);
assert.deepEqual(moves.map(write=>JSON.parse(write.body).ordem),[4,1,2]);
assert.deepEqual(cardNames(),['Remada curvada','Supino reto','Agachamento']);assert.match(e('composicao-feedback').textContent,/Ordem atualizada/);
bodies.moveItem=moves[1].body;
// A failure in the middle reloads the real state and says so.
server.fail={match:(url,method)=>method==='PUT',status:409,once:true};await click(cardButton(2,'up'));
assert.match(e('composicao-feedback').textContent,/Não foi possível reordenar/);assert.equal(cards().length,3);
// Partial swap refused by the API is undone in reverse order (review finding).
const ordens=()=>server.items.get('10').map(item=>[item.exercicio_id,item.ordem]).sort();
const stable=ordens();let puts=0;
server.fail={match:(url,method)=>method==='PUT'&&++puts===2,status:404,once:true};
writesBefore=server.writes.length;await click(cardButton(2,'up'));
assert.deepEqual(server.writes.slice(writesBefore).map(write=>JSON.parse(write.body).ordem),[4,3,3]);
assert.deepEqual(ordens(),stable);assert.match(e('composicao-feedback').textContent,/A ordem anterior foi restaurada/);
puts=0;server.fail={match:(url,method)=>method==='PUT'&&++puts===3,status:409,once:true};
writesBefore=server.writes.length;await click(cardButton(2,'up'));
assert.deepEqual(server.writes.slice(writesBefore).map(write=>JSON.parse(write.body).ordem),[4,3,2,2,3]);
assert.deepEqual(ordens(),stable);assert.match(e('composicao-feedback').textContent,/restaurada/);
puts=0;server.fail={match:(url,method)=>method==='PUT'&&++puts>=2,status:404};
await click(cardButton(2,'up'));server.fail=null;
assert.match(e('composicao-feedback').textContent,/a ordem pode ter ficado alterada/);
assert.deepEqual(cardNames(),['Remada curvada','Supino reto','Agachamento']);

// 8. Remove needs confirmation, then DELETE (204).
await click(cardButton(2,'remove'));assert.equal(server.writes.at(-1).method,'PUT','First click only asks');
assert.equal(cardButton(2,'remove').textContent,'Confirmar remoção');
await click(cardButton(2,'remove'));assert.equal(server.writes.at(-1).method,'DELETE');assert.equal(server.writes.at(-1).body,null);
assert.deepEqual(cardNames(),['Remada curvada','Supino reto']);assert.match(e('composicao-feedback').textContent,/removido/);
assert(options().includes('73'),'Removed exercise is selectable again');

// 9. Edit treino: PUT keeps the responsible; status change uses PUT /status.
await click(e('composicao-voltar'));assert.equal(e('treinos-panel').hidden,false);assert.equal(e('composicao-panel').hidden,true);
const index=[...rows()].findIndex(row=>row.textContent.includes('Treino manual'));
await click(rowButtons(index).find(button=>button.textContent==='Editar'));
assert.equal(e('treino-ativo-group').hidden,false);assert.equal(e('treino-nome').value,'Treino manual');
e('treino-nome').value='Treino manual A';e('treino-ativo').checked=false;await submit('treino-form');
const [putTreino,putStatus]=server.writes.slice(-2);
assert.deepEqual(putTreino,{url:'/api/treinos/10',method:'PUT',body:'{"nome":"Treino manual A","descricao":null,"responsavel_instrutor_id":null}'});
assert.deepEqual(putStatus,{url:'/api/treinos/10/status',method:'PUT',body:'{"ativo":false}'});
bodies.putTreino=putTreino.body;bodies.status=putStatus.body;
assert.match(e('treinos-feedback').textContent,/Treino salvo/);assert.match(e('treinos-rows').textContent,/Treino manual A.*Inativo/);

// 10. Day convention (all orders >= 101): grouped by day; ↑/↓ stay inside the day and keep 1xx/2xx.
await setup(admin,s=>{s.treino('20','Por dias',null);s.items.set('20',[
  {id:'201',treino_id:'20',exercicio_id:'71',series:'3',repeticoes:'12',descanso_segundos:'60',ordem:'101',criado_em:'x'},
  {id:'202',treino_id:'20',exercicio_id:'72',series:'3',repeticoes:'12',descanso_segundos:null,ordem:'102',criado_em:'x'},
  {id:'203',treino_id:'20',exercicio_id:'73',series:'3',repeticoes:'12',descanso_segundos:null,ordem:'201',criado_em:'x'}]);});
await click(rowButtons(0)[0]);
assert.deepEqual(e('composicao-items').querySelectorAll('h3').map(node=>node.textContent),['Dia 1','Dia 2']);
assert.equal(cardButton(1,'down').disabled,true,'Last of day 1 cannot go to day 2');
assert.equal(cardButton(2,'up').disabled,true,'First of day 2 cannot go to day 1');
writesBefore=server.writes.length;await click(cardButton(1,'up'));
assert.deepEqual(server.writes.slice(writesBefore).map(write=>JSON.parse(write.body).ordem),[202,102,101]);
assert.deepEqual(server.items.get('20').map(item=>[item.exercicio_id,item.ordem]).sort(),[['71','102'],['72','101'],['73','201']]);
assert.deepEqual(cardNames(),['Remada curvada','Supino reto','Agachamento']);
assert.deepEqual(module.neighbour([{id:'1',ordem:'101'},{id:'2',ordem:'201'}],{id:'1',ordem:'101'},1),null);
assert.equal(module.nextOrdem([{ordem:large}]),'');assert.equal(module.nextOrdem([]),'1');

// 11. INSTRUTOR with instrutorId in /me: actions only on own treinos.
const instrutor={userId:'102',academiaId:academy,perfilId:'3',role:'INSTRUTOR'};
const seedTwo=s=>{s.treino('30','Meu treino','501');s.treino('31','Treino alheio','502');s.treino('32','Sem responsável',null);
  s.items.set('31',[{id:'301',treino_id:'31',exercicio_id:'71',series:'3',repeticoes:'10',descanso_segundos:null,ordem:'1',criado_em:'x'}]);};
await setup({...instrutor,instrutorId:'501'},seedTwo);
assert.equal(e('create-treino').hidden,false);
assert.deepEqual(rowButtons(0).map(button=>button.textContent),['Montar','Editar']);
assert.deepEqual(rowButtons(1).map(button=>button.textContent),['Ver exercícios']);
assert.deepEqual(rowButtons(2).map(button=>button.textContent),['Ver exercícios']);
await click(rowButtons(1)[0]);
assert.equal(e('item-form').hidden,true);assert.equal(cards().length,1);assert.equal(cards()[0].querySelectorAll('button').length,0);
assert.match(e('composicao-info').textContent,/Somente leitura/);
assert.equal(server.writes.length,0);
// Created by the instructor: POST without responsible; server assigns the instructor.
await click(e('composicao-voltar'));await click(e('create-treino'));e('treino-nome').value='Novo do instrutor';await submit('treino-form');
assert.equal(server.writes[0].body,'{"nome":"Novo do instrutor","descricao":null}');assert.equal(e('item-form').hidden,false);
// instrutorId null (no specialization): no actions on any treino.
await setup({...instrutor,instrutorId:null},seedTwo);
assert(rows().every((row,index)=>rowButtons(index).map(button=>button.textContent).join()==='Ver exercícios'));

// 12. INSTRUTOR without instrutorId (current backend): actions everywhere, API answer explained.
await setup(instrutor,seedTwo);
assert.deepEqual(rowButtons(1).map(button=>button.textContent),['Montar','Editar']);
await click(rowButtons(1)[0]);assert.equal(e('item-form').hidden,false);
await addItem('72','3','10','','2');
assert.equal(e('item-form-feedback').textContent,'Você só pode alterar treinos sob sua responsabilidade.');
await click(cardButton(0,'remove'));await click(cardButton(0,'remove'));
assert.equal(e('composicao-feedback').textContent,'Você só pode alterar treinos sob sua responsabilidade.');assert.equal(cards().length,1);
await click(e('composicao-voltar'));await click(rowButtons(1).find(button=>button.textContent==='Editar'));
e('treino-nome').value='Tentativa';await submit('treino-form');
assert.equal(e('treino-form-feedback').textContent,'Você só pode alterar treinos sob sua responsabilidade.');
assert.equal(e('treino-form-panel').hidden,false,'Form stays open');
assert.equal(server.treinos.get('31').nome,'Treino alheio');

// 13. ALUNO and missing role never read; list errors; 401 goes to login; uncertain write.
for(const role of ['ALUNO','UNKNOWN',undefined]){await setup({...admin,role});assert.equal(server.calls.length,0);assert.equal(e('create-treino').hidden,true);}
for(const [status,pattern] of [[403,/Sem permissão/],[500,/servidor/],[0,/conectar/]]){
  e=fixture();server=makeServer(admin);server.fail={match:()=>true,status};globalThis.fetch=async(url,options)=>server.handle(url,options);
  module=await import(moduleURL());module.initTreinos(admin);await module.visitTreinos();await tick();
  assert.equal(e('treinos-error').hidden,false);assert.match(e('treinos-error').textContent,pattern);assert(!e('treinos').textContent.includes('private'));
}
await setup(admin,s=>s.treino('2','A',null));server.fail={match:()=>true,status:401};await click(e('refresh-treinos'));
assert.deepEqual(location.destinations,['/login.html']);assert.equal(e('authenticated-app').hidden,true);
await setup(admin,s=>s.treino('2','A',null));await click(rowButtons(0)[0]);
server.fail={match:(url,method)=>method==='POST',status:500,once:true};await addItem('71','3','10','','1');
assert.match(e('composicao-feedback').textContent,/pode ter sido concluída/);
// XSS: names are text only.
const attack='<img src=x onerror="globalThis.th49=true">';
await setup(admin,s=>{s.treino('2',attack,null);s.catalog[0].nome=attack;s.items.set('2',[{id:'9',treino_id:'2',exercicio_id:'71',series:'1',repeticoes:'1',descanso_segundos:null,ordem:'1',criado_em:'x'}]);});
await click(rowButtons(0)[0]);assert(e('treinos').textContent.includes(attack));
assert.equal(e('treinos').querySelectorAll('img').length,0);assert.equal(globalThis.th49,undefined);

// 14. app.js: Treinos in the menu for ADMIN, GESTOR and INSTRUTOR; ALUNO is redirected.
function nodes(){const result=[];function walk(node){if(typeof node==='string')return;result.push(node);node.children.forEach(walk);}walk(root);return result;}
function enhanceAppFixture(){
  const all=nodes();const hasClass=(node,name)=>(node.attributes.class||'').split(/\s+/).includes(name);
  document.querySelectorAll=selector=>{
    if(selector==='[data-page]')return all.filter(node=>node.dataset.page);
    if(selector==='.admin-context')return all.filter(node=>hasClass(node,'admin-context'));
    if(selector==='.modules-label, .nav-item.unavailable')return all.filter(node=>hasClass(node,'modules-label')||hasClass(node,'nav-item')&&hasClass(node,'unavailable'));
    return [];
  };
  document.querySelector=selector=>document.querySelectorAll(selector)[0]||null;
  const events=new Map();
  window.addEventListener=(name,callback)=>{const entries=events.get(name)||[];entries.push(callback);events.set(name,entries);};
  location.replace=path=>{location.destinations.push(path);if(path.startsWith('#'))location.hash=path;};
  return events;
}
const stub=names=>dataURL(names.map(name=>`export function ${name}(){}`).join('\n'));
async function setupApp(role,hash){
  e=fixture();enhanceAppFixture();location.hash=hash;const order=[];server=makeServer({role});server.treino('2','A',null);
  globalThis.fetch=async(url,options={})=>{
    order.push(url);
    if(url==='/api/auth/me')return response(api.serializeBody({userId:'100',academiaId:academy,perfilId:'1',role}));
    if(url.startsWith('/api/treinos')||url==='/api/exercicios')return server.handle(url,{method:'GET',...options});
    if(url.startsWith('/api/health'))return response('{"status":"ok"}');
    return response('[]');
  };
  const app=(await readFile('public/js/app.js','utf8')).replace("'./api.js'",JSON.stringify(apiURL))
    .replace("'./treinos.js'",JSON.stringify(moduleURL()))
    .replace("'./recomendacoes.js'",JSON.stringify(stub(['initRecomendacoes','visitRecomendacoes','leaveRecomendacoes'])))
    .replace("'./academias.js'",JSON.stringify(stub(['loadAcademias'])))
    .replace("'./alunos.js'",JSON.stringify(stub(['initAlunos','visitAlunos'])))
    .replace("'./instrutores.js'",JSON.stringify(stub(['initInstrutores','visitInstrutores'])))
    .replace("'./planos.js'",JSON.stringify(stub(['initPlanos','visitPlanos','leavePlanos'])))
    .replace("'./matriculas.js'",JSON.stringify(stub(['initMatriculas','visitMatriculas','leaveMatriculas','resetMatriculas'])))
    .replace("'./exercicios.js'",JSON.stringify(stub(['initExercicios','visitExercicios','leaveExercicios'])))
    .replace("'./minhas-matriculas.js'",JSON.stringify(stub(['initMinhasMatriculas','visitMinhasMatriculas','leaveMinhasMatriculas','resetMinhasMatriculas'])))
    .replace("'./meu-treino.js'",JSON.stringify(stub(['initMeuTreino','visitMeuTreino','leaveMeuTreino','resetMeuTreino'])));
  await import(dataURL(app+'\n// app '+sequence++));await tick();
  return order;
}
const link=page=>document.querySelectorAll('[data-page]').find(node=>node.dataset.page===page);
for(const role of ['ADMIN','GESTOR','INSTRUTOR']){
  const order=await setupApp(role,'#treinos');
  assert.equal(e('treinos').hidden,false);assert.equal(link('treinos').hidden,false);assert.equal(link('exercicios').hidden,false);
  assert.equal(document.title,'Treinos | TrainingHub');assert(order.includes('/api/treinos'));assert.equal(rows().length,1);
}
const order=await setupApp('ALUNO','#treinos');
assert.equal(e('treinos').hidden,true);assert.equal(link('treinos').hidden,true);assert.equal(location.hash,'#minhas-matriculas');
assert.equal(order.some(url=>url.startsWith('/api/treinos')||url==='/api/exercicios'),false);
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
        diagnostic = '\n'.join(line if 'data:text/javascript' not in line else '<data URL module>'
                               for line in result.stderr.splitlines())
        raise RuntimeError(diagnostic[:3500] + diagnostic[-1500:])
    report = json.loads(result.stdout)
    print(f"TH-49 JavaScript/DOM: {report['checks']} assertions passed; create, select, add, edit, reorder (manual and by day), "
          "remove, 409/400, ownership with and without instrutorId, errors, XSS and role navigation.", flush=True)
    return report['bodies']


def check_http(bodies):
    env = dict(os.environ)
    env['PATH'] = str(ROOT / 'build') + os.pathsep + env['PATH']
    encoded = subprocess.check_output([str(ROOT / 'build/security-tests/security_tests.exe'), '--fixture-hash'],
                                      env=env, text=True).strip()
    checked = 0
    with tempfile.TemporaryDirectory(prefix='th49-', dir=ROOT / 'build') as temporary:
        directory = Path(temporary)
        database = directory / 'treinos.db'
        with closing(sqlite3.connect(database)) as db:
            for migration in sorted((ROOT / 'migrations').glob('*.sql')):
                db.executescript(migration.read_text(encoding='utf-8'))
            db.execute("INSERT INTO academia(id,nome) VALUES(1,'A')")
            roles = dict(db.execute('SELECT nome,id FROM perfil'))
            for identity, role in ((100, 'Administrador'), (101, 'Instrutor'), (102, 'Instrutor'), (103, 'Aluno')):
                db.execute('INSERT INTO usuario(id,academia_id,perfil_id,nome,email,senha_hash) VALUES(?,1,?,?,?,?)',
                           (identity, roles[role], role, f'u{identity}@example.test', encoded))
            db.executemany('INSERT INTO instrutor(id,usuario_id) VALUES(?,?)', [(501, 101), (502, 102)])
            db.commit()
        with socket.socket() as sock:
            sock.bind(('127.0.0.1', 0))
            port = sock.getsockname()[1]
        config = json.loads((ROOT / 'config.json').read_text(encoding='utf-8'))
        config['listeners'] = [{'address': '127.0.0.1', 'port': port}]
        config['db_clients'][0]['filename'] = database.as_posix()
        config['app']['document_root'] = (ROOT / 'public').as_posix()
        (directory / 'config.json').write_text(json.dumps(config), encoding='utf-8')
        base = f'http://127.0.0.1:{port}'
        with (directory / 'server.log').open('w+b') as log:
            server = subprocess.Popen([str(ROOT / 'build/traininghub.exe')], cwd=directory, env=env,
                                      stdout=log, stderr=log, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
            try:
                for _ in range(100):
                    try:
                        with urllib.request.urlopen(base + '/api/health', timeout=1):
                            break
                    except OSError:
                        assert server.poll() is None
                        time.sleep(.05)
                else:
                    raise RuntimeError('TH-49 server unavailable')
                admin, own, other, student = (login_client(base, 1, f'u{identity}@example.test')
                                              for identity in (100, 101, 102, 103))

                def request(method, path, body=None, status=200, actor=None):
                    nonlocal checked
                    data = body.encode() if isinstance(body, str) else None
                    req = urllib.request.Request(base + path, method=method, data=data,
                                                 headers={'Content-Type': 'application/json'} if data else {})
                    try:
                        result = (actor or admin).open(req, timeout=15)
                    except urllib.error.HTTPError as error:
                        result = error
                    with result:
                        content = result.read()
                        assert result.code == status, (method, path, result.code, status, content)
                        checked += 1
                        return json.loads(content) if content else None

                exercicios = {}
                for nome, grupo in (('Supino reto', 'Peitoral'), ('Remada curvada', 'Costas')):
                    exercicios[nome] = request('POST', '/api/exercicios', json.dumps(
                        {'nome': nome, 'descricao': None, 'grupo_muscular': grupo}), 201)['id']
                # The interface's bodies use the double's exercise IDs 71/72: map them to the real ones.
                def real(body):
                    return body.replace('"exercicio_id":71', f'"exercicio_id":{exercicios["Supino reto"]}') \
                               .replace('"exercicio_id":72', f'"exercicio_id":{exercicios["Remada curvada"]}')

                # ADMIN: the exact bodies produced by the interface are accepted.
                treino = request('POST', '/api/treinos', bodies['createTreino'], 201)
                assert treino['descricao'] is None and treino['responsavel_instrutor_id'] is None
                path = f"/api/treinos/{treino['id']}/exercicios"
                first = request('POST', path, real(bodies['addItem']), 201)
                assert first['descanso_segundos'] is None and first['ordem'] == 1
                second = request('POST', path, real(bodies['putItem']), 201)
                request('POST', path, real(bodies['addItem']), 409)  # same exercise and order: conflict
                # Reorder exactly as the interface does: temporary order, then the swap.
                request('PUT', f"{path}/{first['id']}", real(bodies['addItem']).replace('"ordem":1', '"ordem":3'))
                request('PUT', f"{path}/{second['id']}", real(bodies['moveItem']))
                request('PUT', f"{path}/{first['id']}", real(bodies['addItem']).replace('"ordem":1', '"ordem":2'))
                assert [(item['id'], item['ordem']) for item in request('GET', path)] == [(second['id'], 1), (first['id'], 2)]
                request('DELETE', f"{path}/{first['id']}", status=204)
                request('PUT', f"/api/treinos/{treino['id']}", bodies['putTreino'])
                assert request('PUT', f"/api/treinos/{treino['id']}/status", bodies['status'])['ativo'] is False

                # INSTRUTOR: creates own treino (server assigns 501); writes on another's treino give 404.
                mine = request('POST', '/api/treinos', bodies['createTreino'], 201, own)
                assert mine['responsavel_instrutor_id'] == 501
                request('POST', f"/api/treinos/{mine['id']}/exercicios", real(bodies['addItem']), 201, own)
                request('POST', f"/api/treinos/{mine['id']}/exercicios", real(bodies['addItem']), 404, other)
                request('PUT', f"/api/treinos/{treino['id']}", bodies['putTreino'], 404, own)
                assert len(request('GET', '/api/treinos', actor=other)) == 2
                # /api/auth/me does not carry instrutorId yet (TH-58): the interface uses the fallback.
                me = request('GET', '/api/auth/me', actor=own)
                assert 'instrutorId' not in me or me['instrutorId'] in (501, None)
                # ALUNO has no access.
                request('GET', '/api/treinos', status=403, actor=student)
                request('GET', '/api/exercicios', status=403, actor=student)
                with urllib.request.urlopen(base + '/js/treinos.js') as result:
                    assert result.code == 200 and b'initTreinos' in result.read()
                checked += 1
            finally:
                if server.poll() is None:
                    server.terminate()
                try:
                    server.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    server.kill()
                    server.wait(timeout=5)
    print(f'TH-49 real HTTP: {checked} checks passed; interface bodies accepted, 409, reorder swap, DELETE 204, '
          'instructor ownership 404, student denied.', flush=True)


def run():
    development = ROOT / 'data/traininghub.db'
    existed = development.exists()
    before = hashlib.sha256(development.read_bytes()).digest() if existed else None
    try:
        check_http(check_javascript())
    finally:
        if existed:
            assert hashlib.sha256(development.read_bytes()).digest() == before, 'Development database changed'
        else:
            assert not development.exists(), 'Development database created'
    print('TH-49 development database unchanged.' if existed else 'TH-49 development database remained absent.')


if __name__ == '__main__':
    run()
