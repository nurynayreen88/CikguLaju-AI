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

 const admin=document.getElementById("view-admin");
 const adminTitle=document.getElementById("web-admin-heading");
 if(admin&&adminTitle){
  let checked=false;
  async function zipSaleAdmin(){
   if(admin.hidden||checked)return;
   checked=true;
   try{
    const auth=await fetch("/api/web/rph/zip-sale/admin/link",opts);
    if(!auth.ok||(await auth.json()).available!==true)return;
    const notice=document.createElement("p"),a=document.createElement("a");
    a.href="/api/web/rph/zip-sale/admin";a.textContent="Semak Resit Set ZIP RPH (RM5)";
    notice.append(a);adminTitle.after(notice);
   }catch(_error){checked=false;}
  }
  new MutationObserver(zipSaleAdmin).observe(admin,{attributes:true,attributeFilter:["hidden"]});
  void zipSaleAdmin();
 }
 const zipCatalogue = document.getElementById("zip-catalog-result");
 if (zipCatalogue) {
  const seen = new WeakSet();
  let catalogueBusy = false;
  const saleApi="/api/web/rph/zip-sale";
  const orderPattern=/^[a-f0-9]{8}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{12}$/;
  const codePattern=/^RZ[0-9A-F]{12}$/;
  const staticNotice=zipCatalogue.parentElement.querySelector("p.notice:not(#zip-catalog-status)");
  const catalogStatus=document.getElementById("zip-catalog-status");
  const report=(area,t)=>{area.textContent=t;};
  const post=(route,value)=>fetch(route,{...opts,method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(value)});
  async function json(r){
   if(!r.ok) throw Error("Permintaan belum berjaya. Sila muat semula status.");
   return r.json();
  }
  async function setupSale(card,selection,pack) {
   let data;
   try{data=await json(await fetch(saleApi+"?"+new URLSearchParams(selection),opts));}
   catch(_error){return;}
   if(!card.isConnected)return;
   if(data.status==="closed"){
    if(catalogStatus)catalogStatus.textContent="Pembelian untuk set ini belum tersedia.";
    if(staticNotice)staticNotice.textContent="Jangan bayar sebelum kod pesanan dan QR dipaparkan.";
    return;
   }
   if(!["available","rejected","awaiting_receipt","pending","approved"].includes(data.status))return;
   const panel=document.createElement("div"), notice=document.createElement("p");
   notice.setAttribute("role","status");
   panel.append(notice); card.append(panel);
   if(staticNotice)
     staticNotice.textContent="RM5 satu set untuk pembelian berasingan. Tiada caj tambahan untuk Rakan Pembangun.";
   if(catalogStatus)catalogStatus.textContent="Set RPH dipilih.";
   const summary=card.querySelector("[data-pack-summary]");
   if(summary)summary.textContent=pack[0]+" RPH Word dalam satu ZIP • RM5";
   const mk=(label,fn)=>{
    const btn=document.createElement("button");
    btn.type="button";btn.textContent=label;
    btn.addEventListener("click",async ()=> {
     btn.disabled=true;
     try{await fn();}catch(error){if(card.isConnected)report(notice,error.message||"Sila cuba lagi.");}
     finally{btn.disabled=false;}
    });
    panel.append(btn); return btn;
   };
   const refresh=async()=>show(await json(await fetch(saleApi+"?"+new URLSearchParams(selection),opts)));
   function show(out){
    if(!card.isConnected)return;
    panel.replaceChildren(notice);
    if(out.status==="available"||out.status==="rejected"){
     report(notice,out.status==="rejected"?"Resit ditolak. Semak butiran sebelum buat pesanan baharu.":"RM5 sekali bayar untuk set ini.");
     mk("Buat Pesanan",async()=>show(await json(await post(saleApi+"/order",selection))));
     return;
    }
    if(!orderPattern.test(out.order_id)||out.amount_sen!==500||!codePattern.test(out.code)){
     report(notice,"Status belum tersedia.");return;
    }
    const route=saleApi+"/"+out.order_id;
    if(out.status==="pending"){
     report(notice,"Resit diterima. Menunggu pengesahan admin.");
     mk("Muat Semula Status Bayaran",refresh);
     return;
    }
    if(out.status==="approved"){
     report(notice,"Bayaran disahkan. Set ini boleh dimuat turun semula bila-bila masa.");
     mk("Muat Turun",async()=>{
      const d=await json(await post(route+"/download",{}));
      const url=new URL(d.url);
      if(url.origin!=="https://soxakntcanbycjoygrcx.supabase.co"||
         url.pathname!=="/storage/v1/object/sign/cikgulaju-materials/rph-partner-word/"+pack[1]||
         d.word_count!==pack[0]||!url.searchParams.get("token")||!url.searchParams.get("download"))
        throw Error("Pautan muat turun tidak sah.");
      const a=document.createElement("a");a.href=url.href;a.rel="noreferrer";a.referrerPolicy="no-referrer";
      document.body.appendChild(a);a.click();a.remove();
     });
     return;
    }
    if(out.status!=="awaiting_receipt")return;
    report(notice,out.accept_receipt_only?"Jualan dijeda. Jika bayaran sudah dibuat, muat naik resit.":"Masukkan kod ini dalam ruangan Reference bank. Isi amaun RM5 sebelum bayar.");
    const code=document.createElement("strong");code.textContent=out.code;panel.append(code);
    mk("Salin Kod Pesanan",async()=>{await navigator.clipboard.writeText(out.code);report(notice,"Kod disalin. Tampal dalam ruangan Reference bank.");});
    if(!out.accept_receipt_only){
     const qr=document.createElement("img");
     qr.alt="Kod QR DuitNow untuk bayaran RM5";
     qr.width=230;qr.height=230;
     qr.addEventListener("error",()=>{qr.hidden=true;report(notice,"QR tidak tersedia. Jangan buat bayaran dahulu.");});
     qr.src=route+"/qr";panel.append(qr);
    }
    const form=document.createElement("form"),label=document.createElement("label"),f=document.createElement("input"),send=document.createElement("button");
    label.textContent="Resit bayaran (PNG, JPG, WebP atau PDF, sehingga 4 MB) ";
    f.type="file";f.name="receipt";f.accept="image/png,image/jpeg,image/webp,application/pdf";f.required=true;
    label.append(f);form.append(label);send.type="submit";send.textContent="Hantar Resit";form.append(send);panel.append(form);
    form.addEventListener("submit",async e=>{
     e.preventDefault(); if(!f.files.length||f.files[0].size>4*1024*1024){report(notice,"Pilih satu resit sehingga 4 MB.");return;}
     send.disabled=true;
     try{show(await json(await fetch(route+"/receipt",{...opts,method:"POST",body:new FormData(form)})));}
     catch(error){if(card.isConnected)report(notice,error.message);}
     finally{send.disabled=false;}
    });
   }
   show(data);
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
    if(r.status===403){await setupSale(card,selection,pack);return;}
    if(!r.ok)return;
    const d=await r.json();
    if(d.available!==true||d.word_count!==pack[0]||!card.isConnected)return;
    if(catalogStatus)catalogStatus.textContent="Set RPH dipilih.";
    if(staticNotice)staticNotice.textContent="Set ZIP ini termasuk dalam akses Rakan Pembangun.";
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
