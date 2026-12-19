// Financial Plan checks: the aggregation (src/engine/finance-summary.js) reconciles with the engine's own totals, district rows
// add up to the project cost, funding adds up to cost, and Phase 4 / Phase 5 settings reach it only through the engine.
//   node tests/js/financial_plan_check.mjs
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { createEngine } from "../../src/engine/engine-core.js";
import { financeSummary } from "../../src/engine/finance-summary.js";

const ROOT = join(dirname(fileURLToPath(import.meta.url)), "..", "..");
const eng = createEngine(JSON.parse(readFileSync(join(ROOT, "outputs/dynamic/engine_bundle.json"), "utf8")));
const D = eng.defaults(), M = eng.M;
const checks = [], check = (name, ok, detail) => { checks.push(!!ok); console.log(`${ok ? "PASS" : "FAIL"}  ${name}${ok ? "" : `  ${JSON.stringify(detail)}`}`); };
const at = (p) => { const params = { ...D, ...p }, out = eng.run(params).out; return { out, params, F: financeSummary(out, M) }; };
const near = (v, tol = 1e-6) => Math.abs(v) <= tol;
// the engine rounds each site's total, public and operator to 4 decimals (₹ lakh) but not its components: allow 1e-4 per site
const reconciles = (label, { F }) => check(`${label}: every reconciliation is zero (within the engine's per-site rounding)`, Object.values(F.check).every((v) => near(v, 1e-4 * F.all.sites + 1e-6)), F.check);

const base = at({});
reconciles("defaults", base);
check("defaults: project cost = public + operator", near(base.F.totals.projectCost - base.F.totals.publicReq - base.F.totals.operator), base.F.totals);
check("defaults: reference budget is not 'entered' and there is no gap", !base.F.budget.entered && base.F.budget.gap === 0 && base.F.budget.limiting);
check("defaults: public requirement within the budget", base.F.totals.publicReq <= base.F.budget.value + 1e-6);

// Phase 4: GST, other funding and upstream cost reach the Financial Plan through the engine
const gst = at({ "cost.gst": 0.18 });
reconciles("GST 18%", gst);
check("GST 18%: GST line grows per site", gst.F.all.gst / gst.F.all.sites > base.F.all.gst / base.F.all.sites, [gst.F.all.gst, base.F.all.gst]);
const other = at({ "cost.otherFunding": 2 });
reconciles("other funding ₹2 lakh", other);
check("other funding: other-public line > 0 and equals the engine's per-site 'other' (capped at cost)", other.F.all.other > 0 && near(other.F.all.other - other.out.planner.sites.reduce((t, s) => t + (s.cost.public - Math.min(s.cost.subsidy, s.cost.public)), 0)));
const up = at({ "cost.upstream": 20 });
check("entered grid cost: upstream per site = 20", up.F.sites.filter(({ s }) => s.intervention !== "upgrade").every(({ x }) => near(x.upstream - 20)));

// Phase 5: interventions, budget, target
const mixed = at({ "plan.interventions": "mixed" });
reconciles("mixed interventions", mixed);
check("mixed: new + upgrade = all", near(mixed.F.byKind.new.total + mixed.F.byKind.upgrade.total - mixed.F.all.total) && mixed.F.all.upgrades === mixed.out.planner.measures.upgrades);
const target = at({ "plan.siteTarget": 900, "plan.budget": 2000, "plan.budgetEntered": true });
reconciles("site target with a small entered budget", target);
check("site target: budget not limiting, funding gap = requirement − budget", !target.F.budget.limiting && near(target.F.budget.gap - Math.max(0, target.F.totals.publicReq - 2000)) && target.F.budget.gap > 0, target.F.budget);
const small = at({ "plan.budget": 1000, "plan.budgetEntered": true });
reconciles("entered budget ₹10 crore", small);
check("entered budget: remaining = budget − requirement ≥ 0", small.F.budget.entered && near(small.F.budget.remaining - (1000 - small.F.totals.publicReq)) && small.F.budget.remaining >= -1e-6);

