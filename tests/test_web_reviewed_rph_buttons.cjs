const fs=require("node:fs");
const vm=require("node:vm");
const assert=require("node:assert/strict");
const html=fs.readFileSync("web_v1_static_preview/index.html","utf8");
const start=html.indexOf("async function checkRphAvailability(){");
const end=html.indexOf("async function refreshSharedRphBalance(){",start);
assert(start>=0 && end>start);
const script=html.slice(start,end);
async function test(source,subject,year,lesson,expected){
 const params=new URLSearchParams({year,subject,unit:"Unit",lesson});
 const events=[];
 const ctx={
  URLSearchParams,URL:{createObjectURL:()=>"blob:test",revokeObjectURL:()=>{}},
  setTimeout:()=>{},currentRphParams:()=>params,currentRphLessonKey:()=> "selection",
  currentLessonSourceUnit:()=> "Unit",year:{value:year},subject:{value:subject,selectedOptions:[]},
  unit:{value:"Unit"},lesson:{value:lesson},downloadStatus:{textContent:""},
  materialPanel:{hidden:true}, showRphAction:()=>{},rphWord:{disabled:false},rphPdf:{disabled:false},
  teacherReflectionMode:{value:"auto"}, teacherReflection:{value:""},
  updateRphTrialFromDenial:()=>false,updateSelectionHelp:()=>{},clearErphDownloadOffer:()=>{},
  canGenerateRph:()=>true,offerErphDownloadedWord:()=>{},rphDownloadOptions:()=>({}),
  document:{body:{append:()=>{}},createElement:()=>({click(){events.push(this.download)},remove(){}})},
  verifiedRphKey:"",verifiedRphFormats:[],
  fetch:async url=>({ok:true,json:async()=>({available:true,download_allowed:true,generator:source,formats:["word","pdf"],status:"READY"}),
                    headers:{get:k=>({"X-RPH-Generator":source,"X-RPH-Access-Mode":"paid","content-type":url.includes("/pdf?")?"application/pdf":"application/vnd.openxmlformats-officedocument.wordprocessingml.document"})[k]},
                    blob:async()=>({size:2048})}),
 };
 vm.createContext(ctx);
 vm.runInContext(script,ctx);
 await ctx.checkRphAvailability();
 assert.equal(ctx.verifiedRphKey,expected?"selection":"");
 await ctx.generateRphFile("word");
 await ctx.generateRphFile("pdf");
 assert.deepEqual(events,expected?[
  `CIKGULAJU_RPH_${subject}_TAHUN_${year}_${lesson}.docx`,
  `CIKGULAJU_RPH_${subject}_TAHUN_${year}_${lesson}.pdf`
 ]:[]);
 if(expected) assert.match(ctx.downloadStatus.textContent,/selesai dijana/);
}
(async()=>{
 await test("psv-sk-ordinary-reviewed","PSV","4","v-4-003",true);
 if(!process.argv.includes("--psv-only")){
  await test("english-y5-teacher-reviewed-web","ENGLISH","5","e-5-002",true);
 }
 await test("unlisted","ENGLISH","5","e-5-002",false);
 console.log("Browser chooser + Word/PDF verification passed");
})().catch(e=>{console.error(e);process.exit(1);});
