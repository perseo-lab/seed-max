// Seed Max v6 simulator: the Web Worker that runs Pyodide and the v6 tree.
// The host serves no archives: Python sources arrive as JSON packs (path -> text) and
// binary files with their own type; the standard library zip is rebuilt here.
importScripts("pyodide/pyodide.js");

// Two ways for the firmware to wait and still get the page's input:
//  "jspi": each wait suspends Python (JSPI) and the worker's event loop runs (Chrome, Edge, Firefox);
//  "sab":  each wait is Atomics.wait on memory shared with the page, which writes touches and
//          camera frames there (needs crossOriginIsolated: GitHub Pages + coi-serviceworker;
//          the way for Safari / iPhone).
let inbox = [];
let mode = null, I = null, U8 = null, ringRead = 0;
const RING = 16, RING_N = 64, HDR = 2048, RGB = 6144;
const diag = { recv: 0, pumps: 0, timers: 0, frames: 0, jspi: typeof WebAssembly.Suspending === "function", mode: null };
let initDone; const initReady = new Promise((r) => { initDone = r; });
onmessage = (e) => {
  const m = e.data;
  if (m && m.t === "init") {
    mode = m.sab ? "sab" : "jspi"; diag.mode = mode;
    if (m.nojspi) {      // test: behave like a browser without JSPI (Safari)
      try { delete WebAssembly.Suspending; delete WebAssembly.promising; } catch (e) {}
      diag.jspi = typeof WebAssembly.Suspending === "function";
    }
    if (m.sab) { I = new Int32Array(m.sab); U8 = new Uint8Array(m.sab); }
    initDone(); return;
  }
  inbox.push(m); diag.recv++;
};
const tdec = new TextDecoder();
function takeShared() {
  const out = [];
  const w = Atomics.load(I, 1);
  if (w - ringRead > RING_N) ringRead = w - RING_N;       // fell behind: keep the latest
  while (ringRead < w) {
    const b = RING + (ringRead % RING_N) * 4, t = I[b];
    out.push({ t: t === 1 ? "down" : t === 2 ? "move" : "up", x: I[b + 1], y: I[b + 2] });
    ringRead++; diag.recv++;
  }
  if (Atomics.load(I, 2) === 1) {
    const hl = I[3], rl = I[4];
    const h = JSON.parse(tdec.decode(new Uint8Array(U8.subarray(HDR, HDR + hl))));
    out.push({ t: "cam", payload: h.payload == null ? null : h.payload, rgb: rl ? new Uint8Array(U8.subarray(RGB, RGB + rl)) : null });
    Atomics.store(I, 2, 0); diag.recv++;
  }
  return out;
}
self.sim_mode = () => mode;
self.sim_block = (ms) => { const v = Atomics.load(I, 0); Atomics.wait(I, 0, v, ms); diag.timers++; };
const say = (msg, extra) => postMessage(Object.assign({ t: "status", msg }, extra || {}));

// Called from Python (sim_boot.py)
let lastDiag = 0;
self.sim_take = () => {
  diag.pumps++;
  const now = Date.now();
  if (now - lastDiag > 1000) { lastDiag = now; postMessage({ t: "diag", d: diag }); }
  if (mode === "sab") return takeShared();
  const m = inbox; inbox = []; return m;
};
self.sim_sleep = (ms) => new Promise((r) => setTimeout(() => { diag.timers++; r(); }, ms));
self.sim_frame = (u8) => { diag.frames++; const buf = u8.buffer; postMessage({ t: "frame", buf }, [buf]); };
self.sim_screen = (name, camera, buttons) => postMessage({ t: "screen", name, camera, buttons: JSON.parse(buttons || "[]") });
self.sim_signed = (b64) => postMessage({ t: "signed", b64 });
self.sim_status = (msg) => say(msg);

