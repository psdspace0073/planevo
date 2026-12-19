// Portion 7 checks: P49 untagged fuel category, P55 budget / target planning, P57-58 planning priority, P62 district-unit floor.
// Python parity: outputs/dynamic/planner_variant_parity_python.json (PYTHONPATH=src python -m evinfra.prediction.planner_variant_parity).
//   node tests/js/portion7_check.mjs
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { createEngine } from "../../src/engine/engine-core.js";
import { PRIORITIES, toSimple, limitPatch } from "../../src/engine/simple-view.js";

const ROOT = join(dirname(fileURLToPath(import.meta.url)), "..", "..");
const load = (p) => JSON.parse(readFileSync(join(ROOT, p), "utf8"));
const eng = createEngine(load("outputs/dynamic/engine_bundle.json"));
const D = Object.fromEntries(eng.PARAMS.map((d) => [d.id, structuredClone(d.def)])), PD = new Map(eng.PARAMS.map((d) => [d.id, d]));
const run = (p) => eng.run({ ...D, ...p }).out;
const checks = [], check = (name, ok, detail) => { checks.push({ name, ok: !!ok }); console.log(`${ok ? "PASS" : "FAIL"}  ${name}${ok ? "" : `  ${JSON.stringify(detail)}`}`); };
const jac = (a, b) => { let n = 0; for (const x of a) if (b.has(x)) n++; return n / new Set([...a, ...b]).size; };
const base = run({}), bp = base.planner;

// ---- defaults unchanged
check("default plan unchanged by Portion 7 (610 sites, no floor report)", bp.measures.sites === 610 && bp.floor === null, [bp.measures.sites, bp.floor]);
for (const v of [0]) { const o = run({ "plan.floor": v }).planner; check(`floor ${v} reproduces the default plan`, jac(o.chosenIds, bp.chosenIds) === 1 && o.floor === null); }

// ---- P62 floor
for (const [f, b] of [[1, 5000], [3, 5000], [10, 5000], [3, 500], [10, 1000]]) {
  const o = run({ "plan.floor": f, "plan.budget": b }).planner, fl = o.floor;
  const per = new Map(); for (const s of o.sites) if (s.unit >= 0) per.set(s.unit, (per.get(s.unit) || 0) + 1);
  const honest = fl.units.every((u, ui) => u.achieved === (per.get(ui) || 0) && u.met === (u.achieved >= f) && (u.met ? u.reason === null : !!u.reason));
  check(`floor ${f} at ₹${b} lakh: every unit reports requested and achieved, a short unit is never shown as met`, honest && fl.unitsShort === fl.units.filter((u) => !u.met).length);
  check(`floor ${f} at ₹${b} lakh: within budget, all floor sites eligible`, o.totalPublic <= b + 1e-6 && o.sites.every((s) => o.ineligible[s.i] === null));
  if (fl.unitsShort) check(`floor ${f} at ₹${b} lakh: the shortfall is a plan warning`, o.warnings.some((w) => w.startsWith(`Minimum of ${f} new sites`)));
}
{ const o = run({ "plan.floor": 3 }).planner; check("floor 3 at the default budget is met in every unit", o.floor.unitsShort === 0, o.floor.units.filter((u) => !u.met)); }
{ const u = bp.sites.find((s) => s.unit >= 0).unit, key = eng.M.units[u].key, o = run({ "plan.floor": 2, "grid.constrained": [key] }).planner, row = o.floor.units.find((r) => r.key === key);
  check("floor never forces a site into a grid-constrained unit; the unit is reported short with its reason", row.achieved === 0 && !row.met && /eligible/.test(row.reason), row); }
{ const ids = [...bp.chosenIds].slice(0, 5), o = run({ "plan.floor": 3, "plan.locks": { locked: [], excluded: ids, reasons: Object.fromEntries(ids.map((x) => [x, "test"])) } }).planner;
  check("floor respects officer exclusions", ids.every((x) => !o.chosenIds.has(x))); }
{ const o = run({ "plan.floor": 3, "plan.siteTarget": 40 }).planner; check("site target stops the floor and says why", o.measures.sites === 40 && o.floor.units.some((u) => /site target/.test(u.reason || ""))); }
{ const lo = run({ "plan.floor": 3, "plan.mode": "equity" }).planner, hi = run({ "plan.floor": 3, "plan.equity": 50 }).planner; check("floor works with every priority", lo.floor.unitsShort === 0 && hi.floor.unitsShort === 0); }

