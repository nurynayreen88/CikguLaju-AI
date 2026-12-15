const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const root = path.resolve(__dirname, '..');
const html = fs.readFileSync(path.join(root, 'web_v1_static_preview/index.html'), 'utf8');
const catalogue = JSON.parse(fs.readFileSync(path.join(root, 'web/kp2027_pj_30_catalog.json'), 'utf8'));
function exact(name, next) {
  const begin = html.indexOf('function ' + name + '(');
  const end = html.indexOf(next, begin);
  assert.ok(begin >= 0 && end > begin, name);
  return html.slice(begin,end);
}
const fill = new Function('mode', 'items', `
 const subject={value:mode ? 'PJ_KP2027' : 'MATH_KP2027'};
 const kp2027PilotInventory={catalogMode:mode};
 const lesson={options:[], add(item){this.options.push(item)}};
 const unit={}, theme={}, topic={};
 function Option(text,value){this.text=text;this.value=value;this.dataset={}}
 function resetSelect(el,label){el.options=[new Option(label,'')];el.disabled=true}
 const dlpRphDownload=()=>false, verifiedUnnumberedScience=()=>false;
 ${exact('kp2027Pj30','\nfunction kp2027CurrentLessons')}
 ${exact('numberedPdpLabel','\nfunction displayBookReference')}
 ${exact('fillSelect','\nasync function fillForSelection')}
 fillSelect(lesson, items, 'Pilih Lesson');
 return lesson;
`);
const rows = catalogue.items.map(e=>({value:String(e.no),label:'Minggu '+String(e.week).padStart(2,'0')+' · Lesson '+e.lesson+' — '+e.tajuk}));
const pj = fill('pj30-single',rows);
assert.equal(pj.disabled,false);
assert.deepEqual(pj.options.slice(1).map(o=>o.text),rows.map(o=>o.label));
assert.equal(new Set(pj.options.slice(1).map(o=>o.value)).size,96);
assert.equal(fill('',rows).disabled,true);
assert.equal(fill('legacy',rows).disabled,true);
assert.equal(fill('',[{value:'1',label:'PdP 001 — Semakan legasi'}]).options.length,2);
console.log('96 real PJ options render and are enabled; legacy filters unchanged.');
