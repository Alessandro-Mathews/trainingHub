"""TH-50: student's current Treino area (public/js/meu-treino.js) with the real app.js navigation.

First the real API (temporary database, real sessions) builds the scenarios through the TH-43/44/45/46
endpoints and captures the exact GET /api/me/treino bodies. Then the actual module runs in Node with
the delivered-DOM double and renders those captured bodies plus synthetic edge cases.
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
const real=__REAL__;
const dataURL=source=>'data:text/javascript;base64,'+Buffer.from(source).toString('base64');
const apiURL=dataURL(await readFile('public/js/api.js','utf8'));
const api=await import(apiURL);
const planosURL=dataURL((await readFile('public/js/planos.js','utf8')).replace("'./api.js'",JSON.stringify(apiURL)));
const matriculasURL=dataURL((await readFile('public/js/matriculas.js','utf8')).replace("'./api.js'",JSON.stringify(apiURL))
  .replace("'./planos.js'",JSON.stringify(planosURL)));
const source=(await readFile('public/js/meu-treino.js','utf8')).replace("'./api.js'",JSON.stringify(apiURL))
  .replace("'./matriculas.js'",JSON.stringify(matriculasURL));
let sequence=0;
const moduleURL=()=>dataURL(source+'\n// '+sequence++);
const actor={userId:'103',academiaId:'9007199254740993',perfilId:'4',role:'ALUNO'};
const item=(overrides={})=>({id:'91',exercicio_id:'71',nome:'Supino reto',descricao:null,grupo_muscular:'Peitoral',
  ativo:true,series:'4',repeticoes:'10',descanso_segundos:'60',ordem:'1',...overrides});
const treino=(overrides={})=>({id:'31',nome:'Treino A',descricao:'Foco em força.',ativo:true,
  atribuido_em:'2026-11-30 12:00:00',exercicios:[item()],...overrides});
const wireItem=value=>api.serializeBody(value);
const wire=body=>{
  if(body===null||body.treino===null)return '{"treino":null}';
  const {exercicios,...rest}=body.treino;
  return '{"treino":'+api.serializeBody(rest).slice(0,-1)+',"exercicios":['+exercicios.map(wireItem).join(',')+']}}';
};
const numeric=new Set(['id','exercicio_id','series','repeticoes','descanso_segundos','ordem']);
// Loose encoder for contract violations that serializeBody refuses to emit (small values only).
const loose=value=>JSON.stringify(value,(key,v)=>numeric.has(key)&&typeof v==='string'?Number(v):v);
const response=(value,status=200)=>new Response(value,{status});
''' + MODAL_FIXTURE + r'''
let e,module,calls,body,mode;
async function tick(){for(let index=0;index<8;index++)await new Promise(resolve=>setImmediate(resolve));}
function selfFetch(url,options){
  calls.push(url);
  assert.equal(url,'/api/me/treino');assert.equal(options.method,'GET');
  assert.equal(Object.hasOwn(options,'body'),false);assert.equal(options.credentials,'same-origin');
  if(mode==='network')throw new TypeError('private SQL');
  if(mode==='invalid')return response('{bad');
  if(typeof mode==='number')return response('private SQL',mode);
  return response(typeof body==='string'?body:wire(body));
}
async function setup(initial={treino:treino()},visit=true,identity=actor){
  e=fixture();calls=[];body=initial;mode=null;
  globalThis.fetch=async(url,options)=>selfFetch(url,options);
  module=await import(moduleURL());module.initMeuTreino(identity);
  if(visit)await module.visitMeuTreino();
}
const lists=()=>e('meu-treino-exercicios').querySelectorAll('ul');
const cards=()=>e('meu-treino-exercicios').querySelectorAll('article');
const dayHeadings=()=>e('meu-treino-exercicios').querySelectorAll('h3').filter(node=>/^Dia /.test(node.textContent));
const text=()=>e('meu-treino').textContent;

// 1. Treino with exercises: name, description, assignment date, group, series x reps, rest, position.
await setup();
assert.equal(calls.length,1);assert.equal(e('meu-treino-content').hidden,false);assert.equal(e('meu-treino-state').hidden,true);
assert.equal(e('meu-treino-name').textContent,'Treino A');
assert.match(e('meu-treino-summary').textContent,/Foco em força\./);
assert.match(e('meu-treino-summary').textContent,/Atribuído em 30\/11\/2026 12:00:00 UTC/);
assert.equal(cards().length,1);assert.match(cards()[0].textContent,/Supino reto/);
assert.match(cards()[0].textContent,/Grupo muscularPeitoral/);assert.match(cards()[0].textContent,/Séries × repetições4 × 10/);
assert.match(cards()[0].textContent,/Descanso60 s/);assert.match(cards()[0].textContent,/1º de 1/);
assert.equal(e('meu-treino-count').textContent,'1 exercício');
assert.equal(cards()[0].querySelectorAll('select, form').length,0);
assert.deepEqual(cards()[0].querySelectorAll('input').length,0,'TH-66: no checkbox; "Marcar como feito" is a button');
assert.deepEqual(cards()[0].querySelectorAll('button').map(node=>node.textContent),['Iniciar descanso','Concluir série 1 de 4','Marcar como feito']);
assert.equal(e('meu-treino-panel').getAttribute('aria-busy'),'false');
// No internal IDs (treino, item, exercicio) appear anywhere in the area.
assert(!/\b(31|91|71)\b/.test(e('meu-treino').textContent));

// 2. Simple list (some ordem < 101): one list, ascending ordem, sequential positions, gaps allowed.
await setup({treino:treino({exercicios:[item({id:'92',nome:'Remada',ordem:'2',grupo_muscular:'Costas'}),
  item({id:'93',nome:'Agachamento',ordem:'150',grupo_muscular:'Quadríceps'}),item({id:'91',ordem:'1'})]})});
assert.equal(lists().length,1);assert.equal(dayHeadings().length,0);
assert.deepEqual(cards().map(card=>card.querySelectorAll('h3')[0].textContent),['Supino reto','Remada','Agachamento']);
assert.deepEqual(cards().map(card=>card.querySelectorAll('span')[0].textContent),['1º de 3','2º de 3','3º de 3']);
assert.equal(lists()[0].getAttribute('aria-label'),'Exercícios na ordem de execução');
assert.equal(e('meu-treino-count').textContent,'3 exercícios');

// 3. Day grouping (all ordem >= 101): Dia = ordem / 100, ordered inside each day.
await setup({treino:treino({exercicios:[item({id:'95',nome:'D2-1',ordem:'201'}),item({id:'94',nome:'D1-2',ordem:'102'}),
  item({id:'93',nome:'D1-1',ordem:'101'}),item({id:'96',nome:'D3-1',ordem:'305'}),item({id:'97',nome:'D2-2',ordem:'210'})]})});
assert.deepEqual(dayHeadings().map(node=>node.textContent),['Dia 1','Dia 2','Dia 3']);
assert.equal(lists().length,3);
assert.deepEqual(lists().map(list=>list.querySelectorAll('h4').map(node=>node.textContent)),[['D1-1','D1-2'],['D2-1','D2-2'],['D3-1']]);
// TH-66: decorative icons (clock on the rest button, play on "Vídeo", check on "Marcar como feito"); the position badges are the other spans.
const icons=lists()[1].querySelectorAll('span').filter(node=>node.getAttribute('aria-hidden')==='true');
assert(icons.length>0);assert(icons.every(node=>['th-icon icon-relogio','th-icon icon-play','th-icon icon-check'].includes(node.className)&&node.textContent===''));
assert(icons.some(node=>node.className==='th-icon icon-relogio'));
assert.deepEqual(lists()[1].querySelectorAll('span').filter(node=>node.getAttribute('aria-hidden')!=='true').map(node=>node.textContent),['1º de 2','2º de 2']);
assert.equal(lists()[0].getAttribute('aria-label'),'Exercícios do dia 1');
// One ordem below 101 turns the whole treino into a simple list.
await setup({treino:treino({exercicios:[item({id:'93',ordem:'100'}),item({id:'94',nome:'x',ordem:'101'})]})});
assert.equal(dayHeadings().length,0);assert.equal(lists().length,1);
// Exact int64 ordem/day above 2^53 without rounding.
await setup({treino:treino({exercicios:[item({id:'9223372036854775807',exercicio_id:'9223372036854775807',
  ordem:'9223372036854775807',series:'9007199254740993',repeticoes:'9223372036854775807',descanso_segundos:'9007199254740993'})]})});
assert.deepEqual(dayHeadings().map(node=>node.textContent),['Dia 92233720368547758']);
assert.match(cards()[0].textContent,/9007199254740993 × 9223372036854775807/);assert.match(cards()[0].textContent,/9007199254740993 s/);
assert.deepEqual(module.groupExercicios([item({ordem:'9007199254740993'}),item({id:'2',ordem:'9007199254740992'})]).map(group=>group.dia),
  ['90071992547409']);
assert.deepEqual(module.groupExercicios([]),[{dia:null,items:[]}]);

// 4. Descanso null hides the field; zero is "Sem descanso".
await setup({treino:treino({exercicios:[item({descanso_segundos:null}),item({id:'92',nome:'Zero',ordem:'2',descanso_segundos:'0'})]})});
assert.doesNotMatch(cards()[0].textContent,/Descanso/);assert.equal(cards()[0].querySelectorAll('dt').length,2);
assert.match(cards()[1].textContent,/DescansoSem descanso/);assert.equal(cards()[1].querySelectorAll('dt').length,3);

// 5. No treino and empty treino.
await setup({treino:null});
assert.equal(e('meu-treino-content').hidden,true);assert.equal(e('meu-treino-state').hidden,false);
assert.match(e('meu-treino-state').textContent,/ainda não tem um treino atribuído/);assert.equal(e('meu-treino-count').textContent,'Sem treino');
assert.equal(cards().length,0);assert.equal(e('meu-treino-error').hidden,true);
await setup({treino:treino({exercicios:[],descricao:null})});
assert.equal(e('meu-treino-content').hidden,false);assert.match(e('meu-treino-exercicios').textContent,/ainda não tem exercícios/);
assert.equal(e('meu-treino-count').textContent,'0 exercícios');assert.doesNotMatch(e('meu-treino-summary').textContent,/Foco/);

// 6. Inactive treino and inactive exercise stay visible with a discreet notice.
await setup({treino:treino({ativo:false,exercicios:[item({ativo:false})]})});
assert.match(e('meu-treino-summary').textContent,/desativado pela academia, mas continua atribuído/);
assert.equal(cards().length,1);assert.match(cards()[0].textContent,/Exercício desativado no catálogo/);
await setup();assert.doesNotMatch(text(),/desativado/);

// 7. Only ALUNO reads; other roles never call the API.
for(const role of ['ADMIN','GESTOR','INSTRUTOR','UNKNOWN',undefined]){
  await setup({treino:treino()},true,{...actor,role});assert.equal(calls.length,0);assert.equal(e('refresh-meu-treino').disabled,true);
}

// 8. Errors: 401 to login, others show a message and retry; private details never rendered.
for(const failure of [400,401,403,404,500,502,'network','invalid']){
  await setup();mode=failure;await e('refresh-meu-treino').fire('click');
  assert.equal(cards().length,0);assert.equal(e('meu-treino-content').hidden,true);assert(!root.textContent.includes('private SQL'));
  if(failure===401){assert.deepEqual(location.destinations,['/login.html']);assert.equal(e('authenticated-app').hidden,true);continue;}
  assert.equal(e('meu-treino-error').hidden,false);
  if(failure===403)assert.match(e('meu-treino-error-title').textContent,/Área indisponível/);
  if(failure===404)assert.match(e('meu-treino-error-title').textContent,/Cadastro de aluno indisponível/);
  if(failure===500)assert.match(e('meu-treino-error-message').textContent,/servidor/);
  mode=null;await e('retry-meu-treino').fire('click');assert.equal(e('meu-treino-error').hidden,true);assert.equal(cards().length,1);
}
// Contract violations are 502 ("Resposta incompatível").
for(const invalid of ['null','[]','{}','{"treino":null,"x":1}',
  wire({treino:treino({extra:1})}),wire({treino:treino({atribuido_em:'2026-02-30 00:00:00'})}),
  loose({treino:treino({exercicios:[item({series:'0'})]})}),loose({treino:treino({exercicios:[item({ordem:'-1'})]})}),
  wire({treino:treino({exercicios:[item(),item({nome:'dup ordem',id:'92'})]})}),
  wire({treino:treino({exercicios:[item(),item({ordem:'2'})]})}),
  loose({treino:treino({exercicios:[item({descanso_segundos:'-5'})]})}),
  wire({treino:treino({exercicios:[{...item(),extra:true}]})})]){
  await setup(invalid);assert.equal(e('meu-treino-error').hidden,false,invalid);
  assert.match(e('meu-treino-error-message').textContent,/Resposta incompatível/);
}

// 9. Stale reads never overwrite the newest one; leave/reset clear the area.
await setup({treino:null},false);let releaseOld;let reads=0;
globalThis.fetch=(url,options)=>{selfFetch(url,options);return new Promise(resolve=>{
  if(reads++===0)releaseOld=()=>resolve(response(wire({treino:treino({nome:'stale'})})));
  else resolve(response(wire({treino:treino({nome:'newest'})})));});};
const old=module.loadMeuTreino();await module.loadMeuTreino();releaseOld();await old;
assert.equal(e('meu-treino-name').textContent,'newest');
module.leaveMeuTreino();assert.equal(cards().length,0);assert.equal(e('meu-treino-content').hidden,true);
module.resetMeuTreino();assert.equal(e('refresh-meu-treino').disabled,true);

// 10. XSS: text only.
const attack='<img src=x onerror="globalThis.th50=true"><script>globalThis.th50=true</script>';
await setup({treino:treino({nome:attack,descricao:attack,exercicios:[item({nome:attack,descricao:attack,grupo_muscular:attack})]})});
assert(text().includes(attack));assert.equal(e('meu-treino').querySelectorAll('img, script').length,0);assert.equal(globalThis.th50,undefined);

// 11. Bodies captured from the real server are accepted and rendered.
for(const [name,raw] of Object.entries(real)){
  await setup(raw);assert.equal(e('meu-treino-error').hidden,true,name);
  if(name==='none')assert.match(e('meu-treino-state').textContent,/ainda não tem um treino/);
  if(name==='empty')assert.match(e('meu-treino-exercicios').textContent,/ainda não tem exercícios/);
  if(name==='days'){
    assert.deepEqual(dayHeadings().map(node=>node.textContent),['Dia 1','Dia 2']);
    assert.deepEqual(lists().map(list=>list.querySelectorAll('h4').map(node=>node.textContent)),[['Supino TH50','Remada TH50'],['Agachamento TH50']]);
    assert.doesNotMatch(cards()[1].textContent,/Descanso/);assert.match(cards()[0].textContent,/Descanso90 s/);
  }
  if(name==='simple'){assert.equal(dayHeadings().length,0);assert.equal(cards().length,2);}
  if(name==='inactive'){assert.match(e('meu-treino-summary').textContent,/desativado pela academia/);
    assert.match(cards()[0].textContent,/Exercício desativado/);}
}

// 13. TH-65 rest timer, driven by a simulated clock (Date.now, setInterval) and feature doubles.
const clock={now:1_000_000,intervals:new Map(),next:1};
const nativeNow=Date.now,nativeSetInterval=globalThis.setInterval,nativeClearInterval=globalThis.clearInterval;
const nativeNavigator=Object.getOwnPropertyDescriptor(globalThis,'navigator');
Date.now=()=>clock.now;
globalThis.setInterval=(callback,ms)=>{assert.equal(ms,250);const id=clock.next++;clock.intervals.set(id,callback);return id;};
globalThis.clearInterval=id=>{clock.intervals.delete(id);};
const runIntervals=()=>{for(const callback of [...clock.intervals.values()])callback();};
// Foreground: one tick every 250 ms. Background: the browser skips ticks, then one late tick.
const advance=ms=>{const end=clock.now+ms;while(clock.now<end){clock.now=Math.min(end,clock.now+250);runIntervals();}};
const jump=ms=>{clock.now+=ms;runIntervals();};
const setNavigator=value=>Object.defineProperty(globalThis,'navigator',{value,configurable:true,writable:true});
let vibrations,beeps,audioContexts;
class FakeAudio{
  constructor(){audioContexts++;this.state='suspended';this.currentTime=5;this.destination={};}
  resume(){this.state='running';return Promise.resolve();}
  createOscillator(){const oscillator={type:'',frequency:{value:0},connect(){},start(){beeps.push(oscillator.frequency.value);},
    stop(at){assert(at>5&&at<=5.5);}};return oscillator;}
  createGain(){return {gain:{value:1},connect(){}};}
}
function supported(){vibrations=[];beeps=[];audioContexts=0;setNavigator({vibrate:ms=>{vibrations.push(ms);return true;}});globalThis.AudioContext=FakeAudio;}
const timerBox=()=>e('descanso-timer'),display=()=>e('descanso-timer-display').textContent;
const status=()=>e('descanso-timer-status').textContent,alertText=()=>e('descanso-timer-alert').textContent;
const toggle=()=>e('descanso-timer-toggle');
const startButtons=()=>cards().map(card=>card.querySelectorAll('button').find(node=>String(node.className).includes('meu-treino-descanso'))??null);
supported();
await setup({treino:treino({exercicios:[item({descanso_segundos:'90'}),item({id:'92',nome:'Remada',ordem:'2',descanso_segundos:'45'}),
  item({id:'93',nome:'Prancha',ordem:'3',descanso_segundos:'0'}),item({id:'94',nome:'Rosca',ordem:'4',descanso_segundos:null})]})});
// Button only when descanso_segundos > 0.
assert.deepEqual(startButtons().map(node=>node?.textContent??null),['Iniciar descanso','Iniciar descanso',null,null]);
assert.equal(startButtons()[0].getAttribute('aria-label'),'Iniciar descanso de 90 segundos: Supino reto');
assert.equal(startButtons()[0].type,'button');
assert.equal(timerBox().hidden,true);assert.equal(clock.intervals.size,0);
assert.equal(e('descanso-timer-display').getAttribute('role'),'timer');
assert.equal(e('descanso-timer-status').getAttribute('aria-live'),'polite');assert.equal(e('descanso-timer-alert').getAttribute('role'),'alert');
assert.equal(module.formatTimer(0),'00:00');assert.equal(module.formatTimer(59),'00:59');assert.equal(module.formatTimer(600),'10:00');
assert.equal(module.formatTimer(6000),'100:00');
// Start: mm:ss, focus on the main button, announcement, a single interval; nothing goes to the server.
await startButtons()[0].fire('click');
assert.equal(timerBox().hidden,false);assert.equal(display(),'01:30');assert.equal(e('descanso-timer-exercicio').textContent,'Supino reto');
assert.equal(document.activeElement,toggle());assert.equal(toggle().textContent,'Pausar');assert.equal(clock.intervals.size,1);
assert.equal(status(),'Descanso de 1 minuto e 30 segundos iniciado: Supino reto.');assert.equal(alertText(),'');
assert.equal(audioContexts,1);assert.equal(calls.length,1);
advance(1000);assert.equal(display(),'01:29');
// TH-66: próximo exercício da lista e anel de progresso (stroke-dashoffset em %, decorativo).
assert.equal(e('descanso-timer-proximo').textContent,'A seguir: Remada');
assert.equal(e('descanso-timer-ring').getAttribute('stroke-dashoffset'),'1.1');
assert.equal(e('descanso-timer-ring').parent.getAttribute('aria-hidden'),'true');
advance(29000);assert.equal(display(),'01:00');assert.equal(status(),'Restam 1 minuto.');
// Background tab: 20 s without ticks; the next tick uses the end instant, no accumulated delay.
jump(20000);assert.equal(display(),'00:40');
// Pause and resume: time frozen while paused.
await toggle().fire('click');
assert.equal(toggle().textContent,'Retomar');assert.equal(toggle().getAttribute('aria-label'),'Retomar descanso');
assert.equal(clock.intervals.size,0);assert.equal(status(),'Descanso pausado. Restam 40 segundos.');
clock.now+=60000;runIntervals();assert.equal(display(),'00:40');
await toggle().fire('click');
assert.equal(toggle().textContent,'Pausar');assert.equal(clock.intervals.size,1);assert.equal(status(),'Descanso retomado. Restam 40 segundos.');
// TH-66: retomar não reinicia o anel; ele segue proporcional à duração original (40 de 90 s).
assert.equal(e('descanso-timer-ring').getAttribute('stroke-dashoffset'),'55.6');
advance(10000);assert.equal(display(),'00:30');assert.equal(status(),'Restam 30 segundos.');
// Restart: back to the full duration, focus on the main button.
document.activeElement=null;await e('descanso-timer-restart').fire('click');
assert.equal(display(),'01:30');assert.equal(document.activeElement,toggle());assert.equal(clock.intervals.size,1);
assert.equal(status(),'Descanso reiniciado: 1 minuto e 30 segundos.');assert.equal(audioContexts,1);
// Reaching zero: visual notice, one vibration, one beep, interval stopped.
advance(89000);assert.equal(display(),'00:01');assert.equal(e('descanso-timer-ring').getAttribute('stroke-dashoffset'),'98.9');assert.equal(alertText(),'');assert.deepEqual(vibrations,[]);
// TH-66: tique curto (660 Hz) em cada um dos 3 últimos segundos, uma vez por segundo.
assert.deepEqual(beeps,[660,660,660]);
advance(1000);
assert.equal(display(),'00:00');assert.equal(alertText(),'Descanso concluído: Supino reto. Hora da próxima série.');
assert.equal(e('descanso-timer-ring').getAttribute('stroke-dashoffset'),'100');
assert.deepEqual(vibrations,[200]);assert.deepEqual(beeps,[660,660,660,880]);assert.equal(clock.intervals.size,0);
assert.equal(toggle().textContent,'Repetir descanso');assert.equal(timerBox().hidden,false);
advance(5000);assert.deepEqual(vibrations,[200]);assert.deepEqual(beeps,[660,660,660,880]);
// Main button after zero repeats the rest.
await toggle().fire('click');assert.equal(display(),'01:30');assert.equal(alertText(),'');assert.equal(clock.intervals.size,1);
// Pausing exactly at the end finishes instead of freezing at 00:00.
clock.now+=90000;await toggle().fire('click');assert.equal(alertText(),'Descanso concluído: Supino reto. Hora da próxima série.');
assert.equal(clock.intervals.size,0);assert.equal(vibrations.length,2);
// Starting another timer replaces the current one (one active timer, one interval).
await startButtons()[0].fire('click');advance(5000);
await startButtons()[1].fire('click');
assert.equal(clock.intervals.size,1);assert.equal(e('descanso-timer-exercicio').textContent,'Remada');assert.equal(display(),'00:45');
assert.equal(alertText(),'');advance(45000);assert.match(alertText(),/Descanso concluído: Remada\./);assert.equal(vibrations.length,3);
// Close: hidden, interval stopped, focus back to the card button that opened it.
await startButtons()[1].fire('click');await e('descanso-timer-close').fire('click');
assert.equal(timerBox().hidden,true);assert.equal(clock.intervals.size,0);assert.equal(document.activeElement,startButtons()[1]);
assert.equal(status(),'');advance(60000);assert.equal(vibrations.length,3);
// TH-66: −30 s / +30 s move the end instant (or the paused remainder), clamped to [0, 1 h].
{
  const minus=()=>e('descanso-timer-minus'),plus=()=>e('descanso-timer-plus');
  // Accessible name starts with the visible label (WCAG 2.5.3).
  assert.equal(minus().textContent,'−30 s');assert.equal(minus().getAttribute('aria-label'),'−30 s: diminuir o descanso');
  assert.equal(plus().textContent,'+30 s');assert.equal(plus().getAttribute('aria-label'),'+30 s: aumentar o descanso');
  assert.equal(minus().type,'button');assert.equal(plus().type,'button');
  // Running: +30 s / −30 s shift the end; the countdown keeps going from the new end.
  await startButtons()[0].fire('click');advance(10000);assert.equal(display(),'01:20');
  await plus().fire('click');assert.equal(display(),'01:50');assert.equal(status(),'Descanso ajustado. Restam 1 minuto e 50 segundos.');
  assert.equal(clock.intervals.size,1);advance(1000);assert.equal(display(),'01:49');
  await minus().fire('click');assert.equal(display(),'01:19');assert.equal(status(),'Descanso ajustado. Restam 1 minuto e 19 segundos.');
  jump(9000);assert.equal(display(),'01:10');
  // Paused: adjusts the frozen remainder; time stays frozen until resumed.
  await toggle().fire('click');await minus().fire('click');assert.equal(display(),'00:40');assert.equal(clock.intervals.size,0);
  clock.now+=60000;runIntervals();assert.equal(display(),'00:40');
  await plus().fire('click');assert.equal(display(),'01:10');assert.equal(toggle().textContent,'Retomar');
  await toggle().fire('click');advance(1000);assert.equal(display(),'01:09');
  // Restart still uses the exercise's own rest, not the adjusted one.
  await e('descanso-timer-restart').fire('click');assert.equal(display(),'01:30');
  // Lower bound: never below 00:00; reaching it finishes the rest (notice, vibration, interval stopped).
  const before=vibrations.length;
  await startButtons()[1].fire('click');await minus().fire('click');assert.equal(display(),'00:15');
  assert.equal(minus().disabled,false);minus().focus();await minus().fire('click');
  assert.equal(display(),'00:00');assert.match(alertText(),/Descanso concluído: Remada\./);
  assert.equal(clock.intervals.size,0);assert.equal(vibrations.length,before+1);assert.equal(minus().disabled,true);
  // The focused button got disabled: focus moved to the main button instead of falling to <body>.
  assert.equal(document.activeElement,toggle());
  await minus().fire('click');assert.equal(display(),'00:00');assert.equal(vibrations.length,before+1);
  // +30 s after the end starts a 30 s rest.
  await plus().fire('click');assert.equal(display(),'00:30');assert.equal(alertText(),'');assert.equal(clock.intervals.size,1);
  assert.equal(status(),'Descanso estendido. Restam 30 segundos.');assert.equal(minus().disabled,false);
  advance(30000);assert.match(alertText(),/Descanso concluído: Remada\./);
  // Paused down to zero also finishes instead of freezing at 00:00.
  await startButtons()[1].fire('click');await toggle().fire('click');await minus().fire('click');await minus().fire('click');
  assert.equal(display(),'00:00');assert.match(alertText(),/Descanso concluído/);assert.equal(clock.intervals.size,0);
  // Upper bound: never above 60:00; +30 s is disabled there and a stray click changes nothing.
  await startButtons()[0].fire('click');
  plus().focus();for(let index=0;index<120;index++)await plus().fire('click');
  assert.equal(display(),'60:00');assert.equal(plus().disabled,true);assert.equal(status(),'Descanso ajustado. Restam 60 minutos.');
  assert.equal(document.activeElement,toggle());
  await plus().fire('click');assert.equal(display(),'60:00');
  advance(1000);assert.equal(display(),'59:59');assert.equal(plus().disabled,false);
  await e('descanso-timer-close').fire('click');assert.equal(clock.intervals.size,0);
}
// Leaving the area closes a running timer.
await startButtons()[0].fire('click');module.leaveMeuTreino();assert.equal(timerBox().hidden,true);assert.equal(clock.intervals.size,0);
// The refresh keeps a running timer; the server is never told about it.
await module.visitMeuTreino();assert.equal(cards().length,4);
await startButtons()[0].fire('click');await e('refresh-meu-treino').fire('click');
assert.equal(timerBox().hidden,false);assert.equal(clock.intervals.size,1);assert(calls.every(url=>url==='/api/me/treino'));
// No vibration or audio support: visual notice only, no error.
for(const variant of ['missing','throwing']){
  vibrations=[];beeps=[];
  if(variant==='missing'){setNavigator({});delete globalThis.AudioContext;}
  else{setNavigator({vibrate(){throw new Error('blocked');}});globalThis.AudioContext=class{constructor(){throw new Error('blocked');}};}
  await setup({treino:treino({exercicios:[item({descanso_segundos:'3'})]})});
  await startButtons()[0].fire('click');assert.equal(display(),'00:03');
  advance(3000);assert.equal(alertText(),'Descanso concluído: Supino reto. Hora da próxima série.');assert.deepEqual(beeps,[]);
}
setNavigator(undefined);
await setup({treino:treino({exercicios:[item({descanso_segundos:'2'})]})});
await startButtons()[0].fire('click');advance(2000);assert.match(alertText(),/Descanso concluído/);
// Audio context present but the oscillator fails: still the visual notice.
supported();globalThis.AudioContext=class extends FakeAudio{createOscillator(){throw new Error('no oscillator');}};
await setup({treino:treino({exercicios:[item({descanso_segundos:'1'})]})});
await startButtons()[0].fire('click');advance(1000);assert.match(alertText(),/Descanso concluído/);assert.deepEqual(vibrations,[200]);
module.leaveMeuTreino();
Date.now=nativeNow;globalThis.setInterval=nativeSetInterval;globalThis.clearInterval=nativeClearInterval;delete globalThis.AudioContext;
if(nativeNavigator)Object.defineProperty(globalThis,'navigator',nativeNavigator);

// 14. TH-67 daily checklist (localStorage per user + treino + local date) and execution links.
class FakeStorage{
  constructor(entries={}){this.map=new Map(Object.entries(entries));this.writes=0;}
  get length(){return this.map.size;}key(index){return [...this.map.keys()][index]??null;}
  getItem(key){return this.map.has(key)?this.map.get(key):null;}
  setItem(key,value){this.writes++;this.map.set(key,String(value));}removeItem(key){this.map.delete(key);}
}
const nativeStorage=Object.getOwnPropertyDescriptor(globalThis,'localStorage');
const setStorage=value=>Object.defineProperty(globalThis,'localStorage',{value,configurable:true,writable:true});
const day=module.hoje();assert.match(day,/^\d{4}-\d{2}-\d{2}$/);
assert.equal(module.hoje(new Date(2026,11,3,23,59)),'2026-12-03');
const key=module.checklistKey('103','31');assert.equal(key,`traininghub:meu-treino:103:31:${day}`);
// TH-66: "Marcar como feito" is a toggle button (aria-pressed) instead of a checkbox.
const boxes=()=>cards().map(card=>card.querySelectorAll('button').find(node=>node.dataset.item));
const pressed=box=>box.getAttribute('aria-pressed')==='true';
const progress=()=>e('meu-treino-progresso').textContent;
const twoItems={treino:treino({exercicios:[item(),item({id:'92',nome:'Remada',ordem:'2'})]})};
let store=new FakeStorage({'traininghub:meu-treino:103:31:2000-01-01':'{"feitos":["91"],"concluido":true}',
  'traininghub:meu-treino:999:31:2000-01-01':'{"feitos":[],"concluido":false}'});
setStorage(store);
await setup(twoItems);
assert.equal(e('meu-treino-checklist').hidden,false);assert.equal(progress(),'0 de 2 exercícios feitos hoje.');
assert.equal(e('meu-treino-concluir').textContent,'Concluir treino do dia');
assert.match(e('meu-treino-armazenamento').textContent,/salvo neste dispositivo/);
assert.deepEqual(boxes().map(box=>[pressed(box),box.disabled]),[[false,false],[false,false]]);
assert.deepEqual(boxes().map(box=>box.textContent),['Marcar como feito','Marcar como feito']);
assert.equal(boxes()[0].getAttribute('aria-describedby'),'meu-treino-item-91');assert.equal(e('meu-treino-item-91').textContent,'Supino reto');
// A previous day of the same user is discarded; another user's data is untouched.
assert.equal(store.getItem('traininghub:meu-treino:103:31:2000-01-01'),null);
assert.notEqual(store.getItem('traininghub:meu-treino:999:31:2000-01-01'),null);
await boxes()[0].fire('click');
assert.equal(progress(),'1 de 2 exercícios feitos hoje.');assert.deepEqual(JSON.parse(store.getItem(key)),{feitos:['91'],concluido:false});
assert.equal(pressed(boxes()[0]),true);assert.equal(boxes()[0].textContent,'Feito ✓');
await boxes()[0].fire('click');assert.equal(progress(),'0 de 2 exercícios feitos hoje.');await boxes()[0].fire('click');
assert.equal(e('meu-treino-celebracao').hidden,true);
await e('meu-treino-concluir').fire('click');
assert.equal(progress(),'Treino do dia concluído: 1 de 2 exercícios marcados.');assert.equal(e('meu-treino-concluir').textContent,'Reabrir treino do dia');
assert.equal(e('meu-treino-celebracao').hidden,false,'Celebration on completion');assert.equal(e('meu-treino-celebracao').getAttribute('aria-hidden'),'true');
assert.match(e('meu-treino-celebracao').textContent,/Treino do dia concluído!/);assert.equal(e('meu-treino-dias').hidden,true,'Simple list: no day chips');
assert.deepEqual(boxes().map(box=>box.disabled),[true,true]);assert.equal(document.activeElement,e('meu-treino-progresso'));
assert.equal(calls.length,1,'Checklist never calls the server');
// Same day, new visit: state restored from this device; unknown or invalid IDs ignored.
store.setItem(key,'{"feitos":["91","555",7],"concluido":true}');
await setup(twoItems);assert.deepEqual(boxes().map(box=>[pressed(box),box.disabled]),[[true,true],[false,true]]);
assert.equal(progress(),'Treino do dia concluído: 1 de 2 exercícios marcados.');
await e('meu-treino-concluir').fire('click');assert.equal(boxes()[1].disabled,false);
// Another treino or user has its own key.
await setup({treino:treino({id:'32'})});assert.equal(progress(),'0 de 1 exercício feito hoje.');
// Page open past midnight: the next action starts the new day empty.
await setup(twoItems);const realNow=Date.now;Date.now=()=>realNow()+86400000;
await boxes()[1].fire('click');
assert.equal(progress(),'1 de 2 exercícios feitos hoje.');
assert.deepEqual(JSON.parse(store.getItem(module.checklistKey('103','31',module.hoje()))),{feitos:['92'],concluido:false});
Date.now=realNow;
// Storage unavailable, throwing or corrupted: memory only, with the note; no error.
for(const broken of [undefined,{get length(){throw new Error('denied');},getItem(){throw new Error('denied');},setItem(){throw new Error('denied');}},
  Object.assign(new FakeStorage(),{setItem(){throw new Error('QuotaExceededError');}})]){
  setStorage(broken);await setup(twoItems);
  await boxes()[0].fire('click');assert.equal(progress(),'1 de 2 exercícios feitos hoje.');
  assert.match(e('meu-treino-armazenamento').textContent,/vale só enquanto esta página estiver aberta/);
}
// Corrupted entry: ignored on read, overwritten by the next valid save.
setStorage(store=new FakeStorage({[key]:'{bad'}));await setup(twoItems);
assert.match(e('meu-treino-armazenamento').textContent,/vale só enquanto/);
await boxes()[0].fire('click');assert.match(e('meu-treino-armazenamento').textContent,/salvo neste dispositivo/);
assert.deepEqual(JSON.parse(store.getItem(key)),{feitos:['91'],concluido:false});
// Empty treino and no treino: no checklist. The rest timer keeps working with the checklist.
setStorage(new FakeStorage());
await setup({treino:treino({exercicios:[]})});assert.equal(e('meu-treino-checklist').hidden,true);
await setup({treino:null});assert.equal(e('meu-treino-checklist').hidden,true);
await setup(twoItems);await startButtons()[0].fire('click');await boxes()[0].fire('click');
assert.equal(timerBox().hidden,false);assert.equal(progress(),'1 de 2 exercícios feitos hoje.');module.leaveMeuTreino();
assert.equal(e('meu-treino-checklist').hidden,true);
// TH-66: contador de séries. "Concluir série" inicia o descanso com o rótulo da série; a última marca o
// exercício como feito. Sem descanso, só conta. Desmarcar zera as séries; dia concluído desabilita.
{
  setStorage(store=new FakeStorage());
  await setup({treino:treino({exercicios:[item({series:'2',descanso_segundos:'30'}),item({id:'92',nome:'Remada',ordem:'2',series:'1',descanso_segundos:null})]})});
  const serieBtn=i=>cards()[i].querySelectorAll('button').find(node=>String(node.className).includes('meu-treino-serie'));
  assert.equal(serieBtn(0).textContent,'Concluir série 1 de 2');assert.equal(serieBtn(0).type,'button');
  await serieBtn(0).fire('click');
  assert.equal(timerBox().hidden,false);assert.equal(display(),'00:30');
  assert.equal(e('descanso-timer-serie').textContent,'Série 1 de 2 concluída · próxima: 2');
  assert.equal(status(),'Série 1 de 2 concluída · próxima: 2. Descanso de 30 segundos iniciado: Supino reto.');
  assert.equal(serieBtn(0).getAttribute('aria-describedby'),'meu-treino-item-91');
  assert.equal(serieBtn(0).textContent,'Concluir série 2 de 2');assert.equal(pressed(boxes()[0]),false);
  assert.equal(progress(),'0 de 2 exercícios feitos hoje.');
  await serieBtn(0).fire('click');
  assert.equal(e('descanso-timer-serie').textContent,'Série 2 de 2 concluída · exercício feito');
  assert.equal(pressed(boxes()[0]),true);assert.equal(serieBtn(0).textContent,'2 de 2 séries');assert.equal(serieBtn(0).disabled,true);
  assert.equal(progress(),'1 de 2 exercícios feitos hoje.');
  // The series button is now disabled: closing the timer returns focus to "Feito ✓" of the same card.
  await e('descanso-timer-close').fire('click');assert.equal(document.activeElement,boxes()[0]);
  // Unmarking restarts the count.
  await boxes()[0].fire('click');assert.equal(serieBtn(0).textContent,'Concluir série 1 de 2');assert.equal(serieBtn(0).disabled,false);
  // Marking done directly counts every series; unmarking goes back to the first.
  await boxes()[0].fire('click');assert.equal(serieBtn(0).textContent,'2 de 2 séries');assert.equal(serieBtn(0).disabled,true);
  await boxes()[0].fire('click');assert.equal(serieBtn(0).textContent,'Concluir série 1 de 2');
  // Without rest: marks done, leaves the timer alone and moves focus to "Feito ✓".
  await e('descanso-timer-close').fire('click');
  await serieBtn(1).fire('click');assert.equal(timerBox().hidden,true);assert.equal(pressed(boxes()[1]),true);
  assert.equal(document.activeElement,boxes()[1]);
  // Page open past midnight: yesterday's series do not count today.
  {
    await setup({treino:treino({exercicios:[item({series:'2',descanso_segundos:null})]})});
    await serieBtn(0).fire('click');assert.equal(serieBtn(0).textContent,'Concluir série 2 de 2');
    const realNow=Date.now;Date.now=()=>realNow()+86400000;
    await serieBtn(0).fire('click');assert.equal(pressed(boxes()[0]),false,'One series today is not the whole exercise');
    assert.equal(serieBtn(0).textContent,'Concluir série 2 de 2');Date.now=realNow;
    await setup({treino:treino({exercicios:[item({series:'2',descanso_segundos:'30'}),item({id:'92',nome:'Remada',ordem:'2',series:'1',descanso_segundos:null})]})});
    await serieBtn(1).fire('click');
  }
  // Concluded day: the series buttons are locked.
  await e('meu-treino-concluir').fire('click');assert.deepEqual([0,1].map(i=>serieBtn(i).disabled),[true,true]);
  assert.equal(calls.length,1,'Series never call the server');module.leaveMeuTreino();
}
// TH-66: treino dividido por dias. Progresso, checklist e "Concluir" valem só para o dia escolhido
// (chips "Dia 1 · Dia 2 · Dia 3"); os outros dias ficam recolhidos. Padrão: dia seguinte ao último concluído.
{
  setStorage(store=new FakeStorage());
  const split={treino:treino({exercicios:[item({id:'93',nome:'D1-1',ordem:'101'}),item({id:'94',nome:'D1-2',ordem:'102'}),
    item({id:'95',nome:'D2-1',ordem:'201'}),item({id:'96',nome:'D3-1',ordem:'301'}),item({id:'97',nome:'D3-2',ordem:'302'})]})};
  const chips=()=>e('meu-treino-dias').querySelectorAll('button');
  const chipState=()=>chips().map(chip=>[chip.textContent,chip.getAttribute('aria-pressed')]);
  const days=()=>e('meu-treino-exercicios').querySelectorAll('div').filter(node=>node.dataset.dia!==undefined);
  const dayList=dia=>days().find(node=>node.dataset.dia===dia).querySelectorAll('ul')[0];
  const dayToggle=dia=>days().find(node=>node.dataset.dia===dia).querySelectorAll('button').find(node=>node.dataset.action==='dia-toggle');
  const byId=id=>boxes()[cards().findIndex(card=>card.querySelectorAll('h4')[0].textContent===id)];
  await setup(split);
  assert.equal(e('meu-treino-dias').hidden,false);assert.equal(e('meu-treino-dias').getAttribute('role'),'group');
  assert.deepEqual(chipState(),[['Dia 1','true'],['Dia 2','false'],['Dia 3','false']]);
  assert.equal(progress(),'0 de 2 exercícios do Dia 1 feitos hoje.','Counts only the chosen day');
  assert.deepEqual([dayList('1').hidden,dayList('2').hidden,dayList('3').hidden],[false,true,true],'Other days collapsed');
  assert.deepEqual([dayToggle('1').hidden,dayToggle('2').hidden],[true,false]);
  assert.equal(dayToggle('2').getAttribute('aria-controls'),dayList('2').id);
  assert.equal(dayToggle('2').getAttribute('aria-label'),'Mostrar exercícios do Dia 2');
  assert.deepEqual(boxes().map(box=>box.disabled),[false,false,true,true,true],'Only the chosen day can be marked');
  // Expandir um dia recolhido só mostra; não muda o dia escolhido.
  await dayToggle('3').fire('click');assert.equal(dayList('3').hidden,false);assert.equal(dayToggle('3').getAttribute('aria-expanded'),'true');
  assert.equal(dayToggle('3').textContent,'Ocultar exercícios');assert.equal(dayToggle('3').getAttribute('aria-label'),'Ocultar exercícios do Dia 3');assert.equal(chipState()[0][1],'true');
  await byId('D1-1').fire('click');assert.equal(progress(),'1 de 2 exercícios do Dia 1 feitos hoje.');
  const dia1=module.checklistKey('103','31',module.hoje(),'1');assert.equal(dia1,`traininghub:meu-treino:103:31:dia1:${module.hoje()}`);
  assert.deepEqual(JSON.parse(store.getItem(dia1)),{feitos:['93'],concluido:false});
  // Trocar o dia: contador e checklist do novo dia; o anterior continua salvo.
  await chips()[1].fire('click');
  assert.deepEqual(chipState().map(([,on])=>on),['false','true','false']);assert.equal(progress(),'0 de 1 exercício do Dia 2 feito hoje.');
  assert.deepEqual(boxes().map(box=>box.disabled),[true,true,false,true,true]);assert.equal(dayList('2').hidden,false);assert.equal(dayList('1').hidden,true);
  assert.equal(pressed(byId('D1-1')),false,'Other days show no done state');
  assert.deepEqual(JSON.parse(store.getItem(module.diaKey('103','31'))),{escolhido:'2',data:module.hoje()});
  await chips()[0].fire('click');assert.equal(progress(),'1 de 2 exercícios do Dia 1 feitos hoje.');assert.equal(pressed(byId('D1-1')),true);
  // Mesmo dia, nova visita: volta ao dia escolhido. Concluir o Dia 1 guarda o último concluído.
  await chips()[1].fire('click');await setup(split);assert.equal(chipState()[1][1],'true');
  await chips()[0].fire('click');await e('meu-treino-concluir').fire('click');
  assert.equal(progress(),'Dia 1 concluído: 1 de 2 exercícios marcados.');assert.equal(e('meu-treino-celebracao').hidden,false);
  assert.equal(JSON.parse(store.getItem(module.diaKey('103','31'))).ultimoConcluido,'1');
  await setup(split);assert.equal(chipState()[0][1],'true','Same day: back to the concluded day');assert.equal(progress(),'Dia 1 concluído: 1 de 2 exercícios marcados.');
  // Outro dia do calendário: padrão é o dia seguinte ao último concluído; depois do último dia, volta ao Dia 1.
  const realNow=Date.now;Date.now=()=>realNow()+86400000;
  await setup(split);assert.equal(chipState()[1][1],'true');assert.equal(progress(),'0 de 1 exercício do Dia 2 feito hoje.');
  Date.now=realNow;
  assert.equal(module.diaPadrao(['1','2','3'],{ultimoConcluido:'3',data:'2000-01-01',escolhido:'3'},'2000-01-02'),'1');
  assert.equal(module.diaPadrao(['1','2','3'],{},'2000-01-02'),'1');
  assert.equal(module.diaPadrao(['1','2','3'],{ultimoConcluido:'9'},'2000-01-02'),'1','Unknown day falls back to the first');
  assert.equal(module.diaPadrao(['1','2'],{escolhido:'2',data:'2000-01-02',ultimoConcluido:'2'},'2000-01-02'),'2');
  assert.equal(module.diaPadrao([],{}),null);
  // Preferência corrompida: ignorada.
  store.setItem(module.diaKey('103','31'),'{bad');await setup(split);assert.equal(chipState()[0][1],'true');
  // Lista simples: sem chips, conta todos.
  await setup(twoItems);assert.equal(e('meu-treino-dias').hidden,true);assert.equal(progress(),'0 de 2 exercícios feitos hoje.');
  module.leaveMeuTreino();
}
// "Ver execução": YouTube search in a new tab without opener or referrer.
await setup(twoItems);
assert.deepEqual(cards().map(card=>card.querySelectorAll('a').map(link=>[link.textContent,link.getAttribute('href'),link.getAttribute('target'),link.getAttribute('rel')])),
  [[['Vídeo','https://www.youtube.com/results?search_query=Supino%20reto%20execu%C3%A7%C3%A3o','_blank','noopener noreferrer']],
   [['Vídeo','https://www.youtube.com/results?search_query=Remada%20execu%C3%A7%C3%A3o','_blank','noopener noreferrer']]]);
assert.match(cards()[0].querySelectorAll('a')[0].getAttribute('aria-label'),/^Vídeo: ver execução de Supino reto no YouTube/);
module.leaveMeuTreino();
if(nativeStorage)Object.defineProperty(globalThis,'localStorage',nativeStorage);else delete globalThis.localStorage;

// 12. app.js: ALUNO sees both student links; Meu treino is reachable; other roles are redirected away.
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
  const windowEvents=new Map();
  window.addEventListener=(name,callback)=>{const entries=windowEvents.get(name)||[];entries.push(callback);windowEvents.set(name,entries);};
  location.replace=path=>{location.destinations.push(path);if(path.startsWith('#'))location.hash=path;};
  return windowEvents;
}
const stub=names=>dataURL(names.map(name=>`export function ${name}(){}`).join('\n'));
async function setupApp(role,hash){
  e=fixture();const events=enhanceAppFixture();location.hash=hash;const order=[];
  globalThis.fetch=async url=>{
    order.push(url);
    if(url==='/api/auth/me')return response(api.serializeBody({userId:'103',academiaId:'1',perfilId:'4',role}));
    if(url==='/api/me/treino')return response(wire({treino:treino()}));
    if(url==='/api/me/matriculas')return response('[]');
    if(url.startsWith('/api/health'))return response('{"status":"ok"}');
    throw new Error('Unexpected app request: '+url);
  };
  const app=(await readFile('public/js/app.js','utf8')).replace("'./api.js'",JSON.stringify(apiURL))
    .replace("'./meu-treino.js'",JSON.stringify(moduleURL()))
    .replace("'./academias.js'",JSON.stringify(stub(['loadAcademias'])))
    .replace("'./alunos.js'",JSON.stringify(stub(['initAlunos','visitAlunos'])))
    .replace("'./instrutores.js'",JSON.stringify(stub(['initInstrutores','visitInstrutores'])))
    .replace("'./planos.js'",JSON.stringify(stub(['initPlanos','visitPlanos','leavePlanos'])))
    .replace("'./matriculas.js'",JSON.stringify(stub(['initMatriculas','visitMatriculas','leaveMatriculas','resetMatriculas'])))
    .replace("'./exercicios.js'",JSON.stringify(stub(['initExercicios','visitExercicios','leaveExercicios'])))
    .replace("'./treinos.js'",JSON.stringify(stub(['initTreinos','visitTreinos','leaveTreinos'])))
    .replace("'./recomendacoes.js'",JSON.stringify(stub(['initRecomendacoes','visitRecomendacoes','leaveRecomendacoes'])))
    .replace("'./minhas-matriculas.js'",JSON.stringify(stub(['initMinhasMatriculas','visitMinhasMatriculas','leaveMinhasMatriculas','resetMinhasMatriculas'])));
  await import(dataURL(app+'\n// app '+sequence++));await tick();
  return {events,order};
}
const link=page=>document.querySelectorAll('[data-page]').find(node=>node.dataset.page===page);
let app=await setupApp('ALUNO','#meu-treino');
assert.equal(e('meu-treino').hidden,false);assert.equal(e('minhas-matriculas').hidden,true);assert.equal(document.title,'Meu treino | TrainingHub');
assert.equal(link('meu-treino').hidden,false);assert.equal(link('minhas-matriculas').hidden,false);
assert.equal(link('meu-treino').getAttribute('aria-current'),'page');
for(const page of ['dashboard','academias','alunos','instrutores','planos','matriculas','exercicios'])assert.equal(link(page).hidden,true);
assert.deepEqual(app.order,['/api/auth/me','/api/me/treino']);assert.equal(cards().length,1);
location.hash='#exercicios';for(const callback of app.events.get('hashchange'))await callback();await tick();
assert.equal(location.hash,'#minhas-matriculas');assert.equal(e('exercicios').hidden,true);assert.equal(cards().length,0,'Leaving clears the treino');
location.hash='#meu-treino';for(const callback of app.events.get('hashchange'))await callback();await tick();
assert.equal(app.order.filter(url=>url==='/api/me/treino').length,2);assert.equal(e('meu-treino').hidden,false);
for(const role of ['ADMIN','GESTOR','INSTRUTOR']){
  app=await setupApp(role,'#meu-treino');
  assert.equal(e('meu-treino').hidden,true);assert.equal(e('dashboard').hidden,false);
  assert.equal(link('meu-treino').hidden,true);assert.equal(link('minhas-matriculas').hidden,true);assert.equal(link('dashboard').hidden,false);
  assert.equal(app.order.includes('/api/me/treino'),false);
}
console.log(JSON.stringify({checks}));
'''


def check_http():
    """Builds scenarios through the real API and returns the exact /api/me/treino bodies."""
    env = dict(os.environ)
    env['PATH'] = str(ROOT / 'build') + os.pathsep + env['PATH']
    encoded = subprocess.check_output([str(ROOT / 'build/security-tests/security_tests.exe'), '--fixture-hash'],
                                      env=env, text=True).strip()
    checked = 0
    captured = {}
    with tempfile.TemporaryDirectory(prefix='th50-', dir=ROOT / 'build') as temporary:
        directory = Path(temporary)
        database = directory / 'meu_treino.db'
        with closing(sqlite3.connect(database)) as db:
            for migration in sorted((ROOT / 'migrations').glob('*.sql')):
                db.executescript(migration.read_text(encoding='utf-8'))
            db.executemany('INSERT INTO academia(id,nome) VALUES(?,?)', [(1, 'A'), (2, 'B')])
            roles = dict(db.execute('SELECT nome,id FROM perfil'))
            for identity, role, academy in ((100, 'Administrador', 1), (101, 'Gestor', 1), (102, 'Instrutor', 1),
                                            (103, 'Aluno', 1), (104, 'Aluno', 1), (105, 'Aluno', 2)):
                db.execute('INSERT INTO usuario(id,academia_id,perfil_id,nome,email,senha_hash) VALUES(?,?,?,?,?,?)',
                           (identity, academy, roles[role], role, f'u{identity}@example.test', encoded))
            db.execute('INSERT INTO instrutor(id,usuario_id) VALUES(501,102)')
            db.executemany('INSERT INTO aluno(id,usuario_id,instrutor_id) VALUES(?,?,?)',
                           [(503, 103, 501), (504, 104, None), (505, 105, None)])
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
                    raise RuntimeError('TH-50 server unavailable')
                admin, gestor, instructor, student, other, foreign = (
                    login_client(base, academy, f'u{identity}@example.test')
                    for identity, academy in ((100, 1), (101, 1), (102, 1), (103, 1), (104, 1), (105, 2)))

                def request(method, path, body=None, status=200, actor=None, raw=False):
                    nonlocal checked
                    data = json.dumps(body).encode() if body is not None else None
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
                        return content.decode('utf-8') if raw else json.loads(content)

                def me(actor=student):
                    return request('GET', '/api/me/treino', actor=actor, raw=True)

                # Without assignment.
                captured['none'] = me()
                assert json.loads(captured['none']) == {'treino': None}

                # Day-split treino built through the API (ordens >= 101), one rest null.
                ids = {}
                for nome, grupo in (('Supino TH50', 'Peitoral'), ('Remada TH50', 'Costas'), ('Agachamento TH50', 'Quadríceps')):
                    ids[nome] = request('POST', '/api/exercicios', {'nome': nome, 'descricao': None, 'grupo_muscular': grupo}, 201)['id']
                days = request('POST', '/api/treinos', {'nome': 'Treino por dias', 'descricao': 'Gerado'}, 201)['id']
                for nome, ordem, descanso in (('Agachamento TH50', 201, 45), ('Supino TH50', 101, 90), ('Remada TH50', 102, None)):
                    item = {'exercicio_id': ids[nome], 'series': 3, 'repeticoes': 12, 'ordem': ordem}
                    if descanso is not None:
                        item['descanso_segundos'] = descanso
                    request('POST', f'/api/treinos/{days}/exercicios', item, 201)
                request('PUT', '/api/alunos/503/treino', {'treino_id': days})
                captured['days'] = me()
                body = json.loads(captured['days'])['treino']
                assert [item['ordem'] for item in body['exercicios']] == [101, 102, 201]
                assert body['exercicios'][1]['descanso_segundos'] is None

                # Simple list and empty treino.
                simple = request('POST', '/api/treinos', {'nome': 'Lista simples', 'descricao': None}, 201)['id']
                request('POST', f'/api/treinos/{simple}/exercicios',
                        {'exercicio_id': ids['Supino TH50'], 'series': 4, 'repeticoes': 10, 'descanso_segundos': 0, 'ordem': 1}, 201)
                request('POST', f'/api/treinos/{simple}/exercicios',
                        {'exercicio_id': ids['Remada TH50'], 'series': 4, 'repeticoes': 10, 'ordem': 101}, 201)
                request('PUT', '/api/alunos/503/treino', {'treino_id': simple})
                captured['simple'] = me()
                empty = request('POST', '/api/treinos', {'nome': 'Vazio', 'descricao': None}, 201)['id']
                request('PUT', '/api/alunos/503/treino', {'treino_id': empty})
                captured['empty'] = me()
                assert json.loads(captured['empty'])['treino']['exercicios'] == []

                # Inactive treino and exercise remain visible to the student.
                request('PUT', '/api/alunos/503/treino', {'treino_id': simple})
                request('PUT', f"/api/exercicios/{ids['Supino TH50']}/status", {'ativo': False})
                request('PUT', f'/api/treinos/{simple}/status', {'ativo': False})
                captured['inactive'] = me()
                inactive = json.loads(captured['inactive'])['treino']
                assert inactive['ativo'] is False and inactive['exercicios'][0]['ativo'] is False

                # Only the student's own treino; other roles are denied; no session is 401.
                assert json.loads(me(other)) == {'treino': None}
                assert json.loads(me(foreign)) == {'treino': None}
                for actor in (admin, gestor, instructor):
                    request('GET', '/api/me/treino', status=403, actor=actor)
                request('GET', '/api/me/treino', status=401, actor=urllib.request.build_opener())
                request('GET', '/api/me/treino?aluno_id=504', status=400, actor=student)
                with urllib.request.urlopen(base + '/js/meu-treino.js') as result:
                    assert result.code == 200 and b'initMeuTreino' in result.read()
                checked += 1
            finally:
                if server.poll() is None:
                    server.terminate()
                try:
                    server.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    server.kill()
                    server.wait(timeout=5)
    print(f'TH-50 real HTTP: {checked} checks passed; scenarios built via API, own treino only, other roles 403.',
          flush=True)
    return captured


def check_javascript(captured):
    node = shutil.which('node') or 'C:/Program Files/nodejs/node.exe'
    markup = Markup()
    markup.feed((ROOT / 'public/index.html').read_text(encoding='utf-8'))
    script = (JS.replace('__MARKUP__', json.dumps(markup.root, ensure_ascii=True))
              .replace('__REAL__', json.dumps(captured, ensure_ascii=True)))
    result = subprocess.run([node, '--input-type=module', '-'], input=script, text=True,
                            encoding='utf-8', cwd=ROOT, capture_output=True)
    if result.returncode:
        diagnostic = '\n'.join(line if 'data:text/javascript' not in line else '<data URL module>'
                               for line in result.stderr.splitlines())
        raise RuntimeError(diagnostic[:3500] + diagnostic[-1500:])
    report = json.loads(result.stdout)
    print(f"TH-50 JavaScript/DOM: {report['checks']} assertions passed; treino, day grouping, simple list, "
          "rest null, empty/none, inactive, errors, int64, XSS, rest timer (TH-65) and role navigation.", flush=True)


def run():
    development = ROOT / 'data/traininghub.db'
    existed = development.exists()
    before = hashlib.sha256(development.read_bytes()).digest() if existed else None
    try:
        check_javascript(check_http())
    finally:
        if existed:
            assert hashlib.sha256(development.read_bytes()).digest() == before, 'Development database changed'
        else:
            assert not development.exists(), 'Development database created'
    print('TH-50 development database unchanged.' if existed else 'TH-50 development database remained absent.')


if __name__ == '__main__':
    run()
