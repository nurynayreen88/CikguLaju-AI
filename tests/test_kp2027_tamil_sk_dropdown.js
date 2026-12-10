const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const root=path.resolve(__dirname,'..');
const html=fs.readFileSync(path.join(root,'web_v1_static_preview/index.html'),'utf8');
const m=JSON.parse(fs.readFileSync(path.join(root,'web/kp2027_tamil_sk_release.json'),'utf8'));
const exact=(name,next)=>{
 const start=html.indexOf('function '+name+'('), end=html.indexOf(next,start);
 assert(start>=0&&end>start,name); return html.slice(start,end);
};
const select=new Function('items',`
 const subject={value:'TAMIL_SK_KP2027'},kp2027PilotInventory={catalogMode:'tamil-sk-dk'};
 const lesson={options:[],add(i){this.options.push(i)}},unit={},theme={},topic={};
 function Option(text,value){this.text=text;this.value=value;this.dataset={}}
 function resetSelect(el,label){el.options=[new Option(label,'')];el.disabled=true}
 const dlpRphDownload=()=>false, verifiedUnnumberedScience=()=>false;
 ${exact('kp2027Pj30','\nfunction kp2027CurrentLessons')}
 ${exact('numberedPdpLabel','\nfunction displayBookReference')}
 ${exact('fillSelect','\nasync function fillForSelection')}
 fillSelect(lesson,items,'Pilih PdP');
 return lesson;
`);
const options=m.lessons.map(({no,title,sp})=>({value:String(no),label:'PdP '+String(no).padStart(3,'0')+' — '+title+' • SP '+sp}));
assert.deepEqual(select(options).options.slice(1).map(o=>o.value),options.map(o=>o.value));
assert.equal(select(options).disabled,false);
const doc=new Function('entry',`
 ${exact('rptKP2027Choice','\nfunction rptCanDownload')}
 return {url:rptKP2027Url(entry,'pdf'),filename:rptKP2027DownloadName(entry,'docx')};
`);
const entry={curriculum:'kp2027',item:{code:'tamil_sk'},year:{year:1,kp2027_combined:true,pdf_ready:true}};
assert.deepEqual(doc(entry),{
 url:'/api/rpt/2027/kp2027/tahun-1/gabungan/tamil_sk.pdf',
 filename:'CIKGULAJU_KP2027_TAMIL_SK_T1_RPT.docx'
});
assert.equal(doc({...entry,year:{year:1,kp2027_combined:true,pdf_ready:false}}).url,null);
console.log('96 selectable Tamil RPH lessons and combined RPT filenames pass.');
