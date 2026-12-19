// Browser QA: corridor planning (D10) and upgrade or build (D7) in the Scenario Workspace.
//   node scripts/qa_planning_options.mjs  -> outputs/overhaul/planning_options/ (report + screenshots)
import { mkdirSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { launch, startServer } from "./cdp.mjs";

const ROOT = new URL("..", import.meta.url).pathname.replace(/^\/([A-Za-z]:)/, "$1"); process.chdir(ROOT);
const OUT = join(ROOT, "outputs", "overhaul", "planning_options"); mkdirSync(OUT, { recursive: true });
const PORT = 8798, report = { started: new Date().toISOString(), checks: [] };
const check = (name, ok, detail) => { report.checks.push({ name, ok: !!ok, detail }); console.log(`${ok ? "PASS" : "FAIL"} ${name}${!ok && detail !== undefined ? ` · ${JSON.stringify(detail).slice(0, 300)}` : ""}`); };
const srv = await startServer(PORT), b = await launch({ port: 9369, width: 1440, height: 1000 });
const W = "document.querySelector('#scenario-workspace')", q = (s) => `${W}.querySelector(${JSON.stringify(s)})`;
const sw = (expr) => b.evaluate(`(() => { const S = ${W}.__sw, o = S.state.out; return (${expr}); })()`);
const text = (s) => b.evaluate(`(${q(s)} || {}).textContent || ""`), count = async () => +(await b.evaluate(`${W}.dataset.recalcCount || 0`));
const act = async (expr) => { const n = await count(); await b.evaluate(expr); await b.waitFor(`+(${W}.dataset.recalcCount || 0) > ${n}`, 30000); await b.sleep(500); };
const pick = (sel, v) => act(`(() => { const s = ${q(sel)}; s.value = ${JSON.stringify(v)}; s.dispatchEvent(new Event('change', { bubbles: true })); })()`);
const shot = async (name, sel) => { await b.evaluate(`${q(sel)}.scrollIntoView({ block: 'start' }); window.scrollBy(0, -64)`); await b.sleep(900); writeFileSync(join(OUT, `${name}.png`), Buffer.from((await b.send("Page.captureScreenshot", { format: "png" })).data, "base64")); };
const num = (s) => +String(s).replace(/[^\d.-]/g, "");
try {
  await b.goto(`http://127.0.0.1:${PORT}/index.html`); await b.waitFor(`${W}.dataset.ready === 'true'`, 90000); await b.sleep(600);
  const base = await sw("JSON.stringify(o.planner.sites.map((s) => s.id))");
  // ---- D10
  await b.evaluate(`${q('[data-sw-nav="geography"]')}.click(); ${q('[data-tab="highways"]')}.click()`); await b.sleep(300);
  check("Highways tab offers a corridor start and a button per highway", (await b.evaluate(`!!${q('.po-start [data-corridor="name"]')}`)) && (await b.evaluate(`${W}.querySelectorAll('[data-plan-corridor]').length`)) > 100);
  await pick('.po-start [data-corridor="name"]', "NH275");
  check("choosing a highway plans it and sets a site target", (await sw("o.corridorPlan && o.corridorPlan.name")) === "NH275" && (await sw("S.state.params['plan.siteTarget']")) > 0);
  await b.evaluate(`${q('[data-phase="5"]')}.click()`); await b.sleep(300);
  check("same control in Phase 5", await b.evaluate(`${q('[data-param="plan.corridor"] [data-corridor="name"]')}.value === 'NH275'`));
  await pick('[data-param="plan.corridor"] [data-corridor="from"]', "Bengaluru"); await pick('[data-param="plan.corridor"] [data-corridor="to"]', "Mysuru");
  const c = JSON.parse(await sw("JSON.stringify({ n: o.planner.sites.length, gap: o.corridorPlan.directions.reduce((t, d) => t + d.gapKm, 0), closed: o.corridorPlan.directions.reduce((t, d) => t + d.closedKm, 0), cost: o.corridorPlan.publicCost, start: o.corridorPlan.start, end: o.corridorPlan.end, inside: o.planner.sites.every((s) => o.scope.onSection(s.intervention ? S.M.items[s.i] : s)) })"));
  const h = await text("[data-corridor-plan] h4");
  check("headline states the engine's own numbers", h.includes(`${c.n} sites`) && h.includes(`${Math.round(c.closed)} of ${Math.round(c.gap)} km`) && h.includes("Bengaluru to Mysuru"), { h, c });
  check("every planned site is on the section", c.inside);
  const rows = JSON.parse(await b.evaluate(`JSON.stringify([...${q("[data-corridor-plan]")}.querySelectorAll('table')].map((t) => [...t.tBodies[0].rows].map((r) => [...r.cells].map((x) => x.textContent))))`));
  check("direction table: two rows, totals match the engine", rows[0].length === 2 && Math.abs(rows[0].reduce((t, r) => t + num(r[2]), 0) - c.gap) < 0.11, rows[0]);
  check("district rows add up to the planned sites and cost", rows[2].reduce((t, r) => t + num(r[5]), 0) === c.n && Math.abs(rows[2].reduce((t, r) => t + num(r[6]), 0) - c.cost) < 0.3, rows[2]);
  check("site table is in road order and complete", rows[3].length === c.n && rows[3].every((r, i, a) => !i || num(r[0]) >= num(a[i - 1][0])), rows[3].map((r) => r[0]));
  check("gap stretches are listed by km and town, and add up to the gap", rows[1].length > 0 && rows[1].every((r) => num(r[2]) >= num(r[1]) && / and /.test(r[3])) && Math.abs(rows[1].reduce((t, r) => t + num(r[4]), 0) - c.gap) < 1, rows[1]);
  check("sites beside an access-controlled road are called out above the strip", /beside an access-controlled road/.test(await text("[data-controlled]")));
  check("road strip shows one numbered mark per site", (await b.evaluate(`${W}.querySelectorAll('.po-site').length`)) === c.n);
  check("the view says no corridor demand is held", (await text("[data-corridor-plan]")).includes("no corridor demand is shown"));
  check("Impact verdict names the highway scope", (await text("[data-verdict]")).includes("Planning only NH275 from Bengaluru to Mysuru"));
  check("a statewide comparison is not shown as losses against a highway plan", /covers a different area/.test(await text("[data-change-vs-comparison]")) && (await sw("S.map.stats().dropped || 0")) === 0);
  check("strip names the towns along the road", (await b.evaluate(`[...${W}.querySelectorAll('.po-town')].map((x) => x.textContent).join()`)).split(",").length >= 4, await b.evaluate(`[...${W}.querySelectorAll('.po-town')].map((x) => x.textContent).join()`));
  check("map legend explains the section", /planned section/.test(await text("[data-map-legend]")));
  check("map draws the section", (await sw("S.map.stats().section || 0")) > 50);
  const tip = await sw("S.map.firstHit('section')"); check("section hover states distance and gap", tip && /NH275 · km/.test(tip.lines[0]) && /no traffic data/.test(tip.lines.at(-1)), tip);
  await shot("01_corridor_map", ".sw-map"); await shot("02_corridor_view", "[data-corridor-plan]");
  const csv = await sw("S.sitesCSV()"); check("CSV carries the scope, road km and direction", /scope NH275 Bengaluru → Mysuru/.test(csv.split("\n")[0]) && /highway_direction_served/.test(csv.split("\n")[1]) && /towards (Mysuru|Bengaluru)/.test(csv));
  await b.evaluate(`${q(".po-site")}.dispatchEvent(new MouseEvent('click', { bubbles: true }))`); await b.sleep(500);
  check("clicking a strip mark opens the site", /Planned site #/.test(await text(".sw-detail h4")));
  check("sides toggle: Both sides is the default and is announced as a radio", (await b.evaluate(`${q('[data-param="plan.corridor"] [data-sides="each"]')}.getAttribute('aria-checked')`)) === "true");
  await act(`${q('[data-param="plan.corridor"] [data-sides="either"]')}.click()`);
  check("either-side rule needs fewer km and shows one row", (await sw("o.corridorPlan.directions.length")) === 1 && (await b.evaluate(`${q("[data-corridor-plan] table")}.tBodies[0].rows.length`)) === 1);
  // saved plan and comparison keep the scope
  await b.evaluate(`${q('[data-action="panel-plans"]')}.click()`); await b.sleep(200); await b.evaluate(`${q('[data-action="save"]')}.click()`); await b.sleep(300);
  const plan = await sw("JSON.stringify(S.parsePlan({ name: 'x', params: S.state.scenarios.at(-1).params }).plan.params['plan.corridor'])"); check("a corridor plan survives save and import", JSON.parse(plan).name === "NH275", plan);
  check("an import with an unknown highway is refused", (await sw("S.parsePlan({ params: { 'plan.corridor': { name: 'NH0' } } }).bad.length")) === 1);
  await b.evaluate(`${q('[data-action="panel-plans"]')}.click()`);
  await act(`${q('[data-param="plan.corridor"] [data-action="corridor-clear"]')}.click()`);
  check("back to the statewide plan restores the baseline exactly", (await sw("JSON.stringify(o.planner.sites.map((s) => s.id))")) === base && (await sw("S.state.params['plan.siteTarget']")) === null);
  // ---- D7
  await b.evaluate(`${q('[data-sw-nav="portfolio"]')}.click(); ${q('[data-tab="interventions"]')}.click()`); await b.sleep(300);
  check("before running: what is unknown is stated", /Not known for any listed site/.test(await text("[data-interventions]")));
  await shot("03_interventions_before", "[data-interventions]");
  const t0 = Date.now(); await b.evaluate(`${q('[data-action="compare-interventions"]')}.click()`); await b.waitFor(`!!${q(".po-ladder")}`, 120000); report.compareMs = Date.now() - t0; await b.sleep(400);
  check("comparison completes in under 30 s", report.compareMs < 30000, report.compareMs);
  const t = JSON.parse(await b.evaluate(`JSON.stringify([...${q("[data-interventions]")}.querySelectorAll('table')].map((t) => [...t.tBodies[0].rows].map((r) => [...r.cells].map((x) => x.textContent))))`));
  const eng = JSON.parse(await b.evaluate(`(() => { const S = ${W}.__sw, r = {}; for (const k of ['new','mixed','upgrade']) { const m = S.engine.run({ ...S.state.params, 'plan.interventions': k }).out.planner.measures; r[k] = [m.sites - m.upgrades, m.upgrades, m.peopleReached, m.corridorKmClosed]; } S.engine.run(S.state.params); return JSON.stringify(r); })()`));
  check("option table equals fresh engine runs", ["new", "mixed", "upgrade"].every((k, i) => t[0][0][i + 1] === `${eng[k][0]} / ${eng[k][1]}` && num(t[0][3][i + 1]) === Math.round(eng[k][2]) && num(t[0][4][i + 1]) === Math.round(eng[k][3])), { t: t[0], eng });
  check("ladder order is Fix, Upgrade, Open access, Build new", (await b.evaluate(`[...${W}.querySelectorAll('.po-ladder span')].map((x) => x.textContent).join()`)) === "Fix,Upgrade,Open access,Build new");
  check("answers are given per priority and per budget", t[1].length === 4 && t[2].length === 3, t.slice(1, 3));
  check("comparing does not change the plan", (await sw("JSON.stringify(o.planner.sites.map((s) => s.id))")) === base);
  await shot("04_interventions_result", "[data-interventions]"); await b.evaluate("window.scrollBy(0, 800)"); await b.sleep(400); writeFileSync(join(OUT, "05_interventions_result_2.png"), Buffer.from((await b.send("Page.captureScreenshot", { format: "png" })).data, "base64"));
  await act(`${q('[data-use="mixed"]')}.click()`);
  const up = await sw("o.planner.measures.upgrades");
  check("using the mix plans upgrades and clears the old comparison", up > 0 && !(await b.evaluate(`!!${q(".po-ladder")}`)));
  check("verdict, money tile and legend show upgrades", (await text("[data-verdict]")).includes(`${up} upgrades of listed sites`) && (await b.evaluate(`!!${W}.querySelector('[data-fund="upgrade"]')`)) && /Planned upgrade of a listed site/.test(await text("[data-map-legend]")));
  await b.evaluate(`${W}.__sw.handleSelect({ kind: 'planned', s: ${W}.__sw.state.out.planner.sites.find((s) => s.intervention === 'upgrade') })`); await b.sleep(300);
  check("an upgrade opens as a listed site with its open checks", /Planned upgrade #/.test(await text(".sw-detail h4")) && /Still to check/.test(await text(".sw-detail")));
  await shot("06_mixed_map", ".sw-map");
  const id = await sw("S.state.selection.id"); await b.evaluate(`[...${W}.querySelectorAll('.sw-detail button')].find((x) => x.textContent === 'Do not upgrade').click()`); await act(`(() => { ${q("[data-reason]")}.value = 'QA reason'; ${q('[data-action="confirm-do-not-upgrade"]')}.click(); })()`);
  check("an officer can rule out one upgrade", !(await sw(`o.planner.chosenIds.has(${JSON.stringify(id)})`)));
  // ---- narrow screens
  await b.evaluate(`${q('[data-sw-nav="geography"]')}.click(); ${q('[data-tab="highways"]')}.click()`); await act(`${q('[data-plan-corridor="NH48"]')}.click()`);
  for (const w of [1024, 390]) { await b.send("Emulation.setDeviceMetricsOverride", { width: w, height: 844, deviceScaleFactor: 1, mobile: w < 500 }); await b.sleep(700); check(`${w} px: no page overflow`, (await b.evaluate("document.documentElement.scrollWidth - innerWidth")) <= 0); await shot(`07_corridor_${w}`, "[data-corridor-plan]"); }
  const errs = b.errors.filter((e) => !/favicon\.ico|basemap_config\.js/.test(e)); check("no console errors", errs.length === 0, errs.slice(0, 4));
} catch (e) { check("script completed", false, String(e.stack || e).slice(0, 600)); console.log(b.errors.slice(0, 4)); } finally { await b.close(); srv.kill(); }
report.passed = report.checks.filter((c) => c.ok).length; report.total = report.checks.length; writeFileSync(join(OUT, "qa_planning_options.json"), JSON.stringify(report, null, 2)); console.log(`${report.passed}/${report.total}`, report.compareMs, "ms"); process.exit(report.passed === report.total ? 0 : 1);