let loaded = 0;
const TOTAL = 26e6;       // roughly what the page downloads, for the progress bar
async function fetchBytes(url, label) {
  const r = await fetch(url);
  if (!r.ok) throw new Error(url + ": HTTP " + r.status);
  const reader = r.body.getReader();
  const parts = []; let got = 0;
  for (;;) {
    const { done, value } = await reader.read();
    if (done) break;
    parts.push(value); got += value.length; loaded += value.length;
    say("load", { label, got: loaded, total: TOTAL });
  }
  const out = new Uint8Array(got); let o = 0;
  for (const p of parts) { out.set(p, o); o += p.length; }
  return out;
}
const enc = new TextEncoder();
function unpack(v) {
  if (v.startsWith("b64:")) { const s = atob(v.slice(4)); const u = new Uint8Array(s.length); for (let i = 0; i < s.length; i++) u[i] = s.charCodeAt(i); return u; }
  return enc.encode(v);
}

// A stored (uncompressed) zip, for python_stdlib.zip
const CRC = (() => { const t = new Uint32Array(256); for (let n = 0; n < 256; n++) { let c = n; for (let k = 0; k < 8; k++) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1; t[n] = c >>> 0; } return t; })();
function crc32(u) { let c = 0xffffffff; for (let i = 0; i < u.length; i++) c = CRC[(c ^ u[i]) & 0xff] ^ (c >>> 8); return (c ^ 0xffffffff) >>> 0; }
function storeZip(entries) {
  const chunks = [], central = []; let off = 0;
  for (const [name, data] of entries) {
    const nb = enc.encode(name), crc = crc32(data);
    const h = new DataView(new ArrayBuffer(30));
    h.setUint32(0, 0x04034b50, true); h.setUint16(4, 20, true); h.setUint16(8, 0, true);
    h.setUint32(14, crc, true); h.setUint32(18, data.length, true); h.setUint32(22, data.length, true);
    h.setUint16(26, nb.length, true);
    chunks.push(new Uint8Array(h.buffer), nb, data);
    const c = new DataView(new ArrayBuffer(46));
    c.setUint32(0, 0x02014b50, true); c.setUint16(4, 20, true); c.setUint16(6, 20, true);
    c.setUint32(16, crc, true); c.setUint32(20, data.length, true); c.setUint32(24, data.length, true);
    c.setUint16(28, nb.length, true); c.setUint32(42, off, true);
    central.push(new Uint8Array(c.buffer), nb);
    off += 30 + nb.length + data.length;
  }
  const csize = central.reduce((a, b) => a + b.length, 0);
  const e = new DataView(new ArrayBuffer(22));
  e.setUint32(0, 0x06054b50, true); e.setUint16(8, entries.length, true); e.setUint16(10, entries.length, true);
  e.setUint32(12, csize, true); e.setUint32(16, off, true);
  return new Blob([...chunks, ...central, new Uint8Array(e.buffer)], { type: "application/zip" });
}

(async () => {
  try {
    await initReady;
    if (mode === "jspi" && typeof WebAssembly.Suspending !== "function") { say("nojspi"); return; }
    const dec = new TextDecoder();
    const stdlib = JSON.parse(dec.decode(await fetchBytes("py-stdlib.json", "Python")));
    const zipUrl = URL.createObjectURL(storeZip(Object.entries(stdlib).map(([n, v]) => [n, unpack(v)])));
    const py = await loadPyodide({ indexURL: "./pyodide/", stdLibURL: zipUrl });
    const write = (path, data) => { py.FS.mkdirTree(path.slice(0, path.lastIndexOf("/"))); py.FS.writeFile(path, data); };
    const lib = JSON.parse(dec.decode(await fetchBytes("py-lib.json", "Seed Max v6")));
    for (const [p, v] of Object.entries(lib)) write(p, unpack(v));
    const files = JSON.parse(dec.decode(await fetchBytes("files.json", "Seed Max v6")));
    await Promise.all(files.map(async (f) => write(f.path, await fetchBytes(f.url, "Seed Max v6"))));
    say("start");
    const BOOT = `
import sys
sys.path[:0] = ["/sim/src", "/sim"]
import sim_boot
sim_boot.boot()
`;
    // Shared memory: plain synchronous Python, no JSPI anywhere (a WebKit with a partial JSPI
    // would otherwise run it inside a "promising" wrapper). JSPI: async, so run_sync can suspend.
    if (mode === "sab") py.runPython(BOOT); else await py.runPythonAsync(BOOT);
  } catch (err) {
    say("error", { text: String(err && err.message || err).slice(-1500) });
  }
})();