// ---- regressions from the financial-plan dynamicity audit
// F1: a comparison plan is summarised from its own output: its car-charger power, verification cost and budget, even after
// another plan has run (the workspace keeps state.cmpOut across runs)
const cmpRun = eng.run({ ...D, "plan.interventions": "mixed", "tech.carKw": 60, "plan.verifyCost": 0.5, "plan.budget": 3000, "plan.budgetEntered": true }).out;
eng.run({ ...D, "plan.interventions": "mixed", "tech.carKw": 120, "plan.verifyCost": 1, "plan.budget": 7000, "plan.budgetEntered": true });
const cF = financeSummary(cmpRun, M), cm = cmpRun.planner.measures;
check("F1: comparison plan kW uses its own 60 kW car charger", cm.upgrades > 0 && cF.all.kw === (cm.sites - cm.upgrades) * cmpRun.costs.connected + cm.upgrades * 60, [cF.all.kw, cm.sites, cm.upgrades]);
check("F1: comparison plan budget is its own (₹30 crore, entered)", cF.budget.value === 3000 && cF.budget.entered, cF.budget);
check("F1: comparison plan verification by unit adds up to its own verification spend", near(cF.check.verifyUnitsVsEngine) && near(cF.totals.verify - cmpRun.planner.verification.cost), cF.check);
// F6: unit costs are infrastructure only; project cost = infrastructure + verification; public = central + other + verification
const v1 = at({ "plan.verifyCost": 1 });
reconciles("verification ₹1 lakh per check", v1);
check("F6: verification is outside the unit costs", v1.F.totals.verify > 0 && near(v1.F.totals.perChargingPoint - v1.F.all.total / v1.F.all.chargers) && near(v1.F.totals.perKw - v1.F.all.total / v1.F.all.kw) && near(v1.F.totals.perSite - v1.F.all.total / v1.F.all.sites), v1.F.totals);
check("F6: project cost = infrastructure + verification; public = PM E-DRIVE + other + verification", near(v1.F.totals.projectCost - v1.F.totals.infra - v1.F.totals.verify) && near(v1.F.totals.publicReq - v1.F.totals.central - v1.F.totals.otherPublic - v1.F.totals.verify, 1e-3), v1.F.totals);
// F7: the budget rules are read from the planner, the same flag the engine planned with
check("F7: budget flags come from the planner", base.F.budget.entered === base.out.planner.budget.entered && base.F.budget.limiting === base.out.planner.budget.limiting && base.F.budget.value === base.out.planner.budget.value);
const tgtOnly = at({ "plan.siteTarget": 300 });
check("F7: a site target with no entered budget is not limiting and has no gap", !tgtOnly.F.budget.limiting && !tgtOnly.F.budget.entered && tgtOnly.F.budget.gap === 0);
// F2: the uniform-costing statement carries the plan's own per-site cost
const k120 = at({ "tech.carKw": 120 }), u20 = at({ "cost.upstream": 20 });
check("F2: uniform new-site cost follows the charger power and the grid cost", near(base.F.uniform.newSite - base.out.costs.per.C.total) && near(k120.F.uniform.newSite - k120.out.costs.per.C.total) && k120.F.uniform.newSite > base.F.uniform.newSite && near(u20.F.uniform.upstream - 20) && u20.F.uniform.upstreamUser, [base.F.uniform, k120.F.uniform.newSite, u20.F.uniform.upstream]);
check("F2: with new sites only, cost per site shows the per-site benchmark exactly (no division noise)", base.F.totals.perSite === base.out.costs.per.C.total, [base.F.totals.perSite, base.out.costs.per.C.total]);
check("F2: every new site in a plan has the same total (what the statement says)", new Set(base.out.planner.sites.filter((s) => s.intervention !== "upgrade").map((s) => s.cost.total)).size === 1);
// F8: other public funding is added to upgrades too (stated in the control help)
const oU = at({ "plan.interventions": "mixed", "cost.otherFunding": 2 });
check("F8: other public funding applies to upgrades as well as new sites", oU.out.costs.per.U.other === 2 && oU.F.byKind.upgrade.other > 0, oU.out.costs.per.U);

const failed = checks.filter((x) => !x).length;
console.log(`${checks.length - failed}/${checks.length} passed`);
process.exit(failed ? 1 : 0);
