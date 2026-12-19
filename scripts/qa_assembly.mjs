// Assembly Constituency layer QA (S70): the boundary layer works and disturbs nothing else.
//   node scripts/qa_assembly.mjs   -> outputs/overhaul/assembly/qa_assembly.json + screenshots
import { mkdirSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { launch, startServer } from "./cdp.mjs";

const ROOT = new URL("..", import.meta.url).pathname.replace(/^\/([A-Za-z]:)/, "$1");
process.chdir(ROOT);
const OUT = join(ROOT, "outputs", "overhaul", "assembly"); mkdirSync(OUT, { recursive: true });
const PORT = 8797, report = { started: new Date().toISOString(), checks: [] };
const check = (name, ok, detail) => { report.checks.push({ name, ok: !!ok, detail }); console.log(`${ok ? "PASS" : "FAIL"} ${name}${detail !== undefined ? ` · ${JSON.stringify(detail).slice(0, 240)}` : ""}`); };
const srv = await startServer(PORT), b = await launch({ port: 9367, width: 1440, height: 1000 });
const W = "document.querySelector('#scenario-workspace')", BOX = `${W}.querySelector('[data-layer="assembly"]')`;
const sw = (expr) => b.evaluate(`(() => { const r = ${W}; const S = r.__sw; return (${expr}); })()`);
const toggle = async () => { await b.evaluate(`${BOX}.click()`); await b.sleep(400); };
const shot = async (n) => { await b.evaluate(`${W}.querySelector('.sw-map').scrollIntoView({ block: 'center' })`); await b.sleep(900); writeFileSync(join(OUT, `${n}.png`), Buffer.from((await b.send("Page.captureScreenshot", { format: "png" })).data, "base64")); };
const marks = (o) => Object.entries(o).filter(([k]) => k !== "labels").sort().map(([k, v]) => `${k}:${v}`).join(",");
const centre = async () => b.evaluate(`(() => { const c = ${W}.querySelector('.sw-map canvas:not(.sw-basemap)').getBoundingClientRect(); return [c.left + c.width / 2, c.top + c.height / 2]; })()`);
const tip = () => b.evaluate(`(() => { const t = [...${W}.querySelectorAll('.sw-map *')].find((e) => !e.hidden && e.children.length > 1 && /Census 2011 district:/.test(e.textContent) && e.querySelector('b')); return t ? t.textContent : null; })()`);
const hover = async () => { const [x, y] = await centre(); await b.send("Input.dispatchMouseEvent", { type: "mouseMoved", x: x + 3, y: y + 3 }); await b.send("Input.dispatchMouseEvent", { type: "mouseMoved", x, y }); await b.sleep(250); return [x, y]; };
try {
  await b.goto(`http://127.0.0.1:${PORT}/index.html`); await b.waitFor(`${W}.dataset.ready === 'true'`, 90000); await b.sleep(800);
  check("layer is listed and off by default", (await b.evaluate(`${BOX} && ${BOX}.checked`)) === false);
  const m0 = marks(await sw("S.map.stats()")), kpi0 = await sw("JSON.stringify([S.state?.out?.statewide, S.state?.out?.planner?.sites?.length])");
  await toggle();
  const legend = await b.evaluate(`${W}.querySelector('.sw-map').parentElement.textContent`);
  check("legend names the layer and says no constituency-level EV data", legend.includes("Assembly Constituency boundary (K-GIS") && legend.includes("no constituency-level EV data"));
  check("markers of every other layer unchanged", marks(await sw("S.map.stats()")) === m0, m0);
  check("engine results unchanged", (await sw("JSON.stringify([S.state?.out?.statewide, S.state?.out?.planner?.sites?.length])")) === kpi0, kpi0.length);
  await b.evaluate(`${W}.querySelectorAll('[data-layer]').forEach((c) => { if (c.dataset.layer !== 'assembly' && c.checked) c.click(); })`); await b.sleep(400);
  const audit = await sw("S.map.audit()"); await toggle(); const auditOff = await sw("S.map.audit()"); await toggle();
  const ok = (a) => a.districts.map((d) => `${d.district}:${d.ok}`).join("|");
  check("district colours identical with the layer on and off", ok(audit) === ok(auditOff));
  await shot("01_state");
  await sw("S.map.zoomTo(13.02, 76.1, 4)"); await b.sleep(500);
  const on = (await sw("S.map.stats()")).labels; await toggle(); const off = (await sw("S.map.stats()")).labels; await toggle();
  check("constituency labels appear when zoomed in", on > off, { on, off });
  await shot("02_district");
  // Gundlupet (224) interior: hover names the AC, click still selects the district unit
  await sw("S.map.zoomTo(11.80, 76.69, 4)"); await b.evaluate(`${W}.querySelector('.sw-map').scrollIntoView({ block: 'center' })`); await b.sleep(600);
  const [x, y] = await hover(), t = await tip();
  check("hover names the constituency and keeps the district line", t && t.includes("Assembly Constituency 224 Gundlupet (PC 22)") && t.includes("Census 2011 district"), t);
  await shot("03_hover");
  for (const type of ["mousePressed", "mouseReleased"]) await b.send("Input.dispatchMouseEvent", { type, x, y, button: "left", clickCount: 1 });
  await b.sleep(600);
  const legend2 = await b.evaluate(`${W}.querySelector('.sw-map').parentElement.textContent`);
  check("click still selects the district unit", /Selected district unit|Focused district unit/.test(legend2));
  await toggle(); await hover();
  check("layer off: hover no longer mentions a constituency", !((await tip()) || "").includes("Assembly Constituency"));
  await toggle(); await b.send("Emulation.setDeviceMetricsOverride", { width: 390, height: 844, deviceScaleFactor: 2, mobile: true }); await b.sleep(900);
  check("390 px: no page overflow", (await b.evaluate("document.documentElement.scrollWidth - innerWidth")) <= 0);
  await sw("S.map.fitAll()"); await shot("04_mobile_390");
  const errs = b.errors.filter((e) => !/favicon\.ico|basemap_config\.js/.test(e));
  check("no console errors", errs.length === 0, errs.slice(0, 3));
} finally { await b.close(); srv.kill(); }
report.passed = report.checks.filter((c) => c.ok).length; report.total = report.checks.length;
writeFileSync(join(OUT, "qa_assembly.json"), JSON.stringify(report, null, 2)); console.log(`${report.passed}/${report.total}`);
process.exit(report.passed === report.total ? 0 : 1);
