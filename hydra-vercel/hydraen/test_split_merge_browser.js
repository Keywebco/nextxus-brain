const fs = require("fs");
const vm = require("vm");
const { spawnSync } = require("child_process");
const root = process.argv[2];
const html = fs.readFileSync(root + "/hydra-vercel/index.html", "utf8");
const script = [...html.matchAll(/<script>([\s\S]*?)<\/script>/g)].map(m => m[1]).join("\n");

function runPy(py, input) {
  const r = spawnSync("python3", ["-c", py, root], { input: input || "", encoding: "utf8", env: { ...process.env, HYDRA_MEMORY_DIR: fs.mkdtempSync("/tmp/cosf99-srv-") } });
  if (r.status !== 0) throw new Error("py failed: " + r.stderr);
  return r.stdout.trim();
}
function server(route, body) {
  return JSON.parse(runPy(`
import sys, json, importlib.util
from pathlib import Path
root = Path(sys.argv[1]) / "hydra-vercel"
sys.path.insert(0, str(root / "hydraen"))
import service, test_bundle_visibility as fx
service._memory_call = fx.fake_memory({"tok-roger": ("roger", "roger-main"), "tok-fed": ("federation", "nova")})
spec = importlib.util.spec_from_file_location("adapter", root / "api/index.py")
adapter = importlib.util.module_from_spec(spec); spec.loader.exec_module(adapter)
req = json.load(sys.stdin)
h = adapter.handler.__new__(adapter.handler)
h.path = "/" + req["route"]; h.headers = {}
h._read_json = lambda: req["body"]
res = []
h._send = lambda c, o: res.append((c, o))
if req["route"] == "shards":
    h.do_POST()
else:
    h.do_POST()
print(json.dumps({"code": res[0][0], "body": res[0][1]}))
`, JSON.stringify({ route, body })));
}
function verify(bundle) {
  return runPy(`
import sys, json, os
os.environ.setdefault("HYDRA_MEMORY_DIR", "/tmp")
sys.path.insert(0, sys.argv[1] + "/hydra-vercel/hydraen")
import service
from monolith import verify_bundle
b = json.load(sys.stdin)
try:
    verify_bundle(b, expected_canon_sha256=service.ANCHOR); print("ok")
except Exception as e:
    print("FAIL " + str(e))
`, JSON.stringify(bundle));
}
function planted() {
  return JSON.parse(runPy(`
import sys, json
sys.path.insert(0, sys.argv[1] + "/hydra-vercel/hydraen")
import service, test_bundle_visibility as fx
print(json.dumps(fx.planted_bundle()))
`));
}
function questions(b) {
  if (!b) return [];
  let q = (b.source.entries || []).map(e => e.question);
  for (const s of Object.values(b.shards || {})) q = q.concat((s.inherited_entries || []).map(e => e.question), (s.local_entries || []).map(e => e.question));
  return [...new Set(q)].sort();
}
function makePage(initialBundle, token) {
  const store = {};
  if (initialBundle) store["hydra_monolith_bundle_v1"] = JSON.stringify(initialBundle);
  if (token) store["hydra-unit-token"] = token;
  const els = {};
  function el(id) {
    if (!els[id]) {
      els[id] = {
        id, value: "", textContent: "", innerHTML: "", disabled: false, checked: false, listeners: {},
        options: [], selectedIndex: 0, classList: { toggle() {} }, style: {},
        setAttribute() {}, removeAttribute() {}, getAttribute() { return null; },
        addEventListener(n, f) { (this.listeners[n] = this.listeners[n] || []).push(f); },
        appendChild(c) { if (c && c.value !== undefined) this.options.push(c); },
        play() { return Promise.resolve(); },
        click() { (this.listeners.click || []).forEach(f => f.call(this)); },
      };
    }
    return els[id];
  }
  el("smRole").value = token ? "roger" : "public";
  el("activeMind").value = "hydra-source";
  const downloads = [];
  const document = {
    getElementById: el,
    querySelectorAll() { return []; },
    createElement(tag) { const e = el("__" + tag + Math.random()); if (tag === "a") { e.click = function () { downloads.push({ name: e.download }); }; } return e; },
    body: { appendChild() {}, removeChild() {} },
  };
  const requests = [];
  function fetch(url, opts) {
    const route = url.replace(/^\//, "").split("?")[0];
    let result;
    if (!opts || !opts.method || opts.method === "GET") {
      if (route === "shards") { const r = server("shards", {}); result = { ok: true, json: async () => r.body }; }
      else result = { ok: true, json: async () => ({ ok: true }) };
    } else {
      const body = JSON.parse(opts.body);
      requests.push({ route, body });
      const r = server(route, body);
      result = { ok: r.code === 200, status: r.code, json: async () => r.body };
    }
    return Promise.resolve(result);
  }
  const ctx = {
    document, fetch, console, JSON, Date, Math, Promise, TextEncoder, Uint8Array, Uint32Array, DataView, Array, Object, String, Error,
    sessionStorage: { getItem: k => (k in store ? store[k] : null), setItem: (k, v) => { store[k] = String(v); } },
    setTimeout: (f) => 0,
    Blob: class { constructor(parts) { this.parts = parts; } },
    URL: { createObjectURL: () => "blob:x", revokeObjectURL() {} },
    window: {},
  };
  vm.createContext(ctx);
  vm.runInContext(script, ctx);
  async function settle() { for (let i = 0; i < 30; i++) { await new Promise(r => setImmediate(r)); } }
  return {
    store, el, downloads, settle, requests,
    saved() { return store["hydra_monolith_bundle_v1"] ? JSON.parse(store["hydra_monolith_bundle_v1"]) : null; },
    backups() { return store["hydra_monolith_bundle_backup_v1"] ? JSON.parse(store["hydra_monolith_bundle_backup_v1"]) : []; },
    async click(id) { el(id).click(); await settle(); },
  };
}
(async () => {
  const results = [];
  function check(name, cond, detail) { results.push({ name, pass: !!cond, detail }); }
  const base = planted();
  const has = (b, q) => questions(b).includes(q);

  let page = makePage(base, "");
  await page.settle();
  check("reload keeps private entry", has(page.saved(), "PRIVATE-QUESTION"), questions(page.saved()));
  await page.click("splitBtn");
  let afterSplit = page.saved();
  check("split keeps private entry", has(afterSplit, "PRIVATE-QUESTION"), questions(afterSplit));
  check("split keeps federation entries", has(afterSplit, "FED-ONLY-QUESTION") && has(afterSplit, "SHARD-FED-ONLY-QUESTION"), questions(afterSplit));
  check("split saved bundle verifies", verify(afterSplit) === "ok", verify(afterSplit));
  const newShards = Object.keys(afterSplit.shards).filter(s => !(s in base.shards));
  check("split added one shard", newShards.length === 1, newShards);
  if (newShards.length) {
    const inh = afterSplit.shards[newShards[0]].inherited_entries.map(e => e.question);
    check("new shard inherited private entry", inh.includes("PRIVATE-QUESTION"), inh);
  }
  check("backup saved", page.backups().length >= 1, page.backups().length);
  page.el("activeMind").value = "hydra-source";
  await page.click("mergeBtn");
  let afterMerge = page.saved();
  check("merge keeps private entry", has(afterMerge, "PRIVATE-QUESTION"), questions(afterMerge));
  check("merge keeps federation entries", has(afterMerge, "FED-ONLY-QUESTION") && has(afterMerge, "SHARD-FED-ONLY-QUESTION"), questions(afterMerge));
  check("merge saved bundle verifies", verify(afterMerge) === "ok", verify(afterMerge));
  check("shard federation local entry folded into source", (afterMerge.source.entries || []).some(e => e.question === "SHARD-FED-ONLY-QUESTION"), (afterMerge.source.entries || []).map(e => e.question));
  await page.click("feedBtn");
  check("feed refresh keeps private entry", has(page.saved(), "PRIVATE-QUESTION"), questions(page.saved()));
  await page.click("restoreBackupBtn");
  const restored = page.saved();
  check("restore brings back backup that verifies", verify(restored) === "ok" && has(restored, "PRIVATE-QUESTION"), { v: verify(restored), q: questions(restored) });
  await page.click("downloadBackupBtn");
  check("download offered", page.downloads.length === 1, page.downloads);
  check("note mentions backup and restore", /backed up/.test(page.el("memoryBackupNote").textContent) && /Restore previous memory/.test(page.el("memoryBackupNote").textContent), page.el("memoryBackupNote").textContent);

  const r = server("split", { mind_bundle: base });
  check("unauthenticated split response public-only", !has(r.body.mind_bundle, "PRIVATE-QUESTION") && !has(r.body.mind_bundle, "FED-ONLY-QUESTION") && has(r.body.mind_bundle, "PUBLIC-QUESTION"), questions(r.body.mind_bundle));
  const rm = server("merge", { mind_bundle: base, shard_id: "all" });
  check("unauthenticated merge response public-only", !has(rm.body.mind_bundle, "PRIVATE-QUESTION") && !has(rm.body.mind_bundle, "FED-ONLY-QUESTION"), questions(rm.body.mind_bundle));

  page = makePage(base, "tok-roger");
  await page.settle();
  await page.click("splitBtn");
  await page.click("mergeBtn");
  check("token owner split+merge keeps private", has(page.saved(), "PRIVATE-QUESTION") && has(page.saved(), "FED-ONLY-QUESTION"), questions(page.saved()));
  check("token owner bundle verifies", verify(page.saved()) === "ok", verify(page.saved()));

  page = makePage(null, "");
  await page.settle();
  await page.click("splitBtn");
  check("fresh visitor split works", page.saved() && Object.keys(page.saved().shards).length >= 1, page.saved() && Object.keys(page.saved().shards));

  for (const x of results) console.log((x.pass ? "PASS " : "FAIL ") + x.name + " :: " + JSON.stringify(x.detail));
  const failed = results.filter(x => !x.pass).length;
  console.log((results.length - failed) + "/" + results.length + " passed");
  process.exit(failed ? 1 : 0);
})().catch(e => { console.error(e); process.exit(2); });
