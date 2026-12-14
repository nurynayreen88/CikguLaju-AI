import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';
const source=fs.readFileSync('web_v1_static_preview/partner-word-zip.js','utf8');
const wait=()=>new Promise(r=>setImmediate(r));
function harness({available=true,badPath=false,year='2',subjectKey='MATH',mainSelection=null}={}){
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
 const card=new E();card.dataset.partnerPack=`kssr/${year}/${subjectKey}`;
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
  const word_count=subjectKey==='PSV'?42:Number(year)>=4?117:111;
  const object=subjectKey==='PSV'?`kssr-pendidikan-seni-visual-sk-tahun-${year}-v1.zip`:`kssr-matematik-sk-tahun-${year}-v2-kolon.zip`;
  return opts.method==='POST' ? make(true,{word_count,url:signed+(badPath?'wrong.zip':object)+'?token=test&download=matematik.zip'}) : make(available,{available,word_count});
 }});
 return {card,traffic,clicks:()=>clicks};
}
test('only server-confirmed ready partner sets display download',async()=>{
 const denied=harness({available:false});await wait();assert.equal(denied.card.children.length,0);
 const allowed=harness();await wait();assert.match(allowed.traffic[0][0],/curriculum=kssr&year=2&subject=MATH/);
 const button=allowed.card.children[0];assert.equal(button.textContent,'Muat Turun');
 await button.handlers.click();
 assert.deepEqual(JSON.parse(allowed.traffic[1][2]),{curriculum:'kssr',year:'2',subject:'MATH'});
 assert.equal(allowed.clicks(),1);
});
test('Tahun 3 has its own verified download',async()=>{
 const allowed=harness({year:'3'});await wait();assert.match(allowed.traffic[0][0],/curriculum=kssr&year=3&subject=MATH/);
 const button=allowed.card.children[0];assert.equal(button.textContent,'Muat Turun');await button.handlers.click();
 assert.deepEqual(JSON.parse(allowed.traffic[1][2]),{curriculum:'kssr',year:'3',subject:'MATH'});assert.equal(allowed.clicks(),1);
});
test('Tahun 4 authorizes only its own audited archive',async()=>{
 const allowed=harness({year:'4'});await wait();assert.match(allowed.traffic[0][0],/curriculum=kssr&year=4&subject=MATH/);
 const button=allowed.card.children[0];assert.equal(button.textContent,'Muat Turun');await button.handlers.click();
 assert.deepEqual(JSON.parse(allowed.traffic[1][2]),{curriculum:'kssr',year:'4',subject:'MATH'});assert.equal(allowed.clicks(),1);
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
 assert.deepEqual(JSON.parse(allowed.traffic[1][2]),{curriculum:'kssr',year,subject:'MATH'});
 assert.equal(allowed.clicks(),1);
});

test('all five PSV cards use only their own 42-Word archive',async()=>{
 for(const year of ['2','3','4','5','6']){
  const allowed=harness({year,subjectKey:'PSV'});await wait();
  const button=allowed.card.children[0];assert.equal(button.textContent,'Muat Turun');
  await button.handlers.click();assert.equal(allowed.clicks(),1);
  assert.deepEqual(JSON.parse(allowed.traffic[1][2]),{curriculum:'kssr',year,subject:'PSV'});
 }
});
