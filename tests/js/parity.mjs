// Parity test: the browser engine (src/engine/engine-core.js) at baseline parameters must reproduce
// the Python engine's saved outputs (outputs/prediction/*.json). Also times cold and cached reruns.
//   node tests/js/parity.mjs            -> prints a report, exit code 1 on any failure
//   node tests/js/parity.mjs --json     -> machine-readable result (used by tests/unit/test_dynamic_engine.py)
import { readFileSync, writeFileSync } from "node:fs";
import { execFileSync } from "node:child_process";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";
import { createEngine, rnd, kpis as kpisOf, landScreen } from "../../src/engine/engine-core.js";
import { corroboratedOnly } from "../../src/engine/decision-support.js";

const ROOT = join(dirname(fileURLToPath(import.meta.url)), "..", "..");
const load = (p) => JSON.parse(readFileSync(join(ROOT, p), "utf8"));
const bundle = load("outputs/dynamic/engine_bundle.json");
const gap = load("outputs/prediction/gap_layers.json"), req = load("outputs/prediction/requirements.json");
const port = load("outputs/prediction/portfolio.json"), ds = load("outputs/prediction/decision_support.json");
const cost = load("outputs/prediction/pmedrive_costing.json");

const checks = [];
const check = (name, got, want, tol = 0) => {
  const ok = typeof want === "number" && typeof got === "number" ? Math.abs(got - want) <= tol : JSON.stringify(got) === JSON.stringify(want);
  checks.push({ name, ok, got, want });
};

const eng = createEngine(bundle);
const base = eng.defaults();
let t = performance.now();
const { out } = eng.run(base);
const coldMs = performance.now() - t;

// ---- gaps (stage 3)
for (const S of [15, 20, 25]) {
  const r = S === 20 ? out : eng.run({ ...base, "norm.spacing": S }).out;
  const py = gap.g1_corridor.runs[`dc_car|all|S${S}`];
  check(`G1 gap km S${S}`, rnd(r.corridorGap.gapKm, 1), py.gap_km, 0.05);
  check(`G1 sites needed one side S${S}`, r.corridorGap.sitesOneSide, py.sites_needed_one_side);
  check(`G1 gap segments S${S}`, r.corridorGap.segments, py.gap_segments);
}
check("G1 gap km grade A only (listings in two or more sources; the retired grade control, now a site removal)", rnd(eng.run({ ...base, ...corroboratedOnly(base, eng.M) }).out.corridorGap.gapKm, 1), gap.g1_corridor.runs["dc_car|gradeA|S20"].gap_km, 0.05);
for (const k of [3, 5, 10]) check(`G2 urban gap cells k${k}`, eng.run({ ...base, "norm.urbanK": k }).out.urbanGap.gaps.length, gap.g2_urban_grid.runs[`all_public|all|k${k}|R3`].gap_cells);
for (const th of [5, 10, 20]) {
  const r = eng.run({ ...base, "access.threshold": th }).out, py = gap.g3_access.runs[`car_capable|all|f${bundle.config.access.detour_factor.value}`].thresholds[String(th)];
  check(`G3 car access beyond ${th} km`, rnd(r.access.share, 4), py.share_beyond);
  if (py.population_share_beyond !== undefined) {
    check(`G3 population share beyond ${th} km (S37)`, rnd(r.access.popShare, 4), py.population_share_beyond);
    check(`G3 people beyond ${th} km (S37)`, rnd(r.access.popBeyond, 0), py.population_beyond, 1);
  }
}

