// Static validation and decision evidence migrated from the former "Predict, diagnose, plan and prove" section.
// These files are written by the Python pipeline at the DEFAULT configuration; they never respond to workspace
// parameters. Everything here is labelled static and checked against the bundle's config stamp.
import { dbFetch } from "../data-store.js";
export const SUMMARY_URL = "/outputs/prediction/engine_summary.json";
export const DECISION_URL = "/outputs/prediction/decision_support.json";
export const PORTFOLIO_SITES_URL = "/outputs/prediction/portfolio_sites.geojson";

let loading = null;
export function loadStatic() {
  if (!loading) {
    const get = (u) => dbFetch(u).then((r) => (r.ok ? r.json() : null)).catch(() => null);
    loading = Promise.all([get(SUMMARY_URL), get(DECISION_URL), get(PORTFOLIO_SITES_URL)]).then(([summary, decision, sites]) => {
      const gap = new Map(), interventions = new Map(), stability = new Map();
      if (decision) {
        for (const r of decision.gap_register.rows) gap.set(`${r.unit_key}|${r.family}`, r.flags);
        for (const r of decision.interventions.ladder) { const k = r.unit_key; if (!interventions.has(k)) interventions.set(k, []); interventions.get(k).push(r); }
      }
      if (sites) for (const f of sites.features) { const p = f.properties; stability.set(p.candidate_id, { freq: p.stability_selection_frequency, cls: p.stability_class, drops: p.drops_out_under }); }
      return { summary, decision, gap, interventions, stability };
    });
  }
  return loading;
}

const fmt = (v, d = 0) => (v === null || v === undefined || !Number.isFinite(+v) ? "unknown" : (+v).toLocaleString("en-IN", { maximumFractionDigits: d, minimumFractionDigits: d }));
const pct = (v, d = 1) => (v === null || v === undefined ? "unknown" : `${(100 * v).toFixed(d)}%`);
function el(tag, cls, text) { const e = document.createElement(tag); if (cls) e.className = cls; if (text !== undefined && text !== null) e.textContent = String(text); return e; }
function table(heads, rows) {
  const wrap = el("div", "sw-table-wrap"), t = el("table", "sw-table"), tr = el("tr");
  heads.forEach((h) => { const th = el("th", null, h); th.scope = "col"; tr.append(th); });
  const tb = el("tbody"); rows.forEach((r) => { const row = el("tr"); r.forEach((c) => { const td = el("td"); td.append(c instanceof Node ? c : document.createTextNode(String(c))); row.append(td); }); tb.append(row); });
  t.append(el("thead"), tb); t.querySelector("thead").append(tr); wrap.append(t); return wrap;
}
export function stampNote(summary, bundleHash) {
  const h = summary && summary.provenance ? summary.provenance.config_sha256 : null;
  const same = h && bundleHash && h === bundleHash;
  return el("p", `sw-small ${same ? "" : "sw-warn"}`, same
    ? `Static evidence: computed by the Python pipeline at the default configuration (config ${h.slice(0, 10)}, the same configuration as this engine bundle). It does not change with workspace parameters.`
    : `Static evidence computed for a different configuration (${h ? h.slice(0, 10) : "no stamp"} vs bundle ${bundleHash ? bundleHash.slice(0, 10) : "unknown"}). Re-run the pipeline before quoting it.`);
}

