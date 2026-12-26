// Capture a live, JS-drawn animation from a web page as numbered PNG frames.
//
// It drives a headless Chromium browser (Edge or Chrome, already installed) over
// the DevTools protocol, with a clock injected into the page that only moves
// when we say so, so every frame is exactly 1/fps apart however slow the
// machine is.
// Uses only Node 22+ built-ins (fetch, WebSocket).
//
//   node scripts/capture_page.mjs --url URL --from ".top-head" --to ".top-years" \
//        --out frames/ --seconds 20 --fps 10
//
// The clip runs from the top of the first element matching --from to the
// bottom of the last element matching --to, across the parent they share.

import { spawn } from "node:child_process";
import { mkdirSync, writeFileSync, existsSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { parseArgs } from "node:util";

const { values: a } = parseArgs({
  options: {
    url: { type: "string" },
    from: { type: "string" },
    to: { type: "string" },
    out: { type: "string" },
    seconds: { type: "string", default: "20" },
    fps: { type: "string", default: "10" },
    width: { type: "string", default: "1440" },
    height: { type: "string", default: "1500" },
    scheme: { type: "string", default: "light" },
    settle: { type: "string", default: "2500" }, // ms of real time for fonts/data
    browser: { type: "string" },
    hide: { type: "string", default: "" }, // extra CSS selectors to hide
  },
});
for (const k of ["url", "from", "to", "out"]) if (!a[k]) throw new Error(`--${k} is required`);

const candidates = [
  a.browser,
  "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe",
  "C:/Program Files/Google/Chrome/Application/chrome.exe",
  "/usr/bin/google-chrome",
  "/usr/bin/chromium",
  "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
].filter(Boolean);
const exe = candidates.find((p) => existsSync(p));
if (!exe) throw new Error("no Chromium browser found; pass --browser");

const port = 9300 + Math.floor(Math.random() * 500);
const profile = join(tmpdir(), `capture-profile-${port}`);
const W = +a.width, H = +a.height, fps = +a.fps, frames = Math.round(+a.seconds * fps);
const proc = spawn(exe, [
  "--headless=new", `--remote-debugging-port=${port}`, `--user-data-dir=${profile}`,
  `--window-size=${W},${H}`, "--hide-scrollbars", "--mute-audio",
  "--no-first-run", "--no-default-browser-check", "about:blank",
], { stdio: "ignore" });

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
async function json(path) {
  for (let i = 0; i < 50; i++) {
    try { return await (await fetch(`http://127.0.0.1:${port}${path}`)).json(); } catch { await sleep(200); }
  }
  throw new Error("browser did not start");
}

const pages = await json("/json/list");
const page = pages.find((p) => p.type === "page");
const ws = new WebSocket(page.webSocketDebuggerUrl);
await new Promise((r, j) => { ws.onopen = r; ws.onerror = j; });
let id = 0;
const pending = new Map(), waiters = [];
ws.onmessage = (m) => {
  const msg = JSON.parse(m.data);
  if (msg.id && pending.has(msg.id)) {
    const { res, rej } = pending.get(msg.id); pending.delete(msg.id);
    msg.error ? rej(new Error(msg.error.message)) : res(msg.result);
  } else if (msg.method) {
    for (const w of waiters.splice(0)) if (w.method === msg.method) w.res(msg.params); else waiters.push(w);
  }
};
const send = (method, params = {}) => new Promise((res, rej) => {
  const n = ++id; pending.set(n, { res, rej }); ws.send(JSON.stringify({ id: n, method, params }));
});
const once = (method) => new Promise((res) => waiters.push({ method, res }));

// Injected before any page script: a clock that only moves when told to.
// performance.now, Date.now, requestAnimationFrame and timers all read it, and
// it advances in 1/60 s ticks, so the page sees a perfect 60 Hz display.
// Until capture starts it follows real time, so the page loads normally.
const CLOCK = `(() => {
  const realRaf = window.requestAnimationFrame.bind(window);
  const realNow = performance.now.bind(performance), realDateNow = Date.now;
  const base = realDateNow() - realNow();
  let now = realNow(), auto = true, last = realNow(), seq = 0;
  let frames = new Map(), timers = new Map();
  performance.now = () => now;
  Date.now = () => base + now;
  window.requestAnimationFrame = (cb) => { frames.set(++seq, cb); return seq; };
  window.cancelAnimationFrame = (id) => { frames.delete(id); };
  const timer = (repeat) => (cb, ms = 0, ...args) => {
    timers.set(++seq, { at: now + Math.max(0, +ms || 0), every: repeat ? Math.max(1, +ms || 0) : 0, cb, args });
    return seq;
  };
  window.setTimeout = timer(false); window.setInterval = timer(true);
  window.clearTimeout = window.clearInterval = (id) => { timers.delete(id); };
  function tick(dt) {
    now += dt;
    for (const [id, t] of [...timers].sort((a, b) => a[1].at - b[1].at)) {
      if (t.at > now) continue;
      if (t.every) t.at += t.every; else timers.delete(id);
      try { typeof t.cb === "function" ? t.cb(...t.args) : eval(t.cb); } catch (e) { console.error(e); }
    }
    const due = frames; frames = new Map();
    for (const cb of due.values()) { try { cb(now); } catch (e) { console.error(e); } }
  }
  (function drive() {
    const t = realNow();
    if (auto) tick(t - last);
    last = t;
    realRaf(drive);
  })();
  window.__clock = {
    stop() { auto = false; },
    advance(ms) { for (let left = ms; left > 1e-6; left -= 1000 / 60) tick(Math.min(left, 1000 / 60)); return now; },
  };
})();`;

try {
  await send("Page.enable");
  await send("Page.addScriptToEvaluateOnNewDocument", { source: CLOCK });
  // Load with a one-pixel-high viewport: animations that play only while on
  // screen wait, so they all start at t = 0 of the capture.
  await send("Emulation.setDeviceMetricsOverride", { width: W, height: 1, deviceScaleFactor: 1, mobile: false });
  await send("Emulation.setEmulatedMedia", { features: [{ name: "prefers-color-scheme", value: a.scheme }] });
  const loaded = once("Page.loadEventFired");
  await send("Page.navigate", { url: a.url });
  await loaded;
  await sleep(+a.settle);
  const hide = ["aside[aria-label]", ".consent", ".site-header", a.hide].filter(Boolean).join(",");
  await send("Runtime.evaluate", { expression: `(() => {
    window.__clock.stop();
    const s = document.createElement("style");
    s.textContent = ${JSON.stringify(`${hide}{display:none!important}`)};
    document.head.append(s);
  })()` });
  await send("Emulation.setDeviceMetricsOverride", { width: W, height: H, deviceScaleFactor: 1, mobile: false });
  await sleep(600); // real time for layout and the IntersectionObservers to fire
  const { result } = await send("Runtime.evaluate", {
    returnByValue: true,
    expression: `(() => {
      const f = document.querySelector(${JSON.stringify(a.from)});
      const t = [...document.querySelectorAll(${JSON.stringify(a.to)})].pop();
      const p = f.parentElement.closest("*:has(" + ${JSON.stringify(a.to)} + ")") || document.body;
      const pr = p.getBoundingClientRect(), fr = f.getBoundingClientRect(), tr = t.getBoundingClientRect();
      return { x: pr.left + scrollX, y: fr.top + scrollY, width: pr.width, height: tr.bottom - fr.top };
    })()`,
  });
  const clip = { ...result.value, scale: 1 };
  console.log("clip", JSON.stringify(clip));
  rmSync(a.out, { recursive: true, force: true });
  mkdirSync(a.out, { recursive: true });
  const step = 1000 / fps;
  for (let i = 0; i < frames; i++) {
    if (i) await send("Runtime.evaluate", { expression: `window.__clock.advance(${step})` });
    const shot = await send("Page.captureScreenshot", { format: "png", clip, captureBeyondViewport: false });
    writeFileSync(join(a.out, `f${String(i).padStart(4, "0")}.png`), Buffer.from(shot.data, "base64"));
    if (i % fps === 0) process.stdout.write(`\r${(i / fps).toFixed(0)}s / ${a.seconds}s`);
  }
  console.log(`\n${frames} frames -> ${a.out}`);
} finally {
  try { await send("Browser.close"); } catch {}
  ws.close();
  proc.kill();
  await sleep(500);
  rmSync(profile, { recursive: true, force: true, maxRetries: 5 });
}