// ---- statewide energy requirement (stage 4)
for (const hz of ["2027-12", "2030-12"]) {
  const r = eng.run({ ...base, "demand.horizon": hz }).out.statewide.horizon, py = req.energy_requirement[hz].base;
  for (const f of ["car", "lev"]) {
    check(`D ${f} ${hz}`, rnd(r[f].demand, 1), py[f].demand_kwh_day, 0.15);
    check(`C ${f} ${hz}`, rnd(r[f].capacity, 1), py[f].allocated_capacity_kwh_day, 0.15);
    check(`n ${f} ${hz}`, r[f].additional, py[f].additional_chargers);
    if (py[f].measures) { // layered capacity measures (nameplate, operational, practical) and band
      for (const [k, pk] of [["nameplate", "nameplate_kwh_day"], ["operational", "operational_kwh_day"], ["practical", "practical_kwh_day"]])
        check(`${k} ${f} ${hz}`, rnd(r[f].measures[k], 1), py[f].measures[pk], 0.15);
      check(`band ${f} ${hz}`, r[f].measures.band, py[f].measures.band);
      check(`n viable ${f} ${hz}`, r[f].measures.nViable, py[f].measures.additional_chargers_before_viability_floor);
    }
  }
}
const layered = bundle.config.energy.capacity_model.value === "layered";
for (const [name, q, u, cap] of [["central_low", "p10", "high", "high"], ["central_high", "p90", "low", "low"]]) {
  const lv = layered ? { "cap.service": bundle.config.energy.capacity_model.service_wait_probability[u], "cap.power": u } : { "cap.utilisation": bundle.config.energy.utilisation[u] };
  const r = eng.run({ ...base, "demand.quantile": q, ...lv, "cap.scenario": cap }).out.statewide.horizon;
  check(`n car 2027-12 ${name}`, r.car.additional, req.energy_requirement["2027-12"][name].car.additional_chargers);
}
const rc = req.requirement_car_family.base;
check("norm sites (corridor + urban)", out.statewide.norm, rc.norm_sites_corridor_plus_urban);
check("requirement 2027-12", out.statewide.requirement, rc.requirement_2027_12);
// round 2: energy requirement as the sum of unit shortfalls (and the statewide-net diagnostic beside it)
check("energy unit-sum car 2027-12", out.statewide.unitSum.car, rc.energy_unit_sum_2027_12);
check("units short (car) 2027-12", out.statewide.unitSum.unitsShortCar, rc.units_short_car_2027_12);
check("energy unit-sum car 2030-12", eng.run({ ...base, "demand.horizon": "2030-12" }).out.statewide.unitSum.car, rc.energy_unit_sum_2030_12);
check("statewide-net option = previous figure", eng.run({ ...base, "cap.aggregation": "state" }).out.statewide.energyCar, rc.energy_statewide_net_2027_12);

// ---- district units: capacity, states, shortage (stage 4)
let unitFail = 0;
for (const py of req.district_units.rows) {
  const js = out.shortage.rows.find((r) => r.key === py.unit_key);
  const sameNum = (a, b) => Math.abs(rnd(a, 1) - b) <= 0.15;
  const ok = sameNum(js.demand.car, py.demand_kwh_day_base.car) && sameNum(js.demand.lev, py.demand_kwh_day_base.lev)
    && ["low", "central", "high"].every((c) => sameNum(js.caps[c].car, py.capacity_kwh_day[c].car) && sameNum(js.caps[c].lev, py.capacity_kwh_day[c].lev))
    && ["car", "lev"].every((f) => js.ratio[f] === py.demand_to_capacity_central[f] && js.state[f].state === py.region_state[f].state
      && JSON.stringify(js.state[f].borderline || []) === JSON.stringify(py.region_state[f].borderline || [])
      && py.capacity_gap[f].startsWith(js.capGap[f]) && JSON.stringify(js.shortage[f].byScenario) === JSON.stringify(py.shortage[f].shortage_month_by_capacity_scenario)
      && (!py.capacity_band || (js.measures[f].band === py.capacity_band[f] && sameNum(js.measures[f].practical, py.capacity_measures_central_kwh_day[f].practical)
        && sameNum(js.measures[f].nameplate, py.capacity_measures_central_kwh_day[f].nameplate) && sameNum(js.measures[f].operational, py.capacity_measures_central_kwh_day[f].operational))));
  if (!ok) { unitFail++; checks.push({ name: `unit ${py.unit_key} detail`, ok: false, got: { d: js.demand, caps: js.caps, ratio: js.ratio, st: [js.state.car.state, js.state.lev.state], cg: js.capGap, sh: js.shortage.car.byScenario },
    want: { d: py.demand_kwh_day_base, caps: py.capacity_kwh_day, ratio: py.demand_to_capacity_central, st: [py.region_state.car.state, py.region_state.lev.state], cg: py.capacity_gap, sh: py.shortage.car.shortage_month_by_capacity_scenario } }); }
}
check("units matching Python (29)", req.district_units.rows.length - unitFail, req.district_units.rows.length);
if (req.district_units.capacity_band_counts) for (const f of ["car", "lev"]) {
  const js = {}; for (const r of out.shortage.rows) js[r.measures[f].band] = (js[r.measures[f].band] || 0) + 1;
  check(`unit capacity bands ${f}`, Object.fromEntries(Object.entries(js).sort()), Object.fromEntries(Object.entries(req.district_units.capacity_band_counts[f]).sort()));
}
const decJs = out.shortage.rows.map((r) => r.shortage.car.decision), decPy = req.district_units.rows.map((r) => (r.shortage.car.decision_month_central && typeof r.shortage.car.decision_month_central === "object" ? r.shortage.car.decision_month_central.base : r.shortage.car.decision_month_central));
check("decision months (central, configured base lead)", decJs, decPy);

