const fs=require('fs'),assert=require('assert/strict'),vm=require('vm');
const s=fs.readFileSync('web_v1_static_preview/admin-usage.js','utf8');
const start=s.lastIndexOf('(function',s.indexOf('const top=get("web-admin-top")'));
const doc=Object.create(null),actions=[];
function el(){return {hidden:false,textContent:'',children:[],addEventListener(){},replaceChildren(){this.children=[];},append(...m){this.children.push(...m);},classList:{toggle(){}}};}
const get=k=>doc[k]||=(el()); let pending=2, main=1;
const box={AbortSignal,window:{addEventListener(){},setInterval(){}},document:{createElement:el,getElementById:get,querySelectorAll(){return[];},addEventListener(){},hidden:false},fetch:async route=>{
  actions.push(route);
  if(route.includes('pending-count'))return {ok:true,json:async()=>({pending})};
  return {status:200,ok:true,json:async()=>({items:[],counts:{payment:main},total:main,more:false})};
}};
vm.runInNewContext(s.slice(start),box);
setImmediate(()=>{
 assert.equal(actions.length,2);
 const li=get('admin-notify-list').children[0];assert.match(li.children[0].children[0].textContent,/ZIP/);
 assert.equal(li.children[1].textContent,"Semak Resit ZIP Transisi");
 assert.equal(get('admin-notify-transisi').textContent,'2');
 assert.equal(get('admin-notify-payment').textContent,'1');
 assert.equal(get('admin-notify-count').textContent,'3');
 pending=0;box.window.cikgulajuAdminNotificationsRefresh();
 setImmediate(()=>{assert.equal(get('admin-notify-list').children.length,0);assert.equal(get('admin-notify-count').textContent,'1');console.log('Separate buyer receipts, admin totals and cleared badge verified.');});
});
