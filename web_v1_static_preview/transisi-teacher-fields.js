(function () {
  "use strict";
  const api="/api/web/teacher/profile";
  const dayNames=["Ahad","Isnin","Selasa","Rabu","Khamis","Jumaat","Sabtu"];
  const subjectKey=s=>({"bahasa inggeris":"english"})[s.trim().toLowerCase()]||s.trim().toLowerCase();
  const isClock=v=>/^(?:[01][0-9]|2[0-3]):[0-5][0-9]$/.test(v);
  let profilePromise;
  function readProfile() {
    if (!profilePromise) profilePromise=fetch(api,{cache:"no-store",credentials:"same-origin",redirect:"error"})
      .then(r=>{if(!r.ok)throw Error("Profil Guru belum dapat dibaca.");return r.json();})
      .catch(e=>{profilePromise=null;throw e;});
    return profilePromise;
  }
  function render(container,row,url,suffix,actions) {
    const make=(tag,content)=>{const item=document.createElement(tag);if(content!==undefined)item.textContent=content;return item;};
    const fields=make("fieldset");
    fields.append(make("legend","Maklumat Kelas"));
    const label=(id,caption,el)=>{
      const div=make("div"),lab=make("label",caption);
      lab.htmlFor=id;el.id=id;div.append(lab,el);fields.append(div);return div;
    };
    const cls=make("select");
    cls.add(new Option("Pilih kelas",""));
    cls.add(new Option("Isi nama kelas lain","__other__"));
    label("transisi-kelas","Kelas",cls);
    const manual=make("input");manual.type="text";manual.maxLength=40;manual.autocomplete="off";
    const manualView=label("transisi-kelas-lain","Nama kelas lain",manual);manualView.hidden=true;
    const when=make("input");when.type="date";when.min="2025-01-01";when.max="2031-12-31";
    label("transisi-tarikh","Tarikh PdP",when);
    const times=make("select");
    const timesView=label("transisi-slot","Waktu dalam jadual",times);timesView.hidden=true;
    const start=make("input");start.type="time";
    const end=make("input");end.type="time";
    label("transisi-mula","Waktu mula",start);
    label("transisi-tamat","Waktu tamat",end);
    const students=make("input");students.type="number";students.min="1";students.max="200";students.step="1";
    label("transisi-murid","Bilangan murid",students);
    const help=make("p","Pilih kelas dan tarikh untuk mengisi masa dan bilangan murid jika tersedia. Maklumat boleh diubah.");
    help.setAttribute("aria-live","polite");
    fields.append(help);
    const notice=make("p","");notice.setAttribute("aria-live","polite");
    let saved=[], slotEntries=[], known=[], countRequest=0, started=false;
    async function profile() {
      if(started)return;
      started=true;
      try {
        const data=await readProfile();
        saved=(Array.isArray(data.profile?.class_names)?data.profile.class_names:[]).filter(n=>typeof n==="string"&&n.trim()&&n.length<=40&&n!=="__other__");
        slotEntries=Array.isArray(data.timetable?.entries)?data.timetable.entries:[];
        const val=cls.value;
        cls.replaceChildren(new Option("Pilih kelas",""),...saved.map(n=>new Option(n,n)),new Option("Isi nama kelas lain","__other__"));
        if([...cls.options].some(o=>o.value===val))cls.value=val;
        if(!saved.length)help.textContent="Tiada kelas tersimpan. Pilih Isi nama kelas lain atau tambah kelas dalam Profil Guru.";
      } catch(_error) {
        started=false;
        help.textContent="Profil Guru belum dapat dibaca. Maklumat kelas boleh diisi secara manual.";
      }
    }
    const fieldsChanged=async function () {
      manualView.hidden=cls.value!=="__other__";
      manual.required=!manualView.hidden;
      timesView.hidden=true;times.replaceChildren();known=[];
      start.value="";end.value="";students.value="";
      const id=++countRequest;
      const selected=cls.value, dt=when.value;
      if(!saved.includes(selected)||!dt||!when.checkValidity())return;
      const d=new Date(dt+"T00:00:00Z");
      const day=dayNames[d.getUTCDay()];
      known=slotEntries.filter(r=>r&&r.class_name===selected&&r.day===day&&typeof r.subject==="string"&&
                               subjectKey(r.subject)===subjectKey(row.subject)&&isClock(r.start)&&isClock(r.end)&&r.start<r.end);
      if(known.length===1){start.value=known[0].start;end.value=known[0].end;}
      if(known.length>1) {
        times.add(new Option("Pilih waktu",""));
        known.forEach((r,i)=>times.add(new Option(r.start+" – "+r.end,String(i))));
        timesView.hidden=false;
      }
      try {
        const q=new URLSearchParams({class:selected,year:dt.slice(0,4)});
        const r=await fetch("/api/web/pbd/roster-count?"+q,{credentials:"same-origin",cache:"no-store",redirect:"error"});
        if(!r.ok)return;
        const data=await r.json();
        if(id===countRequest&&!students.value&&Number.isInteger(data.count)&&data.count>=1&&data.count<=200)students.value=data.count;
      } catch(_error) { /* optional roster - keep manual access */ }
    };
    students.addEventListener("input",()=>{++countRequest;});
    cls.addEventListener("focus",()=>void profile());
    cls.addEventListener("change",()=>void fieldsChanged());
    when.addEventListener("change",()=>void fieldsChanged());
    times.addEventListener("change",()=>{const item=times.value===""?null:known[Number(times.value)];start.value=item?.start||"";end.value=item?.end||"";});
    const buttons=[];
    for(const [fmt,caption,ext] of [["word","Muat turun RPH Word","docx"],["pdf","Muat turun RPH PDF","pdf"]]) {
      const button=make("button",caption);button.type="button";buttons.push(button);
      button.addEventListener("click",async()=>{
        notice.textContent="";
        if([manual,when,start,end,students].some(e=>!e.reportValidity()))return;
        if((start.value||end.value)&&(!start.value||!end.value||start.value>=end.value)){
          notice.textContent="Isi kedua-dua waktu. Waktu tamat mesti selepas waktu mula.";return;
        }
        const payload={class_name:cls.value==="__other__"?manual.value.trim():cls.value,
                       date:when.value,start:start.value,end:end.value,students:students.value};
        if(!Object.values(payload).some(Boolean)){
          window.location.assign(url+"/"+fmt+suffix);return;
        }
        buttons.forEach(el=>{el.disabled=true;});notice.textContent="Menyediakan RPH…";
        try {
          const r=await fetch(url+"/"+fmt+suffix,{method:"POST",credentials:"same-origin",cache:"no-store",redirect:"error",
                   headers:{"Content-Type":"application/json","Accept":"application/octet-stream, application/json"},body:JSON.stringify(payload)});
          if(!r.ok) {
            const data=(r.headers.get("Content-Type")||"").includes("application/json")?await r.json():null;
            throw Error(typeof data?.error==="string"?data.error:"RPH belum dapat disediakan. Cuba sebentar lagi.");
          }
          const blob=await r.blob();
          const temp=URL.createObjectURL(blob),download=make("a");download.href=temp;download.download="RPH-Transisi-SK-"+row.id+"."+ext;
          document.body.append(download);download.click();download.remove();setTimeout(()=>URL.revokeObjectURL(temp),2000);
          notice.textContent="RPH sedia dimuat turun.";
        } catch(e) { notice.textContent=e.message||"RPH belum dapat disediakan."; }
        finally {buttons.forEach(el=>{el.disabled=false;});}
      });
      actions.append(button);
    }
    container.append(fields,actions,notice);
    void profile();
  }
  window.cikgulajuTransisiRph={render};
})();
