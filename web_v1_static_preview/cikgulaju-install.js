(() => {
  "use strict";
  if (!document.querySelector("a[data-cikgulaju-install]")) return;
  const anchors = Array.from(document.querySelectorAll("a[data-cikgulaju-install]"));
  if (window.navigator.standalone === true) {
    for (const anchor of anchors) anchor.hidden = true;
    return;
  }
  let installPrompt = null;
  window.addEventListener("beforeinstallprompt", (event) => {
    if (typeof event.prompt !== "function") return;
    event.preventDefault();
    installPrompt = event;
  });
  window.addEventListener("appinstalled", () => {
    installPrompt = null;
    for (const anchor of anchors) anchor.hidden = true;
  });
  for (const anchor of anchors) {
    anchor.addEventListener("click", async (event) => {
      if (!installPrompt || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
      event.preventDefault();
      const prompt = installPrompt;
      installPrompt = null;
      try {
        await prompt.prompt();
      } catch {
        window.location.assign(anchor.href);
      }
    });
  }
})();
