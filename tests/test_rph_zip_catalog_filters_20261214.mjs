import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';
const html=fs.readFileSync('web_v1_static_preview/index.html','utf8');
const js=html.match(/<script id="zip-catalog-filters">([\s\S]*?)<\/script>/)?.[1];
assert.ok(js);
class Element {
  constructor(text='',value=''){this.textContent=text;this.value=value;this.children=[];this.handlers={};this.dataset={};}
  replaceChildren(...nodes){this.children=nodes;}
  append(...nodes){this.children.push(...nodes);}
  addEventListener(type,fn){this.handlers[type]=fn;}
  get options(){return this.children;}
  choose(value){this.value=value;this.handlers.change();}
}
const names=['zip-stream','zip-curriculum','zip-year','zip-subject','zip-catalog-status','zip-catalog-result'];
function setup(){
 const els=Object.fromEntries(names.map(k=>[k,new Element()]));
 vm.runInNewContext(js,{document:{getElementById:id=>els[id],createElement:()=>new Element()},Option:Element});
 return names.map(n=>els[n]);
}
const opts=e=>e.options.map(o=>o.value);
test('SK choices cascade and stale selections clear',()=>{
 const [stream,curriculum,year,subject,status,result]=setup();
 assert.ok(curriculum.disabled&&year.disabled&&subject.disabled);
 stream.choose('perdana'); assert.deepEqual(opts(curriculum),['','KSSR','KP2027']);
 curriculum.choose('KSSR'); assert.deepEqual(opts(year),['','2','3','4','5','6','gabungan']);
 year.choose('2'); assert.deepEqual(opts(subject),['','Bahasa Arab SK','Bahasa Cina SK','Matematik SK']);
 subject.choose('Bahasa Cina SK'); assert.equal(result.hidden,false);
 assert.match(result.children[0].children[1].textContent,/96 RPH Word/);
 assert.equal(result.children[0].dataset.partnerPack,undefined);
 subject.choose('Matematik SK');assert.equal(result.children[0].dataset.partnerPack,'kssr/2/MATH');
 year.choose('3'); subject.choose('Matematik SK');assert.equal(result.children[0].dataset.partnerPack,'kssr/3/MATH');
 year.choose('4'); subject.choose('Bahasa Arab SK');
 assert.equal(result.children[0].dataset.partnerPack,'kssr/4/ARAB');
 assert.match(result.children[0].children[1].textContent,/58 RPH Word/);
 subject.choose('Matematik SK');assert.equal(result.children[0].dataset.partnerPack,'kssr/4/MATH');
 for(const y of ['5','6']){year.choose(y);subject.choose('Matematik SK');assert.equal(result.children[0].dataset.partnerPack,'kssr/'+y+'/MATH');}
 curriculum.choose('KP2027'); assert.equal(subject.value,''); assert.equal(result.hidden,true);
 year.choose('1');subject.choose('Bahasa Inggeris SK');assert.equal(result.children.length,2);
 assert.match(result.children[0].children[0].textContent,/Dokumen Kurikulum/);assert.match(result.children[1].children[0].textContent,/Bright Minds/);
 assert.equal(result.children[0].dataset.partnerPack,'kp2027/1/ENGLISH_SK_KP2027');
 assert.equal(result.children[1].dataset.partnerPack,'kp2027/1/ENGLISH_SK_KP2027_V2');
});
test('Pendidikan Khas shows only its audited Mathematics pack and exposes no files',()=>{
 const [stream,curriculum,year,subject,status,result]=setup();
 stream.choose('pendidikan-khas');assert.deepEqual(opts(curriculum),['','KSSR']);
 assert.equal(result.hidden,true);
 curriculum.choose('KSSR');assert.deepEqual(opts(year),['','4']);
 year.choose('4');assert.deepEqual(opts(subject),['','Matematik PPKI']);
 subject.choose('Matematik PPKI');assert.equal(result.hidden,false);
 assert.equal(result.children.length,1);
 assert.equal(result.children[0].dataset.partnerPack,'kssr/4/MATH_PPKI');
 assert.match(result.children[0].children[1].textContent,/154 RPH Word/);
 stream.choose('perdana');curriculum.choose('KSSR');year.choose('4');
 assert.ok(!opts(subject).includes('Matematik PPKI'));
 subject.choose('Matematik SK');assert.equal(result.children[0].dataset.partnerPack,'kssr/4/MATH');
 const section=html.split('<section id="view-rph-zip"',2)[1].split('<section id="view-rph"',1)[0];
 assert.doesNotMatch(section,/<(?:button|a|form)\b|\b(?:https?:|api\/|\.zip\b)/i);
 assert.doesNotMatch(js,/fetch\s*\(|href\s*=/);
});

test('eight audited KP2027 packages keep their exact separate scopes',()=>{
 const [stream,curriculum,year,subject,status,result]=setup();
 stream.choose('perdana');curriculum.choose('KP2027');year.choose('1');
 const expected={
  'Alam dan Manusia SK':[[93,'ALAM_KP2027']],
  'Bahasa Melayu SK':[[178,'BM_SK_KP2027']],
  'Bahasa Inggeris SK':[[151,'ENGLISH_SK_KP2027'],[150,'ENGLISH_SK_KP2027_V2']],
  'Matematik SK':[[125,'MATH_KP2027']],
  'Pendidikan Islam SK':[[113,'PI_KP2027']],
  'Pendidikan Jasmani SK':[[96,'PJ_KP2027']],
  'Pendidikan Moral SK':[[113,'MORAL_KP2027']],
 };
 assert.equal(Object.values(expected).flat().length,8);
 for(const [label,offered] of Object.entries(expected)){
  subject.choose(label);
  assert.equal(result.children.length,offered.length);
  offered.forEach(([count,key],i)=>{
   const card=result.children[i];
   assert.equal(card.dataset.partnerPack,'kp2027/1/'+key);
   assert.ok(card.children[1].textContent.startsWith(count+' RPH Word'));
  });
 }
});

test('Bahasa Arab Tahun 2, 3, 5 and 6 have separate 60-Word selections',()=>{
 const [stream,curriculum,year,subject,,result]=setup();
 stream.choose('perdana');curriculum.choose('KSSR');
 for(const y of ['2','3','5','6']){
  year.choose(y);subject.choose('Bahasa Arab SK');
  assert.equal(result.children[0].dataset.partnerPack,'kssr/'+y+'/ARAB');
  assert.match(result.children[0].children[1].textContent,/60 RPH Word/);
 }
});

test('RBT ZIP is selected separately for SK Years 4 to 6',()=>{
 const [stream,curriculum,year,subject,,result]=setup();
 stream.choose('perdana');curriculum.choose('KSSR');
 for(const y of ['4','5','6']){
  year.choose(y);subject.choose('Reka Bentuk dan Teknologi SK');
  assert.equal(result.children[0].dataset.partnerPack,'kssr/'+y+'/RBT');
  assert.match(result.children[0].children[1].textContent,/32 RPH Word/);
 }
});

test('Combined RBT and PSV are two distinct SK offers with fixed pack IDs',()=>{
 const [stream,curriculum,year,subject,status,result]=setup();
 stream.choose('perdana');curriculum.choose('KSSR');year.choose('gabungan');
 subject.choose('Reka Bentuk dan Teknologi SK');
 assert.equal(result.children[0].dataset.partnerPack,'kssr/4/RBT_ALL');
 assert.match(result.children[0].children[1].textContent,/96 RPH Word/);
 subject.choose('Pendidikan Seni Visual SK');
 assert.equal(result.children[0].dataset.partnerPack,'kssr/2/PSV_ALL');
 assert.match(result.children[0].children[1].textContent,/210 RPH Word/);
});
