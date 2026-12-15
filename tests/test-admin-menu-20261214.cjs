const assert=require("node:assert/strict"), fs=require("node:fs"), vm=require("node:vm");
const root="web_v1_static_preview/";
const html=fs.readFileSync(root+"index.html","utf8");
const code=fs.readFileSync(root+"admin-usage.js","utf8");
const chat=fs.readFileSync(root+"web-admin-chat.js","utf8");
const menu=html.slice(html.indexOf('<nav class="sidebar-menu"'),html.indexOf('<button id="logout"'));
const start=html.indexOf('<section id="view-admin"');
const end=html.indexOf('<dialog id="menu-access-notice"',start);
const markup=html.slice(start,end);
assert.ok(start>html.indexOf('<div class="app-main">'));
assert.match(html,/const webViews=new Map\(\[[^\n]+\["admin","view-admin"\]/);
assert.match(menu,/<a id="web-admin-tab"[^>]+ hidden href="\/menu\/pusat-admin"[^>]*>[\s\S]+?id="admin-notify-count"/);
assert.ok(menu.indexOf('id="web-admin-tab"')<menu.indexOf('id="sidebar-more"'));
assert.match(markup,/<div id="web-admin-top"[^>]+ hidden>/);
assert.match(markup,/<section id="view-admin"[^>]+ hidden>/);
assert.equal((markup.match(/id="admin-payment-refresh"/g)||[]).length,1);
assert.match(markup,/id="admin-pay-pane-rakan"[^>]+role="tabpanel"[^>]+>\s*<section id="admin-payments"/);
assert.match(markup,/id="admin-pay-pane-zip"[^>]+role="tabpanel"[^>]+ hidden>\s*<section id="admin-transisi-orders"/);
assert.match(markup,/id="admin-operations"|id="admin-management-heading"/);
assert.match(chat,/if\(view\?\.hidden\)tab\.click\(\);[\s\S]*?disclosure\)disclosure\.open=true;\s*await openThread/);
const viewMap=html.match(/const webViews=new Map\([^\n]+/)[0];
const navigation=html.match(/function canActivateWebView[\s\S]+?(?=const lockedMenuLabels)/)[0];
function browserHarness(isAdmin){
 const views=new Map(),history=[];
 const get=id=>{if(!views.has(id))views.set(id,{hidden:true});return views.get(id);};
 const createLink=(name,path,hidden)=>({hidden,dataset:{webView:name,pageTitle:name},
  getAttribute:()=>path,setAttribute(){},removeAttribute(){},classList:{toggle(){}}});
 const guide=createLink("guide","/menu/panduan",false);
 const link=createLink("admin","/menu/pusat-admin",!isAdmin);
 const webViewButtons=[guide,link],webViewLinks=new Map(webViewButtons.map(b=>[b.dataset.webView,b]));
 const b={document:{getElementById:get},location:{pathname:"/menu/panduan"},sidebarMore:{contains(){return false;}},
  history:{pushState(_x,_y,p){history.push(p);}},webViewButtons,webViewLinks,workspacePanel:{hidden:false},restoreRphEditor(){},window:{}};
 vm.runInNewContext(viewMap+"\n"+navigation+"\nthis.switchView=showWebView;",b);
 assert.equal(b.switchView("admin"),isAdmin);
 assert.equal(get("view-admin").hidden,!isAdmin);
 assert.deepEqual(history,isAdmin?["/menu/pusat-admin"]:[]);
 assert.equal(b.switchView("guide"),true);
 assert.equal(get("view-admin").hidden,true);
}
browserHarness(true);
browserHarness(false);
const duplicates=[...markup.matchAll(/\sid="([^"]+)"/g)].map(m=>m[1]);
assert.equal(duplicates.length,new Set(duplicates).size);

const doc=new Map();
function buy(id){
 if(!doc.has(id))doc.set(id,{
  id, attrs:Object.create(null), events:Object.create(null), hidden:false, open:false, textContent:"", focused:0,
  setAttribute(k,v){this.attrs[k]=v;}, getAttribute(k){return this.attrs[k];},
  addEventListener(k,fn){this.events[k]=fn;},dispatchEvent(e){this.events[e.type]?.(e);},
  closest(){return this;},focus(){this.focused++;},
  scrollIntoView(){this.scrolled=true;}, click(){this.events.click?.();},
  classList:{toggle(){}}, replaceChildren(){}, querySelector(){return buy("analytics");}
 });
 return doc.get(id);
}
const rakan=buy("admin-pay-tab-rakan"), zip=buy("admin-pay-tab-zip"), rp=buy("admin-pay-pane-rakan"), zp=buy("admin-pay-pane-zip");
rakan.attrs["aria-controls"]=rp.id;zip.attrs["aria-controls"]=zp.id;zp.hidden=true;
const seen=[];
const buttons=[rakan,zip],tabList=buy("pay-tabs");
tabList.querySelectorAll=()=>buttons;
tabList.contains=button=>buttons.includes(button);
const context={
 Event:class{constructor(type){this.type=type;}},
 document:{getElementById:buy,querySelector:sel=>sel===".admin-payment-tabs"?tabList:null,querySelectorAll:sel=>sel.startsWith(".admin-payment-tabs")?[rakan,zip]:[],addEventListener(){},hidden:true},
 window:{setInterval(){},addEventListener(){},cikgulajuPaymentsAdminLoad(){seen.push([rakan.attrs["aria-selected"],zip.attrs["aria-selected"]]);}},
};
const tabStart=code.indexOf("/* Presentation-only tabs.");
assert.ok(tabStart>0);
vm.runInNewContext(code.slice(tabStart),context);
const audit=(expectZip)=>{
 assert.equal(rp.hidden,expectZip);
 assert.equal(zp.hidden,!expectZip);
 assert.equal(zip.tabIndex,expectZip?0:-1);
 assert.equal(rakan.tabIndex,expectZip?-1:0);
 assert.equal(rakan.attrs["aria-selected"],String(!expectZip));
 assert.equal(zip.attrs["aria-selected"],String(expectZip));
};
tabList.events.click({target:zip});audit(true);
let intercepted=false;
tabList.events.keydown({target:zip,key:"ArrowLeft",preventDefault(){intercepted=true;}});
audit(false);assert.equal(rakan.focused,1);assert.equal(intercepted,true);
const sets=buy("admin-pay-tab-sets"),sp=buy("admin-pay-pane-sets");
sets.attrs["aria-controls"]=sp.id;sp.hidden=true;buttons.push(sets);
let newLoads=0;
sets.addEventListener("cikgulaju:paymenttab",()=>newLoads++);
tabList.events.keydown({target:rakan,key:"End",preventDefault(){}});
assert.equal(sets.attrs["aria-selected"],"true");assert.equal(sets.focused,1);
assert.equal(sp.hidden,false);assert.equal(rp.hidden,true);assert.equal(zp.hidden,true);assert.equal(newLoads,1);
tabList.events.click({target:sets});assert.equal(newLoads,2);
tabList.events.keydown({target:sets,key:"ArrowRight",preventDefault(){}});
audit(false);assert.equal(sp.hidden,true);
(async ()=>{
 buy("view-admin").hidden=true;
 let navigation=0;
 buy("web-admin-tab").addEventListener("click",()=>{navigation++;buy("view-admin").hidden=false;});
 buy("admin-transisi-status").value="approved";
 await context.window.cikgulajuOpenAdminSection("transisi");
 audit(true);
 assert.equal(navigation,1);
 assert.equal(buy("admin-transisi-status").value,"pending");
 assert.equal(buy("admin-transisi-orders").scrolled,true);
 buy("admin-payment-filter").value="rejected";
 await context.window.cikgulajuOpenAdminSection("payment");
 audit(false);
 assert.equal(buy("admin-payment-filter").value,"pending");
 assert.equal(buy("admin-payments").scrolled,true);
 assert.deepEqual(seen,[["false","true"],["true","false"]]);
 for(const [section,id] of [["chat","admin-chat-disclosure"],["feedback","admin-feedback-disclosure"],["affiliate","admin-affiliate-disclosure"],["users","admin-users-directory"],["analytics","admin-analytics-disclosure"]]){
  assert.equal(buy(id).open,false);
  await context.window.cikgulajuOpenAdminSection(section);
  assert.equal(buy(id).open,true);
 }
 buy("web-admin-top").hidden=true;
 await context.window.cikgulajuOpenAdminSection("transisi");
 audit(false);assert.equal(seen.length,2);assert.equal(navigation,1);
 console.log("PASS: tabs, keyboard, pending shortcuts, disclosures and admin gate");
})().catch(e=>{console.error(e);process.exitCode=1;});
