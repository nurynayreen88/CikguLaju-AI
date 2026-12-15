const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");
const source = fs.readFileSync("web_v1_static_preview/admin-usage.js", "utf8");
const begin = source.lastIndexOf("(function(){");
assert.ok(begin >= 0 && source.slice(begin).includes('guestReview'));
const nodes = new Map(), requests = [], navigation = [];
class Node {
  constructor(){this.hidden=false;this.classList={toggle:()=>{}};this.listeners={};this.children=[];}
  addEventListener(k,fn){this.listeners[k]=fn;}
  append(...c){this.children.push(...c);}
  replaceChildren(...c){this.children=c;}
}
const document = {
  hidden: false, getElementById(id){if(!nodes.has(id))nodes.set(id,new Node());return nodes.get(id);},
  createElement:()=>new Node(), addEventListener(){}, querySelectorAll:()=>[],
};
const window = {addEventListener(){},setInterval(){},location:{assign(url){navigation.push(url);}}};
let guests = 2, legacy = 0, sets = 0, regular = 0;
let failure = false;
const guestURL = "/transisi-tahun-1/beli/admin";
async function fetch(url){
  requests.push(url);
  if(url === guestURL+"/pending-count")return {ok:!failure,json:async()=>({pending:guests})};
  if(url === "/transisi-tahun-1/zip/admin/pending-count")return {ok:true,json:async()=>({pending:legacy})};
  if(url === "/api/web/rph/zip-sale/admin/pending-count")return {ok:true,json:async()=>({pending:sets})};
  return {ok:true,json:async()=>({items:[],counts:{payment:regular},total:regular,more:false})};
}
const turn = ()=>new Promise(resolve=>setImmediate(resolve));
vm.runInNewContext(source.slice(begin),{window,document,fetch,AbortSignal});
(async ()=>{
  await turn();
  assert.equal(nodes.get("admin-notify-count").textContent,"2");
  assert.equal(nodes.get("admin-notify-payment").textContent,"2");
  const list = nodes.get("admin-notify-list");
  assert.equal(list.children.length,1);
  assert.match(list.children[0].children[0].children[0].textContent,/tanpa akaun/);
  list.children[0].children[1].listeners.click();
  assert.deepEqual(navigation,[guestURL+"?status=review_pending"]);
  await window.cikgulajuOpenAdminSection("billing");
  assert.equal(navigation.length,2);
  assert.equal(requests.filter(u=>u===guestURL+"/pending-count").length,1);
  guests=0;legacy=3;sets=4;regular=1;
  window.cikgulajuAdminNotificationsRefresh();
  await turn();
  assert.equal(nodes.get("admin-notify-count").textContent,"8");
  assert.equal(list.children.length,1);
  assert.match(list.children[0].children[0].children[1].textContent,/ZIP Transisi: 3.*Set ZIP RPH: 4/);
  failure=true;
  window.cikgulajuAdminNotificationsRefresh();
  await turn();
  assert.equal(nodes.get("admin-notify-payment").textContent,"8*");
  assert.equal(nodes.get("admin-notify-count").textContent,"8");
  console.log("Guest receipt badge, direct review navigation, legacy/set counts, fallback: PASS");
})().catch(error=>{console.error(error);process.exitCode=1;});
