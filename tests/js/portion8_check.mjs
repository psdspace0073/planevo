// Portion 8 checks: P64 candidate premise types (incl. commercial hosts, S72) and P65 locks / exclusions.
// Python parity: outputs/dynamic/portion8_parity_python.json (PYTHONPATH=src python -m evinfra.prediction.portion8_parity).
//   node tests/js/portion8_check.mjs
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { createEngine } from "../../src/engine/engine-core.js";
import { migrateParams } from "../../src/engine/simple-view.js";
import { taxonomy, typeOfKind, expandKinds, hostingOf } from "../../src/engine/premise-types.js";
import { applyLock, lockRows, lockedCost, EMPTY_LOCKS } from "../../src/engine/candidate-locks.js";

const ROOT = join(dirname(fileURLToPath(import.meta.url)), "..", "..");
const load = (p) => JSON.parse(readFileSync(join(ROOT, p), "utf8"));
const bundle = load("outputs/dynamic/engine_bundle.json"), eng = createEngine(bundle), M = eng.M;
const D = Object.fromEntries(eng.PARAMS.map((d) => [d.id, structuredClone(d.def)])), PD = new Map(eng.PARAMS.map((d) => [d.id, d]));
const run = (p) => eng.run({ ...D, ...p }).out;
const pure = { "plan.verifyShare": 0, "plan.redundancyShare": 0 };
const checks = [], check = (name, ok, detail) => { checks.push({ name, ok: !!ok }); console.log(`${ok ? "PASS" : "FAIL"}  ${name}${ok ? "" : `  ${JSON.stringify(detail)}`}`); };
const jac = (a, b) => { let n = 0; for (const x of a) if (b.has(x)) n++; const u = new Set([...a, ...b]).size; return u ? n / u : 1; }; // two empty plans agree
const TAX = taxonomy(bundle.config), TYPE = typeOfKind(TAX), base = run({}), bp = base.planner;

// ---- taxonomy is the Python one and defaults are unchanged
check("bundle carries planner.premise_types", !!bundle.config.planner.premise_types);
check("default premise types are the four Design doc types", JSON.stringify(D["plan.kinds"]) === JSON.stringify(["fuel", "parking", "bus_station", "government"]), D["plan.kinds"]);
check("every bundle candidate kind maps to one premise type", M.cands.every((c) => TYPE.has(c.kind)), [...new Set(M.cands.filter((c) => !TYPE.has(c.kind)).map((c) => c.kind))]);
check("commercial types are offered (premises present)", ["mall", "retail_centre", "office_park", "hotel", "market", "wayside"].every((k) => PD.get("plan.kinds").options.some(([v]) => v === k)), PD.get("plan.kinds").options.map(([v]) => v));
check("default plan unchanged by Portion 8 (610 sites)", bp.measures.sites === 610, bp.measures.sites);
check("no commercial premise in the default plan", bp.sites.every((s) => TAX.types[s.premiseType] ? TAX.types[s.premiseType].group !== "commercial" : true));
check("legacy 'kgis_public' expands to the three K-GIS types", [...expandKinds(["fuel", "kgis_public"], TAX)].sort().join() === "depot,fuel,kgis_bus,rail_metro");
const legacy = run({ "plan.kinds": [...D["plan.kinds"], "kgis_public"] }).planner, split = run({ "plan.kinds": [...D["plan.kinds"], "kgis_bus", "rail_metro", "depot"] }).planner;
check("a saved plan with 'kgis_public' gives the same plan as the three types", jac(legacy.chosenIds, split.chosenIds) === 1);
const mig = migrateParams({ "plan.kinds": ["fuel", "kgis_public"] });
check("migrateParams translates 'kgis_public' with a note", mig.params["plan.kinds"].join() === "fuel,kgis_bus,rail_metro,depot" && mig.notes.length === 1, mig);

// ---- selection changes the pool and the plan
const all = Object.keys(TAX.types), allP = run({ "plan.kinds": all }).planner, comm = run({ "plan.kinds": ["mall", "retail_centre", "office_park", "hotel", "market", "wayside"] }).planner;
check("all types: more eligible candidates than the default", allP.eligibleCount > bp.eligibleCount, [allP.eligibleCount, bp.eligibleCount]);
check("all types: commercial premises are selected", allP.sites.some((s) => TAX.types[s.premiseType] && TAX.types[s.premiseType].group === "commercial"));
check("commercial only: every planned site is commercial and Category C", comm.sites.length > 0 && comm.sites.every((s) => TAX.types[s.premiseType].group === "commercial" && s.category === "C"));
check("commercial sites carry a hosting status, never 'agreement_confirmed' without a record", comm.sites.every((s) => ["potential_host", "operator_known"].includes(s.hosting)));
for (const t of ["mall", "market", "retail_centre", "wayside"]) { const o = run({ "plan.kinds": [t] }).planner; check(`only ${t}: plan uses that type only`, o.sites.length > 0 && o.sites.every((s) => s.premiseType === t), o.sites.length); }
for (const t of ["hotel", "office_park"]) {
  const o = run({ "plan.kinds": [t] }).planner, u = run({ "plan.kinds": [t], "plan.unconfirmed": true }).planner;
  check(`only ${t}: access not confirmed, so nothing until unconfirmed premises are allowed`, o.sites.length === 0 && u.sites.length > 0 && u.sites.every((s) => s.premiseType === t), [o.sites.length, u.sites.length]); }
