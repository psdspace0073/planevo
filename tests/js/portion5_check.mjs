// Portion 5 (Phase 1-2 parameters) engine checks.  node tests/js/portion5_check.mjs [--json]
import { readFileSync } from "node:fs";
import { createEngine, WEIGHTING_REFERENCE } from "../../src/engine/engine-core.js";
import { horizonReliability, validateChanges, migrateParams } from "../../src/engine/simple-view.js";
import { applyEdit, editActions, EMPTY_EDITS } from "../../src/engine/infra-edits.js";
const eng = createEngine(JSON.parse(readFileSync(new URL("../../outputs/dynamic/engine_bundle.json", import.meta.url), "utf8"))), M = eng.M, base = eng.defaults(), E = M.cfg.energy;
const hv = JSON.parse(readFileSync(new URL("../../outputs/web/horizon_validation.json", import.meta.url), "utf8"));
const checks = [], check = (name, ok, got) => checks.push({ name, ok: !!ok, got });
const D = new Map(eng.PARAMS.map((d) => [d.id, d])), run = (p) => eng.run({ ...base, ...p }).out;
const key = (o) => JSON.stringify([o.fleet.horizonFleet, o.statewide.requirement, o.statewide.horizon.car.demand, o.statewide.horizon.lev.demand, o.shortage.rows.map((r) => [r.state.car.state, r.shortage.car.byScenario.central]), o.planner.sites.map((s) => s.id)]);
const b = run({}), K = key(b);

