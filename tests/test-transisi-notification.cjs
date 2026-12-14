const fs=require('fs'),assert=require('assert/strict'),vm=require('vm');
const s=fs.readFileSync('web_v1_static_preview/admin-usage.js','utf8');
const start=s.lastIndexOf('(function',s.indexOf('const top=get("web-admin-top")'));
const doc=Object.create(null),actions=[],opened=[];
function el(){return {hidden:false,textContent:'',children:[],dataset:{},addEventListener(k,fn){this[k]=fn;},replaceChildren(...nodes){this.children=nodes;},append(...m){this.children.push(...m);},classList:{toggle(){}},scrollIntoView(){},remove(){this.removed=true;}};}
const get=k=>doc[k]||=(el()); let transisi=2,sets=3,main=1;
const rakan=get('rakan-shortcut'),zip=get('transisi-shortcut');
get('web-admin-top').querySelector=k=>k.includes('transisi')?zip:rakan;
rakan.dataset.adminShortcut='payment';zip.dataset.adminShortcut='transisi';
const box={AbortSignal,window:{addEventListener(){},setInterval(){},
 cikgulajuSelectAdminPayment(kind){opened.push(kind);}},document:{createElement:el,createTextNode:s=>s,getElementById:get,querySelectorAll(sel){return sel.includes('shortcut')?[rakan]:[];},addEventListener(){},hidden:false},fetch:async route=>{
 actions.push(route);
 if(route.includes('rph/zip-sale/admin/pending-count'))return {ok:sets!==null,json:async()=>({pending:sets})};
 if(route.includes('pending-count'))return {ok:true,json:async()=>({pending:transisi})};
 return {status:200,ok:true,json:async()=>({items:[],counts:{payment:main},total:main,more:false})};
}};
vm.runInNewContext(s.slice(start),box);
const tick=()=>new Promise(r=>setImmediate(r));
(async()=>{
 await tick();
 assert.equal(actions.length,3);
 assert.equal(zip.removed,true);
 assert.equal(rakan.children[0],'💳 Bayaran ');
 assert.equal(get('admin-notify-payment').textContent,'6');
 assert.equal(get('admin-notify-count').textContent,'6');
 const li=get('admin-notify-list').children[0];
 assert.equal(li.children[0].children[1].textContent,'ZIP Transisi: 2 · Set ZIP RPH: 3');
 rakan.click();assert.equal(opened.at(-1),'rakan');
 main=transisi=0;box.window.cikgulajuAdminNotificationsRefresh();await tick();
 rakan.click();assert.equal(opened.at(-1),'sets');
 assert.equal(get('admin-notify-count').textContent,'3');
 sets=null;box.window.cikgulajuAdminNotificationsRefresh();await tick();
 assert.equal(get('admin-notify-payment').textContent,'—');
 assert.match(get('admin-notify-status').textContent,/belum tersedia/);
 sets=0;box.window.cikgulajuAdminNotificationsRefresh();await tick();
 assert.equal(get('admin-notify-payment').textContent,'0');
 assert.equal(get('admin-notify-list').children.length,0);
 assert.equal(get('admin-notify-count').textContent,'0');
 console.log('Unified payment shortcut, three counts, partial service failures and correct routing verified.');
})().catch(e=>{console.error(e);process.exitCode=1;});
