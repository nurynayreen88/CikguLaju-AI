(() => {
 "use strict";
 const view=document.getElementById('view-rph-zip'), box=document.getElementById('member-complete-zip'),
       list=document.getElementById('member-complete-zip-list'),status=document.getElementById('member-complete-zip-status');
 if(!view || !box || !list || !status)return;
 const api='/api/web/rph/member-complete-zip', opts={credentials:'same-origin',cache:'no-store',redirect:'error'};
 const aliases=new Set(['transisi-perdana-2027','transisi-ppki-2027','bright-minds-english-year1','rph-terbeza-kssr-sk-draf']);
 const get=(tag,text)=>{const e=document.createElement(tag);e.textContent=text;return e;};
 let version=0;
 function clear(){box.hidden=true;list.replaceChildren();status.textContent='';}
 async function refresh(){
   const current=++version;clear();if(view.hidden)return;
   try{
     const res=await fetch(api,{...opts,headers:{Accept:'application/json'}});if(!res.ok)return;
     const data=await res.json();if(current!==version || view.hidden || !Array.isArray(data.packs))return;
     for(const row of data.packs){
       if(!aliases.has(row.alias)||typeof row.label!=='string'||typeof row.detail!=='string'||!Number.isSafeInteger(row.bytes)||row.bytes<=0)continue;
       const card=get('article','');card.className='teacher-timetable-section';
       card.append(get('h4',row.label),get('p',row.detail+' · '+(row.bytes/1000000).toFixed(1)+' MB'));
       const button=get('button',row.alias==='rph-terbeza-kssr-sk-draf'?'Muat turun ZIP Draf Semakan Guru':'Muat turun ZIP lengkap');button.type='button';
       button.onclick=async()=>{
         button.disabled=true;status.textContent='Menyediakan pautan muat turun…';
         try{
           const r=await fetch(api,{...opts,method:'POST',headers:{'Content-Type':'application/json',Accept:'application/json'},body:JSON.stringify({alias:row.alias})});
           if(!r.ok)throw Error('unavailable');const p=await r.json();const u=new URL(p.url,location.origin);
           if(u.origin!==location.origin||u.username||u.password||u.hash||u.pathname!==api+'/'+row.alias+'/download'||Array.from(u.searchParams.keys()).join(',')!=='token'||!/^\d{10}\.[a-f0-9]{64}$/.test(u.searchParams.get('token')||''))throw Error('bad link');
           const a=document.createElement('a');a.href=u.href;a.download='';a.rel='noopener';a.style.display='none';document.body.append(a);a.click();a.remove();status.textContent='Muat turun dimulakan. Jika gagal, cuba lagi.';
         }catch(_){status.textContent='ZIP belum tersedia. Sila cuba lagi kemudian.';}
         finally{button.disabled=false;}
       };card.append(button);list.append(card);
     }
     box.hidden=list.children.length===0;
   }catch(_){if(current===version)clear();}
 }
 new MutationObserver(refresh).observe(view,{attributes:true,attributeFilter:['hidden']});
 if(!view.hidden)refresh();
})();
