// Overhaul Portion 1: the integrated operator-economics arithmetic must reproduce the former stand-alone calculator
// (outputs/financial_model/scenario_model.json, written by src/financial_model/build_financial_model.py) for every
// configuration x scenario, and the engine-linked site economics must follow the engine's PM E-DRIVE costs.
//   node tests/js/operator_economics_check.mjs   -> prints JSON { checks, failed }
import { readFileSync } from "node:fs";
import { pathToFileURL } from "node:url";
import { join } from "node:path";
const ROOT = new URL("../..", import.meta.url).pathname.replace(/^\/([A-Za-z]:)/, "$1");
const { calculate, resolveInputs, siteEconomics, portfolioEconomics, ECON_DEFAULT } = await import(pathToFileURL(join(ROOT, "src/modules/operator-economics.js")).href);
const { createEngine } = await import(pathToFileURL(join(ROOT, "src/engine/engine-core.js")).href);
const model = JSON.parse(readFileSync(join(ROOT, "outputs/financial_model/scenario_model.json"), "utf8"));
const checks = [];
const ok = (name, cond, detail) => checks.push({ name, ok: !!cond, detail });
const near = (a, b, tol = 0.6) => (a === null && b === null) || (Number.isFinite(a) && Number.isFinite(b) && Math.abs(a - b) <= tol);

for (const [cid, cfg] of Object.entries(model.configurations)) for (const sc of model.scenarios) {
  const r = calculate(cfg, model.common_defaults, sc), want = model.scenario_results_by_configuration[cid][sc.id].financial_metrics;
  const m = r.metrics;
  ok(`calculator ${cid}/${sc.id}`, r.status === "ok" && near(m.capex, want.initial_capex_inr) && near(m.energy, want.annual_energy_delivered_kwh) && near(m.revenue, want.annual_revenue_inr)
    && near(m.opex, want.annual_opex_inr) && near(m.margin, want.annual_operating_margin_inr) && near(m.breakEven, want.break_even_utilisation_rate_before_capex, 1e-5)
    && near(m.payback, want.simple_payback_years ?? null, 0.01), { got: { capex: m.capex, margin: m.margin, be: m.breakEven, pb: m.payback }, want: { capex: want.initial_capex_inr, margin: want.annual_operating_margin_inr, be: want.break_even_utilisation_rate_before_capex, pb: want.simple_payback_years } });
}
ok("invalid input rejected", calculate(model.configurations.dc_1port, model.common_defaults, { ...model.scenarios[1], utilisation_rate: 1.5 }).status === "invalid");

// engine link (tolerance INR 10: costs.per.total is rounded to 4 decimals of a lakh): CAPEX = engine total per category; operator share = total - public; responds to the upstream cost parameter
const eng = createEngine(JSON.parse(readFileSync(join(ROOT, "outputs/dynamic/engine_bundle.json"), "utf8")));
const out = eng.run(eng.defaults()).out, cfgE = eng.M.cfg;
const inp = resolveInputs(model, { ...ECON_DEFAULT }, out, cfgE);
for (const cat of ["A", "B", "C"]) {
  const e = siteEconomics(inp, out.costs, cat, inp.util, 0), per = out.costs.per[cat];
  ok(`engine CAPEX category ${cat}`, near(e.metrics.capex, per.total * 1e5 * inp.multiplier, 10) && near(e.publicInr, per.public * 1e5, 1) && near(e.operatorCapex, per.total * 1e5 - per.public * 1e5, 10), { capex: e.metrics.capex, total: per.total });
}
const out2 = eng.run({ ...eng.defaults(), "cost.upstream": 15 }).out;
ok("follows the engine upstream-cost parameter", siteEconomics(inp, out2.costs, "C", inp.util, 0).metrics.capex > siteEconomics(inp, out.costs, "C", inp.util, 0).metrics.capex);
const bes = resolveInputs(model, { ...ECON_DEFAULT, utilBasis: "bescom" }, out, cfgE);
ok("BESCOM basis uses the measured diagnostic", bes.util === cfgE.energy.capacity_model.observed_utilisation_24h.base, bes.util);
const dem = resolveInputs(model, { ...ECON_DEFAULT, utilBasis: "demand" }, out, cfgE);
ok("demand basis uses the engine's statewide car demand / nameplate", dem.util === out.statewide.horizon.car.measures.uNameplate, dem.util);
const pf = portfolioEconomics(resolveInputs(model, { ...ECON_DEFAULT, utilBasis: "unit" }, out, cfgE), out, { ...ECON_DEFAULT, utilBasis: "unit" });
ok("by-unit basis assesses every planned site with a unit estimate", pf.assessed > 0 && pf.assessed <= pf.total && pf.viable <= pf.assessed, pf);
const failed = checks.filter((c) => !c.ok);
console.log(JSON.stringify({ checks: checks.length, failed: failed.length, failures: failed }, null, 1));
process.exit(failed.length ? 1 : 0);