// ---- costs (stage 5)
for (const c of ["A", "B", "C"]) check(`public cost cat ${c}`, out.costs.per[c].public, cost.per_category[c].public_cost, 1e-9);

// ---- planner (stage 6): pure planner = portfolio.json; ladder = decision_support intervention portfolios
for (const mode of ["efficiency", "equity"]) {
  const r = eng.run({ ...base, "plan.mode": mode, "plan.verifyShare": 0, "plan.redundancyShare": 0 }).out.planner, py = port.portfolios[mode];
  check(`planner ${mode} sites`, r.measures.sites, py.measures.sites);
  check(`planner ${mode} public cost`, rnd(r.measures.publicCost, 3), py.measures.public_cost_inr_lakh, 0.002);
  check(`planner ${mode} objective`, rnd(r.objective, 6), py.measures.objective, 2e-6);
  const pySet = new Set(port.sites[mode].map((s) => s.candidate_id));
  const inter = [...r.chosenIds].filter((x) => pySet.has(x)).length;
  check(`planner ${mode} identical site set (Jaccard)`, inter / new Set([...r.chosenIds, ...pySet]).size, 1, 0);
  const ip = ds.intervention_portfolios[mode], rl = eng.run({ ...base, "plan.mode": mode }).out.planner;
  check(`ladder ${mode} verification sites`, rl.verification.sites, ip.field_verification.sites_planned);
  check(`ladder ${mode} redundancy sites`, rl.redundancy.count, ip.redundancy_sites.count);
  check(`ladder ${mode} new sites`, rl.newSites.count, ip.new_sites_from_planner.count);
  check(`ladder ${mode} total public cost`, rnd(rl.totalPublic, 3), ip.total_public_cost_inr_lakh, 0.002);
}

// ---- equity priority slider (plan.equity) = planner.coverage.equity_priority  [planner_method_study equity_sweep]
{
  let sweep = null;
  try { sweep = load("outputs/planner/planner_method_study.json").equity_sweep; } catch (e) { sweep = null; }
  if (sweep) for (const lv of ["50", "100"]) {
    const py = sweep.by_level[lv], o = eng.run({ ...base, "plan.equity": Number(lv), "plan.verifyShare": 0, "plan.redundancyShare": 0 }).out.planner;
    const ps = new Set(py.chosen_candidate_ids), inter = [...o.chosenIds].filter((x) => ps.has(x)).length;
    check(`equity ${lv}% identical site set (Jaccard)`, inter / new Set([...o.chosenIds, ...ps]).size, 1, 0);
    check(`equity ${lv}% objective`, rnd(o.objective, 6), py.objective, 2e-6);
    check(`equity ${lv}% under-served settlements reached`, o.measures.settlementsReached, py.underserved_settlements_reached);
  }
}

