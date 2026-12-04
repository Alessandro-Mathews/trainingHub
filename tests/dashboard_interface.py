"""TH-66: Dashboard (public/js/dashboard.js), comportamento no DOM.

Cobre a contagem animada (aria-live só no valor final, prefers-reduced-motion e navegador
sem requestAnimationFrame), o "Panorama" com os mini gráficos em SVG (dados, total, limite de
5 barras, planos inativos fora, falha que esconde o gráfico) e as rotas chamadas por perfil
(o INSTRUTOR não consulta planos, matrículas nem usuários; o ALUNO não consulta nada).
O módulo só lê rotas já cobertas pelas suítes HTTP de cada módulo; aqui a API é simulada.
"""

import json
from pathlib import Path
import shutil
import subprocess
import sys

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]

JS = r'''
import nativeAssert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
let checks=0;
const assert=new Proxy(nativeAssert,{get(target,key){const value=target[key];
  return typeof value==='function'?(...args)=>{checks++;return value.apply(target,args);}:value;},
  apply(target,self,args){checks++;return target(...args);}});
const dataURL=text=>'data:text/javascript;base64,'+Buffer.from(text).toString('base64');
const apiURL=dataURL(`
export async function getAuthContext(){ return globalThis.__context; }
export async function getJson(path){
  globalThis.__calls.push(path);
  const value=globalThis.__routes[path];
  if(value===undefined||value instanceof Error) throw value||new Error('not found '+path);
  return JSON.parse(JSON.stringify(value));
}`);
const source=(await readFile('public/js/dashboard.js','utf8')).replace("'./api.js'",JSON.stringify(apiURL));
assert(!source.includes('innerHTML'),'Dashboard never writes HTML');
let sequence=0;

class El {
  constructor(tag,{id='',cls='',hidden=false}={}){
    this.tagName=tag;this.id=id;this.className=cls;this.hidden=hidden;this.attributes={};this.children=[];
    this.dataset={};this.parent=null;this.own='';this.history=[];
  }
  setAttribute(key,value){this.attributes[key]=String(value);if(key==='class')this.className=String(value);}
  getAttribute(key){return this.attributes[key]??null;}
  append(...nodes){for(const node of nodes){this.children.push(node);node.parent=this;}}
  replaceChildren(...nodes){this.children=[];this.own='';this.append(...nodes);}
  set textContent(value){this.children=[];this.own=String(value);this.history.push([this.own,this.getAttribute('aria-live')]);}
  get textContent(){return this.own+this.children.map(node=>node.textContent).join('');}
  set innerHTML(value){throw new Error('Unsafe HTML sink');}
  closest(selector){let node=this;while(node&&!node.className.split(' ').includes(selector.slice(1)))node=node.parent;return node;}
  all(tag){return this.children.flatMap(node=>[...(node.tagName===tag?[node]:[]),...node.all(tag)]);}
}

let ids,shortcuts;
function fixture(){
  ids=new Map();
  const add=(node)=>{ids.set(node.id,node);return node;};
  for(const name of ['dashboard-role','dashboard-greeting','dashboard-label-alunos']) add(new El('p',{id:name}));
  for(const name of ['alunos','exercicios','treinos','rascunhos']){
    const card=new El('article',{cls:'panel metric-card'});
    const count=add(new El('p',{id:`dashboard-count-${name}`}));count.setAttribute('aria-live','polite');count.own='—';
    const note=add(new El('p',{id:`dashboard-note-${name}`}));note.dataset.ok=`ok ${name}`;
    card.append(count,note);
  }
  const column=new El('div',{cls:'col-md-4'});column.append(add(new El('p',{id:'academias-total'})));
  add(new El('div',{id:'dashboard-charts',hidden:true}));
  for(const name of ['recomendacoes','planos']){
    add(new El('article',{id:`dashboard-chart-${name}`,hidden:true}));
    add(new El('div',{id:`dashboard-chart-${name}-body`}));add(new El('span',{id:`dashboard-chart-${name}-total`}));
  }
  shortcuts=[['ADMIN GESTOR INSTRUTOR'],['ADMIN GESTOR']].map(([roles])=>{const link=new El('a',{hidden:true});link.dataset.roles=roles;return link;});
  globalThis.document={getElementById:id=>ids.get(id)??null,
    querySelectorAll:selector=>{assert.equal(selector,'#dashboard-shortcuts [data-roles]');return shortcuts;},
    createElementNS:(namespace,tag)=>{assert.equal(namespace,'http://www.w3.org/2000/svg');return new El(tag);}};
}
const e=id=>ids.get(id);
let frames=[];
const flush=async(offset)=>{const queue=frames;frames=[];for(const callback of queue)callback(performance.now()+offset);await tick();};
async function tick(){for(let index=0;index<10;index++)await new Promise(resolve=>setImmediate(resolve));}

async function setup({role='ADMIN',routes={},reduced=false,raf=true}={}){
  fixture();frames=[];
  globalThis.__context={userId:'100',academiaId:'9007199254740993',role};
  globalThis.__routes=routes;globalThis.__calls=[];
  globalThis.location={hash:'#dashboard'};
  globalThis.window={addEventListener(){}};
  globalThis.matchMedia=(query)=>{assert.equal(query,'(prefers-reduced-motion: reduce)');return {matches:reduced};};
  if(raf)globalThis.requestAnimationFrame=(callback)=>{frames.push(callback);return frames.length;};
  else delete globalThis.requestAnimationFrame;
  await import(dataURL(source+'\n// '+sequence++));
  await tick();
}

const list=n=>Array.from({length:n},(_,index)=>({id:String(index+1)}));
const plan=(id,nome,ativo=true)=>({id,nome,ativo});
const matricula=(plano_id,aluno_id,situacao='ATIVA')=>({plano_id,aluno_id,situacao});
const XSS='<img src=x onerror=alert(1)>';
const adminRoutes=()=>({
  '/api/alunos':list(5),'/api/exercicios':list(23),'/api/treinos':[],'/api/recomendacoes?status=RASCUNHO':list(2),
  '/api/usuarios/100?academia_id=9007199254740993':{nome:'Ana'},
  '/api/recomendacoes':[{status:'RASCUNHO'},{status:'RASCUNHO'},{status:'APROVADA'},{status:'REJEITADA'}],
  '/api/planos':[plan('9223372036854775806','Mensal'),plan('2','Trimestral'),plan('3',XSS),plan('4','Anual'),
    plan('5','Semestral'),plan('6','Diária'),plan('7','Antigo',false)],
  '/api/matriculas':[matricula('9223372036854775806','10'),matricula('9223372036854775806','10'),matricula('9223372036854775806','11'),
    matricula('2','12'),matricula('3','13'),matricula('4','14'),matricula('5','15'),matricula('6','16'),
    matricula('7','17'),matricula('2','18','INATIVA'),matricula('2','19','CANCELADA')],
});

// 1. ADMIN: contagem animada; o aria-live fica desligado durante a animação e o valor final é escrito com ele ligado.
{
  await setup({routes:adminRoutes()});
  const count=e('dashboard-count-alunos');
  assert.equal(count.getAttribute('aria-live'),'off');assert.equal(count.closest('.metric-card').getAttribute('aria-busy'),'false');
  assert.equal(e('dashboard-note-alunos').textContent,'Cadastrados na academia');
  await flush(300);
  const middle=Number(count.textContent);assert(middle>0&&middle<5,`intermediate value ${count.textContent}`);
  assert.equal(count.getAttribute('aria-live'),'off');
  await flush(700);assert.equal(count.getAttribute('aria-live'),'polite');assert.notEqual(count.textContent,'5');
  await flush(800);assert.equal(count.textContent,'5');assert.equal(count.getAttribute('aria-live'),'polite');
  assert.deepEqual(count.history[0],['—','polite'],'Reset before the request');
  assert(count.history.slice(1,-1).every(([,live])=>live==='off'),'Only the final value is written with aria-live on');
  assert.deepEqual(count.history.at(-1),['5','polite']);
  assert.equal(e('dashboard-count-exercicios').textContent,'23');
  assert.equal(e('dashboard-count-treinos').textContent,'0','Zero shows directly');
  assert.deepEqual(e('dashboard-count-treinos').history,[['—','polite'],['0','polite']]);
  assert.equal(e('dashboard-count-rascunhos').textContent,'2');
  assert.equal(e('dashboard-greeting').textContent,'Olá, Ana. Você está no painel de Administrador.');
  assert.deepEqual(shortcuts.map(link=>link.hidden),[false,false]);
  assert.equal(e('academias-total').closest('.col-md-4').hidden,false);
  // Panorama: recomendações por status.
  assert.equal(e('dashboard-charts').hidden,false);
  assert.equal(e('dashboard-chart-recomendacoes').hidden,false);
  const rec=e('dashboard-chart-recomendacoes-body').children[0];
  assert.equal(rec.tagName,'svg');assert.equal(rec.getAttribute('role'),'img');
  assert.equal(rec.getAttribute('aria-label'),'Recomendações por status: Rascunho, 2; Aprovada, 1; Rejeitada, 1.');
  assert.equal(e('dashboard-chart-recomendacoes-total').textContent,'4 no total');
  const fills=svg=>svg.all('rect').filter(node=>node.getAttribute('class').startsWith('bar-fill'));
  assert.deepEqual(fills(rec).map(node=>node.getAttribute('width')),['50%','25%','25%']);
  assert.deepEqual(fills(rec).map(node=>node.getAttribute('class')),['bar-fill tone-warning','bar-fill tone-success','bar-fill tone-danger']);
  // Alunos ativos por plano: distintos, só ATIVA, só planos ativos, até 5 barras; o total soma todos os planos.
  assert.equal(e('dashboard-chart-planos').hidden,false);
  const planos=e('dashboard-chart-planos-body').children[0];
  assert.equal(fills(planos).length,5,'At most 5 bars');
  const labels=planos.all('text').filter(node=>node.getAttribute('class')==='bar-label').map(node=>node.textContent);
  assert.equal(labels[0],'Mensal');assert(!labels.includes('Antigo'),'Inactive plans stay out');
  assert.equal(planos.all('text').filter(node=>node.getAttribute('class')==='bar-value')[0].textContent,'2');
  assert.equal(e('dashboard-chart-planos-total').textContent,'7 alunos','Total counts every active plan, not only the 5 bars');
  assert(labels.includes(XSS.slice(0,21)+'…'),'Long plan names are cut, and stay text');
  assert(__calls.includes('/api/planos')&&__calls.includes('/api/matriculas'));
}

// 2. prefers-reduced-motion: o valor final aparece direto, sem desligar o aria-live.
{
  await setup({routes:adminRoutes(),reduced:true});
  assert.equal(frames.length,0);
  for(const name of ['alunos','exercicios','rascunhos']){
    assert.equal(e(`dashboard-count-${name}`).getAttribute('aria-live'),'polite');
    assert.equal(e(`dashboard-count-${name}`).history.length,2);
  }
  assert.equal(e('dashboard-count-alunos').textContent,'5');
}

// 3. Navegador sem requestAnimationFrame: valor direto.
{
  await setup({routes:adminRoutes(),raf:false});
  assert.equal(e('dashboard-count-exercicios').textContent,'23');assert.equal(e('dashboard-count-exercicios').getAttribute('aria-live'),'polite');
}

// 4. INSTRUTOR: alunos vinculados; nunca consulta planos, matrículas nem usuários; Academias oculto.
{
  const routes={'/api/me/alunos':list(2),'/api/exercicios':list(3),'/api/treinos':list(1),'/api/recomendacoes?status=RASCUNHO':[],
    '/api/recomendacoes':[{status:'APROVADA'}]};
  await setup({role:'INSTRUTOR',routes,reduced:true});
  assert.deepEqual([...__calls].sort(),['/api/exercicios','/api/me/alunos','/api/recomendacoes','/api/recomendacoes?status=RASCUNHO','/api/treinos']);
  assert.equal(e('dashboard-label-alunos').textContent,'Meus alunos');assert.equal(e('dashboard-note-alunos').textContent,'Vinculados a você');
  assert.deepEqual(shortcuts.map(link=>link.hidden),[false,true]);
  assert.equal(e('academias-total').closest('.col-md-4').hidden,true);
  assert.equal(e('dashboard-chart-recomendacoes').hidden,false);assert.equal(e('dashboard-chart-planos').hidden,true);
  assert.equal(e('dashboard-chart-recomendacoes-total').textContent,'1 no total');
}

// 5. ALUNO: o Dashboard administrativo não consulta nada.
{
  await setup({role:'ALUNO',routes:adminRoutes()});
  assert.deepEqual(__calls,[]);assert.equal(e('dashboard-charts').hidden,true);assert.equal(e('dashboard-count-alunos').textContent,'—');
}

// 6. Falhas: gráfico oculto, contador com "—", nada bloqueia o restante.
{
  const routes=adminRoutes();routes['/api/recomendacoes']=new Error('500');routes['/api/matriculas']=new Error('0');
  routes['/api/alunos']=new Error('503');
  await setup({routes,reduced:true});
  assert.equal(e('dashboard-charts').hidden,true);
  assert.equal(e('dashboard-chart-recomendacoes').hidden,true);assert.equal(e('dashboard-chart-planos').hidden,true);
  assert.equal(e('dashboard-count-alunos').textContent,'—');assert.equal(e('dashboard-note-alunos').textContent,'Indisponível no momento');
  assert.equal(e('dashboard-count-exercicios').textContent,'23');
  // Lista vazia: sem gráfico.
  const empty=adminRoutes();empty['/api/recomendacoes']=[];empty['/api/planos']=[];
  await setup({routes:empty,reduced:true});
  assert.equal(e('dashboard-charts').hidden,true);
}

console.log(JSON.stringify({checks}));
'''


def main():
    node = shutil.which('node') or 'C:/Program Files/nodejs/node.exe'
    result = subprocess.run([node, '--input-type=module', '-'], input=JS, text=True, encoding='utf-8',
                            cwd=ROOT, capture_output=True)
    if result.returncode:
        diagnostic = '\n'.join(line if 'data:text/javascript' not in line else '<data URL module>'
                               for line in result.stderr.splitlines())
        raise RuntimeError(diagnostic[:4000])
    report = json.loads(result.stdout)
    print(f"TH-66 dashboard JavaScript/DOM: {report['checks']} assertions passed; animated counters with aria-live "
          "on the final value only, reduced motion, SVG charts (status, active students per plan, 5-bar limit, "
          "total over all plans), routes per role and failures.", flush=True)


if __name__ == '__main__':
    main()
