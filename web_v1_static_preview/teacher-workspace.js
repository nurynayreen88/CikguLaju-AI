(()=>{
"use strict";
const $=id=>document.getElementById(id);
if(!$("view-daily-dashboard"))return;
const endpoint="/api/web/teacher-workspace/";
const today=()=>{const p=Object.fromEntries(new Intl.DateTimeFormat("en-CA",{timeZone:"Asia/Kuala_Lumpur",year:"numeric",month:"2-digit",day:"2-digit"}).formatToParts(new Date()).map(v=>[v.type,v.value]));return p.year+"-"+p.month+"-"+p.day;};
const statusLabels={draft:"Draf",pending:"Belum selesai",done:"Selesai"};
const el=(tag,text,cls)=>{const n=document.createElement(tag);if(text!==undefined)n.textContent=text;if(cls)n.className=cls;return n;};
async function api(url,options={}){
 const r=await fetch(url,{credentials:"same-origin",cache:"no-store",...options});
 const data=await r.json().catch(()=>({}));
 if(!r.ok)throw Error(data.error||"Maklumat belum dapat dibaca.");
 return data;
}
const navigate=view=>document.querySelector('[data-web-view="'+view+'"]')?.click();
function links(available){for(const id of ["tw-erph-link","tw-open-erph"])$(id).hidden=!available;}
for(const id of ["tw-erph-link","tw-open-erph"])$(id).addEventListener("click",()=>location.assign("/erph"));
async function erph(date){
 const enabled=await api("/api/erph/availability");
 if(enabled.enabled!==true)throw Error();
 links(true);
 return api("/api/erph/records?"+new URLSearchParams({date,scope:"day"}));
}
let dashboardRequest=0;
async function dashboard(){
 const token=++dashboardRequest;
 const date=$("teacher-dashboard-date").value||today();
 $("teacher-dashboard-date").value=date;
 for(const id of ["tw-slots","tw-complete","tw-erph","tw-pbd","tw-tasks"])$(id).textContent="—";
 $("tw-dashboard-status").textContent="Menyemak rekod sebenar…";
 $("tw-slots-list").replaceChildren();$("tw-dashboard-tasks").replaceChildren();links(false);
 const [timetable,rph,tasks,pbd]=await Promise.allSettled([
   api("/api/web/rph/hari-ini?"+new URLSearchParams({date})),
   erph(date),api(endpoint+"records?"+new URLSearchParams({date})),api(endpoint+"pbd-count?"+new URLSearchParams({date}))
 ]);
 if(token!==dashboardRequest)return;
 const notes=[];
 if(timetable.status==="fulfilled"){
   const d=timetable.value;
   const slots=d.closure||d.weekend?[]:d.entries.filter(s=>s.reason!=="Waktu tanpa PdP.");
   $("tw-slots").textContent=String(slots.length);
   const complete=s=>s.progress&&Object.values(s.progress).length>0&&Object.values(s.progress).every(p=>Number.isInteger(p.completed)&&p.completed>0);
   if(!d.progress_unavailable && (slots.length===0 || slots.every(s=>s.progress)))$("tw-complete").textContent=String(slots.filter(complete).length);
   if(d.closure||d.weekend)notes.push(d.closure||"Hujung minggu.");
   if(d.holiday_notice)notes.push(d.holiday_notice);
   if(!slots.length)$("tw-slots-list").append(el("p","Tiada slot PdP pada tarikh ini. Semak profil jika jadual belum diisi."));
   for(const slot of slots){
     const item=el("div",undefined,"tw-item");
     item.append(el("strong",slot.subject+" • "+slot.class_name),el("small",slot.start+" – "+slot.end),el("span",complete(slot)?"PdP selesai direkod":slot.progress?"PdP belum ditanda selesai":slot.reason||"Status PdP belum tersedia"));
     const b=el("button","Buka RPH Pantas");b.type="button";b.onclick=()=>{const field=$("today-date");if(field)field.value=date;$("rph-day-mode")?.click();navigate("today");};item.append(b);$("tw-slots-list").append(item);
   }
 }else notes.push("Jadual mengajar belum dapat dibaca.");
 if(rph.status==="fulfilled")$("tw-erph").textContent=String(rph.value.items.filter(r=>r.status==="saved"||r.status==="completed").length);
 else notes.push("Bilangan e-RPH belum dapat disahkan.");
 if(pbd.status==="fulfilled")$("tw-pbd").textContent=String(pbd.value.count)+(pbd.value.more?"+":"");
 else notes.push("Bilangan PBD belum dapat disahkan.");
 if(tasks.status==="fulfilled"){
   const rows=tasks.value.items;
   $("tw-tasks").textContent=String(rows.filter(r=>r.status!=="done").length)+(tasks.value.more?"+":"");
   if(!rows.length)$("tw-dashboard-tasks").append(el("p","Tiada tugas direkod untuk tarikh ini."));
   rows.forEach(r=>{const item=el("div",undefined,"tw-item");item.append(el("strong",r.title),el("small",statusLabels[r.status]));$("tw-dashboard-tasks").append(item);});
 }else notes.push("Rekod tugasan belum dapat dibaca.");
 $("tw-dashboard-status").textContent=notes.join(" ");
}
$("teacher-dashboard-date").addEventListener("change",dashboard);
$("teacher-dashboard-refresh").addEventListener("click",dashboard);
window.teacherDashboardLoad=dashboard;
let types=null,editing=null,page=1,listToken=0,loaded=false,saving=false,canManage=false;
function fields(values=[]){
 $("tw-details").replaceChildren();
 if(!types||!types[$("tw-kind").value])return;
 types[$("tw-kind").value][1].forEach((label,i)=>{
  const id="tw-field-"+i,l=el("label",label);l.htmlFor=id;
  const t=el("textarea");t.id=id;t.rows=3;t.maxLength=4000;t.value=values[i]||"";
  $("tw-details").append(l,t);
 });
}
function reset(){
 editing=null;$("tw-form").reset();$("tw-date").value=today();fields();$("tw-save-note").textContent=canManage?"":"Modul ini memerlukan akses Rakan Pembangun atau langganan aktif.";
}
function edit(r){
 editing=r;$("tw-kind").value=r.kind;$("tw-title").value=r.title;$("tw-date").value=r.event_date;$("tw-status").value=r.status;fields(r.details);
 $("tw-save-note").textContent="Menyunting rekod sedia ada.";$("tw-title").focus();
}
async function loadList(){
 const token=++listToken;const q=new URLSearchParams({page:String(page)});
 if($("tw-filter").value)q.set("kind",$("tw-filter").value);
 if($("tw-filter-date").value)q.set("date",$("tw-filter-date").value);
 $("tw-list-note").textContent="Memuatkan rekod…";
 $("tw-prev").disabled=true;$("tw-next").disabled=true;
 try{
  const data=await api(endpoint+"records?"+q);
  if(token!==listToken)return;
  $("tw-records").replaceChildren();$("tw-page").textContent="Halaman "+page;
  $("tw-prev").disabled=page===1;$("tw-next").disabled=!data.more;
  $("tw-list-note").textContent=data.items.length?"":"Tiada rekod dalam penapis ini.";
  data.items.forEach(r=>{
    const item=el("div",undefined,"tw-item"), actions=el("div",undefined,"tw-shortcuts");
    item.append(el("strong",r.title),el("small",(types[r.kind]?.[0]||r.kind)+" · "+r.event_date+" · "+statusLabels[r.status]));
    const b=el("button","Edit");b.type="button";b.disabled=!canManage;b.onclick=()=>edit(r);
    const w=el("button","Muat turun Word");w.type="button";w.disabled=!canManage;w.onclick=async()=>{
       w.disabled=true;try{
        const response=await fetch(endpoint+"records/"+encodeURIComponent(r.id)+"/word",{credentials:"same-origin",cache:"no-store"});
        if(!response.ok)throw Error((await response.json()).error||"Muat turun gagal.");
        const url=URL.createObjectURL(await response.blob()),a=el("a");a.href=url;a.download=r.kind+"_CikguLaju.docx";a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
       }catch(e){$("tw-list-note").textContent=e.message;}finally{w.disabled=false;}
    };actions.append(b,w);item.append(actions);$("tw-records").append(item);
  });
 }catch(e){if(token===listToken){$("tw-records").replaceChildren();$("tw-list-note").textContent=e.message;}}
}
async function init(){
 if(!loaded){
   try{
    const metadata=await api(endpoint+"templates");types=metadata.types;canManage=metadata.can_manage===true;
    Object.entries(types).forEach(([value,[label]])=>{
     const option=el("option",label);option.value=value;$("tw-kind").append(option);
     $("tw-filter").append(option.cloneNode(true));
    });
    loaded=true;reset();$("tw-save").disabled=!canManage;if(!canManage)$("tw-save-note").textContent="Modul ini memerlukan akses Rakan Pembangun atau langganan aktif.";
   }catch(e){$("tw-save-note").textContent=e.message;return;}
 }
 api("/api/erph/availability").then(d=>links(d.enabled===true)).catch(()=>links(false));
 await loadList();
}
window.teacherTasksLoad=init;
$("tw-kind").addEventListener("change",()=>fields());
$("tw-new").addEventListener("click",reset);
$("tw-filter-go").onclick=()=>{page=1;loadList();};
$("tw-filter-clear").onclick=()=>{$("tw-filter-date").value="";page=1;loadList();};
$("tw-prev").onclick=()=>{if(page>1){page--;loadList();}};
$("tw-next").onclick=()=>{page++;loadList();};
$("tw-form").onsubmit=async e=>{
 e.preventDefault();if(saving||!types||!canManage)return;
 saving=true;$("tw-save").disabled=true;
 const payload={kind:$("tw-kind").value,title:$("tw-title").value,event_date:$("tw-date").value,status:$("tw-status").value,details:Array.from($("tw-details").querySelectorAll("textarea"),n=>n.value)};
 $("tw-save-note").textContent="Menyimpan…";
 try{
 const headers={"Content-Type":"application/json"};
 if(editing)headers["X-Record-Version"]=editing.version;
 const r=await api(endpoint+"records"+(editing?"/"+encodeURIComponent(editing.id):""),{method:editing?"PUT":"POST",headers,body:JSON.stringify(payload)});
 edit(r.item);$("tw-save-note").textContent="Rekod berjaya disimpan.";page=1;await loadList();
 }catch(e){$("tw-save-note").textContent=e.message;}finally{saving=false;$("tw-save").disabled=false;}
};
if(!$("view-daily-dashboard").hidden)dashboard();
})();
