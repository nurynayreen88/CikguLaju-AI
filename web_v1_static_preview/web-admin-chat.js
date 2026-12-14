/* CikguLaju private two-way support chat; identity always server-authenticated. */
(()=>{"use strict";
const $=id=>document.getElementById(id);
const own=$("web-chat-messages"), admin=$("web-admin-chat-thread");
if(!own||!admin)return;
let activeUser="";
const chatPage=$("view-chat"),badge=$("web-chat-unread-badge"),workspace=$("workspace");
let unreadChecking=false,ownLoading=false,ownSending=false,noticeRevision=0,recheckBadge=false,reloadAfterSend=false,lastRendered=null;
const chatVisible=()=>!chatPage.hidden&&!workspace.hidden&&!document.hidden;
function updateNotice(count){
  const unread=Number.isInteger(count)&&count>0?count:0;
  badge.hidden=unread===0;
  badge.textContent=unread>=99?"99+":String(unread);
  badge.setAttribute("aria-label",badge.textContent+" mesej belum dibaca");
}
async function checkUnread({loadThread=true}={}){
  if(unreadChecking||!workspace||workspace.hidden||document.hidden)return;
  unreadChecking=true;
  const revision=noticeRevision;
  try{
    const data=await api("/api/web/chat/unread");
    if(!Number.isInteger(data.unread_count)||data.unread_count<0)
      throw Error("Status notifikasi tidak sah");
    if(revision!==noticeRevision)return;
    updateNotice(data.unread_count);
    if(loadThread&&chatVisible()&&data.unread_count>0&&!ownLoading)void ownLoad();
  }catch(_error){/* Keep the last verified unread count visible. */}
  finally{
    unreadChecking=false;
    if(recheckBadge){recheckBadge=false;void checkUnread({loadThread:false});}
  }
}
window.cikgulajuOwnChatLoad=()=>void ownLoad();
document.addEventListener("visibilitychange",()=>{if(!document.hidden)void checkUnread();});
window.addEventListener("focus",()=>void checkUnread());
window.cikgulajuChatOnLogin=()=>void checkUnread();
if(workspace){
  new MutationObserver(()=>{if(!workspace.hidden)void checkUnread();})
    .observe(workspace,{attributes:true,attributeFilter:["hidden"]});
}
setInterval(()=>void checkUnread(),60000);
if(!workspace?.hidden)void checkUnread();
function render(node,items,forAdmin=false){
  node.replaceChildren();
  if(!items.length){node.textContent="Belum ada mesej.";return;}
  for(const item of items){
    const bubble=document.createElement("div");
    bubble.className="web-chat-bubble "+(item.sender_role==="admin"?"admin":"");
    const head=document.createElement("small");
    const when=new Date(item.created_at).toLocaleString("ms-MY");
    head.textContent=(item.sender_role==="admin"?"Admin":"Pengguna")+" · "+when;
    const body=document.createElement("div");
    body.textContent=item.message;
    bubble.append(head,body);
    if(item.attachment_name){
      const link=document.createElement("a");
      link.href=(forAdmin?"/api/web/admin/chat-attachments/":"/api/web/chat/attachments/")+item.id;
      link.textContent="📎 Muat Turun: "+item.attachment_name;
      link.rel="noopener";link.download="";
      bubble.append(link);
    }
    node.append(bubble);
  }
  node.scrollTop=node.scrollHeight;
}
async function api(path,opts){
  const r=await fetch(path,{credentials:"same-origin",cache:"no-store",...opts});
  const j=await r.json().catch(()=>({}));
  if(!r.ok)throw Error(j.error||"Sambungan chat gagal");
  return j;
}
async function ownLoad(){
  if(ownLoading||!chatVisible())return;
  ownLoading=true;
  try{
    const data=await api("/api/web/chat");
    if(!chatVisible())return;
    const items=Array.isArray(data.items)?data.items:[];
    const snapshot=JSON.stringify(items);
    if(snapshot!==lastRendered){render(own,items);lastRendered=snapshot;}
    $("web-chat-status").textContent="";
    const latestAdmin=[...items].reverse().find(item=>item.sender_role==="admin");
    if(latestAdmin && Number.isSafeInteger(latestAdmin.id) && latestAdmin.id>0){
      await api("/api/web/chat/read",{
        method:"POST",headers:{"Content-Type":"application/json"},
        body:JSON.stringify({last_seen_admin_id:String(latestAdmin.id)})
      });
      noticeRevision++;
      if(unreadChecking)recheckBadge=true;
    }
  }catch(e){$("web-chat-status").textContent=e.message;}
  finally{
    ownLoading=false;
    if(reloadAfterSend){reloadAfterSend=false;void ownLoad();}
    else if(chatVisible())void checkUnread({loadThread:false});
  }
}
$("web-chat-refresh").addEventListener("click",ownLoad);
$("web-chat-form").addEventListener("submit",async e=>{
  e.preventDefault();
  const box=$("web-chat-input"),message=box.value.trim();
  const file=$("web-chat-file").files[0];
  if(ownSending||(!message&&!file))return;
  if(file&&file.size>4*1024*1024){$("web-chat-status").textContent="Lampiran melebihi 4 MB.";return;}
  ownSending=true;
  const send=e.currentTarget.querySelector("button[type=submit]");
  send.disabled=true;
  try{
    const options=file?{method:"POST",body:(()=>{
      const data=new FormData();data.append("message",message);data.append("file",file);return data;
    })()}:{method:"POST",headers:{"Content-Type":"application/json"},
      body:JSON.stringify({message})};
    await api("/api/web/chat",options);
    box.value="";$("web-chat-file").value="";
    if(ownLoading)reloadAfterSend=true;else await ownLoad();
    $("web-chat-status").textContent="Mesej dihantar.";
  }catch(err){$("web-chat-status").textContent=err.message;}
  finally{ownSending=false;send.disabled=false;}
});
async function adminLoad(){
  try{
    const data=await api("/api/web/admin/chats");
    const box=$("web-admin-chat-inbox");box.replaceChildren();
    for(const row of data.items){
      const b=document.createElement("button");b.type="button";
      b.textContent="ID "+row.user_id+" · "+row.last_message;
      b.addEventListener("click",()=>openThread(row.user_id));box.append(b);
    }
    if(!data.items.length)box.textContent="Belum ada chat pengguna.";
  }catch(e){$("web-admin-chat-status").textContent=e.message;}
}
async function openThread(id){
  if(!/^[1-9][0-9]{0,18}$/.test(id)||BigInt(id)>9223372036854775807n){
    $("web-admin-chat-status").textContent="ID pengguna tidak sah.";return;
  }
  activeUser=id;$("web-admin-chat-user").value=id;
  try{
    const data=await api("/api/web/admin/chats/"+id);
    const items=Array.isArray(data.items)?data.items:[];
    render(admin,items,true);
    $("web-admin-chat-status").textContent="Perbualan ID "+id;
    const latestUser=[...items].reverse().find(item=>item.sender_role==="user");
    // Only mark messages as read after the selected conversation was rendered.
    if(latestUser&&Number.isSafeInteger(latestUser.id)&&latestUser.id>0){
      try{
        await api("/api/web/admin/chats/"+id+"/read",{
          method:"POST",headers:{"Content-Type":"application/json"},
          body:JSON.stringify({last_seen_user_id:String(latestUser.id)})
        });
        window.cikgulajuAdminNotificationsRefresh?.();
      }catch(_error){
        $("web-admin-chat-status").textContent="Perbualan dibuka, tetapi status dibaca belum disimpan.";
      }
    }
  }catch(e){$("web-admin-chat-status").textContent=e.message;}
}
$("web-admin-chat-open").addEventListener("click",()=>openThread($("web-admin-chat-user").value.trim()));
// The directory uses this public UI function; the server still authorizes every request.
window.cikgulajuOpenAdminChat=async id=>{
  const tab=$("web-admin-tab");
  if(!tab||tab.hidden)throw Error("Akses chat admin belum tersedia.");
  const view=$("view-admin");
  if(view?.hidden)tab.click();
  if(!view||view.hidden)throw Error("Akses chat admin belum tersedia.");
  const disclosure=$("admin-chat-disclosure");
  if(disclosure)disclosure.open=true;
  await openThread(String(id));
  $("web-chat-admin-heading")?.scrollIntoView({block:"start",behavior:"auto"});
  $("web-admin-chat-input")?.focus({preventScroll:true});
};
$("web-admin-chat-refresh").addEventListener("click",adminLoad);
$("web-admin-chat-form").addEventListener("submit",async e=>{
  e.preventDefault();
  if(!activeUser){$("web-admin-chat-status").textContent="Pilih ID pengguna dahulu.";return;}
  const box=$("web-admin-chat-input"),message=box.value.trim();
  const file=$("web-admin-chat-file").files[0];if(!message&&!file)return;
  if(file&&file.size>4*1024*1024){$("web-admin-chat-status").textContent="Lampiran melebihi 4 MB.";return;}
  try{
    const options=file?{method:"POST",body:(()=>{
      const data=new FormData();data.append("message",message);data.append("file",file);return data;
    })()}:{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({message})};
    await api("/api/web/admin/chats/"+activeUser,options);
    box.value="";$("web-admin-chat-file").value="";await openThread(activeUser);
    window.cikgulajuAdminNotificationsRefresh?.();
  }catch(err){$("web-admin-chat-status").textContent=err.message;}
});
// Chat lives at the top; the feedback tab is reserved for comments.
document.querySelectorAll('[data-web-view="admin"]').forEach(b=>
  b.addEventListener("click",adminLoad));
})();