// ---- Phase 1 S68 options (grid.basis, grid.maxSubKm, grid.dtScreen, norm.urbanBasis)  [phase1_integration_study]
{
  let st = null;
  try { st = load("outputs/phase1/phase1_integration_study.json"); } catch (e) { st = null; }
  check("phase1 study present", st !== null, true);
  if (st) {
    const pure = { ...base, "plan.verifyShare": 0, "plan.redundancyShare": 0 };
    const same = (name, o, py, excludedRe, excluded) => {
      const ps = new Set(py.chosen_candidate_ids), inter = [...o.chosenIds].filter((x) => ps.has(x)).length;
      check(`${name} identical site set (Jaccard)`, inter / new Set([...o.chosenIds, ...ps]).size, 1, 0);
      check(`${name} objective`, rnd(o.objective, 6), py.objective, 2e-6);
      if (excludedRe) check(`${name} candidates excluded`, o.ineligible.filter((r) => r && excludedRe.test(r)).length, excluded);
    };
    const bands = (o) => { const n = {}; for (const s of o.sites) n[s.gridRisk] = (n[s.gridRisk] || 0) + 1; return Object.fromEntries(Object.entries(n).sort()); };
    same("phase1 baseline pure planner", eng.run(pure).out.planner, st.baseline);
    for (const b of ["osm", "kptcl_existing", "kptcl_with_proposed"]) {
      check(`grid basis ${b}: risk bands of the baseline portfolio`, bands(eng.run({ ...pure, "grid.basis": b }).out.planner), st.baseline.grid_risk_bands[b]);
      same(`grid basis ${b} + 5 km filter`, eng.run({ ...pure, "grid.basis": b, "grid.maxSubKm": 5 }).out.planner,
        st.grid_basis[b].filter_5km.portfolio, /within 5 km$/, st.grid_basis[b].filter_5km.excluded);
    }
    for (const r of [250, 500]) same(`BESCOM DT screen ${r} m`, eng.run({ ...pure, "grid.dtScreen": r }).out.planner,
      st.dt_screen[`radius_${r}m`].portfolio, /^no BESCOM DT/, st.dt_screen[`radius_${r}m`].excluded);
    for (const ub of ["osm_proxy", "kgis_ulb"]) {
      const o = eng.run({ ...pure, "norm.urbanBasis": ub }).out, py = st.urban_basis[ub];
      check(`urban basis ${ub}: urban cells`, o.urbanGap.urban.length, py.urban_cells);
      check(`urban basis ${ub}: gap cells`, o.urbanGap.gaps.length, py.gap_cells);
      same(`urban basis ${ub}`, o.planner, py.portfolio);
    }
  }
}

