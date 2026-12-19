// Overhaul Portion 2 browser QA: six-tile Impact tab, map improvements, planning views, tables and district budget planning.
//   node scripts/qa_portion2.mjs   -> outputs/overhaul/portion2/qa_portion2.json + screenshots
import { mkdirSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { launch, startServer } from "./cdp.mjs";

const ROOT = new URL("..", import.meta.url).pathname.replace(/^\/([A-Za-z]:)/, "$1");
process.chdir(ROOT);
const OUT = join(ROOT, "outputs", "overhaul", "portion2");
mkdirSync(OUT, { recursive: true });
const PORT = 8791, report = { started: new Date().toISOString(), checks: [], screenshots: [] };
const check = (name, ok, detail) => { report.checks.push({ name, ok: !!ok, detail }); console.log(`${ok ? "PASS" : "FAIL"} ${name}${detail !== undefined ? ` · ${typeof detail === "string" ? detail.slice(0, 220) : JSON.stringify(detail).slice(0, 220)}` : ""}`); };
const srv = await startServer(PORT);
let b = await launch({ port: 9361, width: 1440, height: 1000 });
const W = "document.querySelector('#scenario-workspace')";
const sw = (expr) => b.evaluate(`(() => { const r = ${W}; const S = r.__sw; return (${expr}); })()`);
async function settle() { await b.sleep(80); let last = -1; for (let i = 0; i < 200; i++) { const s = await b.evaluate(`[${W}.querySelector('.sw-busy').hidden, ${W}.dataset.recalcCount || '0']`); if (s[0] && s[1] === last) return; last = s[1]; await b.sleep(120); } }
async function shot(name, selector) {
  if (selector) { await b.evaluate(`document.querySelector(${JSON.stringify(selector)}).scrollIntoView({ block: 'start' }); window.scrollBy(0, -64)`); await b.sleep(300); }
  writeFileSync(join(OUT, `${name}.png`), Buffer.from((await b.send("Page.captureScreenshot", { format: "png" })).data, "base64")); report.screenshots.push(`${name}.png`);
}
const tile = (id) => `${W}.querySelector('[data-tile="${id}"]')`;
try {
  await b.goto(`http://127.0.0.1:${PORT}/index.html`); await b.waitFor(`${W}.dataset.ready === 'true'`, 90000); await b.sleep(1200);
  // ---------- Impact tiles present, values equal engine outputs
  const tiles = await b.evaluate(`[...${W}.querySelectorAll('[data-tile]')].map((t) => t.dataset.tile)`);
  check("six Impact tiles T1-T6", JSON.stringify(tiles) === JSON.stringify(["t1", "t2", "t3", "t4", "t5", "t6"]), tiles);
  const verdict = await b.evaluate(`${W}.querySelector('[data-verdict]').textContent`);
  check("T1 verdict: modelled/unvalidated, not approved, commissioning conditional", verdict.startsWith("Modelled, unvalidated") && verdict.includes("not approved") && verdict.includes("If sanctioned") && !/operational/i.test(verdict), verdict);
  const facts = await sw(`(() => { const o = S.state.out, im = o.impact, m = o.planner.measures; return { sites: m.sites, people: m.peopleReached, hz: im.coverage.highway.after, town: im.coverage.town.after, pp: im.coverage.people.after }; })()`);
  check("T1 verdict numbers equal engine outputs", verdict.includes(facts.sites.toLocaleString("en-IN")) && verdict.includes(Math.round(facts.people).toLocaleString("en-IN")), facts);
  check("T1 status chip is Current after load", (await b.evaluate(`${W}.querySelector('[data-impact-status]').dataset.impactStatus`)) === "current");
  const t4rows = await b.evaluate(`[...${W}.querySelectorAll('[data-coverage-row]')].map((r) => r.querySelector('.it-row-l span').textContent)`);
  const pc = (x) => `${(100 * x).toLocaleString("en-IN", { minimumFractionDigits: 1, maximumFractionDigits: 1 })}%`;
  check("T4 rows equal E3 after-plan values", t4rows[0].endsWith(pc(facts.hz)) && t4rows[1].endsWith(pc(facts.town)) && t4rows[2].endsWith(pc(facts.pp)), t4rows);
  const t5 = await b.evaluate(`${W}.querySelector('[data-unit-summary]').textContent`);
  check("T5 summary and model-derived label", t5.includes("planning date") && (await b.evaluate(`${tile("t5")}.textContent.includes('not statutory or official deadlines')`)), t5);
  check("T3 persistent unvalidated badge; no class split shown", await b.evaluate(`${tile("t3")}.querySelector('.it-badge-model').textContent.startsWith('Modelled · unvalidated')`));
  await shot("01_impact_panel", "#scenario-workspace .sw-right");
  // ---------- interactions: hover, keyboard, tap pin, table toggle
  await b.evaluate(`${tile("t2")}.querySelector('.it-hit').focus()`); await b.sleep(100);
  await b.send("Input.dispatchKeyEvent", { type: "keyDown", key: "ArrowLeft", code: "ArrowLeft", windowsVirtualKeyCode: 37 }); await b.sleep(150);
  const tipK = await b.evaluate(`(() => { const t = ${W}.querySelector('.it-tip'); return t.hidden ? '' : t.textContent; })()`);
  check("T2 keyboard: arrow keys move the month and show its details", /\d{4}-\d{2}/.test(tipK) && tipK.includes("Cars"), tipK);
  const yr = await b.evaluate(`(() => { const p = ${tile("t3")}.querySelector('[data-year="2028-12"]'); p.dispatchEvent(new MouseEvent('click', { bubbles: true })); return ${W}.querySelector('.it-tip').textContent; })()`);
  check("T3 tap/click pins the year with gap and unit-sum details", yr.includes("2028-12") && (yr.includes("shortfall") || yr.includes("Headroom")) && yr.includes("Unit-sum"), yr);
  await shot("02_t3_pinned_year", "[data-tile='t3']");
  await b.evaluate(`${tile("t6")}.querySelector('[data-table-toggle]').click()`); await b.sleep(150);
  check("table toggle shows the tile's data as a table", await b.evaluate(`${tile("t6")}.querySelectorAll('.it-table tbody tr').length >= 6`));
  // T4 row click shows the gap layer on the map
  await b.evaluate(`${tile("t4")}.querySelector('[data-coverage-row="highway"]').dispatchEvent(new MouseEvent('click', { bubbles: true }))`); await b.sleep(300);
  check("T4 row click turns on the matching map layer", await sw(`S.state.layers.corridorGaps === true`));
  // E10a reruns appear in T6
  await b.waitFor(`${tile("t6")}.querySelectorAll('.it-rerun').length >= 3`, 20000).catch(() => {});
  const reruns = await b.evaluate(`${tile("t6")}.querySelectorAll('.it-rerun').length`);
  check("T6 shows budget reruns (E10a) separately from the selection-order curve", reruns >= 3, reruns);
  // ---------- parameter dependencies
  const t2a = await b.evaluate(`${tile("t2")}.querySelector('svg').innerHTML.length`), t4a = await b.evaluate(`[...${W}.querySelectorAll('[data-coverage-row]')].map((r) => r.textContent).join('|')`);
  await sw(`S.setParam('demand.adoption', 2)`); await settle(); await b.sleep(300);
  const t4b = await b.evaluate(`[...${W}.querySelectorAll('[data-coverage-row]')].map((r) => r.textContent).join('|')`);
  check("adoption change: T4 coverage unchanged (planner places sites for coverage)", t4a === t4b);
  const ch = await b.evaluate(`${W}.querySelector('[data-change-vs-comparison]')?.textContent || ''`);
  check("comparison change line appears with desirability colours", ch.includes("Extra fast chargers needed") || ch.includes("Units in urgent"), ch);
  await sw(`S.setParam('demand.adoption', 1)`); await settle();
  await sw(`S.setParam('delivery.lead', 12)`); await settle(); await b.sleep(300);
  const v12 = await b.evaluate(`${W}.querySelector('[data-verdict]').textContent`);
  check("lead time moves the T3 commissioning step and T1 verdict", v12.includes("12-month lead time") && v12.includes("2027-12"), v12.slice(150, 330));
  await sw(`S.setParam('delivery.lead', 24)`); await settle();
  await sw(`S.setParam('plan.budget', 10000)`); await settle(); await b.sleep(400);
  const ghost = await b.evaluate(`${W}.querySelectorAll('[data-tile] .it-ghost').length`);
  check("budget change: comparison ghosts drawn in the tiles", ghost >= 2, ghost);
  await shot("03_impact_vs_comparison", "#scenario-workspace .sw-right");
  await sw(`S.setParam('plan.budget', 5000)`); await settle();
  // ---------- stale and failed states
  await sw(`(() => { S.setParam('demand.weighting', 'bogus_weighting'); return true; })()`);
  const upd = await b.evaluate(`${W}.querySelector('[data-impact-status]').dataset.impactStatus`);
  await b.sleep(1500);
  const fail = await b.evaluate(`${W}.querySelector('[data-impact-status]').dataset.impactStatus`);
  check("pending recalculation shows Updating; a failure shows Failed (figures for the previous setting)", upd === "updating" && fail === "failed", { upd, fail });
  await sw(`S.setParam('demand.weighting', S.defaults['demand.weighting'])`); await settle();
  check("recovers to Current", (await b.evaluate(`${W}.querySelector('[data-impact-status]').dataset.impactStatus`)) === "current");
  // ---------- analyst mode and expanded Impact
  await b.evaluate(`${W}.querySelector('[data-action="analyst-mode"]').click()`); await b.sleep(400);
  check("analyst mode adds layers inside tiles (no new tiles)", (await b.evaluate(`${W}.querySelectorAll('.it-analyst').length`)) === 6 && (await b.evaluate(`${W}.querySelectorAll('[data-tile]').length`)) === 6);
  await b.evaluate(`${W}.querySelector('[data-action="sensitivity-bracket"]').click()`); await b.waitFor(`${tile("t3")}.querySelector('.it-sens table')`, 30000);
  check("E10b sensitivity bracket computed on demand", await b.evaluate(`${tile("t3")}.querySelector('.it-sens').textContent.includes('ranges')`));
  await b.evaluate(`${W}.querySelector('[data-action="expand-impact"]').click()`); await b.sleep(500);
  await shot("04_impact_expanded_analyst");
  await b.evaluate(`${W}.querySelector('[data-action="expand-impact"]').click()`); await b.evaluate(`${W}.querySelector('[data-action="analyst-mode"]').click()`); await b.sleep(300);
  // ---------- map improvements
  await sw(`(() => { S.map.fitAll(); return true; })()`); await b.sleep(400);
  await b.evaluate(`(() => { const s = ${W}.querySelector('[data-view-select]'); s.value = 'custom'; s.dispatchEvent(new Event('change', { bubbles: true })); ${W}.querySelectorAll('.sw-layers input').forEach((i) => { if (i.checked !== (i.dataset.layer === 'chargers')) i.click(); }); })()`); await b.sleep(400);
  const st0 = await sw(`S.map.stats()`);
  check("state zoom: chargers drawn as clusters", (st0.cluster || 0) > 0 && !(st0.site), st0);
  const legend = await b.evaluate(`${W}.querySelector('.sw-legend').textContent`);
  check("legend lists only visible layers and explains clusters", legend.includes("Cluster of listed sites") && !legend.includes("KPTCL"), legend.slice(0, 160));
  await shot("05_map_clusters", "#scenario-workspace .sw-center");
  await sw(`(() => { const m = S.state.out.planner.sites[0]; S.map.fitPoint(m.lat, m.lon, 8); return true; })()`); await b.sleep(600);
  const st1 = await sw(`S.map.stats()`);
  check("zoomed in: individual listed sites replace clusters", (st1.site || 0) > 0 && !(st1.cluster), st1);
  check("map labels drawn (districts, towns or highways)", (st1.labels || 0) > 0 || (st0.labels || 0) > 0, { st0: st0.labels, st1: st1.labels });
  const legendClasses = await sw(`(() => { S.state.metric = 'demandCar'; S.map.render({ view: 'custom', out: S.state.out, cmp: S.state.cmpOut, metric: 'demandCar', layers: S.state.layers, selection: null, params: S.state.params }); return document.querySelector('#scenario-workspace .sw-legend').textContent; })()`);
  check("quantile classes with unit counts; car demand kept separate from 2W/3W", legendClasses.includes("cars") && legendClasses.includes("units)") && legendClasses.includes("quantile"), legendClasses.slice(0, 200));
  // dynamic single points of failure
  const c0 = await sw(`S.map.criticalSites().length`), first = await sw(`S.map.criticalSites()[0].site_id`);
  await sw(`(() => { S.setParam('supply.editsOn', true); S.setParam('supply.edits', { removed: [S.map.criticalSites()[0].site_id], upgraded: [], added: [] }); return 1; })()`); await settle();
  const after = await sw(`S.map.criticalSites().map((c) => c.site_id)`);
  check("single points of failure recomputed after removing a charger", c0 > 0 && !after.includes(first), { c0, first, now: after.length });
  await sw(`S.setParam('supply.edits', { removed: [], upgraded: [], added: [] })`); await settle();
  // hover priority: planned site wins over candidate when both are under the pointer
  await sw(`(() => { S.state.layers.candidates = true; S.state.layers.portfolio = true; S.map.render({ view: 'custom', out: S.state.out, cmp: S.state.cmpOut, metric: S.state.metric, layers: S.state.layers, selection: null, params: S.state.params }); return true; })()`);
  const ph = await sw(`S.map.firstHit('planned')`);
  if (ph) { await b.evaluate(`(() => { const c = ${W}.querySelector('.sw-map canvas'), r = c.getBoundingClientRect(); c.dispatchEvent(new PointerEvent('pointermove', { clientX: r.left + ${ph.x}, clientY: r.top + ${ph.y}, pointerType: 'mouse', bubbles: true })); })()`); await b.sleep(150); }
  const tipTxt = await b.evaluate(`${W}.querySelector('.sw-tip').textContent`);
  check("hover priority: planned-site tooltip wins over the candidate under it", tipTxt.startsWith("#"), tipTxt.slice(0, 80));
  // ---------- planning views
  for (const v of ["highway", "plan", "eligibility", "feasibility", "district"]) {
    await b.evaluate(`(() => { const s = ${W}.querySelector('[data-view-select]'); s.value = '${v}'; s.dispatchEvent(new Event('change', { bubbles: true })); })()`); await b.sleep(600);
    const st = await sw(`S.map.stats()`); const want = { highway: "corridorGap", plan: "settlement", eligibility: "candidate", feasibility: "kptcl", district: "planned" }[v];
    check(`view ${v}: expected layer drawn`, (st[want] || 0) > 0, st);
    await shot(`06_view_${v}`, "#scenario-workspace .sw-center");
  }
  const dimmed = await sw(`S.state.selection && S.state.selection.type === 'unit'`);
  check("district-scoped view focuses one unit (others dimmed)", dimmed);
  // ---------- tables: highways, district budget (with a cap), sortable units, portfolio summaries
  await b.evaluate(`${W}.querySelector('[data-sw-nav="geography"]').click(); ${W}.querySelector('[data-tab="highways"]').click()`); await b.sleep(300);
  const hw = await b.evaluate(`${W}.querySelectorAll('.sw-tab-body tbody tr').length`);
  check("Highways table lists corridors with gaps", hw > 100, hw);
  await shot("07_highways_table", "#scenario-workspace .sw-tab-body");
  await b.evaluate(`${W}.querySelector('[data-sw-nav="geography"]').click(); ${W}.querySelector('[data-tab="budget"]').click()`); await b.sleep(300);
  const bu = await sw(`S.M.units.findIndex((u) => u.name === 'Bengaluru Urban')`), cost0 = await sw(`S.state.out.planner.perUnit[${bu}].cost`);
  await b.evaluate(`(() => { const i = ${W}.querySelector('[data-unit-cap="${bu}"]'); i.value = '200'; i.dispatchEvent(new Event('change', { bubbles: true })); })()`); await settle(); await b.sleep(300);
  const cost1 = await sw(`S.state.out.planner.perUnit[${bu}].cost`);
  check("district budget cap redistributes the plan (Bengaluru Urban ≤ ₹200 lakh new-site spend)", cost1 < cost0 && cost1 <= 200 + (await sw(`S.state.out.planner.sites.filter((s) => s.unit === ${bu} && s.role !== 'planner').reduce((t, s) => t + s.cost.public, 0)`)) + 1e-6, { cost0, cost1 });
  await shot("08_district_budget", "#scenario-workspace .sw-tab-body");
  await sw(`S.setParam('plan.unitCaps', {})`); await settle();
  await b.evaluate(`${W}.querySelector('[data-sw-nav="geography"]').click(); ${W}.querySelector('[data-tab="units"]').click()`); await b.sleep(300);
  await b.evaluate(`(() => { const s = ${W}.querySelector('[data-filter="unit-sort"]'); s.value = 'spend'; s.dispatchEvent(new Event('change', { bubbles: true })); })()`); await b.sleep(300);
  const firstUnit = await b.evaluate(`${W}.querySelector('.sw-tab-body tbody tr td:nth-child(3)').textContent`);
  const topSpend = await sw(`S.M.units[S.state.out.planner.perUnit.map((p, i) => [p.cost, i]).sort((a, b) => b[0] - a[0])[0][1]].name`);
  check("district units sortable (by planned spend) with rank and reason columns", firstUnit === topSpend && (await b.evaluate(`${W}.querySelector('.sw-tab-body thead').textContent.includes('Priority reason')`)), { firstUnit, topSpend });
  await b.evaluate(`${W}.querySelector('[data-sw-nav="portfolio"]').click(); ${W}.querySelector('[data-tab="sites"]').click()`); await b.sleep(300);
  check("portfolio: eligibility, readiness and sites in/out summaries", await b.evaluate(`!!${W}.querySelector('[data-eligibility-summary]') && !!${W}.querySelector('[data-readiness-summary]') && !!${W}.querySelector('[data-sites-in-out]')`));
} catch (err) { check("QA run completed", false, String(err && err.stack || err)); }
// ---------- responsive: tablet and mobile
for (const [w, h] of [[1024, 900], [390, 844]]) {
  try {
    await b.send("Emulation.setDeviceMetricsOverride", { width: w, height: h, deviceScaleFactor: 1, mobile: w < 500 }); await b.sleep(700);
    const ov = await b.evaluate(`document.documentElement.scrollWidth - innerWidth`);
    check(`${w} px: no horizontal page overflow; tiles render`, ov <= 1 && (await b.evaluate(`${W}.querySelectorAll('[data-tile]').length`)) === 6, ov);
    await shot(`09_impact_${w}`, "#scenario-workspace .sw-right");
  } catch (err) { check(`${w} px run`, false, String(err)); }
}
report.errors = b.errors.filter((e) => !/favicon\.ico|basemap_config\.js/.test(e) && !/bogus_weighting/.test(e)); // the induced engine failure is expected
check("no console errors", report.errors.length === 0, report.errors.slice(0, 3));
report.passed = report.checks.filter((c) => c.ok).length; report.failed = report.checks.filter((c) => !c.ok).length; report.finished = new Date().toISOString();
writeFileSync(join(OUT, "qa_portion2.json"), JSON.stringify(report, null, 1));
console.log(`\n${report.passed} passed, ${report.failed} failed · ${OUT}`);
await b.close(); srv.kill(); process.exit(report.failed ? 1 : 0);
