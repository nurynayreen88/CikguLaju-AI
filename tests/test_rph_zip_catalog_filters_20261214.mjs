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

test('Subject is above Year and selection cascades Aliran → Kurikulum → Subjek → Tahun',()=>{
 const section=html.split('<section id="view-rph-zip"',2)[1].split('<section id="view-rph"',1)[0];
 assert.ok(section.indexOf('for="zip-subject"')<section.indexOf('for="zip-year"'));
 assert.doesNotMatch(section,/<(?:button|a|form)\b|\b(?:https?:|api\/|\.zip\b)/i);
 assert.doesNotMatch(js,/fetch\s*\(|href\s*=/);
 const [stream,curriculum,year,subject,status,result]=setup();
 assert.ok(curriculum.disabled&&subject.disabled&&year.disabled);
 stream.choose('perdana');assert.deepEqual(opts(curriculum),['','KSSR','KP2027']);
 curriculum.choose('KSSR');assert.ok(year.disabled);assert.equal(subject.disabled,false);
 subject.choose('Matematik SK');assert.deepEqual(opts(year),['','2','3','4','5','6']);
 for(const y of ['2','3','4','5','6']){year.choose(y);assert.equal(result.children[0].dataset.partnerPack,'kssr/'+y+'/MATH');}
 subject.choose('Bahasa Cina SK');assert.equal(year.value,'');assert.equal(result.hidden,true);
 year.choose('2');assert.equal(result.children[0].dataset.partnerPack,undefined);
 curriculum.choose('KP2027');assert.equal(subject.value,'');assert.equal(year.value,'');assert.equal(result.hidden,true);
});
test('eight KP2027 editions retain their exact IDs and counts',()=>{
 const [stream,curriculum,year,subject,status,result]=setup();
 stream.choose('perdana');curriculum.choose('KP2027');
 const expected={
  'Alam dan Manusia SK':[[93,'ALAM_KP2027']],
  'Bahasa Melayu SK':[[178,'BM_SK_KP2027']],
  'Bahasa Inggeris SK':[[151,'ENGLISH_SK_KP2027'],[150,'ENGLISH_SK_KP2027_V2']],
  'Matematik SK':[[125,'MATH_KP2027']],
  'Pendidikan Islam SK':[[113,'PI_KP2027']],
  'Pendidikan Jasmani SK':[[96,'PJ_KP2027']],
  'Pendidikan Moral SK':[[113,'MORAL_KP2027']]
 };
 for(const [s,editions] of Object.entries(expected)){
  subject.choose(s);assert.deepEqual(opts(year),['','1']);year.choose('1');
  assert.equal(result.children.length,editions.length);
  editions.forEach(([n,k],idx)=>{assert.equal(result.children[idx].dataset.partnerPack,'kp2027/1/'+k);assert.match(result.children[idx].children[1].textContent,new RegExp('^'+n+' RPH Word'));});
 }
});
test('Perdana subject choices preserve Arabic and existing RBT purchase keys',()=>{
 const [stream,curriculum,year,subject,status,result]=setup();
 stream.choose('perdana');curriculum.choose('KSSR');
 subject.choose('Bahasa Arab SK');assert.deepEqual(opts(year),['','2','3','4','5','6']);
 for(const y of ['2','3','4','5','6']){year.choose(y);assert.equal(result.children[0].dataset.partnerPack,'kssr/'+y+'/ARAB');assert.match(result.children[0].children[1].textContent,y==='4'?/58 RPH Word/:/60 RPH Word/);}
 subject.choose('Reka Bentuk dan Teknologi SK');assert.deepEqual(opts(year),['','4','5','6','gabungan']);
 for(const y of ['4','5','6']){year.choose(y);assert.equal(result.children[0].dataset.partnerPack,'kssr/'+y+'/RBT');}
 assert.equal(year.options.at(-1).textContent,'Pakej Gabungan · Tahun 4–6');
 year.choose('gabungan');assert.equal(result.children[0].dataset.partnerPack,'kssr/4/RBT_ALL');
 subject.choose('Pendidikan Seni Visual SK');assert.deepEqual(opts(year),['','gabungan']);
 assert.equal(year.options.at(-1).textContent,'Pakej Gabungan · Tahun 2–6');
 year.choose('gabungan');assert.equal(result.children[0].dataset.partnerPack,'kssr/2/PSV_ALL');
});
test('Pendidikan Khas offers audited Mathematics, Jawi and Life Skills sets without mixing SK',()=>{
 const [stream,curriculum,year,subject,status,result]=setup();
 stream.choose('pendidikan-khas');assert.deepEqual(opts(curriculum),['','KSSR']);
 curriculum.choose('KSSR');assert.deepEqual(opts(subject),['','Matematik PPKI','Pendidikan Islam PPKI (Jawi)','Pengurusan Kehidupan PPKI']);
 subject.choose('Matematik PPKI');assert.deepEqual(opts(year),['','4']);year.choose('4');
 assert.equal(result.children[0].dataset.partnerPack,'kssr/4/MATH_PPKI');assert.match(result.children[0].children[1].textContent,/154 RPH Word/);
 subject.choose('Pendidikan Islam PPKI (Jawi)');assert.deepEqual(opts(year),['','gabungan']);assert.equal(year.options.at(-1).textContent,'Pakej Gabungan · Tahun 3–4');
 year.choose('gabungan');assert.equal(result.children[0].dataset.partnerPack,'kssr/3/PI_PPKI_JAWI_ALL');assert.match(result.children[0].children[1].textContent,/74 RPH Word/);
 subject.choose('Pengurusan Kehidupan PPKI');
 assert.deepEqual(opts(year),['','gabungan-2-4','gabungan-5-6','gabungan-asal']);
 for(const [choice, sku, count, label] of [
  ['gabungan-2-4','kssr/2/PK_PPKI_T2_T4',222,'Pakej Gabungan · Tahun 2–4'],
  ['gabungan-5-6','kssr/5/PK_PPKI_T5_T6',153,'Pakej Gabungan · Tahun 5–6'],
  ['gabungan-asal','kssr/2/PK_PPKI_ALL',375,'Tahun 2–6 · Pembeli pakej asal']
 ]){
  assert.equal(year.options.find(x=>x.value===choice).textContent,label);
  year.choose(choice);assert.equal(result.children.length,1);
  assert.equal(result.children[0].dataset.partnerPack,sku);
  assert.match(result.children[0].children[1].textContent,new RegExp('^'+count+' RPH Word'));
 }
 stream.choose('perdana');curriculum.choose('KSSR');assert.ok(!opts(subject).some(s=>s.includes('PPKI')));
});

test('Music bundles five SK years without changing PPKI choices',()=>{
 const [stream,curriculum,year,subject,status,result]=setup();
 stream.choose('perdana');curriculum.choose('KSSR');subject.choose('Pendidikan Muzik SK');
 assert.deepEqual(opts(year),['','gabungan']);
 assert.equal(year.options.at(-1).textContent,'Pakej Gabungan · Tahun 2–6');
 year.choose('gabungan');assert.equal(result.children[0].dataset.partnerPack,'kssr/2/MUZIK_SK_ALL');
 assert.match(result.children[0].children[1].textContent,/175 RPH Word/);
 stream.choose('pendidikan-khas');curriculum.choose('KSSR');
 assert.ok(!opts(subject).includes('Pendidikan Muzik SK'));assert.ok(result.hidden);
});


test('Moral Year 2 is a separate KSSR SK set with matching PDF materials',()=>{
 const [stream,curriculum,year,subject,status,result]=setup();
 stream.choose('perdana');curriculum.choose('KSSR');subject.choose('Pendidikan Moral SK');
 assert.deepEqual(opts(year),['','2']);year.choose('2');
 assert.equal(result.children[0].dataset.partnerPack,'kssr/2/MORAL_SK_T2');
 assert.match(result.children[0].children[1].textContent,/96 RPH Word \+ 96 bahan PDF \+ 14 panduan guru/);
 curriculum.choose('KP2027');subject.choose('Pendidikan Moral SK');year.choose('1');
 assert.equal(result.children[0].dataset.partnerPack,'kp2027/1/MORAL_KP2027');
 assert.doesNotMatch(result.children[0].children[1].textContent,/bahan PDF/);
});

test('English SK Year 5 is a dedicated 151-doc KSSR Word-only set',()=>{
 const [stream,curriculum,year,subject,status,result]=setup();
 stream.choose('perdana');curriculum.choose('KSSR');subject.choose('Bahasa Inggeris SK');
 assert.deepEqual(opts(year),['','5']);year.choose('5');
 assert.equal(result.children.length,1);
 assert.equal(result.children[0].dataset.partnerPack,'kssr/5/ENGLISH_SK_T5');
 assert.match(result.children[0].children[1].textContent,/151 RPH Word/);
 assert.doesNotMatch(result.children[0].children[1].textContent,/lembaran|bahan PDF/);
 stream.choose('pendidikan-khas');curriculum.choose('KSSR');
 assert.ok(!opts(subject).includes('Bahasa Inggeris SK'));
});
