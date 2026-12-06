"use strict";
const assert=require("node:assert/strict"),fs=require("node:fs"),vm=require("node:vm");
const html=fs.readFileSync("web_v1_static_preview/erph_records.html","utf8");
const code=html.slice(html.indexOf("const SUBMISSION_PLATFORMS="),html.indexOf("function slotMatches("));
const elements=new Map();
function el(id){
 if(!elements.has(id))elements.set(id,{value:"",hidden:false,disabled:false,textContent:"",replaceChildren(...options){this.options=options;this.value=options[0]?.value||"";},removeAttribute(k){delete this[k];},select(){this.selected=true},focus(){}});
 return elements.get(id);
}
const writes=[],exportCalls=[];let unsaved=false,ask=true;
const ctx={document:{getElementById:el},Option:function(text,value){this.text=text;this.value=value},navigator:{clipboard:{writeText:async value=>writes.push(value)}},seq:1,dirty:()=>unsaved,confirm:()=>ask,exportRecords:async fmt=>exportCalls.push(fmt)};
vm.runInNewContext(code+"\nthis.refreshSubmission=refreshSubmission;this.updateSubmission=updateSubmission;this.submissionValue=submissionValue;",ctx);
const id=k=>el("submission-"+k);
const rows=[{teaching_date:"2027-01-11",subject_name:"BM",class_name:"1 Amanah",start_time:"08:00:00",status:"draft",objectives:"Menyebut kata\nMembaca ayat",reflection:""},{teaching_date:"2027-01-11",subject_name:"Matematik",class_name:"2 Amanah",start_time:"09:00:00",status:"saved",objectives:"Menambah nombor"}];
(async()=>{
 ctx.refreshSubmission([]);assert.equal(id("panel").hidden,true);
 ctx.refreshSubmission(rows);assert.equal(id("panel").hidden,false);
 id("platform").value="kpm";ctx.updateSubmission();
 assert.equal(id("copy").hidden,false);assert.equal(id("export").hidden,true);
 assert.match(id("link").href,/erph-kpmv1/);
 id("field").value="objectives";ctx.updateSubmission();assert.equal(id("text").value,rows[0].objectives);
 await id("copy-button").onclick();assert.equal(writes[0],rows[0].objectives);
 id("record").value="1";ctx.updateSubmission();assert.equal(id("text").value,rows[1].objectives);
 id("field").value="owner_telegram_id";ctx.updateSubmission();assert.equal(id("text").value,"");assert.equal(id("copy-button").disabled,true);
 id("field").value="start_time";ctx.updateSubmission();assert.equal(id("text").value,"09:00");
 id("platform").value="classroom";ctx.updateSubmission();assert.equal(id("copy").hidden,true);assert.equal(id("link").href,"https://classroom.google.com/");
 unsaved=true;id("pdf").onclick();assert.equal(exportCalls.length,0);
 unsaved=false;ask=false;id("pdf").onclick();assert.equal(exportCalls.length,0);
 ask=true;id("pdf").onclick();assert.deepEqual(exportCalls,["pdf"]);
 id("platform").value="drive";ctx.updateSubmission();assert.equal(id("link").href,"https://drive.google.com/");
 id("platform").value="other";ctx.updateSubmission();assert.equal(id("link").hidden,true);
 ctx.refreshSubmission([]);assert.equal(id("panel").hidden,true);assert.equal(id("text").value,"");id("pdf").onclick();assert.equal(exportCalls.length,1);
 assert.doesNotMatch(code,/fetch\s*\(|localStorage|sessionStorage/);
 console.log("e-RPH platform guidance, saved fields, clipboard, export guards: PASS");
})().catch(e=>{console.error(e);process.exitCode=1;});
