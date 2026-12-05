"use strict";
const assert=require("node:assert/strict"),fs=require("node:fs"),vm=require("node:vm");
const source=fs.readFileSync("web_v1_static_preview/rph-today.js","utf8");
const code=source.slice(source.indexOf(" async function erphAccess(){"),source.indexOf(" function updateBundle(){"));
const editor=fs.readFileSync("web_v1_static_preview/erph_records.html","utf8");
const snippet=editor.slice(editor.indexOf("function buildReflection("),editor.indexOf("const reflectionId="));
const reflection=vm.runInNewContext(snippet+"\nbuildReflection");
assert.match(reflection("Menyebut 5 kata","30","27","Bimbing 3 murid"),/27 daripada 30 murid/);
assert.match(reflection("Menyebut kata","10","0","Ulang"),/0 daripada 10 murid/);
assert.throws(()=>reflection("Menyebut kata","10","11","Ulang"),/sah/);
assert.throws(()=>reflection("Menyebut kata","10","9",""),/tindakan susulan/);
assert.throws(()=>reflection("Menyebut kata","","0","Ulang"),/sah/);
assert.match(editor,/id="append-reflection" type="button"/);
const slot=(name,start,end,date="2027-01-11")=>({date,ticket:1,slot:{class_name:name,subject:"Matematik",start,end},downloadFormats:["word"]});
const a=slot("1 Amanah","08:00","09:00"),b=slot("2 Amanah","09:00","10:00");
const imported={title:"Nombor",standard_content:"Nombor bulat",standard_learning:"1.1.1",objectives:"Menyebut nombor",activities:"Kriteria kejayaan\nMenyebut tiga nombor",reflection:"30/30 murid berjaya"};
async function run({slots=[a,b],allow=true,existing=[],content=imported,confirmBatch=true,recordsFail=false,epoch=2}={}){
 const requests=[],leaf={disabled:false},status={textContent:""};
 const ctx={
  bundleBusy:false,singleDownloads:0,reviewing:false,confirm:{checked:true},batchEpoch:2,requestId:1,
  noPdpDates:new Set(),dateInput:leaf,weekSelect:null,refresh:null,dayMode:null,weekMode:null,generateAll:null,manual:null,choices:[],
  selectedKey:c=>c.date+c.slot.start,window:{confirm:()=>confirmBatch},updateAll(){},updateBundle(){},bundleParts:new Map(),
  WORD_MIME:"application/vnd.openxmlformats-officedocument.wordprocessingml.document",URLSearchParams,
  rphFileRequest:c=>({key:c.date+c.slot.start}),async fetchRphPart(){requests.push(["Word"]);return {blob:"document"}},
  async fetch(path,options){
   requests.push([path,options]);
   const ok=path.includes("availability")?allow:!recordsFail||!path.includes("records?");
   const j=path.includes("availability")?{enabled:allow}:path.includes("records?")?{items:existing}:
    path.includes("import-word")?{fields:content}:{item:{id:"server-id"}};
   return {ok,json:async()=>j};
  }
 };
 vm.runInNewContext(code+"\nthis.saveErphSlots=saveErphSlots;this.erphDraft=erphDraft;this.erphConflict=erphConflict;",ctx);
 const result=ctx.erphDraft(a,imported);assert.equal(result.reflection,"");assert.equal(result.status,"draft");assert.equal(result.objectives,imported.objectives);
 assert.equal(ctx.erphConflict(a,[{teaching_date:a.date,start_time:"08:20:00",end_time:"08:30:00"}]),true);
 assert.equal(ctx.erphConflict(b,[{teaching_date:a.date,start_time:"08:20:00",end_time:"09:00:00"}]),false);
 await ctx.saveErphSlots(slots,leaf,status,epoch);
 return {requests,status,posts:requests.filter(([p,o])=>p==="/api/erph/records"&&o.method==="POST")};
}
(async()=>{
 const record={teaching_date:a.date,start_time:"08:00:00",end_time:"09:00:00"};
 const good=await run({existing:[record]});
 assert.equal(good.posts.length,1);
 assert.equal(JSON.parse(good.posts[0][1].body).class_name,b.slot.class_name);
 assert.match(good.status.textContent,/1 draf disimpan · 1 slot bertindih dilangkau/);
 for(const options of [{allow:false},{recordsFail:true},{confirmBatch:false},{epoch:1},{content:{title:"Nombor"}}]){
   const r=await run(options);assert.equal(r.posts.length,0);
 }
 const both=await run();assert.equal(both.posts.length,2);
 assert.ok(both.posts.every(([,o])=>JSON.parse(o.body).reflection===""));
 console.log("e-RPH direct/batch drafts, paid access, no-overwrite and criterion reflection: PASS");
})().catch(e=>{console.error(e);process.exitCode=1;});