check("a commercial premise near another candidate is flagged, not dropped", M.cands.some((c) => c.samePremise));
const missing = M.cands.filter((c) => TAX.types[TYPE.get(c.kind)].group === "commercial" && c.footprint === null);
check("commercial premises without a mapped footprint stay candidates (missing is not zero)", missing.length > 0 && missing.some((c) => allP.ineligible[c.idx] === null));

// ---- hosting status
const mall = M.cands.find((c) => c.kind === "mall" && c.accessStatus === "eligible");
check("hosting: private premise with no agreement is a potential host or operator-known", ["potential_host", "operator_known"].includes(hostingOf(mall, D)));
check("hosting: an officer access and permission record confirms the agreement", hostingOf(mall, { ...D, "plan.accessOverrides": { [mall.id]: { access: "a", permission: "b" } } }) === "agreement_confirmed");
check("hosting: an officer exclusion makes it not available", hostingOf(mall, { ...D, "plan.locks": { locked: [], excluded: [mall.id] } }) === "not_available");

// ---- P65 locks
const L = applyLock(applyLock(EMPTY_LOCKS(), "lock", "a"), "exclude", "a");
check("lock and exclude are exclusive (latest wins)", L.locked.length === 0 && L.excluded.join() === "a");
check("applying the same action twice undoes it", applyLock(applyLock(EMPTY_LOCKS(), "lock", "a"), "lock", "a").locked.length === 0);
const ex = [...bp.chosenIds].slice(0, 3), oEx = run({ "plan.locks": { locked: [], excluded: ex } }).planner;
check("excluded sites are never selected", ex.every((x) => !oEx.chosenIds.has(x)));
const lk = run({ "plan.kinds": [...D["plan.kinds"], "mall"], "plan.locks": { locked: [mall.id], excluded: [] } }).planner;
check("a locked commercial site is planned with role 'locked'", lk.sites.some((s) => s.id === mall.id && s.role === "locked"));
const lkOff = run({ "plan.locks": { locked: [mall.id], excluded: [] } }).planner;
check("a lock on an unselected premise type is reported, not planned", !lkOff.chosenIds.has(mall.id) && lkOff.warnings.some((w) => w.startsWith(mall.id) && /premise type/.test(w)));
const many = [...bp.chosenIds].slice(0, 40), over = run({ "plan.budget": 100, "plan.budgetEntered": true, "plan.locks": { locked: many, excluded: [] } }).planner;
check("unaffordable locks are reported and the budget holds", over.warnings.some((w) => /budget exhausted/.test(w)) && over.measures.publicCost <= 100 + 1e-6, [over.measures.publicCost, over.warnings.length]);
check("locked cost is counted from the planner's per-site costs", Math.abs(lockedCost({ locked: many.slice(0, 2), excluded: [] }, M, base) - bp.sites.filter((s) => many.slice(0, 2).includes(s.id)).reduce((t, s) => t + s.cost.public, 0)) < 1e-6);
check("change list shows each lock's outcome", lockRows({ locked: [mall.id], excluded: [] }, M, run({ "plan.locks": { locked: [mall.id], excluded: [] } }))[0].outcome.includes("premise type"));

// ---- Python parity
let py = null; try { py = load("outputs/dynamic/portion8_parity_python.json").variants; } catch { py = null; }
check("Python Portion 8 variants present", py !== null);
for (const [name, v] of Object.entries(py || {})) {
  const o = run({ ...pure, ...v.browser }).planner, ps = new Set(v.chosen_candidate_ids);
  check(`${name}: identical site set to Python`, jac(o.chosenIds, ps) === 1 && o.chosenIds.size === ps.size, { browser: o.chosenIds.size, python: ps.size, jaccard: jac(o.chosenIds, ps) });
  check(`${name}: public cost equals Python`, Math.abs(o.measures.publicCost - v.public_cost_inr_lakh) < 0.01, [o.measures.publicCost, v.public_cost_inr_lakh]);
  const warned = new Set(o.warnings.map((w) => w.split(" ")[0]).filter((x) => /^KA-/.test(x)));
  check(`${name}: the same locks are reported as not planned`, v.warned_ids.every((x) => warned.has(x)) && [...warned].every((x) => v.warned_ids.includes(x)), { browser: [...warned], python: v.warned_ids });
}

const failed = checks.filter((c) => !c.ok);
console.log(`${checks.length - failed.length}/${checks.length} checks passed`);
process.exit(failed.length ? 1 : 0);
