(() => {
  "use strict";
  const api="/api/pendidikan-khas/kp2027/tahun-1/alam-dan-manusia";
  const root=document.getElementById("adm-picker-root");
  if(!root)return;
  const get=id=>root.querySelector("#adm-"+id), status=get("status"), field=get("field"), lesson=get("lesson");
  const buttons=Array.from(root.querySelectorAll("button[data-fmt]"));
  let rows=[],working=false;
  const msg=s=>{status.textContent=s};
  function refreshWeek(){
    const row=rows.find(r=>r.id===Number(lesson.value));
    get("week").textContent=row? "Cadangan agihan RPT: Minggu "+row.suggested_week+".":"";
    for(const b of buttons)b.disabled=working||!row;
  }
  function refreshLessons(){
    lesson.replaceChildren(new Option("Pilih tajuk…",""));
    for(const row of rows.filter(r=>r.field===field.value))
      lesson.append(new Option(row.sp+" "+row.title,String(row.id)));
    lesson.disabled=!field.value;refreshWeek();
  }
  field.addEventListener("change",refreshLessons);lesson.addEventListener("change",refreshWeek);
  async function main(){
    try{
      const r=await fetch(api+"/available",{credentials:"same-origin",cache:"no-store"});
      if(!r.ok){msg(r.status===401?"Sila log masuk di halaman utama CikguLaju.":"Bahan belum tersedia.");return;}
      const j=await r.json();
      if(j.stream!=="pendidikan-khas"||j.curriculum!=="kp2027"||j.year!==1||j.subject!=="Alam dan Manusia"||!Array.isArray(j.items))return msg("Katalog tidak tersedia.");
      rows=j.items.filter(x=>Number.isInteger(x.id)&&x.id>0&&x.id<=31&&typeof x.field==="string"&&typeof x.title==="string"&&typeof x.sp==="string");
      if(rows.length!==31)return msg("Katalog belum lengkap.");
      field.replaceChildren(new Option("Pilih bidang…",""),...Array.from(new Set(rows.map(x=>x.field))).map(x=>new Option(x,x)));
      get("rpt").hidden=!j.rpt_pdf;get("pdf-rpt").href="/api/rpt/2027/pendidikan-khas/kp2027/tahun-1/alam-dan-manusia/rpt.pdf";
      get("word-rpt").hidden=!j.rpt_word;get("word-rpt").href="/api/rpt/2027/pendidikan-khas/kp2027/tahun-1/alam-dan-manusia/rpt.docx";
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
      a.download="RPH-Alam-dan-Manusia-PPKI-Tahun-1-"+String(id).padStart(2,"0")+"."+format;
      document.body.append(a);a.click();a.remove();
      setTimeout(()=>URL.revokeObjectURL(url),10000);
      msg("Fail disediakan.");
    }catch{msg("Muat turun terganggu. Semak folder muat turun dan baki janaan.");}
    finally{working=false;refreshWeek();}
  });
  const section=root.closest("details");
  if(!section){void main();return;}
  function onOpen(){if(!section.open)return;section.removeEventListener("toggle",onOpen);void main();}
  section.addEventListener("toggle",onOpen);onOpen();
})();
