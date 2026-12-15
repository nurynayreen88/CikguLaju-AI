const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
const all=[], requests=[];
class Item {
  constructor(tag){this.tagName=tag;this.value='';this.children=[];this.events={};this.disabled=false;this.hidden=false;this.isConnected=true;this.classList={add(){}};this.attrs={};all.push(this)}
  append(...items){this.children.push(...items)}
  add(item){this.append(item)}
  get options(){return this.children}
  replaceChildren(...items){this.children=items}
  setAttribute(k,v){this.attrs[k]=v}
  addEventListener(k,fn){this.events[k]=fn}
  reportValidity(){return true}
  checkValidity(){return true}
  click(){if(this.tagName==='a')this.didDownload=true;}
  remove(){}
}
class Option extends Item {constructor(text,value){super('option');this.textContent=text;this.value=value;}}
const document={createElement:t=>new Item(t),body:new Item('body')};
const when='2027-01-05';
const slots=[
  {class_name:'1 Mawar',day:'Selasa',subject:'English',start:'08:30',end:'09:00'},
  {class_name:'1 Mawar',day:'Selasa',subject:'Matematik',start:'07:00',end:'08:00'},
  {class_name:'1 Bakawali',day:'Selasa',subject:'English',start:'10:00',end:'10:30'},
  {class_name:'1 Bakawali',day:'Selasa',subject:'English',start:'11:00',end:'11:30'},
];
const scope={
  window:{location:{assign:()=>{throw Error('unexpected');}}}, document, Option, URLSearchParams,
  URL:{createObjectURL:()=>'blob:fixture',revokeObjectURL:()=>{}},setTimeout:()=>0,
  fetch:async(url,options)=>{
    const reply={ok:true,headers:{get:name=>name==='Content-Disposition'&&url.endsWith('/word')?'attachment; filename=RPH-Transisi-SK-Bahasa-Inggeris-M1-BI-01.docx':'application/octet-stream'},blob:async()=>Buffer.from('payload')};
    requests.push({url,options});
    if(url==='/api/web/teacher/profile')reply.json=async()=>({profile:{class_names:['1 Mawar','1 Bakawali']},timetable:{entries:slots}});
    if(url.startsWith('/api/web/pbd/roster-count'))reply.json=async()=>({count:24});
    return reply;
  }
};
vm.runInNewContext(fs.readFileSync('web_v1_static_preview/transisi-teacher-fields.js','utf8'),scope);
const render=scope.window.cikgulajuTransisiRph.render;
(async()=>{
  render(new Item('div'),{subject:'Bahasa Inggeris',id:'M1-BI-01'},'/pdp/M1-BI-01','',[['Lembaran Murid PDF','/pdp/M1-BI-01/lembaran'],['Panduan Guru PDF','/pdp/M1-BI-01/panduan'],['Bingo','/pdp/M1-BI-01/bbm/bingo']]);
  await new Promise(r=>setImmediate(r));
  const get=id=>all.find(e=>e.id==='transisi-'+id);
  const cls=get('kelas'), date=get('tarikh'), start=get('mula'), end=get('tamat'), count=get('murid'),slot=get('slot');
  assert.equal(cls.value,'');
  assert.equal(date.value,'');
  assert.deepEqual(cls.options.map(o=>o.value),['','1 Mawar','1 Bakawali','__other__']);
  cls.value='1 Mawar';cls.events.change();
  assert.equal(start.value,'');
  date.value=when;date.events.change();
  await new Promise(r=>setImmediate(r));
  assert.equal(start.value,'08:30');assert.equal(end.value,'09:00');assert.equal(count.value,24);
  cls.value='1 Bakawali';cls.events.change();
  await new Promise(r=>setImmediate(r));
  assert.equal(start.value,'');
  assert.deepEqual(slot.options.map(o=>o.value),['','0','1']);
  slot.value='1';slot.events.change();
  assert.equal(start.value,'11:00');
  count.value='25';count.events.input();
  const panel=get('materials-panel'),generate=get('jana-bahan');
  assert.equal(panel.hidden,true);
  assert.equal(panel.children[1].children.length,0);
  assert.equal(requests.some(x=>x.url.startsWith('/pdp/')),false);
  generate.events.click();
  assert.equal(panel.hidden,false);
  const labels=()=>panel.children[1].children.map(li=>li.children[0].textContent);
  assert.deepEqual(labels(),['RPH Word','RPH PDF','Lembaran Murid PDF','Panduan Guru PDF','Bingo']);
  const fields=all.find(x=>x.tagName==='section'&&x.className==='transisi-teacher-info');
  fields.events.input();
  assert.equal(panel.hidden,true);
  assert.deepEqual(labels(),[]);
  generate.events.click();
  const download=panel.children[1].children[0].children[1];
  await download.events.click();
  const request=requests.at(-1);
  assert.equal(request.url,'/pdp/M1-BI-01/word');
  assert.equal(request.options.method,'POST');
  assert.deepEqual(JSON.parse(request.options.body),
    {class_name:'1 Bakawali',date:when,start:'11:00',end:'11:30',students:'25'});
  assert.equal(all.find(el=>el.didDownload).download,'RPH-Transisi-SK-Bahasa-Inggeris-M1-BI-01.docx');
  console.log('Optional fields, exact list order, Jana Bahan gate, stale list reset and private POST passed.');
})().catch(e=>{console.error(e);process.exitCode=1});
