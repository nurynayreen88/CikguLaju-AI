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
  async function enableCatalogueCard(card) {
   if(seen.has(card))return;
   seen.add(card);
   const [curriculum,year,subject]=card.dataset.partnerPack.split("/");
   const selection={curriculum,year,subject}, identity=key(selection), pack=packs.get(identity);
   if(!pack || card.dataset.partnerPack!==identity)return;
   try{
    const r=await fetch(api+"?"+new URLSearchParams(selection),opts);
    if(!r.ok||!card.isConnected)return;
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
