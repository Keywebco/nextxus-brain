// Regression: memoryBackups is capped, storage-full trims old backups before
// the main saved bundle, and a failed save shows a visible warning.
const fs = require("fs");
const vm = require("vm");
const { spawnSync } = require("child_process");
const root = process.argv[2];
const html = fs.readFileSync(root + "/hydra-vercel/index.html", "utf8");
const script = [...html.matchAll(/<script>([\s\S]*?)<\/script>/g)].map(m => m[1]).join("\n");
function planted() {
  const r = spawnSync("python3", ["-c", `
import sys, json
sys.path.insert(0, sys.argv[1] + "/hydra-vercel/hydraen")
import service, test_bundle_visibility as fx
print(json.dumps(fx.planted_bundle()))
`, root], { encoding: "utf8", env: { ...process.env, HYDRA_MEMORY_DIR: fs.mkdtempSync("/tmp/cosf99-fx-") } });
  if (r.status !== 0) throw new Error(r.stderr);
  return JSON.parse(r.stdout);
}
function makePage(initial, opts) {
  opts = opts || {};
  const store = {};
  if (initial) store["hydra_monolith_bundle_v1"] = JSON.stringify(initial);
  if (opts.backups) store["hydra_monolith_bundle_backup_v1"] = JSON.stringify(opts.backups);
  const els = {};
  function el(id) {
    if (!els[id]) els[id] = { id, value: "", textContent: "", innerHTML: "", disabled: false, checked: false, listeners: {}, options: [], selectedIndex: 0, style: {}, classList: { toggle() {} }, setAttribute() {}, removeAttribute() {}, getAttribute() { return null; }, addEventListener(n, f) { (this.listeners[n] = this.listeners[n] || []).push(f); }, appendChild(c) { if (c && c.value !== undefined) this.options.push(c); }, play() { return Promise.resolve(); }, click() { (this.listeners.click || []).forEach(f => f.call(this)); } };
    return els[id];
  }
  el("activeMind").value = "hydra-source";
  const quota = { limit: opts.limit || Infinity };
  const sessionStorage = {
    getItem: k => (k in store ? store[k] : null),
    removeItem: k => { delete store[k]; },
    setItem: (k, v) => {
      const next = { ...store, [k]: String(v) };
      const size = Object.values(next).reduce((a, s) => a + s.length, 0);
      if (size > quota.limit) { const e = new Error("quota"); e.name = "QuotaExceededError"; throw e; }
      store[k] = String(v);
    },
  };
  let n = 0;
  function fetch(url, o) {
    const route = url.replace(/^\//, "");
    if (!o || !o.method) return Promise.resolve({ ok: true, json: async () => ({ ok: true }) });
    const body = JSON.parse(o.body);
    // Server view: public-only copy with a fresh bundle_hash each time so each save changes the bundle.
    const b = JSON.parse(JSON.stringify(body.mind_bundle || initial));
    b.source.entries = (b.source.entries || []).filter(e => ((e.access || {}).visibility || "federation") === "public");
    for (const s of Object.values(b.shards || {})) { s.inherited_entries = []; s.local_entries = []; }
    b.source.entries.push({ entry_id: "ent-new-" + (++n), question: "PUBLIC-NEW-" + n, proposal: "p", access: { visibility: "public", role: "public", unit_id: "anonymous" } });
    b.bundle_hash = "view-" + n;
    return Promise.resolve({ ok: true, status: 200, json: async () => ({ ok: true, mind_bundle: b, shard: { shard_id: "x", label: "x", origin_hash: "0".repeat(16) }, split_receipt: { receipt_sha256: "0".repeat(16) }, active_shards: 1 }) });
  }
  const document = { getElementById: el, querySelectorAll() { return []; }, createElement(tag) { return el("__" + tag + Math.random()); }, body: { appendChild() {}, removeChild() {} } };
  const ctx = { document, fetch, console, JSON, Date, Math, Promise, TextEncoder, Uint8Array, Uint32Array, DataView, Array, Object, String, Error, sessionStorage, setTimeout: () => 0, Blob: class {}, URL: { createObjectURL: () => "blob:x", revokeObjectURL() {} }, window: {} };
  vm.createContext(ctx);
  vm.runInContext(script, ctx);
  const settle = async () => { for (let i = 0; i < 30; i++) await new Promise(r => setImmediate(r)); };
  return { store, el, settle, quota,
    saved() { return store["hydra_monolith_bundle_v1"] ? JSON.parse(store["hydra_monolith_bundle_v1"]) : null; },
    backups() { return store["hydra_monolith_bundle_backup_v1"] ? JSON.parse(store["hydra_monolith_bundle_backup_v1"]) : []; },
    async split() { el("shardLabel").value = "lbl" + (++n); el("splitBtn").click(); await settle(); } };
}
(async () => {
  const results = [];
  const check = (name, cond, detail) => results.push({ name, pass: !!cond, detail });
  const base = planted();
  const hasPriv = b => b && JSON.stringify(b).includes("PRIVATE-QUESTION");

  // 1. cap
  let page = makePage(base);
  await page.settle();
  for (let i = 0; i < 12; i++) await page.split();
  check("backups capped at 5", page.backups().length <= 5 && page.backups().length > 0, page.backups().length);
  check("main bundle still keeps private after many splits", hasPriv(page.saved()), hasPriv(page.saved()));

  // 2. previously stored oversized backup list is trimmed on load
  const many = Array.from({ length: 9 }, (_, i) => ({ saved_at: "t" + i, bundle: base }));
  page = makePage(base, { backups: many });
  await page.settle();
  await page.split();
  check("stored backups trimmed to cap", page.backups().length <= 5, page.backups().length);

  // 3. quota: backups trimmed first, main bundle saved
  const size = JSON.stringify(base).length;
  page = makePage(base);
  await page.settle();
  for (let i = 0; i < 4; i++) await page.split();
  const before = page.backups().length;
  page.quota.limit = Object.values(page.store).reduce((a, s) => a + s.length, 0) + Math.floor(size * 0.5);
  await page.split();
  check("quota trims old backups", page.backups().length < before + 1, { before, after: page.backups().length });
  check("main bundle persisted under quota pressure", hasPriv(page.saved()), hasPriv(page.saved()));
  check("no warning when main save succeeded", page.el("memorySaveWarning").style.display !== "block", page.el("memorySaveWarning").textContent);

  // 4. quota too small even without backups: visible warning, in-memory bundle kept
  page = makePage(base);
  await page.settle();
  page.quota.limit = 10;
  await page.split();
  const w = page.el("memorySaveWarning");
  check("visible warning when saving fails", w.style.display === "block" && /could not save/.test(w.textContent), w.textContent);

  for (const r of results) console.log((r.pass ? "PASS " : "FAIL ") + r.name + " :: " + JSON.stringify(r.detail));
  const failed = results.filter(r => !r.pass).length;
  console.log((results.length - failed) + "/" + results.length + " passed");
  process.exit(failed ? 1 : 0);
})().catch(e => { console.error(e); process.exit(2); });
