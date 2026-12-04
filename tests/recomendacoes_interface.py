"""TH-59: recommendation review interface (public/js/recomendacoes.js) against the real TH-58 API.

The module runs in Node with the delivered-DOM double, but its fetch goes to the real server
(temporary SQLite with migrations 001-014, real sessions). Every rule the screen shows comes from
the server: generation, empty result, adjustments, 400/409, approval, rejection, the decision taken
by another user and the new restriction that blocks approval. Only network failure, 5xx and 401
are injected, because the real server cannot be made to produce them on demand.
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
import urllib.request

sys.dont_write_bytecode = True
from planos_interface import Markup
from matriculas_interface import MODAL_FIXTURE

ROOT = Path(__file__).resolve().parents[1]
LARGE = 2**53 + 1
GRUPOS = ["Peitoral", "Costas", "Ombros", "Bíceps", "Tríceps", "Antebraços",
          "Abdômen", "Quadríceps", "Posteriores de coxa", "Glúteos", "Panturrilhas"]
ATTACK = '<img src=x onerror="globalThis.th59=true">'

JS = r'''
import nativeAssert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
let checks=0;
const assert=new Proxy(nativeAssert,{
  apply(target,self,args){checks++;return Reflect.apply(target,self,args);},
  get(target,key){const value=target[key];return typeof value==='function'?(...args)=>{checks++;return value(...args);}:value;},
});
const markup=__MARKUP__;
const BASE=__BASE__;
const BRUNA=__BRUNA__;
const ATTACK=__ATTACK__;
const dataURL=source=>'data:text/javascript;base64,'+Buffer.from(source).toString('base64');
const apiURL=dataURL(await readFile('public/js/api.js','utf8'));
const api=await import(apiURL);
const exerciciosURL=dataURL((await readFile('public/js/exercicios.js','utf8')).replace("'./api.js'",JSON.stringify(apiURL)));
const source=(await readFile('public/js/recomendacoes.js','utf8')).replace("'./api.js'",JSON.stringify(apiURL))
  .replace("'./exercicios.js'",JSON.stringify(exerciciosURL));
let sequence=0;
const moduleURL=()=>dataURL(source+'\n// '+sequence++);
''' + MODAL_FIXTURE + r'''
// ---------- real server through the browser fetch ----------
const realFetch=globalThis.fetch;
async function login(id){
  const result=await realFetch(BASE+'/api/auth/login',{method:'POST',headers:{'Content-Type':'application/json'},
    body:JSON.stringify({academia_id:1,email:`u${id}@example.test`,senha:'TH24-test-password'})});
  assert.equal(result.status,200);
  const cookie=result.headers.getSetCookie().map(value=>value.split(';')[0]).find(value=>value.startsWith('JSESSIONID='));
  assert(cookie);return cookie;
}
const sessions={ADMIN:await login(100),GESTOR:await login(101),INSTRUTOR:await login(102),ALUNO:await login(103),OUTRO:await login(105)};
let cookie=null,calls=[],fail=null,pending=0;
// The screen's fetch: same-origin path, session cookie, body read completely before the module sees it.
async function browserFetch(path,options={}){
  const method=options.method||'GET';
  calls.push({path,method,body:options.body??null});
  if(fail&&fail.match(path,method)){const injected=fail;if(injected.once)fail=null;
    if(injected.status===0)throw new TypeError('private network');
    return new Response(injected.status===204?null:injected.body??'{"erro":"private SQL"}',{status:injected.status});}
  pending++;
  try{
    const {credentials,cache,...rest}=options;
    const result=await realFetch(BASE+path,{...rest,headers:{...(options.headers||{}),Cookie:cookie}});
    const content=await result.text();
    return new Response(result.status===204?null:content,{status:result.status,headers:result.headers});
  }finally{pending--;}
}
globalThis.fetch=browserFetch;
// Another user acting directly on the API, outside the screen.
async function direct(actor,method,path,body){
  const result=await realFetch(BASE+path,{method,headers:{Cookie:sessions[actor],...(body===undefined?{}:{'Content-Type':'application/json'})},
    ...(body===undefined?{}:{body:typeof body==='string'?body:JSON.stringify(body)})});
  const content=await result.text();
  return {status:result.status,value:content?api.parseJson(content):null};
}
async function settle(){for(let quiet=0;quiet<6;){await new Promise(resolve=>setTimeout(resolve,5));quiet=pending===0?quiet+1:0;}}
let e,module;
async function setup(role){
  e=fixture();cookie=sessions[role];fail=null;
  const context=await api.getAuthContext();calls=[];
  module=await import(moduleURL());module.initRecomendacoes(context);await module.visitRecomendacoes();await settle();
  return context;
}
const writes=()=>calls.filter(call=>call.method!=='GET');
const rows=()=>e('recomendacoes-rows').children;
const rowButton=index=>rows()[index].querySelectorAll('button')[0];
const cards=()=>e('recomendacao-itens').querySelectorAll('article');
const cardTitles=()=>cards().map(card=>card.querySelectorAll('h4')[0].textContent);
const cardButton=(index,action)=>cards()[index].querySelectorAll('button').find(button=>button.dataset.action===action);
const headings=()=>e('recomendacao-itens').querySelectorAll('h3').map(node=>node.textContent);
const box=grupo=>e('recomendacao-grupos-list').querySelectorAll('input').find(input=>input.dataset.grupo===grupo);
const alunoOptions=()=>e('recomendacao-aluno').querySelectorAll('option').map(option=>[option.value,option.textContent,!!option.disabled]);
const itemOptions=()=>e('rec-item-exercicio').querySelectorAll('option').map(option=>option.value);
async function click(node){await node.fire('click');await settle();}
async function submit(id){await e(id).fire('submit');await settle();}
async function change(id,value){e(id).value=value;await e(id).fire('change');await settle();}
async function generate(aluno,dias,porDia,grupos=[]){
  await click(e('create-recomendacao'));await change('recomendacao-aluno',aluno);
  e('recomendacao-dias').value=dias;e('recomendacao-exercicios').value=porDia;
  for(const input of e('recomendacao-grupos-list').querySelectorAll('input'))input.checked=grupos.includes(input.dataset.grupo);
  await submit('recomendacao-form');
}
const server=async(id,actor='ADMIN')=>(await direct(actor,'GET',`/api/recomendacoes/${id}`)).value;
const byDay=rec=>[...rec.itens].sort((a,b)=>a.dia-b.dia||a.posicao-b.posicao);
const modalShown=()=>window.bootstrap.Modal.getInstance(e('rec-item-modal'))?.shown===true;
const incompleteNotices=()=>e('recomendacao-itens').querySelectorAll('p').filter(node=>node.dataset.incompleto==='true').map(node=>node.textContent);
const bodies={};

// Restriction created through the TH-47 API: the screen shows only the group, never category or description.
assert.equal((await direct('ADMIN','POST',`/api/alunos/${BRUNA}/restricoes`,{categoria:'lesao',grupo_muscular:'Ombros',descricao:'Segredo clinico'})).status,201);

// 1. INSTRUTOR: /me carries instrutorId; empty list; generation form lists only linked students.
const instrutor=await setup('INSTRUTOR');
assert.equal(instrutor.instrutorId,'501');
assert.deepEqual(calls.map(call=>call.path),['/api/recomendacoes']);
assert.equal(e('create-recomendacao').hidden,false);assert.match(e('recomendacoes-state').textContent,/Nenhuma recomendação gerada/);
await click(e('create-recomendacao'));
assert(calls.some(call=>call.path==='/api/me/alunos'));
assert.deepEqual(alunoOptions(),[['','Selecione o aluno',false],['509',ATTACK,false],['508','Ana',false],[BRUNA,'Bruna',false],['510','Daniel (inelegível)',true]]);
await change('recomendacao-aluno',BRUNA);
assert.equal(calls.at(-1).path,`/api/alunos/${BRUNA}/restricoes`);
assert.match(e('recomendacao-aluno-help').textContent,/restrição ativa do aluno: Ombros/);
assert(!e('recomendacoes').textContent.includes('Segredo')&&!e('recomendacoes').textContent.includes('lesao'));

// 2. Local validation, then the motor without result: 200 with motivo, nothing saved.
e('recomendacao-dias').value='7';await submit('recomendacao-form');
assert.equal(writes().length,0);assert.match(e('recomendacao-form-feedback').textContent,/dias por semana deve ser um inteiro de 1 a 6/);
e('recomendacao-dias').value='1';e('recomendacao-exercicios').value='2';box('Ombros').checked=true;await submit('recomendacao-form');
assert.deepEqual(writes().at(-1),{path:`/api/alunos/${BRUNA}/recomendacoes`,method:'POST',body:'{"dias_por_semana":1,"exercicios_por_dia":2,"grupos_alvo":["Ombros"]}'});
assert.equal(e('recomendacao-resultado').hidden,false);
assert.match(e('recomendacao-resultado').textContent,/Não há exercícios ativos e compatíveis/);
assert.match(e('recomendacao-resultado').textContent,/Grupos com restrição ativa do aluno: Ombros/);
assert.match(e('recomendacao-resultado').textContent,/nao significa que os exercicios sejam seguros/);
assert.match(e('recomendacao-form-feedback').textContent,/Nada foi salvo/);
box('Ombros').checked=false;e('recomendacao-dias').value='3';box('Peitoral').checked=box('Costas').checked=true;await submit('recomendacao-form');
assert.match(e('recomendacao-resultado').textContent,/menos grupos musculares disponíveis do que dias/);
assert.deepEqual((await direct('INSTRUTOR','GET','/api/recomendacoes')).value,[]);

// 3. Generate: 201 opens the draft with the distribution by day.
box('Peitoral').checked=box('Costas').checked=false;
e('recomendacao-dias').value='2';e('recomendacao-exercicios').value='2';
box('Peitoral').checked=box('Costas').checked=box('Quadríceps').checked=true;await submit('recomendacao-form');
bodies.gerar=writes().at(-1).body;
assert.equal(bodies.gerar,'{"dias_por_semana":2,"exercicios_por_dia":2,"grupos_alvo":["Peitoral","Costas","Quadríceps"]}');
const [created]=(await direct('INSTRUTOR','GET','/api/recomendacoes')).value;
const first=created.id;assert(BigInt(first)>2n**53n,'Recommendation ID above 2^53 kept exact');
assert.equal(e('recomendacao-form-panel').hidden,true);assert.equal(e('recomendacao-detalhe-panel').hidden,false);
assert.equal(e('recomendacao-titulo').textContent,`Recomendação #${first} · Bruna`);
assert.equal(e('recomendacao-status-badge').textContent,'Rascunho');
assert.match(e('recomendacao-feedback').textContent,/Rascunho salvo/);
let rec=await server(first);
const count=dia=>rec.itens.filter(item=>item.dia===dia).length;
const heading=dia=>`Dia ${dia} · ${count(dia)} ${count(dia)===1?'exercício':'exercícios'}`;
assert.deepEqual(headings(),[heading(1),heading(2)]);
assert.deepEqual(cardTitles(),byDay(rec).map(item=>item.nome));
assert.match(e('recomendacao-resumo').textContent,new RegExp(`Pontuação${rec.pontuacao} \\(calculada na geração`));
assert.match(e('recomendacao-resumo').textContent,/2 dias por semana · 2 exercícios por dia/);
assert.match(e('recomendacao-resumo').textContent,/Grupos-alvoPeitoral, Costas, Quadríceps/);
assert.match(e('recomendacao-aviso').textContent,/nao significa que os exercicios sejam seguros/);
assert.match(e('recomendacao-restricoes').textContent,/Ombros/);
assert.equal(e('recomendacao-decisao').hidden,false);
assert.match(cards()[0].textContent,/Séries × repetições\d+ × \d+/);
assert.equal(cardButton(0,'up').disabled,true,'First of the day cannot go up');
// TH-67: authorship, incomplete days only when a day has fewer than requested, video search links.
assert.match(e('recomendacao-resumo').textContent,/Criada porVocê em/);assert.doesNotMatch(e('recomendacao-resumo').textContent,/Aprovada por|Rejeitada por/);
assert.equal(e('recomendacao-motivo-alerta').hidden,true);
assert.equal(incompleteNotices().length,[1,2].filter(dia=>count(dia)<2).length);
for(const [index,card] of cards().entries()){
  const [link]=card.querySelectorAll('a');const nome=byDay(rec)[index].nome;
  assert.equal(link.textContent,'Ver execução');assert.equal(link.getAttribute('target'),'_blank');
  assert.equal(link.getAttribute('rel'),'noopener noreferrer');
  assert.equal(link.getAttribute('href'),'https://www.youtube.com/results?search_query='+encodeURIComponent(nome+' execução'));
}
assert.equal(api.execucaoUrl('Supino & <b>'),'https://www.youtube.com/results?search_query=Supino%20%26%20%3Cb%3E%20execu%C3%A7%C3%A3o');
assert.equal(e('recomendacao-excluir').textContent,'Excluir rascunho');assert.equal(e('recomendacao-rejeitar').textContent,'Rejeitar');
// Item adjustment opens in a modal; Cancel and the close button return focus to the card button.
const quiet=writes().length;
await click(cardButton(0,'edit'));assert.equal(modalShown(),true);
await click(e('rec-item-cancel'));assert.equal(modalShown(),false);assert.equal(document.activeElement,cardButton(0,'edit'));
await click(cardButton(0,'edit'));await click(e('rec-item-close'));assert.equal(modalShown(),false);
assert.equal(writes().length,quiet,'Opening and closing the modal writes nothing');

// 4. Adjust prescription: complete PUT, rest cleared to null.
let target=byDay(rec)[0];
await click(cardButton(0,'edit'));
assert.equal(modalShown(),true);assert.equal(document.activeElement,e('rec-item-exercicio'));assert.equal(e('rec-item-exercicio').value,target.exercicio_id);
assert.equal(e('rec-item-dia').value,String(target.dia));
e('rec-item-series').value='5';e('rec-item-descanso').value='';await submit('rec-item-form');
bodies.ajustar=writes().at(-1).body;
assert.deepEqual(writes().at(-1),{path:`/api/recomendacoes/${first}/itens/${target.id}`,method:'PUT',
  body:`{"exercicio_id":${target.exercicio_id},"series":5,"repeticoes":${target.repeticoes},"descanso_segundos":null,"ordem":${target.ordem}}`});
assert.match(e('recomendacao-feedback').textContent,/Exercício ajustado/);
assert.match(cards()[0].textContent,new RegExp(`5 × ${target.repeticoes}`));assert.match(cards()[0].textContent,/DescansoNão definido/);

// 5. Swap exercise: only active ones, unused and outside restricted groups are offered.
await click(cardButton(0,'edit'));
const offered=itemOptions();
assert.equal(offered[0],target.exercicio_id);
assert(!offered.includes('1021')&&!offered.includes('1022'),'Restricted group (Ombros) not offered');
assert(!offered.includes('1999'),'Inactive exercise not offered');
rec=await server(first);
assert(rec.itens.every(item=>item.id===target.id||!offered.includes(item.exercicio_id)),'Used exercises not offered');
const swap=offered[1];await change('rec-item-exercicio',swap);await submit('rec-item-form');
rec=await server(first);
assert.equal(rec.itens.find(item=>item.id===target.id).exercicio_id,swap);
assert.equal(cardTitles()[0],rec.itens.find(item=>item.id===target.id).nome);

// 6. Real 400 (restricted group and inactive exercise) stays in the form; real 409 reloads.
await click(cardButton(0,'edit'));
e('rec-item-exercicio').value='1021';await submit('rec-item-form');
assert.match(e('rec-item-feedback').textContent,/fora dos grupos com restrição ativa/);assert.equal(modalShown(),true,'400 keeps the modal open');
e('rec-item-exercicio').value='1999';await submit('rec-item-form');
assert.match(e('rec-item-feedback').textContent,/precisa estar ativo/);
const other=byDay(rec).find(item=>item.id!==target.id);
e('rec-item-exercicio').value=other.exercicio_id;await submit('rec-item-form');
assert.match(e('recomendacao-feedback').textContent,/Conflito: a recomendação já foi decidida, ou o exercício ou a posição já está em outro item/);
assert.equal(modalShown(),false,'Reloaded after 409 closes the modal');

// 7. Move to another day: new ordem = day x 100 + next free position.
await click(cardButton(0,'edit'));
await change('rec-item-dia','2');
assert.deepEqual(e('rec-item-dia').querySelectorAll('option').map(option=>option.value),['1','2']);
await submit('rec-item-form');
rec=await server(first);
const moved=rec.itens.find(item=>item.id===target.id);
assert.equal(moved.dia,2);assert.equal(moved.ordem,String(200+count(2)));
assert.deepEqual(headings(),[heading(1),heading(2)]);

// 8. Reorder inside a day: three PUTs through a free position; days are never crossed.
rec=await server(first);
let ordered=byDay(rec);
const firstOfDay2=ordered.findIndex(item=>item.dia===2);
assert.equal(cardButton(firstOfDay2,'up').disabled,true,'First of day 2 cannot go to day 1');
assert.equal(cardButton(firstOfDay2-1,'down').disabled,true,'Last of day 1 cannot go to day 2');
const [a,b]=[ordered[firstOfDay2],ordered[firstOfDay2+1]];
let before=writes().length;await click(cardButton(firstOfDay2,'down'));
const moves=writes().slice(before);
assert.deepEqual(moves.map(write=>JSON.parse(write.body).ordem),[200+count(2)+1,Number(a.ordem),Number(b.ordem)]);
bodies.mover=moves.map(write=>write.body);
rec=await server(first);
assert.equal(rec.itens.find(item=>item.id===a.id).ordem,b.ordem);assert.equal(rec.itens.find(item=>item.id===b.id).ordem,a.ordem);
assert.match(e('recomendacao-feedback').textContent,/Ordem atualizada/);
assert.deepEqual(cardTitles(),byDay(rec).map(item=>item.nome));

// 9. Remove asks for confirmation, then DELETE (204).
ordered=byDay(rec);
await click(cardButton(0,'remove'));assert.equal(writes().at(-1).method,'PUT','First click only asks');
assert.equal(cardButton(0,'remove').textContent,'Confirmar remoção');
await click(cardButton(0,'remove'));
assert.deepEqual(writes().at(-1),{path:`/api/recomendacoes/${first}/itens/${ordered[0].id}`,method:'DELETE',body:null});
assert.match(e('recomendacao-feedback').textContent,/removido/);
rec=await server(first);assert.equal(rec.total_itens,ordered.length-1);assert.equal(cards().length,ordered.length-1);

// 10. Approve: blank name refused locally; confirmation; then the treino exists and is assigned.
e('recomendacao-nome').value='   ';await click(e('recomendacao-aprovar'));
assert.match(e('recomendacao-decisao-feedback').textContent,/não pode ficar em branco/);assert.equal(writes().at(-1).method,'DELETE');
e('recomendacao-nome').value='Treino TH-59';await click(e('recomendacao-aprovar'));
assert.equal(e('recomendacao-aprovar').textContent,'Confirmar aprovação');assert.match(e('recomendacao-decisao-feedback').textContent,/substituindo o treino atual/);
assert.equal(writes().at(-1).method,'DELETE','First click only asks');
await click(e('recomendacao-aprovar'));
bodies.aprovar=writes().at(-1).body;
assert.deepEqual(writes().at(-1),{path:`/api/recomendacoes/${first}/aprovar`,method:'POST',body:'{"nome":"Treino TH-59"}'});
rec=await server(first);assert.equal(rec.status,'APROVADA');
assert.equal(e('recomendacao-status-badge').textContent,'Aprovada');
assert.equal(e('recomendacao-feedback').textContent,`Recomendação aprovada. O treino #${rec.treino_id} foi criado e atribuído a Bruna.`);
assert.match(e('recomendacao-resumo').textContent,new RegExp(`Treino geradoTreino #${rec.treino_id}, atribuído`));
assert.equal(e('recomendacao-decisao').hidden,true);assert.equal(e('recomendacao-itens').querySelectorAll('button').length,0,'No actions outside RASCUNHO');
assert.equal(e('recomendacao-restricoes').hidden,true);
const assigned=(await direct('ADMIN','GET',`/api/alunos/${BRUNA}/treino`)).value.treino;
assert.equal(assigned.id,rec.treino_id);assert.equal(assigned.nome,'Treino TH-59');assert.equal(assigned.exercicios.length,rec.total_itens);
// A decided recommendation reopened from the list has no actions either.
await click(e('recomendacao-voltar'));
assert.equal(e('recomendacoes-status-filter').value,'RASCUNHO');assert.equal(rows().length,0,'List opens filtered on drafts');
await change('recomendacoes-status-filter','APROVADA');
assert.equal(rows().length,1);assert.match(rows()[0].textContent,/Bruna.*Aprovada/);assert.equal(rowButton(0).textContent,'Ver');
await click(rowButton(0));assert.equal(e('recomendacao-decisao').hidden,true);assert.equal(e('recomendacao-itens').querySelectorAll('button').length,0);
assert(!calls.slice(-3).some(call=>call.path==='/api/exercicios'),'No catalog read outside RASCUNHO');
await click(e('recomendacao-voltar'));

// 11. Decision already taken by another user (real 409): the screen reloads and shows the rejection.
await generate('508','3','4');
const [ana]=(await direct('INSTRUTOR','GET','/api/recomendacoes?status=RASCUNHO')).value;
assert.equal(ana.aluno.nome,'Ana');assert.equal(e('recomendacao-titulo').textContent,`Recomendação #${ana.id} · Ana`);
assert.deepEqual(headings().map(text=>text.split(' · ')[0]),['Dia 1','Dia 2','Dia 3']);
assert.equal((await direct('ADMIN','POST',`/api/recomendacoes/${ana.id}/rejeitar`,{motivo:'Decidido pelo gestor'})).status,200);
await click(e('recomendacao-aprovar'));await click(e('recomendacao-aprovar'));
assert.equal(writes().at(-1).path,`/api/recomendacoes/${ana.id}/aprovar`);
assert.equal(e('recomendacao-feedback').textContent,'Esta recomendação já foi aprovada ou rejeitada, possivelmente por outra pessoa. Os dados foram atualizados.');
assert.equal(e('recomendacao-status-badge').textContent,'Rejeitada');
assert.equal(e('recomendacao-motivo-alerta').hidden,false);assert.equal(e('recomendacao-motivo-alerta').textContent,'Motivo da rejeição: Decidido pelo gestor');
assert.doesNotMatch(e('recomendacao-resumo').textContent,/Motivo/);
assert.match(e('recomendacao-resumo').textContent,/Criada porVocê em \d{2}\/\d{2}\/\d{4} \d{2}:\d{2} UTC/);
assert.match(e('recomendacao-resumo').textContent,/Rejeitada porOutro usuário em \d{2}\/\d{2}\/\d{4}/);
assert(!calls.some(call=>call.path.startsWith('/api/usuarios')),'INSTRUTOR never reads accounts');
assert.equal(e('recomendacao-decisao').hidden,true);assert.equal(e('recomendacao-itens').querySelectorAll('button').length,0);
await click(e('recomendacao-voltar'));

// 12. New restriction after the draft blocks the approval (real 400); then reject with a reason.
await generate(BRUNA,'1','3',['Peitoral']);
// Only two active Peitoral exercises for three per day: the day is flagged as incomplete.
assert.equal(cards().length,2);assert.deepEqual(incompleteNotices(),['Poucos exercícios cadastrados para os grupos deste dia.']);
const [third]=(await direct('INSTRUTOR','GET','/api/recomendacoes?status=RASCUNHO')).value;
assert(cards().every(card=>!card.textContent.includes('restrição ativa')));
assert.equal((await direct('ADMIN','POST',`/api/alunos/${BRUNA}/restricoes`,{categoria:'condicao',grupo_muscular:'Peitoral'})).status,201);
await click(e('recomendacao-aprovar'));await click(e('recomendacao-aprovar'));
bodies.aprovarSemNome=writes().at(-1).body;assert.equal(bodies.aprovarSemNome,'{}');
assert.match(e('recomendacao-feedback').textContent,/Aprovação recusada.*nenhum grupo ganhou restrição ativa/);
assert.equal(e('recomendacao-status-badge').textContent,'Rascunho');
assert(cards().every(card=>card.textContent.includes('Grupo com restrição ativa do aluno')),'Reload shows the new restriction');
assert.match(e('recomendacao-restricoes').textContent,/Peitoral, Ombros/);
assert.equal((await direct('ADMIN','GET',`/api/alunos/${BRUNA}/treino`)).value.treino.nome,'Treino TH-59','Nothing assigned');
e('recomendacao-motivo').value='  ';await click(e('recomendacao-rejeitar'));
assert.match(e('recomendacao-decisao-feedback').textContent,/motivo não pode ficar em branco/);
e('recomendacao-motivo').value='x'.repeat(1001);await click(e('recomendacao-rejeitar'));
assert.match(e('recomendacao-decisao-feedback').textContent,/no máximo 1000/);
e('recomendacao-motivo').value='Restrição nova no peitoral';await click(e('recomendacao-rejeitar'));
assert.equal(e('recomendacao-rejeitar').textContent,'Confirmar rejeição');await click(e('recomendacao-rejeitar'));
bodies.rejeitar=writes().at(-1).body;
assert.deepEqual(writes().at(-1),{path:`/api/recomendacoes/${third.id}/rejeitar`,method:'POST',body:'{"motivo":"Restrição nova no peitoral"}'});
assert.equal(e('recomendacao-feedback').textContent,'Recomendação rejeitada. Nenhum treino foi criado.');
assert.equal(e('recomendacao-motivo-alerta').textContent,'Motivo da rejeição: Restrição nova no peitoral');
await click(e('recomendacao-voltar'));

// 13. List: newest first, status filter on the client.
await change('recomendacoes-status-filter','');
assert.deepEqual(rows().map(row=>row.querySelectorAll('span')[3].textContent),['Rejeitada','Rejeitada','Aprovada']);
assert.equal(e('recomendacoes-count').textContent,'3 recomendações');
await change('recomendacoes-status-filter','APROVADA');assert.equal(rows().length,1);assert.equal(e('recomendacoes-count').textContent,'1 de 3 recomendações');
await change('recomendacoes-status-filter','RASCUNHO');assert.match(e('recomendacoes-state').textContent,/Nenhuma recomendação com este status/);
await change('recomendacoes-status-filter','');

// 14. XSS: student name is text only.
await generate('509','1','1');
assert(e('recomendacoes').textContent.includes(ATTACK));assert.equal(e('recomendacoes').querySelectorAll('img').length,0);
assert.equal(globalThis.th59,undefined);
// TH-67: Excluir rascunho (DELETE /api/recomendacoes/{id}, TH-68). The first click only asks.
const [xss]=(await direct('INSTRUTOR','GET','/api/recomendacoes?status=RASCUNHO')).value;
const deletePath=`/api/recomendacoes/${xss.id}`;
before=writes().length;await click(e('recomendacao-excluir'));
assert.equal(writes().length,before,'First click only asks');assert.equal(e('recomendacao-excluir').textContent,'Confirmar exclusão');
assert.match(e('recomendacao-decisao-feedback').textContent,/Confirmar exclusão/);
await module.openDetail(xss.id);await settle();
// Simulated TH-68 answers (the real call comes last, after these).
const deleting=(status)=>({match:(path,method)=>method==='DELETE'&&path===deletePath,status,once:true});
for(const [status,where,message] of [[405,'recomendacao-decisao-feedback','Exclusão indisponível nesta versão do servidor.'],
  [404,'recomendacao-feedback','Exclusão indisponível nesta versão do servidor.'],
  [409,'recomendacao-feedback','Esta recomendação já foi aprovada ou rejeitada, possivelmente por outra pessoa. Os dados foram atualizados.'],
  [500,'recomendacao-feedback','Não foi possível confirmar o resultado da operação. Ela pode ter sido concluída. Confira os dados antes de tentar novamente.']]){
  fail=deleting(status);await click(e('recomendacao-excluir'));await click(e('recomendacao-excluir'));
  assert.equal(e(where).textContent,message,String(status));assert.equal(e('recomendacao-detalhe-panel').hidden,false);
  assert(!e('recomendacoes').textContent.includes('private'));
}
// 404 for a draft that is no longer visible: the reload also answers 404.
fail={match:path=>path===deletePath,status:404};await click(e('recomendacao-excluir'));await click(e('recomendacao-excluir'));
assert.equal(e('recomendacao-feedback').textContent,'Recomendação não disponível: ela não existe ou o aluno não está mais vinculado a você.');
fail=null;await module.openDetail(xss.id);await settle();
// 204: back to the list with confirmation.
fail={match:(path,method)=>method==='DELETE'&&path===deletePath,status:204,once:true};
await click(e('recomendacao-excluir'));await click(e('recomendacao-excluir'));
assert.equal(e('recomendacao-detalhe-panel').hidden,true);assert.equal(e('recomendacoes-panel').hidden,false);
assert.equal(e('recomendacoes-feedback').textContent,'Rascunho excluído.');assert.equal(calls.at(-1).path,'/api/recomendacoes');
fail=null;await click(rows().find(row=>row.textContent.includes(ATTACK)).querySelectorAll('button')[0]);
// Real server: with TH-68 (main) the draft is deleted; an older server without the route
// answers 404/405 and the draft stays. Both outcomes leave the same data for the next blocks.
await click(e('recomendacao-excluir'));await click(e('recomendacao-excluir'));
assert.deepEqual(writes().at(-1),{path:deletePath,method:'DELETE',body:null});
const realDelete=(await direct('ADMIN','GET',deletePath)).status;
if(realDelete===404){
  assert.equal(e('recomendacao-detalhe-panel').hidden,true);assert.equal(e('recomendacoes-feedback').textContent,'Rascunho excluído.');
  assert(!rows().some(row=>row.textContent.includes(ATTACK)),'Deleted draft left the list');
  await generate('509','1','1');
}else{
  assert.equal(realDelete,200);
  assert(e('recomendacao-decisao-feedback').textContent==='Exclusão indisponível nesta versão do servidor.'
    ||e('recomendacao-feedback').textContent==='Exclusão indisponível nesta versão do servidor.',
    `route missing: ${e('recomendacao-feedback').textContent}|${e('recomendacao-decisao-feedback').textContent}`);
  assert.equal(e('recomendacao-status-badge').textContent,'Rascunho');assert.equal((await server(xss.id)).status,'RASCUNHO');
}
await click(e('recomendacao-voltar'));

// 15. Another instructor: only own linked students; another's recommendation is 404 on the screen too.
await setup('OUTRO');
assert.match(e('recomendacoes-state').textContent,/Nenhuma recomendação gerada/);
await module.openDetail(first);await settle();
assert.equal(e('recomendacao-feedback').textContent,'Recomendação não disponível: ela não existe ou o aluno não está mais vinculado a você.');
assert.equal(e('recomendacao-decisao').hidden,true);
await click(e('recomendacao-voltar'));await click(e('create-recomendacao'));
assert.deepEqual(alunoOptions(),[['','Selecione o aluno',false],['504','Caio',false]]);

// 16. ADMIN: the existing student listing (TH-26 + TH-19) feeds the form; approval without name.
const admin=await setup('ADMIN');
assert.equal(e('recomendacoes-count').textContent,'1 de 4 recomendações','Drafts first; the whole academy is counted');
await change('recomendacoes-status-filter','');assert.equal(rows().length,4,'ADMIN sees the whole academy');
// Authors resolved by name through /api/usuarios?academia_id= (TH-19 contract).
await click(rows().find(row=>/Ana/.test(row.textContent)).querySelectorAll('button')[0]);
assert(calls.some(call=>call.path===`/api/usuarios?academia_id=${admin.academiaId}`));
assert.match(e('recomendacao-resumo').textContent,/Criada porInstrutor A em/);
assert.match(e('recomendacao-resumo').textContent,/Rejeitada porAdmin \(você\) em/);
await click(e('recomendacao-voltar'));
await click(e('create-recomendacao'));
assert(calls.some(call=>call.path==='/api/alunos')&&calls.some(call=>call.path.startsWith('/api/usuarios?academia_id=')));
assert(!calls.some(call=>call.path==='/api/me/alunos'));
assert.deepEqual(alunoOptions().map(option=>option[1]),['Selecione o aluno',ATTACK,'Ana','Bruna','Caio','Daniel (inelegível)']);
await change('recomendacao-aluno','504');e('recomendacao-dias').value='2';e('recomendacao-exercicios').value='1';await submit('recomendacao-form');
assert.match(e('recomendacao-titulo').textContent,/· Caio$/);
await click(e('recomendacao-aprovar'));await click(e('recomendacao-aprovar'));
assert.equal(writes().at(-1).body,'{}');assert.equal(e('recomendacao-status-badge').textContent,'Aprovada');
assert.match(e('recomendacao-feedback').textContent,/atribuído a Caio/);
await click(e('recomendacao-voltar'));

// 17. Injected failures (not reproducible on demand with the real server).
await setup('INSTRUTOR');
fail={match:(path,method)=>method==='POST',status:0,once:true};
await generate('508','2','1');
assert.equal(e('recomendacao-form-panel').hidden,true);assert.match(e('recomendacoes-feedback').textContent,/pode ter sido concluída/);
assert.equal(calls.at(-1).path,'/api/recomendacoes','List reloaded after the uncertain write');
fail=null;await generate('508','2','1');
fail={match:(path,method)=>path.endsWith('/aprovar'),status:500,once:true};
await click(e('recomendacao-aprovar'));await click(e('recomendacao-aprovar'));
assert.match(e('recomendacao-feedback').textContent,/pode ter sido concluída/);assert.equal(e('recomendacao-status-badge').textContent,'Rascunho');
assert(!e('recomendacoes').textContent.includes('private'));
fail={match:path=>path==='/api/recomendacoes',status:200,body:'{bad',once:true};
await click(e('recomendacao-voltar'));
assert.equal(e('recomendacoes-error').hidden,false);assert.match(e('recomendacoes-error').textContent,/Resposta incompatível/);
fail={match:()=>true,status:401};await click(e('retry-recomendacoes'));
assert.deepEqual(location.destinations,['/login.html']);assert.equal(e('authenticated-app').hidden,true);
fail=null;

// 18. ALUNO: the module makes no request; the API refuses the routes.
for(const role of ['ALUNO']){await setup(role);assert.equal(calls.length,0);assert.equal(e('create-recomendacao').hidden,true);}
assert.equal((await direct('ALUNO','GET','/api/recomendacoes')).status,403);
assert.equal((await direct('ALUNO','GET','/api/me/alunos')).status,403);
assert.equal((await direct('ALUNO','POST',`/api/alunos/${BRUNA}/recomendacoes`,{dias_por_semana:1,exercicios_por_dia:1})).status,403);

// 19. app.js with the real /me: Recomendações in the menu for ADMIN, GESTOR and INSTRUTOR; ALUNO redirected.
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
  window.addEventListener=()=>{};
  location.replace=path=>{location.destinations.push(path);if(path.startsWith('#'))location.hash=path;};
}
const stub=names=>dataURL(names.map(name=>`export function ${name}(){}`).join('\n'));
async function setupApp(role,hash){
  e=fixture();enhanceAppFixture();location.hash=hash;cookie=sessions[role];calls=[];fail=null;
  const app=(await readFile('public/js/app.js','utf8')).replace("'./api.js'",JSON.stringify(apiURL))
    .replace("'./recomendacoes.js'",JSON.stringify(moduleURL()))
    .replace("'./academias.js'",JSON.stringify(stub(['loadAcademias'])))
    .replace("'./alunos.js'",JSON.stringify(stub(['initAlunos','visitAlunos'])))
    .replace("'./instrutores.js'",JSON.stringify(stub(['initInstrutores','visitInstrutores'])))
    .replace("'./planos.js'",JSON.stringify(stub(['initPlanos','visitPlanos','leavePlanos'])))
    .replace("'./matriculas.js'",JSON.stringify(stub(['initMatriculas','visitMatriculas','leaveMatriculas','resetMatriculas'])))
    .replace("'./exercicios.js'",JSON.stringify(stub(['initExercicios','visitExercicios','leaveExercicios'])))
    .replace("'./treinos.js'",JSON.stringify(stub(['initTreinos','visitTreinos','leaveTreinos'])))
    .replace("'./minhas-matriculas.js'",JSON.stringify(stub(['initMinhasMatriculas','visitMinhasMatriculas','leaveMinhasMatriculas','resetMinhasMatriculas'])))
    .replace("'./meu-treino.js'",JSON.stringify(stub(['initMeuTreino','visitMeuTreino','leaveMeuTreino','resetMeuTreino'])));
  await import(dataURL(app+'\n// app '+sequence++));await settle();
}
const link=page=>document.querySelectorAll('[data-page]').find(node=>node.dataset.page===page);
for(const role of ['ADMIN','GESTOR','INSTRUTOR']){
  await setupApp(role,'#recomendacoes');
  assert.equal(e('recomendacoes').hidden,false);assert.equal(link('recomendacoes').hidden,false);
  assert.equal(document.title,'Recomendações | TrainingHub');assert(calls.some(call=>call.path==='/api/recomendacoes'));
  assert(rows().length>0);
}
await setupApp('ALUNO','#recomendacoes');
assert.equal(e('recomendacoes').hidden,true);assert.equal(link('recomendacoes').hidden,true);assert.equal(location.hash,'#minhas-matriculas');
assert(!calls.some(call=>call.path.startsWith('/api/recomendacoes')||call.path==='/api/me/alunos'));
console.log(JSON.stringify({checks,bodies}));
'''


def seed(database, encoded):
    with closing(sqlite3.connect(database)) as db:
        for migration in sorted((ROOT / 'migrations').glob('*.sql')):
            db.executescript(migration.read_text(encoding='utf-8'))
        db.execute("INSERT INTO academia(id,nome) VALUES(1,'A')")
        roles = dict(db.execute('SELECT nome,id FROM perfil'))
        for identity, role, name, active in [(100, 'Administrador', 'Admin', 1), (101, 'Gestor', 'Gestor', 1),
                (102, 'Instrutor', 'Instrutor A', 1), (105, 'Instrutor', 'Instrutor B', 1),
                (103, 'Aluno', 'Bruna', 1), (104, 'Aluno', 'Caio', 1), (108, 'Aluno', 'Ana', 1),
                (109, 'Aluno', ATTACK, 1), (110, 'Aluno', 'Daniel', 0)]:
            db.execute('INSERT INTO usuario(id,academia_id,perfil_id,nome,email,senha_hash,ativo) VALUES(?,1,?,?,?,?,?)',
                       (identity, roles[role], name, f'u{identity}@example.test', encoded, active))
        db.executemany('INSERT INTO instrutor(id,usuario_id) VALUES(?,?)', [(501, 102), (502, 105)])
        db.executemany('INSERT INTO aluno(id,usuario_id,instrutor_id) VALUES(?,?,?)',
                       [(LARGE, 103, 501), (504, 104, 502), (508, 108, 501), (509, 109, 501), (510, 110, 501)])
        exercises = [(1000 + 10 * g + n, f'Exercicio {grupo} {n}', grupo, 1)
                     for g, grupo in enumerate(GRUPOS) for n in (1, 2)]
        exercises.append((1999, 'Peitoral inativo', 'Peitoral', 0))
        db.executemany('INSERT INTO exercicio(id,academia_id,nome,grupo_muscular,ativo) VALUES(?,1,?,?,?)', exercises)
        # Recommendation, item and treino IDs above 2^53 travel through the screen exactly.
        for table in ('recomendacao', 'recomendacao_item', 'treino'):
            db.execute('INSERT INTO sqlite_sequence(name,seq) VALUES(?,?)', (table, 2**53))
        db.commit()


def check(database_dir):
    env = dict(os.environ)
    env['PATH'] = str(ROOT / 'build') + os.pathsep + env['PATH']
    encoded = subprocess.check_output([str(ROOT / 'build/security-tests/security_tests.exe'), '--fixture-hash'],
                                      env=env, text=True).strip()
    directory = Path(database_dir)
    database = directory / 'recomendacoes.db'
    seed(database, encoded)
    with socket.socket() as sock:
        sock.bind(('127.0.0.1', 0))
        port = sock.getsockname()[1]
    config = json.loads((ROOT / 'config.json').read_text(encoding='utf-8'))
    config['listeners'] = [{'address': '127.0.0.1', 'port': port}]
    config['db_clients'][0]['filename'] = database.as_posix()
    config['db_clients'][0]['connection_number'] = 1  # production setting (TH-58)
    config['app']['document_root'] = (ROOT / 'public').as_posix()
    (directory / 'config.json').write_text(json.dumps(config), encoding='utf-8')
    base = f'http://127.0.0.1:{port}'
    with (directory / 'server.log').open('w+b') as log:
        server = subprocess.Popen([str(ROOT / 'build/traininghub.exe')], cwd=directory, env=env,
                                  stdout=log, stderr=log, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        try:
            for _ in range(200):
                try:
                    with urllib.request.urlopen(base + '/api/health', timeout=1):
                        break
                except OSError:
                    assert server.poll() is None, 'TH-59 server exited'
                    time.sleep(.05)
            else:
                raise RuntimeError('TH-59 server unavailable')
            with urllib.request.urlopen(base + '/js/recomendacoes.js') as result:
                assert result.code == 200 and b'initRecomendacoes' in result.read()
            node = shutil.which('node') or 'C:/Program Files/nodejs/node.exe'
            markup = Markup()
            markup.feed((ROOT / 'public/index.html').read_text(encoding='utf-8'))
            script = (JS.replace('__MARKUP__', json.dumps(markup.root, ensure_ascii=True))
                      .replace('__BASE__', json.dumps(base)).replace('__BRUNA__', json.dumps(str(LARGE)))
                      .replace('__ATTACK__', json.dumps(ATTACK)))
            result = subprocess.run([node, '--input-type=module', '-'], input=script, text=True,
                                    encoding='utf-8', cwd=ROOT, capture_output=True, timeout=300)
            if result.returncode:
                diagnostic = '\n'.join(line if 'data:text/javascript' not in line else '<data URL module>'
                                       for line in result.stderr.splitlines())
                raise RuntimeError(diagnostic[:3500] + diagnostic[-1500:])
            report = json.loads(result.stdout)
        finally:
            if server.poll() is None:
                server.terminate()
            try:
                server.wait(timeout=5)
            except subprocess.TimeoutExpired:
                server.kill()
                server.wait(timeout=5)
    # Final state written by the screen, read straight from the temporary database.
    with closing(sqlite3.connect(database)) as db:
        statuses = dict(db.execute('SELECT status,COUNT(*) FROM recomendacao GROUP BY status'))
        assert statuses == {'APROVADA': 2, 'REJEITADA': 2, 'RASCUNHO': 2}, statuses
        treino = db.execute('SELECT t.nome FROM aluno_treino a JOIN treino t ON t.id=a.treino_id WHERE a.aluno_id=?',
                            (LARGE,)).fetchone()
        assert treino == ('Treino TH-59',), treino
        assert db.execute('SELECT COUNT(*) FROM treino').fetchone()[0] == 2, 'Only approvals create treinos'
        assert db.execute('PRAGMA foreign_key_check').fetchall() == []
    print(f"TH-59 interface against the real API: {report['checks']} assertions passed; generate, empty result, "
          "distribution by day, adjust/swap/move/reorder/remove, real 400/409, approve, decision by another user, "
          "new restriction blocking approval, reject, roles, injected network/5xx/401, XSS and navigation.", flush=True)


def run():
    development = ROOT / 'data/traininghub.db'
    existed = development.exists()
    before = hashlib.sha256(development.read_bytes()).digest() if existed else None
    try:
        with tempfile.TemporaryDirectory(prefix='th59-', dir=ROOT / 'build') as temporary:
            check(temporary)
    finally:
        if existed:
            assert hashlib.sha256(development.read_bytes()).digest() == before, 'Development database changed'
        else:
            assert not development.exists(), 'Development database created'
    print('TH-59 development database unchanged.' if existed else 'TH-59 development database remained absent.')


if __name__ == '__main__':
    run()
