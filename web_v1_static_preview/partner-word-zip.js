(() => {
 "use strict";
 const key=s=>[s.curriculum,s.year,s.subject].join("/");
 const api="/api/web/rph/partner-word-zip", opts={credentials:"same-origin",cache:"no-store",redirect:"error"};
 const packs=new Map([
  ["kssr/4/RBT",[32,"kssr-rbt-sk-tahun-4-v1-kolon.zip"]],
  ["kssr/5/RBT",[32,"kssr-rbt-sk-tahun-5-v1-kolon.zip"]],
  ["kssr/6/RBT",[32,"kssr-rbt-sk-tahun-6-v1-kolon.zip"]],
  ["kp2027/1/PI_KP2027",[113,"kp2027-pendidikan-islam-sk-tahun-1-v2-format.zip"," (Jawi)"]],
  ["kp2027/1/MORAL_KP2027",[113,"kp2027-pendidikan-moral-sk-tahun-1-v2-format.zip"," (Dokumen Kurikulum)"]],
  ["kp2027/1/ENGLISH_SK_KP2027_V2",[150,"kp2027-english-sk-tahun-1-bright-minds-v2-format.zip"," (Bright Minds)"]],
  ["kp2027/1/ENGLISH_SK_KP2027",[151,"kp2027-english-sk-tahun-1-dk-v2-format.zip"," (Dokumen Kurikulum)"]],
  ["kp2027/1/BM_SK_KP2027",[178,"kp2027-bm-sk-tahun-1-tema-v2-format.zip"," (Bank Tema)"]],
  ["kp2027/1/MATH_KP2027",[125,"kp2027-matematik-sk-tahun-1-v2-format.zip"]],
  ["kssr/3/MATH",[111,"kssr-matematik-sk-tahun-3-v2-kolon.zip"]],
  ["kssr/2/ARAB",[60,"kssr-bahasa-arab-sk-tahun-2-v1-kolon.zip"]],
  ["kssr/3/ARAB",[60,"kssr-bahasa-arab-sk-tahun-3-v1-kolon.zip"]],
  ["kssr/4/ARAB",[58,"kssr-bahasa-arab-sk-tahun-4-v2-refleksi.zip"]],
  ["kssr/5/ARAB",[60,"kssr-bahasa-arab-sk-tahun-5-v1-kolon.zip"]],
  ["kssr/6/ARAB",[60,"kssr-bahasa-arab-sk-tahun-6-v1-kolon.zip"]],
  ["kssr/4/MATH",[117,"kssr-matematik-sk-tahun-4-v2-kolon.zip"]],
  ["kssr/5/MATH",[117,"kssr-matematik-sk-tahun-5-v2-kolon.zip"]],
  ["kssr/6/MATH",[117,"kssr-matematik-sk-tahun-6-v2-kolon.zip"]],
  ["kssr/2/MATH",[111,"kssr-matematik-sk-tahun-2-v2-kolon.zip"]],
  ["kp2027/1/PJ_KP2027",[96,"kp2027-pj-sk-tahun-1-v2-format.zip"]],
  ["kp2027/1/ALAM_KP2027",[93,"kp2027-alam-sk-tahun-1-v2-format.zip"]]
 ]);
 // The standalone catalogue reuses the same server-side partner gate and
 // file-id whitelist. These are archive preparation actions, not purchases.
 const zipCatalogue = document.getElementById("zip-catalog-result");
 if (zipCatalogue) {
  const seen = new WeakSet();
  let catalogueBusy = false;
  const chip="/api/web/rph/zip-chip";
  const validOrder=/^[a-f0-9]{8}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{12}$/;
  const opener=/^\/p\/[a-f0-9-]{36}\/$/;
  const menuStatus=document.getElementById("zip-catalog-status");
  const staticNotice=zipCatalogue.parentElement.querySelector("p.notice");
  const body=(route,data)=>fetch(route,{...opts,method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(data)});
  const response=async r=>{if(!r.ok)throw Error("Bayaran belum dapat disahkan. Sila cuba semak semula.");return r.json();};
  function control(panel,label,fn,status){
   const e=document.createElement("button");e.type="button";e.textContent=label;
   e.addEventListener("click",async()=>{
    e.disabled=true;
    try{await fn();}catch(err){status.textContent=err.message;}
    finally{e.disabled=false;}
   });
   panel.append(e);
  }
  function hosted(url){
   const u=new URL(url);
   if(u.origin!=="https://gate.chip-in.asia"||!opener.test(u.pathname)||u.search||u.hash||u.username||u.password)
    throw Error("Halaman penyedia bayaran belum disahkan.");
   return u.href;
  }
  function salePanel(panel,notice,data,selection,pack){
   panel.replaceChildren(notice);
   if(data.test) panel.dataset.testCheckout="true";
   if(data.status==="paid"&&data.test){
    notice.textContent="Bayaran ujian disahkan. Tiada caj atau fail sebenar dikeluarkan.";return;
   }
   if(data.status==="paid"){
    notice.textContent="Bayaran RM5 disahkan. Set ini boleh dimuat turun semula bila-bila masa.";
    control(panel,"Muat Turun",async()=>{
     if(!validOrder.test(data.order_id)||!pack)throw Error("Pesanan tidak sah.");
     const d=await response(await body(chip+"/"+data.order_id+"/download",{}));
     const url=new URL(d.url);
     if(url.origin!=="https://soxakntcanbycjoygrcx.supabase.co"||
        url.pathname!=="/storage/v1/object/sign/cikgulaju-materials/rph-partner-word/"+pack[1]||
        d.word_count!==pack[0]||!url.searchParams.get("token")||!url.searchParams.get("download"))
       throw Error("Pautan muat turun tidak sah.");
     const a=document.createElement("a");a.href=url.href;a.rel="noreferrer";a.referrerPolicy="no-referrer";
     document.body.appendChild(a);a.click();a.remove();
    },notice);
    return;
   }
   if(data.status==="creating"){
    notice.textContent="Pesanan sedang disediakan. Jangan buat bayaran kedua.";
   }else if(data.status==="pending"){
    notice.textContent=data.test?"Ujian pembayaran belum disahkan.":"Pesanan RM5 belum disahkan.";
    if(selection) control(panel,data.test?"Sambung Checkout Ujian":"Sambung Bayaran",async()=>{
     const next=await response(await body(chip+"/order",selection));
     if(next.checkout_url)window.location.assign(hosted(next.checkout_url));
     else salePanel(panel,notice,next,selection,pack);
    },notice);
   }else if(selection&&["available","expired","refunded"].includes(data.status)){
    notice.textContent=data.test?"Mod ujian sahaja. Duit sebenar tidak ditolak.":"RM5 sekali bayar untuk set ini. Muat turun dibuka selepas bayaran disahkan.";
    const form=document.createElement("form"),label=document.createElement("label"),email=document.createElement("input"),pay=document.createElement("button");
    label.textContent="E-mel untuk halaman bayaran CHIP ";
    email.type="email";email.maxLength=254;email.required=true;email.autocomplete="email";label.append(email);
    pay.type="submit";pay.textContent=data.test?"Mulakan Ujian":"Bayar RM5";
    form.append(label,pay);panel.append(form);
    form.addEventListener("submit",async e=>{
     e.preventDefault();
     pay.disabled=true;
     try{
      const next=await response(await body(chip+"/order",{...selection,email:email.value.trim()}));
      if(next.checkout_url)window.location.assign(hosted(next.checkout_url));
      else salePanel(panel,notice,next,selection,pack);
     }catch(err){notice.textContent=err.message;}
     finally{pay.disabled=false;}
    });
   }else{
    notice.textContent="Bayaran belum tersedia.";return;
   }
   if(validOrder.test(data.order_id)&&["pending","creating"].includes(data.status)){
    control(panel,"Semak Status Bayaran",async()=>{
     const next=await response(await body(chip+"/"+data.order_id+"/refresh",{}));
     salePanel(panel,notice,next,selection,pack);
    },notice);
   }
  }
  async function enableChip(card,selection,pack){
   const d=await response(await fetch(chip+"?"+new URLSearchParams(selection),opts));
   if(!card.isConnected||!["available","creating","pending","paid","expired","refunded"].includes(d.status))return;
   const panel=document.createElement("section"),notice=document.createElement("p");
   notice.setAttribute("role","status");card.append(panel);
   if(!d.test&&staticNotice&&staticNotice.textContent.includes("Belum dibuka untuk jualan"))
     staticNotice.textContent="RM5 satu set untuk pembelian berasingan. Tiada caj tambahan untuk Rakan Pembangun.";
   if(menuStatus)menuStatus.textContent=d.test?"Pratonton bayaran automatik.":"Set RPH dipilih.";
   salePanel(panel,notice,d,selection,pack);
  }
  const returning=new URLSearchParams(window.location.search).get("zip_order");
  if(validOrder.test(returning)){
   const panel=document.createElement("section"),notice=document.createElement("p");
   notice.setAttribute("role","status");notice.textContent="Sedang semak bayaran…";panel.append(notice);
   zipCatalogue.before(panel);
   (async()=>{
    try{
     for(let n=0;n<4;n++){
      const d=await response(await body(chip+"/"+returning+"/refresh",{}));
      const pack=packs.get(d.set_key);
      const [curriculum,year,subject]=(d.set_key||"").split("/");
      if(!pack)throw Error("Set ZIP tidak dapat disahkan.");
      salePanel(panel,notice,d,{curriculum,year,subject},pack);
      if(d.status!=="pending")return;
      await new Promise(release=>setTimeout(release,2500));
     }
    }catch(err){notice.textContent=err.message;}
   })();
  }

  async function enableCatalogueCard(card) {
   if(seen.has(card))return;
   seen.add(card);
   const [curriculum,year,subject]=card.dataset.partnerPack.split("/");
   const selection={curriculum,year,subject}, identity=key(selection), pack=packs.get(identity);
   if(!pack || card.dataset.partnerPack!==identity)return;
   try{
    const r=await fetch(api+"?"+new URLSearchParams(selection),opts);
    if(!card.isConnected)return;
    if(r.status===403){await enableChip(card,selection,pack);return;}
    if(!r.ok)return;
    const d=await r.json();
    if(d.available!==true||d.word_count!==pack[0]||!card.isConnected)return;
    const info=document.createElement("p");
    info.setAttribute("role","status");
    info.textContent="Tersedia untuk Rakan Pembangun. Tiada caj tambahan.";
    const btn=document.createElement("button");
    btn.type="button";btn.textContent="Muat Turun";btn.setAttribute("data-zip-download","");
    btn.addEventListener("click",async ()=>{
     if(catalogueBusy||!card.isConnected)return;
     catalogueBusy=true;btn.disabled=true;
     try{
      const response=await fetch(api,{...opts,method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(selection)});
      const received=await response.json();
      if(!card.isConnected)return;
      if(!response.ok)throw Error(received.error||"ZIP belum tersedia.");
      const url=new URL(received.url);
      if(url.origin!=="https://soxakntcanbycjoygrcx.supabase.co"||
          url.pathname!=="/storage/v1/object/sign/cikgulaju-materials/rph-partner-word/"+pack[1]||
          received.word_count!==pack[0]||!url.searchParams.get("token")||!url.searchParams.get("download"))
       throw Error("Pautan muat turun tidak sah.");
      const a=document.createElement("a");a.href=url.href;a.rel="noreferrer";a.referrerPolicy="no-referrer";
      document.body.appendChild(a);a.click();a.remove();info.textContent="Muat turun disediakan.";
     }catch(error){if(card.isConnected)info.textContent=error.message||"ZIP belum tersedia.";}
     finally{catalogueBusy=false;btn.disabled=false;}
    });
    const summary=card.querySelector("[data-pack-summary]");
    if(summary)summary.textContent=d.word_count+" RPH Word dalam satu ZIP";
    card.append(btn,info);
   }catch(_error){/* The catalogue remains a preview if entitlement cannot be verified. */}
  }
  function enableCatalogue() {
   for(const card of zipCatalogue.querySelectorAll("[data-partner-pack]"))void enableCatalogueCard(card);
  }
  new MutationObserver(enableCatalogue).observe(zipCatalogue,{childList:true});
  enableCatalogue();
 }
})();