// Advanced validation: static evidence blocks (no engine runs)
export function staticEvidence(data, bundleHash) {
  const box = el("div", "sw-static");
  const s = data.summary, d = data.decision;
  if (!s) { box.append(el("p", "sw-small", "Static engine outputs not found (outputs/prediction/engine_summary.json). Run: PYTHONPATH=src python -m evinfra.prediction.pipeline")); return box; }
  box.append(stampNote(s, bundleHash));
  const bt = s.backtest, f = s.forecast, g = s.gaps, rq = s.requirements, pe = s.portfolio_efficiency, comp = s.compliance_report || {}, tt = (s.travel_time || {}).thresholds_min || {};
  box.append(el("h4", null, "Planner validation: pre-registered spatial holdout"),
    el("p", "sw-small", `Pre-registered verdict: ${bt.verdict}. Planner ÷ random recall ${fmt(bt.ratio_planner_to_random, 2)} (95% CI ${fmt(bt.bootstrap_95ci[0], 2)}–${fmt(bt.bootstrap_95ci[1], 2)}); the pre-registered pass threshold is ≥ 1.50. Hidden sites found ${fmt(bt.planner_hits)} of ${fmt(bt.evaluated_sites)} (random mean ${fmt(bt.random_mean_hits, 0)}). Secondary condition (beats the amenity-density rule in ≥ ${bt.secondary.required} of 5 seeds): ${bt.secondary.seeds_planner_beats_amenity_density} of 5, ${bt.secondary.met ? "met" : "not met"}. This measures resemblance to where chargers are listed, not optimality or need.`));
  box.append(el("h4", null, "Forecast tests (statewide registrations)"),
    table(["Test", "Result"], [["Model selected by 13-origin rolling backtest", `${f.selected_model}: mean MASE ${fmt(f.mean_mase, 3)} vs seasonal naive ${fmt(f.seasonal_naive_mase, 3)}`],
      ["Test A: 2025 hold-out", f.test_a_passed ? "PASS (beats repeat-last-year and straight line)" : "FAIL"],
      ["Test F: interval honesty", `${f.test_f_range_honesty_passed ? "PASS" : "FAIL"}: ${pct(f.test_f_coverage)} of months inside P10–P90 (target 80%)`],
      ["Cumulative by Dec 2027 (P10 / P50 / P90, since Jan 2022)", `${fmt(f.cumulative_2027_12.p10)} / ${fmt(f.cumulative_2027_12.p50)} / ${fmt(f.cumulative_2027_12.p90)} · ${f.cumulative_2027_12.status.replace("_", " ")}`]]));
  box.append(el("h4", null, "Requirement across capacity scenarios and horizons (default configuration)"),
    table(["Capacity scenario", "Norm sites (corridor + urban)", "Extra car chargers 2027-12", "Extra car chargers 2030-12", "Requirement 2027-12 (binding)"],
      ["central_low", "base", "central_high"].filter((k) => rq.car_family[k]).map((k) => { const r = rq.car_family[k]; return [k.replace("_", " "), fmt(r.norm_sites_corridor_plus_urban), fmt(r.energy_additional_car_chargers_2027_12), fmt(r.energy_additional_car_chargers_2030_12), `${fmt(r.requirement_2027_12)} (${r.binding_2027_12})`]; })),
    el("p", "sw-small", `Largest sensitivities: ${(rq.top_tornado_car || []).map((t) => `${t.parameter} (${fmt(t.at_high)}–${fmt(t.at_low)})`).join("; ") || "not recorded"}.`));
  box.append(el("h4", null, "Gap ranking stability and verify-first"),
    table(["Gap family", "Rank stability (median Spearman ρ)", "Published as", "Top districts (Census 2011)"], Object.entries(g.rank_stability).map(([k, v]) => [k.replaceAll("_", " "), fmt(v.median_spearman, 3), v.publish, v.top5.join(", ")])),
    el("p", "sw-small", `Verify first: ${fmt(g.verify_first_gap_km)} km of corridor are gaps only if grade-A (multi-source) listings alone count. Reliability cannot be measured: no source records operating status.`));
  box.append(el("h4", null, "Additional norms and travel time (reported separately)"),
    table(["Measure", "Value"], [
      ["100 km heavy-duty NH (2 × 240 kW): compliant share; stations both sides", `${pct(comp.heavy_duty_100km_2024 && comp.heavy_duty_100km_2024.compliant_share)}; ${fmt(comp.heavy_duty_100km_2024 && comp.heavy_duty_100km_2024.stations_needed_both_sides)}`],
      ["~50 km Karnataka intercity target (secondary report, unverified)", pct(comp.karnataka_intercity_50km && comp.karnataka_intercity_50km.compliant_share)],
      ["2022 norm comparison: 25 km highway compliant share", pct(comp.norm_2022_comparison && comp.norm_2022_comparison.highway_25km_compliant_share)],
      ...["15", "30", "60"].filter((k) => tt[k]).map((k) => [`Settlements > ${k} min to a car charger (road network, posted speeds)`, `${pct(tt[k].share_beyond)} of settlements · ${pct(tt[k].population_share_beyond)} of people (WorldPop estimate)`])]));
  box.append(el("h4", null, "Optimisation against baselines and robustness (default portfolio)"),
    table(["Check", "Result"], [
      ["Objective vs baselines", `planner ${fmt(pe.objective, 3)} · random mean ${fmt(pe.random_mean_objective, 3)} · best rule baseline ${fmt(pe.best_baseline_objective, 3)}`],
      ["Median Jaccard across 11 parameter variants", fmt(s.sensitivity_median_jaccard, 2)],
      ...(s.stress_test_d || []).map((v) => [`Stress test: ${v.variant}`, `${fmt(v.sites)} sites · Jaccard with base ${fmt(v.jaccard_with_base, 3)} · ${fmt(v.base_sites_kept)} base sites kept`]),
      ["Site stability classes", Object.entries(s.stability_classes || {}).map(([k, v]) => `${k} ${fmt(v)}`).join(" · ")]]));
  box.append(el("h4", null, "Gap register and non-build interventions (default configuration)"),
    table(["Gap type", "High", "Medium", "Low", "Unknown / not assessed"], Object.entries(s.gap_register_severity || {}).map(([k, v]) => [k, fmt(v.high || 0), fmt(v.medium || 0), fmt(v.low || 0), fmt((v.unknown || 0) + (v["not assessed"] || 0))])),
    el("p", "sw-small", `Non-build interventions (${d ? d.interventions.ladder.length : "unknown"} rows): ${Object.entries(s.intervention_counts || {}).map(([k, v]) => `${k} (${fmt(v)})`).join("; ")}. Per-unit flags and interventions are in the District units view.`));
  box.append(el("h4", null, "Design doc validation matrix"), table(["Test", "Outcome"], (s.validation_matrix || []).map((v) => [v.test, v.outcome])));
  return box;
}

export const SEVERITY_ORDER = ["high", "medium", "low", "unknown", "not assessed"];
export function severityChip(type, flag) {
  const sev = flag ? flag.severity : "not assessed";
  const c = el("span", `sw-sev sw-sev-${sev.replace(/\s+/g, "-")}`, `${type} ${sev}`);
  if (flag) c.title = [flag.measure, flag.state, flag.intervention ? `intervention: ${flag.intervention}` : null].filter(Boolean).join(" · ");
  return c;
}
