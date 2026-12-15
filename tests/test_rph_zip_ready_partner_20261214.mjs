import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';
const source=fs.readFileSync('web_v1_static_preview/partner-word-zip.js','utf8');
const wait=()=>new Promise(r=>setImmediate(r));
function harness({available=true,badPath=false,year='2',subjectCode='MATH',mainSelection=null,layout=false}={}){
 let clicks=0;const traffic=[];
 class E{
  constructor(){this.children=[];this.dataset={};this.value='';this.handlers={};this.isConnected=true;}
  querySelector(){return new E();}
  setAttribute(){}
  addEventListener(k,v){this.handlers[k]=v;}
  append(...els){this.children.push(...els);}
  appendChild(e){this.children.push(e);}
  click(){clicks++;}
  remove(){}
 }
 const card=new E();card.dataset.partnerPack=`kssr/${year}/${subjectCode}`;
 const catalog=new E();catalog.parentElement=new E();catalog.querySelectorAll=()=>[card];
 const map=Object.fromEntries(['partner-word-zip','curriculum','year','subject','account-access'].map(id=>[id,new E()]));
 for (const id of ['curriculum','year','subject']) {
  map[id].id=id;
  if(mainSelection)map[id].value=mainSelection[id]||'';
 }
 map['zip-catalog-result']=catalog;
 const make=(ok,json)=>({ok,json:async()=>json});
 const signed='https://soxakntcanbycjoygrcx.supabase.co/storage/v1/object/sign/cikgulaju-materials/rph-partner-word/';
 vm.runInNewContext(source,{document:{getElementById:id=>map[id],createElement:()=>new E(),body:new E()},MutationObserver:class{observe(){}},URL,URLSearchParams,fetch:async(url,opts)=>{
  traffic.push([url,opts.method??'GET',opts.body]);
  const word_count=subjectCode==='MUZIK_SK_ALL'?175:subjectCode==='PK_PPKI_T2_T4'?222:subjectCode==='PK_PPKI_T5_T6'?153:subjectCode==='PK_PPKI_ALL'?375:subjectCode==='PI_PPKI_JAWI_ALL'?74:subjectCode==='MATH_PPKI'?154:Number(year)>=4?117:111;
  const name=subjectCode==='MUZIK_SK_ALL'?'kssr-pendidikan-muzik-sk-tahun-2-hingga-6-ikut-unit-v1.zip':subjectCode==='PK_PPKI_T2_T4'?'kssrpk-pengurusan-kehidupan-ppki-tahun-2-hingga-4-ikut-unit-v1.zip':subjectCode==='PK_PPKI_T5_T6'?'kssrpk-pengurusan-kehidupan-ppki-tahun-5-hingga-6-ikut-unit-v1.zip':subjectCode==='PK_PPKI_ALL'?'kssrpk-pengurusan-kehidupan-ppki-tahun-2-hingga-6-ikut-unit-v1.zip':subjectCode==='PI_PPKI_JAWI_ALL'?'kssrpk-pendidikan-islam-jawi-ppki-tahun-3-hingga-4-ikut-unit-v1.zip':subjectCode==='MATH_PPKI'?'kssrpk-matematik-ppki-tahun-4-ikut-unit-v1.zip':`kssr-matematik-sk-tahun-${year}-v2-kolon${layout?'-ikut-unit-v3':''}.zip`;
  return opts.method==='POST' ? make(true,{word_count,
   layout:layout?'tahun-unit':'asal',url:signed+(badPath?'wrong.zip':name)+'?token=test&download=matematik.zip'}) : make(available,{available,word_count});
 }});
 return {card,traffic,clicks:()=>clicks};
}
test('only server-confirmed ready partner sets display download',async()=>{
 const denied=harness({available:false});await wait();assert.equal(denied.card.children.length,0);
 const allowed=harness();await wait();assert.match(allowed.traffic[0][0],/curriculum=kssr&year=2&subject=MATH/);
 const button=allowed.card.children[0];assert.equal(button.textContent,'Muat Turun');
 await button.handlers.click();
 assert.deepEqual(JSON.parse(allowed.traffic[1][2]),{curriculum:'kssr',year:'2',subject:'MATH',layout:'tahun-unit'});
 assert.equal(allowed.clicks(),1);
});
test('Tahun 3 has its own verified download',async()=>{
 const allowed=harness({year:'3'});await wait();assert.match(allowed.traffic[0][0],/curriculum=kssr&year=3&subject=MATH/);
 const button=allowed.card.children[0];assert.equal(button.textContent,'Muat Turun');await button.handlers.click();
 assert.deepEqual(JSON.parse(allowed.traffic[1][2]),{curriculum:'kssr',year:'3',subject:'MATH',layout:'tahun-unit'});assert.equal(allowed.clicks(),1);
});
test('Tahun 4 authorizes only its own audited archive',async()=>{
 const allowed=harness({year:'4'});await wait();assert.match(allowed.traffic[0][0],/curriculum=kssr&year=4&subject=MATH/);
 const button=allowed.card.children[0];assert.equal(button.textContent,'Muat Turun');await button.handlers.click();
 assert.deepEqual(JSON.parse(allowed.traffic[1][2]),{curriculum:'kssr',year:'4',subject:'MATH',layout:'tahun-unit'});assert.equal(allowed.clicks(),1);
});
test('wrong signed path cannot trigger a download',async()=>{
 const denied=harness({badPath:true});await wait();
 await denied.card.children[0].handlers.click();
 assert.equal(denied.clicks(),0);
 assert.equal(denied.card.children[1].textContent,'Pautan muat turun tidak sah.');
});

