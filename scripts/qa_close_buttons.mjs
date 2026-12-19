// Browser QA, close buttons of the views that open on their own (Compare mode, Intelligence Lookup, planning assistant, expanded map,
// expanded "numbers at a glance").
//   node scripts/qa_close_buttons.mjs  -> outputs/close_buttons/qa/ (qa_close_buttons.json + screenshots)
// Checks per view: the close control is a square red box with a × in the view's top-right corner (pinned while an overlay scrolls);
// filled at rest and unfilled on hover (the reverse of the pill buttons); it closes the view; no JavaScript errors.
import { mkdirSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { launch, startServer } from "./cdp.mjs";
const ROOT = new URL("..", import.meta.url).pathname.replace(/^\/([A-Za-z]:)/, "$1"); process.chdir(ROOT);
const OUT = join(ROOT, "outputs", "close_buttons", "qa"); mkdirSync(OUT, { recursive: true });
const report = { started: new Date().toISOString(), checks: [] }, check = (name, ok, detail) => { report.checks.push({ name, ok: !!ok, detail }); console.log(`${ok ? "PASS" : "FAIL"} ${name}${!ok && detail !== undefined ? ` :: ${JSON.stringify(detail).slice(0, 600)}` : ""}`); };
const srv = await startServer(8823), b = await launch({ port: 9399, width: 1500, height: 1000 }), W = "document.querySelector('#scenario-workspace')";
const ev = (e) => b.evaluate(e), click = (s) => ev(`document.querySelector(${JSON.stringify(s)}).click()`);
const shot = async (name) => { await b.sleep(400); writeFileSync(join(OUT, `${name}.png`), Buffer.from((await b.send("Page.captureScreenshot", { format: "png" })).data, "base64")); };
const RED = "rgb(169, 72, 72)", WHITE = "rgb(255, 255, 255)";
// style and placement of the close control; corner = the box it must sit in (the view, or the screen for an expanded view)
const look = (sel, corner) => ev(`JSON.stringify((() => { const x = document.querySelector(${JSON.stringify(sel)}); if (!x) return null; const cs = getComputedStyle(x), r = x.getBoundingClientRect(), c = ${corner}, cr = c ? c.getBoundingClientRect() : { top: 0, right: innerWidth };
  return { cls: x.className, text: x.textContent.trim(), label: x.getAttribute('aria-label'), bgPos: cs.backgroundPosition, bgImage: /169, 72, 72/.test(cs.backgroundImage), color: cs.color, border: cs.borderTopColor, radius: cs.borderTopLeftRadius, w: Math.round(r.width), h: Math.round(r.height), dTop: Math.round(r.top - cr.top), dRight: Math.round(cr.right - r.right), cx: r.left + r.width / 2, cy: r.top + r.height / 2 }; })())`).then(JSON.parse);
const hover = async (x, y) => { await b.send("Input.dispatchMouseEvent", { type: "mouseMoved", x, y }); await b.sleep(900); };
const mouseClick = async (sel) => { const p = JSON.parse(await ev(`JSON.stringify((() => { const r = document.querySelector(${JSON.stringify(sel)}).getBoundingClientRect(); return { x: r.left + r.width / 2, y: r.top + r.height / 2 }; })())`)); for (const type of ["mouseMoved", "mousePressed", "mouseReleased"]) await b.send("Input.dispatchMouseEvent", { type, x: p.x, y: p.y, button: "left", clickCount: 1 }); };
const away = () => b.send("Input.dispatchMouseEvent", { type: "mouseMoved", x: 5, y: 500 });
async function verify(name, sel, corner, { size = 40, maxTop = 40, maxRight = 48 } = {}) {
  const a = await look(sel, corner);
  check(`${name}: a red square with a × (filled at rest)`, !!a && a.text === "×" && /^Close/.test(a.label || "") && a.bgPos === "50% 50%" && a.bgImage && a.color === WHITE && a.border === RED && a.radius === "4px" && a.w === size && a.h === size, a);
  check(`${name}: in the top-right corner`, !!a && a.dTop >= 0 && a.dTop <= maxTop && a.dRight >= 0 && a.dRight <= maxRight, a && { dTop: a.dTop, dRight: a.dRight });
  const overlaps = await ev(`JSON.stringify((() => { const x = document.querySelector(${JSON.stringify(sel)}), r = x.getBoundingClientRect(); return [...document.querySelectorAll('button, select, input, a')].filter((o) => o !== x && o.offsetParent !== null && !o.closest('[hidden]')).filter((o) => { const q = o.getBoundingClientRect(); return q.width && q.height && q.left < r.right - 1 && q.right > r.left + 1 && q.top < r.bottom - 1 && q.bottom > r.top + 1 && document.elementFromPoint(q.left + q.width / 2, q.top + q.height / 2) !== null; }).map((o) => o.textContent.trim().slice(0, 30) || o.getAttribute('aria-label')); })())`).then(JSON.parse);
  check(`${name}: the × covers no other control`, !overlaps.length, overlaps);
  await hover(a.cx, a.cy); const hv = await look(sel, corner);
  check(`${name}: hovering unfills it (fill slides away; red × on white)`, hv.bgPos === "300% 50%" && hv.color === RED && hv.border === RED, { bgPos: hv.bgPos, color: hv.color });
  await shot(`${name.replace(/\W+/g, "_").toLowerCase()}_hover`); await away(); await b.sleep(800);
  return a;
}
try {
  await b.goto("http://127.0.0.1:8823/index.html#scenario-workspace"); await b.waitFor(`!!${W} && ${W}.dataset.ready === 'true'`, 120000); await b.sleep(800);
  // the decision-date notice (top-right, above everything) is answered first, as an officer would
  await ev(`(() => { const n = document.querySelector('.ds-notice'); if (n) { const btns = n.querySelectorAll('button'); btns[btns.length - 1].click(); } })()`); await b.sleep(300);
  report.notice = "decision-date notice dismissed with its own button before the checks";
  // Compare mode
  await click('[data-action="compare-mode"]'); await b.waitFor(`!document.querySelector('[data-compare-mode]').hidden`, 30000); await b.sleep(500);
  check("Compare mode: the text 'Close' button is gone", await ev(`![...document.querySelectorAll('[data-compare-mode] button')].some((x) => x.textContent.trim() === 'Close')`));
  await verify("Compare mode", '[data-action="cm-close"]', "document.querySelector('[data-compare-mode]')");
  await shot("compare_mode");
  await click('[data-action="cm-close"]'); await b.sleep(300);
  check("Compare mode: the × closes it", await ev(`document.querySelector('[data-compare-mode]').hidden`));
  // Intelligence Lookup (also: stays in the corner while the overlay scrolls)
  await click('[data-action="lookup"]'); await b.waitFor(`!document.querySelector('[data-lookup]').hidden`, 30000); await b.sleep(500);
  check("Lookup: the text 'Close' button is gone", await ev(`![...document.querySelectorAll('[data-lookup] button')].some((x) => x.textContent.trim() === 'Close')`));
  await verify("Intelligence Lookup", '[data-action="lk-close"]', "document.querySelector('[data-lookup]')");
  await ev(`(() => { const L = ${W}.__sw.lookup; L.select({ geoType: 'district', geoKey: '1', custom: null, cat: 'D', metric: 'd7', group: null }); })()`); await b.sleep(800);
  check("Lookup: the result is long enough to scroll (precondition)", await ev(`(() => { const L = document.querySelector('[data-lookup]'); return L.scrollHeight > L.clientHeight + 100; })()`));
  await ev(`document.querySelector('[data-lookup]').scrollTop = 900`); await b.sleep(300);
  const sc = await look('[data-action="lk-close"]', "document.querySelector('[data-lookup]')");
  check("Lookup: the × stays in the top-right corner while the view scrolls", await ev(`document.querySelector('[data-lookup]').scrollTop`) >= 100 && sc.dTop >= 0 && sc.dTop <= 40 && sc.dRight <= 48, { dTop: sc.dTop, dRight: sc.dRight });
  await click('[data-action="lk-close"]'); await b.sleep(300);
  check("Lookup: the × closes it", await ev(`document.querySelector('[data-lookup]').hidden`));
  // planning assistant (floating panel)
  await click('[data-action="panel-assistant"]'); await b.waitFor(`!document.querySelector('#sw-panel-assistant').hidden`, 30000); await b.sleep(500);
  await verify("Planning assistant", "#sw-panel-assistant .as-close", "document.querySelector('#sw-panel-assistant')", { size: 34, maxTop: 48 });
  await shot("assistant");
  await click("#sw-panel-assistant .as-close"); await b.sleep(300);
  check("Planning assistant: the × closes it", await ev(`document.querySelector('#sw-panel-assistant').hidden`));
  // expanded map
  await mouseClick('[data-action="expand-map"]'); await away(); await b.sleep(900);
  await verify("Expanded map", '[data-action="expand-map"]', "null");
  await shot("expanded_map");
  await click('[data-action="expand-map"]'); await b.sleep(900);
  const m0 = await look('[data-action="expand-map"]', "null");
  check("Expanded map: the × closes it and the button reads 'Expand map' again (no red box)", await ev(`!${W}.querySelector('.sw-center').classList.contains('is-expanded')`) && m0.text === "Expand map" && !/ds-close-x/.test(m0.cls) && m0.label === null, m0);
  // expanded numbers at a glance
  await mouseClick('[data-action="expand-impact"]'); await away(); await b.sleep(900);
  await verify("Expanded glance", '[data-action="expand-impact"]', "null");
  await shot("expanded_glance");
  await click('[data-action="expand-impact"]'); await b.sleep(900);
  check("Expanded glance: the × closes it and the button reads 'Expand' again", await ev(`!${W}.querySelector('.sw-right').classList.contains('is-expanded') && document.querySelector('[data-action="expand-impact"]').textContent === 'Expand'`));
  // Esc still closes, as before
  await click('[data-action="expand-map"]'); await b.sleep(600); await b.send("Input.dispatchKeyEvent", { type: "keyDown", key: "Escape", code: "Escape", windowsVirtualKeyCode: 27 }); await b.sleep(600);
  check("Esc still closes the expanded map", await ev(`!${W}.querySelector('.sw-center').classList.contains('is-expanded')`));
  const errs = b.errors.filter((e) => !/favicon\.ico|basemap_config\.js|stadiamaps|status of 503/.test(e)); check("No JavaScript errors", !errs.length, errs.slice(0, 4));
} catch (err) { check("run completed", false, String(err && err.stack || err)); }
finally { await b.close(); srv.kill(); }
report.finished = new Date().toISOString(); report.passed = report.checks.filter((c) => c.ok).length; report.total = report.checks.length; writeFileSync(join(OUT, "qa_close_buttons.json"), JSON.stringify(report, null, 2)); console.log(`${report.passed}/${report.total} passed`); process.exit(report.passed === report.total ? 0 : 1);
