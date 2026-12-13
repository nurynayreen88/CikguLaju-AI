"use strict";
/* Upcoming features appear at their own sidebar positions, not inside a
 * generic Bahan Akan Datang menu. All planned pages are read-only previews. */
const assert=require("node:assert/strict");
const fs=require("node:fs");
const vm=require("node:vm");
const source=fs.readFileSync("web_v1_static_preview/index.html","utf8");
const nav=source.split('<nav class="sidebar-menu"')[1]?.split("</nav>")[0];
assert.ok(nav,"Original navigation remains");
assert.doesNotMatch(nav,/Bahan Akan Datang|data-web-view="upcoming"/,
 "No separate upcoming bucket in the sidebar");
assert.doesNotMatch(source,/id="view-upcoming"/,
 "The old bucket must not remain as a hidden orphan");

const features=[
 ["worksheet","Lembaran Kerja","lembaran-kerja"],
 ["bbm","BBM &amp; Aktiviti","bbm-aktiviti"],
 ["uasa","Latihan UASA","latihan-uasa"],
];
const locations=features.map(([id,label,path])=>{
 const re=new RegExp('<a class="sidebar-tab sidebar-tab--planned" data-web-view="'+id+'" aria-controls="view-'+id+'" href="/menu/'+path+'"[^>]*>[\\s\\S]*?<\\/a>','g');
 const matches=[...nav.matchAll(re)];
 assert.equal(matches.length,1,"Expected one planned-feature link: "+id);
 const match=matches[0];
 assert.ok(match,"Separate sidebar tab missing: "+id);
 assert.ok(match[0].includes(label), "Wrong label for "+id);
 assert.match(match[0],/<span class="sidebar-coming-status">Akan Datang<\/span>/,
  "Every planned feature must display its own Coming Soon badge");
 const view=source.match(new RegExp('<section id="view-'+id+'" class="app-view"[^>]*hidden>([\\s\\S]*?)<\\/section>'));
 assert.ok(view,"Information view must start hidden for "+id);
 assert.match(view[1],/Akan Datang/);
 assert.doesNotMatch(view[1],/<(?:a|button|form|input|select)\b/i,
  "No fake downloads or generation controls inside "+id);
 assert.doesNotMatch(view[1],/href=|onclick=|fetch\(/,
  "No external routes or quota actions inside "+id);
 assert.match(source,new RegExp('\\["'+id+'","view-'+id+'"\\]'),
  "Navigation map must open "+id);
 return {id,label,index:nav.indexOf('data-web-view="'+id+'"'),content:view[1]};
});
const pos=id=>nav.indexOf('data-web-view="'+id+'"');
assert.ok(pos("rph")<pos("worksheet") && pos("worksheet")<pos("bbm") &&
 pos("bbm")<pos("uasa") && pos("uasa")<pos("pbd") &&
 pos("pbd")<pos("special"),"Teaching-material features should follow Sediakan RPH");
assert.doesNotMatch(source,/id="view-kp2027"|data-web-view="kp2027"/);
const selector=source.match(/<select id="curriculum">([\s\S]*?)<\/select>/);
assert.ok(selector,"Curriculum selector remains available");
const schoolCurricula=[...selector[1].matchAll(/<option value="([^"]*)"([^>]*)>([^<]*)<\/option>/g)]
 .map(([,value,attrs,textContent])=>({value,hidden:/\bhidden\b/.test(attrs),textContent}));
assert.deepEqual(schoolCurricula,[
 {value:"",hidden:false,textContent:"Pilih Kurikulum"},
 {value:"kssr",hidden:false,textContent:"KSSR"},
 {value:"kp2027",hidden:false,textContent:"KP2027"},
 {value:"ppki",hidden:false,textContent:"Pendidikan Khas"},
 {value:"ppki_kp2027",hidden:true,textContent:"KP2027 Pendidikan Khas"},
]);
const streamCode=source.slice(source.indexOf("function streamFor("),source.indexOf('rphStream.addEventListener("change"'));
const stream={value:""};
const streamMenu=vm.runInNewContext(streamCode+"\nsyncMaterialsStream",{
 rphStream:stream,curriculum:{options:schoolCurricula},
});
const visibleCurricula=()=>schoolCurricula.filter(o=>o.value&&!o.hidden).map(o=>o.value);
streamMenu();
assert.deepEqual(visibleCurricula(),["kssr","kp2027","ppki"]);
stream.value="perdana";streamMenu();
assert.deepEqual(visibleCurricula(),["kssr","kp2027"]);
stream.value="pendidikan-khas";streamMenu();
assert.deepEqual(visibleCurricula(),["ppki","ppki_kp2027"]);
assert.equal(schoolCurricula.find(o=>o.value==="ppki").textContent,"KSSR Pendidikan Khas");
assert.doesNotMatch(source,/<option value="(?:sjkc|sjkt)">KSSR/);
assert.match(source,/<select id="year" hidden disabled>/);
assert.match(source,/<select id="subject" hidden disabled>/);
assert.match(source,/year===1\?"Tahun 1 \(KP Baharu\)"/);

const worksheet=locations.find(x=>x.id==="worksheet").content;
assert.match(worksheet,/Enam contoh susun atur A4/);
assert.match(worksheet,/bukan enam modul yang sudah siap/);
assert.match(worksheet,/belum boleh dimuat turun/);
assert.match(worksheet,/tiada tarikh pelancaran yang dijanjikan/);
const samples=["english-004","english-079","english-089","english-090","math-y1","science-y1"];
const ids=[...worksheet.matchAll(/<details class="upcoming-sample" data-upcoming-sample="([^"]+)">/g)].map(x=>x[1]);
assert.deepEqual(ids,samples,"All six source-backed A4 visual previews remain in Lembaran Kerja");
const images=[...worksheet.matchAll(/<img loading="lazy" decoding="async" width="794" height="1123" alt="([^"]+)" src="([^"]+)">/g)];
assert.equal(images.length,6);
for(const [,alt,uri] of images){
 assert.match(alt,/Gambar lembaran A4/);
 assert.ok(uri.startsWith("data:image/svg+xml;charset=utf-8,"));
 const svg=decodeURIComponent(uri.slice("data:image/svg+xml;charset=utf-8,".length));
 assert.match(svg,/<svg[^>]+viewBox="0 0 794 1123"/);
 assert.match(svg,/PRATONTON SUSUN ATUR/);
 assert.doesNotMatch(svg,/Answer key|Teacher assessment|SECRET_|jawapan guru/i);
}
for(const text of [
 "She is from Malaysia. She is __________.",
 "Which character made an important choice?",
 "One checked fact: ____________________",
 "What is the event?",
 "Kumpulan manakah lebih banyak?",
 "Lihat pensel kamu. Apakah warna pensel itu?"
])assert.ok(worksheet.includes(text),"Missing pupil-only sample content: "+text);
assert.match(worksheet,/Belum ada pautan PDF\/Word/);
assert.equal((worksheet.match(/<summary>/g)||[]).length,6);
assert.doesNotMatch(worksheet,/Answer key|Teacher assessment|Kunci Jawapan|jawapan guru:/i);

for(const feature of locations){
 assert.match(feature.content,/RM20 sekali bayar/);
 assert.match(feature.content,/akses seumur hidup/);
 assert.match(feature.content,/tanpa bayaran tambahan/);
 assert.match(feature.content,/pilih menu <strong>Rakan Pembangun<\/strong>/);
}
assert.match(nav, /class="sidebar-tab" data-web-view="pbd"/);
assert.match(source, /id="pbd-save-roster"/);
for(const name of ["today","rph","special","rpt","account","payment","referral","feedback","guide"]){
 assert.ok(source.includes('["'+name+'","view-'+name+'"]'),
 "Existing navigation changed unexpectedly: "+name);
}
assert.match(nav,/id="web-admin-tab"[^>]*hidden/);
assert.doesNotMatch(nav,/id="web-referral-tab"[^>]*hidden/);
assert.match(source,/id="menu-access-payment" href="\/menu\/bayaran"/);
assert.match(source,/id="show-materials"/,"Existing RPH options remain");
assert.match(source,/function showWebView\(name,\{record=true\}=\{\}\)/);
const gate=source.slice(source.indexOf("function canActivateWebView("),source.indexOf("function showWebView("));
assert.ok(gate,"Navigation access guard must exist");
const context={webViews:new Map([["guide",1],["admin",1],["referral",1]]),
 webViewLinks:new Map([["guide",{hidden:false}],["admin",{hidden:true}],["referral",{hidden:true}]]),workspacePanel:{hidden:false}};
const canActivate=vm.runInNewContext(gate+"\ncanActivateWebView",context);
assert.equal(canActivate("guide"),true);
assert.equal(canActivate("admin"),false);
assert.equal(canActivate("referral"),false);
context.workspacePanel.hidden=true;
assert.equal(canActivate("guide"),false);
assert.equal(canActivate("missing"),false);

const scripts=[...source.matchAll(/<script>([\s\S]*?)<\/script>/g)];
assert.equal(scripts.length,1,"Keep one native inline JS script");
new vm.Script(scripts[0][1],"web JS must parse");
const code=scripts[0][1];
const unitLabelCode=code.slice(code.indexOf("function kp2027UnitDisplayLabel("),code.indexOf("function kp2027DisplayUnits("));
const navLabelCode=code.slice(code.indexOf("function sourceNavigationLabel("),code.indexOf("function numberedPdpLabel("));
const specialReferenceNames=code.slice(code.indexOf("const kp2027PkReferenceNames="),code.indexOf("const kp2027PkSubjectNames="));
const labels=vm.runInNewContext(specialReferenceNames+"\n"+unitLabelCode+"\n"+navLabelCode+"\n({kp2027UnitDisplayLabel,sourceNavigationLabel})");
assert.equal(labels.kp2027UnitDisplayLabel("ALAM_KP2027","Diri Saya dan Keluarga","1.1.1"),"Unit 1: Diri Saya dan Keluarga");
assert.equal(labels.kp2027UnitDisplayLabel("ALAM_KP2027","Inspirasi Alam","4.1.7"),"Unit 4: Inspirasi Alam");
assert.equal(labels.kp2027UnitDisplayLabel("ALAM_KP2027","Mercu Tanda","5.2.1"),"Unit 6: Mercu Tanda");
assert.equal(labels.kp2027UnitDisplayLabel("MATH_KP2027","Wang — Nilai Wang","3.1.2"),"Unit 3: Wang — Nilai Wang");
assert.equal(labels.kp2027UnitDisplayLabel("PJ_KP2027","Kecergasan fizikal","P4.1.1"),"Unit 4: Kecergasan fizikal");
assert.equal(labels.kp2027UnitDisplayLabel("BM_SK_KP2027","Membaca","3.1.1"),"Membaca");
assert.equal(labels.kp2027UnitDisplayLabel("PI_KP2027","Asas bacaan","1.1.4"),"Kandungan 1.1: Asas bacaan");
assert.equal(labels.sourceNavigationLabel("Unit 7: Wang","Unit",1),"Unit 7: Wang");
assert.equal(labels.sourceNavigationLabel("Kandungan 1.1: Asas bacaan","Unit",2),"Kandungan 1.1: Asas bacaan");
assert.equal(labels.sourceNavigationLabel("3 · Tumbuhan","Unit",1),"Unit 3: Tumbuhan");
assert.equal(labels.sourceNavigationLabel("Kekeluargaan","Tema",2),"Tema 2: Kekeluargaan");
assert.equal(labels.sourceNavigationLabel("Kesihatan","Tajuk",1),"Tajuk 1: Kesihatan");
assert.equal(labels.sourceNavigationLabel("Tema 4 : Alam","Tema",1),"Tema 4 : Alam");

const bmMergeCode=code.slice(code.indexOf("function bmUnitPdpItems("),code.indexOf("async function loadBmUnitPdps("));
const mergeBm=vm.runInNewContext(bmMergeCode+"\n bmUnitPdpItems");
const bmMerged=mergeBm([{topic:"Baca bersama",items:[{value:"b2",label:"PdP 002 — Baca bersama",pdp_no:2,skill:"Membaca"}]},{topic:"Ceria Pagi",items:[{value:"b1",label:"PdP 001 — Ceria Pagi",pdp_no:1,skill:"Mendengar dan Bertutur"}]}]);
assert.equal(JSON.stringify(bmMerged.map(x=>[x.value,x.origin_topic,x.label])),JSON.stringify([["b1","Ceria Pagi","PdP 001 — Ceria Pagi • Mendengar dan Bertutur"],["b2","Baca bersama","PdP 002 — Baca bersama • Membaca"]]));
assert.throws(()=>mergeBm([{topic:"A",items:[{value:"same",label:"PdP 001 — A",pdp_no:1}]},{topic:"B",items:[{value:"same",label:"PdP 002 — B",pdp_no:2}]}]),/bertindih/);
const rptRouting=code.slice(code.indexOf("const rptCurricula="),code.indexOf("function rptYearLabel("));
const rptContext=vm.runInNewContext(rptRouting+"\n({rptCurricula,rptCurriculumFor})");
assert.ok(rptContext.rptCurricula.every(([key])=>key!=="dlp"));
assert.equal(rptContext.rptCurriculumFor("matematik_sjkc",2),"kssr");
assert.equal(rptContext.rptCurriculumFor("matematik_sjkt",2),"kssr");
for(const n of [2,3,4,5,6]){
 assert.equal(rptContext.rptCurriculumFor("science_dlp",n),"kssr");
 assert.equal(rptContext.rptCurriculumFor("mathematics_dlp",n),"kssr");
}

const listeners={};
function mockSelect(name){
 return {value:"",options:[],before(){},addEventListener(event,fn){listeners[name+"."+event]=fn;}};
}
const curriculum=mockSelect("curriculum"),year=mockSelect("year"),subject=mockSelect("subject"),unit=mockSelect("unit");
const lesson=mockSelect("lesson"),theme=mockSelect("theme"),topic=mockSelect("topic"),component=mockSelect("component");
const catalogueCalls=[];
const catalogStatus={textContent:"",children:[],replaceChildren(...items){this.children=items;this.textContent=items.map(x=>x.textContent||"").join(" ");}};
const makeNode=()=>({textContent:"",children:[],addEventListener(){},append(...items){this.children.push(...items);},replaceChildren(){this.children=[];}});
assert.doesNotMatch(source,/id="dlp-review-data"|id="dlp-rph-preview"/);
const variantRpt={hidden:true,dataset:{}}, materials={hidden:true,disabled:true};
const materialAccessNotice={hidden:true,textContent:""};
const kpPilotGroup=mockSelect("kp-pilot-group"),kpPilotGroupLabel={hidden:true},kpPilotActions={hidden:true};
const kpPilotStatus={textContent:""};
const kpPilotWord={disabled:true,dataset:{kp2027Format:"word"},addEventListener(event,fn){listeners["kpword."+event]=fn;}};
const kpPilotPdf={disabled:true,dataset:{kp2027Format:"pdf"},addEventListener(event,fn){listeners["kppdf."+event]=fn;}};
const kpPilotRequests=[];
let checkedRph=0;
let useThemeBank=false;
let bmSjkcEnabled=false;
let englishV2Enabled=false;
let englishSjkEnabled=false;
let moralSjkcEnabled=false;
let pjSjkcEnabled=false;
let mathSjkcEnabled=false;
let alamSjkcEnabled=false;
let tamilSkEnabled=false;
const bmLegacySwitch={hidden:true,textContent:"",addEventListener(event,fn){listeners["bmLegacy."+event]=fn;}};
const thematicItems=[
 [1,1,"Kekeluargaan","Mendengar"],[2,1,"Kekeluargaan","Bertutur"],[34,2,"Kemasyarakatan","Mendengar"],[68,3,"Kesihatan dan Kebersihan","Mendengar"],[101,4,"Keselamatan","Mendengar"],[130,5,"Perpaduan","Mendengar"],[153,6,"Kebudayaan, Kesenian dan Estetika","Mendengar"]
].map(([no,theme_no,name,skill])=>({no,theme_no,unit:`Tema ${theme_no}: ${name}`,tajuk:`Tajuk ${no}`,skill,sp:skill==="Bertutur"?"2.1.1":"1.1.1"}));
const variants=[
 {code:"science_dlp",label:"Science SK (DLP)",rph_code:"SCIENCE_DLP",curriculum:"dlp",rpt_years:[2,3,4,5,6]},
 {code:"mathematics_dlp",label:"Mathematics SK (DLP)",rph_code:"MATH_DLP",curriculum:"dlp",rpt_years:[2,3,4,5,6]},
 {code:"matematik_sjkc",label:"Matematik SJKC",curriculum:"sjkc",rpt_years:[2]},
 {code:"matematik_sjkt",label:"Matematik SJKT",curriculum:"sjkt"},
 ...[
  ["bahasa_iban","Bahasa Iban"],["bahasa_kadazandusun","Bahasa Kadazandusun"],
  ["bahasa_semai","Bahasa Semai"],["bahasa_cina_sk","Bahasa Cina SK"],["bahasa_tamil_sk","Bahasa Tamil SK"]
 ].map(([code,label])=>({code,label,curriculum:"kssr"})),
];
function dlpId(science,n){
 if(n==="2")return science?"DLP-SCI-Y2-U01-01":"DLP-MAT-Y2-U01-01";
 if(n==="3")return science?"DLP-SCI-Y3-01":"DLP-MAT-Y3-U01-01";
 return `DLP-${science?"SCI":n==="4"?"MAT":"MATH"}-Y${n}-L01`;
}
const ctx={
 curriculum,year,subject,unit,lesson,theme,topic,component,catalogStatus,
 window:{cikgulajuSubjectVariants:variants},rphSubjectPicker:{sync(){}},
 document:{createElement:makeNode,createTextNode:text=>({textContent:text}),
  querySelector(selector){
    if(selector==='meta[name="cikgulaju-bm-sjkc-enabled"]')return {content:bmSjkcEnabled?"1":"0"};
    if(selector==='meta[name="cikgulaju-english-v2-enabled"]')return {content:englishV2Enabled?"1":"0"};
    if(selector==='meta[name="cikgulaju-english-sjk-enabled"]')return {content:englishSjkEnabled?"1":"0"};
    if(selector==='meta[name="cikgulaju-moral-sjkc-enabled"]')return {content:moralSjkcEnabled?"1":"0"};
    if(selector==='meta[name="cikgulaju-math-sjkc-enabled"]')return {content:mathSjkcEnabled?"1":"0"};
    if(selector==='meta[name="cikgulaju-alam-sjkc-enabled"]')return {content:alamSjkcEnabled?"1":"0"};
    if(selector==='meta[name="cikgulaju-tamil-sk-enabled"]')return {content:tamilSkEnabled?"1":"0"};
    if(selector==='meta[name="cikgulaju-iban-sk-enabled"]'||selector==='meta[name="cikgulaju-bc-sjkc-enabled"]')return {content:"0"};
    assert.equal(selector,'meta[name="cikgulaju-pj-sjkc-enabled"]');
    return {content:pjSjkcEnabled?"1":"0"};
  },
  getElementById:id=>({
   "show-materials":materials,"materials-access-status":materialAccessNotice,
   "kp2027-bm-legacy-switch":bmLegacySwitch,"kp2027-pilot-group":kpPilotGroup,"kp2027-pilot-group-label":kpPilotGroupLabel,
   "kp2027-pilot-downloads":kpPilotActions,"kp2027-pilot-status":kpPilotStatus,
   "kp2027-pilot-word":kpPilotWord,"kp2027-pilot-pdf":kpPilotPdf
  })[id]??variantRpt},
 async fetch(url,options){
  kpPilotRequests.push({url,options});
  if(url==="/api/web/teacher/profile")return {ok:true,json:async()=>({})};
  if(url.endsWith("/bahasa-melayu-sjkc/available")){
   const lessons=Array.from({length:158},(_,i)=>i+1);
   return {ok:true,json:async()=>({label:"Bahasa Melayu SJKC",lessons,items:lessons.map(no=>({no,unit:`Tema ${Math.ceil(no/27)}: Pilihan`,tajuk:`Tajuk ${no}`,sp:"1.1.1"}))})};
  }
  if(url.endsWith("/matematik-sjkc/available")){
   const lessons=Array.from({length:125},(_,i)=>i+1);
   return {ok:true,json:async()=>({label:"Matematik SJKC",lessons,items:lessons.map(no=>({no,unit:no<=24?"Unit 1: Nombor":"Unit 2: Operasi",tajuk:`Tajuk ${no}`,sp:no<=24?"1.1.1":"2.1.1"}))})};
  }
  if(url.endsWith("/alam-dan-manusia-sjkc/available")){
   const lessons=Array.from({length:93},(_,i)=>i+1);
   return {ok:true,json:async()=>({label:"Alam dan Manusia SJKC",lessons,items:lessons.map(no=>({no,unit:no<=24?"Tema 1: Diri Saya":"Tema 2: Alam",tajuk:`Tajuk ${no}`,sp:no<=24?"1.1.1":"2.1.1"}))})};
  }
  if(url.endsWith("/matematik/available"))return {ok:true,json:async()=>({
   groups:{A:[1,2],B:[]},
   items:{
    A:[{no:1,unit:"Nombor Bulat hingga 100 — Nilai Nombor",tajuk:"Kenal Nombor",sp:"1.1.1"},
       {no:2,unit:"Nombor Bulat hingga 100 — Nilai Nombor",tajuk:"Kenal Nombor",sp:"1.1.1"}],
    B:[]
   }
  })};
  if(useThemeBank&&url.endsWith("/bahasa-melayu-sk/available"))return {ok:true,json:async()=>({catalog_mode:"bm-theme-v1",groups:{A:thematicItems.map(e=>e.no),B:[]},items:{A:thematicItems,B:[]},legacy_five_p_available:true,rph_variants:["lengkap"],five_p_groups:{A:[],B:[]}})};
  if(url.endsWith("/pendidikan-jasmani/lesson-30/available"))return {ok:false,status:503,json:async()=>({code:"PJ30_NOT_READY"})};
  if(url.includes("/bahasa-melayu-sk/available")||url.endsWith("/pendidikan-jasmani/available")){
    const bm=url.includes("/bahasa-melayu-sk/available"),last=bm?178:64;
    return {ok:true,json:async()=>({groups:{A:[1,last],B:[]},items:{
     A:[{no:1,unit:bm?"Mendengar":"Unit bersama",tajuk:"Permulaan",sp:"1.1.1"},
        {no:last,unit:bm?"Menulis":"Unit bersama",tajuk:"PdP terakhir",sp:bm?"4.1.2":"1.1.2"}],B:[]
    },five_p_groups:{A:[last],B:[]}})};
   }
   if(url.endsWith("/alam-dan-manusia/available"))return {ok:true,json:async()=>({
   lessons:[1,2,38],
   items:[
    {no:1,unit:"Diri Saya dan Keluarga",tajuk:"Anggota Badan Saya",sp:"1.1.1"},
    {no:2,unit:"Diri Saya dan Keluarga",tajuk:"Lagu Anggota Badan",sp:"1.1.2"},
    {no:38,unit:"Inspirasi Alam",tajuk:"Kehendak Berbeza daripada Keperluan",sp:"4.1.7"}
   ]
  })};
  throw Error("Unexpected pilot endpoint: "+url);
 },
 materialPanel:{hidden:true},
 canGenerateRph:()=>true,
 resetSelect(el,label){el.value="";el.options=[{value:"",label}];el.disabled=true;},
 fillSelect(el,items,label){ctx.resetSelect(el,label);if(el===subject)items=[...items].sort((a,b)=>new Intl.Collator("ms-MY",{sensitivity:"base"}).compare(a.label,b.label));el.options.push(...items);el.disabled=!items.length;},
 resetCurriculumChoices(){ctx.resetSelect(unit,"");ctx.resetSelect(lesson,"");unit.hidden=lesson.hidden=variantRpt.hidden=true;delete variantRpt.dataset.subject;},
 setSubjectNavigationLabels(){},
 resetMaterials(){},resetRphPreview(){},showRphAction(){},displayBookReference(){},
 updateSelectionHelp(text){ctx.help=text;},
 async loadOptions(kind,extra={}){
  catalogueCalls.push(kind);
  if(extra.curriculum==="sjkc")return ctx.sjkcReady?[{value:"MATH_SJKC",label:"Matematik SJKC"}]:[];
  if(extra.curriculum==="sjkt")return ctx.sjktReady?[{value:"MATH_SJKT",label:"Matematik SJKT"}]:[];
  return [{value:"MATH",label:"Matematik"},{value:"MATH_DPK3",label:"Matematik SK (DPK Edisi 3)"},{value:"BM",label:"Bahasa Melayu (SK)"},{value:"SCIENCE",label:"Sains"},{value:"ARAB",label:"Bahasa Arab (DRAF)"}];
 },
 showStep(el,visible){el.hidden=!visible;}, subjectNavLabel(){return "Unit";},
 async fillForSelection(el,kind,extra){
  catalogueCalls.push(kind,extra.subject);
  if(extra.subject==="MATH_DLP")ctx.fillSelect(el,[{value:"01",label:"Unit 1 Whole Numbers and Operations"}],"Pilih Unit");
  if(extra.subject==="SCIENCE_DLP")ctx.fillSelect(el,[{value:"01",label:"Unit 1 Scientific Skills"}],"Pilih Unit");
  if(extra.subject==="MATH_SJKC")ctx.fillSelect(el,[{value:"2",label:"Unit 2 · 基本运算"}],"Pilih Unit");
  if(extra.subject==="MATH_SJKT")ctx.fillSelect(el,[{value:"5",label:"Unit 5 · Masa dan waktu"}],"Pilih Unit");
  return true;
 },
 async loadFinalLesson(kind,extra){
  catalogueCalls.push(kind,extra.subject,extra.unit);
  if(extra.subject==="MATH_SJKC"){
   ctx.fillSelect(lesson,[{value:"17",label:"PdP 017 · 无进退位的加减混合运算"}],"Pilih PdP");
   return;
  }
  if(extra.subject==="MATH_SJKT"){
   ctx.fillSelect(lesson,[{value:"71",label:"PdP 071 · Masa"}],"Pilih PdP");
   return;
  }
  const science=extra.subject==="SCIENCE_DLP";
  ctx.fillSelect(lesson,[{value:dlpId(science,year.value),
    label:science?"Lesson 01 • Observe":"Lesson 01 • Whole Numbers"}],"Pilih Lesson");
 },
 async checkRphAvailability(){checkedRph++;},
};
vm.runInNewContext(code.slice(code.indexOf("const subjectVariants="),code.indexOf("async function loadOptions("))
 +"\n"+code.slice(code.indexOf("function isPkYearOne("),code.indexOf("function streamFor("))
 +"\n"+code.slice(code.indexOf('curriculum.addEventListener("change"'),code.indexOf('const MATERIAL_CATEGORIES'))
 +"\n"+code.slice(code.indexOf("function syncRphMaterialsAccess("),code.indexOf("function materialRow("))
,ctx);
(async()=>{
 listeners["curriculum.change"]();
 assert.equal(year.hidden,true);
 assert.equal(subject.hidden,true);
 curriculum.value="kp2027";
 listeners["curriculum.change"]();
 assert.deepEqual(year.options.map(x=>x.label),["Pilih Tahun","Tahun 1 (KP Baharu)"]);
 year.value="1";
 await listeners["year.change"]();
 assert.equal(subject.disabled,false);
 assert.equal(subject.hidden,false);
 assert.deepEqual(subject.options.map(x=>x.value),["","ALAM_KP2027","ARABIC_KP2027","ENGLISH_SK_KP2027","BM_SK_KP2027","MATH_KP2027","PI_KP2027","PJ_KP2027","MORAL_KP2027"]);
 assert.match(ctx.help,/Download Word\/PDF/i);
 assert.match(ctx.catalogStatus.textContent,/Alam dan Manusia/);
 assert.deepEqual(catalogueCalls,[]);
 assert.ok(!subject.options.some(x=>x.value==="TAMIL_SK_KP2027"),"Tamil SK hidden with draft backing assets");
 tamilSkEnabled=true;
 await listeners["year.change"]();
 assert.equal(subject.options.find(x=>x.value==="TAMIL_SK_KP2027")?.label,"Bahasa Tamil SK (Berasaskan Dokumen Kurikulum)");
 tamilSkEnabled=false;
 await listeners["year.change"]();
 assert.ok(!subject.options.some(x=>x.value==="TAMIL_SK_KP2027"),"Tamil SK removed after its release switch closes");
 englishV2Enabled=true;
 await listeners["year.change"]();
 assert.ok(subject.options.some(x=>x.value==="ENGLISH_SK_KP2027_V2"),"English V2 visible when release switch is on");
 englishV2Enabled=false;
 await listeners["year.change"]();
 assert.ok(!subject.options.some(x=>x.value==="ENGLISH_SK_KP2027_V2"),"English V2 hidden when release switch is off");
 assert.ok(!subject.options.some(x=>x.value==="ENGLISH_SJK_KP2027"),"SJK hidden by default");
 englishSjkEnabled=true;
 await listeners["year.change"]();
 assert.equal(subject.options.find(x=>x.value==="ENGLISH_SJK_KP2027")?.label,"Bahasa Inggeris SJK (DK + Buku Teks)");
 assert.ok(!subject.options.some(x=>x.value==="ENGLISH_SK_KP2027_V2"),"SJK does not enable SK V2");
 englishV2Enabled=true;
 await listeners["year.change"]();
 assert.ok(subject.options.some(x=>x.value==="ENGLISH_SK_KP2027_V2"));
 assert.ok(subject.options.some(x=>x.value==="ENGLISH_SJK_KP2027"));
 englishSjkEnabled=false;
 englishV2Enabled=false;
 await listeners["year.change"]();
 assert.ok(!subject.options.some(x=>x.value==="ENGLISH_SJK_KP2027"));
 assert.ok(!subject.options.some(x=>x.value==="MORAL_SJKC_KP2027"));
 moralSjkcEnabled=true;
 await listeners["year.change"]();
 assert.equal(subject.options.find(x=>x.value==="MORAL_SJKC_KP2027")?.label,"Pendidikan Moral SJKC (DK + Buku Teks)");
 assert.ok(subject.options.some(x=>x.value==="MORAL_KP2027"),"SK remains available");
 moralSjkcEnabled=false;
 await listeners["year.change"]();
 assert.ok(!subject.options.some(x=>x.value==="MORAL_SJKC_KP2027"));
 assert.ok(!subject.options.some(x=>x.value==="PJ_SJKC_KP2027"));
 pjSjkcEnabled=true;
 await listeners["year.change"]();
 assert.equal(subject.options.find(x=>x.value==="PJ_SJKC_KP2027")?.label,"Pendidikan Jasmani SJKC (DK + Buku Teks)");
 assert.ok(subject.options.some(x=>x.value==="PJ_KP2027"));
 assert.ok(!subject.options.some(x=>x.value==="MORAL_SJKC_KP2027"));
 pjSjkcEnabled=false;
 await listeners["year.change"]();
 assert.ok(!subject.options.some(x=>x.value==="PJ_SJKC_KP2027"));
 assert.ok(!subject.options.some(x=>x.value==="BM_SJKC_KP2027"));
 bmSjkcEnabled=true;
 await listeners["year.change"]();
 assert.equal(subject.options.find(x=>x.value==="BM_SJKC_KP2027")?.label,"Bahasa Melayu SJKC (KP2027)");
 assert.ok(subject.options.some(x=>x.value==="BM_SK_KP2027"));
 subject.value="BM_SJKC_KP2027";
 await listeners["subject.change"]();
 assert.equal(kpPilotRequests.at(-1).url,"/api/kp2027/sjkc/tahun-1/bahasa-melayu-sjkc/available");
 assert.equal(kpPilotGroup.hidden,true);
 assert.equal(unit.options.length,7);
 unit.value="Tema 1: Pilihan";
 await listeners["unit.change"]();
 assert.equal(lesson.options.length,28);
 bmSjkcEnabled=false;
 await listeners["year.change"]();
 assert.ok(!subject.options.some(x=>x.value==="BM_SJKC_KP2027"));
 assert.ok(!subject.options.some(x=>x.value==="MATH_SJKC_KP2027"));
 mathSjkcEnabled=true;
 await listeners["year.change"]();
 assert.equal(subject.options.find(x=>x.value==="MATH_SJKC_KP2027")?.label,"Matematik SJKC (DK + Buku Teks)");
 assert.ok(subject.options.some(x=>x.value==="MATH_KP2027"));
 assert.ok(!subject.options.some(x=>x.value==="PJ_SJKC_KP2027"));
 subject.value="MATH_SJKC_KP2027";
 await listeners["subject.change"]();
 assert.equal(kpPilotRequests.at(-1).url,"/api/kp2027/sjkc/tahun-1/matematik-sjkc/available");
 assert.equal(kpPilotGroup.hidden,true);
 assert.deepEqual(unit.options.map(x=>x.value),["","Unit 1: Nombor","Unit 2: Operasi"]);
 unit.value="Unit 1: Nombor";
 await listeners["unit.change"]();
 assert.equal(lesson.options.length,25);
 assert.equal(lesson.options[24].value,"24");
 mathSjkcEnabled=false;
 await listeners["year.change"]();
 assert.ok(!subject.options.some(x=>x.value==="MATH_SJKC_KP2027"));
 assert.ok(!subject.options.some(x=>x.value==="ALAM_SJKC_KP2027"));
 alamSjkcEnabled=true;
 await listeners["year.change"]();
 assert.equal(subject.options.find(x=>x.value==="ALAM_SJKC_KP2027")?.label,"Alam dan Manusia SJKC (DK + Buku Teks)");
 assert.ok(subject.options.some(x=>x.value==="ALAM_KP2027"));
 assert.ok(!subject.options.some(x=>x.value==="PJ_SJKC_KP2027"));
 subject.value="ALAM_SJKC_KP2027";
 await listeners["subject.change"]();
 assert.equal(kpPilotRequests.at(-1).url,"/api/kp2027/sjkc/tahun-1/alam-dan-manusia-sjkc/available");
 assert.equal(kpPilotGroup.hidden,true);
 assert.deepEqual(unit.options.map(x=>x.value),["","Tema 1: Diri Saya","Tema 2: Alam"]);
 unit.value="Tema 1: Diri Saya";
 await listeners["unit.change"]();
 assert.equal(lesson.options.length,25);
 assert.equal(lesson.options[24].value,"24");
 alamSjkcEnabled=false;
 await listeners["year.change"]();
 assert.ok(!subject.options.some(x=>x.value==="ALAM_SJKC_KP2027"));
 subject.value="MATH_KP2027";
 await listeners["subject.change"]();
 assert.equal(kpPilotRequests.filter(item=>item.url!=="/api/web/teacher/profile").at(-1).url,"/api/kp2027/sk/tahun-1/matematik/available");
 assert.equal(kpPilotGroup.hidden,true);
 assert.equal(kpPilotGroup.disabled,true);
 assert.equal(kpPilotGroup.value,"A");
 assert.equal(kpPilotRequests.some(item=>item.url==="/api/web/teacher/profile"),false);
 assert.equal(unit.hidden,false);
 assert.equal(lesson.hidden,true);
 assert.deepEqual(unit.options.map(x=>x.value),["","Nombor Bulat hingga 100 — Nilai Nombor"]);
 assert.equal(kpPilotActions.hidden,true);
 assert.equal(kpPilotWord.disabled,true);
 unit.value="Nombor Bulat hingga 100 — Nilai Nombor";
 await listeners["unit.change"]();
 assert.equal(lesson.hidden,false);
 assert.deepEqual(lesson.options.map(x=>x.value),["","1","2"]);
 assert.match(lesson.options[1].label,/^PdP 001 — Kenal Nombor • SP 1[.]1[.]1$/);
 lesson.value="1";
 listeners["lesson.change"]();
 assert.equal(materials.hidden,false);
 assert.equal(kpPilotActions.hidden,true);
 // Hidden group control must not reset a selected lesson.
 listeners["kp-pilot-group.change"]();
 assert.equal(lesson.hidden,false);
 assert.equal(lesson.value,"1");
 assert.deepEqual(lesson.options.map(x=>x.value),["","1","2"]);
 for(const [code,last] of [["BM_SK_KP2027",178],["PJ_KP2027",64]]){
   subject.value=code;
   await listeners["subject.change"]();
   assert.equal(kpPilotGroup.hidden,true);
   assert.equal(kpPilotGroup.disabled,true);
   assert.equal(kpPilotGroup.value,"A");
   assert.equal(kpPilotRequests.some(item=>item.url==="/api/web/teacher/profile"),false);
   if(code==="BM_SK_KP2027"){
    assert.equal(unit.hidden,true);
    assert.equal(lesson.hidden,false);
    assert.match(lesson.options[1].label,/PdP 001.*Mendengar/);
    assert.match(lesson.options[2].label,/PdP 178.*Menulis/);
   }else{
    unit.value="Unit bersama";
    await listeners["unit.change"]();
   }
   assert.deepEqual(lesson.options.map(x=>x.value),["","1",String(last)]);
   lesson.value=String(last);
   listeners["lesson.change"]();
   assert.equal(materials.hidden,false);
  }
  useThemeBank=true;
  subject.value="BM_SK_KP2027";
  await listeners["subject.change"]();
  assert.equal(unit.hidden,false);
  assert.equal(lesson.hidden,true);
  assert.equal(unit.options.length,7);
  assert.equal(unit.options[1].label,"Tema 1: Kekeluargaan");
  assert.equal(unit.options[6].label,"Tema 6: Kebudayaan, Kesenian dan Estetika");
  unit.value="Tema 1: Kekeluargaan";
  await listeners["unit.change"]();
  assert.deepEqual(lesson.options.map(x=>x.value),["","1","2"]);
  assert.match(lesson.options[1].label,/PdP 001.*Mendengar/);
  assert.match(lesson.options[2].label,/PdP 002.*Bertutur/);
  unit.value="Tema 6: Kebudayaan, Kesenian dan Estetika";
  await listeners["unit.change"]();
  assert.deepEqual(lesson.options.map(x=>x.value),["","153"]);
  assert.equal(bmLegacySwitch.hidden,false);
  listeners["bmLegacy.click"]();
  await new Promise(resolve=>setImmediate(resolve));
  assert.equal(kpPilotRequests.at(-1).url,"/api/kp2027/sk/tahun-1/bahasa-melayu-sk/available?bank=legacy");
  assert.equal(unit.hidden,true);
  assert.match(bmLegacySwitch.textContent,/Kembali/);
  listeners["bmLegacy.click"]();
  await new Promise(resolve=>setImmediate(resolve));
  assert.equal(unit.hidden,false);
  assert.equal(lesson.hidden,true);
  useThemeBank=false;
  subject.value="ALAM_KP2027";
 await listeners["subject.change"]();
 assert.equal(kpPilotRequests.at(-1).url,"/api/kp2027/sk/tahun-1/alam-dan-manusia/available");
 assert.deepEqual(unit.options.map(x=>x.value),["","Diri Saya dan Keluarga","Inspirasi Alam"]);
 assert.equal(lesson.hidden,true);
 assert.equal(kpPilotGroup.hidden,true);
 assert.equal(kpPilotActions.hidden,true);
 unit.value="Inspirasi Alam";
 await listeners["unit.change"]();
 assert.deepEqual(lesson.options.map(x=>x.value),["","38"]);
 assert.match(lesson.options[1].label,/RPH sumber 038 — Kehendak Berbeza daripada Keperluan/);
 lesson.value="38";
 listeners["lesson.change"]();
 assert.equal(materials.hidden,false);
 assert.equal(catalogueCalls.length,0);
 assert.match(ctx.catalogStatus.textContent,/RPH sumber 038/);
 curriculum.value="kssr";
 listeners["curriculum.change"]();
 assert.deepEqual(year.options.map(x=>x.value),["","1","2","3","4","5","6"]);
 for(const y of ["2","3"]){
  year.value=y;await listeners["year.change"]();
  assert.ok(subject.options.some(o=>o.value==="MATH"&&o.label==="Matematik SK"));
  assert.ok(subject.options.some(o=>o.value==="MATH_DPK3"&&o.label==="Matematik SK (DPK Edisi 3)"));
  assert.ok(subject.options.some(o=>o.value==="BM"&&o.label==="Bahasa Melayu SK"));
  assert.ok(subject.options.some(o=>o.value==="SCIENCE"&&o.label==="Sains SK"));
  assert.ok(subject.options.some(o=>o.value==="ARAB"&&o.label==="Bahasa Arab SK (DRAF)"));
  const pending=subject.options.find(o=>o.value==="matematik_sjkc");
  assert.ok(pending,"Year "+y+" SJKC planned subject");
  assert.match(pending.label,/Matematik SJKC.*Dalam Penyediaan/);
  subject.value=pending.value;await listeners["subject.change"]();
  assert.equal(unit.hidden,true);assert.equal(lesson.hidden,true);
  assert.match(ctx.help,/dalam penyediaan/i);
 }
 assert.deepEqual(catalogueCalls.splice(0),["subjects","subjects","subjects","subjects","subjects"]);
 ctx.sjkcReady=true;
 for(const y of ["2","3"]){
  year.value=y;await listeners["year.change"]();
  const option=subject.options.find(o=>o.value==="MATH_SJKC");
  assert.ok(option);assert.equal(option.label,"Matematik SJKC");
  subject.value="MATH_SJKC";await listeners["subject.change"]();
  assert.deepEqual(unit.options.map(o=>o.value),["","2"]);
  unit.value="2";await listeners["unit.change"]();
  assert.deepEqual(lesson.options.map(o=>o.value),["","17"]);
 }
 assert.deepEqual(catalogueCalls.splice(0),[
  "subjects","subjects","subjects","units","MATH_SJKC","pdp","MATH_SJKC","2",
  "subjects","subjects","units","MATH_SJKC","pdp","MATH_SJKC","2"]);
 year.value="2";await listeners["year.change"]();
 const draftSjkt=subject.options.find(o=>o.value==="matematik_sjkt");
 assert.ok(draftSjkt);assert.match(draftSjkt.label,/Matematik SJKT.*Dalam Penyediaan/);
 subject.value=draftSjkt.value;await listeners["subject.change"]();
 assert.equal(unit.hidden,true);
 ctx.sjktReady=true;await listeners["year.change"]();
 const sjktOption=subject.options.find(o=>o.value==="MATH_SJKT");
 assert.ok(sjktOption);assert.equal(sjktOption.label,"Matematik SJKT");
 subject.value=sjktOption.value;await listeners["subject.change"]();
 assert.deepEqual(unit.options.map(o=>o.value),["","5"]);
 unit.value="5";await listeners["unit.change"]();
 assert.deepEqual(lesson.options.map(o=>o.value),["","71"]);
 assert.deepEqual(catalogueCalls.splice(0),[
  "subjects","subjects","subjects","subjects","subjects","subjects",
  "units","MATH_SJKT","pdp","MATH_SJKT","5"]);
 curriculum.value="kssr";
 listeners["curriculum.change"]();
 assert.deepEqual(year.options.map(x=>x.value),["","1","2","3","4","5","6"]);
 year.value="1";
 await listeners["year.change"]();
 assert.ok(subject.options.every(item=>!item.value.endsWith("_DLP")));
 subject.value="MATH_DLP";
 await listeners["subject.change"]();
 assert.equal(variantRpt.hidden,true);
 assert.equal(unit.hidden,true);
 assert.deepEqual(catalogueCalls.splice(0),["subjects"]);
 for(const n of ["2","3","4","5","6"]){
  year.value=n;
  await listeners["year.change"]();
  assert.deepEqual(subject.options.filter(x=>x.value.endsWith("_DLP")).map(x=>x.label),
   ["Mathematics SK (DLP)","Science SK (DLP)"]);
  assert.ok(subject.options.some(item=>item.value==="MATH"));
  const labels=subject.options.slice(1).map(item=>item.label);
  assert.deepEqual(labels,[...labels].sort(new Intl.Collator("ms-MY",{sensitivity:"base"}).compare));
  assert.deepEqual(catalogueCalls.splice(0),n==="2"?["subjects","subjects","subjects"]:n==="3"?["subjects","subjects"]:["subjects"]);
  for(const code of ["SCIENCE_DLP","MATH_DLP"]){
   const id=dlpId(code==="SCIENCE_DLP",n);
   subject.value=code;
   await listeners["subject.change"]();
   assert.equal(unit.hidden,false);
   assert.equal(variantRpt.hidden,false);
   assert.equal(variantRpt.dataset.subject,code==="SCIENCE_DLP"?"science_dlp":"mathematics_dlp");
   assert.doesNotMatch(ctx.catalogStatus.textContent,/Alam dan Manusia/);
   assert.deepEqual(unit.options.map(x=>x.value),["","01"]);
   unit.value="01";
   await listeners["unit.change"]();
   assert.deepEqual(lesson.options.map(x=>x.value),["",id]);
   lesson.value=id;
   listeners["lesson.change"]();
   assert.equal(materials.hidden,false);
   assert.deepEqual(catalogueCalls.splice(0),["units",code,"pdp",code,"01"]);
  }
 }
 assert.equal(checkedRph,10);
 curriculum.value="kssr";
 listeners["curriculum.change"]();
 assert.equal(subject.hidden,true);
 assert.deepEqual(year.options.map(x=>x.value),["","1","2","3","4","5","6"]);
 year.value="2";
 await listeners["year.change"]();
 assert.ok(subject.options.some(o=>o.value==="MATH"&&o.label==="Matematik SK"));
 assert.ok(subject.options.some(o=>o.value==="MATH_SJKC"));
 assert.ok(subject.options.some(o=>o.value==="MATH_SJKT"));
 for(const option of subject.options.filter(item=>item.value.startsWith("planned:"))){
  subject.value=option.value;
  await listeners["subject.change"]();
  assert.match(ctx.catalogStatus.textContent,/Tahun 2 — Dalam Penyediaan/);
  assert.equal(unit.hidden,true);
  assert.equal(lesson.hidden,true);
 }
 assert.deepEqual(catalogueCalls,["subjects","subjects","subjects"]);
 subject.value="MATH";
 await listeners["subject.change"]();
 assert.deepEqual(catalogueCalls,["subjects","subjects","subjects","units","MATH"]);
 const resolveOldSubjects=[];
 ctx.loadOptions=()=>new Promise(resolve=>{resolveOldSubjects.push(resolve);});
 const pending=listeners["year.change"]();
 curriculum.value="kp2027";
 listeners["curriculum.change"]();
 year.value="1";
 await listeners["year.change"]();
 for(const resolve of resolveOldSubjects)resolve([{value:"MATH",label:"Matematik"}]);
 await pending;
 assert.deepEqual(subject.options.map(x=>x.value),["","ALAM_KP2027","ARABIC_KP2027","ENGLISH_SK_KP2027","BM_SK_KP2027","MATH_KP2027","PI_KP2027","PJ_KP2027","MORAL_KP2027"]);
 assert.match(ctx.catalogStatus.textContent,/Alam dan Manusia/);
 console.log("WEB_PLANNED_MENUS: PASS (curriculum first, scoped years and subjects, stale request discarded)");
})().catch(error=>{console.error(error);process.exitCode=1;});
