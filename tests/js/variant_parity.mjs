// Browser vs Python at non-default settings: each variant in outputs/dynamic/variant_parity_python.json is run in the browser
// engine with its browser parameters and compared unit by unit (as tests/js/parity.mjs does at the default) and statewide.
//   PYTHONPATH=src python -m evinfra.prediction.variant_parity   then   node tests/js/variant_parity.mjs [--json]
import { readFileSync } from "node:fs";
import { createEngine, rnd } from "../../src/engine/engine-core.js";
const load = (p) => JSON.parse(readFileSync(new URL(`../../${p}`, import.meta.url), "utf8"));
const eng = createEngine(load("outputs/dynamic/engine_bundle.json")), base = eng.defaults(), py = load("outputs/dynamic/variant_parity_python.json");
const checks = [], check = (name, ok, got) => checks.push({ name, ok: !!ok, got });
const near = (a, b) => Math.abs(rnd(a, 1) - b) <= 0.15;
for (const [name, v] of Object.entries(py.variants)) {
  const o = eng.run({ ...base, ...v.browser }).out, bad = [];
  for (const [key, u] of Object.entries(v.units)) {
    const js = o.shortage.rows.find((r) => r.key === key);
    const ok = ["car", "lev"].every((f) => near(js.demand[f], u.demand[f]) && ["low", "central", "high"].every((c) => near(js.caps[c][f], u.caps[c][f]))
      && js.ratio[f] === u.ratio[f] && js.state[f].state === u.state[f] && u.capGap[f].startsWith(js.capGap[f])
      && ["low", "central", "high"].every((c) => js.shortage[f].byScenario[c] === u.shortage[f][c]) && (!u.band || js.measures[f].band === u.band[f]));
    if (!ok) bad.push({ key, js: { d: js.demand, r: js.ratio, st: [js.state.car.state, js.state.lev.state], sh: js.shortage.car.byScenario }, py: { d: u.demand, r: u.ratio, st: [u.state.car, u.state.lev], sh: u.shortage.car } });
  }
  check(`${name}: highway gap km, urban gap cells and access equal Python`, Math.abs(rnd(o.corridorGap.gapKm, 1) - v.gap_km) <= 0.05 && o.urbanGap.gaps.length === v.urban_gap_cells && rnd(o.access.share, 4) === v.access_share_beyond
    && (v.population_beyond === null || Math.abs(rnd(o.access.popBeyond, 0) - v.population_beyond) <= 1), [rnd(o.corridorGap.gapKm, 1), v.gap_km, o.urbanGap.gaps.length, v.urban_gap_cells, rnd(o.access.share, 4), v.access_share_beyond]);
  if (v.costs) check(`${name}: site cost per PM E-DRIVE category equals Python (total, public)`, ["A", "B", "C"].every((c) => Math.abs(o.costs.per[c].total - v.costs[c].total_project_cost) < 1e-3 && Math.abs(o.costs.per[c].public - v.costs[c].public_cost) < 1e-3),
    ["A", "B", "C"].map((c) => [o.costs.per[c].total, v.costs[c].total_project_cost, o.costs.per[c].public, v.costs[c].public_cost]));
  check(`${name}: all ${Object.keys(v.units).length} units equal Python (demand, capacity, ratio, state, capacity gap, shortage months)`, !bad.length, bad.slice(0, 2));
  if ((v.browser["demand.horizon"] || base["demand.horizon"]) === "2027-12") {
    check(`${name}: requirement and unit-sum 2027-12 equal Python`, o.statewide.requirement === v.requirement_2027_12 && o.statewide.unitSum.car === v.energy_unit_sum_2027_12, [o.statewide.requirement, v.requirement_2027_12, o.statewide.unitSum.car, v.energy_unit_sum_2027_12]);
    check(`${name}: unit-sum 2030-12 equals Python`, eng.run({ ...base, ...v.browser, "demand.horizon": "2030-12" }).out.statewide.unitSum.car === v.energy_unit_sum_2030_12);
  }
}
const d = py.variants.default;
for (const [name, v] of Object.entries(py.variants)) if (name !== "default") check(`${name}: the variant changes something in Python (not a silent no-op)`, JSON.stringify({ ...v, browser: 0 }) !== JSON.stringify({ ...d, browser: 0 }));
const failed = checks.filter((c) => !c.ok);
if (process.argv.includes("--json")) console.log(JSON.stringify({ passed: checks.length - failed.length, total: checks.length, checks }, null, 1));
else { for (const c of checks) console.log(`${c.ok ? "PASS" : "FAIL"}  ${c.name}${c.ok ? "" : `  got ${JSON.stringify(c.got).slice(0, 600)}`}`); console.log(`\n${checks.length - failed.length}/${checks.length} passed`); }
process.exit(failed.length ? 1 : 0);