// ---- Phase 1 S69 options (plan.kinds kgis_public, land.screen, norm.urbanBasis ghsl_smod)  [phase1_context_study]
{
  let st = null;
  try { st = load("outputs/phase1/phase1_context_study.json"); } catch (e) { st = null; }
  check("phase1 context study present", st !== null, true);
  if (st) {
    const pure = { ...base, "plan.verifyShare": 0, "plan.redundancyShare": 0 };
    const same = (name, o, py, excludedRe, excluded) => {
      const ps = new Set(py.chosen_candidate_ids), inter = [...o.chosenIds].filter((x) => ps.has(x)).length;
      check(`${name} identical site set (Jaccard)`, inter / new Set([...o.chosenIds, ...ps]).size, 1, 0);
      check(`${name} objective`, rnd(o.objective, 6), py.objective, 2e-6);
      check(`${name} sites`, o.sites.length, py.sites);
      if (excludedRe) check(`${name} candidates excluded`, o.ineligible.filter((r) => r && excludedRe.test(r)).length, excluded);
    };
    same("S69 baseline pure planner", eng.run(pure).out.planner, st.baseline);
    const kinds = [...base["plan.kinds"], "kgis_public"];
    check("S69 usable K-GIS candidates in bundle = Python added", eng.M.cands.filter((c) => c.kgis && c.accessStatus === "eligible").length, st.kgis_public_candidates.added);
    check("S69 K-GIS candidates ineligible at the default", eng.run(pure).out.planner.ineligible.filter((r, i) => eng.M.cands[i].kgis && r === "premise type not selected").length, st.kgis_public_candidates.added);
    same("S69 + K-GIS public premises", eng.run({ ...pure, "plan.kinds": kinds }).out.planner, st.kgis_public_candidates.portfolio);
    same("S69 public land screen", eng.run({ ...pure, "land.screen": "public" }).out.planner, st.land_screen.osm.portfolio, /^public land screen/, st.land_screen.osm.excluded);
    same("S69 public land screen + K-GIS premises", eng.run({ ...pure, "land.screen": "public", "plan.kinds": kinds }).out.planner,
      st.land_screen.osm_and_kgis_public.portfolio, /^public land screen/, st.land_screen.osm_and_kgis_public.excluded);
    const labels = {}; for (const c of eng.M.cands) if (!c.kgis && !c.id.startsWith("KA-COMM-") && c.accessStatus === "eligible") { /* S23 OSM premises only (S72 commercial hosts are Portion 8) */ const l = landScreen(c, bundle.config).split(" (")[0]; labels[l] = (labels[l] || 0) + 1; }
    check("S69 land screen labels (usable OSM candidates)", Object.fromEntries(Object.entries(labels).sort()), st.land_screen.labels_all_candidates);
    const o = eng.run({ ...pure, "norm.urbanBasis": "ghsl_smod" }).out, py = st.urban_basis.ghsl_smod;
    check("urban basis ghsl_smod: urban cells", o.urbanGap.urban.length, py.urban_cells);
    check("urban basis ghsl_smod: gap cells", o.urbanGap.gaps.length, py.gap_cells);
    same("urban basis ghsl_smod", o.planner, py.portfolio);
  }
}

// ---- place-type weighting + previous demand factors + since-2022 fleet reproduce the engine as it was before
// population weighting and S46 demand evidence (git c7648ad)
{
  const BASE_REV = "c7648ad";
  let oldPort = null, oldDs = null;
  try {
    oldPort = JSON.parse(execFileSync("git", ["show", `${BASE_REV}:outputs/prediction/portfolio.json`], { cwd: ROOT, encoding: "utf8", maxBuffer: 1 << 28 }));
    oldDs = JSON.parse(execFileSync("git", ["show", `${BASE_REV}:outputs/prediction/decision_support.json`], { cwd: ROOT, encoding: "utf8", maxBuffer: 1 << 28 }));
  } catch (e) { check("pre-population baseline readable from git", String(e.message).slice(0, 80), "ok"); }
  // S54-S61 evidence (site configuration, one-way pairing, SR upstream, detour 1.32) changed parts of the baseline
  // that no scenario control can switch back, so this reproduction is reported, not checked.
  const evidenceChanged = Boolean(bundle.config.planner.site_configuration.previous);
  const report = (name, got, want) => console.error(`INFO  ${name}  got ${got}  want ${want}  (not checked: baseline changed by S54-S61 evidence)`);
  const chk = evidenceChanged ? report : check;
  if (oldPort && bundle.redundancy_candidates_by_weighting) {
    for (const mode of ["efficiency", "equity"]) {
      const p = { ...base, "demand.weighting": "place_type", "demand.paramSet": "assumption", "demand.fleetBasis": "since_2022", "supply.paramSet": "assumption", "cap.model": "observed_utilisation", "plan.mode": mode };
      const r = eng.run({ ...p, "plan.verifyShare": 0, "plan.redundancyShare": 0 }).out.planner, old = new Set(oldPort.sites[mode].map((s) => s.candidate_id));
      const inter = [...r.chosenIds].filter((x) => old.has(x)).length;
      chk(`place-type baseline ${mode}: identical site set to ${BASE_REV}`, inter / new Set([...r.chosenIds, ...old]).size, 1, 0);
      chk(`place-type baseline ${mode}: objective`, rnd(r.objective, 6), oldPort.portfolios[mode].measures.objective, 2e-6);
      const rl = eng.run(p).out.planner, ip = oldDs.intervention_portfolios[mode];
      chk(`place-type baseline ${mode}: ladder redundancy sites`, rl.redundancy.count, ip.redundancy_sites.count);
      chk(`place-type baseline ${mode}: ladder total public cost`, rnd(rl.totalPublic, 3), ip.total_public_cost_inr_lakh, 0.002);
    }
  }
}

