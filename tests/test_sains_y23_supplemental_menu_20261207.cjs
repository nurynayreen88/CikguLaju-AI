const assert=require('node:assert/strict');
const fs=require('node:fs');
const vm=require('node:vm');
const html=fs.readFileSync('web_v1_static_preview/index.html','utf8');
const manifest=JSON.parse(fs.readFileSync('audits/science_y23_ordinary_web_approved_20261207.json','utf8'));
const source=html.slice(html.indexOf('function verifiedUnnumberedScience'),html.indexOf('async function fillForSelection'));
const lesson={options:[],add(o){this.options.push(o)}};
const scope={lesson,year:{value:'2'},subject:{value:'SCIENCE'},unit:{},theme:{},topic:{},
 resetSelect(el){el.options=[{value:''}]},numberedPdpLabel:item=>item.label,dlpRphDownload:()=>false,
 Option:class{constructor(text,value){Object.assign(this,{text,value,dataset:{}})}}};
vm.createContext(scope);
vm.runInContext(source,scope);
const token='u'+'a'.repeat(24);
for(const r of manifest.new_candidates){
 const row={value:r.release_id,label:'PdP • '+r.title,origin_unit:token,textbook_ref:'Buku Teks m/s '+r.book};
 scope.year.value=String(r.year);
 scope.subject.value='SCIENCE';
 scope.fillSelect(lesson,[row],'PdP');
 assert.equal(lesson.options[1].value,r.release_id);
 assert.equal(lesson.options[1].dataset.originUnit,token);
 assert.equal(lesson.options[1].dataset.bookReference,row.textbook_ref);
 for(const change of [{value:'anonymous'},{value:'sci-ordinary-y2-99'},{origin_unit:''}]){
   scope.fillSelect(lesson,[{...row,...change}],'PdP');
   assert.equal(lesson.options.length,1);
 }
 scope.year.value='4';scope.fillSelect(lesson,[row],'PdP');assert.equal(lesson.options.length,1);
 scope.year.value=String(r.year);scope.subject.value='SCIENCE_DLP';
 scope.fillSelect(lesson,[row],'PdP');assert.equal(lesson.options.length,1);
}
scope.subject.value='SCIENCE';scope.year.value='2';
scope.fillSelect(lesson,[{label:'PdP 51 • Tumbesaran',value:'SCI-Y2-PDP-051',origin_unit:token}],'PdP');
assert.equal(lesson.options[1].value,'SCI-Y2-PDP-051');
console.log('All five approved supplemental rows visible; anonymous and out-of-scope rows stay hidden.');
