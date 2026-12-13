(function () {
  "use strict";
  const seed = document.getElementById("transisi-panel-data");
  const phase = document.getElementById("transisi-panel-phase");
  const theme = document.getElementById("transisi-panel-theme");
  const lesson = document.getElementById("transisi-panel-lesson");
  const results = document.getElementById("transisi-panel-result");
  const packageList = document.getElementById("transisi-panel-package");
  if (!seed || !phase || !theme || !lesson || !results || !packageList) return;
  let data;
  try { data = JSON.parse(seed.textContent); } catch (_) { return; }
  if (data.edition === "sk-133") {
    if (!Array.isArray(data.rows) || data.rows.length !== 133 || !Array.isArray(data.resources)) return;
    const base="/transisi-tahun-1/sk-133";
    document.querySelector('label[for="transisi-panel-phase"]').textContent="Minggu / fasa";
    document.querySelector('label[for="transisi-panel-theme"]').textContent="Subjek";
    document.querySelector('label[for="transisi-panel-lesson"]').textContent="Nombor PdP";
    const suffix=data.preview ? "?edisi=semakan" : "";
    const part=(label,href)=>{const a=document.createElement("a");a.textContent=label;a.href=href;return a;};
    packageList.classList.add("transisi-panel-actions--stack");
    const common=packageList.closest(".transisi-panel-card");
    const commonTitle=common?.querySelector("h3"),commonText=common?.querySelector("p");
    if(commonTitle)commonTitle.textContent="Kertas Kerja";
    if(commonText)commonText.textContent="Dokumen umum program. RPH, lembaran, panduan dan BBM tersedia pada PdP masing-masing.";
    const grid=packageList.closest(".transisi-panel-grid");
    if(common&&!data.resources.length){
      common.hidden=true;
      if(grid)grid.style.gridTemplateColumns="minmax(0,1fr)";
    }
    if(grid&&!document.getElementById("transisi-zip-bottom")){
      const sale=document.createElement("section");
      sale.id="transisi-zip-bottom";sale.className="transisi-panel-card";
      sale.style.marginTop="14px";
      const title=document.createElement("h3");title.textContent="ZIP Transisi";
      const note=document.createElement("p");
      note.textContent="Muat turun ikut PdP mengikut akses akaun masing-masing. ZIP termasuk untuk Rakan Pembangun; RM10 sekali bayar untuk pengguna lain.";
      const links=document.createElement("div");links.className="transisi-panel-actions";
      links.append(part("Buka ZIP dan Bayaran Transisi","/transisi-tahun-1/zip"));
      sale.append(title,note,links);grid.after(sale);
    }
    for(const [label,href] of data.resources){
      if(typeof href==="string"&&href.startsWith(base+"/bahan/"))packageList.append(part(label,href));
    }
    const weeks=[1,2,3,4];
    function fill(node,items){node.replaceChildren(...items.map(([k,v])=>new Option(k,v)));}
    function change(w,s,k,record){
      w=weeks.includes(Number(w)) ? Number(w) : 1;
      const available=data.rows.filter(x=>x.week===w);
      const subjects=[...new Set(available.map(x=>x.subject))];
      if(!subjects.includes(s))s="";
      const rows=s ? available.filter(x=>x.subject===s) : [];
      const row=rows.find(x=>x.id===k);
      fill(phase,weeks.map(x=>["Minggu "+x+" · "+(x<3?"Penyesuaian":"Kesediaan"),String(x)]));
      phase.value=String(w);
      fill(theme,[["Pilih subjek",""],...subjects.map(x=>[x,x])]);theme.value=s;
      fill(lesson,[["Pilih PdP",""],...rows.map(x=>["PdP "+String(x.pdp).padStart(2,"0")+" · "+x.title,x.id])]);
      lesson.disabled=!s;lesson.value=row?.id||"";
      results.replaceChildren();
      if(row){
        const msg=document.createElement("p");
        msg.textContent=row.title+" · 30 minit · Modul murid hlm. "+row.page;
        const actions=document.createElement("div");actions.className="transisi-panel-actions transisi-panel-actions--stack";
        const url=base+"/pdp/"+encodeURIComponent(row.id);
        actions.append(part("Muat turun RPH Word",url+"/word"+suffix),part("Muat turun RPH PDF",url+"/pdf"+suffix),part("Lembaran murid PDF",url+"/lembaran"+suffix));
        const support=document.createElement("div");support.className="transisi-panel-actions transisi-panel-actions--stack";
        support.append(part("Panduan guru PDF",url+"/panduan"+suffix));
        for(const [key,label] of (row.bbm||[])){
          support.append(part(label,url+"/bbm/"+encodeURIComponent(key)+suffix));
        }
        const label=document.createElement("h4");label.textContent="Bahan guru untuk PdP ini";
        results.append(msg,actions,label,support);
      }else{
        const msg=document.createElement("p");msg.textContent="Pilih subjek dan nombor PdP untuk melihat RPH.";results.append(msg);
      }
      if(record){
        const q=new URLSearchParams({minggu:String(w)});
        if(s)q.set("subjek",s);if(row)q.set("pdp",row.id);if(data.preview)q.set("edisi","semakan");
        const addr="/menu/transisi-tahun-1?"+q;
        if(location.pathname+location.search!==addr)history.pushState(null,"",addr);
      }
    }
    phase.addEventListener("change",()=>change(phase.value,"","",true));
    theme.addEventListener("change",()=>change(phase.value,theme.value,"",true));
    lesson.addEventListener("change",()=>change(phase.value,theme.value,lesson.value,true));
    window.cikgulajuTransisiPanelLoad=()=>{
      const q=new URLSearchParams(location.search);change(q.get("minggu"),q.get("subjek"),q.get("pdp"),false);
    };
    window.cikgulajuTransisiPanelLoad();
    return;
  }
  if (!Array.isArray(data.rows) || !Array.isArray(data.phases) || !data.phases.length) return;
  if (data.menu !== "/menu/transisi-tahun-1" || data.download !== "/transisi-tahun-1/muat-turun-pdp") return;
  function make(tag, text, cls) {
    const element = document.createElement(tag);
    if (text !== undefined) element.textContent = text;
    if (cls) element.className = cls;
    return element;
  }
  function setOptions(field, pairs) {
    field.replaceChildren(...pairs.map(([label, value]) => new Option(label, value)));
  }
  function link(label, href) {
    const a = make("a", label);
    a.href = href;
    return a;
  }
  function choose(nextPhase, nextTheme, nextLesson, record) {
    const p = data.phases.includes(nextPhase) ? nextPhase : data.phases[0];
    const themes = [...new Set(data.rows.filter(row => row.phase === p).map(row => row.theme))];
    if (!themes.length) return;
    const t = themes.includes(nextTheme) ? nextTheme : themes[0];
    const lessons = data.rows.filter(row => row.phase === p && row.theme === t);
    const pick = lessons.find(row => row.file === nextLesson);
    setOptions(phase, data.phases.map(label => [label, label]));
    phase.value = p;
    setOptions(theme, themes.map(label => [label, label]));
    theme.value = t;
    setOptions(lesson, [["Pilih tajuk", ""], ...lessons.map(row => [
      Number.isInteger(row.pdp_no) ? "PdP " + String(row.pdp_no).padStart(3, "0") + " · " + row.title : row.title,
      row.file
    ])]);
    lesson.value = pick ? pick.file : "";
    const params = new URLSearchParams({fasa: p, tema: t});
    if (!pick) {
      results.replaceChildren(make("p", "Pilih tajuk untuk melihat RPH dan bahan."));
    } else {
      params.set("tajuk", pick.file);
      const card = make("div", undefined, "transisi-panel-result-note");
      const caption = make("p");
      caption.append(make("strong", pick.title), " · " + pick.minutes + " minit" +
        (pick.minutes === 60 ? " (dua waktu)" : ""));
      const work = pick.worksheets.length ? "Lembaran hlm. " + pick.worksheets.join(", ") :
        "Amali/lisan: tiada lembaran diwajibkan";
      card.append(caption, make("p", work + " · Templat BBM " + pick.templates.join(", ")));
      for (const [label, rph] of [["Rancangan Pengajaran Harian", true], ["Bahan PdP", false]]) {
        const bucket = pick.parts.filter(([kind]) => kind.startsWith("rph-") === rph);
        if (!bucket.length) continue;
        const actions = make("div", undefined, "transisi-panel-actions");
        for (const [part, title] of bucket) {
          const query = new URLSearchParams(params);
          query.set("bahan", part);
          actions.append(link(title, data.download + "?" + query));
        }
        card.append(make("h4", label), actions);
      }
      results.replaceChildren(card);
    }
    const address = data.menu + "?" + params;
    if (record && location.pathname + location.search !== address) history.pushState(null, "", address);
  }
  if (data.full === "/transisi-tahun-1/muat-turun-semua")
    packageList.append(link("Muat Turun Semua (ZIP)", data.full));
  if (data.bank === "/transisi-tahun-1/bank-templat")
    packageList.append(link("Bank templat klik & cetak (PDF)", data.bank));
  phase.addEventListener("change", () => choose(phase.value, "", "", true));
  theme.addEventListener("change", () => choose(phase.value, theme.value, "", true));
  lesson.addEventListener("change", () => choose(phase.value, theme.value, lesson.value, true));
  window.cikgulajuTransisiPanelLoad = function () {
    const query = new URLSearchParams(location.search);
    choose(query.get("fasa"), query.get("tema"), query.get("tajuk"), false);
  };
})();