// ---- interval option: experimental pooled_level reads its own bundle columns; P50 (and so the P50 fleet) is unchanged
{
  const cols = bundle.forecast.statewide_paths.columns, rows = bundle.forecast.statewide_paths.rows, c = (n) => cols.indexOf(n);
  const st = eng.run({ ...base, "demand.interval": "pooled_level" }).out.fleet.state;
  check("pooled_level P10 path = bundle exp_p10", st.map((r) => r.p10), rows.map((r) => r[c("exp_p10")]));
  check("pooled_level P90 path = bundle exp_p90", st.map((r) => r.p90), rows.map((r) => r[c("exp_p90")]));
  check("pooled_level P50 path = engine P50", st.map((r) => r.p50), rows.map((r) => r[c("p50")]));
  check("pooled_level leaves the P50 horizon fleet unchanged", eng.run({ ...base, "demand.interval": "pooled_level" }).out.fleet.horizonFleet, out.fleet.horizonFleet);
}

// ---- dependency-aware recalculation: only affected nodes recompute
eng.run(base);
const timed = (label, p) => { eng.run(base); const t0 = performance.now(); const r = eng.run(p); return { label, ms: Math.round(performance.now() - t0), recomputed: r.trace.filter((x) => x.recomputed).map((x) => x.node) }; };
const incremental = [
  timed("budget 7500", { ...base, "plan.budget": 7500 }),
  timed("lead time 18", { ...base, "delivery.lead": 18 }),
  timed("adoption 1.2", { ...base, "demand.adoption": 1.2 }),
  timed("spacing 25", { ...base, "norm.spacing": 25 }),
  timed("BEE-listed only", { ...base, "supply.include": ["bee"] }),
  timed("no change", base),
];
// "impact" (Impact tab outputs, E2-E9) follows the planner; it reads no parameter the planner does not already depend on
const expectNodes = { "budget 7500": ["planner", "impact"], "lead time 18": ["shortage"], "no change": [] };
for (const r of incremental) if (expectNodes[r.label]) check(`recompute set: ${r.label}`, r.recomputed, expectNodes[r.label]);