// ---- P49 untagged fuel category
{ const o = run({ "cost.fuelCategory": "B" }).planner, tagged = o.sites.filter((s) => s.kind === "fuel" && /^(brand|operator) tag/.test(s.categoryBasis));
  const assumed = o.sites.filter((s) => /modelled B by the planner setting/.test(s.categoryBasis));
  check("fuel B: untagged stations are B and labelled as assumed", assumed.length > 0 && assumed.every((s) => s.category === "B" && s.kind === "fuel"), assumed.length);
  check("fuel B: tagged stations keep their own evidence", tagged.every((s) => s.category === (/is a PSU OMC/.test(s.categoryBasis) ? "B" : "C")));
  check("fuel C (default): no site is labelled as assumed B", !bp.sites.some((s) => /modelled B/.test(s.categoryBasis)));
  check("fuel B changes costs and site choice, and only the planner", o.measures.sites !== bp.measures.sites && o.costs === undefined);
  eng.run(D); const tr = eng.run({ ...D, "cost.fuelCategory": "B" }).trace.filter((t) => t.recomputed).map((t) => t.node);
  check("fuel category recomputes the planner and what follows it, not supply, demand or gaps", tr.includes("planner") && !["supply", "fleet", "corridorGap", "urbanGap", "access"].some((n) => tr.includes(n)), tr); }
for (const bad of ["A", "X", null]) { let msg = null; try { run({ "cost.fuelCategory": bad }); } catch (e) { msg = e.message; } check(`fuel category ${bad} is refused`, /must be B or C/.test(msg || ""), msg); }

// ---- P55 budget or target
check("reference plan is labelled until a budget is entered", bp.warnings.some((w) => w.startsWith("Reference plan")));
{ const o = run({ "plan.budgetEntered": true }).planner; check("confirming the reference amount removes the label and changes nothing else", !o.warnings.some((w) => w.startsWith("Reference plan")) && jac(o.chosenIds, bp.chosenIds) === 1); }
{ const o = run({ "plan.budget": 2500 }).planner; check("an entered budget is not labelled as reference", !o.warnings.some((w) => w.startsWith("Reference plan")) && o.totalPublic <= 2500); }
{ const o = run({ "plan.siteTarget": 900 }).planner; check("a site target is not stopped by the reference budget: the plan reports the money it needs", o.measures.sites === 900 && o.totalPublic > 5000 && o.redundancy.count === 0 && o.verification.sites === 0, [o.measures.sites, o.totalPublic]); }
{ const o = run({ "plan.siteTarget": 900, "plan.budget": 6000 }).planner; check("with a site target, an entered budget still funds field checks and back-ups, but does not cap the sites", o.measures.sites === 900 && o.redundancy.count > 0); }
{ const a = run({ "plan.siteTarget": 100 }).planner, b = run({ "plan.siteTarget": 100, "plan.budget": 9000, "plan.verifyShare": 0, "plan.redundancyShare": 0 }).planner;
  check("site target: the budget amount does not change which sites are chosen", jac(a.chosenIds, b.chosenIds) === 1); }
{ const o = run({ "plan.goal": { metric: "people", share: 0.7 } }).planner; check("a coverage goal is not limited by the budget and plans no shares without an entered budget", o.goal.met && o.redundancy.count === 0); }
check("plan.budget says when it is not used", PD.get("plan.budget").inactive({ ...D, "plan.siteTarget": 5 }) && PD.get("plan.budget").inactive(D) === null);
{ const s = toSimple(D); check("Simple view: default limit is a budget", s.limit === "budget"); check("switching to a budget never clears the amount", !("plan.budget" in limitPatch("budget"))); }

