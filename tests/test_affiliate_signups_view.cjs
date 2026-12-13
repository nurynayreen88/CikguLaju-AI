"use strict";
const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");

const html = fs.readFileSync("web_v1_static_preview/index.html", "utf8");
const source = fs.readFileSync("web_v1_static_preview/web-referral.js", "utf8");
const nodes = new Map();
function el(id) {
  if (!nodes.has(id)) {
    assert.match(html, new RegExp('id="' + id + '"'), id);
    nodes.set(id, {hidden: id!=="web-referral-tab", dataset:{}, children: [], listeners: {}, textContent: "",
      addEventListener(type, fn) { this.listeners[type] = fn; },
      replaceChildren() { this.children = []; },
      append(newNode) { this.children.push(newNode); },
    });
  }
  return nodes.get(id);
}
let enabled = true, fail = false, block = null;
const path = "/api/web/affiliate/signups?page=";
const requested = [];
const context = {
  URLSearchParams, Intl, Date,
  document: {
    hidden: false, getElementById: el, createElement: () => ({}),
    querySelector: () => ({click() { el("view-referral").hidden = true; }}),
    addEventListener() {},
  },
  window: {location: {search:""}, setInterval() {}},
  async fetch(url, options) {
    assert.equal(options.credentials, "same-origin");
    assert.equal(options.cache, "no-store");
    requested.push(url);
    let payload = {open:false};
    if (url === "/api/web/referral") {
      payload = enabled ? {enabled:true, link:"https://cikgulaju-web.onrender.com/?ref=example",
        registered:21, paid:1} : {enabled:false};
    } else if (url.startsWith(path)) {
      if (fail) return {ok:false, json: async () => ({error:"unavailable"})};
      if (block) await block;
      const page = Number(url.slice(path.length));
      payload = {page, has_next:page === 1, items:page === 1 ? [
        {code:"AB1234ABCDEF", registered_on:"2026-12-07", eligible_payment:true},
        {code:"CD1234ABCDEF", registered_on:"2026-12-06", eligible_payment:false},
      ] : []};
    }
    return {ok:true, json:async () => payload};
  },
};
function tick() { return new Promise(resolve => setImmediate(resolve)); }

(async () => {
  await vm.runInNewContext(source, context);
  await tick();
  assert.equal(el("affiliate-signups").hidden, true);
  assert.equal(requested.includes(path + "1"), false);
  el("view-referral").hidden = false;
  await context.window.cikgulajuReferralInit();
  await tick();
  const list = el("affiliate-signups-list");
  assert.equal(list.children.length, 2);
  assert.match(list.children[0].textContent, /AB1234ABCDEF.+7 Dis 2026.+Bayaran layak disahkan/);
  assert.match(list.children[1].textContent, /Belum ada bayaran layak/);
  assert.equal(el("affiliate-signups-prev").hidden, true);
  assert.equal(el("affiliate-signups-next").hidden, false);

  await el("affiliate-signups-next").listeners.click();
  assert.equal(list.children.length, 0);
  assert.match(el("affiliate-signups-status").textContent, /Tiada pendaftaran/);
  assert.equal(el("affiliate-signups-next").hidden, true);

  fail = true;
  await el("affiliate-signups-prev").listeners.click();
  assert.equal(el("affiliate-signups-retry").hidden, false);
  fail = false;
  await el("affiliate-signups-retry").listeners.click();
  assert.equal(list.children.length, 2);

  let unblock;
  block = new Promise(resolve => { unblock = resolve; });
  const outstanding = el("affiliate-signups-next").listeners.click();
  enabled = false;
  await context.window.cikgulajuReferralInit();
  unblock();
  await outstanding;
  assert.equal(el("affiliate-signups").hidden, true);
  assert.deepEqual(list.children, []);
  assert.equal(el("web-referral-tab").hidden, false);
  assert.equal(el("web-referral-tab").dataset.menuAccess, "denied");
  console.log("Affiliate signup list, pagination, retry and session reset PASS");
})().catch(error => { console.error(error); process.exitCode = 1; });