// ---- model properties (reliability loop): determinism, monotone responses, interactions, stability
const properties = {};
{
  const h = (o) => JSON.stringify([kpisOf(o), o.planner.sites.map((x) => x.id), o.shortage.rows.map((r) => [r.state.car.state, r.shortage.car.byScenario.central])]);
  const a1 = h(eng.run(base).out); eng.clearCache(); const a2 = h(eng.run(base).out);
  check("deterministic: cold-cache rerun gives identical outputs", a1 === a2, true);
  const sweep = (id, vals, key) => vals.map((v) => { const o = eng.run({ ...base, [id]: v }).out; return [v, kpisOf(o)[key]]; });
  const mono = (rows, dir) => rows.every((r, i) => i === 0 || (dir > 0 ? r[1] >= rows[i - 1][1] : r[1] <= rows[i - 1][1]));
  properties.adoption_vs_energy = sweep("demand.adoption", [0.6, 0.8, 1.0, 1.2, 1.4, 1.6], "energyCar");
  properties.utilisation_vs_energy = [0.02, 0.04, 0.06, 0.08, 0.1, 0.15, 0.2].map((u) => [u, kpisOf(eng.run({ ...base, "cap.model": "observed_utilisation", "cap.utilisation": u }).out).energyCar]);
  properties.service_vs_energy = sweep("cap.service", ["low", "base", "high"].map((l) => bundle.config.energy.capacity_model.service_wait_probability[l]), "energyCar");
  properties.budget_vs_objective = sweep("plan.budget", [500, 1000, 2000, 3000, 5000, 7500, 10000, 15000], "objective");
  check("monotone: energy requirement rises with adoption", mono(properties.adoption_vs_energy, 1), true);
  check("monotone: energy requirement falls with utilisation (previous model)", mono(properties.utilisation_vs_energy, -1), true);
  check("monotone: energy requirement falls as the service standard relaxes (layered)", mono(properties.service_vs_energy, -1), true);
  properties.budget_objective_monotone = mono(properties.budget_vs_objective, 1); // reported: lazy greedy is not guaranteed monotone
  const f = (ad, u) => kpisOf(eng.run({ ...base, "cap.model": "observed_utilisation", "demand.adoption": ad, "cap.utilisation": u }).out).energyCar;
  properties.interaction_adoption_x_utilisation = { f_1_005: f(1, 0.05), f_14_005: f(1.4, 0.05), f_1_002: f(1, 0.02), f_14_002: f(1.4, 0.02),
    interaction: f(1.4, 0.02) - f(1.4, 0.05) - f(1, 0.02) + f(1, 0.05), note: "previous capacity model; non-zero = effects are not additive (multiplicative D/C structure)" };
  const set = (b0) => new Set(eng.run({ ...base, "plan.budget": b0 }).out.planner.chosenIds), s0 = set(5000);
  const jac = (x, y) => [...x].filter((v) => y.has(v)).length / new Set([...x, ...y]).size;
  properties.portfolio_jaccard_budget_pm10 = { "4500": rnd(jac(s0, set(4500)), 4), "5500": rnd(jac(s0, set(5500)), 4) };
}

// ---- phase structure follows the dependency graph: a node never reads a parameter from a later phase
const NODE_PHASE = { supply: 1, fleet: 2, factors: 2, corridorGap: 3, urbanGap: 3, carDist: 3, access: 3, statewide: 3, units: 3, costs: 4, shortage: 5, demandUnits: 5, coverage: 5, planner: 5 };
const phaseOf = Object.fromEntries(eng.PARAMS.map((d) => [d.id, d.phase]));
const late = Object.entries(eng.graph).flatMap(([n, g]) => g.params.filter((p) => phaseOf[p] > NODE_PHASE[n]).map((p) => `${n} <- ${p}`));
check("no node depends on a later-phase parameter", late, []);
const unused = eng.PARAMS.filter((d) => !Object.values(eng.graph).some((g) => g.params.includes(d.id))).map((d) => d.id);
check("every parameter feeds at least one node", unused, []);

const failed = checks.filter((c) => !c.ok);
if (process.argv.includes("--json")) {
  console.log(JSON.stringify({ passed: checks.length - failed.length, failed: failed.length, checks, coldMs: Math.round(coldMs), incremental, properties }));
} else {
  for (const c of checks) console.log(`${c.ok ? "PASS" : "FAIL"}  ${c.name}${c.ok ? "" : `  got ${JSON.stringify(c.got)}  want ${JSON.stringify(c.want)}`}`);
  console.log(`\n${checks.length - failed.length}/${checks.length} checks passed; cold run ${Math.round(coldMs)} ms`);
  for (const r of incremental) console.log(`  ${r.label.padEnd(14)} ${String(r.ms).padStart(5)} ms  recomputed: ${r.recomputed.join(", ") || "(nothing)"}`);
  console.log(JSON.stringify(properties));
}
if (process.argv.includes("--write")) // evidence file read by the workspace's validation tab
  writeFileSync(join(ROOT, "outputs", "dynamic", "parity_report.json"), `${JSON.stringify({ generated_by: "node tests/js/parity.mjs --write",
    passed: checks.length - failed.length, failed: failed.length, coldMs: Math.round(coldMs), checks: checks.map(({ name, ok }) => ({ name, ok })), incremental, properties }, null, 1)}
`);
process.exitCode = failed.length ? 1 : 0;
