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
 curriculum.choose('KSSR'); assert.deepEqual(opts(year),['','2','3','4','5','6']);
 year.choose('2'); assert.deepEqual(opts(subject),['','Bahasa Cina SK','Matematik SK']);
 subject.choose('Bahasa Cina SK'); assert.equal(result.hidden,false);
 assert.match(result.children[0].children[1].textContent,/96 RPH Word/);
 assert.equal(result.children[0].dataset.partnerPack,undefined);
 subject.choose('Matematik SK');assert.equal(result.children[0].dataset.partnerPack,'kssr/2/MATH');
 year.choose('3'); subject.choose('Matematik SK');assert.equal(result.children[0].dataset.partnerPack,'kssr/3/MATH');
 year.choose('4'); subject.choose('Matematik SK');assert.equal(result.children[0].dataset.partnerPack,'kssr/4/MATH');
 year.choose('5'); subject.choose('Matematik SK');assert.equal(result.children[0].dataset.partnerPack,undefined);
 curriculum.choose('KP2027'); assert.equal(subject.value,''); assert.equal(result.hidden,true);
 year.choose('1');subject.choose('Bahasa Inggeris SK');assert.equal(result.children.length,2);
 assert.match(result.children[0].children[0].textContent,/Dokumen Kurikulum/);assert.match(result.children[1].children[0].textContent,/Bright Minds/);
 assert.equal(result.children[0].dataset.partnerPack,undefined);
 assert.equal(result.children[1].dataset.partnerPack,undefined);
});
test('Pendidikan Khas does not display unverified sets or expose files',()=>{
 const [stream,curriculum,year,subject,status,result]=setup();
 stream.choose('pendidikan-khas');assert.equal(curriculum.disabled,true);assert.equal(result.hidden,true);
 assert.match(status.textContent,/Belum ada set ZIP/);
 const section=html.split('<section id="view-rph-zip"',2)[1].split('<section id="view-rph"',1)[0];
 assert.doesNotMatch(section,/<(?:button|a|form)\b|\b(?:https?:|api\/|\.zip\b)/i);
 assert.doesNotMatch(js,/fetch\s*\(|href\s*=/);
});
