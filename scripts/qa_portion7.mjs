// Browser QA, Portion 7: P49 fuel category labels, P50 numbered options, P54 label, P55 budget or target, P57-58 planning
// priority, P62 district minimum with the shortfall shown per unit.
//   node scripts/qa_portion7.mjs  -> outputs/overhaul/portion7/ (qa_portion7.json + screenshots)
import { mkdirSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { launch, startServer } from "./cdp.mjs";
const ROOT = new URL("..", import.meta.url).pathname.replace(/^\/([A-Za-z]:)/, "$1"); process.chdir(ROOT);
const OUT = join(ROOT, "outputs", "overhaul", "portion7"); mkdirSync(OUT, { recursive: true });
const report = { started: new Date().toISOString(), checks: [] }, check = (name, ok, detail) => { report.checks.push({ name, ok: !!ok, detail }); console.log(`${ok ? "PASS" : "FAIL"} ${name}${!ok && detail !== undefined ? ` · ${JSON.stringify(detail).slice(0, 300)}` : ""}`); };
const srv = await startServer(8807), b = await launch({ port: 9383, width: 1440, height: 1000 }), W = "document.querySelector('#scenario-workspace')", q = (s) => `${W}.querySelector(${JSON.stringify(s)})`;
const sw = (e) => b.evaluate(`(() => { const S = ${W}.__sw, o = S.state.out; return (${e}); })()`), text = (s) => b.evaluate(`(${q(s)} || {}).textContent || ""`), count = async () => +(await b.evaluate(`${W}.dataset.recalcCount || 0`));
const act = async (e) => { const n = await count(); await b.evaluate(e); await b.waitFor(`+(${W}.dataset.recalcCount || 0) > ${n}`, 30000); await b.sleep(450); }, click = (s) => b.evaluate(`${q(s)}.click()`);
const has = (s) => b.evaluate(`!!${q(s)}`);
const shot = async (name, sel) => { await b.evaluate(`${q(sel)}.scrollIntoView({ block: 'start' })`); await b.sleep(600); writeFileSync(join(OUT, `${name}.png`), Buffer.from((await b.send("Page.captureScreenshot", { format: "png" })).data, "base64")); };
const type = (sel, v) => `(() => { const i = ${q(sel)}; i.value = ${JSON.stringify(String(v))}; i.dispatchEvent(new Event('change', { bubbles: true })); })()`;
try {
  await b.goto("http://127.0.0.1:8807/index.html"); await b.waitFor(`${W}.dataset.ready === 'true'`, 90000); await b.sleep(800);
  await b.evaluate("localStorage.clear()");
  // ---- Simple view: budget or target (P55) and planning priority (P57-58)
  await b.evaluate("document.querySelector('#scenario-workspace').__sw.setMode('simple')"); await b.sleep(400);
  check("P55: no budget entered: the field is empty and the plan is called a reference plan", (await b.evaluate(`${q('[data-simple="budget"]')}.value`)) === "" && /reference plan at an illustrative ₹50 crore/.test(await text("[data-simple-reference]")));
  await shot("01_simple_reference_budget", "[data-simple-view]");
  await act(type('[data-simple="budget"]', 50));
  check("P55: entering ₹50 crore confirms it: same plan, no reference label", !(await has("[data-simple-reference]")) && (await sw("S.state.params['plan.budgetEntered']")) === true && (await sw("o.planner.measures.sites")) === 610);
  await act(type('[data-simple="budget"]', 30));
  check("P55: an entered budget reaches the engine in lakh", (await sw("S.state.params['plan.budget']")) === 3000 && (await sw("o.planner.totalPublic")) <= 3000);
  await act(`[...${q('[data-simple-view]')}.querySelectorAll('input[type=radio]')].find((i) => i.name.endsWith('limit') && i.value === 'sites').click()`);
  check("P55: number of sites: only the site field is shown, no budget field", (await has('[data-simple="sites"]')) && !(await has('[data-simple="budget"]')));
  await act(type('[data-simple="sites"]', 800));
  check("P55: a site target is not capped by the budget and reports the estimated money needed", (await sw("o.planner.measures.sites")) === 800 && /Estimated public money needed for 800 sites.*not approved or available funding/.test(await text("[data-simple-need]")), await text("[data-simple-need]"));
  await shot("02_simple_site_target", "[data-simple-view]");
  await act(`[...${q('[data-simple-view]')}.querySelectorAll('input[type=radio]')].find((i) => i.name.endsWith('limit') && i.value === 'budget').click()`);
  check("P55: back to a budget: the entered ₹30 crore returns", (await sw("S.state.params['plan.budget']")) === 3000 && (await b.evaluate(`${q('[data-simple="budget"]')}.value`)) === "30");
  const labels = await b.evaluate(`[...${q('[data-simple-view]')}.querySelectorAll('input[type=radio]')].filter((i) => i.name.endsWith('priority')).map((i) => i.closest('label').textContent)`);
  check("P57-58: one planning priority scale: Efficiency, Balanced, Equity", /^Efficiency/.test(labels[0]) && /^Balanced/.test(labels[1]) && /^Equity/.test(labels[2]), labels);
  const p0 = await sw("o.planner.measures.peopleReached");
  await act(`[...${q('[data-simple-view]')}.querySelectorAll('input[type=radio]')].find((i) => i.name.endsWith('priority') && i.value === 'balanced').click()`);
  check("P57-58: Balanced = Efficiency objective with 50% equity priority, and reaches more people", (await sw("S.state.params['plan.mode']")) === "efficiency" && (await sw("S.state.params['plan.equity']")) === 50 && (await sw("o.planner.measures.peopleReached")) > p0);
  await act(`[...${q('[data-simple-view]')}.querySelectorAll('input[type=radio]')].find((i) => i.name.endsWith('priority') && i.value === 'fair').click()`);
  check("P57-58: Equity sets the Equity objective", (await sw("S.state.params['plan.mode']")) === "equity");
  // ---- Analyst view: the same settings, and a slider that has no effect says so
  await b.evaluate("document.querySelector('#scenario-workspace').__sw.setMode('analyst')"); await b.sleep(300); await click('[data-phase="5"]'); await b.sleep(300);
  check("P57: equity slider says it is not used with the Equity objective", /Not used now: the Equity objective/.test(await text('[data-param="plan.equity"]')));
  check("P55: Analyst budget shows the entered amount", (await sw("S.state.params['plan.budget']")) === 3000 && /Public budget available/.test(await text('[data-param="plan.budget"]')));
  await act(`${W}.__sw.setParam('plan.siteTarget', 200)`); await b.sleep(200);
  check("P55: with a site target the Analyst budget says it is not used", /Not used now: a number of sites is set/.test(await text('[data-param="plan.budget"]')));
  await shot("03_analyst_phase5", '[data-param="plan.budget"]');
  await act(`${W}.__sw.setParam('plan.siteTarget', null)`);
  // ---- P62 district minimum and its shortfall
  await act(`${W}.__sw.setParam('plan.budget', 1000)`); await act(`${W}.__sw.setParam('plan.floor', 10)`);
  const short = await sw("o.planner.floor.unitsShort");
  await click('[data-sw-nav="geography"]'); await click('[data-tab="budget"]'); await b.sleep(400);
  check("P62: District budget shows requested against achieved, short units in words", short > 0 && /not met in \d+ of 29 units/.test(await text("[data-floor-summary]")) && /of 10: short/.test(await text(".sw-tabbody, [data-tab-body]") || (await b.evaluate(`${W}.textContent`))), short);
  check("P62: the shortfall is a plan warning", await sw("o.planner.warnings.some((w) => /^Minimum of 10 new sites/.test(w))"));
  await shot("04_district_minimum", "[data-floor-summary]");
  await act(`${W}.__sw.setParam('plan.floor', 0)`); await act(`${W}.__sw.setParam('plan.budget', 3000)`);
  // ---- P49, P50, P54
  await click('[data-phase="4"]'); await b.sleep(300);
  check("P50: substation layer options are numbered", /1\. OSM substations.*2\. KPTCL existing.*3\. KPTCL existing \+ proposed/.test(await text('[data-param="grid.basis"] select')));
  check("P54: ESCOM-reported grid-constrained units label", /ESCOM-reported grid-constrained units/.test(await text('[data-param="grid.constrained"]')));
  await act(`${W}.__sw.setParam('cost.fuelCategory', 'B')`);
  check("P49: untagged fuel stations given B are labelled as assumed", await sw("o.planner.sites.some((s) => s.category === 'B' && /modelled B by the planner setting/.test(s.categoryBasis))"));
  await act(`${W}.__sw.setParam('cost.fuelCategory', 'C')`);
  // ---- saved plan round trip keeps the Portion 7 settings
  await act(`${W}.__sw.setParam('plan.floor', 3)`);
  const saved = await sw("JSON.stringify(['plan.floor','plan.budget','plan.budgetEntered','plan.mode'].map((k) => S.state.params[k]))");
  await b.goto("http://127.0.0.1:8807/index.html"); await b.waitFor(`${W}.dataset.ready === 'true'`, 90000); await b.sleep(800);
  check("saved scenario survives a reload with the Portion 7 settings", (await sw("JSON.stringify(['plan.floor','plan.budget','plan.budgetEntered','plan.mode'].map((k) => S.state.params[k]))")) === saved, saved);
  for (const w of [1024, 390]) { await b.send("Emulation.setDeviceMetricsOverride", { width: w, height: 900, deviceScaleFactor: 1, mobile: w < 500 }); await b.sleep(500); await b.evaluate("document.querySelector('#scenario-workspace').__sw.setMode('simple')"); await b.sleep(400);
    check(`${w} px: no page overflow`, await b.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1")); }
  check("no console errors", (b.errors || []).length === 0, b.errors);
} catch (e) { check("script completed", false, String(e && e.stack || e)); }
finally { report.passed = report.checks.filter((c) => c.ok).length; report.total = report.checks.length; writeFileSync(join(OUT, "qa_portion7.json"), JSON.stringify(report, null, 1)); console.log(`${report.passed}/${report.total}`); await b.close(); srv.close?.(); process.exit(report.passed === report.total ? 0 : 1); }
