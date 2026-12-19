// Map completion QA: street base map (src/modules/basemap.js) under the analytical map.
//   node scripts/qa_basemap.mjs   -> outputs/overhaul/basemap/qa_basemap.json + screenshots
//   QA_DIST=1 node scripts/qa_basemap.mjs -> the built site opened by double-click (file:///.../dist/index.html), key built in
// Needs network access to tiles.stadiamaps.com (owner-authorised 2026-12-13). Never prints the key.
import { mkdirSync, writeFileSync } from "node:fs";
import { join, resolve } from "node:path";
import { pathToFileURL } from "node:url";
import { launch, startServer } from "./cdp.mjs";

const ROOT = new URL("..", import.meta.url).pathname.replace(/^\/([A-Za-z]:)/, "$1");
process.chdir(ROOT);
const DIST = !!process.env.QA_DIST, OUT = join(ROOT, "outputs", "overhaul", DIST ? "dist" : "basemap");
mkdirSync(OUT, { recursive: true });
const PORT = 8793, report = { started: new Date().toISOString(), checks: [], screenshots: [], zooms: [] };
const check = (name, ok, detail) => { report.checks.push({ name, ok: !!ok, detail }); console.log(`${ok ? "PASS" : "FAIL"} ${name}${detail !== undefined ? ` · ${JSON.stringify(detail).slice(0, 240)}` : ""}`); };
const srv = DIST ? { kill() {} } : await startServer(PORT);
const URL0 = DIST ? pathToFileURL(resolve("dist/index.html")).href : `http://127.0.0.1:${PORT}/index.html`;
const b = await launch({ port: 9363, width: 1440, height: 1000 });
const W = "document.querySelector('#scenario-workspace')";
const sw = (expr) => b.evaluate(`(() => { const r = ${W}; const S = r.__sw; return (${expr}); })()`);
const tilesSettled = `(() => { const s = ${W}.__sw.map.basemap(); return !s.active || s.requested - s.loaded - s.failed - s.refused <= 0; })()`;
async function shot(name) {
  await b.evaluate(`${W}.querySelector('.sw-map').scrollIntoView({ block: 'center' })`); await b.sleep(400);
  writeFileSync(join(OUT, `${name}.png`), Buffer.from((await b.send("Page.captureScreenshot", { format: "png" })).data, "base64")); report.screenshots.push(`${name}.png`);
}
const pixel = (x, y) => b.evaluate(`(() => { const c = ${W}.querySelector('.sw-map canvas:not(.sw-basemap)'), d = devicePixelRatio; return [...c.getContext('2d').getImageData(${x} * d, ${y} * d, 1, 1).data]; })()`);
// km per degree of latitude in the engine projection (project(1, 0)[1]); deviation of a straight tile edge-to-edge
// placement from the true projection, in screen px, at the tile's midpoint (worst place)
const KM_LAT = 6371.0088 * Math.PI / 180;
function maxTileError(z, s) {
  let worst = 0; const n = 2 ** z, latOf = (y) => (Math.atan(Math.sinh(Math.PI * (1 - (2 * y) / n))) * 180) / Math.PI;
  for (let y = Math.floor(((1 - Math.log(Math.tan(18.6 * Math.PI / 180) + 1 / Math.cos(18.6 * Math.PI / 180)) / Math.PI) / 2) * n); latOf(y) > 11.4; y++) {
    const a = latOf(y), c = latOf(y + 1), m = latOf(y + 0.5); worst = Math.max(worst, Math.abs((m - (a + c) / 2) * KM_LAT * s));
  }
  return worst;
}
try {
  await b.goto(URL0); await b.waitFor(`${W}.dataset.ready === 'true'`, 90000); await b.sleep(800);
  await b.waitFor(tilesSettled, 30000).catch(() => {});
  const s0 = await sw(`S.map.basemap()`);
  check("street tiles load from the provider (no refusals, no failures)", s0.active && s0.loaded > 0 && s0.refused === 0 && s0.failed === 0, s0);
  if (DIST) check("double-click build: page is file:// and uses the built-in key", (await b.evaluate("location.protocol")) === "file:" && s0.keyed === true, { protocol: await b.evaluate("location.protocol"), keyed: s0.keyed });
  check("status never exposes the key", !JSON.stringify(s0).includes("api_key") && Object.keys(s0).every((k) => k !== "key"), Object.keys(s0));
  check("attribution shown", await b.evaluate(`!${W}.querySelector('.sw-basemap-credit').hidden && ${W}.querySelector('.sw-basemap-credit').textContent.includes('OpenStreetMap')`));
  const shownLayers = await b.evaluate(`[...${W}.querySelectorAll('[data-layer]')].filter((c) => c.checked).map((c) => (c.click(), c.dataset.layer))`); await b.sleep(400); // fills only: markers would be sampled as "district colour"
  const audit = await sw(`S.map.audit()`);
  await sw(`S.map.setBasemapOn(false)`); await b.sleep(400);
  const auditOff = await sw(`S.map.audit()`);
  await sw(`S.map.setBasemapOn(true)`); await b.sleep(400);
  await b.evaluate(`[...${W}.querySelectorAll('[data-layer]')].forEach((c) => { if (${JSON.stringify("__L__")}.includes(c.dataset.layer)) c.click(); })`.replace('"__L__"', JSON.stringify(shownLayers))); await b.sleep(400);
  const sig = (a) => a.districts.map((d) => `${d.district}:${d.ok}`).join("|"), bad = audit.districts.filter((d) => d.ok === false);
  check("district colour audit unchanged by the street map (same result tiles on and off)", sig(audit) === sig(auditOff) && bad.length === 0 && audit.districts.filter((d) => d.ok).length >= 28, { okOn: audit.districts.filter((d) => d.ok).length, okOff: auditOff.districts.filter((d) => d.ok).length, bad: bad.map((d) => [d.district, d.actual]), diff: audit.districts.map((d, i) => [d, auditOff.districts[i]]).filter(([x, y]) => x.ok !== y.ok).map(([x, y]) => [x.district, x.ok, x.actual, y.ok, y.actual, y.reason]) });
  // zoom levels: state, district, city, street (px per km); Bengaluru centre and a district HQ
  const ZOOMS = [["state", null, 0], ["district", [15.35, 75.14], 4], ["city", [12.975, 77.605], 40], ["street", [12.9755, 77.6066], 420]];
  for (const [name, at, s] of ZOOMS) {
    if (at) await sw(`S.map.zoomTo(${at[0]}, ${at[1]}, ${s})`); else await sw(`S.map.fitAll()`);
    await b.sleep(500); await b.waitFor(tilesSettled, 30000).catch(() => {}); await b.sleep(300);
    const st = await sw(`S.map.basemap()`), v = await sw(`S.map.view()`), err = maxTileError(st.z, v.s);
    report.zooms.push({ name, pxPerKm: v.s, tileZoom: st.z, maxTileErrorPx: +err.toFixed(3) });
    check(`${name} zoom: tiles drawn at tile zoom ${st.z}; worst in-tile misalignment ${err.toFixed(2)} px`, st.active && st.loaded > 0 && (name === "state" ? err < 6 : err < 1), { z: st.z, s: v.s, err });
    await shot(`0${ZOOMS.findIndex((x) => x[0] === name) + 1}_${name}`);
  }
  // overlays unchanged by the base map: same markers at the same view with tiles on and off
  await sw(`S.map.zoomTo(12.975, 77.605, 40)`); await b.sleep(400);
  await b.evaluate(`${W}.querySelectorAll('[data-layer]').forEach((c) => { if (['chargers','candidates','portfolio','corridorGaps','underserved','kptcl'].includes(c.dataset.layer) && !c.checked) c.click(); })`); await b.sleep(600);
  const on = await sw(`S.map.stats()`);
  await sw(`S.map.setBasemapOn(false)`); await b.sleep(500);
  const off = await sw(`S.map.stats()`), sOff = await sw(`S.map.basemap()`);
  const marks = (o) => ["site", "cluster", "candidate", "planned", "corridorGap", "settlement", "kptcl"].map((k) => o[k] || 0).join(",");
  check("overlay markers identical with street map on and off (only base labels differ)", marks(on) === marks(off), { on: marks(on), off: marks(off) });
  check("toggle off: built-in base drawn (opaque Cloud background, town labels)", !sOff.on && !sOff.active && (await pixel(3, 3))[3] === 255 && off.labels >= on.labels, { labelsOn: on.labels, labelsOff: off.labels });
  await shot("05_city_builtin_base");
  await sw(`S.map.setBasemapOn(true)`); await b.sleep(500);
  check("toggle on again", (await sw(`S.map.basemap()`)).active);
  check("analytical canvas stays transparent where nothing is drawn (tiles show through)", (await pixel(3, 3))[3] < 255);
  // interactions over the tiles
  const hit = await sw(`S.map.firstHit('site') || S.map.firstHit('candidate') || S.map.firstHit('planned')`);
  if (hit) {
    const r = await b.evaluate(`(() => { const c = ${W}.querySelector('.sw-map canvas:not(.sw-basemap)').getBoundingClientRect(); return [c.left, c.top]; })()`);
    await b.send("Input.dispatchMouseEvent", { type: "mouseMoved", x: r[0] + hit.x, y: r[1] + hit.y }); await b.sleep(250);
    check("hover over a marker shows its tooltip above the street map", await b.evaluate(`!${W}.querySelector('[data-map-tip]').hidden`), hit.lines && hit.lines[0]);
  } else check("a marker in view for the hover test", false);
  check("zoom buttons and legend above the tiles", await b.evaluate(`(() => { const z = ${W}.querySelector('[data-zoom-in]').getBoundingClientRect(); const el = document.elementFromPoint(z.left + 5, z.top + 5); return !!el && !!el.closest('[data-zoom-in]'); })()`));
  await sw(`S.map.fitAll()`); await b.sleep(400);
  const cl = await sw(`S.map.firstHit('cluster')`);
  check("clusters still drawn at state zoom over tiles", !!cl);
  // Overview page: KPIs and the map snapshot (analytical canvas only: tiles cannot be exported from a canvas)
  const ov = await b.evaluate(`(() => { const k = document.querySelector('[data-snapshot-kpis]'), m = document.querySelector('[data-map-preview] img'); return { kpis: k ? k.children.length : 0, img: !!m && m.src.startsWith('data:image/png') && !(m.naturalWidth === 300 && m.naturalHeight === 150) && m.naturalWidth > 0, size: m ? [m.naturalWidth, m.naturalHeight] : null, asof: (document.querySelector('[data-snapshot-asof]') || {}).textContent }; })()`);
  check("Overview renders live KPIs and the workspace map snapshot", !!ov && ov.kpis >= 4 && ov.img, ov);
  await b.evaluate(`document.querySelector('#home').scrollIntoView({ block: 'start' })`); await b.sleep(400);
  writeFileSync(join(OUT, "08_overview.png"), Buffer.from((await b.send("Page.captureScreenshot", { format: "png" })).data, "base64")); report.screenshots.push("08_overview.png");
  // fallback: provider unreachable -> built-in base, note on the toggle
  await b.send("Network.enable", {}); await b.send("Network.setBlockedURLs", { urls: ["*stadiamaps.com*"] });
  await b.goto(URL0); await b.waitFor(`${W}.dataset.ready === 'true'`, 90000); await b.sleep(1500);
  await sw(`S.map.zoomTo(12.975, 77.605, 40)`); await b.sleep(2500);
  const sb = await sw(`S.map.basemap()`);
  check("provider blocked: falls back to the built-in base with a note", !sb.active && sb.failed >= 4 && (await pixel(3, 3))[3] === 255 && (await b.evaluate(`${W}.querySelector('.is-basemap-unavailable') !== null`)), sb);
  await shot("06_fallback_provider_blocked");
  await b.send("Network.setBlockedURLs", { urls: [] });
  if (DIST) { // a folder built without a key, opened from disk: tiles are skipped (never requested) and the built-in base shows
    const inj = await b.send("Page.addScriptToEvaluateOnNewDocument", { source: "Object.defineProperty(window, 'EVINFRA_BASEMAP_CONFIG', { get() { return undefined; }, set() {}, configurable: false });" });
    await b.goto(URL0); await b.waitFor(`${W}.dataset.ready === 'true'`, 90000); await b.sleep(1200);
    const sk = await sw(`S.map.basemap()`);
    check("file:// without a key: tiles skipped, built-in base, toggle explains", sk.skipped === "file_without_key" && sk.requested === 0 && !sk.active && (await pixel(3, 3))[3] === 255 && (await b.evaluate(`${W}.querySelector('.is-basemap-unavailable') !== null`)), sk);
    await shot("06b_fallback_file_without_key");
    await b.send("Page.removeScriptToEvaluateOnNewDocument", { identifier: inj.identifier });
  }
  await b.goto(URL0); await b.waitFor(`${W}.dataset.ready === 'true'`, 90000); await b.sleep(800);
  await sw(`S.map.zoomTo(12.975, 77.605, 40)`); await b.sleep(400); await b.waitFor(tilesSettled, 30000).catch(() => {});
} catch (err) { check("QA run completed", false, String(err && err.stack || err)); }
for (const [w, h] of [[1024, 900], [390, 844]]) {
  try {
    await b.send("Emulation.setDeviceMetricsOverride", { width: w, height: h, deviceScaleFactor: w < 500 ? 2 : 1, mobile: w < 500 }); await b.sleep(900);
    await sw(`S.map.zoomTo(12.975, 77.605, 40)`); await b.sleep(400); await b.waitFor(tilesSettled, 30000).catch(() => {}); await b.sleep(300);
    const st = await sw(`S.map.basemap()`), ov = await b.evaluate(`document.documentElement.scrollWidth - innerWidth`);
    check(`${w} px: tiles drawn, no street-map checkbox, no page overflow`, st.active && ov <= 1 && (await b.evaluate(`${W}.querySelector('[data-basemap-toggle], .sw-basemap-toggle') === null`)), { z: st.z, ov });
    await shot(`07_city_${w}`);
  } catch (err) { check(`${w} px run`, false, String(err)); }
}
report.errors = b.errors.filter((e) => !/favicon\.ico|basemap_config\.js|ERR_BLOCKED_BY_CLIENT|stadiamaps\.com/.test(e)); // blocked tiles are induced by the fallback test
check("no console errors", report.errors.length === 0, report.errors.slice(0, 3));
report.passed = report.checks.filter((c) => c.ok).length; report.failed = report.checks.filter((c) => !c.ok).length; report.finished = new Date().toISOString();
writeFileSync(join(OUT, "qa_basemap.json"), JSON.stringify(report, null, 1));
console.log(`\n${report.passed} passed, ${report.failed} failed · ${OUT}`);
await b.close(); srv.kill(); process.exit(report.failed ? 1 : 0);
