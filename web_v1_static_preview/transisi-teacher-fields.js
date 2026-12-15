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
  function render(container,row,url,suffix,otherMaterials) {
    const make=(tag,content)=>{const item=document.createElement(tag);if(content!==undefined)item.textContent=content;return item;};
    const fields=make("section");
    fields.className="transisi-teacher-info";
    fields.setAttribute("aria-label","Maklumat kelas, masa dan murid");
    fields.append(make("h3","Maklumat RPH"),
      make("p","Isi maklumat PdP jika ada. Maklumat yang diisi akan dicetak dalam RPH Word atau PDF."));
    const label=(id,caption,el)=>{
      const div=make("div"),lab=make("label",caption);
      lab.htmlFor=id;el.id=id;div.append(lab,el);fields.append(div);return div;
    };
    const cls=make("select");
    cls.add(new Option("Pilih kelas (pilihan)",""));
    cls.add(new Option("+ Isi nama kelas lain","__other__"));
    label("transisi-kelas","Pilih Kelas",cls);
    const manual=make("input");manual.type="text";manual.maxLength=40;manual.autocomplete="off";
    manual.placeholder="Contoh: 1 Bestari";
    const manualView=label("transisi-kelas-lain","Nama Kelas Lain",manual);manualView.hidden=true;
    const classHint=make("p","Kelas yang disimpan dalam Profil Guru akan disenaraikan secara automatik.");
    classHint.className="notice";fields.append(classHint);
    const when=make("input");when.type="date";when.min="2025-01-01";when.max="2031-12-31";
    label("transisi-tarikh","Tarikh PdP",when);
    const times=make("select");
    const timesView=label("transisi-slot","Waktu dalam jadual",times);timesView.hidden=true;
    const start=make("input");start.type="time";
    const end=make("input");end.type="time";
    start.step=end.step="60";
    const track=make("div");track.className="rph-time-fields";
    const startField=label("transisi-mula","Waktu Mula",start);
    const endField=label("transisi-tamat","Waktu Tamat",end);
    track.append(startField,endField);fields.append(track);
    const timeHint=make("p","Jika isi masa, lengkapkan kedua-dua waktu mula dan tamat. Waktu tamat mestilah selepas waktu mula.");
    timeHint.className="notice";fields.append(timeHint);
    const students=make("input");students.type="number";students.min="1";students.max="200";students.step="1";
    students.inputMode="numeric";students.placeholder="Contoh: 32";
    label("transisi-murid","Bilangan Murid",students);
    const help=make("p","Pilih kelas dan tarikh untuk mengambil bilangan murid daripada Rekod PBD.");
    help.className="notice";help.id="transisi-murid-hint";help.setAttribute("role","status");
    students.setAttribute("aria-describedby",help.id);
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
        cls.replaceChildren(new Option("Pilih kelas (pilihan)",""),...saved.map(n=>new Option(n,n)),new Option("+ Isi nama kelas lain","__other__"));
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
        if(id===countRequest&&!students.value&&Number.isInteger(data.count)&&data.count>=1&&data.count<=200){
          students.value=data.count;invalidate();
        }
      } catch(_error) { /* optional roster - keep manual access */ }
    };
    students.addEventListener("input",()=>{++countRequest;});
    cls.addEventListener("focus",()=>void profile());
    cls.addEventListener("change",()=>void fieldsChanged());
    when.addEventListener("change",()=>void fieldsChanged());
    times.addEventListener("change",()=>{const item=times.value===""?null:known[Number(times.value)];start.value=item?.start||"";end.value=item?.end||"";});
    const generate=make("button","Jana Bahan");
    generate.id="transisi-jana-bahan";generate.className="transisi-generate";generate.type="button";
    generate.setAttribute("aria-controls","transisi-materials-panel");
    generate.setAttribute("aria-expanded","false");
    const panel=make("section");panel.id="transisi-materials-panel";panel.hidden=true;
    panel.setAttribute("aria-labelledby","transisi-materials-heading");
    const listTitle=make("h3","Bahan untuk Lesson/PdP dipilih");
    listTitle.id="transisi-materials-heading";panel.append(listTitle);
    const list=make("ul");list.className="transisi-materials-list";
    panel.append(list);
    const buttons=[];
    let generated=null;
    function fieldPayload(){
      return {class_name:cls.value==="__other__"?manual.value.trim():cls.value,
              date:when.value,start:start.value,end:end.value,students:students.value};
    }
    function invalidate(){
      if(!generated)return;
      generated=null;panel.hidden=true;list.replaceChildren();
      generate.setAttribute("aria-expanded","false");
      notice.textContent="Maklumat PdP berubah. Tekan Jana Bahan semula.";
    }
    fields.addEventListener("input",invalidate);
    fields.addEventListener("change",invalidate);
    function addMaterial(title,control){
      const li=make("li");li.className="material-download-row";
      const name=make("span",title);name.className="material-download-name";
      control.classList.add("material-download-action");
      control.setAttribute("aria-label","Muat turun "+title);
      li.append(name,control);list.append(li);
    }
    generate.addEventListener("click",()=>{
      notice.textContent="";
      if([manual,when,start,end,students].some(e=>!e.reportValidity()))return;
      if((start.value||end.value)&&(!start.value||!end.value||start.value>=end.value)){
        notice.textContent="Isi kedua-dua waktu. Waktu tamat mesti selepas waktu mula.";return;
      }
      const payload=fieldPayload();
      generated=payload;list.replaceChildren();buttons.length=0;
      for(const [fmt,title,ext] of [["word","RPH Word","docx"],["pdf","RPH PDF","pdf"]]){
        const button=make("button","Muat turun");button.type="button";buttons.push(button);
        if(fmt==="pdf")button.classList.add("material-download-action--rph-pdf");
        button.addEventListener("click",async()=>{
          if(generated!==payload||JSON.stringify(fieldPayload())!==JSON.stringify(payload)){invalidate();return;}
          notice.textContent="";
          if(!Object.values(payload).some(Boolean)){
            window.location.assign(url+"/"+fmt+suffix);return;
          }
          const activeButtons=[...buttons];
          activeButtons.forEach(el=>{el.disabled=true;});generate.disabled=true;
          notice.textContent="Menyediakan "+title+"…";
          try {
            const r=await fetch(url+"/"+fmt+suffix,{method:"POST",credentials:"same-origin",cache:"no-store",redirect:"error",
                       headers:{"Content-Type":"application/json","Accept":"application/octet-stream, application/json"},body:JSON.stringify(payload)});
            if(!r.ok){
              const data=(r.headers.get("Content-Type")||"").includes("application/json")?await r.json():null;
              throw Error(typeof data?.error==="string"?data.error:"RPH belum dapat disediakan. Cuba sebentar lagi.");
            }
            const blob=await r.blob();
            if(generated!==payload||!container.isConnected)return;
            const temp=URL.createObjectURL(blob),download=make("a");download.href=temp;download.download="RPH-Transisi-SK-"+row.id+"."+ext;
            if(fmt==="word"){
              const disposition=r.headers.get("Content-Disposition")||"";
              const filename=disposition.match(/(?:^|;)\s*filename="?([\w-]+\.docx)"?(?:;|$)/i)?.[1];
              if(filename?.endsWith("-"+row.id+".docx")&&filename.startsWith("RPH-Transisi-SK-"))download.download=filename;
            }
            document.body.append(download);download.click();download.remove();setTimeout(()=>URL.revokeObjectURL(temp),2000);
            notice.textContent="RPH sedia dimuat turun.";
          }catch(e){if(generated===payload)notice.textContent=e.message||"RPH belum dapat disediakan.";}
          finally{activeButtons.forEach(el=>{el.disabled=false;});generate.disabled=false;}
        });
        addMaterial(title,button);
      }
      for(const [title,href] of otherMaterials){
        const link=make("a","Muat turun");link.href=href;addMaterial(title,link);
      }
      panel.hidden=false;generate.setAttribute("aria-expanded","true");
      notice.textContent="Senarai bahan untuk PdP ini sedia.";
    });
    container.append(fields,generate,notice,panel);
    void profile();
  }
  window.cikgulajuTransisiRph={render};
})();
