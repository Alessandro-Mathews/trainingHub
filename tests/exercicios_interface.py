"""TH-48: Exercicios catalog interface, delivered DOM behavior and isolated real HTTP.

Layout checks at 375 px and desktop are a manual Chrome step documented in TH-48.
"""

from contextlib import closing
from html.parser import HTMLParser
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
from auth_fixture import login_client

ROOT = Path(__file__).resolve().parents[1]


class Markup(HTMLParser):
    def __init__(self):
        super().__init__()
        self.root = {"tag": "document", "attrs": {}, "children": []}
        self.stack = [self.root]

    def handle_starttag(self, tag, attrs):
        node = {"tag": tag, "attrs": dict(attrs), "children": []}
        self.stack[-1]["children"].append(node)
        if tag not in {"input", "img", "link", "meta", "br", "hr"}:
            self.stack.append(node)

    def handle_endtag(self, tag):
        if self.stack[-1]["tag"] == tag:
            self.stack.pop()

    def handle_data(self, data):
        self.stack[-1]["children"].append(data)


JS = r'''
import nativeAssert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
let checks=0;
const assert=new Proxy(nativeAssert,{
  apply(target,self,args){checks++;return Reflect.apply(target,self,args);},
  get(target,key){const value=target[key];return typeof value==='function'?(...args)=>{checks++;return value(...args);}:value;},
});
const markup=__MARKUP__;
const dataURL=text=>'data:text/javascript;base64,'+Buffer.from(text).toString('base64');
const apiURL=dataURL(await readFile('public/js/api.js','utf8'));
const api=await import(apiURL);
const source=(await readFile('public/js/exercicios.js','utf8')).replace("'./api.js'",JSON.stringify(apiURL));
let sequence=0;
const moduleURL=()=>dataURL(source+'\n// '+sequence++);

// TH-66: layout mínimo para o line-clamp de 2 linhas (20 px por linha, `layout.chars` caracteres por linha).
const layout={chars:1000};
let windowListeners={};
class Element {
  get scrollHeight() { return Math.ceil(this.textContent.length / layout.chars) * 20; }
  get clientHeight() { return Math.min(Math.ceil(this.textContent.length / layout.chars), 2) * 20; }
  constructor(tag, attrs = {}) {
    this.tagName = tag; this.attributes = {...attrs}; this.children = []; this.listeners = {};
    this.id = attrs.id || ''; this.value = attrs.value || ''; this.defaultValue = this.value;
    this.disabled = 'disabled' in attrs; this.hidden = 'hidden' in attrs;
    this.required = 'required' in attrs; this.type = attrs.type; this.dataset = {};
    for (const [key,value] of Object.entries(attrs)) if (key.startsWith('data-')) this.dataset[key.slice(5)] = value;
    this.classList = { toggle(){}, add(){}, remove(){}, contains(){return false;} };
    this.isConnected = true;
  }
  append(...children) {
    for (const child of children) {
      if (child.tagName === 'fragment') this.append(...child.children);
      else { this.children.push(child); if (typeof child !== 'string') child.parent = this; }
    }
  }
  replaceChildren(...children) { for(const child of this.children) if(typeof child !== 'string') child.isConnected=false; this.children=[]; this.append(...children); }
  set textContent(value) { this.replaceChildren(String(value)); }
  get textContent() { return this.children.map(child => typeof child === 'string' ? child : child.textContent).join(''); }
  set innerHTML(value) { throw new Error('Unsafe HTML sink'); }
  addEventListener(type, callback, options) { (this.listeners[type] ||= []).push({callback, once: options?.once}); }
  async fire(type) {
    const event = {currentTarget:this, target:this, prevented:false, preventDefault(){this.prevented=true;}};
    for (const handler of [...(this.listeners[type] || [])]) {
      if (handler.once) this.listeners[type] = this.listeners[type].filter(item => item !== handler);
      await handler.callback(event);
    }
    return event;
  }
  setAttribute(key,value) { this.attributes[key]=value; }
  getAttribute(key) { return this.attributes[key]; }
  removeAttribute(key) { delete this.attributes[key]; }
  focus() { document.activeElement=this; }
  querySelectorAll(selector) {
    const matches = [];
    for (const child of this.children) if (typeof child !== 'string') {
      if (selector.split(',').map(s=>s.trim()).includes(child.tagName)) matches.push(child);
      matches.push(...child.querySelectorAll(selector));
    }
    return matches;
  }
  setCustomValidity(value) { this.validation=value; }
  get validity() { return {valid:this.disabled || (!this.validation && (!this.required || !!this.value))}; }
  reportValidity() { return this.querySelectorAll('input, select, textarea').every(input => input.validity.valid); }
  reset() { for (const input of this.querySelectorAll('input, select, textarea')) input.value=input.defaultValue; }
}

let root;
function fixture() {
  function build(node) {
    if (typeof node === 'string') return node;
    const element = new Element(node.tag,node.attrs);
    element.append(...node.children.map(build));
    if (node.tag === 'select') { element.value=element.children.find(child=>child.tagName==='option')?.value || ''; element.defaultValue=element.value; }
    return element;
  }
  root=build(markup);
  const all = () => { const result=[]; function walk(node){ if(typeof node==='string')return; result.push(node); node.children.forEach(walk); } walk(root); return result; };
  const hasClass=(node,name)=>(node.attributes.class||'').split(/\s+/).includes(name);
  globalThis.document = {
    getElementById(id){return all().find(element=>element.id===id) || null;},
    createElement(tag){return new Element(tag);}, createDocumentFragment(){return new Element('fragment');},
    querySelectorAll(selector){
      if(selector==='[data-page]')return all().filter(node=>node.dataset.page);
      if(selector==='.admin-context')return all().filter(node=>hasClass(node,'admin-context'));
      if(selector==='.modules-label, .nav-item.unavailable')return all().filter(node=>hasClass(node,'modules-label')||hasClass(node,'unavailable'));
      return [];
    },
  };
  const instances = new Map();
  class Modal {
    static getInstance(element){return instances.get(element);}
    static getOrCreateInstance(element){if(!instances.has(element))instances.set(element,new Modal(element));return instances.get(element);}
    constructor(element){this.element=element;this.shown=false;}
    show(){if(this.shown)return;this.shown=true;this.element.hidden=false;return this.element.fire('shown.bs.modal');}
    async hide(){
      if(!this.shown)return;
      const event=await this.element.fire('hide.bs.modal');
      if(event.prevented)return;
      this.shown=false;this.element.hidden=true;await this.element.fire('hidden.bs.modal');
    }
  }
  windowListeners={};
  globalThis.window = {bootstrap:{Modal,Offcanvas:{getInstance(){return null;}}},addEventListener(type,callback){(windowListeners[type]||=[]).push(callback);}};
  globalThis.location = {hash:'#exercicios',destinations:[],replace(path){this.destinations.push(path);if(path.startsWith('#'))this.hash=path;}};
  return document.getElementById;
}

const academy='9007199254740993';
const large='9223372036854775806';
const admin={userId:'100',academiaId:academy,perfilId:'90',role:'ADMIN'};
const exercise=(overrides={})=>({id:large,academia_id:academy,nome:'Supino Inclinado',descricao:'Banco a 30 graus.\r\nCarga moderada.',
  grupo_muscular:'Peitoral',ativo:true,criado_em:'2026-12-02 12:00:00',...overrides});
const catalog=()=>[exercise(),exercise({id:'2',nome:'Abdômen Crunch',descricao:null,grupo_muscular:'Abdômen'}),
  exercise({id:'3',nome:'Remada Curvada',descricao:null,grupo_muscular:'Costas',ativo:false})];
const response=(value,status=200)=>new Response(typeof value==='string'?value:JSON.stringify(value),{status});
const wire=value=>Array.isArray(value)?'['+value.map(wire).join(',')+']':api.serializeBody(value);
let e,module,calls,records,getMode,writeMode;
const writes=()=>calls.filter(call=>call.method!=='GET');
const gets=()=>calls.filter(call=>call.method==='GET');
async function tick(){for(let index=0;index<8;index++)await new Promise(resolve=>setImmediate(resolve));}
function serve(url,options){
  calls.push({url,...options});
  assert(!url.includes('?'),'The catalog never sends query parameters');
  if(options.method==='GET'){
    if(getMode==='network')throw new TypeError('private detail');
    if(typeof getMode==='number')return response('private detail',getMode);
    if(url==='/api/exercicios')return response(wire([...records.values()]));
    const value=records.get(url.split('/')[3]);
    return value?response(wire(value)):response('{}',404);
  }
  if(typeof writeMode==='number')return response('private detail',writeMode);
  const dto=api.parseJson(options.body);
  assert.deepEqual(Object.keys(dto),url.endsWith('/status')?['ativo']:['nome','descricao','grupo_muscular']);
  const saved=options.method==='POST'?exercise({...dto,id:'4'}):{...records.get(url.split('/')[3]),...dto};
  records.set(saved.id,saved);
  return response(wire(saved),options.method==='POST'?201:200);
}
async function setup(values=catalog(),actor=admin){
  e=fixture();calls=[];getMode=null;writeMode=null;
  records=new Map(values.map(value=>[value.id,value]));
  globalThis.fetch=async(url,options)=>serve(url,options);
  module=await import(moduleURL());module.initExercicios(actor);
  await module.visitExercicios();await tick();
}
const rows=()=>e('exercicios-rows').children;
const names=()=>rows().map(row=>row.children[0].children[1].textContent);
const manageButtons=()=>e('exercicios-rows').querySelectorAll('button').filter(button=>button.dataset.manage==='true');
async function filter(id,value){e(id).value=value;await e(id).fire(id==='exercicios-search'?'input':'change');}
async function save(kind='form'){await (kind==='form'?e('exercicio-form').fire('submit'):e('exercicio-status-submit').fire('click'));await tick();}
const bodies={};

// Listing: rows, count, exact IDs, empty catalog and read errors.
await setup();
assert.deepEqual(names(),['Supino Inclinado','Abdômen Crunch','Remada Curvada']);
assert.equal(e('exercicios-count').textContent,'3 exercícios');
assert.equal(e('exercicios-table-container').hidden,false);
assert.equal(e('exercicios-group-filter').children.filter(node=>node.tagName==='option').length,12);
assert.match(rows()[2].textContent,/Inativo/);
assert.equal(e('create-exercicio').hidden,false);assert.equal(e('create-exercicio').disabled,false);
assert.equal(e('exercicios-actions-header').hidden,false);assert.equal(manageButtons().length,6);
// TH-67/TH-66: "▶ Vídeo" in the Ações column (YouTube search, new tab, no opener/referrer), also for INSTRUTOR.
for(const actor of [admin,{...admin,role:'INSTRUTOR'}]){
  await setup(catalog(),actor);
  assert.deepEqual(rows().map(row=>row.children[4].querySelectorAll('a').map(link=>[link.textContent,link.getAttribute('href'),
    link.getAttribute('target'),link.getAttribute('rel')])[0]),
    [['Vídeo','https://www.youtube.com/results?search_query=Supino%20Inclinado%20execu%C3%A7%C3%A3o','_blank','noopener noreferrer'],
     ['Vídeo','https://www.youtube.com/results?search_query=Abd%C3%B4men%20Crunch%20execu%C3%A7%C3%A3o','_blank','noopener noreferrer'],
     ['Vídeo','https://www.youtube.com/results?search_query=Remada%20Curvada%20execu%C3%A7%C3%A3o','_blank','noopener noreferrer']]);
  assert(!calls.some(call=>call.url.includes('youtube')),'No request to YouTube');
}
await setup([]);
assert.match(e('exercicios-state').textContent,/Nenhum exercício cadastrado/);assert.equal(e('exercicios-empty-create').disabled,false);
for(const [mode,message] of [[500,/servidor/],['network',/conectar/],[403,/Sem permissão/]]){
  e=fixture();calls=[];records=new Map();getMode=mode;globalThis.fetch=async(url,options)=>serve(url,options);
  module=await import(moduleURL());module.initExercicios(admin);await module.visitExercicios();
  assert.equal(e('exercicios-error').hidden,false);assert.match(e('exercicios-error').textContent,message);
  assert.equal(e('exercicios-table-container').hidden,true);assert.doesNotMatch(e('exercicios-error').textContent,/private/);
  getMode=null;await e('retry-exercicios').fire('click');assert.equal(e('exercicios-error').hidden,true);
}

// TH-66: "Ver mais" só para descrição truncada; expande com aria-expanded; o resize (com debounce) mede de novo.
{
  layout.chars=60;
  const long='Execução lenta e controlada, sem impulso. '.repeat(10);
  await setup([exercise({descricao:long}),exercise({id:'2',nome:'Abdômen Crunch',descricao:'Curta.',grupo_muscular:'Abdômen'}),
    exercise({id:'3',nome:'Remada Curvada',descricao:null,grupo_muscular:'Costas'})]);
  const toggle=name=>rows().find(row=>row.children[0].children[1].textContent===name).children[1].querySelectorAll('button')[0];
  const longToggle=toggle('Supino Inclinado');
  assert.equal(longToggle.hidden,false);assert.equal(longToggle.textContent,'Ver mais');
  assert.equal(longToggle.getAttribute('aria-expanded'),'false');
  assert.equal(longToggle.getAttribute('aria-controls'),`exercicio-description-${large}`);
  assert.equal(longToggle.getAttribute('aria-label'),'Ver mais: descrição de Supino Inclinado');
  assert.equal(toggle('Abdômen Crunch').hidden,true,'Short descriptions show no control');
  assert.equal(toggle('Remada Curvada'),undefined,'No description, no control');
  await longToggle.fire('click');
  assert.equal(longToggle.getAttribute('aria-expanded'),'true');assert.equal(longToggle.textContent,'Ver menos');
  assert.equal(longToggle.getAttribute('aria-label'),'Ver menos: descrição de Supino Inclinado');
  await longToggle.fire('click');assert.equal(longToggle.getAttribute('aria-expanded'),'false');
  const resize=async()=>{for(let index=0;index<3;index++)for(const callback of windowListeners.resize||[])callback();await new Promise(resolve=>setTimeout(resolve,200));};
  assert.equal((windowListeners.resize||[]).length,1);
  layout.chars=10000;await resize();assert.equal(longToggle.hidden,true,'Wider window: no longer truncated');
  layout.chars=60;await resize();assert.equal(longToggle.hidden,false,'Narrower window: truncated again');
  await longToggle.fire('click');layout.chars=10000;await resize();assert.equal(longToggle.hidden,false,'Expanded keeps its control');
  layout.chars=1000;
}

// Create: whitespace name and missing group are rejected locally; empty description becomes null.
await setup();await e('create-exercicio').fire('click');
e('exercicio-name').value='   ';e('exercicio-group').value='Costas';await save();assert.equal(writes().length,0);
e('exercicio-name').value='Puxada Frontal';e('exercicio-group').value='';await save();assert.equal(writes().length,0);
e('exercicio-group').value='Costas';await save();
assert.equal(writes()[0].url,'/api/exercicios');assert.equal(writes()[0].method,'POST');
assert.deepEqual(api.parseJson(writes()[0].body),{nome:'Puxada Frontal',descricao:null,grupo_muscular:'Costas'});
bodies.create=writes()[0].body;
assert.match(e('exercicios-feedback').textContent,/cadastrado com sucesso/);assert.equal(e('exercicio-form-modal').hidden,true);
assert(names().includes('Puxada Frontal'));assert.equal(gets().at(-1).url,'/api/exercicios');

// Edit: the large ID stays exact; an untouched description is preserved, a cleared one becomes null.
await setup();await manageButtons()[0].fire('click');
assert.equal(gets().at(-1).url,`/api/exercicios/${large}`);
assert.equal(e('exercicio-name').value,'Supino Inclinado');assert.equal(e('exercicio-group').value,'Peitoral');
e('exercicio-name').value='Supino Inclinado com Halteres';await save();
assert.equal(writes()[0].url,`/api/exercicios/${large}`);assert.equal(writes()[0].method,'PUT');
assert.deepEqual(api.parseJson(writes()[0].body),{nome:'Supino Inclinado com Halteres',descricao:'Banco a 30 graus.\r\nCarga moderada.',grupo_muscular:'Peitoral'});
bodies.edit=writes()[0].body;
assert.match(e('exercicios-feedback').textContent,/atualizado com sucesso/);
await manageButtons()[0].fire('click');e('exercicio-description').value='';await e('exercicio-description').fire('input');await save();
assert.equal(api.parseJson(writes()[1].body).descricao,null);

// Status: confirmation, exact route and body, reactivation.
await setup();await manageButtons()[1].fire('click');
assert.match(e('exercicio-status-question').textContent,/Desativar o exercício Supino Inclinado/);
assert.match(e('exercicio-status-explanation').textContent,/treinos que já o utilizam/);
await save('status');
assert.equal(writes()[0].url,`/api/exercicios/${large}/status`);assert.deepEqual(api.parseJson(writes()[0].body),{ativo:false});
bodies.status=writes()[0].body;
assert.match(e('exercicios-feedback').textContent,/desativado com sucesso/);assert.match(rows()[0].textContent,/Inativo/);
await manageButtons()[1].fire('click');await save('status');assert.deepEqual(api.parseJson(writes()[1].body),{ativo:true});

// Search ignores case and accents; group and status filters combine; empty result offers a reset.
await setup();
await filter('exercicios-search','  abdomen ');assert.deepEqual(names(),['Abdômen Crunch']);
assert.equal(e('exercicios-count').textContent,'1 de 3 exercícios');
await filter('exercicios-search','SUPINO');assert.deepEqual(names(),['Supino Inclinado']);
await filter('exercicios-search','');await filter('exercicios-group-filter','Costas');assert.deepEqual(names(),['Remada Curvada']);
await filter('exercicios-status-filter','ativos');assert.equal(rows().length,0);
assert.equal(e('exercicios-table-container').hidden,true);assert.match(e('exercicios-state').textContent,/Nenhum exercício corresponde/);
await e('exercicios-empty-clear').fire('click');
assert.deepEqual(names(),['Supino Inclinado','Abdômen Crunch','Remada Curvada']);assert.equal(e('exercicios-status-filter').value,'');
await filter('exercicios-status-filter','inativos');assert.deepEqual(names(),['Remada Curvada']);
assert.equal(gets().length,1,'Filters never request the API');
// A saved item outside the active filter is announced.
await filter('exercicios-status-filter','ativos');await manageButtons()[1].fire('click');
await save('status');assert.match(e('exercicios-feedback').textContent,/não aparece com os filtros atuais/);

// 409 keeps the form open; an unconfirmed write is never resent and the list is reloaded.
await setup();await e('create-exercicio').fire('click');writeMode=409;
e('exercicio-name').value='Supino Inclinado';e('exercicio-group').value='Peitoral';await save();
assert.equal(e('exercicio-form-modal').hidden,false);assert.match(e('exercicio-form-feedback').textContent,/Conflito nos dados/);
assert.equal(writes().length,1);
writeMode=500;const readsBefore=gets().length;await save();
assert.equal(writes().length,2);assert.equal(e('exercicio-form-modal').hidden,true);
assert.equal(e('exercicios-uncertain').hidden,false);assert.match(e('exercicios-uncertain').textContent,/pode ter sido concluída/);
assert.equal(gets().length,readsBefore+1);assert.equal(gets().at(-1).url,'/api/exercicios');
await tick();assert.equal(writes().length,2,'No automatic retry');

// INSTRUTOR: list and filters without management controls.
await setup(catalog(),{...admin,role:'INSTRUTOR'});
assert.equal(rows().length,3);assert.equal(manageButtons().length,0);
assert.equal(e('create-exercicio').hidden,true);assert.equal(e('exercicios-actions-header').hidden,false);
assert(rows().every(row=>row.children.length===5));assert.equal(manageButtons().length,0,'INSTRUTOR: only the video link in Ações');
await filter('exercicios-group-filter','Peitoral');assert.deepEqual(names(),['Supino Inclinado']);
await e('create-exercicio').fire('click');assert.equal(window.bootstrap.Modal.getInstance(e('exercicio-form-modal')),undefined);
await setup([],{...admin,role:'INSTRUTOR'});assert.equal(e('exercicios-empty-create'),null);
assert.equal(writes().length,0);

// app.js: the page is reachable by ADMIN, GESTOR and INSTRUTOR, never by ALUNO.
const stub=names=>dataURL(names.map(name=>`export function ${name}(){}`).join('\n'));
for(const role of ['ADMIN','GESTOR','INSTRUTOR','ALUNO']){
  e=fixture();calls=[];records=new Map(catalog().map(value=>[value.id,value]));getMode=null;writeMode=null;
  globalThis.fetch=async(url,options={})=>{
    if(url==='/api/auth/me'){calls.push({url,method:'GET'});return response(api.serializeBody({...admin,role}));}
    if(url==='/api/me/matriculas'||url.startsWith('/api/health')||url==='/api/academias'){calls.push({url,method:'GET'});return response('[]');}
    return serve(url,{method:'GET',...options});
  };
  const app=(await readFile('public/js/app.js','utf8')).replace("'./api.js'",JSON.stringify(apiURL))
    .replace("'./exercicios.js'",JSON.stringify(moduleURL()))
    .replace("'./meu-treino.js'",JSON.stringify(stub(['initMeuTreino','visitMeuTreino','leaveMeuTreino','resetMeuTreino'])))
    .replace("'./treinos.js'",JSON.stringify(stub(['initTreinos','visitTreinos','leaveTreinos'])))
    .replace("'./recomendacoes.js'",JSON.stringify(stub(['initRecomendacoes','visitRecomendacoes','leaveRecomendacoes'])))
    .replace("'./academias.js'",JSON.stringify(stub(['loadAcademias'])))
    .replace("'./alunos.js'",JSON.stringify(stub(['initAlunos','visitAlunos'])))
    .replace("'./instrutores.js'",JSON.stringify(stub(['initInstrutores','visitInstrutores'])))
    .replace("'./planos.js'",JSON.stringify(stub(['initPlanos','visitPlanos','leavePlanos'])))
    .replace("'./matriculas.js'",JSON.stringify(stub(['initMatriculas','visitMatriculas','leaveMatriculas','resetMatriculas'])))
    .replace("'./minhas-matriculas.js'",JSON.stringify(stub(['initMinhasMatriculas','visitMinhasMatriculas','leaveMinhasMatriculas','resetMinhasMatriculas'])));
  await import(dataURL(app+'\n// app '+sequence++));await tick();
  const link=document.querySelectorAll('[data-page]').find(node=>node.dataset.page==='exercicios');
  const listed=calls.some(call=>call.url==='/api/exercicios');
  if(role==='ALUNO'){
    assert.equal(link.hidden,true);assert.equal(e('exercicios').hidden,true);
    assert.equal(location.hash,'#minhas-matriculas');assert.equal(listed,false);
  } else {
    assert.equal(link.hidden,false);assert.equal(e('exercicios').hidden,false);
    assert.equal(document.title,'Exercícios | TrainingHub');assert.equal(listed,true);
    assert.equal(rows().length,3);assert.equal(manageButtons().length,role==='INSTRUTOR'?0:6);
  }
  assert.equal(calls.some(call=>call.method!=='GET'),false);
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
        raise RuntimeError(result.stderr[-4500:])
    report = json.loads(result.stdout)
    print(f"TH-48 JavaScript/DOM: {report['checks']} assertions passed; list, create, edit, status, filters, "
          "uncertain write and role visibility.", flush=True)
    return report['bodies']


def check_http(bodies):
    env = dict(os.environ)
    env['PATH'] = str(ROOT / 'build') + os.pathsep + env['PATH']
    encoded = subprocess.check_output([str(ROOT / 'build/security-tests/security_tests.exe'), '--fixture-hash'],
                                      env=env, text=True).strip()
    checked = 0
    with tempfile.TemporaryDirectory(prefix='th48-', dir=ROOT / 'build') as temporary:
        directory = Path(temporary)
        database = directory / 'exercicios.db'
        with closing(sqlite3.connect(database)) as db:
            for migration in sorted((ROOT / 'migrations').glob('*.sql')):
                db.executescript(migration.read_text(encoding='utf-8'))
            db.execute('INSERT INTO academia(id,nome) VALUES(1,?)', ('A',))
            roles = dict(db.execute('SELECT nome,id FROM perfil'))
            for identity, role in ((100, 'Administrador'), (101, 'Instrutor'), (102, 'Aluno')):
                db.execute('INSERT INTO usuario(id,academia_id,perfil_id,nome,email,senha_hash) VALUES(?,1,?,?,?,?)',
                           (identity, roles[role], role, f'u{identity}@example.test', encoded))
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
                    raise RuntimeError('TH-48 server unavailable')
                admin, instructor, student = (login_client(base, 1, f'u{identity}@example.test') for identity in (100, 101, 102))

                def request(method, path, body=None, status=200, actor=None):
                    nonlocal checked
                    data = body.encode() if isinstance(body, str) else None
                    req = urllib.request.Request(base + path, method=method, data=data, headers={'Content-Type': 'application/json'})
                    try:
                        result = (actor or admin).open(req, timeout=15)
                    except urllib.error.HTTPError as error:
                        result = error
                    with result:
                        content = result.read()
                        assert result.code == status, (method, path, result.code, status, content)
                        checked += 1
                        return json.loads(content)

                # Bodies produced by the interface are accepted by the real API.
                created = request('POST', '/api/exercicios', bodies['create'], 201)
                assert {key: created[key] for key in ('nome', 'descricao', 'grupo_muscular', 'ativo')} == {
                    **json.loads(bodies['create']), 'ativo': True}
                path = f"/api/exercicios/{created['id']}"
                edited = request('PUT', path, bodies['edit'])
                assert {key: edited[key] for key in ('nome', 'descricao', 'grupo_muscular')} == json.loads(bodies['edit'])
                assert request('PUT', path + '/status', bodies['status'])['ativo'] is False
                assert request('GET', '/api/exercicios', actor=instructor) == [request('GET', path)]
                request('POST', '/api/exercicios', bodies['create'], 403, instructor)
                request('PUT', path + '/status', bodies['status'], 403, instructor)
                request('GET', '/api/exercicios', status=403, actor=student)
                with closing(sqlite3.connect(database)) as db:
                    assert db.execute('SELECT nome,descricao,grupo_muscular,ativo FROM exercicio').fetchall() == [
                        (edited['nome'], edited['descricao'], edited['grupo_muscular'], 0)]
                with urllib.request.urlopen(base + '/js/exercicios.js') as result:
                    assert result.code == 200 and b'initExercicios' in result.read()
                checked += 1
            finally:
                if server.poll() is None:
                    server.terminate()
                try:
                    server.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    server.kill()
                    server.wait(timeout=5)
    print(f'TH-48 real HTTP: {checked} checks passed; interface bodies accepted, instructor read-only, student denied.',
          flush=True)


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
    print('TH-48 development database unchanged.' if existed else 'TH-48 development database remained absent.')


if __name__ == '__main__':
    run()
