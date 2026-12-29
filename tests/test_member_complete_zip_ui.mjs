import {test} from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';
const src=fs.readFileSync(new URL('../web_v1_static_preview/member-complete-zip.js',import.meta.url),'utf8');
const origin='https://cikgulaju-web.onrender.com';
const alias='transisi-perdana-2027';
const valid={alias,label:'Set lengkap (ujian)',detail:'RPH',bytes:83659465};
function harness(responses,visible=true){
 let callback;const clicks=[],calls=[];
 class Node {
  constructor(tag='div'){this.tag=tag;this.children=[];this.hidden=false;this.textContent='';this.style={};}
  append(...nodes){for(const n of nodes){this.children.push(n);n.parent=this;}}
  replaceChildren(){this.children=[];}
  click(){if(this.tag==='a')clicks.push(this.href);return this.onclick?.();}
  remove(){if(this.parent)this.parent.children=this.parent.children.filter(x=>x!==this);}
 }
 const view=new Node(),box=new Node(),list=new Node(),status=new Node(),body=new Node();view.hidden=!visible;box.hidden=true;
 const map={'view-rph-zip':view,'member-complete-zip':box,'member-complete-zip-list':list,'member-complete-zip-status':status};
 const context={document:{getElementById:k=>map[k],createElement:k=>new Node(k),body},location:{origin},URL,MutationObserver:class {constructor(cb){callback=cb;}observe(){}},fetch:async(u,o)=>{calls.push({u,o});const r=responses.shift();if(!r)throw Error('unexpected fetch');return {ok:r.ok,json:async()=>r.data};}};
 vm.runInNewContext(src,context);return {view,box,list,status,clicks,calls,toggle:()=>callback()};
}
const flush=()=>new Promise(r=>setImmediate(r));
test('authenticated server catalogue displays exact member cards',async()=>{const t=harness([{ok:true,data:{packs:[valid,{...valid,alias:'unknown'}]}}]);await flush();assert.equal(t.box.hidden,false);assert.equal(t.list.children.length,1);assert.match(t.list.children[0].children[1].textContent,/83.7 MB/)});
test('not loaded while hidden; nonmember never sees section',async()=>{const t=harness([{ok:false}],false);assert.equal(t.calls.length,0);t.view.hidden=false;await t.toggle();assert.equal(t.box.hidden,true);assert.equal(t.list.children.length,0)});
test('same-origin exact signed path triggers download',async()=>{const token='1798548000.'+'a'.repeat(64);const t=harness([{ok:true,data:{packs:[valid]}},{ok:true,data:{url:'/api/web/rph/member-complete-zip/'+alias+'/download?token='+token}}]);await flush();await t.list.children[0].children[2].onclick();assert.equal(t.clicks.length,1);assert.equal(t.calls[1].o.method,'POST');assert.deepEqual(JSON.parse(t.calls[1].o.body),{alias})});
test('foreign URL or extra key cannot be downloaded',async()=>{const token='1798548000.'+'a'.repeat(64);const t=harness([{ok:true,data:{packs:[valid]}},{ok:true,data:{url:'https://example.org/api/web/rph/member-complete-zip/'+alias+'/download?token='+token}}]);await flush();await t.list.children[0].children[2].onclick();assert.equal(t.clicks.length,0);assert.match(t.status.textContent,/belum tersedia/)});

test('PPKI card is available only from authenticated catalogue and requests exact alias',async()=>{const ppki='transisi-ppki-2027';const token='1798548000.'+'b'.repeat(64);const t=harness([{ok:true,data:{packs:[valid,{alias:ppki,label:'Set lengkap PPKI',detail:'100 RPH',bytes:57937296}]}},{ok:true,data:{url:'/api/web/rph/member-complete-zip/'+ppki+'/download?token='+token}}]);await flush();assert.equal(t.list.children.length,2);assert.match(t.list.children[1].children[1].textContent,/57.9 MB/);await t.list.children[1].children[2].onclick();assert.deepEqual(JSON.parse(t.calls[1].o.body),{alias:ppki});assert.equal(t.clicks.length,1)});

test('DRAF explicitly identified, not full ZIP, exact alias only',async()=>{const draft='rph-terbeza-kssr-sk-draf';const token='1798548000.'+'b'.repeat(64);const t=harness([{ok:true,data:{packs:[valid,{alias:draft,label:'Draf Semakan Guru',detail:'741 RPH Word pilihan',bytes:29201586}]}},{ok:true,data:{url:'/api/web/rph/member-complete-zip/'+draft+'/download?token='+token}}]);await flush();assert.equal(t.list.children.length,2);assert.equal(t.list.children[0].children[2].textContent,'Muat turun ZIP lengkap');assert.equal(t.list.children[1].children[2].textContent,'Muat turun ZIP Draf Semakan Guru');await t.list.children[1].children[2].onclick();assert.deepEqual(JSON.parse(t.calls[1].o.body),{alias:draft});assert.equal(t.clicks.length,1)});
