async function saveMath2DriveResponse(response,identity,saveBlob){
 if((response.headers.get("content-type")||"").split(";",1)[0].trim().toLowerCase()!=="application/zip")return false;
 const name="CikguLaju_RPH_Matematik_SK_Tahun_2_KSSR_Word.zip";
 if(!response.ok||response.redirected||identity!=="kssr/2/MATH"||
    response.headers.get("X-CikguLaju-Drive-Edition")!=="math2-tahun-unit-v3"||
    response.headers.get("Content-Length")!=="4114397"||
    response.headers.get("Content-Disposition")!=='attachment; filename="'+name+'"')
  throw Error("ZIP belum tersedia.");
 const finalURL=new URL(response.url);
 if(finalURL.origin!==location.origin||finalURL.pathname!=="/api/web/rph/partner-word-zip"||
    finalURL.search||finalURL.hash||finalURL.username||finalURL.password)
  throw Error("Pautan muat turun tidak sah.");
 const blob=await response.blob();
 if(blob.size!==4114397)throw Error("ZIP belum tersedia.");
 saveBlob(blob,name);
 return true;
}
function saveLocalBlob(blob,name){
 const href=URL.createObjectURL(blob);
 try{
  const a=document.createElement("a");a.href=href;a.download=name;a.rel="noreferrer";
  document.body.appendChild(a);
  try{a.click();}finally{a.remove();}
 }finally{setTimeout(()=>URL.revokeObjectURL(href),60000);}
}
function brightDriveURL(url,data,identity){
 return identity==="kp2027/1/ENGLISH_SK_KP2027_V2" && data.layout==="drive-v4" && data.word_count===150
  && data.sha256==="40c9dfc981b93ef603355a9c1db33b03af38ae6081e4172baf7a68c4eb7379b6"
  && url.origin===location.origin && url.pathname==="/api/web/rph/bright-minds-drive.zip"
  && !url.hash && !url.username && !url.password && Array.from(url.searchParams.keys()).join(",")==="token"
  && /^\d{10}\.[a-f0-9]{64}$/.test(url.searchParams.get("token")||"");
}
(() => {
 "use strict";
 const key=s=>[s.curriculum,s.year,s.subject].join("/");
 const zipObject=(pack,r)=>r.layout==="tahun-unit"?pack[1].replace(/\.zip$/,"-ikut-unit-v3.zip"):pack[1];
 const api="/api/web/rph/partner-word-zip", opts={credentials:"same-origin",cache:"no-store",redirect:"error"};
 const packs=new Map([
  ["kssr/5/ENGLISH_SK_T5",[151,"kssr-english-sk-tahun-5-word-ikut-topik-v1.zip"]],
  ["kssr/2/MORAL_SK_T2",[96,"kssr-pendidikan-moral-sk-tahun-2-rph-dan-bahan-v1.zip"]],
  ["kssr/2/PK_PPKI_T2_T4",[222,"kssrpk-pengurusan-kehidupan-ppki-tahun-2-hingga-4-ikut-unit-v1.zip"]],
  ["kssr/5/PK_PPKI_T5_T6",[153,"kssrpk-pengurusan-kehidupan-ppki-tahun-5-hingga-6-ikut-unit-v1.zip"]],
  ["kssr/2/MUZIK_SK_ALL",[175,"kssr-pendidikan-muzik-sk-tahun-2-hingga-6-ikut-unit-v1.zip"]],
  ["kssr/2/PK_PPKI_ALL",[375,"kssrpk-pengurusan-kehidupan-ppki-tahun-2-hingga-6-ikut-unit-v1.zip"]],
  ["kssr/3/PI_PPKI_JAWI_ALL",[74,"kssrpk-pendidikan-islam-jawi-ppki-tahun-3-hingga-4-ikut-unit-v1.zip"]],
  ["kssr/4/MATH_PPKI",[154,"kssrpk-matematik-ppki-tahun-4-ikut-unit-v1.zip"]],
  ["kssr/4/RBT_ALL",[96,"kssr-rbt-sk-tahun-4-hingga-6-ikut-unit-v2.zip"]],
  ["kssr/2/PSV_ALL",[210,"kssr-pendidikan-seni-visual-sk-tahun-2-hingga-6-ikut-unit-v2.zip"]],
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
 const packContents = (selection,count) => count + " RPH Word" +
  (key(selection) === "kssr/2/MORAL_SK_T2" ? " + 96 bahan PDF + 14 panduan guru" : "") + " dalam satu ZIP";
 // The standalone catalogue reuses the same server-side partner gate and
 // file-id whitelist. These are archive preparation actions, not purchases.

 // Expand within the current receipt card, with no navigation or download.
 const receiptBasePattern=/^\/api\/web\/rph\/zip-sale\/admin\/[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}\/receipt$/;
 function mountZipReceiptPreview(details){
  const route=details.dataset.rphReceipt;
  const body=details.querySelector("[data-rph-receipt-content]");
  if(!body||!receiptBasePattern.test(route))return;
  const make=(tag,txt)=>{const n=document.createElement(tag);if(txt)n.textContent=txt;return n;};
  const status=make("p");status.setAttribute("role","status");
  const nav=make("div"),prev=make("button","Halaman Sebelum"),next=make("button","Halaman Seterusnya"),pageLabel=make("span");
  prev.type=next.type="button"; nav.className="profile-actions";
  nav.append(prev,pageLabel,next);nav.hidden=true;
  const img=make("img");img.hidden=true;img.style.maxWidth="100%";img.style.height="auto";
  img.referrerPolicy="no-referrer";body.append(status,nav,img);
  let revision=0,page=1,pages=0;
  function display(){
   status.textContent="Memuatkan resit…";
   img.hidden=true;img.alt="Resit bayaran, halaman "+page;
   nav.hidden=pages<2;prev.disabled=page===1;next.disabled=page===pages;
   pageLabel.textContent="Halaman "+page+" / "+pages;
   img.src=route+"/image?page="+page;
  }
  img.addEventListener("load",()=>{if(details.open){img.hidden=false;status.textContent="";}});
  img.addEventListener("error",()=>{if(details.open){img.hidden=true;status.textContent="Resit belum dapat dipaparkan. Tutup dan buka semula resit."; }});
  prev.addEventListener("click",()=>{if(page>1){page--;display();}});
  next.addEventListener("click",()=>{if(page<pages){page++;display();}});
  details.addEventListener("toggle",async()=>{
   const current=++revision;
   if(!details.open){
    nav.hidden=img.hidden=true;img.removeAttribute("src");status.textContent="";
    return;
   }
   status.textContent="Memuatkan resit…";
   try{
    const r=await fetch(route+"/preview",{...opts,headers:{Accept:"application/json"}});
    if(!r.ok)throw Error("preview");
    const meta=await r.json();
    if(!details.open||current!==revision)return;
    if(!Number.isInteger(meta.pages)||meta.pages<1||meta.pages>100)throw Error("pages");
    pages=meta.pages;page=1;display();
   }catch(_error){
    if(details.open&&current===revision)status.textContent="Resit belum dapat dipaparkan. Tutup dan buka semula resit.";
   }
  });
 }
 document.querySelectorAll("details[data-rph-receipt]").forEach(mountZipReceiptPreview);

 const admin=document.getElementById("view-admin");
 const adminPayments=document.getElementById("admin-all-payments");
 const tabList=adminPayments?.querySelector('.admin-payment-tabs');
 const heading=document.getElementById("admin-all-payments-heading");
 const sharedRefresh=document.getElementById("admin-payment-refresh");
 if(admin&&adminPayments&&tabList&&heading&&sharedRefresh){
  const salePath="/api/web/rph/zip-sale/admin";
  const uuid=/^[a-f0-9]{8}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{12}$/;
  const el=(tag,label)=>{const n=document.createElement(tag);if(label)n.textContent=label;return n;};
  let checked=false;
  async function zipSaleAdmin(){
   if(admin.hidden||checked)return;
   checked=true;
   try{
    const auth=await fetch(salePath+"/link",opts);
    if(!auth.ok||(await auth.json()).available!==true)return;
   }catch(_error){checked=false;return;}
   heading.textContent="Bayaran";
   const tab=el("button","Set ZIP RPH");tab.id="admin-pay-tab-sets";tab.type="button";tab.tabIndex=-1;
   tab.setAttribute("role","tab");tab.setAttribute("aria-controls","admin-pay-pane-sets");tab.setAttribute("aria-selected","false");
   const pane=el("div");pane.id="admin-pay-pane-sets";pane.className="admin-pay-pane";pane.hidden=true;
   pane.setAttribute("role","tabpanel");pane.setAttribute("aria-labelledby",tab.id);
   const section=el("section");section.className="teacher-timetable-section";
   const hdr=el("h4","Set ZIP RPH (RM5)"), status=el("p"), entries=el("div");
   status.setAttribute("role","status");status.setAttribute("aria-live","polite");
   const description=el("p","Buka resit dan semak bayaran RM5 dengan rekod bank. Jika sepadan, tekan Sahkan Bayaran.");
   const preview=el("a","Pratonton Pembeli RM5");preview.href=salePath+"/preview";
   const label=el("label","Status bayaran Set ZIP RPH "), filter=el("select");
   filter.id="admin-rph-sale-filter";
   for(const [value,display] of [["pending","Menunggu"],["approved","Disahkan"],["rejected","Ditolak"]]){
    const option=el("option",display);option.value=value;filter.append(option);
   }
   label.append(filter);
   const paging=el("div");paging.className="profile-actions";
   const previous=el("button","Halaman Sebelum"),next=el("button","Halaman Seterusnya");
   previous.type=next.type="button";previous.hidden=next.hidden=true;paging.append(previous,next);
   section.append(hdr,description,preview,label,status,entries,paging);pane.append(section);
   adminPayments.append(pane);tabList.append(tab);
   let page=0,revision=0,reviewing=false,notice="";
   function render(row){
    if(!uuid.test(row.id)||!/^RZ[0-9A-F]{12}$/.test(row.order_code)||!packs.has(row.set_key))return;
    const card=el("article");card.className="teacher-timetable-section";
    const code=el("h5",row.order_code),part=el("p",row.set_key.replaceAll("/"," · ").replaceAll("_"," "));
    const details=el("details"),summary=el("summary","Buka Resit"),receipt=el("div");
    details.dataset.rphReceipt=salePath+"/"+row.id+"/receipt";
    receipt.setAttribute("data-rph-receipt-content","");
    details.append(summary,receipt);
    card.append(code,part,details);
    mountZipReceiptPreview(details);
    if(filter.value==="pending"){
     const f=el("form"),actions=el("div");actions.className="profile-actions";
     const receiptProof=el("input");receiptProof.type="hidden";receiptProof.name="proof";receiptProof.value=row.receipt_sha||"";
     const yes=el("button","Sahkan Bayaran"),no=el("button","Tolak Resit");
     yes.name=no.name="decision";yes.value="approve_by_order_reference";no.value="reject";no.formNoValidate=true;
     actions.append(yes,no);
     f.append(receiptProof,actions);
     f.addEventListener("submit",async event=>{
      event.preventDefault();if(reviewing)return;
      const decision=event.submitter?.value;if(!["approve_by_order_reference","reject"].includes(decision))return;
      if(decision==="reject"&&!window.confirm("Tolak resit ini? Pembeli perlu hantar resit baharu."))return;
      const body=new URLSearchParams(new FormData(f));body.set("decision",decision);
      reviewing=true;yes.disabled=no.disabled=true;
      try{
       const r=await fetch(salePath+"/"+row.id+"/review",{...opts,method:"POST",headers:{Accept:"application/json"},body});
       if(!r.ok){status.textContent=r.status===400?"Muat semula senarai bayaran dan semak resit sekali lagi.":"Semakan tidak berjaya. Muat semula bayaran sebelum cuba lagi.";return;}
       notice=decision==="approve_by_order_reference"?"Bayaran disahkan.":"Resit ditolak.";
       await load();
       window.cikgulajuAdminNotificationsRefresh?.();
      }catch(_error){status.textContent="Semakan tidak berjaya. Muat semula bayaran sebelum cuba lagi.";}
      finally{reviewing=false;yes.disabled=no.disabled=false;}
     });
     details.append(f);
    }
    entries.append(card);
   }
   async function load(){
    if(admin.hidden||pane.hidden)return;
    const ticket=++revision;
    status.textContent="Memuatkan resit Set ZIP RPH…";entries.replaceChildren();previous.hidden=next.hidden=true;
    try{
     const r=await fetch(salePath+"/queue?"+new URLSearchParams({status:filter.value,page}),opts);
     if(!r.ok)throw Error("not available");
     const data=await r.json();
     if(ticket!==revision||pane.hidden)return;
     if(!Array.isArray(data.entries))throw Error("invalid queue");
     for(const row of data.entries)render(row);
     if(!entries.childElementCount&&page>0){page--;return load();}
     status.textContent=notice||(entries.childElementCount?"":"Tiada resit untuk status ini.");
     notice="";previous.hidden=page===0;next.hidden=data.more!==true;
    }catch(_error){if(ticket===revision)status.textContent="Senarai resit belum dapat dimuatkan. Tekan Muat Semula Bayaran.";}
   }
   tab.addEventListener("cikgulaju:paymenttab",()=>void load());
   sharedRefresh.addEventListener("click",()=>void load());
   filter.addEventListener("change",()=>{page=0;void load();});
   previous.addEventListener("click",()=>{if(page>0){page--;void load();}});
   next.addEventListener("click",()=>{page++;void load();});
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
   if(data.status==="bundle_only"&&selection.subject==="PK_PPKI_ALL"){
    if(catalogStatus)catalogStatus.textContent="Pilih pakej Tahun 2–4 atau Tahun 5–6 untuk pembelian baharu.";
    if(staticNotice)staticNotice.textContent="Pembeli pakej asal masih boleh akses RPH Tahun 2–6.";
    return;
   }
   if(data.status==="bundle_only"){
    if(catalogStatus)catalogStatus.textContent="Pembelian baharu RBT digabungkan untuk Tahun 4–6.";
    if(staticNotice)staticNotice.textContent="Pembelian set sebelum ini masih boleh diakses.";
    const open=document.createElement("button");open.type="button";open.textContent="Lihat Pakej RBT RM5";
    open.addEventListener("click",()=>{
     const years=document.getElementById("zip-year"),subjects=document.getElementById("zip-subject");
     if(!years||!subjects)return;
     subjects.value="Reka Bentuk dan Teknologi SK";subjects.dispatchEvent(new Event("change"));
     years.value="gabungan";years.dispatchEvent(new Event("change"));
    });
    card.append(open);return;
   }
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
   if(summary)summary.textContent=packContents(selection,pack[0])+" • RM5";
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
      const d=await json(await post(route+"/download",{layout:"tahun-unit"}));
      const url=new URL(d.url);
      if(!brightDriveURL(url,d,key(selection)) && (url.origin!=="https://soxakntcanbycjoygrcx.supabase.co"||
         url.pathname!=="/storage/v1/object/sign/cikgulaju-materials/rph-partner-word/"+zipObject(pack,d)||
         d.word_count!==pack[0]||!url.searchParams.get("token")||!url.searchParams.get("download")))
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
    label.textContent="Resit bayaran wajib (PNG, JPG, WebP atau PDF, sehingga 4 MB) ";
    f.type="file";f.name="receipt";f.accept="image/png,image/jpeg,image/webp,application/pdf";f.required=true;
    label.append(f);form.append(label);send.type="submit";send.textContent="Hantar Resit";form.append(send);panel.append(form);
    let sendingReceipt=false;
    const canSendReceipt=()=>f.files.length===1&&f.files[0].size>0&&f.files[0].size<=4*1024*1024;
    const refreshReceiptButton=()=>{send.disabled=sendingReceipt||!canSendReceipt();};
    refreshReceiptButton();
    f.addEventListener("change",()=>{
     refreshReceiptButton();
     if(f.files.length&&!canSendReceipt())report(notice,"Pilih satu resit yang tidak kosong dan tidak melebihi 4 MB.");
    });
    form.addEventListener("submit",async e=>{
     e.preventDefault();if(sendingReceipt)return;
     if(!canSendReceipt()){report(notice,"Pilih satu resit sehingga 4 MB.");return;}
     sendingReceipt=true;refreshReceiptButton();
     try{show(await json(await fetch(route+"/receipt",{...opts,method:"POST",body:new FormData(form)})));}
     catch(error){if(card.isConnected)report(notice,error.message);}
     finally{sendingReceipt=false;refreshReceiptButton();}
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
    const expectsMath2Drive=identity==="kssr/2/MATH"&&d.delivery==="drive-math2-unit-v3";
    btn.type="button";btn.textContent="Muat Turun";btn.setAttribute("data-zip-download","");
    btn.addEventListener("click",async ()=>{
     if(catalogueBusy||!card.isConnected)return;
     catalogueBusy=true;btn.disabled=true;
     try{
      const response=await fetch(api,{...opts,method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({...selection,layout:"tahun-unit"})});
      if(!card.isConnected)return;
      if(await saveMath2DriveResponse(response,identity,(blob,name)=>{
       if(card.isConnected)saveLocalBlob(blob,name);
      })){
       if(card.isConnected)info.textContent="Muat turun disediakan.";
       return;
      }
      const received=await response.json();
      if(!card.isConnected)return;
      if(!response.ok)throw Error(received.error||"ZIP belum tersedia.");
      if(expectsMath2Drive)throw Error("ZIP belum tersedia.");
      const url=new URL(received.url);
      if(!brightDriveURL(url,received,identity) && (url.origin!=="https://soxakntcanbycjoygrcx.supabase.co"||
          url.pathname!=="/storage/v1/object/sign/cikgulaju-materials/rph-partner-word/"+zipObject(pack,received)||
          received.word_count!==pack[0]||!url.searchParams.get("token")||!url.searchParams.get("download")))
       throw Error("Pautan muat turun tidak sah.");
      const a=document.createElement("a");a.href=url.href;a.rel="noreferrer";a.referrerPolicy="no-referrer";
      document.body.appendChild(a);a.click();a.remove();info.textContent="Muat turun disediakan.";
     }catch(error){if(card.isConnected)info.textContent=error.message||"ZIP belum tersedia.";}
     finally{catalogueBusy=false;btn.disabled=false;}
    });
    const summary=card.querySelector("[data-pack-summary]");
    if(summary)summary.textContent=packContents(selection,d.word_count)+(d.teacher_guide===true?" Termasuk Teacher’s Guide.":"");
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