// P1: one control, three independent sources, union without double counting
const inc = D.get("supply.include"), pubOf = (v) => run({ "supply.include": v }).supply.pub, ids = (v) => new Set(pubOf(v).map((x) => x.id));
check("P1: one control replaces the grade and restricted controls; default B + C", inc.label === "Chargers Included in Count" && inc.def.join() === "bee,crowd" && !D.has("supply.grades") && !D.has("supply.restricted"));
const combos = [["bee"], ["crowd"], ["private"], ["bee", "crowd"], ["bee", "private"], ["crowd", "private"], ["bee", "crowd", "private"]], sizes = Object.fromEntries(combos.map((c) => [c.join("+"), ids(c).size]));
check("P1: all seven combinations run and none is empty", Object.values(sizes).every((n) => n > 0), sizes);
const both = [...ids(["bee"])].filter((x) => ids(["crowd"]).has(x)).length;
check("P1: B + C is the union, a site in both counted once", sizes["bee+crowd"] === sizes.bee + sizes.crowd - both && both > 0, { both, ...sizes });
const priv = pubOf(["private"]);
check("P1: Private alone is exactly the restricted listings, counted but labelled, not assumed public", priv.length === M.sites.filter((x) => x.access === "restricted").length && priv.every((x) => x.access === "private_included"));
check("P1: adding Private adds exactly those listings", sizes["bee+crowd+private"] === sizes["bee+crowd"] + priv.length);
// P4: fallback kW labels are read from the config the calculation uses
const kw = D.get("supply.kwLevel").options;
check("P4: every kW label equals the config value used in the calculation (Low DC = config, not 25)", ["low", "base", "high"].every((l, i) => kw[i][1].includes(`DC car ${E.charger_kw.dc_car[l]} kW`) && kw[i][1].includes(`AC car ${E.charger_kw.ac_car[l]}`) && kw[i][1].includes(`Light EV ${E.charger_kw.lev[l]}`)), kw.map((o) => o[1]));
// P5: one source of truth for the working share
check("P5: the separate working-share control is gone", !D.has("supply.workingShare"));
check("P5: removing it changes no default result", key(run({ "supply.workingShare": 0.3 })) === K);
check("P3: the supply set alone moves the working share (evidence vs previous)", key(run({ "supply.paramSet": "assumption" })) !== K && D.get("supply.paramSet").detail.includes(String(E.availability.base)));
// P7
check("P7: renamed, range and default kept", D.get("demand.adoption").label === "EV Adoption Scenario Adjustment" && D.get("demand.adoption").min === 0.5 && D.get("demand.adoption").max === 1.6 && D.get("demand.adoption").def === 1);
const a12 = run({ "demand.adoption": 1.2 });
check("P7: 1.2 raises the horizon fleet and the requirement and leaves observed months alone", a12.fleet.horizonFleet.reduce((x, y) => x + y) > b.fleet.horizonFleet.reduce((x, y) => x + y) && a12.statewide.requirement >= b.statewide.requirement && JSON.stringify(a12.trajectory.observed || null) === JSON.stringify(b.trajectory.observed || null));
// P8
check("P8: renamed with the three options in order", D.get("demand.weighting").label === "Settlement Prioritisation" && D.get("demand.weighting").options.map((o) => o[0]).join() === "population,population_raw,place_type");
const refs = Object.fromEntries(Object.keys(WEIGHTING_REFERENCE).map((w) => { const m = run({ "demand.weighting": w }).planner.measures; return [w, [Math.round(m.peopleReached), m.settlementsReached]]; }));
check("P8: the reference figures shown equal a fresh run of the default plan", JSON.stringify(refs) === JSON.stringify(WEIGHTING_REFERENCE), refs);
// P9
const q = D.get("demand.quantile");
check("P9: Forecast Level offers only the three percentiles the engine computes", q.label === "Forecast Level" && q.ui === "stops" && q.options.map((o) => o[0]).join() === "p10,p50,p90" && validateChanges({ "demand.quantile": "p75" }, eng.PARAMS, M).length === 1);
// P10: shown where it has an effect
const iv = D.get("demand.interval"), shown = (qq, m) => iv.showIf({ ...base, "demand.quantile": qq, "demand.interval": m });
check("P10: hidden at P50 with pooled or pooled_level, shown at P10/P90, shown at P50 while empirical", !shown("p50", "pooled") && !shown("p50", "pooled_level") && shown("p10", "pooled") && shown("p90", "pooled_level") && shown("p50", "empirical"));
check("P10: the reason holds: at P50 pooled_level equals pooled, empirical does not", key(run({ "demand.interval": "pooled_level" })) === K && key(run({ "demand.interval": "empirical" })) !== K);
check("P10: the method still moves P10 and P90", key(run({ "demand.quantile": "p90", "demand.interval": "pooled_level" })) !== key(run({ "demand.quantile": "p90" })));
// P11: reliability from the backtest file
const st = Object.fromEntries(D.get("demand.horizon").options.map(([m]) => [m, horizonReliability(hv, M.observedEnd, m)]));
check("P11: horizon marks follow the backtest rule, not a fixed label", Object.values(st).every((r) => r.star === (r.status !== "validated")) && Object.values(st).every((r) => r.status !== "validated" || (r.test.origins >= hv.min_test_origins && r.test.wape < r.test.m0_wape)), Object.fromEntries(Object.entries(st).map(([m, r]) => [m, r.status])));
check("P11: the default horizon is validated, so the default is kept", !st[base["demand.horizon"]].star);
check("P11: every horizon stays selectable", D.get("demand.horizon").options.length === 6);
// P12: the help text quotes the measured effect; recompute it
{ const at = (hz) => { const a = run({ "demand.horizon": hz }), h = run({ "demand.horizon": hz, "demand.assessAt": "horizon" }), n = (o) => o.units.rows.reduce((t, r) => t + (r.addl.car || 0), 0);
    return { states: a.units.rows.filter((r, i) => r.state.car.state !== h.units.rows[i].state.car.state).length, pressure: a.units.rows.filter((r, i) => r.state.car.pressure !== h.units.rows[i].state.car.pressure).length, now: n(a), hz: n(h) }; };
  const y27 = at("2027-12"), y30 = at("2030-12"), txt = D.get("demand.assessAt").detail; // the measured figures live in the technical detail; the tooltip is plain
  check("P12: the figures quoted in the help equal a fresh run (3 states, 26 -> 392 chargers at Dec 2027; 20 states at Dec 2030)", y27.states === 3 && y27.now === 26 && y27.hz === 392 && y30.states === 20 && txt.includes("3 car states and 26 → 392") && txt.includes("Dec 2030, 20 states"), { y27, y30 });
  check("P12: pressure (a ranking) barely moves while the capacity test does", y27.pressure === 0 && y30.pressure <= 2, { y27, y30 }); }
