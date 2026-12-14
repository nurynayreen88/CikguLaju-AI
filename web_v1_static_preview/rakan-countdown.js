"use strict";
(async () => {
  const clock = document.querySelectorAll("[data-rakan-clock]");
  const boxes = document.querySelectorAll("[data-rakan-countdown]");
  const priceNodes = document.querySelectorAll("[data-rakan-current-price]");
  try {
    const r = await fetch("/api/web/rakan-price", {cache:"no-store"});
    if (!r.ok) return;
    const data = await r.json();
    const end = Date.parse(data.switch_at);
    const server = Date.parse(data.server_now);
    if (!Number.isFinite(end) || !Number.isFinite(server) ||
        data.amount !== (server < end ? "20.00" : "30.00")) return;
    const base = performance.now();
    let shown = "";
    let timer;
    function draw() {
      const left = Math.max(0, end - server - (performance.now() - base));
      const label = left ? "RM20 sekali bayar" : "RM30 sekali bayar";
      if (shown !== label) {
        document.querySelectorAll("[data-rakan-promo-heading]").forEach(node => node.textContent = left ? "Promosi Rakan Pembangun akan tamat" : "Rakan Pembangun");
        priceNodes.forEach(node => node.textContent = label);
        boxes.forEach(node => node.hidden = left === 0);
        if (shown && left === 0 && typeof loadWebPayments === "function" &&
            document.querySelector("#view-payment:not([hidden])")) void loadWebPayments();
        shown = label;
      }
      const sec = Math.ceil(left / 1000);
      const fmt = n => String(n).padStart(2,"0");
      const days = Math.floor(sec/86400);
      clock.forEach(node => node.textContent = (days ? days + " hari " : "") + fmt(Math.floor(sec%86400/3600)) + ":" +
        fmt(Math.floor(sec%3600/60)) + ":" + fmt(sec%60));
      if (left === 0 && timer) clearInterval(timer);
    }
    draw();
    if (server < end) timer = setInterval(draw, 500);
  } catch (_unavailable) {
    // Keep marketing copy price-neutral if the authoritative clock is unavailable.
  }
})();
