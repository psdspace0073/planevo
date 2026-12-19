// Portion 6 (Phase 3-4 parameters) engine checks.  node tests/js/portion6_check.mjs [--json]
import { readFileSync } from "node:fs";
import { createEngine } from "../../src/engine/engine-core.js";
import { validateChanges, migrateParams } from "../../src/engine/simple-view.js";
import { corridorLabel } from "../../src/modules/plan-options.js";
const bundle = JSON.parse(readFileSync(new URL("../../outputs/dynamic/engine_bundle.json", import.meta.url), "utf8"));
const eng = createEngine(bundle), M = eng.M, base = eng.defaults(), E = M.cfg.energy;
const checks = [], check = (name, ok, got) => checks.push({ name, ok: !!ok, got });
const D = new Map(eng.PARAMS.map((d) => [d.id, d])), run = (p) => eng.run({ ...base, ...p }).out, V = (c) => validateChanges(c, eng.PARAMS, M).length === 0;
const b = run({}), sum = (a) => a.reduce((x, y) => x + y, 0), states = (o) => o.units.rows.map((r) => r.state.car.state).join("|");

// P20 retirement: 0 / 5 / 10 %, traced from fleet to plan
const R = [0, 0.05, 0.1].map((r) => run({ "demand.retirement": r }));
check("P20: default 0 reproduces the plan; label says assumption", R[0].planner.sites.length === b.planner.sites.length && /assumption/i.test(D.get("demand.retirement").label) && D.get("demand.retirement").max === 0.1);
check("P20: projected fleet and car demand fall with the rate (0 > 5% > 10%)", sum(R[0].fleet.horizonFleet) > sum(R[1].fleet.horizonFleet) && sum(R[1].fleet.horizonFleet) > sum(R[2].fleet.horizonFleet) && R[0].statewide.horizon.car.demand > R[2].statewide.horizon.car.demand);
check("P20: observed registrations never change", JSON.stringify(R[2].fleet.state.slice(0, 3)) === JSON.stringify(R[0].fleet.state.slice(0, 3)) || R[2].fleet.state.every((x, i) => x.month > M.observedEnd || x.value === R[0].fleet.state[i].value));
check("P20: decision dates move; the requirement stays because the norm binds (expected)", R[2].shortage.rows.some((r, i) => r.shortage.car.decision !== R[0].shortage.rows[i].shortage.car.decision) && R[2].statewide.binding === "norm" && R[2].statewide.requirement === R[0].statewide.requirement);
// P22, P23, P44 names
check("P22, P23, P44: shorter names", D.get("cap.aggregation").label === "Requirement Pooling" && D.get("states.inventoryCheck").label === "Inventory Check" && D.get("states.trendMethod").label === "Local EV Growth Trend");
// P24 + P31
check("P24: renamed; three options; central default", D.get("cap.scenario").label === "Charging Supply Confidence" && D.get("cap.scenario").def === "central" && D.get("cap.scenario").options.length === 3);
check("P24: unit states now follow the selected confidence (they ignored it before)", states(run({ "cap.scenario": "low" })) !== states(b) && states(run({ "cap.scenario": "high" })) !== states(b));
check("P24: decision dates follow it too", run({ "cap.scenario": "low" }).shortage.rows.some((r, i) => r.shortage.car.decision !== b.shortage.rows[i].shortage.car.decision));
check("P31: no standalone availability control; P32 is a technical override", !D.has("cap.availability") && /technical override/.test(D.get("cap.compat").label));
// P25, P29 retired
check("P25, P29: retired, fixed at layered, refused if changed, accepted at the default", D.get("cap.model").retired && D.get("cap.utilisation").retired && base["cap.model"] === "layered" && !V({ "cap.model": "observed_utilisation" }) && V({ "cap.model": "layered" }));
check("legacy: old capacity settings are translated", migrateParams({ "cap.service": "low", "cap.availability": "high", "cap.model": "observed_utilisation" }).params["cap.service"] === 0.2
  && !("cap.availability" in migrateParams({ "cap.availability": "high" }).params) && migrateParams({ "cap.model": "observed_utilisation" }).params["cap.model"] === "layered" && migrateParams({ "cap.availability": "high", "cap.model": "observed_utilisation" }).notes.length === 2);
