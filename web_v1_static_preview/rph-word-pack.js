/* Build a subject-wide ZIP from the same authenticated, approved Word endpoints.
 * DOCX files are already compressed; store each one unchanged in the ZIP. */
(()=>{
 "use strict";
 const MAX_FILES=500, MAX_BYTES=128*1024*1024;
 const crcTable=Uint32Array.from({length:256},(_,index)=>{
  let x=index;
  for(let bit=0;bit<8;bit++)x=x&1?0xedb88320^(x>>>1):x>>>1;
  return x>>>0;
 });
 function storedZip(entries){
  const encoder=new TextEncoder(),files=[],directory=[];
  let offset=0,dirLength=0;
  for(const {name,bytes} of entries){
   const label=encoder.encode(name);
   let crc=0xffffffff;
   for(const n of bytes)crc=crcTable[(crc^n)&255]^(crc>>>8);
   crc=(crc^0xffffffff)>>>0;
   const head=new DataView(new ArrayBuffer(30));
   const index=new DataView(new ArrayBuffer(46));
   head.setUint32(0,0x04034b50,true);index.setUint32(0,0x02014b50,true);
   index.setUint16(4,20,true);
   for(const [view,start] of [[head,4],[index,6]]){
    view.setUint16(start,20,true);
    view.setUint16(start+8,33,true); // DOS date 1980-01-01; no teacher metadata.
    view.setUint32(start+10,crc,true);
    view.setUint32(start+14,bytes.length,true);view.setUint32(start+18,bytes.length,true);
    view.setUint16(start+22,label.length,true);
   }
   index.setUint32(42,offset,true);
   files.push(head.buffer,label,bytes);directory.push(index.buffer,label);
   offset+=30+label.length+bytes.length;dirLength+=46+label.length;
  }
  const end=new DataView(new ArrayBuffer(22));
  end.setUint32(0,0x06054b50,true);
  end.setUint16(8,entries.length,true);end.setUint16(10,entries.length,true);
  end.setUint32(12,dirLength,true);end.setUint32(16,offset,true);
  return new Blob([...files,...directory,end.buffer],{type:"application/zip"});
 }
 function kpPlan(ctx){
  const grouped=["MATH_KP2027","BM_SK_KP2027","PJ_KP2027"].includes(ctx.subject);
  return [...ctx.entries].sort((a,b)=>a.no-b.no).map(({no})=>({
   url:ctx.route+"/download",
   options:{method:"POST",headers:{"Content-Type":"application/json"},
    body:JSON.stringify({format:"word",lesson:no,...(grouped?{group:ctx.group}:{}),
                         ...(ctx.thematic?{bank:"bm-theme-v1"}:{})})},
   label:"PdP "+String(no).padStart(3,"0"), id:String(no).padStart(3,"0")
  }));
 }
 async function schoolPlan(ctx,read){
  const code=ctx.subject,result=[],seen=new Set();
  const options=async(kind,extra={})=>(await read(kind,{year:ctx.year,subject:code,...extra}))
   .filter(item=>item&&item.value!=null&&item.value!==""&&typeof item.label==="string");
  function append(items,sourceUnit,sourceComponent){
   for(const item of items){
    if(item.disabled===true)continue;
    const lessonId=String(item.value);
    const params=new URLSearchParams({year:ctx.year,subject:code,unit:String(item.origin_unit||sourceUnit),lesson:lessonId});
    if(code==="PJPK")params.set("component",sourceComponent);
    const key=params.toString();
    if(seen.has(key))continue;
    seen.add(key);
    result.push({url:"/api/web/rph/word?"+key,options:{},label:item.label,id:lessonId});
    if(result.length>MAX_FILES)throw Error("Katalog terlalu besar untuk satu ZIP di peranti ini.");
   }
  }
  if(code==="BM"){
   for(const theme of await options("bm-themes"))
    for(const unit of await options("bm-units",{theme:theme.value})){
     const lists=[];
     for(const topic of await options("bm-topics",{theme:theme.value,unit:unit.value})){
      lists.push({topic:String(topic.value),items:await options("bm-pdp",{theme:theme.value,unit:unit.value,topic:topic.value})});
     }
     append(ctx.orderBm(lists),unit.value,"");
    }
  }else{
   const components=code==="PJPK"||code==="PENGURUSAN_KEHIDUPAN_PPKI"?await options("components"):[{value:""}];
   for(const part of components){
    const extra=part.value?{component:part.value}:{};
    for(const unit of await options("units",extra))
     append(await options("pdp",{unit:unit.value,...(code==="PJPK"?extra:{})}),unit.value,part.value);
   }
  }
  return result;
 }
 if(typeof module!=="undefined"&&module.exports){module.exports={storedZip,kpPlan,schoolPlan};return;}
 const panel=document.getElementById("rph-word-pack");
 if(!panel)return;
 const button=document.getElementById("rph-word-pack-download");
 const status=document.getElementById("rph-word-pack-status");
 const baseFetch={credentials:"same-origin",cache:"no-store",redirect:"error"};
 const accessURL="/api/web/rph/word-pack/access";
 let access=null,checking=false,busy=false,revision=0;
 const selection=()=>[curriculum.value,year.value,subject.value,kp2027PilotEpoch].join("/");
 const safe=value=>String(value).replace(/[^A-Za-z0-9_-]/g,"_").slice(0,85);
 const ready=()=>Boolean(year.value&&subject.value&&(curriculum.value==="kp2027"?
  kp2027PilotRoutes[subject.value]&&kp2027CurrentEntries().length:canSelectRph()));
 async function checkAccess(){
  const r=await fetch(accessURL,baseFetch);
  return r.ok&&(await r.json()).available===true;
 }
 function update(){
  const selected=ready();
  panel.hidden=!selected||access!==true;
  button.disabled=busy||!selected;
  if(selected&&access===null&&!checking){
   checking=true;
   checkAccess().then(ok=>{access=ok;},()=>{access=false;}).finally(()=>{checking=false;update();});
  }
 }
 for(const el of [curriculum,year,subject,kp2027PilotGroup]){
  el.addEventListener("change",()=>{revision++;status.textContent="";update();});
 }
 const observer=new MutationObserver(update);
 for(const el of [unit,lesson])observer.observe(el,{childList:true});
 button.addEventListener("click",async()=>{
  if(button.disabled||access!==true)return;
  busy=true;update();
  const selected=selection(),epoch=revision;
  const ctx={year:year.value,subject:subject.value,group:kp2027PilotGroup.value,
   route:kp2027PilotRoutes[subject.value],thematic:kp2027BmThematic(),
   entries:kp2027CurrentEntries(),orderBm:bmUnitPdpItems};
  const ensureSelection=()=>{if(selection()!==selected||revision!==epoch)throw Error("Pilihan subjek berubah.");};
  const controller=new AbortController();
  const request={...baseFetch,signal:controller.signal};
  const timeout=setTimeout(()=>controller.abort(),12*60*1000);
  try{
   status.textContent="Menyemak akses dan senarai semua RPH Word…";
   if(!await checkAccess()){access=false;throw Error("ZIP Word khas untuk Rakan Pembangun.");}
   ensureSelection();
   const plans=curriculum.value==="kp2027"?kpPlan(ctx):await schoolPlan(ctx,async(kind,extra)=>{
    ensureSelection();
    const r=await fetch("/api/options?"+new URLSearchParams({kind,...extra}),request);
    if(!r.ok)throw Error("Senarai RPH belum dapat disemak.");
    const items=await r.json();
    if(!Array.isArray(items))throw Error("Senarai RPH tidak sah.");
    return items;
   });
   ensureSelection();
   if(!plans.length||plans.length>MAX_FILES)throw Error("Tiada senarai lengkap untuk ZIP Word pilihan ini.");
   let next=0,done=0,total=0;const entries=[];
   async function worker(){
    while(next<plans.length){
     const i=next++,plan=plans[i];ensureSelection();
     const r=await fetch(plan.url,{...request,...plan.options,headers:{...plan.options.headers,
      "X-CikguLaju-RPH-Pack":"word"}});
     if(!r.ok)throw Error(plan.label+" tidak dapat dimuat turun (HTTP "+r.status+").");
     if(!(r.headers.get("Content-Type")||"").includes("wordprocessingml"))
      throw Error(plan.label+" bukan fail Word.");
     const bytes=new Uint8Array(await r.arrayBuffer());
     if(bytes.length<1000||bytes[0]!==0x50||bytes[1]!==0x4b)throw Error(plan.label+" tidak sah.");
     total+=bytes.length;
     if(total>MAX_BYTES)throw Error("Pakej terlalu besar untuk dimuat turun dalam pelayar ini.");
     entries[i]={name:String(i+1).padStart(3,"0")+"_T"+ctx.year+"_"+safe(ctx.subject)+"_"+safe(plan.id)+".docx",bytes};
     ensureSelection();
     status.textContent="Menyediakan RPH Word: "+(++done)+" / "+plans.length;
    }
   }
   await Promise.all([worker(),worker()]);
   ensureSelection();
   const url=URL.createObjectURL(storedZip(entries)),link=document.createElement("a");
   link.href=url;link.download="RPH_WORD_TAHUN_"+ctx.year+"_"+safe(ctx.subject)+".zip";
   document.body.append(link);link.click();link.remove();
   setTimeout(()=>URL.revokeObjectURL(url),60000);
   status.textContent=entries.length+" RPH Word disediakan dalam satu ZIP.";
  }catch(error){
   if(selection()===selected&&revision===epoch)
    status.textContent=(error.name==="AbortError"?"Masa penyediaan tamat.":error.message)+" Tiada ZIP separa dimuat turun.";
  }finally{
   controller.abort();clearTimeout(timeout);busy=false;update();
  }
 });
 update();
})();
