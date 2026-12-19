// Checks of town (plan.town) and ESCOM-area planning, and of entered values for selects that accept them.  node tests/js/area_scope_check.mjs [--json]
// Town membership is checked against the Python-side ULB tag of each premises (dynamic_bundle), not the browser's own polygon test.
import { readFileSync } from "node:fs";
import { createEngine, sameScope, inTown } from "../../src/engine/engine-core.js";
import { escomAreas, escomOf, toSimple, validateChanges } from "../../src/engine/simple-view.js";
const eng = createEngine(JSON.parse(readFileSync(new URL("../../outputs/dynamic/engine_bundle.json", import.meta.url), "utf8"))), M = eng.M, base = eng.defaults();
const checks = [], check = (name, ok, got) => checks.push({ name, ok: !!ok, got });
const run = (p) => eng.run({ ...base, ...p }).out, ids = (o) => o.planner.sites.map((s) => s.id).join();

const b = run({});
check("default: no town, plan unchanged by an explicit null", base["plan.town"] === null && ids(run({ "plan.town": null })) === ids(b));

// ---- town
const T = "MYSURU", t = run({ "plan.town": T }), cand = new Map(M.cands.map((c) => [c.id, c]));
check(`${T}: plan is not empty`, t.planner.sites.length > 0, t.planner.sites.length);
check(`${T}: every new site carries the Python ULB tag ${T}`, t.planner.sites.filter((s) => s.intervention === "new").every((s) => cand.get(s.id).ulb === T));
const du = eng.run({ ...base, "plan.town": T }).out.demandUnits, town = M.towns.get(T);
check(`${T}: settlement need lies inside the town`, [...du.settlement.keys()].every((i) => inTown(town, M.P.lat[i], M.P.lon[i])), du.settlement.size);
check(`${T}: highway need lies inside the town`, [...du.corridor.keys()].every((i) => inTown(town, M.S.lat[i], M.S.lon[i])), du.corridor.size);
check(`${T}: town need is a subset of the statewide need`, [...du.settlement.keys()].every((i) => b.demandUnits.settlement.has(i)) && [...du.urban.keys()].every((ci) => b.demandUnits.urban.has(ci)));
check(`${T}: spends no more than the budget`, t.planner.totalPublic <= base["plan.budget"] + 1e-6, t.planner.totalPublic);
const g = run({ "plan.town": T, "plan.goal": { metric: "people", share: 0.99 } }).planner.goal;
check(`${T}: coverage goal measured inside the town only`, g && g.reached <= 1 && g.reached >= g.before, g);
const lockOut = M.cands.find((c) => c.ulb !== T && c.accessStatus === "eligible").id, w = run({ "plan.town": T, "plan.locks": { locked: [lockOut], excluded: [] } }).planner;
check(`${T}: a lock outside the town is refused with a warning`, !w.chosenIds.has(lockOut) && w.warnings.some((x) => x.includes(lockOut)));
const empty = [...M.towns.keys()].find((k) => !M.cands.some((c) => c.ulb === k));
check("a town with no mapped premises gives an empty plan, not an error", run({ "plan.town": empty }).planner.sites.length === 0, empty);
check("town and statewide plans are not the same scope", !sameScope(t, b) && sameScope(t, run({ "plan.town": T, "plan.budget": 100 })));
check("validation refuses an unknown town and accepts a held one", validateChanges({ "plan.town": "ATLANTIS" }, eng.PARAMS, M).length === 1 && validateChanges({ "plan.town": T }, eng.PARAMS, M).length === 0);
check("Simple view reads a town plan as 'town'", toSimple({ ...base, "plan.town": T }).area === "town");

// ---- ESCOM areas (groups of district units)
const A = escomAreas(M), names = Object.keys(A).sort();
check("four ESCOMs with section data; CESC not offered", names.join() === "BESCOM,GESCOM,HESCOM,MESCOM", names);
check("no district unit in two ESCOM areas", new Set(Object.values(A).flatMap((a) => a.units)).size === Object.values(A).reduce((n, a) => n + a.units.length, 0));
check("each area holds at least 98% of its units' sectioned premises", Object.values(A).every((a) => a.share >= 0.98), Object.fromEntries(names.map((k) => [k, +A[k].share.toFixed(4)])));
for (const k of names) {
  const o = run({ "plan.area": A[k].units }), tagged = o.planner.sites.filter((s) => cand.get(s.id) && cand.get(s.id).escom), inside = tagged.filter((s) => cand.get(s.id).escom === k).length;
  check(`${k}: plan equals the same district units ticked by hand, and ${">="}98% of tagged sites lie in ${k}`, ids(o) === ids(run({ "plan.area": [...A[k].units].reverse() })) && inside >= 0.98 * tagged.length, [inside, tagged.length]);
}
check("Simple view reads an ESCOM's units as 'escom'", toSimple({ ...base, "plan.area": A.BESCOM.units }, A).area === "escom" && escomOf(A, A.BESCOM.units).escom === "BESCOM" && toSimple({ ...base, "plan.area": A.BESCOM.units.slice(1) }, A).area === "districts");

// ---- entered values (d.custom): only the three continuous distance settings take them
const withCustom = eng.PARAMS.filter((d) => d.custom).map((d) => d.id).sort();
check("only continuous settings take an entered value: spacing, access, substation distance (Portion 4), GST and amenities (Portion 6)", withCustom.join() === "access.threshold,cost.gst,grid.maxSubKm,norm.spacing,norm.urbanK", withCustom);
const V = (id, v) => validateChanges({ [id]: v }, eng.PARAMS, M).length === 0;
check("entered values are checked for range and step", V("norm.spacing", 30) && !V("norm.spacing", 30.5) && !V("norm.spacing", 200) && V("grid.maxSubKm", 7.5) && !V("access.threshold", 0) && !V("demand.quantile", "p75"));
const gk = (s) => run({ "norm.spacing": s }).corridorGap.gapKm;
check("highway gap shrinks smoothly through entered spacings (25 -> 30 -> 40 km): no lookup table behind it", gk(30) < gk(25) && gk(40) < gk(30), [gk(25), gk(30), gk(40)]);
const at = (t) => run({ "access.threshold": t }).access.share;
check("under-served share falls smoothly through entered thresholds (10 -> 15 -> 20 km)", at(15) < at(10) && at(20) < at(15), [at(10), at(15), at(20)]);

const failed = checks.filter((c) => !c.ok);
if (process.argv.includes("--json")) console.log(JSON.stringify({ passed: checks.length - failed.length, total: checks.length, checks }, null, 1));
else { for (const c of checks) console.log(`${c.ok ? "PASS" : "FAIL"}  ${c.name}${c.ok ? "" : `  got ${JSON.stringify(c.got)}`}`); console.log(`\n${checks.length - failed.length}/${checks.length} passed`); }
process.exit(failed.length ? 1 : 0);
