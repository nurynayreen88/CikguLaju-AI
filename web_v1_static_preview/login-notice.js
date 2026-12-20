(() => {
  "use strict";
  const anchor=document.getElementById("cl-login-info");
  const dialog=document.getElementById("cl-login-info-dialog");
  const opener=document.getElementById("cl-login-info-open");
  if (!anchor || !dialog || !opener) return;
  const key="cikgulaju-login-notice-20261220-"+Boolean(document.getElementById("cl-login-alternative"));
  let shown=false;
  try { shown=sessionStorage.getItem(key)==="1"; } catch {}
  const visible=()=>anchor.getClientRects().length>0 &&
    getComputedStyle(anchor).visibility==="visible" && !anchor.closest("[hidden],[inert],[aria-hidden=true]");
  const show=()=>{
    if(!visible() || dialog.open) return;
    if(typeof dialog.showModal==="function") dialog.showModal();
    else dialog.setAttribute("open","");
    shown=true;
    try { sessionStorage.setItem(key,"1"); } catch {}
  };
  opener.addEventListener("click",show);
  dialog.addEventListener("close",()=>{if(visible())opener.focus({preventScroll:true});});
  dialog.querySelector("form").addEventListener("submit",e=>{
    if(typeof dialog.close!=="function"){e.preventDefault();dialog.removeAttribute("open");if(visible())opener.focus();}
  });
  const maybe=()=>{
    if (!visible() && dialog.open && typeof dialog.close==="function") dialog.close();
    else if (!shown) show();
  };
  for(let node=anchor.parentElement;node;node=node.parentElement){
    new MutationObserver(maybe).observe(node,{attributes:true,attributeFilter:["hidden","inert","aria-hidden","style","class"]});
  }
  window.addEventListener("hashchange",maybe);
  requestAnimationFrame(maybe);
})();