// P13
check("P13: renamed, five categories, all selected by default, depot segments excluded", D.get("demand.segments").label === "Vehicle Categories Included in Public Demand" && base["demand.segments"].length === 5 && !base["demand.segments"].some((s) => ["bus", "goods"].includes(s)));
check("P13: an empty per-category setting changes nothing", key(run({ "demand.publicBySeg": {} })) === K);
const all = Object.fromEntries(base["demand.segments"].map((s) => [s, "high"]));
check("P13: every category on 'high' equals the common level 'high'", key(run({ "demand.publicBySeg": all })) === key(run({ "demand.public": "high" })));
const car = run({ "demand.publicBySeg": { car_private: "high" } });
check("P13: raising only private cars raises car demand and leaves light-EV demand alone", car.statewide.horizon.car.demand > b.statewide.horizon.car.demand && car.statewide.horizon.lev.demand === b.statewide.horizon.lev.demand);
check("P13: an unknown category or level is refused", validateChanges({ "demand.publicBySeg": { bus: "high" } }, eng.PARAMS, M).length === 1 && validateChanges({ "demand.publicBySeg": { car_private: "max" } }, eng.PARAMS, M).length === 1);

// legacy settings
{ const m = (p) => migrateParams(p);
  check("legacy: ABC + restricted -> B + C + Private; AB -> B; A -> B + C with a note; working share dropped with a note",
    JSON.stringify(m({ "supply.grades": "ABC", "supply.restricted": true }).params) === JSON.stringify({ "supply.include": ["bee", "crowd", "private"] }) && m({ "supply.grades": "AB" }).params["supply.include"].join() === "bee"
    && m({ "supply.grades": "A" }).notes.length === 1 && m({ "supply.workingShare": 0.4 }).notes.length === 1 && !("supply.workingShare" in m({ "supply.workingShare": null }).params) && m({ "supply.workingShare": null }).notes.length === 0);
  check("legacy: plans with edits keep them in force; current plans pass unchanged", m({ "supply.edits": { removed: ["x"], upgraded: [], added: [] } }).params["supply.editsOn"] === true && JSON.stringify(m(base).params) === JSON.stringify(base) && m(base).notes.length === 0); }
// P6 edit rules and effect
{ let e = applyEdit(EMPTY_EDITS(), "upgrade", "S1"); e = applyEdit(e, "remove", "S1"); const e2 = applyEdit(e, "upgrade", "S1");
  check("P6: removing drops an upgrade; a removed site cannot be upgraded; toggling twice undoes", e.upgraded.length === 0 && e.removed.join() === "S1" && JSON.stringify(e2) === JSON.stringify(e) && applyEdit(applyEdit(EMPTY_EDITS(), "add", "C"), "add", "C").added.length === 0);
  const restricted = M.sites.find((x) => x.access === "restricted"), ex = M.cands.find((c) => c.accessStatus === "excluded"), el = M.cands.find((c) => c.accessStatus === "eligible");
  check("P6: restricted listings cannot be upgraded; excluded premises cannot be commissioned unless an access record exists",
    !editActions({ type: "site", site: restricted }, EMPTY_EDITS(), base).find((a) => a.id === "upgrade").ok && !editActions({ type: "candidate", c: ex }, EMPTY_EDITS(), base)[0].ok
    && editActions({ type: "candidate", c: ex }, EMPTY_EDITS(), { ...base, "plan.accessOverrides": { [ex.id]: { access: "a", permission: "p" } } })[0].ok && editActions({ type: "candidate", c: el }, EMPTY_EDITS(), base)[0].ok);
  const ed = { removed: [], upgraded: [], added: [el.id] };
  check("P6: saved edits do nothing while the switch is off", key(run({ "supply.edits": ed })) === K);
  const on = run({ "supply.editsOn": true, "supply.edits": ed }), u = on.supply.all.find((x) => x.user === "added");
  check("P6: a commissioned site has the planner's configuration (1 CCS-II 60 kW + 2 light-EV 12 kW), and the planner no longer offers that premise",
    u && u.ch.dc_car === 1 && u.ch.lev === 2 && u.rkw.dc_car === 60 && u.rkw.lev === 24 && on.planner.ineligible[el.idx] !== null); }

const failed = checks.filter((c) => !c.ok);
if (process.argv.includes("--json")) console.log(JSON.stringify({ passed: checks.length - failed.length, total: checks.length, checks }, null, 1));
else { for (const c of checks) console.log(`${c.ok ? "PASS" : "FAIL"}  ${c.name}${c.ok ? "" : `  got ${JSON.stringify(c.got)}`}`); console.log(`\n${checks.length - failed.length}/${checks.length} passed`); }
process.exit(failed.length ? 1 : 0);