test('Sediakan RPH does not also request a KP2027 ZIP',async()=>{
 const allowed=harness({mainSelection:{curriculum:'kp2027',year:'1',subject:'ENGLISH_SK_KP2027'}});
 await wait();
 assert.deepEqual(allowed.traffic.map(x=>x[0]),['/api/web/rph/partner-word-zip?curriculum=kssr&year=2&subject=MATH']);
 const oldKssr=harness({mainSelection:{curriculum:'kssr',year:'5',subject:'MATH'}});
 await wait();
 assert.ok(!oldKssr.traffic.some(x=>x[0].includes('curriculum=kssr&year=5&subject=MATH')));
});

for(const year of ['5','6'])test('Audited archive matches the selected Tahun '+year,async()=>{
 const allowed=harness({year});await wait();
 assert.match(allowed.traffic[0][0],new RegExp('curriculum=kssr&year='+year+'&subject=MATH'));
 const button=allowed.card.children[0];assert.equal(button.textContent,'Muat Turun');
 await button.handlers.click();
 assert.deepEqual(JSON.parse(allowed.traffic[1][2]),{curriculum:'kssr',year,subject:'MATH',layout:'tahun-unit'});
 assert.equal(allowed.clicks(),1);
});

test('grouped archive can only be served at its audited path',async()=>{
 const allowed=harness({layout:true});await wait();await allowed.card.children[0].handlers.click();assert.equal(allowed.clicks(),1);
 const blocked=harness({layout:true,badPath:true});await wait();await blocked.card.children[0].handlers.click();assert.equal(blocked.clicks(),0);
});

test('Matematik PPKI is distinct and shows no download before its private archive is ready',async()=>{
 const selection={year:'4',subjectCode:'MATH_PPKI'};
 const hidden=harness({...selection,available:false});await wait();assert.equal(hidden.card.children.length,0);
 const ready=harness(selection);await wait();assert.match(ready.traffic[0][0],/year=4&subject=MATH_PPKI$/);
 await ready.card.children[0].handlers.click();
 assert.equal(JSON.parse(ready.traffic[1][2]).subject,'MATH_PPKI');
 assert.equal(ready.clicks(),1);
 const wrong=harness({...selection,badPath:true});await wait();await wrong.card.children[0].handlers.click();assert.equal(wrong.clicks(),0);
});

test('Pendidikan Islam PPKI combined uses only its own pinned ZIP',async()=>{
 const selection={year:'3',subjectCode:'PI_PPKI_JAWI_ALL'};
 const ok=harness(selection);await wait();assert.match(ok.traffic[0][0],/subject=PI_PPKI_JAWI_ALL$/);await ok.card.children[0].handlers.click();assert.equal(ok.clicks(),1);
 const bad=harness({...selection,badPath:true});await wait();await bad.card.children[0].handlers.click();assert.equal(bad.clicks(),0);
});

test('Pengurusan Kehidupan PPKI is independently allowed only for its pinned archive',async()=>{
 const pack={year:'2',subjectCode:'PK_PPKI_ALL'};
 const closed=harness({...pack,available:false});await wait();assert.equal(closed.card.children.length,0);
 const ready=harness(pack);await wait();assert.match(ready.traffic[0][0],/subject=PK_PPKI_ALL$/);await ready.card.children[0].handlers.click();assert.equal(ready.clicks(),1);
 const mismatch=harness({...pack,badPath:true});await wait();await mismatch.card.children[0].handlers.click();assert.equal(mismatch.clicks(),0);
});

test('SK Music bundle uses only the independently verified Word archive',async()=>{
 const pack={year:'2',subjectCode:'MUZIK_SK_ALL'};
 const closed=harness({...pack,available:false});await wait();assert.equal(closed.card.children.length,0);
 const ready=harness(pack);await wait();assert.match(ready.traffic[0][0],/subject=MUZIK_SK_ALL$/);await ready.card.children[0].handlers.click();assert.equal(ready.clicks(),1);
 const mismatch=harness({...pack,badPath:true});await wait();await mismatch.card.children[0].handlers.click();assert.equal(mismatch.clicks(),0);
});

for(const [year,subjectCode] of [['2','PK_PPKI_T2_T4'],['5','PK_PPKI_T5_T6']]){
 test('Pecahan Pengurusan Kehidupan only serves the pinned archive for '+subjectCode,async()=>{
  const selection={year,subjectCode};
  const hidden=harness({...selection,available:false});await wait();assert.equal(hidden.card.children.length,0);
  const ok=harness(selection);await wait();await ok.card.children[0].handlers.click();
  assert.equal(JSON.parse(ok.traffic[1][2]).subject,subjectCode);assert.equal(ok.clicks(),1);
  const wrong=harness({...selection,badPath:true});await wait();await wrong.card.children[0].handlers.click();
  assert.equal(wrong.clicks(),0);
 });
}
