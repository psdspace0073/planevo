// Browser QA, Intelligence Lookup (Scenario Workspace view; hierarchy = mermaid-diagram (3).png; audit = LOOKUP_DATA_INTEGRATION_GAPS.md).
//   node scripts/qa_lookup.mjs  -> outputs/lookup/qa/ (qa_lookup.json + screenshots)
// Checks: placement beside Compare mode / Saved plans / History; the dedicated view opens; categories, groups and metrics are sibling
// choices in the diagram's order; geography persists; every metric renders its outputs or a plain reason for every geography type
// without NaN, "undefined" or a fabricated zero; subdivision tables only where the data has smaller areas; the scenario is untouched;
// every reason another place could answer offers the green "Choose a district or area" button, which takes the user to the dropdown;
// with no metric chosen, a green button takes the user to the missing step (category, group or metric row).
import { mkdirSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { launch, startServer } from "./cdp.mjs";
const ROOT = new URL("..", import.meta.url).pathname.replace(/^\/([A-Za-z]:)/, "$1"); process.chdir(ROOT);
const OUT = join(ROOT, "outputs", "lookup", "qa"); mkdirSync(OUT, { recursive: true });
const report = { started: new Date().toISOString(), checks: [] }, check = (name, ok, detail) => { report.checks.push({ name, ok: !!ok, detail }); console.log(`${ok ? "PASS" : "FAIL"} ${name}${!ok && detail !== undefined ? ` :: ${JSON.stringify(detail).slice(0, 600)}` : ""}`); };
const srv = await startServer(8813), b = await launch({ port: 9389, width: 1500, height: 1000 }), W = "document.querySelector('#scenario-workspace')", LK = `${W}.__sw.lookup`;
const ev = (e) => b.evaluate(e), click = (s) => ev(`document.querySelector(${JSON.stringify(s)}).click()`);
const shot = async (name) => { await b.sleep(700); writeFileSync(join(OUT, `${name}.png`), Buffer.from((await b.send("Page.captureScreenshot", { format: "png" })).data, "base64")); };
const EXPECT = { A: 8, B: 7, C: 6, D: 9, E: 6, F: 6, H: 6, I: 4, J: 9 }, GROUPS = { G1: 5, G2: 4, G3: 5, G4: 6, G5: 6 };
try {
  await b.goto("http://127.0.0.1:8813/index.html#scenario-workspace"); await b.waitFor(`!!${W} && ${W}.dataset.ready === 'true'`, 120000); await b.sleep(800);
  const before = await ev(`JSON.stringify(${W}.__sw.state.params)`), outBefore = await ev(`${W}.__sw.state.out === ${W}.__sw.state.out && ${W}.__sw.kpis().sites`);
  const bar = await ev(`[...${W}.querySelectorAll('.sw-nav > button')].map((x) => x.textContent.trim())`);
  check("Intelligence lookup sits in the workspace navigation with Compare plans (Saved plans is below the workspace)", bar.includes("Intelligence lookup") && bar.includes("Compare plans") && (await b.evaluate(`!!document.querySelector('#scenario-workspace .sw-bottom-nav [data-action="panel-plans"]')`)), bar);
  await click('[data-action="lookup"]'); await b.waitFor(`!${LK}.root.hidden && !!document.querySelector('[data-lk-cat]')`, 30000);
  check("Clicking Lookup opens the dedicated dashboard", await ev(`!${LK}.root.hidden && ${LK}.root.querySelector('h3').textContent === 'Intelligence Lookup'`));
  const cats = await ev(`[...document.querySelectorAll('[data-lk-cat]')].map((x) => x.textContent)`);
  check("Ten categories A-J appear together as siblings", cats.length === 10 && cats.map((c) => c[0]).join("") === "ABCDEFGHIJ", cats);
  check("Geography selector offers the six geography kinds", (await ev(`[...document.querySelectorAll('[data-lk-geotype] option')].map((o) => o.value).join()`)) === "district,town,estate,discom,corridor,custom");
  check("No metric shown before a category is chosen", await ev(`!document.querySelector('[data-lk-metric]') && document.querySelector('[data-lk-cat]').getAttribute('aria-pressed') === 'false'`));
  // the green "next step" button: category, then group (G only), then metric; it takes the officer to that row
  const nextStep = async (sel) => { const btn = JSON.parse(await ev(`JSON.stringify((() => { const x = ${LK}.root.querySelector('[data-action="lk-choose-metric"]'); if (!x) return null; const cs = getComputedStyle(x); return { step: x.dataset.lkStep, text: x.textContent, bg: cs.backgroundColor, color: cs.color }; })())`));
    if (btn) { await ev(`window.scrollTo(0, document.body.scrollHeight)`); await ev(`${LK}.root.querySelector('[data-action="lk-choose-metric"]').click()`); await b.sleep(600); }
    const land = await ev(`(() => { const a = document.activeElement; return { on: !!(a && a.matches(${JSON.stringify(sel)})), lit: !!(a && a.parentElement && a.parentElement.classList.contains('is-attention')) }; })()`);
    return { ...btn, ...land }; };
  let ns = await nextStep("[data-lk-cat]");
  check("No category chosen: a green 'Choose an information category' button focuses the category row", ns.step === "cat" && ns.text === "Choose an information category" && ns.bg === "rgb(79, 114, 98)" && ns.color === "rgb(255, 255, 255)" && ns.on && ns.lit, ns);
  await ev(`${LK}.select({ cat: 'A', group: null, metric: null })`); await b.sleep(150); ns = await nextStep("[data-lk-metric]");
  check("Category chosen, no metric: a green 'Choose a metric' button focuses the metric row", ns.step === "metric" && ns.text === "Choose a metric" && ns.on && ns.lit, ns);
  await ev(`${LK}.select({ cat: 'G', group: null, metric: null })`); await b.sleep(150); ns = await nextStep("[data-lk-group]");
  check("Category G, no group: a green 'Choose a group' button focuses the group row", ns.step === "group" && ns.text === "Choose a group" && ns.on && ns.lit, ns);
  await ev(`${LK}.select({ cat: 'G', group: 'G1', metric: null })`); await b.sleep(150); ns = await nextStep("[data-lk-metric]");
  check("Group chosen, no metric: the button moves on to the metric row", ns.step === "metric" && ns.on, ns);
  await shot("07_choose_metric_button");
  await ev(`${LK}.select({ cat: 'A', group: null, metric: 'a1' })`); await b.sleep(150);
  check("Once a metric is chosen the next-step button is gone", await ev(`!${LK}.root.querySelector('[data-action="lk-choose-metric"]')`));
  await ev(`${LK}.select({ cat: null, group: null, metric: null })`); await b.sleep(150);
  for (const [c, n] of Object.entries(EXPECT)) { await click(`[data-lk-cat="${c}"]`); await b.sleep(80); const k = await ev(`document.querySelectorAll('[data-lk-metric]').length`); if (k !== n) check(`Category ${c} reveals its ${n} metrics`, false, k); }
  check("Each category reveals exactly its own metric options (sibling choices, counts as in the diagram)", true);
  await click('[data-lk-cat="G"]'); await b.sleep(80);
  check("G reveals its five nested groups and no metric until a group is chosen", (await ev(`document.querySelectorAll('[data-lk-group]').length`)) === 5 && (await ev(`!document.querySelector('[data-lk-metric]')`)));
  for (const [gid, n] of Object.entries(GROUPS)) { await click(`[data-lk-group="${gid}"]`); await b.sleep(80); const k = await ev(`document.querySelectorAll('[data-lk-metric]').length`); if (k !== n) check(`Group ${gid} reveals ${n} metrics`, false, k); }
  check("Each nested group reveals its own sibling metrics", true);
  // geography persists across category and metric changes
  await ev(`(() => { const s = document.querySelector('[data-lk-geotype]'); s.value = 'town'; s.dispatchEvent(new Event('change')); const k = document.querySelector('[data-lk-geokey]'); k.value = 'MYSURU'; k.dispatchEvent(new Event('change')); })()`);
  await click('[data-lk-cat="A"]'); await click('[data-lk-metric="a1"]'); await b.sleep(150); await click('[data-lk-cat="H"]'); await click('[data-lk-metric="h4"]'); await b.sleep(150);
  check("Geography persists when the category and metric change", (await ev(`${LK}.state.geoType + '|' + ${LK}.state.geoKey`)) === "town|MYSURU" && /MYSURU/.test(await ev(`document.querySelector('.lk-geoline').textContent`)));
  await shot("01_town_railway");
  // every metric x every geography kind: outputs or a plain reason, never NaN/undefined
  const GEOS = [["district", "1"], ["district", "18"], ["discom", "BESCOM"], ["discom", "CESC"], ["town", "MYSURU"], ["estate", null], ["corridor", null], ["custom", null]];
  const metrics = await ev(`${LK}.ids`);
  check("The hierarchy holds the diagram's 87 metrics (A 8, B 7, C 6, D 9, E 6, F 6, G 26 in 5 groups, H 6, I 4, J 9)", metrics.length === 87, metrics.length);
  const bad = [], tally = { shown: 0, reason: 0, button: 0 }, byGeo = {}, missingBtn = [], wrongBtn = [];
  const NOT_HELD = new Set(["h5", "j2", "j3", "j6", "j8", "j9"]); // the project holds no such data for any place
  for (const [t, k] of GEOS) {
    const key = k ?? await ev(`document.querySelector('[data-lk-geotype]').value = ${JSON.stringify(t)}, ${LK}.select({ geoType: ${JSON.stringify(t)}, geoKey: (() => { const s = document.querySelector('[data-lk-geotype]'); s.value = ${JSON.stringify(t)}; s.dispatchEvent(new Event('change')); return document.querySelector('[data-lk-geokey]').value; })(), custom: ${t === "custom" ? "{ lat: 12.9716, lon: 77.5946 }" : "null"} }), ${LK}.state.geoKey`);
    if (k) await ev(`${LK}.select({ geoType: ${JSON.stringify(t)}, geoKey: ${JSON.stringify(k)}, custom: null })`);
    byGeo[`${t}:${key}`] = { shown: 0, reason: 0 };
    for (const id of metrics) {
      await ev(`${LK}.select({ metric: ${JSON.stringify(id)}, cat: ${JSON.stringify(id[0].toUpperCase())}, group: ${id[0] === "g" ? JSON.stringify(`G${id[1]}`) : "null"} })`);
      const r = JSON.parse(await ev(`JSON.stringify((() => { const R = ${LK}.root.querySelector('.lk-result'); const t = R.textContent; return { btn: !!R.querySelector('[data-action="lk-choose-geo"]'), none: !!R.querySelector('[data-lk-none]'), noneText: (R.querySelector('[data-lk-none]') || {}).textContent || '', bad: /NaN|undefined|Infinity|\\[object/.test(t), kpis: R.querySelectorAll('.lk-kpi').length, tables: R.querySelectorAll('.lk-table').length, charts: R.querySelectorAll('.lk-chart svg').length, empty: !!R.querySelector('.lk-none:not([data-lk-none])'), map: !${LK}.root.querySelector('.lk-mapcol').hidden, title: (R.querySelector('h4') || {}).textContent }; })())`));
      if (r.bad) bad.push(`${t}:${key}:${id} shows NaN/undefined`);
      if (r.btn) tally.button++;
      if (r.none && /choose|district|corridor|drawn area|town|this area|this geography/i.test(r.noneText) && !r.btn) missingBtn.push(`${t}:${key}:${id}: ${r.noneText.slice(0, 80)}`);
      if (r.btn && NOT_HELD.has(id)) wrongBtn.push(`${t}:${key}:${id}: ${r.noneText.slice(0, 80)}`);
      if (r.title === undefined || r.title === "") bad.push(`${t}:${key}:${id} no heading`);
      if (r.none) { tally.reason++; byGeo[`${t}:${key}`].reason++; if (!r.noneText || r.noneText.length < 20) bad.push(`${t}:${key}:${id} empty reason`); if (/on hold|unavailable|integrat|partially available/i.test(r.noneText)) bad.push(`${t}:${key}:${id} exposes a status label`); }
      else { tally.shown++; byGeo[`${t}:${key}`].shown++; if (!(r.kpis + r.tables + r.charts) && !r.map && !r.empty) bad.push(`${t}:${key}:${id} renders nothing`); }
    }
  }
  check("Every metric renders outputs or a plain reason for every geography, with no NaN/undefined or status labels", !bad.length, bad.slice(0, 20));
  report.tally = tally; report.byGeo = byGeo;
  check("Every reason that another district or area could answer offers the green 'Choose a district or area' button (all metrics x all geographies)", tally.button > 0 && !missingBtn.length, { buttons: tally.button, missing: missingBtn.slice(0, 10) });
  check("Reasons about data the project does not hold anywhere offer no geography button", !wrongBtn.length, wrongBtn.slice(0, 10));
  // the button takes the user to the geography dropdown: a district-only metric (registrations) viewed for a town
  await ev(`${LK}.select({ geoType: 'town', geoKey: 'MYSURU', custom: null, metric: 'b1', cat: 'B', group: null })`); await b.sleep(200);
  const btnStyle = JSON.parse(await ev(`JSON.stringify((() => { const x = ${LK}.root.querySelector('[data-action="lk-choose-geo"]'); if (!x) return null; const cs = getComputedStyle(x); return { text: x.textContent, bg: cs.backgroundColor, color: cs.color, h: x.getBoundingClientRect().height }; })())`));
  check("District-only metric for a town: a green, readable button follows the reason", !!btnStyle && btnStyle.text === "Choose a district or area" && btnStyle.bg === "rgb(79, 114, 98)" && btnStyle.color === "rgb(255, 255, 255)" && btnStyle.h >= 36, btnStyle);
  await ev(`window.scrollTo(0, document.body.scrollHeight)`); await b.sleep(200);
  await ev(`${LK}.root.querySelector('[data-action="lk-choose-geo"]').click()`); await b.sleep(900);
  const geoAfter = JSON.parse(await ev(`JSON.stringify((() => { const bar = ${LK}.root.querySelector('.lk-geo'), r = bar.getBoundingClientRect(); return { focus: document.activeElement && document.activeElement.getAttribute('aria-label'), attention: bar.classList.contains('is-attention'), visible: r.top >= 0 && r.bottom <= innerHeight }; })())`));
  check("Clicking it scrolls to the geography bar, highlights it and focuses the geography dropdown", geoAfter.focus === "Geography type" && geoAfter.attention && geoAfter.visible, geoAfter);
  await shot("04_choose_geo_button");
  await ev(`(() => { const s = document.querySelector('[data-lk-geotype]'); s.value = 'district'; s.dispatchEvent(new Event('change')); })()`); await b.sleep(300);
  check("After choosing a district the metric shows results and the button is gone", await ev(`!${LK}.root.querySelector('[data-lk-none]') && !${LK}.root.querySelector('[data-action="lk-choose-geo"]')`));
  await ev(`${LK}.select({ geoType: 'district', geoKey: '1', custom: null, metric: 'h5', cat: 'H', group: null })`); await b.sleep(200);
  check("A metric whose data is not held anywhere (airports) shows its reason without the button", await ev(`!!${LK}.root.querySelector('[data-lk-none]') && !${LK}.root.querySelector('[data-action="lk-choose-geo"]')`));
  // output types follow the diagram for implemented metrics (district unit Bengaluru Urban)
  await ev(`${LK}.select({ geoType: 'district', geoKey: '1', custom: null })`);
  const typeCheck = [];
  for (const [id, want] of [["a2", ["map", "table"]], ["b6", ["chart"]], ["c4", ["chart", "table"]], ["d8", ["map", "table"]], ["e1", ["kpi", "table", "map"]], ["f2", ["map", "kpi"]], ["g21", ["kpi"]], ["h1", ["map", "kpi"]], ["i4", ["kpi"]], ["j1", ["kpi"]]]) {
    await ev(`${LK}.select({ metric: '${id}', cat: '${id[0].toUpperCase()}', group: ${id[0] === "g" ? `'G${id[1]}'` : "null"} })`);
    const got = JSON.parse(await ev(`JSON.stringify({ map: !${LK}.root.querySelector('.lk-mapcol').hidden, table: !!${LK}.root.querySelector('.lk-table'), chart: !!${LK}.root.querySelector('.lk-chart svg'), kpi: !!${LK}.root.querySelector('.lk-kpi') })`));
    if (!want.every((w) => got[w])) typeCheck.push({ id, want, got });
  }
  check("Implemented metrics show the diagram's output types (spot check of 10)", !typeCheck.length, typeCheck);
  // subdivision rule: a multi-district unit and a distribution company get a table with a total; a town gets one number
  await ev(`${LK}.select({ geoType: 'discom', geoKey: 'MESCOM', metric: 'a1', cat: 'A', group: null })`);
  const disc = await ev(`[...${LK}.root.querySelectorAll('.lk-table tbody tr')].map((r) => r.firstChild.textContent)`);
  check("Distribution company: the metric is broken down by its district units, with the total", disc.length === 5 && disc.at(-1) === "Total", disc);
  await ev(`${LK}.select({ geoType: 'district', geoKey: String(${W}.__sw.M.units.findIndex((u) => u.name === 'Kolar + Chikkaballapura')), metric: 'g22', cat: 'G', group: 'G2' })`);
  const kc = await ev(`[...${LK}.root.querySelectorAll('.lk-table tbody tr')].map((r) => r.firstChild.textContent)`);
  check("A district unit of two Census districts shows both and the total (households)", kc.length === 3 && kc.at(-1) === "Total", kc);
  await ev(`${LK}.select({ geoType: 'town', geoKey: 'MYSURU', metric: 'a1', cat: 'A', group: null })`);
  check("Town: no subdivision table, one aggregate number", await ev(`!${LK}.root.querySelector('.lk-table') && ${LK}.root.querySelectorAll('.lk-kpi').length >= 1`));
  await ev(`${LK}.select({ metric: 'b1', cat: 'B' })`);
  check("Registrations are not shown for a town (RTO level), with the reason", /registering office/.test(await ev(`${LK}.root.querySelector('[data-lk-none]')?.textContent || ''`)));
  // numbers equal the engine where the engine already has them
  await ev(`${LK}.select({ geoType: 'district', geoKey: '1', metric: 'd1', cat: 'D' })`);
  const d1 = await ev(`${LK}.root.querySelector('.lk-kpi .gl-kpi-v').textContent`), eng = await ev(`Math.round(${W}.__sw.state.out ? ${LK}.run('d1').kpis[0].value.replace(/,/g, '') : 0)`);
  const engV = await ev(`Math.round(${W}.__sw.engine.run(${W}.__sw.defaults).out.access.unitPopBeyond[1])`);
  check("People beyond access (Bengaluru Urban) equals the engine's baseline unit figure", Math.abs(+d1.replace(/,/g, "") - engV) <= 1, { d1, engV, eng });
  await ev(`${LK}.select({ geoType: 'custom', custom: null, metric: 'a1', cat: 'A' })`);
  check("Custom area asks for a map click first and shows the map", /Click the map/.test(await ev(`${LK}.root.querySelector('.lk-result').textContent`)) && await ev(`!${LK}.root.querySelector('.lk-mapcol').hidden`));
  const box = JSON.parse(await ev(`JSON.stringify(${LK}.root.querySelector('.lk-map canvas').getBoundingClientRect())`));
  await b.mouse("mousePressed", box.x + box.width / 2, box.y + box.height / 2); await b.mouse("mouseReleased", box.x + box.width / 2, box.y + box.height / 2); await b.sleep(400);
  check("Clicking the map sets the custom area and the metric renders", (await ev(`!!${LK}.state.custom`)) && /Circle of 10 km/.test(await ev(`${LK}.root.querySelector('.lk-geoline').textContent`)));
  await shot("02_custom_area");
  await ev(`${LK}.select({ geoType: 'district', geoKey: '1', metric: 'e1', cat: 'E' })`); await shot("03_bengaluru_settlements_covered");
  await ev(`${LK}.select({ geoType: 'discom', geoKey: 'BESCOM', metric: 'f1', cat: 'F' })`); await shot("04_bescom_transformers");
  await ev(`${LK}.select({ geoType: 'district', geoKey: '1', metric: 'b6', cat: 'B' })`); await shot("05_historical_registrations");
  await ev(`${LK}.select({ geoType: 'district', geoKey: '1', metric: 'g11', cat: 'G', group: 'G1' })`); await shot("06_no_record_reason");
  // read-only: the scenario is untouched
  const after = await ev(`JSON.stringify(${W}.__sw.state.params)`);
  check("Lookup does not change the scenario settings", after === before);
  check("Lookup does not change the scenario results", (await ev(`${W}.__sw.kpis().sites`)) === outBefore);
  await ev(`${LK}.root.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true }))`);
  check("Esc closes Lookup and the workspace is back", await ev(`${LK}.root.hidden && !!${W}.querySelector('.sw-actionbar')`));
  await click('[data-action="compare-mode"]'); await b.sleep(400);
  check("Compare mode still opens", await ev(`!${W}.__sw.compareMode.root.hidden`)); await ev(`${W}.__sw.compareMode.close()`);
  await click('[data-action="panel-plans"]'); await b.sleep(200);
  check("Saved plans panel still opens", await ev(`!${W}.querySelector('#sw-panel-plans').hidden`));
  const errs = b.errors.filter((e) => !/favicon\.ico|basemap_config\.js|stadiamaps|status of 503/.test(e)); check("No JavaScript errors", !errs.length, errs.slice(0, 4));
} catch (err) { check("run completed", false, String(err && err.stack || err)); }
finally { await b.close(); srv.kill(); }
report.finished = new Date().toISOString(); report.passed = report.checks.filter((c) => c.ok).length; report.total = report.checks.length; writeFileSync(join(OUT, "qa_lookup.json"), JSON.stringify(report, null, 2)); console.log(`${report.passed}/${report.total} passed`); process.exit(report.passed === report.total ? 0 : 1);
