"use strict";
const fs=require("node:fs"),vm=require("node:vm"),assert=require("node:assert/strict");
const html=fs.readFileSync("web_v1_static_preview/index.html","utf8");
const start=html.indexOf("const lockedMenuLabels=");
const end=html.indexOf('document.querySelectorAll("[data-guide-view]")',start);
assert.ok(start>0&&end>start);
const buttons={};
for(const name of ["transisi","teacher-tasks","erph","referral","admin","rpt","rph","today","pbd","daily-dashboard"]){
 buttons[name]={dataset:{webView:name},addEventListener(_,cb){this.cb=cb;},getAttribute(){return "view-"+name;}};
}
const dom={};
const elements=x=>dom[x]??=(x==="menu-access-notice"?{open:false,showModal(){this.open=true;},close(){this.open=false;}}:{textContent:"",hidden:false,focus(){},scrollIntoView(){},addEventListener(_,cb){this.cb=cb;},getAttribute:()=>x+"-title"});
const calls=[],api=[],opened=[];
let erphResult={status:403},tasksResult={status:200,data:{can_manage:false}};
// Admin preview observes the hidden flag in Chromium; no mutations are needed for these isolated menu assertions.
const sandbox={Object,Promise,MutationObserver:class {observe(){}},window:{cikgulajuReferralInit:async()=>{buttons.referral.dataset.menuAccess="denied";}},document:{getElementById(id){return id==="erph-private-entry"?buttons.erph:elements(id);}},
 fetch:async(url,opts)=>{api.push([url,opts]);let r=url.includes("erph")?erphResult:tasksResult;return {ok:r.status===200,status:r.status,json:async()=>r.data||{}};},
 webViewButtons:Object.values(buttons).filter(x=>x!==buttons.erph),navigatingFromAddress:false,
 showWebView(name,opt){calls.push([name,opt.record]);return true;},
 history:{pushState(_,__,url){opened.push(url);}},location:{assign(p){opened.push(p)}},loadTeacherClasses:async()=>{},curriculum:{value:"kssr"}
};
vm.createContext(sandbox);vm.runInContext(html.slice(start,end),sandbox);
async function click(key,event={}){
 const e={button:0,currentTarget:buttons[key],defaultPrevented:false,preventDefault(){this.defaultPrevented=true;},stopImmediatePropagation(){this.stopped=true;},...event};
 await buttons[key].cb(e);return e;
}
(async()=>{
 buttons.transisi.dataset.menuAccess="denied";
 await click("transisi");assert.deepEqual(calls,[]);assert.equal(elements("menu-access-title").textContent,"Akses tidak dibenarkan");assert.equal(elements("menu-access-payment").hidden,true);
 assert.equal(elements("menu-access-transisi-notices").hidden,false);
 assert.match(html,/1\. Rakan Pembangun/);
 assert.match(html,/2\. ZIP Transisi sahaja/);
 assert.match(html,/id="menu-access-payment" href="\/menu\/bayaran"/);
 assert.match(html,/<a id="web-admin-tab"[^\n]+ hidden href=/);
 assert.doesNotMatch(html,/id="erph-private-entry" hidden/);
 await click("teacher-tasks");assert.deepEqual(calls,[]);assert.match(elements("menu-access-copy").textContent,/Pengurusan Tugas Guru/);
 assert.equal(elements("menu-access-payment").hidden,false);
 assert.equal(elements("menu-access-transisi-notices").hidden,true);
 await click("erph");assert.deepEqual(opened,[]);assert.match(elements("menu-access-copy").textContent,/e-RPH Saya/);
 await click("referral");assert.deepEqual(calls,[]);assert.match(elements("menu-access-copy").textContent,/belum mempunyai akses Affiliate/);
 for(const x of ["rpt","rph","today","pbd","daily-dashboard"])await click(x);
 assert.deepEqual(calls.map(x=>x[0]),["rpt","rph","today","pbd","daily-dashboard"]);
 delete buttons.transisi.dataset.menuAccess;tasksResult={status:200,data:{can_manage:true}};erphResult={status:200,data:{enabled:true}};buttons.referral.dataset.menuAccess="allowed";
 for(const x of ["transisi","teacher-tasks","referral"])await click(x);
 await click("erph");assert.deepEqual(calls.slice(-3).map(x=>x[0]),["transisi","teacher-tasks","referral"]);assert.deepEqual(opened,["/erph"]);
 erphResult={status:404};await click("erph");assert.equal(elements("menu-access-title").textContent,"Menu belum tersedia");assert.equal(elements("menu-access-payment").hidden,true);
 erphResult={status:503};await click("erph");assert.equal(elements("menu-access-title").textContent,"Akses belum dapat disahkan");
 sandbox.navigatingFromAddress=true;buttons.transisi.dataset.menuAccess="denied";await click("transisi");assert.equal(elements("menu-access-title").textContent,"Akses tidak dibenarkan");
 sandbox.location.hash="#transisi-zip-bottom";
 await click("transisi");assert.equal(elements("transisi-pdp-grid").hidden,true);assert.deepEqual(calls.at(-1),["transisi",false]);
 assert.match(html,/id="open-transisi-zip" href="\/menu\/transisi-tahun-1#transisi-zip-bottom"/);
 assert.match(html,/id="transisi-zip-content"/);
 const before=api.length;await click("erph",{ctrlKey:true});assert.equal(api.length,before);
 console.log("Denied dashboard actions, payment link, free menus, paid flow, direct URL and unavailable states OK");
})().catch(e=>{console.error(e);process.exit(1)});
