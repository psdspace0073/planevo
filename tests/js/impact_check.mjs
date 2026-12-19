// Impact tab engine outputs (E1-E5, E8, E9; IMPACT_TAB_REDESIGN.md section 6) checked against independent engine runs.
//   node tests/js/impact_check.mjs   -> prints JSON { checks, failed }; exit 1 on any failure
import { readFileSync } from "node:fs";
import { pathToFileURL } from "node:url";
import { join } from "node:path";
const ROOT = new URL("../..", import.meta.url).pathname.replace(/^\/([A-Za-z]:)/, "$1");
const { createEngine } = await import(pathToFileURL(join(ROOT, "src/engine/engine-core.js")).href);
const eng = createEngine(JSON.parse(readFileSync(join(ROOT, "outputs/dynamic/engine_bundle.json"), "utf8")));
const base = eng.defaults(), checks = [];
const ok = (name, cond, detail) => checks.push({ name, ok: !!cond, detail });
const near = (a, b, rel = 1e-9) => Math.abs(a - b) <= rel * Math.max(1, Math.abs(a), Math.abs(b));
const o = eng.run(base).out, tr = o.trajectory, im = o.impact;

// E1: every trajectory point equals a single-horizon engine run at that horizon (same quantile, same parameters)
const obs = tr.points[0];
ok("E1 observed point = statewide.now", near(obs.demand, o.statewide.now.car.demand) && near(obs.capacity, o.statewide.now.car.capacity), { d: obs.demand, c: obs.capacity });
for (const pt of tr.points.slice(1)) {
  const r = eng.run({ ...base, "demand.horizon": pt.month }).out.statewide;
  ok(`E1 ${pt.month} demand/capacity/cNew/unit-sum = engine run`, near(pt.demand, r.horizon.car.demand) && near(pt.capacity, r.horizon.car.capacity) && near(pt.cNew, r.horizon.car.cNew) && pt.unitSum === r.unitSum.car && pt.unitsShort === r.unitSum.unitsShortCar,
    { d: [pt.demand, r.horizon.car.demand], c: [pt.capacity, r.horizon.car.capacity], u: [pt.unitSum, r.unitSum.car] });
  for (const [q, key] of [["p10", "demandP10"], ["p90", "demandP90"]]) {
    const rq = eng.run({ ...base, "demand.horizon": pt.month, "demand.quantile": q }).out.statewide.horizon.car.demand;
    ok(`E1 ${pt.month} ${q} band = engine run at that quantile`, near(pt[key], rq), [pt[key], rq]);
  }
}
eng.run(base);
// crossing month (defaults): first month the monthly demand path exceeds interpolated capacity -> 2027-11 measured on 2026-12-12
ok("E1 demand path covers every forecast month", tr.demandPath.length === o.fleet.months.length);
// E4: cumulative fleet by family; chosen quantile at the horizon equals the engine's horizon fleet
const hzIdx = o.fleet.months.indexOf(base["demand.horizon"]), fc = tr.fleet.forecast[hzIdx].chosen, hf = o.fleet.horizonFleet.reduce((a, b) => a + b, 0);
ok("E4 forecast fleet at horizon = fleet.horizonFleet", near(fc.car + fc.lev + fc.depot, hf), [fc.car + fc.lev + fc.depot, hf]);
const ob = tr.fleet.observed.at(-1), nf = o.fleet.nowFleet.reduce((a, b) => a + b, 0);
ok("E4 observed fleet at last month = fleet.nowFleet (retirement 0)", near(ob.car + ob.lev + ob.depot, nf, 1e-6), [ob.car + ob.lev + ob.depot, nf]);
ok("E4 band ordered P10 <= P50 <= P90", tr.fleet.forecast.every((f) => f.p10.car <= f.p50.car + 1e-6 && f.p50.car <= f.p90.car + 1e-6));
// E2: planned capacity per point; the redesign's statewide approximation (sites x cNew) within 5%
const p28 = im.planned.find((x) => x.month === "2028-12"), t28 = tr.points.find((x) => x.month === "2028-12");
ok("E2 planned capacity 2028-12 within 5% of sites x statewide cNew", Math.abs(p28.plannedCapacity - o.planner.measures.sites * t28.cNew) / (o.planner.measures.sites * t28.cNew) < 0.05, { e2: p28.plannedCapacity, approx: o.planner.measures.sites * t28.cNew });
// E3: after-plan coverage and ceilings (defaults, measured 2026-12-13 after the public-access rule; before it: 60.1%, 7,996 km, 75.0%, 377, 73.1%, 4,787)
const cv = im.coverage, r1 = (x) => Math.round(1000 * x) / 10;
ok("E3 highway 31.0% -> 59.0%, ceiling 7,509 km", r1(cv.highway.before) === 31.0 && r1(cv.highway.after) === 59.0 && Math.round(cv.highway.ceilingKm) === 7509, { b: cv.highway.before, a: cv.highway.after, c: cv.highway.ceilingKm });
ok("E3 town squares 51.9% -> 72.6%, ceiling 312", r1(cv.town.before) === 51.9 && r1(cv.town.after) === 72.6 && cv.town.ceilingCells === 312, cv.town);
ok("E3 people 62.2% -> 72.9%", r1(cv.people.before) === 62.2 && r1(cv.people.after) === 72.9, { b: cv.people.before, a: cv.people.after });
ok("E3 settlements ceiling 4,250", cv.settlements.ceiling === 4250, cv.settlements.ceiling);
// E5: the prefix ends at the plan's measures, starts with the back-ups, and equals a real rerun at a smaller budget
const last = im.prefix.at(-1), m = o.planner.measures;
ok("E5 prefix ends at the plan's measures", last.settlements === m.settlementsReached && last.urban === m.urbanCells && near(last.km, m.corridorKmClosed, 1e-9) && near(last.people, m.peopleReached, 1e-9), last);
ok("E5 prefix begins with the back-up sites", im.prefix.slice(0, o.planner.redundancy.count).every((x) => x.role === "redundancy"));
const r25 = eng.run({ ...base, "plan.budget": 2500 }).out.planner.measures; eng.run(base);
const at = im.prefix[r25.sites - 1];
ok("E5 prefix at the ₹2,500 lakh rerun's site count = the rerun's coverage", at.settlements === r25.settlementsReached && at.urban === r25.urbanCells && near(at.people, r25.peopleReached, 1e-9), { prefix: at, rerun: { s: r25.settlementsReached, u: r25.urbanCells } });
// E8, E9: per-unit sums reconcile with statewide totals
ok("E8 per-unit people reached sum <= statewide reached", im.units.reduce((t, u) => t + u.peopleReached, 0) <= m.peopleReached + 1e-6);
ok("E9 per-unit extra chargers sum = statewide unit sum", im.units.reduce((t, u) => t + u.extraChargers, 0) === o.statewide.unitSum.car, im.units.reduce((t, u) => t + u.extraChargers, 0));
// dependencies: a planner-only change must not recompute the trajectory; a demand change must not change the prefix
const tb = eng.run({ ...base, "plan.budget": 6000 }), rec = tb.trace.filter((t) => t.recomputed).map((t) => t.node);
ok("budget change recomputes impact, not trajectory", rec.includes("impact") && !rec.includes("trajectory"), rec);
const ad = eng.run({ ...base, "demand.adoption": 2 }).out; eng.run(base);
ok("adoption change moves demand but not the prefix", ad.trajectory.points.at(-1).demand > tr.points.at(-1).demand && ad.impact.prefix.at(-1).settlements === last.settlements);
const failed = checks.filter((c) => !c.ok);
console.log(JSON.stringify({ checks: checks.length, failed: failed.length, failures: failed }, null, 1));
process.exit(failed.length ? 1 : 0);
