// Overhaul Portion 1 browser QA: portal restructure, Overview snapshot, Evidence & Data relocation, workspace
// supporting sections (portfolio, district units, history, saved plans, advanced validation, operator economics),
// infrastructure states, map fixes (hover, pinch, overlay, expanded map, change summary) and stale/failed states.
//   node scripts/qa_portion1.mjs   -> outputs/overhaul/portion1/qa_portion1.json + screenshots
import { mkdirSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { launch, startServer } from "./cdp.mjs";

const ROOT = new URL("..", import.meta.url).pathname.replace(/^\/([A-Za-z]:)/, "$1");
process.chdir(ROOT);
const OUT = join(ROOT, "outputs", "overhaul", "portion1");
mkdirSync(OUT, { recursive: true });
const PORT = 8781;
const report = { started: new Date().toISOString(), checks: [], screenshots: [], errors: [] };
const check = (name, ok, detail) => { report.checks.push({ name, ok: !!ok, detail }); console.log(`${ok ? "PASS" : "FAIL"} ${name}${detail !== undefined ? ` · ${typeof detail === "string" ? detail : JSON.stringify(detail)}` : ""}`); };

const srv = await startServer(PORT);
let b = await launch({ port: 9349, width: 1440, height: 1000 });
const W = "document.querySelector('#scenario-workspace')";
const sw = (expr) => b.evaluate(`(() => { const r = ${W}; const S = r.__sw; return (${expr}); })()`);
async function settle() {
  await b.sleep(80); let last = -1;
  for (let i = 0; i < 200; i++) { const s = await b.evaluate(`(() => { const r = ${W}; return [r.querySelector('.sw-busy').hidden, r.dataset.recalcCount || '0']; })()`); if (s[0] && s[1] === last) return; last = s[1]; await b.sleep(120); }
}
async function shotEl(name, selector, pad = 0) {
  // in-viewport capture only: capturing beyond the viewport re-lays out the page (100vw, sticky header) and distorts it
  await b.evaluate(`document.querySelector(${JSON.stringify(selector)}).scrollIntoView({ block: 'start' }); window.scrollBy(0, -64)`); await b.sleep(300);
  const r = await b.evaluate(`(() => { const e = document.querySelector(${JSON.stringify(selector)}).getBoundingClientRect(); const y = Math.max(0, e.top - ${pad}); return { x: Math.max(0, e.left - ${pad}), y: y + scrollY, width: Math.min(innerWidth, e.width + 2 * ${pad}), height: Math.min(e.height + 2 * ${pad}, innerHeight - y) }; })()`);
  const data = (await b.send("Page.captureScreenshot", { format: "png", clip: { ...r, scale: 1 }, captureBeyondViewport: false })).data;
  writeFileSync(join(OUT, `${name}.png`), Buffer.from(data, "base64")); report.screenshots.push(`${name}.png`);
}
async function shotView(name) { writeFileSync(join(OUT, `${name}.png`), await b.screenshot()); report.screenshots.push(`${name}.png`); }

try {
  await b.goto(`http://127.0.0.1:${PORT}/index.html`);
  await b.waitFor(`${W}.dataset.ready === 'true'`, 60000);
  await b.waitFor(`document.querySelector('[data-snapshot-kpis] .ds-kpi') !== null`, 20000);
  await b.sleep(600);

  // ---------- portal structure
  const sections = await b.evaluate(`[...document.querySelectorAll('main > section')].map((s) => s.id || s.className)`);
  check("page order: overview, listed to usable, workspace, evidence & data, scale-up, call to action, FAQ", JSON.stringify(sections) === JSON.stringify(["home", "listed-to-usable", "scenario-workspace", "evidence-data", "scale-up", "plan-cta", "faq"]), sections);
  const removed = await b.evaluate(`['platform','approach','modules','workspace','bee-map-module','site-selection-module','prediction-engine-module','financial-model-module','demand-chart','gap-concentration','charging-map-frame'].filter((id) => document.getElementById(id))`);
  check("removed sections are gone", removed.length === 0, removed);
  const kept = await b.evaluate(`['evidence-module','demand-module','demand-rto-rows','gap-quality','gap-district-rows','gap-record-rows','data-quality-module'].filter((id) => !document.getElementById(id))`);
  check("relocated Evidence & Data parts present", kept.length === 0, kept);
  const navLinks = await b.evaluate(`[...document.querySelectorAll('#site-nav a')].map((a) => a.getAttribute('href'))`);
  check("navigation targets exist", await b.evaluate(`[...document.querySelectorAll('#site-nav a')].every((a) => document.querySelector(a.getAttribute('href')))`), navLinks);

  // ---------- overview snapshot = engine baseline
  const snap = await b.evaluate(`[...document.querySelectorAll('[data-snapshot-kpis] .ds-kpi')].map((k) => [k.querySelector('span').textContent, k.querySelector('b').textContent])`);
  const base = await sw(`(() => { const o = S.engine.run(S.defaults).out; return { fleet: o.fleet.nowFleet.reduce((a, x) => a + x, 0), listed: o.supply.pub.length, comp: o.corridorGap.compliant, norm: o.statewide.norm }; })()`);
  const fmtIN = (v, d = 0) => v.toLocaleString("en-IN", { maximumFractionDigits: d, minimumFractionDigits: d });
  check("overview KPIs equal the engine baseline", snap.length === 4 && snap[0][1] === fmtIN(base.fleet) && snap[1][1] === fmtIN(base.listed) && snap[2][1].startsWith(fmtIN(100 * base.comp, 1)) && snap[3][1].startsWith(fmtIN(base.norm)), { snap, base });
  const alerts = await b.evaluate(`document.querySelectorAll('[data-snapshot-alerts] li').length`);
  check("data freshness and alerts shown", alerts >= 4 && (await b.evaluate(`document.querySelector('[data-snapshot-freshness]').textContent.includes('registrations through')`)), alerts);
  const preview = await b.evaluate(`(() => { const i = document.querySelector('[data-map-preview] img'); return i ? i.naturalWidth : 0; })()`);
  check("map preview is a snapshot of the live workspace map", preview > 100, preview);
  await shotView("01_overview_desktop");
  await shotEl("02_overview_previews", "#overview-previews");

  // ---------- design tokens applied (no green identity)
  const colours = await b.evaluate(`(() => { const cs = (s, p) => getComputedStyle(document.querySelector(s))[p]; return { header: cs('.site-header', 'backgroundColor'), primary: cs('.hero .button-primary', 'backgroundColor'), body: cs('body', 'backgroundColor'), swPrimary: cs('#scenario-workspace .sw-phase-nav .sw-btn-primary', 'backgroundColor') }; })()`);
  // 14 Dec 2026 (user request): every button uses the Uiverse pill (Cloud at rest, Cobalt-700 fill on hover), primaries included
  check("design tokens: Graphite top bar, Cloud pill buttons, Cloud page", colours.header === "rgb(29, 43, 61)" && colours.primary === "rgb(245, 247, 250)" && colours.body === "rgb(245, 247, 250)" && colours.swPrimary === "rgb(245, 247, 250)", colours);

  // ---------- Evidence & Data loaded
  await b.waitFor(`document.querySelectorAll('#demand-rto-rows tr').length > 0 && document.querySelectorAll('#gap-district-rows tr').length > 0 && !document.querySelector('[data-quality-host] .module-load-note')`, 30000);
  const ev = await b.evaluate(`({ sources: document.querySelectorAll('#evidence-list > *').length, rto: document.querySelectorAll('#demand-rto-rows tr').length, quality: document.querySelector('#gap-quality').children.length, districts: document.querySelectorAll('#gap-district-rows tr').length, dq: document.querySelector('[data-quality-host]').textContent.includes('WorldPop') })`);
  check("Evidence & Data: catalogue, RTO comparison, completeness, district coverage, input quality", ev.sources > 0 && ev.rto > 0 && ev.quality > 0 && ev.districts === 30 && ev.dq, ev);
  await shotEl("03_evidence_data", "#evidence-data");

  // ---------- workspace: tabs, panels, states
  const tabs = await b.evaluate(`[...${W}.querySelectorAll('.sw-nav > button')].map((t) => t.textContent)`);
  check("one workspace navigation above the map: seven sibling views, removed tabs stay removed", tabs.join("|") === "Portfolio|Geographic distribution|Financial plan|Compare plans|Saved plans|Decision file|Intelligence lookup" && !tabs.some((t) => /history|validation|register/i.test(t)), tabs);
  // Portion 2: the four infrastructure states live in Impact tile T4 (sites) and T3 (no-new-build capacity bars)
  const states = (await b.evaluate(`(${W}.querySelector('[data-site-states]') || { dataset: {} }).getAttribute ? ${W}.querySelector('[data-site-states]').getAttribute('data-site-states') : ''`)).split('|').map(Number);
  const st0 = await sw(`(() => { const o = S.state.out; return { cur: o.supply.car.length, norm: o.statewide.norm, plan: o.planner.measures.sites }; })()`);
  check("infrastructure states (T4): current = forecast (no new build), required = current + norm, planned = current + sites",
    states.length === 4 && states[0] === st0.cur && states[1] === st0.cur && states[2] === st0.cur + st0.norm && states[3] === st0.cur + st0.plan, { states, st0 });
  await shotEl("04_workspace", "#scenario-workspace");

  // portfolio: search, filter, sort, CSV, locate on map
  const all = await sw(`S.state.out.planner.sites.length`);
  await b.evaluate(`(() => { const s = ${W}.querySelector('[data-filter="role"]'); s.value = 'redundancy'; s.dispatchEvent(new Event('change', { bubbles: true })); })()`); await b.sleep(150);
  const red = await b.evaluate(`${W}.querySelector('[data-site-count]').textContent`);
  const redN = await sw(`S.state.out.planner.redundancy.count`);
  check("portfolio role filter", red.startsWith(`${redN} of ${fmtIN(all)}`), red);
  await b.evaluate(`(() => { const s = ${W}.querySelector('[data-filter="role"]'); s.value = ''; s.dispatchEvent(new Event('change', { bubbles: true })); const t = ${W}.querySelector('[data-filter="sort"]'); t.value = 'cost'; t.dispatchEvent(new Event('change', { bubbles: true })); })()`); await b.sleep(150);
  const sorted = await sw(`(() => { const l = S.filteredSites(); return l.every((s, i) => i === 0 || l[i - 1].cost.public >= s.cost.public); })()`);
  check("portfolio sort by public cost", sorted);
  await b.evaluate(`(() => { const i = ${W}.querySelector('[data-site-search]'); i.value = 'bus'; i.dispatchEvent(new Event('input', { bubbles: true })); })()`); await b.sleep(500);
  const searched = await sw(`S.filteredSites().every((s) => [s.name, s.id, s.kind, s.unit >= 0 ? S.M.units[s.unit].name : ''].join(' ').toLowerCase().includes('bus'))`);
  check("portfolio search", searched);
  const csv = await sw(`S.sitesCSV().split('\\n')`);
  check("portfolio CSV export has every site", csv.length === all + 2 && csv[1].startsWith("rank,candidate_id"), csv.length);
  await b.waitFor(`${W}.querySelector('.sw-table tbody td:last-child') && !${W}.querySelector('.sw-table tbody td:last-child').textContent.includes('loading')`, 15000);
  await shotEl("05_portfolio_filters", "#scenario-workspace .sw-tab-body");
  await b.evaluate(`(() => { const i = ${W}.querySelector('[data-site-search]'); i.value = ''; i.dispatchEvent(new Event('input', { bubbles: true })); })()`); await b.sleep(400);
  await b.evaluate(`${W}.querySelector('.sw-tab-body .sw-table tbody tr').click()`); await b.sleep(500);
  const sel = await sw(`S.state.selection && S.state.selection.type`);
  check("selecting a portfolio row locates the site", sel === "planned", sel);

  // district units: flags, filter, compare
  await b.evaluate(`${W}.querySelector('[data-sw-nav="geography"]').click(); ${W}.querySelector('[data-tab="units"]').click()`); await b.sleep(300);
  await b.waitFor(`![...${W}.querySelectorAll('.sw-tab-body td')].some((t) => t.textContent === 'loading')`, 15000);
  const sev = await b.evaluate(`${W}.querySelectorAll('.sw-tab-body .sw-sev').length`);
  check("district units show gap-register severities (static)", sev >= 29 * 5 - 5, sev);
  await b.evaluate(`(() => { const c = ${W}.querySelectorAll('[data-compare-unit]'); c[0].click(); })()`); await b.sleep(150);
  await b.evaluate(`(() => { const c = ${W}.querySelectorAll('[data-compare-unit]'); c[3].click(); })()`); await b.sleep(150);
  const cmpCols = await b.evaluate(`${W}.querySelector('[data-unit-compare] thead').querySelectorAll('th').length`);
  check("district comparison side by side", cmpCols === 3, cmpCols);
  await b.evaluate(`(() => { const c = ${W}.querySelector('[data-filter="flagged"]'); c.click(); })()`); await b.sleep(200);
  const flagged = await b.evaluate(`${W}.querySelector('[data-unit-count]').textContent`);
  check("flagged-units filter", /^\d+ of 29/.test(flagged) && !flagged.startsWith("29 of"), flagged);
  await shotEl("06_district_units", "#scenario-workspace .sw-tab-body");
  await b.evaluate(`(() => { const c = ${W}.querySelector('[data-filter="flagged"]'); c.click(); ${W}.querySelector('[data-sw-nav="portfolio"]').click(); ${W}.querySelector('[data-tab="sites"]').click(); })()`); await b.sleep(200);

  // saved plans: save, import (validation), vintage warning
  await b.evaluate(`${W}.querySelector('[data-action="panel-plans"]').click()`); await b.sleep(150);
  await b.evaluate(`(() => { const r = ${W}; r.querySelector('#sw-panel-plans input[type=text]').value = 'QA plan'; r.querySelector('#sw-panel-plans [data-action="save"]').click(); })()`); await b.sleep(400);
  const saved = await sw(`S.state.scenarios.map((s) => [s.name, !!s.econ])`);
  check("save plan stores parameters and economics preset", saved.some(([n, e]) => n === "QA plan" && e), saved);
  const imp = await sw(`(() => { const r = S.parsePlan({ name: 'Imported', vintage: '2025-01 · config old', params: { 'plan.budget': 2500, 'bogus.param': 1, 'demand.adoption': 'x' } }); return { n: Object.keys(r.plan.params).length, ignored: r.ignored, bad: r.bad }; })()`);
  check("JSON import keeps known, type-valid parameters only", imp.n === 1 && imp.ignored.includes("bogus.param") && imp.bad.includes("demand.adoption"), imp);
  const badJson = await sw(`S.parsePlan({ nope: 1 }).error`);
  check("JSON import rejects files without params", !!badJson, badJson);
  await sw(`(() => { const r = S.parsePlan({ name: 'Old data plan', vintage: '2024-01 · config 0000000000', params: { 'plan.budget': 2500 } }); S.state.scenarios.push(r.plan); return true; })()`);
  await b.evaluate(`(() => { const btn = ${W}.querySelector('[data-action="panel-plans"]'); btn.click(); btn.click(); })()`); await b.sleep(200);
  const older = await b.evaluate(`${W}.querySelector('#sw-panel-plans').textContent.includes('older data')`);
  check("older-vintage plans are flagged", older);
  await shotEl("07_saved_plans", "#sw-panel-plans", 4);
  await b.evaluate(`${W}.querySelector('[data-action="panel-plans"]').click()`); await b.sleep(100);

  // change summary on the map + history
  await sw(`S.setParam('plan.budget', 10000)`); await settle();
  const chip = await b.evaluate(`${W}.querySelector('.sw-change').hidden ? '' : ${W}.querySelector('.sw-change').textContent`);
  check("map change summary names what moved", chip.includes("Site selection: +") && chip.includes("Demand: not affected"), chip);
  await shotEl("08_map_change_summary", "#scenario-workspace .sw-center");
  await sw(`S.setParam('demand.adoption', 2)`); await settle();
  const chip2 = await b.evaluate(`${W}.querySelector('.sw-change').textContent`);
  check("demand change: site selection recalculated but unchanged", chip2.includes("Demand: recalculated") && chip2.includes("Site selection: recalculated, no change"), chip2);
  await b.evaluate(`${W}.querySelector('[data-action="panel-history"]').click()`); await b.sleep(150);
  const hist = await b.evaluate(`${W}.querySelectorAll('#sw-panel-history tbody tr').length`);
  check("history panel lists the changes", hist >= 2, hist);
  await shotEl("09_history", "#sw-panel-history", 4);
  await b.evaluate(`${W}.querySelector('[data-action="panel-history"]').click()`);
  await sw(`S.setParam('demand.adoption', 1)`); await settle(); await sw(`S.setParam('plan.budget', 5000)`); await settle();

  // phase 4 operator economics, verified against the calculator arithmetic
  await b.evaluate(`${W}.querySelector('[data-phase="4"]').click()`); await b.waitFor(`${W}.querySelector('.sw-econ table')`, 15000);
  const econ = await b.evaluate(`[...${W}.querySelectorAll('.sw-econ table')[0].querySelectorAll('tbody tr')].map((r) => [...r.children].map((c) => c.textContent))`);
  check("operator economics: one row per PM E-DRIVE category with engine CAPEX", econ.length === 3 && econ.every((r) => r[2].includes("₹14.87 lakh")), econ.map((r) => r.slice(0, 4)));
  await b.evaluate(`(() => { const s = ${W}.querySelectorAll('.sw-econ select')[1]; s.value = 'bescom'; s.dispatchEvent(new Event('change', { bubbles: true })); })()`); await b.sleep(300);
  const econB = await b.evaluate(`${W}.querySelector('.sw-econ').textContent`);
  check("utilisation basis BESCOM 2.0% applied and labelled", econB.includes("2.0%") && econB.includes("measured diagnostic"), econB.slice(0, 160));
  await shotEl("10_phase4_operator_economics", "#scenario-workspace .sw-econ", 4);
  await b.evaluate(`(() => { const s = ${W}.querySelectorAll('.sw-econ select')[1]; s.value = 'preset'; s.dispatchEvent(new Event('change', { bubbles: true })); })()`); await b.sleep(200);

  // advanced validation: static evidence labelled, live checks on demand
  const before = await b.evaluate(`${W}.dataset.recalcCount`);
  await b.evaluate(`${W}.querySelector('[data-advanced] summary').click()`); await b.waitFor(`${W}.querySelector('.sw-static')`, 15000);
  const adv = await b.evaluate(`({ text: ${W}.querySelector('[data-advanced]').textContent, runs: ${W}.querySelectorAll('.sw-adv-run button').length })`);
  check("advanced validation: pre-registered verdict and static/live labels", adv.text.includes("Pre-registered verdict: FAIL") && adv.text.includes("STATIC · DEFAULT CONFIGURATION") && adv.text.includes("LIVE · ON DEMAND") && adv.runs === 3, adv.runs); // 3 since Portion 6 removed the capacity-model comparison
  check("opening advanced validation triggers no recalculation", (await b.evaluate(`${W}.dataset.recalcCount`)) === before);
  await b.evaluate(`${W}.querySelector('[data-action="run-one-at-a-time-sensitivity"]').click()`); await b.waitFor(`${W}.querySelector('.sw-adv-run .sw-table')`, 30000);
  check("sensitivity runs only on request", true);
  await shotEl("11_advanced_validation", "#scenario-workspace [data-advanced]");
  await b.evaluate(`${W}.querySelector('[data-advanced] summary').click()`);

  // map: hover with highway names, critical overlay follows supply, pinch zoom, expanded map
  await sw(`(() => { S.state.layers.corridorGaps = true; S.state.layers.critical = true; S.map.render({ out: S.state.out, cmp: S.state.cmpOut, metric: S.state.metric, layers: S.state.layers, selection: null, params: S.state.params }); return true; })()`);
  const gapHit = await sw(`S.map.firstHit('corridorGap')`);
  check("corridor-gap hover names the highway", gapHit && /^(NH|SH)/.test(gapHit.lines[0]), gapHit && gapHit.lines[0]);
  const crit0 = await sw(`S.map.stats().critical || 0`);
  await sw(`S.setParam('supply.include', ['crowd'])`); await settle();
  const crit1 = await sw(`(() => { S.map.render({ out: S.state.out, cmp: S.state.cmpOut, metric: S.state.metric, layers: S.state.layers, selection: null, params: S.state.params }); return S.map.stats().critical || 0; })()`);
  check("critical-site overlay follows the current supply (crowd-map listings only hides BEE-only sites)", crit0 > 0 && crit1 < crit0, { crit0, crit1 });
  await sw(`S.setParam('supply.include', ['bee', 'crowd'])`); await settle();
  const s0 = await sw(`S.map.view().s`);
  await b.evaluate(`(() => { const c = ${W}.querySelector('.sw-map canvas'), r = c.getBoundingClientRect(), cx = r.left + r.width / 2, cy = r.top + r.height / 2;
    const ev = (t, id, x, y) => c.dispatchEvent(new PointerEvent(t, { pointerId: id, pointerType: 'touch', clientX: x, clientY: y, bubbles: true, isPrimary: id === 1 }));
    ev('pointerdown', 1, cx - 40, cy); ev('pointerdown', 2, cx + 40, cy); ev('pointermove', 1, cx - 100, cy); ev('pointermove', 2, cx + 100, cy); ev('pointerup', 1, cx - 100, cy); ev('pointerup', 2, cx + 100, cy); })()`);
  const s1 = await sw(`S.map.view().s`);
  check("pinch-zoom scales the map", s1 > s0 * 2, { s0, s1 });
  await b.evaluate(`${W}.querySelector('[data-action="expand-map"]').click()`); await b.sleep(400);
  const exp = await b.evaluate(`(() => { const r = ${W}.querySelector('.sw-center').getBoundingClientRect(); return [r.width, r.height, innerWidth, innerHeight]; })()`);
  check("expanded map fills the viewport", exp[0] >= exp[2] - 2 && exp[1] >= exp[3] - 2, exp);
  await shotView("12_expanded_map");
  await b.send("Input.dispatchKeyEvent", { type: "keyDown", key: "Escape", code: "Escape", windowsVirtualKeyCode: 27 }); await b.sleep(300);
  check("Esc closes the expanded map", !(await b.evaluate(`${W}.querySelector('.sw-center').classList.contains('is-expanded')`)));

  // failed recalculation is never shown as current
  await sw(`S.setParam('demand.weighting', 'bogus_weighting')`); await b.sleep(1200);
  const fail = await b.evaluate(`({ status: ${W}.querySelector('.sw-status').textContent, busy: ${W}.querySelector('.sw-busy').hidden, stale: ${W}.classList.contains('is-stale') })`);
  check("engine failure: spinner cleared, figures labelled as previous setting, panel dimmed", fail.status.startsWith("Recalculation failed") && fail.busy && fail.stale, fail);
  await shotEl("13_engine_failure_state", "#scenario-workspace .sw-topbar");
  await sw(`S.setParam('demand.weighting', S.defaults['demand.weighting'])`); await settle();
  check("recovers after a valid change", !(await b.evaluate(`${W}.classList.contains('is-stale')`)));
  await sw(`(() => { S.state.scenarios = S.state.scenarios.filter((s) => !['QA plan', 'Old data plan'].includes(s.name)); return true; })()`);
} catch (err) { check("QA run completed", false, String(err && err.stack || err)); }

// mobile layout of the overview
try {
  await b.close(); b = await launch({ port: 9350, width: 390, height: 844 });
  await b.goto(`http://127.0.0.1:${PORT}/index.html`); await b.waitFor(`${W}.dataset.ready === 'true'`, 60000); await b.sleep(500);
  const ov = await b.evaluate(`({ sw: document.documentElement.scrollWidth, iw: innerWidth, wide: [...document.querySelectorAll('body *')].filter((e) => e.getBoundingClientRect().right > innerWidth + 1 && getComputedStyle(e).position !== 'fixed').slice(0, 6).map((e) => (e.id || e.className || e.tagName) + ':' + Math.round(e.getBoundingClientRect().right)) })`);
  check("mobile 390 px: no horizontal overflow", ov.sw <= ov.iw + 1, ov);
  await shotView("14_overview_mobile_390");
  await b.evaluate(`document.querySelector('.menu-toggle').click()`); await b.sleep(200);
  check("mobile navigation opens", await b.evaluate(`document.querySelector('#site-nav').classList.contains('open')`));
  await shotView("15_mobile_nav_open");
} catch (err) { check("mobile run completed", false, String(err)); }

report.errors = b.errors.filter((e) => !/favicon\.ico|basemap_config\.js/.test(e));
check("no console errors", report.errors.length === 0, report.errors.slice(0, 5));
report.finished = new Date().toISOString();
report.passed = report.checks.filter((c) => c.ok).length; report.failed = report.checks.filter((c) => !c.ok).length;
writeFileSync(join(OUT, "qa_portion1.json"), JSON.stringify(report, null, 1));
console.log(`\n${report.passed} passed, ${report.failed} failed · ${OUT}`);
await b.close(); srv.kill();
process.exit(report.failed ? 1 : 0);
