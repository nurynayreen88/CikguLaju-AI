(() => {
 "use strict";
 const block = document.getElementById("partner-word-zip");
 if (!block) return;
 const button=block.querySelector("button"), status=block.querySelector("[role=status]");
 const fields=["curriculum","year","subject"].map(k=>document.getElementById(k));
 const api="/api/web/rph/partner-word-zip", opts={credentials:"same-origin",cache:"no-store",redirect:"error"};
 let selected=null, stroke=0, last="", busy=false;
 const pick=()=>Object.fromEntries(fields.map(x=>[x.id,x.value]));
 const key=s=>[s.curriculum,s.year,s.subject].join("/");
 function reload(force=false){
  const s=pick(), k=key(s);
  if(!force&&k===last)return;
  last=k;const now=++stroke;selected=null;block.hidden=true;
  if(k!=="kp2027/1/PJ_KP2027")return;
  fetch(api+"?"+new URLSearchParams(s),opts).then(async r=>{
   if(!r.ok||now!==stroke)return;
   const d=await r.json();
   if(now!==stroke||d.available!==true||d.word_count!==96)return;
   selected=s;status.textContent=d.word_count+" RPH Word. Isi maklumat kelas selepas muat turun.";
   block.hidden=false;button.disabled=busy;
  }).catch(()=>{});
 }
 fields.forEach(f=>f.addEventListener("change",()=>reload()));
 new MutationObserver(()=>reload()).observe(fields[2],{childList:true});
 const banner=document.getElementById("account-access");
 if(banner)new MutationObserver(()=>reload(true)).observe(banner,{childList:true});
 button.addEventListener("click",async ()=>{
  if(!selected||busy||key(selected)!==key(pick()))return;
  busy=true;button.disabled=true;const current=stroke;
  try{
   const r=await fetch(api,{...opts,method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(selected)});
   const d=await r.json();
   if(current!==stroke)return;
   if(!r.ok)throw Error(d.error||"ZIP belum tersedia.");
   const u=new URL(d.url);
   if(u.origin!=="https://soxakntcanbycjoygrcx.supabase.co"||
      u.pathname!=="/storage/v1/object/sign/cikgulaju-materials/rph-partner-word/kp2027-pj-sk-tahun-1-v1.zip"||
      !u.searchParams.get("token")||!u.searchParams.get("download"))throw Error("Pautan muat turun tidak sah.");
   const a=document.createElement("a");a.href=u.href;a.rel="noreferrer";a.referrerPolicy="no-referrer";
   document.body.appendChild(a);a.click();a.remove();
   status.textContent="Muat turun disediakan.";
  }catch(e){if(current===stroke)status.textContent=e.message||"ZIP belum tersedia.";}
  finally{busy=false;button.disabled=false;}
 });
 reload();
})();
