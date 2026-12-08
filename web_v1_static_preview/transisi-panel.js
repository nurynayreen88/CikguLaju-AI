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
