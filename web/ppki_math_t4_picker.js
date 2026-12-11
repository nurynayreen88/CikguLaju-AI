(() => {
  "use strict";
  const api="/api/pendidikan-khas/kssr/tahun-4/matematik";
  const get=id=>document.getElementById(id), status=get("status"), field=get("field"), lesson=get("lesson");
  const buttons=Array.from(document.querySelectorAll("button[data-fmt]"));
  let rows=[],working=false;
  const msg=s=>{status.textContent=s};
  function refreshWeek(){
    const row=rows.find(r=>r.id===Number(lesson.value));
    get("week").textContent=row? "Standard Pembelajaran: "+row.sp+".":"";
    get("bbm").hidden=!row;
    if(row){get("bbm-pdf").href=api+"/bbm/"+row.id+".pdf";get("bbm-word").href=api+"/bbm/"+row.id+".docx";}
    for(const b of buttons)b.disabled=working||!row;
  }
  function refreshLessons(){
    lesson.replaceChildren(new Option("Pilih tajuk…",""));
    for(const row of rows.filter(r=>r.unit_name===field.value))
      lesson.append(new Option(row.title,String(row.id)));
    lesson.disabled=!field.value;refreshWeek();
  }
  field.addEventListener("change",refreshLessons);lesson.addEventListener("change",refreshWeek);
  async function main(){
    try{
      const r=await fetch(api+"/available",{credentials:"same-origin",cache:"no-store"});
      if(!r.ok){msg(r.status===401?"Sila log masuk di halaman utama CikguLaju.":"Bahan belum tersedia.");return;}
      const j=await r.json();
      if(j.stream!=="pendidikan-khas"||j.curriculum!=="kssr"||j.year!==4||j.subject!=="Matematik"||!Array.isArray(j.items))return msg("Katalog tidak tersedia.");
      rows=j.items.filter(x=>Number.isInteger(x.id)&&x.id>0&&x.id<=154&&typeof x.unit_name==="string"&&typeof x.title==="string"&&typeof x.sp==="string");
      if(rows.length!==154)return msg("Katalog belum lengkap.");
      field.replaceChildren(new Option("Pilih unit…",""),...Array.from(new Set(rows.map(x=>x.unit_name))).map(x=>new Option(x,x)));
      get("rpt").hidden=!j.rpt_pdf;get("pdf-rpt").href="/api/rpt/2027/all/matematik_ppki/4.pdf";
      get("word-rpt").hidden=!j.rpt_word;get("word-rpt").href="/api/rpt/2027/all/matematik_ppki/4.docx";get("bbm-word").hidden=!j.bbm_word;
      get("upsell").hidden=j.rpt_word;get("rph").hidden=false;
      refreshLessons();msg("");
    }catch{msg("Katalog belum dapat dibuka. Cuba semula sebentar lagi.");}
  }
  for(const b of buttons)b.addEventListener("click",async()=>{
    if(working||!lesson.value)return;
    const id=Number(lesson.value),format=b.dataset.fmt;
    if(!["pdf","docx"].includes(format))return;
    working=true;refreshWeek();msg("Menyediakan fail…");
    try{
      const r=await fetch(api+"/rph",{method:"POST",credentials:"same-origin",cache:"no-store",headers:{"Content-Type":"application/json"},body:JSON.stringify({lesson:id,format})});
      if(!r.ok){
        const body=await r.json().catch(()=>({}));msg(body.error||"Fail belum dapat dimuat turun.");return;
      }
      const url=URL.createObjectURL(await r.blob());
      const a=document.createElement("a");a.href=url;
      a.download="RPH-Matematik-PPKI-Tahun-4-"+String(id).padStart(3,"0")+"."+format;
      document.body.append(a);a.click();a.remove();
      setTimeout(()=>URL.revokeObjectURL(url),10000);
      msg("Fail disediakan.");
    }catch{msg("Muat turun terganggu. Semak folder muat turun dan baki janaan.");}
    finally{working=false;refreshWeek();}
  });
  main();
})();