// ---- P57-58 planning priority
check("three planning priorities map to engine settings: Efficiency, Balanced, Equity", ["value", "balanced", "fair"].every((k) => PRIORITIES[k]) && PRIORITIES.balanced.set["plan.equity"] === 50 && PRIORITIES.balanced.set["plan.mode"] === "efficiency" && PRIORITIES.fair.set["plan.mode"] === "equity" && PRIORITIES.value.set["plan.equity"] === 0);
check("default settings read as the Efficiency priority", toSimple(D).priority === "value");
{ const r = Object.fromEntries(["value", "balanced", "fair"].map((k) => [k, run(PRIORITIES[k].set).planner]));
  check("Efficiency reproduces the default plan", jac(r.value.chosenIds, bp.chosenIds) === 1);
  check("Balanced and Equity give distinct plans, ordered by people newly reached", r.value.measures.peopleReached < r.balanced.measures.peopleReached && r.balanced.measures.peopleReached < r.fair.measures.peopleReached && jac(r.balanced.chosenIds, r.fair.chosenIds) < 1);
  const e50 = run({ "plan.mode": "equity", "plan.equity": 50 }).planner;
  check("the equity slider has no effect with the Equity objective, and says so", jac(e50.chosenIds, r.fair.chosenIds) === 1 && /no effect/.test(PD.get("plan.equity").inactive({ ...D, "plan.mode": "equity" }) || "")); }

// ---- P50, P54 labels
check("P50 options are numbered", PD.get("grid.basis").options.every(([, l], i) => l.startsWith(`${i + 1}. `)));
check("P54 label", PD.get("grid.constrained").label === "ESCOM-reported grid-constrained units");
{ const o = run({ "grid.constrained": [eng.M.units[0].key] }).planner; check("P54 behaviour unchanged: no new sites in a constrained unit", !o.sites.some((s) => s.unit === 0 && s.intervention === "new" && s.role === "planner")); }

// ---- Python parity (pure planner and the stage 9 ladder)
let py = null; try { py = load("outputs/dynamic/planner_variant_parity_python.json").variants; } catch { py = null; }
check("Python planner variants present", py !== null);
for (const [name, v] of Object.entries(py || {})) {
  const o = run({ ...v.browser, ...(v.ladder ? {} : { "plan.verifyShare": 0, "plan.redundancyShare": 0 }) }).planner, ps = new Set(v.chosen_candidate_ids);
  const sites = v.ladder ? new Set(o.sites.filter((s) => s.role !== "verify").map((s) => s.id)) : o.chosenIds;
  check(`${name}: identical site set to Python`, jac(sites, ps) === 1, { browser: sites.size, python: ps.size, jaccard: jac(sites, ps) });
  check(`${name}: public cost equals Python`, Math.abs(o.sites.reduce((t, s) => t + s.cost.public, 0) - v.public_cost_inr_lakh) < 0.01, [o.sites.reduce((t, s) => t + s.cost.public, 0), v.public_cost_inr_lakh]);
  const cats = { A: 0, B: 0, C: 0 }; o.sites.forEach((s) => cats[s.category]++);
  check(`${name}: categories and assumed-B labels equal Python`, ["A", "B", "C"].every((k) => cats[k] === v.categories[k]) && o.sites.filter((s) => /modelled B/.test(s.categoryBasis)).length === v.assumed_b, [cats, v.categories]);
  if (v.floor) check(`${name}: floor achieved per unit equals Python`, v.floor.units.every((u) => { const b = o.floor.units.find((x) => x.key === u.key); return b && b.achieved === u.achieved && b.met === u.met; }));
}

const failed = checks.filter((c) => !c.ok);
console.log(`${checks.length - failed.length}/${checks.length} checks passed`);
process.exit(failed.length ? 1 : 0);
