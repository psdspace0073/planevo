// Minimal Chrome DevTools Protocol driver (Node >= 22: global WebSocket and fetch; no packages).
import { spawn } from "node:child_process";
import { mkdtempSync, rmSync, existsSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";

const CHROMES = [process.env.EVINFRA_CHROME, "C:/Program Files/Google/Chrome/Application/chrome.exe", "C:/Program Files (x86)/Google/Chrome/Application/chrome.exe",
  "/usr/bin/google-chrome", "/usr/bin/chromium", "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"].filter(Boolean);
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

export async function launch({ port = 9339, width = 1600, height = 1000, headless = true, args: extra = [] } = {}) {
  const exe = CHROMES.find((c) => existsSync(c));
  if (!exe) throw new Error("Chrome not found (set EVINFRA_CHROME)");
  const profile = mkdtempSync(join(tmpdir(), "evinfra-cdp-"));
  const args = [`--remote-debugging-port=${port}`, `--user-data-dir=${profile}`, "--no-first-run", "--no-default-browser-check", "--disable-gpu",
    `--window-size=${width},${height}`, "--hide-scrollbars", "--force-device-scale-factor=1", ...(headless ? ["--headless=new"] : []), ...extra, "about:blank"];
  const proc = spawn(exe, args, { stdio: "ignore" });
  let targets = null;
  for (let i = 0; i < 100 && !targets; i++) { await sleep(150); targets = await fetch(`http://127.0.0.1:${port}/json/list`).then((r) => r.json()).catch(() => null); }
  const page = targets.find((t) => t.type === "page");
  const ws = new WebSocket(page.webSocketDebuggerUrl);
  await new Promise((res, rej) => { ws.onopen = res; ws.onerror = rej; });
  let id = 0; const waiting = new Map(), listeners = [];
  ws.onmessage = (ev) => { const m = JSON.parse(ev.data); if (m.id && waiting.has(m.id)) { const w = waiting.get(m.id); waiting.delete(m.id); m.error ? w.rej(new Error(`${w.method}: ${m.error.message}`)) : w.res(m.result); } else if (m.method) listeners.forEach((l) => l(m)); };
  const send = (method, params = {}) => new Promise((res, rej) => { const i = ++id; waiting.set(i, { res, rej, method }); ws.send(JSON.stringify({ id: i, method, params })); });
  await send("Page.enable"); await send("Runtime.enable"); await send("Log.enable");
  listeners.push((m) => { if (m.method === "Page.javascriptDialogOpening") send("Page.handleJavaScriptDialog", { accept: true }); }); // confirm() dialogs
  await send("Emulation.setDeviceMetricsOverride", { width, height, deviceScaleFactor: 1, mobile: false });
  const errors = [];
  listeners.push((m) => {
    if (m.method === "Runtime.exceptionThrown") errors.push(m.params.exceptionDetails.exception?.description || m.params.exceptionDetails.text);
    if (m.method === "Runtime.consoleAPICalled" && m.params.type === "error") errors.push(m.params.args.map((a) => a.value ?? a.description).join(" "));
    if (m.method === "Log.entryAdded" && m.params.entry.level === "error") errors.push(`${m.params.entry.text} ${m.params.entry.url || ""}`);
  });
  const evaluate = async (expr) => {
    const r = await send("Runtime.evaluate", { expression: expr, awaitPromise: true, returnByValue: true });
    if (r.exceptionDetails) throw new Error(`evaluate failed: ${r.exceptionDetails.exception?.description || r.exceptionDetails.text}\n${expr.slice(0, 200)}`);
    return r.result.value;
  };
  const waitFor = async (expr, timeout = 30000) => { const t0 = Date.now(); while (Date.now() - t0 < timeout) { if (await evaluate(expr).catch(() => false)) return true; await sleep(100); } throw new Error(`timeout waiting for ${expr}`); };
  const goto = async (url) => { await send("Page.navigate", { url }); await sleep(300); };
  const screenshot = async (clip) => Buffer.from((await send("Page.captureScreenshot", { format: "png", ...(clip ? { clip: { ...clip, scale: 1 } } : {}), captureBeyondViewport: !!clip })).data, "base64");
  const mouse = async (type, x, y, extra = {}) => send("Input.dispatchMouseEvent", { type, x, y, button: "left", clickCount: type === "mouseMoved" ? 0 : 1, ...extra });
  const click = async (x, y) => { await mouse("mouseMoved", x, y); await mouse("mousePressed", x, y); await mouse("mouseReleased", x, y); };
  const close = async () => { try { await send("Browser.close"); } catch { /* already closed */ } proc.kill(); await sleep(300); try { rmSync(profile, { recursive: true, force: true }); } catch { /* locked profile files */ } };
  return { send, evaluate, waitFor, goto, screenshot, mouse, click, close, errors, sleep };
}

export async function startServer(port = 8765) {
  const py = process.platform === "win32" ? "python" : "python3";
  const proc = spawn(py, ["scripts/serve_local.py", "--port", String(port), "--no-assistant"], { stdio: "ignore" });
  for (let i = 0; i < 60; i++) { await sleep(150); if (await fetch(`http://127.0.0.1:${port}/`).then((r) => r.ok).catch(() => false)) return proc; }
  proc.kill(); throw new Error("local server did not start");
}
