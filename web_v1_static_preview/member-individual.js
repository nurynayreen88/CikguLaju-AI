(() => {
 "use strict";
 const $=id=>document.getElementById(id), view=$('view-rph'), box=$('member-individual'),
       curriculum=$('member-individual-curriculum'),year=$('member-individual-year'),subject=$('member-individual-subject'),
       lesson=$('member-individual-lesson'),download=$('member-individual-download'),
       status=$('member-individual-status'),note=$('member-individual-note');
 if(!view||!box||!curriculum||!year||!subject||!lesson||!download||!status||!note)return;
 const API='/api/web/rph/member-individual', MIME='application/vnd.openxmlformats-officedocument.wordprocessingml.document',
       opts={credentials:'same-origin',cache:'no-store',redirect:'error'};
 const GROUP=/^(?:kp2027-1-ENGLISH_BRIGHT|kssr-[2-6]-(?:BM|MATH|PSV))$/;
 let version=0,groups=[],rows=[];
 const make=(tag,text)=>{const e=document.createElement(tag);e.textContent=text;return e;};
 function fill(select,placeholder,values){
   const blank=make('option',placeholder);blank.value='';
   select.replaceChildren(blank);
   for(const [value,label] of values){const opt=make('option',label);opt.value=String(value);select.append(opt);}
   select.value='';select.disabled=values.length===0;
 }
 function clear(){
   box.hidden=true;groups=[];rows=[];download.disabled=true;status.textContent='';note.textContent='';
   fill(curriculum,'Pilih kurikulum',[]);fill(year,'Pilih tahun',[]);fill(subject,'Pilih subjek',[]);
   fill(lesson,'Pilih Lesson/PdP',[]);
 }
 function selectYear(){const c=curriculum.value;fill(year,'Pilih tahun',
    Array.from(new Set(groups.filter(g=>g.curriculum===c).map(g=>g.year))).sort((a,b)=>a-b).map(v=>[v,'Tahun '+v]));selectSubject();}
 function selectSubject(){++version;rows=[];download.disabled=true;note.textContent='';status.textContent='';
   fill(subject,'Pilih subjek',groups.filter(g=>g.curriculum===curriculum.value&&String(g.year)===year.value).map(g=>[g.key,g.subject+' ('+g.count+')']));
   fill(lesson,'Pilih Lesson/PdP',[]);
 }
 async function selectUnit(){
   const v=++version;rows=[];download.disabled=true;fill(lesson,'Pilih Lesson/PdP',[]);
   const group=groups.find(g=>g.key===subject.value);
   if(!group){status.textContent='';note.textContent='';return;}
   note.textContent=group.status==='Draf Semakan Guru'
       ?'Draf Semakan Guru: pilihan RPH sahaja, bukan set lengkap atau READY. Semak RPT dan tarikh sebelum digunakan.'
       :'RPH Terbeza English Year 1 Bright Minds.';
   status.textContent='Memuatkan senarai…';
   try{
      const r=await fetch(API+'?group='+encodeURIComponent(group.key),{...opts,headers:{Accept:'application/json'}});
      if(!r.ok)throw Error('unavailable');
      const data=await r.json();
      if(v!==version||view.hidden||subject.value!==group.key)return;
      if(!Array.isArray(data.rows)||data.rows.length!==group.count)throw Error('bad data');
      const seen=new Set();
      rows=data.rows.map(x=>{
         if(!Number.isSafeInteger(x.number)||x.number<1||x.number>999||x.id!==group.key+'-'+String(x.number).padStart(3,'0')||seen.has(x.id)
            ||
            !Number.isSafeInteger(x.bytes)||x.bytes<1||x.bytes>512*1024)throw Error('bad row');
         seen.add(x.id);return x;
      });
      fill(lesson,'Pilih Lesson/PdP',rows.map(x=>[x.id,(group.key.startsWith('kp2027')?'Lesson ':'PdP ')+String(x.number).padStart(3,'0')]));
      status.textContent=rows.length+' RPH Word tersedia.';
   }catch(_){if(v===version){rows=[];status.textContent='Senarai belum tersedia. Sila cuba semula.';}}
 }
 function updateDownload(){++version;const current=rows.find(x=>x.id===lesson.value);download.disabled=!current;status.textContent='';}
 async function fetchFile(){
   const row=rows.find(x=>x.id===lesson.value);
   if(!row||download.disabled||view.hidden)return;
   const current=++version;download.disabled=true;status.textContent='Menyediakan RPH Word…';
   try{
     const r=await fetch(API+'/download',{...opts,method:'POST',headers:{'Content-Type':'application/json',Accept:MIME},body:JSON.stringify({id:row.id})});
     if(!r.ok||r.headers.get('Content-Type')?.split(';')[0]!==MIME)throw Error('unavailable');
     const blob=await r.blob();
     if(blob.size!==row.bytes||current!==version||view.hidden||lesson.value!==row.id)throw Error('stale');
     const a=make('a',''),url=URL.createObjectURL(blob);
     a.href=url;a.download='CikguLaju-RPH-'+row.id+(row.id.startsWith('kssr-')?'-DRAF-SEMAKAN-GURU':'-TERBEZA')+'.docx';
     a.rel='noopener';a.style.display='none';document.body.append(a);a.click();a.remove();
     setTimeout(()=>URL.revokeObjectURL(url),30000);
     status.textContent='RPH Word dimuat turun.';
   }catch(_){if(current===version)status.textContent='Muat turun belum tersedia. Gunakan Set ZIP RPH atau cuba semula.';}
   finally{if(current===version)download.disabled=false;}
 }
 async function refresh(){
   const current=++version;clear();if(view.hidden)return;
   try{
      const res=await fetch(API,{...opts,headers:{Accept:'application/json'}});
      if(!res.ok){
         if(res.status===503){
            const err=await res.json();
            if(err.unavailable===true&&current===version&&!view.hidden){
               box.hidden=false;status.textContent='RPH individu belum tersedia. Gunakan Set ZIP RPH atau cuba semula.';
            }
         }
         return;
      }
      const data=await res.json();
      if(current!==version||view.hidden||!Array.isArray(data.groups))return;
      const seen=new Set();
      groups=data.groups.filter(g=>{
         if(typeof g.key!=='string'||!GROUP.test(g.key)||seen.has(g.key)||!['kp2027','kssr'].includes(g.curriculum)||
            !Number.isSafeInteger(g.year)||g.year<1||g.year>6||typeof g.subject!=='string'||!Number.isSafeInteger(g.count)||g.count<=0||
            !['Draf Semakan Guru','Bright Minds Terbeza'].includes(g.status)||!g.key.startsWith(g.curriculum+'-'+g.year+'-'))return false;
         seen.add(g.key);return true;
      });
      if(!groups.length){
         box.hidden=false;status.textContent='RPH individu belum tersedia. Gunakan Set ZIP RPH atau cuba semula.';return;
      }
      fill(curriculum,'Pilih kurikulum',Array.from(new Set(groups.map(g=>g.curriculum))).map(x=>[x,x.toUpperCase()]));
      box.hidden=false;
      if(data.message)status.textContent='Sebahagian RPH individu belum tersedia. Gunakan Set ZIP RPH atau cuba semula.';
   }catch(_){if(current===version)clear();}
 }
 curriculum.addEventListener('change',selectYear);year.addEventListener('change',selectSubject);
 subject.addEventListener('change',selectUnit);
 lesson.addEventListener('change',updateDownload);download.addEventListener('click',fetchFile);
 new MutationObserver(refresh).observe(view,{attributes:true,attributeFilter:['hidden']});
 
 if(!view.hidden)refresh();
})();