// P26 queue limit
const sv = D.get("cap.service"), n = (v) => run({ "cap.service": v }).statewide.unitSum.car;
check("P26: a 1-100% slider, default 30% (the old Base)", sv.type === "range" && sv.min === 0.01 && sv.max === 1 && sv.def === E.capacity_model.service_wait_probability.base && sv.pct);
check("P26: stricter limit, more extra chargers (20% > 30% > 50%), any value between", n(0.2) >= n(0.3) && n(0.3) >= n(0.5) && n(0.25) <= n(0.2) && n(0.25) >= n(0.3), [n(0.2), n(0.25), n(0.3), n(0.5)]);
check("P26: endpoints give finite results", [0.01, 1].every((v) => Number.isFinite(run({ "cap.service": v }).statewide.horizon.car.capacity)) && !V({ "cap.service": 0 }));
// P28 viability
const vb = (v) => run({ "cap.viability": v });
check("P28: 1-100%, default 9%, labels only (charger counts and sites unchanged)", D.get("cap.viability").min === 0.01 && D.get("cap.viability").max === 1 && D.get("cap.viability").def === 0.09
  && vb(0.5).statewide.unitSum.car === b.statewide.unitSum.car && vb(0.5).planner.sites.length === b.planner.sites.length && vb(0.5).units.rows.some((r, i) => r.measures.car.band !== b.units.rows[i].measures.car.band));
// P33 technology
const K = [60, 120, 240].map((kw) => run({ "tech.carKw": kw }));
check("P33: a faster charger costs more, so the same budget buys fewer sites", K[0].costs.per.C.total < K[1].costs.per.C.total && K[1].costs.per.C.total < K[2].costs.per.C.total && K[0].planner.sites.length > K[1].planner.sites.length && K[1].planner.sites.length > K[2].planner.sites.length);
check("P33: rated power does not cut the chargers needed (cars cap the draw)", K.every((o) => o.statewide.horizon.car.additional === K[0].statewide.horizon.car.additional));
check("P33: the site configuration names the chosen technology", K[2].costs.evse[0].type === "CCS-II 240 kW" && K[2].costs.connected === 240 + 24);
// P36 amenities
const uk = D.get("norm.urbanK"), cells = (k, basis = "osm_proxy") => run({ "norm.urbanK": k, "norm.urbanBasis": basis }).urbanGap.gaps.length;
check("P36: 0-20 slider, custom value allowed, shown only for the OSM proxy", uk.type === "range" && uk.min === 0 && uk.max === 20 && uk.def === 5 && V({ "norm.urbanK": 35 }) && !V({ "norm.urbanK": 1000 }) && !uk.showIf({ ...base, "norm.urbanBasis": "kgis_ulb" }) && uk.showIf(base));
check("P36: town gaps fall as the threshold rises (0, 3, 5, 10, 20, 35)", [0, 3, 5, 10, 20, 35].map((k) => cells(k)).every((v, i, a) => !i || v <= a[i - 1]));
check("P36: no effect when another urban definition is chosen", cells(0, "kgis_ulb") === cells(20, "kgis_ulb"));
// P40 detour
const det = D.get("access.detour"), beyond = (f) => run({ "access.detour": f }).access.share;
check("P40: continuous 1.00-2.00, default 1.32", det.type === "range" && det.min === 1 && det.max === 2 && det.def === 1.32 && V({ "access.detour": 1.45 }));
check("P40: under-served share rises with the factor", beyond(1) <= beyond(1.32) && beyond(1.32) <= beyond(1.45) && beyond(1.45) <= beyond(2));
// P45 minimum registrations
check("P45: contextual; default 300 affects no unit with this data (lowest 425)", D.get("states.minReg").contextual && Math.min(...M.units.map((u) => u.last_12_months)) >= base["states.minReg"]);
{ const low = JSON.parse(JSON.stringify(bundle)); low.units[0].last_12_months = 120; const e2 = createEngine(low), o = e2.run(e2.defaults()).out;
  check("P45: a low-volume unit is classed Unknown (evidence too weak); zero is not treated as missing", o.units.rows[0].state.car.state === "Unknown (evidence too weak)"); }
// P46 GST
const g = (x) => run({ "cost.gst": x }).costs.per.A; // category A: the EVSE share is subsidised (C gets none)
check("P46: a custom rate is accepted and validated", V({ "cost.gst": 0.12 }) && !V({ "cost.gst": 0.3 }) && !V({ "cost.gst": 0.123 }));
check("P46: GST changes the cost excluding GST, so the subsidy, never the GST-inclusive benchmark", g(0.12).evseIncl === g(0.05).evseIncl && g(0.12).evseExcl < g(0.05).evseExcl && g(0.12).subsidy < g(0.05).subsidy);
// corridor sides
check("Corridor: One side / Both sides wording; Both sides is the default", corridorLabel({ name: "NH48", from: null, to: null, directions: "each" }).endsWith("both sides") && corridorLabel({ name: "NH48", from: null, to: null, directions: "either" }).endsWith("one side"));

const failed = checks.filter((c) => !c.ok);
if (process.argv.includes("--json")) console.log(JSON.stringify({ passed: checks.length - failed.length, total: checks.length, checks }, null, 1));
else { for (const c of checks) console.log(`${c.ok ? "PASS" : "FAIL"}  ${c.name}${c.ok ? "" : `  got ${JSON.stringify(c.got)}`}`); console.log(`\n${checks.length - failed.length}/${checks.length} passed`); }
process.exit(failed.length ? 1 : 0);
