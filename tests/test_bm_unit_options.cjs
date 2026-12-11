const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");

const html = fs.readFileSync("web_v1_static_preview/index.html", "utf8");
const source = html.match(/function bmUnitPdpItems[\s\S]*?(?=async function loadFinalLesson)/)[0];
const topic = {}, lesson = {}, catalogStatus = {};
const fills = [], calls = [];
let status = 200;
const data = {topics: [{value: "native-key", label: "Tajuk"}], topicLists: [{
  topic: "native-key", items: [
    {value: "native", label: "PdP 001 — Native"},
    {value: "premium", label: "PdP 002 — Premium", skill: "Membaca"}
  ]
}]};
const c = vm.createContext({
  topic, lesson, catalogStatus, URLSearchParams, showStep() {}, updateSelectionHelp() {},
  fillSelect(el, items) { fills.push({el, items}); },
  async fetch(url, opts) {
    calls.push({url, opts});
    return {status, ok: status === 200, json: async () => data};
  }
});
vm.runInContext(source, c);

(async () => {
  await c.loadBmUnitPdps("2", "th", "u", () => true);
  assert.equal(calls.length, 1);
  assert.equal(calls[0].opts.credentials, "same-origin");
  assert.match(calls[0].url, /kind=bm-unit-pdp&year=2/);
  assert.equal(fills[1].items[0].origin_topic, "native-key");
  assert.match(fills[1].items[1].label, /Membaca/);
  assert.equal(lesson.size, 1);
  const filled = fills.length;
  await c.loadBmUnitPdps("2", "th", "u", () => false);
  assert.equal(fills.length, filled);
  status = 503;
  await assert.rejects(() => c.loadBmUnitPdps("2", "th", "u", () => true), /HTTP 503/);
  console.log("BM batched selector passed");
})().catch(err => {console.error(err); process.exitCode = 1;});
