import { dbFetch } from "../data-store.js";
// Scenario workspace: five-phase parameter interface + live calculation engine + map.
// A. parameter control panel (phases)  B. engine (src/engine/engine-core.js, cached DAG)
// C. geospatial output (engine outputs only)  D. map renderer (scenario-map.js)
import { createEngine, kpis, diffOutputs, rnd, landScreen, sameScope, validOverride, locatePoint } from "../engine/engine-core.js";
import { ECON_DEFAULT, loadModel as loadEconModel, resolveInputs, siteEconomics, portfolioEconomics } from "./operator-economics.js";
import { loadStatic, staticEvidence, severityChip, stampNote } from "./workspace-evidence.js";
import { createTip } from "./impact-tiles.js";
// NUMBERS AT A GLANCE (glance.js) replaced the six Impact tiles; impact-tiles.js still provides the tooltip and impactFacts()
import { renderGlance, actFirstRows } from "./glance.js";
// The 82-entry parameter/control/output register (src/engine/register-coverage.js, PARAMETER_REGISTER.md) is internal
// technical documentation: it is no longer shown to officers (Portion 1).
import { createScenarioMap, metricSpec } from "./scenario-map.js";
import { corridorLabel, corridorPicker, corridorView, compareInterventions, interventionView } from "./plan-options.js";
import { GOAL_LABELS, customOk, horizonReliability, horizonLabel, horizonNote, migrateParams } from "../engine/simple-view.js";
import { simpleView } from "./simple-view-panel.js";
import { createAssistant } from "./assistant-panel.js";
import { createDecisionFile } from "./decision-file.js";
import { createCompareMode } from "./compare-mode.js";
import { createLookup } from "./lookup.js";
import { financialPlanView, financeLines, FP_SECTIONS } from "./financial-plan.js";
import { financeSummary } from "../engine/finance-summary.js";
import { EMPTY_EDITS, editRows, editCount, INFRA_TYPES, MODIFY_TYPES, currentType } from "../engine/infra-edits.js";
import { lockActions, applyLock, lockRows, lockCount, lockedCost } from "../engine/candidate-locks.js";
import { taxonomy, typeOfKind, hostingOf, ownershipOf } from "../engine/premise-types.js";
import { icon } from "../icons.js";
import { activityCalendar } from "./activity-calendar.js";

const BUNDLE_URL = "/outputs/dynamic/engine_bundle.json";
const PARITY_URL = "/outputs/dynamic/parity_report.json";
const HORIZON_URL = "/outputs/web/horizon_validation.json";
const SUMMARY_URL = "/outputs/prediction/engine_summary.json";
const CAPACITY_URL = "/outputs/capacity/capacity_model_study.json";
const LEV_CONSISTENCY_URL = "/outputs/capacity/lev_consistency_study.json";
const PLANNER_STUDY_URL = "/outputs/planner/planner_method_study.json";
let equitySweep; // planner method study: undefined = not requested, null = loading, false = unavailable
const STORE = "voltplan.scenarioWorkspace.v1";
const PHASES = [ // icon: design system p.07 icon set (src/icons.js)
  { n: 1, icon: "evidence", title: "Evidence & supply", q: "Which listed chargers count, and what has changed on the ground?", metric: "capGapCar", layers: ["chargers"] },
  { n: 2, icon: "e4w", title: "Demand & adoption", q: "How many EVs, of which kind, by when, how much public energy will they need, and where do people live?", metric: "demandCar", layers: ["underserved"] },
  { n: 3, icon: "charger", title: "Capacity, norms & need", q: "How much can listed chargers deliver, where are norms unmet, and when does each unit run short?", metric: "stateCar", layers: ["corridorGaps", "urbanGaps"] },
  { n: 4, icon: "grid", title: "Costs, funding & grid", q: "What does a site cost, who pays, and where is the grid a constraint?", metric: "spend", layers: ["portfolio", "kptcl"] },
  { n: 5, icon: "site", title: "Sites, budget & delivery", q: "Which sites does the budget buy, and when must each unit decide?", metric: "decisionCar", layers: ["portfolio", "diff"] },
];
const PARAM_ICON = { supply: "connector", tech: "connector", cap: "charger", demand: "e4w", access: "crosshair", norm: "layers", states: "alerts", cost: "rupee", grid: "grid", land: "site", plan: "planBuilder", delivery: "leadTime" };
const NODE_LABELS = { supply: "supply filter", corridorGap: "corridor gaps (G1)", urbanGap: "urban grid (G2)", carDist: "access distances (G3)", access: "access threshold",
  fleet: "fleet forecast", factors: "energy factors", statewide: "statewide requirement", units: "district units & states", shortage: "shortage & decision dates",
  costs: "PM E-DRIVE costs", demandUnits: "planner demand units", coverage: "candidate coverage", planner: "planner & intervention ladder" };
// The 18 KPI cards were replaced by the six Impact tiles (IMPACT_TAB_REDESIGN.md); see src/modules/impact-tiles.js.
const SMOD_LABEL = { 30: "urban centre", 23: "dense urban cluster", 22: "semi-dense urban cluster", 21: "suburban", 13: "rural cluster", 12: "low-density rural", 11: "very low-density rural", 10: "water" };
const LAYERS = [["roads", "NH/SH roads"], ["chargers", "Listed chargers"], ["corridorGaps", "Corridor gaps"], ["urbanGaps", "Urban gap cells"], ["underserved", "Under-served settlements"],
  ["critical", "Single points of failure"], ["candidates", "All candidates"], ["portfolio", "Planned sites"], ["diff", "Difference vs comparison"],
  ["population", "Population density (WorldPop 2025)"], ["kptcl", "KPTCL substations (K-GIS)"], ["ulb", "ULB boundaries (K-GIS)"], ["kiadb", "KIADB estates (K-GIS)"], ["assembly", "Assembly Constituencies (K-GIS)"],
  ["publicPremises", "Public transport premises (K-GIS)"], ["nres", "Commercial/industrial built-up (GHSL)"]];
const METRICS = [["stateCar", "Region state (car)"], ["stateLev", "Region state (light EV)"], ["capGapCar", "Capacity gap (car)"], ["bandCar", "Capacity band (car)"], ["bandLev", "Capacity band (light EV)"], ["ratioCar", "Demand / practical capacity (car)"],
  ["shortageCar", "Car shortage date"], ["decisionCar", "Decision urgency"], ["addlCar", "Extra car chargers needed"], ["demandCar", "Public charging demand, cars"], ["demandLev", "Public charging demand, 2W/3W"],
  ["population", "Population (WorldPop 2025)"], ["regsPerK", "EV registrations per 1,000 people"], ["peopleBeyond", "People beyond access threshold"],
  ["gddpShare", "District share of state GSDP (2024-25)"], ["msmePerK", "MSME units per 1,000 people"],
  ["access", "Access gap (settlements)"], ["corridorGap", "Corridor gap km"], ["sites", "Planned sites"], ["spend", "Planned public site spend"], ["deltaSites", "Δ planned sites vs comparison"]];

const fmt = (v, d = 0) => (v === null || v === undefined || (typeof v === "number" && !Number.isFinite(v)) ? "—" : typeof v === "number" ? v.toLocaleString("en-IN", { maximumFractionDigits: d, minimumFractionDigits: d }) : String(v));
function el(tag, attrs = {}, ...kids) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (v === undefined || v === null || v === false) continue;
    if (k === "class") e.className = v; else if (k === "text") e.textContent = v; else if (k.startsWith("on")) e.addEventListener(k.slice(2), v);
    else if (k === "dataset") Object.assign(e.dataset, v); else e.setAttribute(k, v === true ? "" : v);
  }
  for (const c of kids.flat()) if (c !== null && c !== undefined && c !== false) e.append(c instanceof Node ? c : document.createTextNode(String(c)));
  return e;
}
const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);
const showVal = (d, v) => {
  if (v === null || v === undefined || v === "") return "—";
  if (d.type === "select") { const o = d.options.find((x) => same(x[0], v)); return o ? o[1] : d.custom ? `${+(v * (d.custom.scale || 1)).toFixed(6)} ${d.custom.unit} (entered)` : String(v); }
  if (d.pct && typeof v === "number") return `${fmt(100 * v, d.step < 0.01 ? 1 : 0)}%`;
  if (d.custom && typeof v === "number" && (v < d.min || v > d.max)) return `${fmt(v)} ${d.custom.unit} (entered)`;
  if (d.type === "corridor") return corridorLabel(v);
  if (d.type === "goal") return `${Math.round(100 * v.share)}% ${GOAL_LABELS[v.metric]}`;
  if (d.type === "town") return v;
  if (d.type === "levels") { const n = Object.keys(v || {}).length; return n ? `${n} categor${n === 1 ? "y" : "ies"} set` : "all follow the common level"; }
  if (d.type === "units") return v.length ? `${v.length} district unit${v.length === 1 ? "" : "s"}` : "none";
  if (d.type === "accessOverrides") { const n = Object.keys(v).length; return n ? `${n} premise${n === 1 ? "" : "s"} confirmed` : "none"; }
  if (d.type === "toggle") return v ? "on" : "off";
  if (d.type === "multi") return v.length === d.options.length ? "all" : v.join(", ") || "none";
  if (d.type === "edits") return `${v.removed.length} removed · ${v.upgraded.length + (v.modified || []).length} modified · ${v.added.length + (v.points || []).length} added`;
  if (d.type === "locks") return `${v.locked.length} locked · ${v.excluded.length} excluded`;
  if (d.type === "fleet") return `${v.length} addition${v.length === 1 ? "" : "s"}`;
  if (d.type === "units") return `${v.length} unit${v.length === 1 ? "" : "s"}`;
  if (d.type === "unitcaps") { const n = Object.keys(v || {}).length; return n ? `${n} district cap${n === 1 ? "" : "s"}` : "none"; }
  return typeof v === "number" ? fmt(v, d.step && d.step < 1 ? 2 : 0) : String(v);
};

export async function initScenarioWorkspace(root) {
  if (!root) return;
  const host = root.querySelector("[data-sw-root]");
  let bundle;
  try {
    const r = await dbFetch(BUNDLE_URL); if (!r.ok) throw new Error(`${BUNDLE_URL}: HTTP ${r.status}`); bundle = await r.json();
  } catch (err) {
    host.replaceChildren(el("p", { class: "module-load-note", role: "alert", text: `Engine bundle not available (${err.message}). Build it with: PYTHONPATH=src python -m evinfra.prediction.dynamic_bundle` }));
    document.dispatchEvent(new CustomEvent("ev:workspace-error", { detail: err.message }));
    return;
  }
  const engine = createEngine(bundle), M = engine.M, P = engine.PARAMS, PD = Object.fromEntries(P.map((d) => [d.id, d]));
  const defaults = engine.defaults();
  const vintage = `${bundle.as_of.registrations_through} · config ${bundle.provenance.config_sha256.slice(0, 10)}`;
  // ---------------- state (persisted: selections are never silently erased)
  const migrated = []; // notes from translating settings saved before Portions 5-6, shown once in the status line
  const saved = (() => { try { return JSON.parse(localStorage.getItem(STORE) || "null"); } catch { return null; } })();
  const state = {
    params: { ...defaults }, phase: 1, snapshots: { 1: [], 2: [], 3: [], 4: [], 5: [] }, history: [], scenarios: [], compare: "baseline",
    metric: "stateCar", layers: { roads: false, chargers: false, corridorGaps: false, urbanGaps: false, underserved: false, critical: false, candidates: false, portfolio: true, diff: true, kptcl: false, ulb: false, kiadb: false, publicPremises: false, nres: false, assembly: false },
    selection: null, focus: null, out: null, cmpOut: null, last: null, tableAll: false, tab: "sites", mode: "analyst", reasons: {}, assistantLog: [], cmpViews: [],
    econ: { ...ECON_DEFAULT }, siteQ: { q: "", role: "", cat: "", risk: "", unit: "", sort: "rank" }, unitQ: { q: "", state: "", flagged: false }, cmpUnits: [], panel: null, legendPinned: false, fpOpen: ["overview"],
  };
  const MAP_DEFAULT = { metric: state.metric, layers: { ...state.layers } }; // before saved settings: what the map menus' reset buttons go back to
  if (saved) {
    const mig = migrateParams(saved.params || {}); migrated.push(...mig.notes);
    for (const [k, v] of Object.entries(mig.params)) if (k in PD) state.params[k] = v;
    for (const sc of saved.scenarios || []) { const m = migrateParams(sc.params || {}); if (m.notes.length) { sc.params = m.params; migrated.push(...m.notes.map((n) => `${sc.name}: ${n}`)); } }
    Object.assign(state, { phase: saved.phase || 1, snapshots: saved.snapshots || state.snapshots, history: saved.history || [], scenarios: saved.scenarios || [],
      compare: saved.compare || "baseline", metric: saved.metric || state.metric, layers: { ...state.layers, ...(saved.layers || {}) }, econ: { ...ECON_DEFAULT, ...(saved.econ || {}) }, analyst: !!saved.analyst, legendPinned: !!saved.legendPinned, mode: saved.mode === "simple" ? "simple" : "analyst", reasons: saved.reasons || {}, assistantLog: saved.assistantLog || [], cmpViews: Array.isArray(saved.cmpViews) ? saved.cmpViews.filter((v) => v && typeof v.name === "string" && v.params && typeof v.params === "object").map((v) => ({ name: v.name, params: Object.fromEntries(Object.entries(migrateParams(v.params).params).filter(([k]) => k in PD)) })) : [] });
    // plans saved more than once with the same name and settings (repeated "Save views to Saved plans") are kept once
    const keepIds = new Set(state.scenarios.filter((s, i, a) => a.findIndex((x) => x.name === s.name && same(x.params, s.params)) === i).map((s) => s.id));
    if (keepIds.size < state.scenarios.length) { const gone = state.scenarios.filter((s) => !keepIds.has(s.id)); state.scenarios = state.scenarios.filter((s) => keepIds.has(s.id)); if (gone.some((s) => s.id === state.compare)) state.compare = "baseline"; }
  }
  const persist = () => { try { localStorage.setItem(STORE, JSON.stringify({ params: state.params, phase: state.phase, snapshots: state.snapshots, history: state.history.slice(-200),
    scenarios: state.scenarios, compare: state.compare, metric: state.metric, layers: state.layers, econ: state.econ, analyst: !!state.analyst, legendPinned: !!state.legendPinned, mode: state.mode, reasons: state.reasons, assistantLog: state.assistantLog, cmpViews: state.cmpViews })); } catch { /* storage full or blocked: state stays in memory */ }
    document.dispatchEvent(new CustomEvent("ev:plans-changed")); };

  const baselineOut = engine.run(defaults).out;
  // the date the unit states and per-unit extra chargers refer to: today's fleet or the planning horizon (demand.assessAt)
  const assessedAt = () => (state.params["demand.assessAt"] === "horizon" ? `fleet at ${state.params["demand.horizon"]}` : `fleet at ${M.observedEnd}`);
  let horizonVal = null; // forecast reliability per horizon; the marks appear when it arrives
  dbFetch(HORIZON_URL).then((r) => (r.ok ? r.json() : null)).catch(() => null).then((x) => { if (x) { horizonVal = x; renderPhases(); if (state.out) renderImpactTiles(); } });
  const compareOut = () => {
    if (state.compare === "baseline") return baselineOut;
    const sc = state.scenarios.find((s) => s.id === state.compare);
    if (!sc) { state.compare = "baseline"; return baselineOut; }
    return engine.run({ ...defaults, ...sc.params }).out;
  };
  const compareParams = () => { const sc = state.compare === "baseline" ? null : state.scenarios.find((s) => s.id === state.compare); return sc ? { ...defaults, ...sc.params } : defaults; };

  // ---------------- layout
  const busy = el("div", { class: "sw-busy", role: "status", "aria-live": "polite", hidden: true }, el("i"), "Recalculating…");
  const progress = el("div", { class: "sw-progress", hidden: true, "aria-hidden": "true" });
  const status = el("p", { class: "sw-status", "aria-live": "polite" });
  const cmpSel = el("select", { "aria-label": "Compare with", onchange: (e) => { state.compare = e.target.value; state.cmpOut = compareOut(); recalc(null); } });
  const nameIn = el("input", { type: "text", placeholder: "Plan name", "aria-label": "Plan name", maxlength: 60 });
  const panelBtn = (key, ...label) => el("button", { type: "button", class: "sw-btn", "aria-expanded": "false", "aria-controls": `sw-panel-${key}`, "data-action": `panel-${key}`, onclick: () => togglePanel(key) }, ...label);
  const plansBtn = panelBtn("plans", icon("plans"), "Saved plans"), historyBtn = panelBtn("history", icon("leadTime"), "History");
  // Compare plans and Intelligence lookup open their existing views (unchanged); they sit in the workspace navigation with Saved plans
  const compareBtn = el("button", { type: "button", class: "sw-btn", "data-action": "compare-mode", onclick: () => { lookup.close(); compareMode.show(); } }, icon("compare", 20), "Compare plans");
  const lookupBtn = el("button", { type: "button", class: "sw-btn", "data-action": "lookup", "aria-controls": "sw-lookup", onclick: () => { compareMode.close(); lookup.show(); } }, icon("search", 20), "Intelligence lookup");
  // Planning assistant: a floating button (bottom right, lightning mark) that opens the assistant as a floating panel over the Impact column
  const assistantBtn = el("button", { type: "button", class: "as-fab", "aria-label": "Planning assistant", title: "Planning assistant", "aria-expanded": "false", "aria-controls": "sw-panel-assistant", "data-action": "panel-assistant", onclick: () => togglePanel("assistant") });
  assistantBtn.innerHTML = '<svg viewBox="0 0 24 24" width="26" height="26" aria-hidden="true" focusable="false"><path d="M13.2 2 4.5 13.4h6.1L9.6 22l8.9-11.6h-6.2L13.2 2z" fill="currentColor"/></svg>';
  const topbar = el("div", { class: "sw-topbar" },
    el("div", { class: "sw-topbar-left" }, status), // the status line shows only errors and settings-translation notes (routine "Engine ready" text is hidden by CSS)
    el("div", { class: "sw-topbar-actions sw-actionbar", role: "toolbar", "aria-label": "Plan actions" },
      el("label", { class: "sw-actionbar-compare" }, icon("compare"), el("span", {}, "Compare with"), cmpSel), historyBtn,
      el("button", { type: "button", class: "sw-btn", onclick: resetAll, "data-action": "reset" }, "Reset to baseline"),
      el("button", { type: "button", class: "sw-btn", onclick: exportGeoJSON, "data-action": "export-geojson" }, icon("download"), "Export GeoJSON")));
  const plansPanel = el("section", { class: "sw-panel", id: "sw-panel-plans", hidden: true, "aria-label": "Saved plans and presets" });
  const historyPanel = el("section", { class: "sw-panel", id: "sw-panel-history", hidden: true, "aria-label": "Change history" });
  const stepper = el("ol", { class: "sw-stepper", role: "tablist", "aria-label": "Planning phases" });
  const phasePanel = el("div", { class: "sw-phase-panel", role: "tabpanel" });
  const phaseNav = el("div", { class: "sw-phase-nav" });
  // Simple and Analyst are two views of state.params; switching changes what is shown and nothing else
  // One switch for both: Analyst = the five-phase settings on the left and the analyst detail in Numbers at a glance; off = the Simple cards
  const setMode = (m) => { state.mode = m; state.analyst = m === "analyst"; persist(); renderPhases(); if (state.out) renderImpactTiles(); };
  const modeBar = el("button", { type: "button", class: "sv-mode sv-analyst-toggle", "aria-pressed": "false", "data-action": "analyst-mode", title: "Switch between the Simple cards and the full Analyst settings", onclick: () => setMode(state.mode === "analyst" ? "simple" : "analyst") }, el("span", { class: "sv-knob", "aria-hidden": "true" }), "Analyst mode"), simpleHost = el("div", { class: "sv-host" });
  const left = el("aside", { class: "sw-left", "aria-label": "Parameter control panel" }, modeBar, simpleHost, stepper, phasePanel, phaseNav);
  const metricSel = el("select", { "aria-label": "Map colour", onchange: (e) => { state.metric = e.target.value; persist(); drawMap(); } }, METRICS.map(([v, l]) => el("option", { value: v }, l)));
  const focusSel = el("select", { "aria-label": "Focus on district unit", onchange: (e) => { const v = e.target.value; if (v === "") { state.selection = null; map.fitAll(); } else selectUnit(+v, true); } },
    el("option", { value: "" }, "All Karnataka"), M.units.map((u, i) => el("option", { value: i }, u.name)));
  const layerLabel = Object.fromEntries(LAYERS);
  const layerInput = (k) => el("label", k === "assembly" && !bundle.assembly_constituencies ? { title: "Not included in this copy: the K-GIS licence does not clearly allow redistribution" } : {}, el("input", { type: "checkbox", "data-layer": k, disabled: k === "assembly" && !bundle.assembly_constituencies, onchange: (e) => { state.layers[k] = e.target.checked; if (state.view && state.view !== "district") { state.view = "custom"; viewSel.value = "custom"; } persist(); drawMap(); } }), layerLabel[k]);
  // map layers grouped by what an officer looks for, most used first (every LAYERS entry appears once)
  const LAYER_GROUPS = [["Plan and results", ["portfolio", "diff", "candidates"]], ["Charging supply and gaps", ["chargers", "corridorGaps", "urbanGaps", "critical"]],
    ["People and demand", ["underserved", "population"]], ["Roads and grid", ["roads", "kptcl"]], ["Boundaries", ["ulb", "assembly"]], ["Premises and land use", ["publicPremises", "kiadb", "nres"]]];
  const layerBox = el("div", { class: "sw-layers", role: "group", "aria-label": "Map layers" }, LAYER_GROUPS.map(([g, keys]) => el("fieldset", { class: "sw-menu-group" }, el("legend", {}, g), keys.map(layerInput))));
  const changeChip = el("div", { class: "sw-change", role: "status", "aria-live": "polite", hidden: true });
  const mapRoot = el("div", { class: "sw-map" },
    el("canvas", { role: "img", "aria-label": "Karnataka scenario map: district-unit colours and layers are drawn from the current engine outputs" }),
    el("div", { class: "sw-tip", "data-map-tip": "", hidden: true }),
    el("div", { class: "sw-zoom" }, el("button", { type: "button", "data-zoom-in": "", "aria-label": "Zoom in", title: "Zoom in" }, "+"), el("button", { type: "button", "data-zoom-out": "", "aria-label": "Zoom out", title: "Zoom out" }, "−"), el("button", { type: "button", "data-zoom-all": "", "aria-label": "Show all Karnataka", title: "Show all Karnataka" }, "⤢")),
    progress, changeChip, busy);
  const modeBox = el("div", { class: "sw-editmodes", "data-edit-modes": "", hidden: true, role: "toolbar", "aria-label": "Infrastructure edit modes" },
    [["add", "+ ADD"], ["remove", "− REMOVE"], ["modify", "✎ MODIFY"]].map(([m, l]) => el("button", { type: "button", "data-edit-mode": m, "aria-pressed": "false", onclick: () => setEditMode(m) }, l)));
  mapRoot.append(modeBox);
  const legendBox = el("div", { class: "sw-legend", "data-map-legend": "", id: "sw-map-legend", role: "region", "aria-label": "Map legend" });
  // Legend control above the scale bar: ticked = legend always shown; unticked = shown only while the control (or the legend) is hovered or focused
  const legendPin = el("input", { type: "checkbox", "data-legend-pin": "", "aria-controls": "sw-map-legend", onchange: (e) => { state.legendPinned = e.target.checked; persist(); placeLegend(); } });
  const legendCtl = el("label", { class: "sw-legend-toggle", title: "Hover to see the legend; tick to keep it open" }, legendPin, " Legend");
  mapRoot.append(legendCtl);
  const recommend = el("button", { type: "button", class: "sw-btn sw-btn-small", onclick: () => { const ph = PHASES[state.phase - 1]; state.metric = ph.metric; for (const k of Object.keys(state.layers)) state.layers[k] = ph.layers.includes(k) || k === "portfolio"; syncMapControls(); persist(); drawMap(); } }, "Recommended view for this phase");
  const VIEWS = { custom: ["Custom", null], priority: ["Act first (planning date)", { metric: "decisionCar", layers: ["portfolio"], tab: "units", legend: true }],
    access: ["People far from a charger", { metric: "access", layers: ["underserved", "portfolio"], legend: true }], towns: ["Town squares with no charger", { metric: "stateCar", layers: ["urbanGaps", "ulb", "portfolio"], tab: "escom", legend: true }],
    hubs: ["Estates and transport hubs", { metric: "stateCar", layers: ["kiadb", "publicPremises", "chargers", "portfolio"], legend: true }], single: ["Towns on a single charger", { metric: "stateCar", layers: ["critical", "chargers", "ulb"], legend: true }], highway: ["Highway", { metric: "corridorGap", layers: ["roads", "corridorGaps", "portfolio"], tab: "highways" }],
    plan: ["Plan", { metric: "sites", layers: ["portfolio", "underserved", "diff"] }], eligibility: ["Eligibility", { metric: "stateCar", layers: ["candidates", "portfolio"] }],
    feasibility: ["Feasibility", { metric: "stateCar", layers: ["kptcl", "publicPremises", "ulb", "kiadb", "candidates", "portfolio"] }], district: ["District-scoped", { metric: "stateCar", layers: ["portfolio", "underserved", "corridorGaps"], tab: "budget" }] };
  const viewSel = el("select", { "aria-label": "Planning view", "data-view-select": "", onchange: (e) => setView(e.target.value) }, Object.entries(VIEWS).map(([k, [l]]) => el("option", { value: k }, l)));
  function setView(v) {
    if (!VIEWS[v]) return;
    state.view = v; viewSel.value = v; const cfg = VIEWS[v][1];
    if (cfg) { state.metric = cfg.metric; for (const k of Object.keys(state.layers)) state.layers[k] = cfg.layers.includes(k); if (cfg.tab) { if (cfg.tab === "units") state.unitQ.sort = "rank"; state.tab = cfg.tab; renderTabs(); }
      if (cfg.legend) { state.legendPinned = true; legendPin.checked = true; placeLegend(); } }
    if (v === "district" && !(state.selection && state.selection.type === "unit")) { const ui = state.focus !== null && state.focus >= 0 ? state.focus : 0; selectUnit(ui, true); }
    syncMapControls(); persist(); drawMap();
  }
  const expandBtn = el("button", { type: "button", class: "sw-btn sw-btn-small", "aria-pressed": "false", "data-action": "expand-map", onclick: () => setExpanded(!center.classList.contains("is-expanded")) }, "Expand map");
  const editBar = el("div", { class: "sw-editbar", "data-edit-bar": "", hidden: true, role: "region", "aria-label": "Infrastructure Edit Mode" });
  // top-right map menus (normal and expanded map): ⋯ = view, colour, focus and the recommended view; ⚙ = layers. One open at a time.
  const menuField = (label, ctl) => el("label", { class: "sw-menu-field" }, el("span", {}, label), ctl);
  const viewMenu = el("div", { class: "sw-menu-panel", id: "sw-map-view-menu", role: "dialog", "aria-label": "Map view options", hidden: true },
    el("b", { class: "sw-menu-title" }, "Map view"), el("div", { class: "sw-menu-group" }, menuField("View", viewSel), menuField("Colour units by", metricSel), menuField("Focus", focusSel)), el("div", { class: "sw-menu-group" }, recommend,
      el("button", { type: "button", class: "sw-btn sw-btn-small", "data-action": "map-reset-view", onclick: () => { state.metric = MAP_DEFAULT.metric; setLayers(MAP_DEFAULT.layers); state.selection = null; focusSel.value = ""; map.fitAll(); } }, "Reset map view")));
  // ⚙ quick actions: every layer off, or back to the default layers (plan sites and changes). Either makes the view Custom.
  function setLayers(on) { for (const k of Object.keys(state.layers)) state.layers[k] = !!on[k]; state.view = "custom"; syncMapControls(); persist(); drawMap(); }
  const layerMenu = el("div", { class: "sw-menu-panel", id: "sw-map-layer-menu", role: "dialog", "aria-label": "Map layers", hidden: true }, el("b", { class: "sw-menu-title" }, "Map layers"),
    el("div", { class: "sw-menu-group sw-layer-actions" },
      el("button", { type: "button", class: "sw-btn sw-btn-small", "data-action": "layers-hide-all", onclick: () => setLayers({}) }, "Hide all layers"),
      el("button", { type: "button", class: "sw-btn sw-btn-small", "data-action": "layers-reset", onclick: () => setLayers(MAP_DEFAULT.layers) }, "Reset layers")), layerBox);
  const menuBtn = (icon, label, panel) => el("button", { type: "button", class: "sw-menu-btn", "aria-label": label, title: label, "aria-haspopup": "dialog", "aria-expanded": "false", "aria-controls": panel.id, onclick: (e) => { e.stopPropagation(); openMenu(panel.hidden ? panel : null); } }, icon);
  const viewBtn = menuBtn("⋯", "Map view options", viewMenu), layerBtn = menuBtn("⚙", "Map layers", layerMenu);
  function openMenu(panel) {
    for (const [p, b] of [[viewMenu, viewBtn], [layerMenu, layerBtn]]) { const on = p === panel; p.hidden = !on; b.setAttribute("aria-expanded", String(on)); b.classList.toggle("is-active", on); }
  }
  const menus = el("div", { class: "sw-map-menus" }, el("div", { class: "sw-menu-btns" }, viewBtn, layerBtn), viewMenu, layerMenu);
  mapRoot.append(menus);
  document.addEventListener("pointerdown", (e) => { if (!menus.contains(e.target) && !(viewMenu.hidden && layerMenu.hidden)) openMenu(null); });
  menus.addEventListener("keydown", (e) => { if (e.key === "Escape" && !(viewMenu.hidden && layerMenu.hidden)) { e.stopPropagation(); const b = viewMenu.hidden ? layerBtn : viewBtn; openMenu(null); b.focus(); } });
  const center = el("section", { class: "sw-center", "aria-label": "Map" }, editBar, el("div", { class: "sw-map-toolbar" }, expandBtn, el("span", { class: "sw-info" }, el("button", { type: "button", class: "sw-info-btn", "aria-label": "About this map", "aria-describedby": "sw-map-help" }, "i"), el("span", { class: "sw-info-tip", role: "tooltip", id: "sw-map-help", text: "District units are the 29 RTO-crosswalk groups drawn on Census 2011 polygons (Vijayanagar inside Ballari). Unit colours pair registering-office demand with listed capacity: an estimate, not where vehicles charge. Parameters marked * act on the displayed results only cumulatively. Pinch or scroll to zoom; drag to pan." }))), mapRoot, legendBox);
  // Legend placement. Pinned: below the map (normal view) or docked in a floating panel over the right fifth of the screen (expanded map).
  // Unpinned: hidden, and shown on hover/focus of the Legend control, over the map (normal) or in the same right-hand panel (expanded).
  let legendPeek = false, peekTimer = null;
  function placeLegend() {
    const expanded = center.classList.contains("is-expanded"), pinned = !!state.legendPinned, show = pinned || legendPeek;
    legendPin.checked = pinned; legendCtl.classList.toggle("is-active", show);
    const inline = pinned && !expanded; // the original layout: a full-width block under the map
    if (inline ? legendBox.parentNode !== center : legendBox.parentNode !== mapRoot) (inline ? mapRoot.after(legendBox) : mapRoot.append(legendBox));
    legendBox.hidden = !show;
    legendBox.classList.toggle("is-dock", expanded && show);
    legendBox.classList.toggle("is-peek", !expanded && !pinned && show);
    center.classList.toggle("has-legend-dock", expanded && pinned); // reserve the right fifth so the docked legend never covers the map
  }
  const peek = (on) => { clearTimeout(peekTimer);
    if (on) { if (!legendPeek) { legendPeek = true; placeLegend(); } return; }
    // a short grace period lets the pointer travel from the control to the legend (longer in the expanded view, where the panel is across the screen)
    peekTimer = setTimeout(() => { legendPeek = false; placeLegend(); }, center.classList.contains("is-expanded") ? 600 : 250); };
  for (const n of [legendCtl, legendBox]) { n.addEventListener("pointerenter", () => peek(true)); n.addEventListener("pointerleave", () => peek(false)); }
  legendCtl.addEventListener("focusin", () => peek(true)); legendCtl.addEventListener("focusout", () => peek(false));
  placeLegend();
  const detail = el("div", { class: "sw-detail", "aria-live": "polite" });
  const tilesHost = el("div", { class: "it-tiles", "data-impact-tiles": "" });
  const impactExpand = el("button", { type: "button", class: "sw-btn sw-btn-small", "aria-pressed": "false", "data-action": "expand-impact", onclick: () => setImpactExpanded(!right.classList.contains("is-expanded")) }, "Expand");
  const right = el("aside", { class: "sw-right", "aria-label": "Numbers at a glance" },
    el("div", { class: "it-header" }, el("h3", {}, icon("overview", 20), "Numbers at a glance"), el("span", { class: "it-header-actions" }, impactExpand)), tilesHost,
    el("h3", { text: "Selection" }), detail);
  const impactTip = createTip(right);
  const runInfo = () => ({ run: state.outStamp, vintage: bundle.as_of.registrations_through, config: bundle.provenance.config_sha256.slice(0, 10) });
  const headline = (o) => { const k = kpis(o); return { sites: k.sitesPlanned, public_inr_lakh: rnd(k.publicCost, 1), people: Math.round(k.peopleReached), highway_km: rnd(o.planner.measures.corridorKmClosed, 1) }; };
  const settled = (label, values) => new Promise((done) => { const n = +(root.dataset.recalcCount || 0); setParams(values, { id: Object.keys(values)[0], label }); const wait = () => (root.dataset.engineError ? done(null) : +(root.dataset.recalcCount || 0) > n ? done({ ...runInfo(), result: headline(state.out) }) : setTimeout(wait, 40)); wait(); });
  const assistant = createAssistant({ el, fmt, M, PARAMS: P, showVal, persist: () => persist(), get: () => ({ params: state.params, out: state.out, log: state.assistantLog, act: actFirstRows({ out: state.out, params: state.params, M, today: TODAY_M }) }), go: (t) => goTo(t),
    apply: (changes, request) => { if ("plan.corridor" in changes || "plan.area" in changes || "plan.town" in changes) pendingFit = true; return settled(`Assistant: ${request.slice(0, 60)}`, changes); },
    restore: (params) => setParams(params, { id: "assistant.undo", label: "Assistant change undone" }),
    compare: async (changes, alternative, request) => { // both plans are saved under their own names; the active plan is only changed if the request said so
      const base = { ...state.params, ...changes }, alt = { ...base, ...alternative }; let a, b; try { a = engine.run(base).out; b = engine.run(alt).out; } catch { engine.run(state.params); return null; }
      const keep = (name, params, o) => { const s = { id: `sc-${Date.now()}-${state.scenarios.length}`, name: name.slice(0, 60), at: new Date().toISOString(), vintage, params: structuredClone(params), econ: { ...state.econ }, kpis: kpis(o) }; state.scenarios.push(s); return s; };
      const s2 = keep(`Compared: ${request}`, alt, b); state.compare = s2.id; state.cmpOut = b; fillCompare(); const ha = headline(a), hb = headline(b), d = diffOutputs(a, b);
      if (Object.keys(changes).length && !same(base, state.params)) await settled(`Assistant: ${request.slice(0, 60)}`, changes); else { engine.run(state.params); persist(); renderAll(); }
      const line = (w, h) => `${w}: ${fmt(h.sites)} sites, ₹${fmt(h.public_inr_lakh / 100, 1)} crore, ${fmt(h.people)} people newly within reach, ${fmt(h.highway_km)} km of highway gap closed.`;
      return { ...runInfo(), result: { plan: ha, alternative: hb }, lines: [line("Your plan", ha), line("The alternative", hb), `${fmt(100 * d.sites.jaccard)}% of sites are the same. The alternative is saved in Saved plans and shown as the comparison in every tile.`] }; } });
  const decisionFile = createDecisionFile({ el, fmt, M, engine, defaults, bundle, get: () => state, finance: () => financeLines(financeSummary(state.out, M), state.params, M, fmt), rerender: () => renderTabs(), persist: () => persist(), table: (...a) => table(...a), showVal, PD, runInfo, onSite: (s) => showSite(s), setParam: (...a) => setParam(...a) });
  const tabs = el("nav", { class: "sw-tabs sw-nav", "aria-label": "Workspace views" });
  const bottomNav = el("nav", { class: "sw-bottom-nav", "aria-label": "Saved plans and decision file" });
  const tabBody = el("div", { class: "sw-tab-body" });
  const advBody = el("div", { class: "sw-adv-body" });
  const advanced = el("details", { class: "sw-advanced", "data-advanced": "" }, el("summary", {}, el("b", { text: "Advanced validation & reliability" }), el("span", { class: "sw-small", text: " Forecast accuracy, holdout tests, model performance, robustness and on-demand sensitivity. Static evidence and live checks are labelled separately; nothing here runs until you ask." })), advBody);
  advanced.addEventListener("toggle", () => { if (advanced.open && !advBody.childNodes.length) renderAdvanced(); });
  const compareMode = createCompareMode({ el, fmt, M, bundle, PARAMS: P, defaults, gaps: baselineOut.corridorGap.byCorridor, current: () => state.params, saved: () => state.scenarios,
    load: () => state.cmpViews || [], store: (v) => { state.cmpViews = v; persist(); },
    onAdopt: (params, name) => { compareMode.close(); state.params = { ...defaults, ...structuredClone(params) }; persist(); renderPhases(); recalc({ id: "compare.adopt", label: `Adopted from Compare mode: ${name}` }); },
    onSaveSet: (list) => { const at = new Date().toISOString(), set = `set-${Date.now()}`; list.filter((v) => !state.scenarios.some((s) => s.name === `Compare: ${v.name}`.slice(0, 60) && same(s.params, v.params))).forEach((v, i) => state.scenarios.push({ id: `sc-${Date.now()}-${i}`, name: `Compare: ${v.name}`.slice(0, 60), at, vintage, params: structuredClone(v.params), econ: { ...state.econ }, kpis: kpis(v.out), set }));
      fillCompare(); persist(); renderPanels(); } });
  // ---- resizable columns: drag the vertical bars between settings | map | numbers at a glance (wide screens only; widths kept in localStorage)
  const SPLIT_STORE = "voltplan.split.v1", SPLIT = { left: [300, 560, 330], right: [280, 760, 330] } /* settings below 300 px wraps its phase footer */, MAP_MIN = 420;
  const swGrid = el("div", { class: "sw-grid sw-grid-split" });
  const widths = (() => { try { const s = JSON.parse(localStorage.getItem(SPLIT_STORE) || "null"); return s && typeof s === "object" ? s : {}; } catch { return {}; } })();
  // one layout for both columns: each within its limits; if together they would squeeze the map below MAP_MIN, the column NOT being
  // adjusted (prio = the one being dragged or reset) gives way first, so the column you move always gets the width you ask for
  const layout = (prio = "left") => {
    const avail = swGrid.clientWidth - 4 * 7 - 2 * 10 - MAP_MIN; // 4 column gaps and the two 10 px bars, then the map minimum
    const out = {}; for (const s of ["left", "right"]) out[s] = Math.max(SPLIT[s][0], Math.min(SPLIT[s][1], widths[s] ?? SPLIT[s][2]));
    if (avail > 0 && out.left + out.right > avail) { const other = prio === "left" ? "right" : "left";
      out[other] = Math.max(SPLIT[other][0], avail - out[prio]); if (out.left + out.right > avail) out[prio] = Math.max(SPLIT[prio][0], avail - out[other]); }
    return { left: Math.round(out.left), right: Math.round(out.right) };
  };
  let lastPrio = "left";
  const clampW = (side, v) => { const saved = widths[side]; widths[side] = v; const w = layout(side)[side]; widths[side] = saved; return w; };
  const applyWidths = (prio = lastPrio) => { lastPrio = prio; const l = layout(prio); for (const side of ["left", "right"]) swGrid.style.setProperty(`--sw-${side}-w`, `${l[side]}px`); };
  const saveWidths = () => { try { localStorage.setItem(SPLIT_STORE, JSON.stringify(widths)); } catch { /* storage blocked */ } };
  // reset and keyboard steps glide to the new width (CSS transition on the columns); the map stays frozen until the glide ends
  let glideTimer = 0;
  const glide = (fn) => { map.freeze(true); swGrid.classList.add("is-gliding"); fn(); clearTimeout(glideTimer); glideTimer = setTimeout(() => { swGrid.classList.remove("is-gliding"); map.freeze(false); }, 260); };
  const splitter = (side) => {
    const bar = el("div", { class: `sw-split sw-split-${side}`, role: "separator", tabindex: "0", "aria-orientation": "vertical", "aria-label": side === "left" ? "Resize the settings panel" : "Resize the numbers panel", title: "Drag to resize · double-click to reset", "data-split": side });
    const setAria = () => { const v = layout(lastPrio)[side]; bar.setAttribute("aria-valuenow", String(v)); bar.setAttribute("aria-valuemin", String(SPLIT[side][0])); bar.setAttribute("aria-valuemax", String(SPLIT[side][1])); };
    let start = null, raf = 0;
    bar.addEventListener("pointerdown", (e) => { if (e.button !== 0) return; e.preventDefault(); bar.setPointerCapture(e.pointerId); start = { x: e.clientX, w: layout(lastPrio)[side] }; map.freeze(true); swGrid.classList.add("is-resizing"); bar.classList.add("is-active"); });
    bar.addEventListener("pointermove", (e) => { if (!start) return; const dx = e.clientX - start.x; widths[side] = clampW(side, start.w + (side === "left" ? dx : -dx));
      if (!raf) raf = requestAnimationFrame(() => { raf = 0; applyWidths(side); setAria(); }); });
    const end = () => { if (!start) return; start = null; swGrid.classList.remove("is-resizing"); map.freeze(false); bar.classList.remove("is-active"); saveWidths(); setAria(); };
    bar.addEventListener("pointerup", end); bar.addEventListener("pointercancel", end); bar.addEventListener("lostpointercapture", end);
    bar.addEventListener("dblclick", () => { delete widths[side]; glide(() => applyWidths(side)); saveWidths(); setAria(); });
    bar.addEventListener("keydown", (e) => { const step = e.shiftKey ? 64 : 16, grow = side === "left" ? "ArrowRight" : "ArrowLeft", shrink = side === "left" ? "ArrowLeft" : "ArrowRight";
      if (e.key !== grow && e.key !== shrink && e.key !== "Home") return; e.preventDefault();
      widths[side] = e.key === "Home" ? SPLIT[side][2] : clampW(side, layout(lastPrio)[side] + (e.key === grow ? step : -step)); glide(() => applyWidths(side)); saveWidths(); setAria(); });
    setAria(); return bar;
  };
  swGrid.append(left, splitter("left"), center, splitter("right"), right);
  new ResizeObserver(() => applyWidths()).observe(swGrid); // a narrower window re-clamps the columns so the map keeps its minimum
  // Intelligence Lookup (appended last so the workspace map stays the first .sw-map in the section): read-only current state; gets the baseline run and default settings only, never state.params or state.out
  const lookup = createLookup({ el, M, out: baselineOut, params: defaults, bundle });
  lookup.root.id = "sw-lookup";
  const calendarHost = el("section", { class: "ac", "data-activity-calendar": "", "aria-labelledby": "ac-title" });
  host.replaceChildren(calendarHost, topbar, tabs, compareMode.root, assistant.root, historyPanel, swGrid, tabBody, bottomNav, plansPanel, advanced, assistantBtn, lookup.root);
  assistant.root.classList.add("as-float");
  assistant.root.querySelector(".sw-panel-head")?.append(el("button", { type: "button", class: "as-close ds-close-x", "aria-label": "Close the assistant", title: "Close", onclick: () => { if (state.panel === "assistant") togglePanel("assistant"); assistantBtn.focus(); } }, "×"));
  // the floating panel sits over the Impact column (right-aligned with it, at least 400 px wide); where Impact is not a side column, at the right edge
  function placeAssistant() {
    if (assistant.root.hidden) return;
    const r = right.getBoundingClientRect(), side = r.width > 0 && r.width < innerWidth * 0.4 && r.left > innerWidth * 0.5;
    const w = side ? Math.min(innerWidth - 32, Math.max(r.width, 400)) : Math.min(innerWidth - 32, 420), rt = side ? Math.max(16, innerWidth - r.right) : 16;
    assistant.root.style.setProperty("--as-width", `${Math.round(w)}px`); assistant.root.style.setProperty("--as-right", `${Math.round(rt)}px`);
  }
  addEventListener("resize", placeAssistant);
  // the button shows while the workspace is on screen
  new IntersectionObserver(([e]) => assistantBtn.classList.toggle("is-offscreen", !e.isIntersecting)).observe(host);
  document.addEventListener("keydown", (e) => { if (e.key === "Escape" && state.panel === "assistant" && !center.classList.contains("is-expanded")) { togglePanel("assistant"); assistantBtn.focus(); } });
  const map = createScenarioMap(mapRoot, M, { onSelect: handleSelect, legend: legendBox });
  // ⚙ menu: street-map style (Plain = quiet default; Detailed = shops, fuel, food, hotels at street zoom). Kept outside .sw-layers on purpose.
  const styleGroup = el("fieldset", { class: "sw-menu-group sw-basemap-styles", "data-basemap-styles": "" }, el("legend", {}, "Street map"),
    map.basemapStyles().map((s) => el("label", { title: s.hint }, el("input", { type: "radio", name: "sw-basemap-style", value: s.id, checked: s.selected, onchange: () => map.setBasemapStyle(s.id) }), el("span", {}, s.label, el("small", {}, s.hint)))),
    el("p", { class: "sw-menu-note", text: "Places come from OpenStreetMap and show at street zoom." }));
  if (map.basemapStyles().length) layerMenu.append(styleGroup); // no street tile provider: the built-in road map needs no choice

  function syncMapControls() {
    metricSel.value = METRICS.some(([v]) => v === state.metric) ? state.metric : (state.metric = "stateCar");
    viewSel.value = state.view || "custom";
    layerBox.querySelectorAll("input").forEach((i) => { i.checked = !!state.layers[i.dataset.layer] && !i.disabled; });
  }
  function fillCompare() {
    cmpSel.replaceChildren(el("option", { value: "baseline" }, "Baseline (engine defaults)"), ...state.scenarios.map((s) => el("option", { value: s.id }, `${s.name}${s.vintage !== vintage ? " (older data, recomputed)" : ""}`)));
    cmpSel.value = state.compare;
  }

  // ---------------- parameter changes and recalculation
  let timer = null, pending = null;
  function setParam(id, value, { delay = 0, note } = {}) {
    const from = state.params[id];
    if (same(from, value)) return;
    state.params = { ...state.params, [id]: value, ...(id === "plan.budget" ? { "plan.budgetEntered": true } : {}) }; // P55: an entered budget is no longer the reference
    pending = pending && pending.id === id ? { ...pending, to: value } : { id, from, to: value, note };
    persist();
    clearTimeout(timer); busy.hidden = false; progress.hidden = false; root.classList.add("is-stale"); setImpactStatus("updating");
    timer = setTimeout(() => recalc(pending), delay);
    renderPhases();
  }
  // Several parameters as one change (one recalculation, one history entry)
  function setParams(values, change) {
    const next = { ...state.params, ...values, ...("plan.budget" in values && !same(values["plan.budget"], state.params["plan.budget"]) ? { "plan.budgetEntered": true } : {}) }; if (same(next, state.params)) return;
    state.params = next; persist(); clearTimeout(timer); pending = null; setImpactStatus("updating"); renderPhases(); recalc(change);
  }
  // Choosing a highway also sets the number of sites that closes every gap its eligible sites can close (the officer can change it)
  function pickCorridor(sel) {
    const from = state.params["plan.corridor"], change = { id: "plan.corridor", from, to: sel };
    if (!sel) { map.fitAll(); return setParams({ "plan.corridor": null, "plan.siteTarget": null }, change); }
    let c; try { c = engine.run({ ...state.params, "plan.corridor": sel, "plan.town": null, "plan.siteTarget": null }).out.corridorPlan; } catch (err) { status.textContent = `This section cannot be planned: ${err.message}.`; status.classList.add("is-error"); renderPhases(); return; }
    const gap = c.directions.reduce((t, d) => t + d.gapKm, 0);
    state.tab = "highways"; setParams({ "plan.corridor": sel, "plan.town": null, "plan.siteTarget": gap > 0.5 ? Math.max(1, c.sitesToCloseAll || c.norm) : state.params["plan.siteTarget"] }, change);
    if (!from || from.name !== sel.name || from.from !== sel.from || from.to !== sel.to) pendingFit = true;
  }
  let pendingFit = false;
  const GROUPS = [["Supply", ["supply"]], ["Demand", ["fleet", "factors"]], ["Need & capacity", ["corridorGap", "urbanGap", "carDist", "access", "statewide", "units", "shortage"]], ["Costs", ["costs"]], ["Site selection", ["scope", "demandUnits", "coverage", "planner"]]];
  function showChange(entry, trace, d) {
    const rec = new Set(trace.filter((t) => t.recomputed).map((t) => t.node));
    const parts = GROUPS.map(([label, nodes]) => {
      if (label === "Site selection") { if (!nodes.some((n) => rec.has(n))) return `${label}: not affected`; const a = d.sites.added.length, x = d.sites.dropped.length; return a || x ? `${label}: +${a} / −${x} sites (${Math.round(100 * d.sites.jaccard)}% kept)` : `${label}: recalculated, no change`; }
      return `${label}: ${nodes.some((n) => rec.has(n)) ? "recalculated" : "not affected"}`; });
    changeChip.replaceChildren(el("b", { text: entry.from === null ? entry.label : `${entry.label}: ${entry.from} → ${entry.to}` }), el("span", { text: parts.join(" · ") }),
      el("button", { type: "button", class: "sw-x", "aria-label": "Dismiss change summary", onclick: () => { changeChip.hidden = true; } }, "×"));
    changeChip.hidden = false;
    return parts.join(" · ");
  }
  function recalc(change) {
    busy.hidden = false; progress.hidden = false; root.classList.add("is-stale");
    requestAnimationFrame(() => setTimeout(() => {
      const prev = state.out;
      let r;
      try { r = engine.run(state.params); } catch (err) { // never show stale results as current
        console.error("scenario engine:", err);
        busy.hidden = true; progress.hidden = true;
        status.textContent = `Recalculation failed (${err.message}). The figures below are for the previous setting${change ? ` (before ${PD[change.id] ? PD[change.id].label : change.id})` : ""}.`;
        status.classList.add("is-error"); root.dataset.engineError = "true"; pending = null; setImpactStatus("failed", err.message);
        return;
      }
      status.classList.remove("is-error"); delete root.dataset.engineError;
      state.out = r.out; state.outStamp = stampOf(state.params); state.lastTrace = `${r.trace.filter((t) => t.recomputed).map((t) => t.node).join(", ") || "none"} recomputed in ${fmt(r.ms, 0)} ms`;
      if (!state.cmpOut) state.cmpOut = compareOut();
      if (change && prev) {
        const d = diffOutputs(prev, r.out), def = PD[change.id];
        const entry = { at: new Date().toISOString(), phase: def ? def.phase : null, id: change.id, label: change.label || (def ? def.label : change.id), note: change.note || null,
          from: change.label ? null : def ? showVal(def, change.from) : String(change.from), to: change.label ? null : def ? showVal(def, change.to) : String(change.to),
          recomputed: r.trace.filter((t) => t.recomputed).map((t) => t.node), reused: r.trace.filter((t) => !t.recomputed).map((t) => t.node), ms: r.ms,
          moved: d.kpis.map((k) => ({ key: k.key, from: k.from, to: k.to })), units: d.units.slice(0, 12), unitCount: d.units.length,
          sitesAdded: d.sites.added.length, sitesDropped: d.sites.dropped.length };
        state.history.push(entry); state.last = entry; state.lastGroups = showChange(entry, r.trace, d);
      }
      status.textContent = `Recalculated in ${fmt(r.ms, 0)} ms · ${r.trace.filter((t) => t.recomputed).length} of ${r.trace.length} stages recomputed, ${r.trace.filter((t) => !t.recomputed).length} reused from cache`;
      root.dataset.recalcCount = String(+(root.dataset.recalcCount || 0) + 1);
      pending = null; busy.hidden = true; progress.hidden = true; root.classList.remove("is-stale"); persist(); renderAll(); if (pendingFit) { pendingFit = false; map.fitSection(state.out.scope); }
    }, 0));
  }
  function togglePanel(key) {
    state.panel = state.panel === key ? null : key;
    for (const [k, btn, panel] of [["plans", plansBtn, plansPanel], ["history", historyBtn, historyPanel], ["assistant", assistantBtn, assistant.root]]) {
      const open = state.panel === k; panel.hidden = !open; btn.setAttribute("aria-expanded", String(open)); btn.classList.toggle("is-active", open);
    }
    renderPanels(); if (state.panel === "assistant") { placeAssistant(); assistant.connect(); }
    if (state.panel) ({ plans: plansPanel, history: historyPanel, assistant: assistant.root })[state.panel].querySelector(state.panel === "assistant" ? "textarea" : "input, button")?.focus();
  }
  // the map grows to full screen and back as one smooth morph (View Transitions); instant where unsupported or motion is reduced
  function setExpandedSmooth(on) {
    if (center.classList.contains("is-expanded") === on) return;
    if (!document.startViewTransition || matchMedia("(prefers-reduced-motion: reduce)").matches) return setExpanded(on);
    center.style.viewTransitionName = "sw-map-center";
    document.startViewTransition(() => setExpanded(on)).finished.finally(() => { center.style.viewTransitionName = ""; });
  }
  // an expanded view closes from a red × in its top-right corner (ds-close-x); collapsed, the same button reads as before
  function closeX(btn, on, closeLabel, openText) { btn.classList.toggle("ds-close-x", on); btn.textContent = on ? "×" : openText; if (on) { btn.setAttribute("aria-label", closeLabel); btn.title = "Close"; } else { btn.removeAttribute("aria-label"); btn.removeAttribute("title"); } }
  function setExpanded(on) {
    center.classList.toggle("is-expanded", on); document.body.classList.toggle("sw-map-expanded", on); placeLegend();
    closeX(expandBtn, on, "Close expanded map", "Expand map"); expandBtn.setAttribute("aria-pressed", String(on));
    if (on) expandBtn.focus();
  }
  document.addEventListener("keydown", (e) => { if (e.key === "Escape" && center.classList.contains("is-expanded")) setExpanded(false); });

  // ---------------- controls
  function control(d) {
    const v = state.params[d.id], changed = !same(v, defaults[d.id]);
    const id = `sw-${d.id.replace(/\W/g, "-")}`;
    const hz = d.id === "demand.horizon" ? horizonReliability(horizonVal, M.observedEnd, v) : null;
    // tooltips stay short and plain; the full technical notes stay in the page (hidden) for audits and the QA scripts
    // the horizon line is at most 10 words, so with the 20-word tooltip the total stays within 30 for every horizon
    const HZ_PLAIN = { validated: "checked against real data", indicative: "only partly checked against real data", outside: "less accurate than repeating last year", insufficient: "too few data to check yet", unvalidated: "not checked against real data" };
    const extra = d.id === "demand.horizon" ? el("span", {}, el("span", { class: "sw-tip-more" }, hz ? `Forecasts this far ahead: ${HZ_PLAIN[hz.status] || "not checked against real data"}.` : ""), el("span", { hidden: true, "data-horizon-note": "", text: horizonNote(hz, horizonVal) }))
      : d.refs ? el("span", { hidden: true, "data-weighting-refs": "", text: `Reference results of the default plan, not live results: ${d.options.map(([k, l]) => d.refs[k] ? `${l.split(":")[0]}: ${fmt(d.refs[k][0] / 1e5, 2)} lakh people and ${fmt(d.refs[k][1])} settlements newly within reach` : null).filter(Boolean).join("; ")}. The Impact tiles show the live figures for your plan.` }) : null;
    const head = el("div", { class: "sw-ctl-head" },
      el("label", { for: id }, icon(PARAM_ICON[d.id.split(".")[0]]), d.label, d.map ? null : el("abbr", { class: "sw-ast", title: "Changes the figures, but has no separate layer of its own on the map." }, "*")),
      d.help || extra ? el("span", { class: "sw-info" }, el("button", { type: "button", class: "sw-info-btn", "aria-label": `About ${d.label}`, "aria-describedby": `${id}-help` }, "i"), el("span", { class: "sw-info-tip", role: "tooltip", id: `${id}-help` }, d.help, extra)) : null,
      el("span", { class: "sw-tags" }, d.external ? el("span", { class: "sw-ext", title: "A figure supplied by another agency, such as the ESCOM, a charging operator or the transport department." }, "agency input") : null));
    const reset = changed ? el("button", { type: "button", class: "sw-reset", title: `Reset to default (${showVal(d, defaults[d.id])})`, onclick: () => (d.type === "corridor" ? pickCorridor(null) : setParam(d.id, structuredClone(defaults[d.id]))) }, "↺ default") : null;
    let input;
    // an entered value beside presets or a slider (d.custom): validated, shown in the custom unit (scale: stored 0.12 -> 12 %), labelled as entered
    const customBox = (entered) => { const sc = d.custom.scale || 1, show = (x) => +(x * sc).toFixed(6), warn = el("small", { class: "po-warn", "aria-live": "polite" });
      const num = el("input", { type: "number", min: show(d.custom.min), max: show(d.custom.max), step: show(d.custom.step), value: entered ? show(v) : "", hidden: !entered, "aria-label": `${d.label}, entered value in ${d.custom.unit}`, "data-custom": d.id,
        onchange: (e) => { const n = +e.target.value / sc; if (e.target.value !== "" && customOk(d, +n.toFixed(9))) { e.target.removeAttribute("aria-invalid"); warn.textContent = ""; setParam(d.id, +n.toFixed(9), { note: `entered: ${d.custom.why}` }); } else { e.target.setAttribute("aria-invalid", "true"); warn.textContent = `Enter ${show(d.custom.min)} to ${show(d.custom.max)} ${d.custom.unit} in steps of ${show(d.custom.step)}.`; } } });
      return { num, warn, label: `${show(v)} ${d.custom.unit} (entered)` }; };
    const pctText = (x) => (d.pct ? `${fmt(100 * x, d.step < 0.01 ? 1 : 0)}%` : fmt(x, d.step < 1 ? 2 : 0));
    const marks = d.marks ? el("datalist", { id: `${id}-marks` }, d.marks.map(([x, l]) => el("option", { value: x, label: l }))) : null;
    const marksNote = d.marks ? el("small", { class: "sw-marks", text: d.marks.map(([x, l]) => `${l} ${pctText(x)}`).join(" · ") }) : null;
    if (d.type === "select" && d.custom) { // a preset, or a value entered from another guideline
      const entered = !d.options.some((o) => same(o[0], v)), { num, warn, label } = customBox(entered);
      const sel = el("select", { id, onchange: (e) => { if (e.target.value === "custom") { num.hidden = false; num.focus(); return; } num.hidden = true; warn.textContent = ""; setParam(d.id, d.options[+e.target.value][0]); } },
        d.options.map(([val, lab], i) => el("option", { value: i, selected: same(val, v) }, lab)), el("option", { value: "custom", selected: entered }, entered ? label : "Other value…"));
      input = el("div", { class: "sv-pair" }, sel, num, warn);
    } else if (d.type === "select" && d.ui === "stops") { // a slider with only the positions the engine supports
      const at = Math.max(0, d.options.findIndex((o) => same(o[0], v))), out = el("output", { for: id, text: d.options[at][1] });
      input = el("div", { class: "sw-range sw-stops" }, el("input", { id, type: "range", min: 0, max: d.options.length - 1, step: 1, value: at, list: `${id}-ticks`, "aria-valuetext": d.options[at][1],
        oninput: (e) => { const o = d.options[+e.target.value]; out.textContent = o[1]; e.target.setAttribute("aria-valuetext", o[1]); setParam(d.id, o[0], { delay: 180 }); } }), out,
        el("datalist", { id: `${id}-ticks` }, d.options.map((o, i) => el("option", { value: i, label: o[1] }))));
    } else if (d.type === "select") {
      input = el("select", { id, onchange: (e) => setParam(d.id, d.options[+e.target.value][0]) }, d.options.map(([val, lab], i) => el("option", { value: i, selected: same(val, v) }, d.id === "demand.horizon" ? horizonLabel(lab, horizonReliability(horizonVal, M.observedEnd, val)) : lab)));
    } else if (d.type === "levels") { // per-category public share: each row shows the surveyed shares of the active evidence set
      const src = state.params["demand.paramSet"] === "assumption" ? M.cfg.energy.previous_assumptions : M.cfg.energy, seg = P.find((x) => x.id === "demand.segments");
      input = el("div", { class: "sw-list", id }, el("table", { class: "sw-table" }, el("tbody", {}, seg.options.filter(([k]) => state.params["demand.segments"].includes(k)).map(([k, lab]) => { const sh = src.public_share[k];
        return el("tr", {}, el("th", { scope: "row", text: lab }), el("td", {}, el("select", { "aria-label": `Public share level for ${lab}`, "data-level": k, onchange: (e) => { const nv = { ...v }; if (e.target.value) nv[k] = e.target.value; else delete nv[k]; setParam(d.id, nv); } },
          el("option", { value: "", selected: !v[k] }, `Same as above (${state.params["demand.public"]})`), ["low", "base", "high"].map((l) => el("option", { value: l, selected: v[k] === l }, `${l[0].toUpperCase()}${l.slice(1)}: ${Math.round(100 * sh[l])}%`))))); }))));
    } else if (d.type === "range") {
      const outside = v < d.min || v > d.max, out = el("output", { for: id, text: outside ? `${fmt(v)} (entered)` : pctText(v) });
      const slider = el("input", { id, type: "range", min: d.min, max: d.max, step: d.step, value: outside ? (v > d.max ? d.max : d.min) : v, list: marks ? `${id}-marks` : null, "aria-valuetext": pctText(v),
        oninput: (e) => { out.textContent = pctText(+e.target.value); e.target.setAttribute("aria-valuetext", pctText(+e.target.value)); setParam(d.id, +e.target.value, { delay: 180 }); } });
      const cb = d.custom ? customBox(outside) : null;
      input = el("div", {}, el("div", { class: "sw-range" }, slider, out), marks, marksNote,
        cb ? el("div", { class: "sv-pair" }, el("button", { type: "button", class: "sw-btn sw-btn-small", "data-action": `custom-${d.id}`, onclick: () => { cb.num.hidden = false; cb.num.focus(); } }, "Enter custom value"), cb.num, cb.warn) : null);
    } else if (d.type === "number") {
      input = el("input", { id, type: "number", min: d.min, max: d.max, step: d.step, value: v === null ? "" : v, placeholder: v === null ? d.placeholder || "not reported" : "",
        onchange: (e) => { const t = e.target.value.trim(); if (t === "") return setParam(d.id, d.def === null ? null : d.def);
          let n = +t; if (!Number.isFinite(n)) return; n = Math.min(d.max, Math.max(d.min, n)); e.target.value = n; setParam(d.id, n); } });
    } else if (d.type === "toggle") {
      input = el("label", { class: "sw-switch" }, el("input", { id, type: "checkbox", checked: !!v, onchange: (e) => { if (d.id === "supply.editsOn" && !e.target.checked && editMode && editMode.kind === "infra") leaveEdit(); setParam(d.id, e.target.checked); if (d.id === "supply.editsOn" && e.target.checked) enterEdit(); } }), el("span", { text: v ? "On" : "Off" }));
    } else if (d.type === "multi") {
      input = el("div", { class: "sw-multi", id, role: "group" }, d.options.map(([val, lab]) => el("label", {}, el("input", { type: "checkbox", checked: v.includes(val),
        onchange: (e) => { const next = e.target.checked ? [...v, val].filter((x, i, a) => a.indexOf(x) === i) : v.filter((x) => x !== val); if (d.nonEmpty && !next.length) { e.target.checked = true; e.target.closest(".sw-multi").dataset.note = "At least one must stay ticked."; e.target.closest(".sw-multi").title = "At least one must stay ticked."; return; } setParam(d.id, next); } }), lab)));
    } else if (d.type === "goal") {
      const set = (g) => setParam(d.id, g), cur = v || { metric: "people", share: 0.7 };
      input = el("div", { class: "sv-pair", id }, el("select", { "aria-label": "Goal measure", onchange: (e) => set(e.target.value ? { ...cur, metric: e.target.value } : null) }, el("option", { value: "" }, "No goal"), Object.entries(GOAL_LABELS).map(([k, l]) => el("option", { value: k, selected: !!v && v.metric === k }, `Share ${l}`))),
        v ? el("input", { type: "number", min: 1, max: 100, step: 1, value: Math.round(100 * v.share), "aria-label": "Goal in percent", onchange: (e) => { const n = +e.target.value; if (n >= 1 && n <= 100) set({ ...cur, share: n / 100 }); else e.target.value = Math.round(100 * v.share); } }) : null);
    } else if (d.type === "accessOverrides") {
      const ids = Object.keys(v);
      input = el("div", { class: "sw-list", id }, ids.length ? el("ul", {}, ids.map((x) => { const c = M.items[M.itemIndex.get(x)]; return el("li", { title: `Access: ${v[x].access}. Permission: ${v[x].permission}` }, c ? c.name || c.kind.replace("_", " ") : x, el("button", { type: "button", class: "sw-x", "aria-label": `Remove the access record for ${x}`, onclick: () => { const nv = { ...v }; delete nv[x]; setParam(d.id, nv); } }, "×")); })) : el("p", { class: "sw-empty", text: "None. Open a left-out premise on the map to record access and permission." }));
    } else if (d.type === "corridor") {
      input = corridorPicker({ el, M, value: v, gaps: baselineOut.corridorGap.byCorridor, onPick: pickCorridor, id });
    } else if (d.type === "edits") {
      const rows = editRows(v, M), n = rows.length;
      input = el("div", { class: "sw-list", id }, n ? el("ul", {}, rows.map((r) => el("li", {}, `${r.what}: ${r.label}${r.where ? ` (${r.where})` : ""}`))) : el("p", { class: "sw-empty", text: "No saved changes." }),
        el("button", { type: "button", class: "sw-btn sw-btn-small", "data-action": "enter-edit-mode", onclick: enterEdit, disabled: !!editMode }, editMode ? "Edit mode is open on the map" : n ? "Edit changes" : "Enter Infrastructure Edit Mode"));
    } else if (d.type === "locks") {
      const rows = [...v.locked.map((x) => ["locked", x]), ...v.excluded.map((x) => ["excluded", x])];
      input = el("div", { class: "sw-list", id }, rows.length ? el("ul", {}, lockRows(v, M, state.out).map((r) => el("li", {}, `${r.kind === "locked" ? "Locked" : "Excluded"}: ${r.label}${r.where ? ` (${r.where})` : ""}${r.outcome && r.outcome !== "planned" ? ` · ${r.outcome.replace(`${r.id} `, "")}` : ""}`, el("button", { type: "button", class: "sw-x", "aria-label": `Remove ${r.kind} ${r.id}`,
        onclick: () => setParam(d.id, { ...v, [r.kind]: v[r.kind].filter((y) => y !== r.id) }) }, "×")))) : el("p", { class: "sw-empty", text: "None. Lock candidate sites to reserve them for funding, or exclude them." }),
        el("button", { type: "button", class: "sw-btn sw-btn-small", "data-action": "enter-lock-mode", onclick: () => enterLockEdit(), disabled: !!editMode }, editMode ? "Edit mode is open on the map" : "Modify on Map"));
    } else if (d.type === "fleet") {
      const uSel = el("select", { "aria-label": "Unit" }, M.units.map((u) => el("option", { value: u.key }, u.name)));
      const sSel = el("select", { "aria-label": "Segment" }, P.find((x) => x.id === "demand.segments").options.map(([s, l]) => el("option", { value: s }, l)));
      const nIn = el("input", { type: "number", min: 1, max: 100000, step: 10, value: 500, "aria-label": "Vehicles" });
      const mSel = el("select", { "aria-label": "From month" }, M.pathMonths.filter((m, i) => i % 3 === 2).map((m) => el("option", { value: m }, m)));
      if (state.focus !== null && state.focus >= 0) uSel.value = M.units[state.focus].key;
      input = el("div", { class: "sw-list", id }, v.length ? el("ul", {}, v.map((a, i) => el("li", {}, `${M.units[M.unitIndex.get(a.unit)].name}: +${fmt(a.vehicles)} ${a.segment.replace(/_/g, " ")} from ${a.month}`,
        el("button", { type: "button", class: "sw-x", "aria-label": "Remove fleet addition", onclick: () => setParam(d.id, v.filter((_, j) => j !== i)) }, "×")))) : null,
        el("div", { class: "sw-fleet-form" }, uSel, sSel, nIn, mSel, el("button", { type: "button", class: "sw-btn sw-btn-small", "data-action": "add-fleet", onclick: () => {
          const n = Math.round(+nIn.value); if (!(n > 0)) return; const unit = uSel.value;
          setParam(d.id, [...v, { unit, segment: sSel.value, vehicles: n, month: mSel.value }], { note: `fleet addition in ${M.units[M.unitIndex.get(unit)].name}` });
          selectUnit(M.unitIndex.get(unit), true); } }, "Add")));
    } else if (d.type === "unitcaps") {
      const rows = Object.entries(v || {});
      input = el("div", { class: "sw-list", id }, rows.length ? el("ul", {}, rows.map(([k, cap]) => el("li", {}, `${M.units[M.unitIndex.get(k)] ? M.units[M.unitIndex.get(k)].name : k}: ≤ ₹${fmt(+cap)} lakh`,
        el("button", { type: "button", class: "sw-x", "aria-label": `Remove cap for ${k}`, onclick: () => { const nv = { ...v }; delete nv[k]; setParam(d.id, nv); } }, "×")))) : el("p", { class: "sw-empty", text: "No caps. Set them in Geographic distribution → District budget, below the map." }));
    } else if (d.type === "town") {
      input = el("select", { id, onchange: (e) => setParam(d.id, e.target.value || null) }, el("option", { value: "" }, "No town: district units decide"), M.towns ? [...M.towns.keys()].sort().map((k) => el("option", { value: k, selected: k === v }, k)) : null);
    } else if (d.type === "units") {
      input = el("div", { class: "sw-units", id, role: "group" }, M.units.map((u) => el("label", {}, el("input", { type: "checkbox", checked: v.includes(u.key),
        onchange: (e) => { setParam(d.id, e.target.checked ? [...v, u.key] : v.filter((x) => x !== u.key)); if (e.target.checked) selectUnit(M.unitIndex.get(u.key), true); } }), u.name)));
    }
    const off = d.inactive ? d.inactive(state.params) : null; // P55, P57: a setting the current plan does not use says why
    return el("div", { class: `sw-ctl${changed ? " is-changed" : ""}${off ? " is-inactive" : ""}`, "data-param": d.id }, head, input, off ? el("p", { class: "sw-help po-warn", "data-inactive": "", text: `Not used now: ${off}.` }) : null, el("div", { class: "sw-ctl-foot" }, reset));
  }

  const phaseParams = (n) => P.filter((d) => d.phase === n && !d.retired);
  const phaseSubset = (n) => Object.fromEntries(phaseParams(n).map((d) => [d.id, state.params[d.id]]));
  // Minimum registrations (states.minReg): hidden in normal planning, offered only when the data have units it can affect
  let minRegOpen = false;
  function minRegPrompt() {
    const d = PD["states.minReg"], v = state.params["states.minReg"], rows = (state.out || baselineOut).units.rows;
    const missing = rows.filter((r) => r.last12 === null || r.last12 === undefined || Number.isNaN(r.last12)), low = rows.filter((r) => r.last12 !== null && r.last12 !== undefined && r.last12 < v);
    const lowest = rows.filter((r) => typeof r.last12 === "number").sort((a, b) => a.last12 - b.last12)[0], changed = !same(v, defaults[d.id]);
    if (!missing.length && !low.length && !changed && !minRegOpen) return null;
    const msg = `${missing.length ? `${missing.length} unit${missing.length === 1 ? " has" : "s have"} no registration figure for the last 12 months (missing, not zero). ` : ""}${low.length ? `${low.length} unit${low.length === 1 ? " is" : "s are"} below ${fmt(v)} registrations (${low.slice(0, 4).map((r) => `${r.name} ${fmt(r.last12)}`).join(", ")}${low.length > 4 ? ", …" : ""}). ` : ""}`;
    return el("div", { class: "sw-prompt", "data-minreg": "shown" }, el("p", { text: `${msg}Units below the minimum are classed "Unknown (evidence too weak)" rather than given a shortage state that weak evidence cannot support. ${rows.filter((r) => r.state.car.state === "Unknown (evidence too weak)").length} unit(s) are Unknown at the current threshold.` }),
      minRegOpen || changed ? control(d) : el("button", { type: "button", class: "sw-btn sw-btn-small", "data-action": "open-minreg", onclick: () => { minRegOpen = true; renderPhases(); } }, "Adjust the evidence threshold"));
  }
  function renderPhases() {
    const simple = state.mode === "simple"; modeBar.setAttribute("aria-pressed", String(!simple));
    simpleHost.hidden = !simple; stepper.hidden = phasePanel.hidden = phaseNav.hidden = simple;
    if (simple) simpleHost.replaceChildren(simpleView({ el, fmt, M, PARAMS: P, params: state.params, defaults, horizonVal, out: state.out || baselineOut, gaps: baselineOut.corridorGap.byCorridor, onSet: (values, label) => setParams(values, { id: Object.keys(values)[0], label }), onCorridor: pickCorridor, onAnalyst: () => setMode("analyst") }));
    stepper.replaceChildren(...PHASES.map((ph) => {
      return el("li", {}, el("button", { type: "button", role: "tab", "aria-selected": String(state.phase === ph.n), class: state.phase === ph.n ? "is-active" : "", "data-phase": ph.n,
        onclick: () => goPhase(ph.n) }, el("span", { class: "sw-step-n", text: ph.n }), icon(ph.icon, 20), el("span", { class: "sw-step-t", text: ph.title })));
    }));
    const ph = PHASES[state.phase - 1];
    phasePanel.replaceChildren(...[el("h3", {}, icon(ph.icon, 20), `${ph.n} · ${ph.title}`),
      ...phaseParams(ph.n).filter((d) => !d.contextual && (!d.showIf || d.showIf(state.params))).map(control), ph.n === 3 ? minRegPrompt() : null, ph.n === 4 ? econGroup() : null].filter(Boolean));
    phaseNav.replaceChildren(
      el("button", { type: "button", class: "sw-btn", disabled: state.phase === 1, onclick: () => goPhase(state.phase - 1), "data-action": "back" }, "Back"),
      el("span", { class: "sw-phase-count", text: `Phase ${state.phase} of 5` }),
      state.phase < 5 ? el("button", { type: "button", class: "sw-btn sw-btn-primary", onclick: () => { snapshot(state.phase); goPhase(state.phase + 1); }, "data-action": "next" }, "Save snapshot & next")
        : el("button", { type: "button", class: "sw-btn sw-btn-primary", onclick: () => { snapshot(5); renderPhases(); }, "data-action": "next" }, "Save snapshot"));
  }
  function snapshot(n) {
    const snaps = state.snapshots[n], sub = phaseSubset(n), last = snaps[snaps.length - 1];
    if (!last || !same(last.params, sub)) { snaps.push({ v: snaps.length + 1, at: new Date().toISOString(), params: structuredClone(sub) }); persist(); }
  }
  function goPhase(n) { if (n < 1 || n > 5) return; state.phase = n; persist(); renderPhases(); }

  // ---------------- Phase 4: Operator economics (illustrative), linked to the engine costs node and the live portfolio
  let econModel; // undefined = not loaded, null = unavailable
  const lakhFmt = (inr) => (inr === null || inr === undefined || !Number.isFinite(inr) ? "—" : `₹${fmt(inr / 1e5, 2)} lakh`);
  function setEcon(patch) { state.econ = { ...state.econ, ...patch }; persist(); renderPhases(); if (state.tab === "finance") renderTabs(); } // the Financial plan's operating costs read state.econ
  function econGroup() {
    const box = el("section", { class: "sw-econ", "aria-labelledby": "sw-econ-title" }, el("h4", { id: "sw-econ-title", text: "Operator economics (illustrative)" }));
    if (econModel === undefined) { loadEconModel().then((m) => { econModel = m; if (state.phase === 4) renderPhases(); }); box.append(el("p", { class: "sw-small", text: "Loading tariffs and presets…" })); return box; }
    if (!econModel) { box.append(el("p", { class: "sw-small", text: "outputs/financial_model/scenario_model.json not found: operator economics unavailable (not zero)." })); return box; }
    const e = state.econ, inp = resolveInputs(econModel, e, state.out, M.cfg), cd = econModel.common_defaults;
    const sel = (label, key, opts, val) => el("label", { class: "sw-econ-field" }, label, el("select", { onchange: (ev) => setEcon({ [key]: ev.target.value }) }, opts.map(([v, l]) => el("option", { value: v, selected: v === val }, l))));
    const num = (label, key, val, step, unit, nature) => el("label", { class: "sw-econ-field" }, el("span", {}, label, el("i", { class: `sw-nat sw-nat-${nature}`, text: nature })),
      el("span", { class: "sw-econ-input" }, el("input", { type: "number", step, min: 0, value: val, onchange: (ev) => { const t = ev.target.value.trim(); setEcon({ [key]: t === "" ? null : +t }); } }), el("small", { text: unit })));
    box.append(el("p", { class: "sw-small", text: "Illustrative operating arithmetic for one planned site (BESCOM Configuration 1, the engine's site), using the engine's PM E-DRIVE CAPEX, subsidy and operator contribution. Not a forecast, profitability finding or bankable estimate." }),
      el("div", { class: "sw-econ-grid" },
        sel("Preset", "preset", econModel.scenarios.map((x) => [x.id, x.label]), e.preset),
        sel("Utilisation basis", "utilBasis", [["preset", "Preset value"], ["bescom", `BESCOM metered (${fmt(100 * M.cfg.energy.capacity_model.observed_utilisation_24h.base, 1)}%)`], ["demand", "Demand-implied, statewide"], ["unit", "Demand-implied, by district unit"], ["manual", "Enter manually"]], e.utilBasis),
        e.utilBasis === "manual" ? num("Utilisation (share of 24-h nameplate)", "utilManual", e.utilManual, 0.01, "0–1", "assumption") : null,
        num("Charging tariff", "tariff", inp.tariff, 0.5, "₹/kWh", "assumption"),
        num("Electricity purchase tariff", "purchase", inp.purchase, 0.1, "₹/kWh · KERC LT-6(c)", e.purchase === null || e.purchase === undefined || e.purchase === "" ? "sourced" : "assumption"),
        num("Operating days per year", "days", inp.common.operating_days_per_year, 1, "days", "assumption"),
        num("Land lease", "lease", inp.common.annual_land_lease_inr, 10000, "₹/year", "assumption"),
        num("Software", "software", inp.common.annual_software_cost_inr, 5000, "₹/year", "assumption"),
        num("Maintenance", "maint", inp.common.annual_maintenance_rate_of_hardware, 0.01, "share of EVSE CAPEX/year", "assumption"),
        num("Civil works (not costed by the engine)", "civil", e.civil, 0.5, "₹ lakh/site", "assumption")));
    box.append(el("p", { class: "sw-small", text: `Utilisation: ${inp.util === null || inp.util === undefined ? "per district unit" : `${fmt(100 * inp.util, 1)}%`} · ${inp.utilNote}. Connected load ${fmt(state.out.costs.connected)} kW; fixed charge ₹${fmt(cd.fixed_charge_inr_per_kw_month)}/kW/month (KERC, sourced); capital-cost multiplier ${fmt(inp.multiplier, 2)} (preset). Cost overruns above the benchmark fall on the operator.` }));
    const util = e.utilBasis === "unit" ? state.out.statewide.horizon.car.measures?.uNameplate ?? null : inp.util;
    const cats = ["A", "B", "C"], count = {}, nUp = state.out.planner.measures.upgrades;
    for (const s of state.out.planner.sites) if (s.intervention !== "upgrade") count[s.category] = (count[s.category] || 0) + 1; // new sites only, as the Financial plan
    const rows = cats.map((c) => { const r = util === null ? null : siteEconomics(inp, state.out.costs, c, Math.min(1, util), e.civil || 0);
      if (!r || r.status !== "ok") return [`Category ${c}`, fmt(count[c] || 0), "—", "—", "—", "—", "—", "—", "—"];
      const m = r.metrics; return [`Category ${c}`, fmt(count[c] || 0), lakhFmt(m.capex), lakhFmt(r.operatorCapex), `${fmt(m.energy)} kWh`, lakhFmt(m.revenue), lakhFmt(m.opex), lakhFmt(m.margin),
        `${m.payback === null ? "no payback" : `${fmt(m.payback, 1)} y`} / ${r.operatorPayback === null ? "no payback" : `${fmt(r.operatorPayback, 1)} y`}`]; });
    box.append(el("h5", { text: `Per site${e.utilBasis === "unit" ? " (statewide demand-implied utilisation; by-unit results in the portfolio line below)" : ""}` }),
      table(["Category", "New sites in plan", "CAPEX (benchmark × preset multiplier + civil works)", "Operator contribution", "Annual energy", "Revenue", "OPEX", "Operating margin", "Payback: full CAPEX / operator share"], rows),
      el("p", { class: "sw-small", "data-econ-capex-note": "" }, `CAPEX here is illustrative: the engine's benchmark cost × the preset multiplier (${fmt(inp.multiplier, 2)})${e.civil ? ` + civil works ₹${fmt(e.civil, 2)} lakh` : ""}. The Financial plan's capital totals use the benchmark cost alone.${nUp ? ` ${fmt(nUp)} upgrades of listed sites are not costed here.` : ""}`));
    const be = util === null ? null : siteEconomics(inp, state.out.costs, "C", Math.min(1, util), e.civil || 0);
    const pf = portfolioEconomics(inp, state.out, e, e.civil || 0);
    box.append(el("p", { class: "sw-small", text: `Break-even utilisation (operating, before CAPEX): ${be && be.status === "ok" && be.metrics.breakEven !== null ? `${fmt(100 * be.metrics.breakEven, 1)}%` : "not defined"}. Operator-viable sites (positive operating margin, illustrative): ${fmt(pf.viable)} of ${fmt(pf.assessed)} assessed${pf.assessed < pf.total ? ` (${fmt(pf.total - pf.assessed)} without a utilisation estimate)` : ""}.` }));
    const rates = [0.02, 0.05, 0.1, 0.15, 0.2, 0.3], tm = [0.8, 1, 1.2];
    box.append(el("h5", { text: "Sensitivity: operating margin per Category C site by utilisation and charging tariff" }),
      table(["Utilisation", ...tm.map((k) => `Tariff ₹${fmt(inp.tariff * k, 1)}/kWh`)], rates.map((u) => [`${fmt(100 * u, 0)}%`, ...tm.map((k) => { const r = siteEconomics({ ...inp, tariff: inp.tariff * k }, state.out.costs, "C", u, e.civil || 0); return r.status === "ok" ? lakhFmt(r.metrics.margin) : "—"; })])),
      el("p", { class: "sw-small", text: `Sourced: purchase tariff and fixed charge (KERC Tariff Order 2025, S47); CAPEX and subsidy (engine: BEE Oct 2025 EVSE benchmark, ESCOM SR 2025-26 upstream estimate, PM E-DRIVE shares). Measured diagnostic: BESCOM FY24 utilisation. Assumptions: charging tariff, presets, days, lease, software, maintenance, civil works. Excluded: ${econModel.exclusions.slice(0, 3).join(" ")}` }));
    return box;
  }
  // ---------------- Impact tab: six tiles (src/modules/impact-tiles.js), engine outputs only
  const stampOf = (params) => { const t = JSON.stringify(params) + bundle.provenance.config_sha256; let h = 0; for (let i = 0; i < t.length; i++) h = (h * 31 + t.charCodeAt(i)) >>> 0; return h.toString(16); };
  const TODAY_M = new Date().toISOString().slice(0, 7);
  let reruns = { stamp: null, list: [] }, rerunTimer = null;
  function availabilityNow() { const p = state.params, E = M.cfg.energy; 
    const lvl = { low: "low", central: "base", high: "high" }[p["cap.scenario"]]; return (p["supply.paramSet"] === "evidence" ? E.availability : E.previous_supply_assumptions.availability)[lvl]; }
  function impactStatus() { if (root.dataset.engineError) return { kind: "failed", text: status.textContent }; if (root.classList.contains("is-stale")) return { kind: "updating" }; return state.outStamp === stampOf(state.params) ? { kind: "current" } : { kind: "updating" }; }
  function setImpactStatus(kind, text) { const c = tilesHost.querySelector("[data-impact-status]"); if (!c) return; c.dataset.impactStatus = kind; c.className = `it-chip it-chip-${kind}`; c.textContent = kind === "current" ? "Current" : kind === "updating" ? "Updating: figures below are for the previous setting" : `Failed: ${text}`; }
  function compareLabel() { if (state.compare === "baseline") return "Baseline (engine defaults)"; const sc = state.scenarios.find((x) => x.id === state.compare); return sc ? `${sc.name}${sc.vintage !== vintage ? ` (saved on older data ${sc.vintage}; recomputed on current data)` : ""}` : "Baseline (engine defaults)"; }
  function renderImpactTiles() {
    const out = state.out, cmp = state.cmpOut || baselineOut, scopeDiffers = !sameScope(out, cmp), sameCmp = scopeDiffers || (state.compare === "baseline" && stampOf(state.params) === stampOf(defaults)); // plans for different areas are not compared
    const obsM = bundle.forecast.months_observed, obsV = bundle.forecast.statewide_observed;
    impactTip.clear();
    calendarHost.replaceChildren(...activityCalendar({ el, fmt, M, rows: actFirstRows({ out, params: state.params, M, today: TODAY_M }), today: TODAY_M, onUnit: (i) => selectUnit(i, true) }));
    renderGlance(tilesHost, { defaults,
      out, cmp: sameCmp ? out : cmp, scopeDiffers, params: state.params, status: impactStatus(), compareLabel: compareLabel(), registrationsThrough: bundle.as_of.registrations_through, configHash: bundle.provenance.config_sha256.slice(0, 10),
      // statewide fleet: last month the rolling-origin backtest validates (outputs/web/horizon_validation.json); district units and segments: 12 months
      validatedTo: horizonVal ? M.pathMonths[Math.max(11, ...horizonVal.rows.filter((r) => r.status === "validated").map((r) => r.h - 1))] || M.pathMonths[11] : M.pathMonths[11], unitValidatedTo: M.pathMonths[11], today: TODAY_M, bundle, M, policyBreaks: (M.cfg.demand_evidence && M.cfg.demand_evidence.policy_breaks) || [] /* not in the bundle today: ticks omitted, not hard-coded */, analyst: !!state.analyst, stamp: state.outStamp, trace: state.lastTrace,
      monthly: (m) => { const i = obsM.indexOf(m); if (i >= 0) return obsV[i]; const f = out.fleet.state.find((x) => x.month === m); return f ? f.value : null; },
      carDemandAt: (m) => { const d = out.trajectory.demandPath.find((x) => x.month === m); return d ? d.demand : null; },
      availability: availabilityNow(), nameplate: out.statewide.horizon.car.measures?.nameplate ?? null, operational: out.statewide.horizon.car.measures?.operational ?? null,
      last: state.last, changeGroups: state.lastGroups, diff: sameCmp ? null : diffOutputs(cmp, out), candidates: M.cands.length, tip: impactTip,
      onSelectUnit: (ui) => { selectUnit(ui, true); mapRoot.scrollIntoView({ block: "nearest", behavior: "smooth" }); },
      onActFirstView: () => { setView("priority"); mapRoot.scrollIntoView({ block: "nearest", behavior: "smooth" }); }, onUnitsTab: () => { state.unitQ.sort = "rank"; goTab("units"); },
      onShowLayer: (layer) => { state.layers[layer] = true; syncMapControls(); persist(); drawMap(); mapRoot.scrollIntoView({ block: "nearest", behavior: "smooth" }); },
      onBracket: (box) => sensitivityBracket(box), unitSort: state.unitSort, unitsAll: !!state.unitsAll, onUnitSort: (v) => { state.unitSort = v; renderImpactTiles(); }, onUnitsAll: () => { state.unitsAll = !state.unitsAll; renderImpactTiles(); },
      moneyMetric: state.moneyMetric, onMoneyMetric: (v) => { state.moneyMetric = v; renderImpactTiles(); }, reruns: reruns.stamp === state.outStamp ? reruns.list : [], onExtend: () => companionRuns([3], true),
    });
  }
  // E10a: budget reruns (separate engine runs, budget only) in idle time; dropped if the scenario changes meanwhile
  function companionRuns(factors = [0.5, 1.5, 2], force = false) {
    clearTimeout(rerunTimer);
    rerunTimer = setTimeout(() => {
      const stamp = state.outStamp; if (stampOf(state.params) !== stamp) return;
      const have = reruns.stamp === stamp ? reruns.list : [], list = [...have];
      for (const k of factors) { const budget = Math.round(state.params["plan.budget"] * k); if (list.some((r) => r.budget === budget)) continue;
        const o = engine.run({ ...state.params, "plan.budget": budget }).out, m = o.planner.measures, last = o.impact.prefix.at(-1) || { people: 0, settlements: 0, km: 0, urban: 0 };
        list.push({ budget, sites: m.sites, people: m.peopleReached, settlements: m.settlementsReached, km: m.corridorKmClosed, urban: m.urbanCells, prefixEnd: last, totalCost: m.totalProjectCost + o.planner.verification.cost, infraCost: m.totalProjectCost, publicCost: o.planner.totalPublic, operator: m.operatorShare }); }
      engine.run(state.params); // restore the cache for the current scenario
      if (stampOf(state.params) !== stamp) return;
      reruns = { stamp, list: list.sort((a, b) => a.budget - b.budget) }; if (force || !root.classList.contains("is-stale")) { renderImpactTiles(); if (state.tab === "finance") renderTabs(); }
    }, force ? 0 : 500);
  }
  // E10b: capacity sensitivity bracket at the horizon (single-setting variations), on demand
  function sensitivityBracket(box) {
    const base = state.params, variants = [["cap.scenario", "low"], ["cap.scenario", "high"], ["cap.service", 0.2], ["cap.service", 0.5], ["cap.power", "high"], ["cap.hours", 8], ["supply.paramSet", "assumption"]];
    const rows = []; const r0 = engine.run(base).out.statewide.horizon.car; rows.push(["Current settings", "—", fmt(r0.capacity), fmt(r0.demand / r0.capacity, 2)]);
    for (const [id, v] of variants) { if (same(base[id], v)) continue; const r = engine.run({ ...base, [id]: v }).out.statewide.horizon.car; rows.push([PD[id].label, showVal(PD[id], v), fmt(r.capacity), fmt(r.demand / r.capacity, 2)]); }
    engine.run(base);
    const ratios = rows.map((r) => +r[3].replace(/,/g, "")).filter(Number.isFinite);
    box.replaceChildren(el("p", { class: "sw-small", text: `Demand ÷ practical capacity at ${base["demand.horizon"]} ranges ${fmt(Math.min(...ratios), 2)}–${fmt(Math.max(...ratios), 2)} across single settings: the crossing month holds only under the current assumptions.` }),
      table(["Assumption", "Value", "Practical capacity kWh/day", "D ÷ Q"], rows));
  }
  function setImpactExpanded(on) { right.classList.toggle("is-expanded", on); document.body.classList.toggle("sw-map-expanded", on); closeX(impactExpand, on, "Close expanded view", "Expand"); impactExpand.setAttribute("aria-pressed", String(on)); }
  document.addEventListener("keydown", (e) => { if (e.key === "Escape" && right.classList.contains("is-expanded")) setImpactExpanded(false); });

  // ---------------- selection detail
  // ---------------- Infrastructure Edit Mode (Portion 5, parameter 6): pending changes on the map, saved into the scenario as one change
  let editMode = null; // { kind: "infra" | "locks", pending, layers }: pending edits are not in the scenario until saved
  // Modify Candidate Sites (Portion 8, parameter 65): the same edit-mode pattern for plan.locks, each change with a reason
  function enterLockEdit() {
    if (editMode) return;
    editMode = { kind: "locks", pending: structuredClone(state.params["plan.locks"]), reasons: { ...state.reasons }, layers: { ...state.layers } };
    state.layers.portfolio = true; state.layers.candidates = true; syncMapControls(); state.selection = null;
    renderEditBar(); renderPhases(); renderDetail(); drawMap(); mapRoot.scrollIntoView({ block: "nearest", behavior: "smooth" });
  }
  function setLockPending(action, id, reason) {
    const r = { ...editMode.reasons }, l = applyLock(editMode.pending, action, id), on = l.locked.includes(id) || l.excluded.includes(id);
    if (on) r[id] = { action: action === "lock" ? "Committed" : "Ruled out", reason, at: new Date().toISOString() }; else delete r[id];
    editMode.pending = l; editMode.reasons = r; renderEditBar(); renderDetail(); drawMap();
  }
  // Infrastructure Edit Mode: + ADD (map clicks or coordinates), − REMOVE, ✎ MODIFY (a table of type changes). Each mode keeps its own
  // undo (Ctrl+Z) and redo (Ctrl+Y) history and saves only its own kind of change; the source listings are never altered.
  const MODE_KEYS = { add: ["points", "added"], remove: ["removed"], modify: ["modified", "upgraded"] };
  const MODE_SAVE = { add: "Save additions", remove: "Save removals", modify: "Save modifications" };
  const savedEdits = () => ({ ...EMPTY_EDITS(), points: [], modified: [], ...structuredClone(state.params["supply.edits"]) });
  const modeDirty = () => editMode && editMode.mode && MODE_KEYS[editMode.mode].some((k) => JSON.stringify(editMode.pending[k] || []) !== JSON.stringify(savedEdits()[k] || []));
  function enterEdit() {
    if (editMode) return;
    editMode = { kind: "infra", mode: null, pending: savedEdits(), past: [], future: [], addType: "site", msg: "", layers: { ...state.layers } };
    state.layers.chargers = true; syncMapControls(); state.selection = null;
    renderEditBar(); renderPhases(); renderDetail(); drawMap(); mapRoot.scrollIntoView({ block: "nearest", behavior: "smooth" });
  }
  function setEditMode(m) {
    if (!editMode || editMode.kind !== "infra" || editMode.mode === m) return;
    if (modeDirty() && !window.confirm(`Discard the unsaved changes in ${editMode.mode.toUpperCase()} mode?`)) return;
    const pending = savedEdits();
    if (m === "modify") { pending.modified = [...pending.modified.filter((x) => !pending.upgraded.includes(x.id)), ...pending.upgraded.map((id) => ({ id, type: "dc_plus" }))]; pending.upgraded = []; } // older upgrades appear as rows
    Object.assign(editMode, { mode: m, pending, past: [], future: [], msg: "" });
    renderEditBar(); drawMap(); setExpandedSmooth(true);
  }
  function commit(next, msg = "") { editMode.past.push(editMode.pending); editMode.future = []; editMode.pending = next; editMode.msg = msg; renderEditBar(); drawMap(); }
  function undoRedo(redo) {
    const from = redo ? editMode.future : editMode.past, to = redo ? editMode.past : editMode.future; if (!from.length) return;
    to.push(editMode.pending); editMode.pending = from.pop(); editMode.msg = redo ? "Redone." : "Undone."; renderEditBar(); drawMap();
  }
  document.addEventListener("keydown", (e) => {
    if (!editMode || editMode.kind !== "infra" || !editMode.mode || !(e.ctrlKey || e.metaKey) || /^(INPUT|SELECT|TEXTAREA)$/.test(e.target.tagName)) return;
    const k = e.key.toLowerCase(); if (k !== "z" && k !== "y") return;
    e.preventDefault(); undoRedo(k === "y" || (k === "z" && e.shiftKey));
  });
  function addPoint(lat, lon) {
    if (![lat, lon].every(Number.isFinite)) return void (editMode.msg = "Enter a latitude and a longitude in decimal degrees.", renderEditBar());
    if (locatePoint(M, lat, lon).unit < 0) return void (editMode.msg = `${lat.toFixed(5)}, ${lon.toFixed(5)} is outside Karnataka's district units: not added.`, renderEditBar());
    const e = editMode.pending, n = 1 + Math.max(0, ...[...e.points, ...savedEdits().points].map((p) => +p.id.slice(1) || 0));
    commit({ ...e, points: [...e.points, { id: `P${n}`, lat: +lat.toFixed(6), lon: +lon.toFixed(6), type: editMode.addType }] }, `Added at ${lat.toFixed(5)}, ${lon.toFixed(5)}.`);
  }
  function infraClick(h) {
    const e = editMode.pending, m = editMode.mode, site = h.kind === "site" ? h.site : h.kind === "removed" ? M.sites[h.i] : null;
    if (!m) { editMode.msg = "Choose + ADD, − REMOVE or ✎ MODIFY on the map first."; return renderEditBar(); }
    if (m === "add" && h.kind === "place") return addPoint(h.lat, h.lon);
    if (m === "remove" && h.kind === "point") return commit({ ...e, points: e.points.filter((p) => p.id !== h.point.id) }, "Pending addition removed.");
    if (m === "remove" && site && site.user === "added") { // a saved addition: take it out, or put it back
      if (site.candId) return commit({ ...e, added: e.added.includes(site.candId) ? e.added.filter((x) => x !== site.candId) : [...e.added, site.candId] });
      const back = savedEdits().points.find((p) => p.id === site.pointId), has = e.points.some((p) => p.id === site.pointId);
      return commit({ ...e, points: has ? e.points.filter((p) => p.id !== site.pointId) : [...e.points, back] }, has ? "Added site removed." : "Added site kept.");
    }
    if (m === "remove" && site) return commit({ ...e, removed: e.removed.includes(site.id) ? e.removed.filter((x) => x !== site.id) : [...e.removed, site.id] }, `${site.id} ${e.removed.includes(site.id) ? "kept" : "removed"}.`);
    if (m === "modify" && site) {
      if (site.user === "added") { editMode.msg = "A site added in this scenario cannot be modified: remove it and add it again with another type."; return renderEditBar(); }
      if (site.access === "restricted") { editMode.msg = `${site.id} is restricted or customer-only: it cannot be changed for public use.`; return renderEditBar(); }
      if (e.modified.some((x) => x.id === site.id)) { editMode.msg = `${site.id} is already in the table.`; return renderEditBar(); }
      return commit({ ...e, modified: [...e.modified, { id: site.id, type: "dc_plus" }] }, `${site.id} added to the table: choose what it becomes.`);
    }
    editMode.msg = m === "add" ? "" : "Click a listed charger."; renderEditBar();
  }
  function saveMode() {
    const m = editMode.mode, next = savedEdits(); for (const k of MODE_KEYS[m]) next[k] = structuredClone(editMode.pending[k]);
    const n = MODE_KEYS[m].reduce((t, k) => t + next[k].length, 0);
    setParams({ "supply.editsOn": true, "supply.edits": next }, { id: "supply.edits", label: `Infrastructure ${{ add: "additions", remove: "removals", modify: "modifications" }[m]} saved: ${n}` });
    Object.assign(editMode, { mode: null, pending: structuredClone(next), past: [], future: [], msg: `Saved. Choose + ADD, − REMOVE or ✎ MODIFY to continue, or Done.` }); renderEditBar(); drawMap();
    backToWorkspace();
  }
  function backToWorkspace() { setExpandedSmooth(false); requestAnimationFrame(() => center.scrollIntoView({ block: "start", behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth" })); }
  function leaveEdit(save) {
    const pending = editMode.pending, kind = editMode.kind, reasons = editMode.reasons; Object.assign(state.layers, editMode.layers); if (kind === "infra" && center.classList.contains("is-expanded")) backToWorkspace(); editMode = null; syncMapControls(); editBar.hidden = true; modeBox.hidden = true; state.selection = null;
    if (save && kind === "locks") { state.reasons = reasons; setParam("plan.locks", pending, { note: `Candidate sites modified: ${pending.locked.length} locked, ${pending.excluded.length} excluded` }); }
    else { renderPhases(); renderDetail(); drawMap(); }
  }
  function renderEditBar() {
    if (editMode.kind === "locks") return renderLockBar();
    const m = editMode.mode, e = editMode.pending, dirty = modeDirty();
    modeBox.hidden = false; modeBox.querySelectorAll("button").forEach((b) => { const on = b.dataset.editMode === m; b.setAttribute("aria-pressed", String(on)); b.classList.toggle("is-active", on); });
    if (editBar.parentNode !== mapRoot) mapRoot.append(editBar); editBar.classList.add("is-floating"); editBar.hidden = false; // floats above the mode buttons
    const hint = { add: "Click the map to add the type chosen below, or enter coordinates.", remove: "Click listed chargers (or sites added earlier) to remove them; click again to keep.", modify: "Click listed chargers to list them below, then choose what each becomes." }[m] || "Choose + ADD, − REMOVE or ✎ MODIFY on the map.";
    const site = (id) => M.sites[M.siteIndex.get(id)], unitName = (u) => (u >= 0 ? M.units[u].name : "outside units"), x = (on) => el("button", { type: "button", class: "sw-x", ...on }, "×");
    const typeSel = (value, onchange, opts, label) => el("select", { "aria-label": label, onchange }, opts.map(([k, l]) => el("option", { value: k, selected: k === value }, l)));
    let body = null;
    if (m === "add") {
      const lat = el("input", { type: "number", step: "any", placeholder: "Latitude", "aria-label": "Latitude (decimal degrees)", "data-coord": "lat" }), lon = el("input", { type: "number", step: "any", placeholder: "Longitude", "aria-label": "Longitude (decimal degrees)", "data-coord": "lon" });
      body = el("div", {}, el("div", { class: "sw-addrow" }, el("label", {}, "Type ", typeSel(editMode.addType, (ev) => { editMode.addType = ev.target.value; }, INFRA_TYPES, "Type of infrastructure to add")),
        lat, lon, el("button", { type: "button", class: "sw-btn sw-btn-small", "data-action": "add-coordinate", onclick: () => addPoint(parseFloat(lat.value), parseFloat(lon.value)) }, "Add at coordinates")),
        e.points.length || e.added.length ? el("ul", { class: "sw-editlist", "data-edit-list": "" }, editRows({ ...EMPTY_EDITS(), added: e.added, points: e.points }, M).map((r) => el("li", { "data-edit-kind": "added" }, el("span", { class: "sw-edit-tag is-added", text: "added" }), el("span", {}, `${r.label} · ${r.where}`),
          x({ "aria-label": `Delete this addition: ${r.label}`, "data-edit-delete": r.id, onclick: () => commit(e.points.some((p) => p.id === r.id) ? { ...e, points: e.points.filter((p) => p.id !== r.id) } : { ...e, added: e.added.filter((a) => a !== r.id) }) })))) : el("p", { class: "sw-empty", text: "No additions." }));
    } else if (m === "remove") {
      const gone = savedEdits().points.filter((p) => !e.points.some((q) => q.id === p.id));
      body = e.removed.length || gone.length ? el("ul", { class: "sw-editlist", "data-edit-list": "" }, [...e.removed.map((id) => el("li", { "data-edit-kind": "removed" }, el("span", { class: "sw-edit-tag is-removed", text: "removed" }), el("span", {}, `Listed site ${id} · ${site(id) ? unitName(site(id).unit) : ""}`),
          x({ "aria-label": `Keep listed site ${id}`, "data-edit-delete": id, onclick: () => commit({ ...e, removed: e.removed.filter((r) => r !== id) }) }))),
        ...gone.map((p) => el("li", { "data-edit-kind": "removed" }, el("span", { class: "sw-edit-tag is-removed", text: "removed" }), el("span", {}, `Added site ${p.id} · ${p.lat.toFixed(5)}, ${p.lon.toFixed(5)}`), x({ "aria-label": `Keep added site ${p.id}`, onclick: () => commit({ ...e, points: [...e.points, p] }) })))])
        : el("p", { class: "sw-empty", text: "No removals." });
    } else if (m === "modify") {
      body = e.modified.length ? el("table", { class: "sw-table sw-modtable", "data-modify-table": "" }, el("thead", {}, el("tr", {}, ["Selected site", "Current type", "Change to", ""].map((t) => el("th", { text: t })))),
        el("tbody", {}, e.modified.map((r, i) => { const st = site(r.id); return el("tr", { "data-modify-row": r.id }, el("td", {}, el("b", { text: r.id }), el("br"), el("small", { text: st ? `${unitName(st.unit)} · ${st.lat.toFixed(5)}, ${st.lon.toFixed(5)}` : "" })),
          el("td", { text: st ? currentType(st) : "" }), el("td", {}, typeSel(r.type, (ev) => commit({ ...e, modified: e.modified.map((y, k) => (k === i ? { ...y, type: ev.target.value } : y)) }), MODIFY_TYPES, `Change ${r.id} to`)),
          el("td", {}, x({ "aria-label": `Drop ${r.id} from the table`, "data-edit-delete": r.id, onclick: () => commit({ ...e, modified: e.modified.filter((y) => y.id !== r.id) }) }))); })))
        : el("p", { class: "sw-empty", text: "No sites selected." });
    }
    editBar.replaceChildren(el("div", { class: "sw-editbar-head" }, el("div", {}, el("b", { text: `Infrastructure Edit Mode${m ? ` · ${m.toUpperCase()}` : ""}` }), " ",
        el("span", { class: "sw-info" }, el("button", { type: "button", class: "sw-info-btn", "aria-label": "How to use this mode", "aria-describedby": "sw-edit-help" }, "i"), el("span", { class: "sw-info-tip", role: "tooltip", id: "sw-edit-help", text: `${hint}${m ? " Ctrl+Z undo · Ctrl+Y redo." : ""}` })),
        dirty ? el("span", { class: "sw-small", text: " · Not saved." }) : null),
      el("div", { class: "sw-actions" }, m ? [el("button", { type: "button", class: "sw-btn sw-btn-small", "data-action": "edit-undo", disabled: !editMode.past.length, onclick: () => undoRedo(false) }, "Undo"), el("button", { type: "button", class: "sw-btn sw-btn-small", "data-action": "edit-redo", disabled: !editMode.future.length, onclick: () => undoRedo(true) }, "Redo"),
        el("button", { type: "button", class: "sw-btn", "data-action": "edit-cancel", disabled: !dirty, onclick: () => { const mm = editMode.mode; editMode.mode = null; editMode.pending = savedEdits(); setEditMode(mm); } }, "Discard"),
        el("button", { type: "button", class: "sw-btn sw-btn-primary", "data-action": "edit-save", disabled: !dirty, onclick: saveMode }, MODE_SAVE[m])] : null,
        el("button", { type: "button", class: "sw-btn", "data-action": "edit-done", onclick: () => { if (modeDirty() && !window.confirm("Close Edit Mode and discard the unsaved changes?")) return; leaveEdit(); } }, "Done"))),
      el("p", { class: "sw-small", "aria-live": "polite", "data-edit-msg": "", text: editMode.msg }), el("div", { class: "sw-editbody" }, body));
  }
  function renderLockBar() {
    const l = editMode.pending, saved = state.params["plan.locks"], dirty = JSON.stringify(saved) !== JSON.stringify(l), rows = lockRows(l, M, dirty ? null : state.out);
    const cost = lockedCost(l, M, state.out), budget = state.params["plan.budget"], over = cost > budget + 1e-9;
    if (editBar.parentNode !== center) center.prepend(editBar); editBar.classList.remove("is-floating"); editBar.hidden = false;
    editBar.replaceChildren(el("div", { class: "sw-editbar-head" }, el("div", {}, el("b", { text: "Modify Candidate Sites" }), el("span", { class: "sw-small", text: ` · ${lockCount(l)} change${lockCount(l) === 1 ? "" : "s"}${dirty ? " (not saved)" : ""}. Click a candidate or planned site on the map to lock or exclude it. This scenario only; the candidate registry is never altered.` })),
      el("div", { class: "sw-actions" }, el("button", { type: "button", class: "sw-btn", "data-action": "edit-cancel", onclick: () => leaveEdit(false) }, "Cancel"), el("button", { type: "button", class: "sw-btn sw-btn-primary", "data-action": "edit-save", disabled: !dirty, onclick: () => leaveEdit(true) }, "Save changes"))),
      l.locked.length ? el("p", { class: over ? "sw-small po-warn" : "sw-small", "data-lock-cost": "" }, `Locked sites cost ₹${fmt(cost, 1)} lakh of public money, against a budget of ₹${fmt(budget, 0)} lakh.${over ? " More than the budget: the planner will fund locks in order until the money runs out and report the rest." : " They are funded first; the optimiser plans the rest of the budget."}`) : null,
      rows.length ? el("ul", { class: "sw-editlist", "data-edit-list": "" }, rows.map((r) => el("li", { "data-edit-kind": r.kind }, el("span", { class: `sw-edit-tag is-${r.kind === "locked" ? "added" : "removed"}`, text: r.kind }),
        el("button", { type: "button", class: "sw-linkish", onclick: () => { const c = M.items[M.itemIndex.get(r.id)]; if (c) { state.selection = c.upgrade ? { type: "site", id: c.id, lat: c.lat, lon: c.lon, site: M.sites[c.siteIdx] } : { type: "candidate", i: c.idx, id: c.id, lat: c.lat, lon: c.lon }; map.fitPoint(c.lat, c.lon); renderDetail(); drawMap(); } } }, `${r.label}${r.where ? ` · ${r.where}` : ""}`),
        el("span", { class: r.outcome && r.outcome !== "planned" && r.outcome !== "not yet run" ? "sw-small po-warn" : "sw-small", text: `${r.what}${editMode.reasons[r.id] ? `: ${editMode.reasons[r.id].reason}` : ""}${r.outcome ? ` · ${r.outcome === "planned" ? "planned" : r.outcome.replace(`${r.id} `, "")}` : ""}` }),
        el("button", { type: "button", class: "sw-x", "aria-label": `Delete this change: ${r.what}, ${r.label}`, "data-edit-delete": r.id, onclick: () => setLockPending(r.kind === "locked" ? "lock" : "exclude", r.id) }, "×")))) : el("p", { class: "sw-empty", text: "No changes yet." }));
  }
  function lockCard(s) {
    const c = s.type === "site" ? M.items[M.itemIndex.get(s.site.id)] : M.cands[s.i];
    if (!c) return el("p", { class: "sw-empty", text: "This listed site is not a planning option. Choose upgrades of listed sites in the plan options to lock or exclude it." });
    const reason = el("input", { type: "text", maxlength: 200, "aria-label": "Reason for this change", placeholder: "Reason (required to lock or exclude)", "data-reason": "" }), note = el("p", { class: "sw-small po-warn", "aria-live": "polite" });
    const why = state.out.planner.ineligible[c.idx], tax = taxonomy(M.cfg), t = typeOfKind(tax).get(c.kind);
    return el("div", { "data-edit-card": "" }, el("h4", { text: c.upgrade ? `Listed site ${c.id} (upgrade)` : c.name || c.kind.replace(/_/g, " ") }),
      el("p", { class: "sw-small", text: `${c.unit >= 0 ? M.units[c.unit].name : "outside units"} · ${c.upgrade ? "upgrade of a listed site" : `${t ? tax.types[t].label : c.kind}; public access ${c.accessStatus}`}${why ? ` · now: ${why}` : state.out.planner.chosenIds.has(c.id) ? " · now: planned" : ""}` }),
      reason, note,
      ...lockActions(c, editMode.pending).map((a) => el("div", { class: "sw-edit-act" }, el("button", { type: "button", class: `sw-btn sw-btn-small${a.on ? " is-active" : ""}`, "data-edit-action": a.id, "aria-pressed": String(!!a.on),
        onclick: () => { const r = reason.value.trim(); if (!a.on && !r) { reason.setAttribute("aria-invalid", "true"); note.textContent = "Enter a reason first: it goes into the plan's record."; reason.focus(); return; } setLockPending(a.id, c.id, r); } }, a.label), el("p", { class: "sw-small", text: a.why }))));
  }
  function handleSelect(h) {
    if (editMode && editMode.kind === "infra") return infraClick(h);
    if (h.kind === "unit" && h.ui >= 0) return selectUnit(h.ui, false);
    if (h.kind === "planned" && h.s.intervention === "upgrade") { const t = state.out.supply.all.find((x) => x.id === h.s.id); state.selection = { type: "site", id: t.id, lat: t.lat, lon: t.lon, site: t }; }
    else if (h.kind === "planned") { const c = M.cands[h.s.i]; state.selection = { type: "planned", i: h.s.i, id: c.id, lat: c.lat, lon: c.lon }; }
    else if (h.kind === "dropped" && !M.candIndex.has(h.s.id)) { const t = M.sites.find((x) => x.id === h.s.id); state.selection = { type: "site", id: t.id, lat: t.lat, lon: t.lon, site: t }; }
    else if (h.kind === "candidate" || h.kind === "dropped") { const i = h.kind === "candidate" ? h.i : M.candIndex.get(h.s.id), c = M.cands[i]; state.selection = { type: "candidate", i, id: c.id, lat: c.lat, lon: c.lon }; }
    else if (h.kind === "site" || h.kind === "removed") { const s = h.kind === "site" ? h.site : M.sites[h.i]; state.selection = { type: "site", id: s.id, lat: s.lat, lon: s.lon, site: s }; }
    else return;
    renderDetail(); drawMap();
  }
  function selectUnit(ui, zoom) {
    state.selection = { type: "unit", ui }; state.focus = ui; focusSel.value = String(ui);
    if (zoom) map.fitUnit(ui);
    renderDetail(); drawMap();
  }
  function act(label, fn) { return el("button", { type: "button", class: "sw-btn sw-btn-small", onclick: fn, "data-action": label.toLowerCase().replace(/\W+/g, "-") }, label); }
  function renderDetail() {
    const s = state.selection, out = state.out, cmp = state.cmpOut || baselineOut;
    if (editMode && editMode.kind === "locks" && s && s.type !== "unit") { detail.replaceChildren(lockCard(s)); return; }
    if (!s) { detail.replaceChildren(el("p", { class: "sw-empty", text: "Click a district unit, planned site, candidate or listed charger on the map, or a table row." })); return; }
    if (s.type === "unit") {
      const r = out.shortage.rows[s.ui], c = cmp.shortage.rows[s.ui], pu = out.planner.perUnit[s.ui], u = M.units[s.ui];
      const why = (f) => { const st = r.state[f]; if (!st.pressure) return st.reason;
        return `D/C ${fmt(r.ratio[f], 2)} ${st.pressure === "high" ? ">" : "≤"} pressure cut ${fmt(st.cut, 2)} (quantile ${state.params["states.pressureQ"]}); trend ${fmt(st.trendRatio, 2)} ${st.trend === "rising" ? ">" : "≤"} ${state.params["states.risingRatio"]}; capacity ${st.capacity} (D/C vs ${state.params["states.capRatio"]}).${st.borderline && st.borderline.length ? ` Borderline (${st.borderline.join(", ")}): a small threshold change flips this state.` : ""}`; };
      const constrained = state.params["grid.constrained"].includes(u.key);
      detail.replaceChildren(
        el("h4", { text: r.name }), el("p", { class: "sw-small", text: `RTOs ${u.rtos.join(", ")} · ${u.crosswalk_basis.replace("_", " ")} crosswalk · registering-office demand (estimate)` }),
        dl([["Car state", `${r.state.car.state} → ${r.state.car.action}`], ["Why", why("car")], ["Light-EV state", r.state.lev.state],
          ["Capacity gap (car)", r.capGap.car], ["Demand car / LEV", `${fmt(r.demand.car, 0)} / ${fmt(r.demand.lev, 0)} kWh/d`],
          ["Capacity car L / C / H", `${fmt(r.caps.low.car, 0)} / ${fmt(r.caps.central.car, 0)} / ${fmt(r.caps.high.car, 0)} kWh/d`],
          ...(r.measures ? [["Capacity band car / LEV", `${r.measures.car.band} / ${r.measures.lev.band}`],
            ["Car nameplate / operational / practical", `${fmt(r.measures.car.nameplate, 0)} / ${fmt(r.measures.car.operational, 0)} / ${fmt(r.measures.car.practical, 0)} kWh/d`],
            ["Demand ÷ 24-h nameplate, car / LEV", `${fmt(100 * (r.measures.car.uNameplate ?? NaN), 1)}% / ${fmt(100 * (r.measures.lev.uNameplate ?? NaN), 1)}% (BESCOM metered FY24: 2.0%)`]] : []),
          [`Extra car chargers (${assessedAt()})`, fmt(r.addl.car)], ["Car shortage (L / C / H)", `${r.shortage.car.byScenario.low} / ${r.shortage.car.byScenario.central} / ${r.shortage.car.byScenario.high}`],
          ["Decide by", `${r.shortage.car.decision ?? "no date"} (lead ${state.params["delivery.lead"] + (state.params["delivery.gridDelay"] || 0)} months)`],
          ["Corridor gap / urban gaps", `${fmt(out.corridorGap.unitKm[s.ui], 0)} km / ${out.urbanGap.unitGap[s.ui]} cells`],
          ["Settlement weight beyond access", `${fmt(100 * (out.access.unitShare[s.ui] || 0), 1)}%`],
          ["Planned sites / public spend", `${pu.sites} / ₹${fmt(pu.cost, 1)} lakh`],
          ["Comparison", `${c.state.car.state}; ${cmp.planner.perUnit[s.ui].sites} sites; shortage ${c.shortage.car.byScenario.central}`]]),
        el("div", { class: "sw-actions" }, act(constrained ? "Clear grid constraint" : "Mark grid-constrained (ESCOM)", () => setParam("grid.constrained", constrained ? state.params["grid.constrained"].filter((x) => x !== u.key) : [...state.params["grid.constrained"], u.key], { note: r.name })),
          act("Zoom to unit", () => map.fitUnit(s.ui))));
      return;
    }
    if (s.type === "planned" || s.type === "candidate") {
      const site = out.planner.sites.find((x) => x.id === s.id), c = M.cands[s.i], locks = state.params["plan.locks"], why = out.planner.ineligible[s.i];
      const isLocked = locks.locked.includes(c.id), isExcl = locks.excluded.includes(c.id), added = state.params["supply.editsOn"] && state.params["supply.edits"].added.includes(c.id);
      const rows = [["Premise", `${c.name || "unnamed"} · ${c.kind.replace("_", " ")} (OSM ${c.osm})`], ["Unit", c.unit >= 0 ? M.units[c.unit].name : "outside units"],
        ["PM E-DRIVE category", `${out.planner.categories[s.i]} (modelled: ${c.basis})`],
        ["Public access", `${{ eligible: "Usable", unconfirmed: "Not confirmed", excluded: "Ruled out" }[c.accessStatus]}${c.accessReason ? `: ${c.accessReason}` : ""}${state.params["plan.accessOverrides"][c.id] ? ". Overridden by an officer record" : ""}`]];
      // Portion 8 (P64): premise type, ownership and hosting are separate from coverage, so an officer sees why a site ranks and whether it can be built
      const tax = taxonomy(M.cfg), ptype = typeOfKind(tax).get(c.kind), host = hostingOf(c, state.params), commercial = ptype && tax.types[ptype].group === "commercial";
      rows.push(["Premise type", ptype ? tax.types[ptype].label : c.kind.replace(/_/g, " ")], ["Ownership", ownershipOf(c, out.planner.categories[s.i], tax)],
        ["Hosting status", `${(tax.hosting_statuses || {})[host] || host.replace(/_/g, " ")}${host === "agreement_confirmed" ? "" : ". Not deployable until a host agreement and site access are recorded"}`]);
      if (commercial) rows.push(["Footprint (mapped outline)", c.footprint ? `${fmt(c.footprint, 0)} m² (OSM; not parking space)` : "not mapped"],
        ["Commercial activity", c.nres20 !== null ? `${fmt(c.nres20, 0)} m² non-residential built-up within 500 m (GHSL 2020; proxy, not footfall)` : `${(M.cells.find((x) => `${x.cx},${x.cy}` === c.cell) || {}).amen ?? "—"} mapped amenities in its 1 km cell (OSM; proxy, not footfall)`],
        ["Footfall", "No observed footfall held"], ["Parking capacity", "Not held"],
        ...(c.samePremise ? [["Possible same premise", `Within 100 m of candidate ${c.samePremise}: verify it is not the same site`]] : []));
      if (site) rows.push(["Status", `Selected #${site.rank} (${site.role})`], ["Chargers planned", `${chargersOf(site)}. Rated power; cars draw at most 25–50 kW`], ["Why", map.reasonText(site)], ["Marginal gain", fmt(site.gain, 5)],
        ["Cost split (₹ lakh)", `total ${fmt(site.cost.total, 2)} · subsidy ${fmt(site.cost.subsidy, 2)} · other ${fmt(site.cost.other, 2)} · public ${fmt(site.cost.public, 2)} · operator ${fmt(site.cost.operator, 2)}`],
        ["Grid", `${site.gridRisk} risk · ${site.subKm === null ? `no ${site.gridLabel} within 100 km` : `${fmt(site.subKm, 1)} km to ${site.gridLabel}`}; capacity unknown`]);
      else rows.push(["Status", why ? `Not eligible: ${why}` : "Eligible, not selected: its coverage per rupee was below the last selected site, or the budget ran out"],
        ["Nearest listed car site", c.nearCarKm === null ? "none" : `${fmt(c.nearCarKm, 1)} km`]);
      // S68 K-GIS context (screens and estimates, never capacity), for selected sites and candidates alike
      if (c.escom !== null || c.gridKm.kptcl_existing !== null) rows.push(...siteContextRows(c));
      detail.replaceChildren(el("h4", { text: site ? `Planned site #${site.rank}` : "Candidate premise" }), dl(rows),
        el("div", { class: "sw-actions" },
          act(isLocked ? "Locked: modify" : isExcl ? "Excluded: modify" : "Lock or exclude on the map", () => { const sel = state.selection; enterLockEdit(); state.selection = sel; renderDetail(); drawMap(); }),
          act(added ? "Commissioned in this scenario: edit" : "Edit infrastructure here", () => { const sel = state.selection; enterEdit(); state.selection = sel; renderDetail(); drawMap(); }),
          act("Zoom here", () => map.fitPoint(c.lat, c.lon))),
        c.accessStatus !== "eligible" ? accessForm(c) : null,
        el("p", { class: "sw-small", text: "Model-selected candidate: land, grid connection, ownership, category and access are not verified." }));
      return;
    }
    if (s.type === "site") {
      const e = state.params["supply.editsOn"] ? state.params["supply.edits"] : EMPTY_EDITS(), st = s.site, removed = e.removed.includes(st.id), upgraded = e.upgraded.includes(st.id);
      const plan = state.out.planner.sites.find((x) => x.id === st.id), it = M.items[M.itemIndex.get(st.id)], locks = state.params["plan.locks"], isExcl = locks.excluded.includes(st.id);
      detail.replaceChildren(el("h4", { text: plan ? `Planned upgrade #${plan.rank}: listed site ${st.id}` : `Listed site ${st.id}` }),
        plan ? dl([["What is planned", "One more car DC gun (model-selected, not approved)"], ["Why", map.reasonText(plan)], ["Cost (₹ lakh)", `total ${fmt(plan.cost.total, 2)} · public ${fmt(plan.cost.public, 2)} · operator ${fmt(plan.cost.operator, 2)} · includes ${fmt(100 * state.params["cost.upgradeGrid"])}% of a new connection's grid work (assumption)`],
          ["Grid", plan.subKm === null ? "distance not held" : `${fmt(plan.subKm, 1)} km to ${plan.gridLabel}; capacity unknown`], ["Still to check", "working today · spare sanctioned load · space · owner consent · MHI sanction"]]) : null,
        dl([["Grade / sources", `${st.grade} · ${["BEE", "OCM", "OSM"].filter((_, k) => st.sources & (1 << k)).join(" + ") || "officer-added"}`], ["Access", st.access.replace("_", " ")],
          ["Chargers", Object.entries(st.ch).filter(([, v]) => v !== 0).map(([k, v]) => `${k.replace("_", " ")} ${v === null ? "(no count)" : v}`).join(" · ")],
          ["Rated kW (BEE rating inside its standard, else class kW)", Object.entries(st.rkw || {}).filter(([, v]) => v !== null && v !== undefined).map(([k, v]) => `${k.replace("_", " ")} ${fmt(v, 1)}`).join(" · ") || "— (class kW; no BEE rows)"],
          ["Evidence confidence", fmt(st.conf, 2)], ["Unit", st.unit >= 0 ? M.units[st.unit].name : "—"],
          ["Lifecycle (strongest evidence)", st.life ? `${st.life}; no installation, commissioning or uptime record exists for any listed site` : "Listed, not confirmed operational"]]),
        st.user === "added" ? null : el("div", { class: "sw-actions" },
          it && state.params["plan.interventions"] !== "new" ? (isExcl ? act : withReason)(isExcl ? "Allow upgrade again" : "Do not upgrade", (reason) => setLock(st.id, isExcl ? null : "Ruled out", reason, { ...locks, excluded: isExcl ? locks.excluded.filter((x) => x !== st.id) : [...locks.excluded, st.id], locked: locks.locked.filter((x) => x !== st.id) }, st.id)) : null,
          act(removed || upgraded ? "Changed in this scenario: edit" : "Edit infrastructure here", () => { const sel = state.selection; enterEdit(); state.selection = sel; renderDetail(); drawMap(); })));
    }
  }
  // Committing a site or ruling it out needs a reason; it goes into the file note and the plan's record
  function withReason(label, fn) {
    const wrap = el("span", { class: "sw-reason" }), open = act(label, () => { const i = el("input", { type: "text", maxlength: 200, "aria-label": `Reason to ${label.toLowerCase()}`, placeholder: "Reason (required)", "data-reason": "" }), go = () => { const r = i.value.trim(); if (!r) { i.setAttribute("aria-invalid", "true"); i.focus(); return; } fn(r); }, ok = act(`Confirm: ${label}`, go); i.addEventListener("keydown", (e) => { if (e.key === "Enter") go(); }); wrap.replaceChildren(i, ok); i.focus(); });
    wrap.append(open); return wrap;
  }
  function setLock(id, action, reason, locks, note) { const r = { ...state.reasons }; if (action) r[id] = { action, reason, at: new Date().toISOString() }; else delete r[id]; state.reasons = r; setParam("plan.locks", locks, { note: reason ? `${note}: ${reason}` : note }); }
  // An officer can open a left-out premise to the planner only by recording both access and permission
  function accessForm(c) {
    const cur = state.params["plan.accessOverrides"], have = cur[c.id];
    if (have) return el("div", { class: "sw-actions" }, act("Withdraw access record", () => { const nv = { ...cur }; delete nv[c.id]; setParam("plan.accessOverrides", nv, { note: c.name || c.id }); }));
    const access = el("input", { type: "text", maxlength: 200, "data-override": "access" }), permission = el("input", { type: "text", maxlength: 200, "data-override": "permission" }), note = el("p", { class: "sw-small po-warn", "aria-live": "polite" });
    return el("details", { class: "sw-override" }, el("summary", { text: "Public access has been confirmed" }), el("label", {}, "How the public gets in, and how you know", access), el("label", {}, "Who gave permission (letter or order number)", permission), note,
      act("Record and allow", () => { const o = { access: access.value.trim(), permission: permission.value.trim() }; if (!validOverride(o)) { note.textContent = "Fill in both fields. A premise opens only with an access record and a permission record."; return; } setParam("plan.accessOverrides", { ...cur, [c.id]: { ...o, date: new Date().toISOString().slice(0, 10) } }, { note: c.name || c.id }); }));
  }
  function dl(rows) { return el("dl", { class: "sw-dl" }, rows.flatMap(([k, v]) => [el("dt", { text: k }), el("dd", { text: v })])); }

  // ---------------- workspace navigation (above the map): seven sibling views. Portfolio and Geographic distribution hold the
  // former Portfolio sites, Upgrade or build, District units, District budget and Highways views (unchanged, same data-tab keys);
  // Compare plans, Saved plans and Intelligence lookup open their existing views.
  const GROUPS_NAV = [["portfolio", "Portfolio", [["sites", "Planned sites"], ["interventions", "Upgrade or build"]]],
    ["geography", "Geographic distribution", [["units", "District units"], ["budget", "District budget"], ["highways", "Highways"], ["escom", "ESCOM and town"]]],
    ["finance", "Financial plan"], ["compare", "Compare plans", null, compareBtn], ["plans", "Saved plans", null, plansBtn], ["decision", "Decision file"], ["lookup", "Intelligence lookup", null, lookupBtn]];
  const NAV_ICON = { portfolio: "site", geography: "map", finance: "rupee", decision: "decision" }, BOTTOM_NAV = ["plans", "decision"];
  const groupOf = (tab) => GROUPS_NAV.find(([, , subs]) => subs && subs.some(([k]) => k === tab)) || GROUPS_NAV.find(([k]) => k === tab);
  const TABS = GROUPS_NAV.flatMap(([k, l, subs, btn]) => (btn ? [] : subs ? subs : [[k, l]]));
  // the officer-question library (simple-view.js OFFICER_QUESTIONS) opens existing views only; returns where it went, for the assistant's reply
  function goTo(t) {
    const near = (n) => n && n.scrollIntoView({ block: "nearest", behavior: "smooth" });
    if (t.view && VIEWS[t.view]) { setView(t.view); near(mapRoot); return `the map view "${VIEWS[t.view][0]}"${VIEWS[t.view][1].tab ? ` and ${TABS.find(([k]) => k === VIEWS[t.view][1].tab)[1]}` : ""}`; }
    if (t.tab) { if (t.fp) state.fpOpen = [...new Set([...state.fpOpen, t.fp])]; if (t.df) state.dfOpen = t.df; goTab(t.tab);
      const sec = t.fp ? FP_SECTIONS.find(([k]) => k === t.fp) : null, g = groupOf(t.tab); return `${g[1]}${g[0] !== t.tab ? ` → ${TABS.find(([k]) => k === t.tab)[1]}` : ""}${sec ? ` → ${sec[1]}` : ""}${t.df ? " (its section is open)" : ""}`; }
    if (t.phase) { state.mode = "analyst"; goPhase(t.phase); near(left); return `Phase ${t.phase}: ${PHASES[t.phase - 1].title}`; }
    if (t.glance) { near(tilesHost); return "Numbers at a glance"; }
    if (t.lookup) { compareMode.close(); lookup.show(); return "Intelligence lookup"; }
    if (t.advanced) { advanced.open = true; near(advanced); return "Advanced validation & reliability (below the tables)"; }
    if (t.evidence) { const n = document.querySelector(t.evidence); if (!n) return null; if ("open" in n) n.open = true; location.hash = t.evidence; return "the Evidence & data page → Which charger count to quote (the assistant stays in the workspace)"; } // pages are switched by hash (page-views.js)
    return null;
  }
  function goTab(k) { state.tab = k; renderTabs(); tabBody.scrollIntoView({ block: "nearest", behavior: "smooth" }); }
  function renderTabs() {
    if (!TABS.some(([k]) => k === state.tab)) state.tab = "sites";
    const g = groupOf(state.tab);
    const navBtn = ([k, l, subs, btn]) => btn || el("button", { type: "button", class: `sw-btn${g[0] === k ? " is-active" : ""}`, "aria-current": g[0] === k ? "true" : null, "data-sw-nav": k,
      onclick: () => goTab(subs ? (subs.some(([s]) => s === (state.lastSub || {})[k]) ? state.lastSub[k] : subs[0][0]) : k) }, icon(NAV_ICON[k], 20), l);
    // Saved plans and Decision file sit below the workspace (bottomNav), the other five above the map
    tabs.replaceChildren(...GROUPS_NAV.filter(([k]) => !BOTTOM_NAV.includes(k)).map(navBtn));
    bottomNav.replaceChildren(...GROUPS_NAV.filter(([k]) => BOTTOM_NAV.includes(k)).map(navBtn));
    const subs = g[2]; if (subs) state.lastSub = { ...(state.lastSub || {}), [g[0]]: state.tab };
    const subBar = subs ? el("div", { class: "sw-tabs sw-subtabs", role: "tablist", "aria-label": g[1] }, subs.map(([k, l]) => el("button", { type: "button", role: "tab", "aria-selected": String(state.tab === k), class: state.tab === k ? "is-active" : "", "data-tab": k, onclick: () => { state.tab = k; renderTabs(); } }, l))) : null;
    const view = { sites: tabSites, interventions: tabInterventions, units: tabUnits, budget: tabBudget, highways: tabHighways, escom: tabEscom, finance: tabFinance, decision: () => decisionFile.render() }[state.tab];
    tabBody.replaceChildren(...[el("h3", { class: "sw-view-title", text: g[1] }), g[0] === "portfolio" ? portfolioOverview() : null, subBar, view()].filter(Boolean));
  }
  // Portfolio: what the active plan includes (engine planner output only)
  function portfolioOverview() {
    const out = state.out, pl = out.planner, F = financeSummary(out, M), roles = {}, cats = {};
    for (const s of pl.sites) { roles[s.role] = (roles[s.role] || 0) + 1; if (s.intervention !== "upgrade") cats[s.category] = (cats[s.category] || 0) + 1; }
    const onHw = pl.sites.filter((s) => s.covers.corridorKm > 0).length, cp = out.corridorPlan;
    return el("div", { class: "sw-portfolio-overview", "data-portfolio-overview": "" },
      el("div", { class: "gl-kpis" }, [["Sites in the plan", fmt(pl.sites.length), `${fmt(F.all.newSites)} new · ${fmt(F.all.upgrades)} upgrades of listed sites`],
        ["Charging points", fmt(F.all.chargers), `${fmt(F.all.kw)} kW rated in all`], ["New site configuration", `${fmt(out.costs.connected)} kW`, out.costs.evse.map((t) => `${t.count} × ${t.type}`).join(" + ")],
        ["Upgrade configuration", `+${state.params["tech.carKw"]} kW`, `1 × CCS-II ${state.params["tech.carKw"]} kW car charger added to a listed site`],
        ["Highway portfolio", `${fmt(onHw)} sites`, `${fmt(pl.measures.corridorKmClosed, 0)} km of highway gap closed${cp ? ` · planning ${cp.name}` : ""}`]].map(([t, v, sub]) => el("div", { class: "gl-kpi" }, el("span", { class: "gl-kpi-t", text: t }), el("span", { class: "gl-kpi-v", text: v }), el("p", { class: "gl-kpi-s", text: sub })))),
      el("p", { class: "sw-small", text: `Roles: ${Object.entries(roles).map(([k, v]) => `${fmt(v)} ${k === "redundancy" ? "back-up" : k}`).join(", ") || "none"}. New sites by PM E-DRIVE category: ${Object.entries(cats).sort().map(([k, v]) => `${k} ${fmt(v)}`).join(", ") || "none"}. Model-selected candidates, not approved sites. ` },
        el("button", { type: "button", class: "sw-btn sw-btn-small", "data-action": "open-highways", onclick: () => goTab("highways") }, "Highway plan"), " ",
        el("button", { type: "button", class: "sw-btn sw-btn-small", "data-action": "portfolio-map", onclick: () => { state.layers.portfolio = true; syncMapControls(); persist(); drawMap(); mapRoot.scrollIntoView({ block: "nearest", behavior: "smooth" }); } }, "Show the portfolio on the map")));
  }
  // Geographic distribution: planned sites and spend by ESCOM area and by town (S68 ULB outline of each site)
  function tabEscom() {
    const pl = state.out.planner, F = financeSummary(state.out, M), group = (key) => { const m = new Map(); for (const { s, x } of F.sites) { const k = key(s), r = m.get(k) || { sites: 0, upgrades: 0, total: 0, public: 0 }; r.sites++; r.upgrades += x.upgrades; r.total += x.total; r.public += x.public; m.set(k, r); } return [...m].sort((a, b) => b[1].sites - a[1].sites); };
    const rows = (list) => list.map(([k, r]) => [k, fmt(r.sites), fmt(r.upgrades), fmt(r.total, 1), fmt(r.public, 1), `${fmt((100 * r.sites) / Math.max(1, pl.sites.length), 1)}%`]);
    const heads = (h) => [h, "Sites", "Upgrades", "Infrastructure cost ₹ lakh", "Public ₹ lakh", "Share of sites"];
    const towns = group((s) => (s.context && s.context.ulb) || "Outside any town outline");
    return el("div", { "data-escom-town": "" }, el("h4", { text: "By ESCOM area" }), table(heads("ESCOM"), rows(group((s) => (s.context && s.context.escom) || "not recorded"))),
      el("p", { class: "sw-small", text: "ESCOM of the candidate's location (K-GIS). CESC Mysore's area is not held, so its sites show as not recorded." }),
      el("h4", { text: "By town (urban local body)" }), table(heads("Town"), rows(towns.slice(0, 40))),
      towns.length > 40 ? el("p", { class: "sw-small", text: `40 of ${fmt(towns.length)} towns shown, most sites first.` }) : null,
      el("p", { class: "sw-small", text: "Town = the S68 K-GIS urban local body outline containing the site (not a gazette notification). Demand stays at district units." }));
  }
  // Financial plan: src/modules/financial-plan.js (sums of engine outputs; controls are the workspace's own)
  // same loader and convention as Phase 4 (undefined = loading, null = unavailable); loadEconModel caches its promise
  function needEcon() { if (econModel === undefined) loadEconModel().then((m) => { if (econModel !== undefined) return; econModel = m; if (state.tab === "finance") renderTabs(); if (state.phase === 4) renderPhases(); }); return econModel; }
  function tabFinance() {
    const em = needEcon();
    return financialPlanView({ el, fmt, table, M, out: state.out, cmp: state.cmpOut || baselineOut, cmpParams: compareParams(), cmpLabel: compareLabel(), params: state.params, PD, control, showVal,
      econ: em ? { model: em, e: state.econ, inp: resolveInputs(em, state.econ, state.out, M.cfg) } : em,
      reruns: reruns.stamp === state.outStamp ? reruns.list : [], open: state.fpOpen,
      setOpen: (k, on) => { state.fpOpen = on ? [...new Set([...state.fpOpen, k])] : state.fpOpen.filter((x) => x !== k); },
      onMap: (metric) => { state.metric = metric; state.layers.portfolio = true; syncMapControls(); persist(); drawMap(); mapRoot.scrollIntoView({ block: "nearest", behavior: "smooth" }); },
      onPhase: (n) => { state.mode = "analyst"; goPhase(n); left.scrollIntoView({ block: "nearest", behavior: "smooth" }); },
      onTab: (k) => goTab(k), onSite: showSite, onUnit: (i) => selectUnit(i, true), onDecision: () => goTab("decision") });
  }
  const table = (heads, rows, onRow, opts = {}) => el("div", { class: "sw-table-wrap" }, el("table", { class: "sw-table" }, el("thead", {}, el("tr", {}, heads.map((h) => el("th", { scope: "col", text: h })))),
    el("tbody", {}, rows.map((r, i) => el("tr", { tabindex: onRow ? 0 : null, class: opts.selected && opts.selected(i) ? "is-selected" : null, onclick: onRow ? () => onRow(i) : null, onkeydown: onRow ? (e) => { if (e.key === "Enter") onRow(i); } : null }, r.map((c) => el("td", {}, c)))))));
  const field = (label, input) => el("label", { class: "sw-filter" }, label, input);
  let staticData; // migrated static evidence (gap register, interventions, stability); undefined = not requested
  function needStatic() { if (staticData === undefined) { staticData = null; loadStatic().then((d) => { staticData = d; renderTabs(); fillStaticHost(); }); } return staticData; }
  function fillStaticHost() { const h = advBody.querySelector("[data-static-host]"); if (h && staticData) h.replaceChildren(staticEvidence(staticData, bundle.provenance.config_sha256)); }

  const showSite = (s) => { handleSelect({ kind: "planned", s }); map.fitPoint(s.lat, s.lon); mapRoot.scrollIntoView({ block: "nearest", behavior: "smooth" }); };
  // D7: runs only when asked; dropped when the scenario changes meanwhile
  let d7 = { stamp: null, result: null, running: null };
  function tabInterventions() {
    const stamp = state.outStamp, fresh = d7.stamp === stamp;
    return el("div", {}, interventionView({ el, table, fmt, M, out: state.out, params: state.params, result: fresh ? d7.result : null, running: fresh ? d7.running : null, onUse: (k) => setParam("plan.interventions", k), onSite: (s) => { const t = state.out.supply.all.find((x) => x.id === s.id); if (t) { handleSelect({ kind: "site", site: t }); map.fitPoint(t.lat, t.lon); mapRoot.scrollIntoView({ block: "nearest", behavior: "smooth" }); } },
      onRun: async () => {
        const params = state.params; d7 = { stamp, result: null, running: "0%" }; renderTabs();
        const res = await compareInterventions(engine, params, (i, n) => { if (state.params !== params) return false; d7.running = `${Math.round((100 * i) / n)}%`; const b = tabBody.querySelector("[data-action=compare-interventions]"); if (b) b.textContent = `Comparing… ${d7.running}`; return true; });
        engine.run(state.params); if (!res || state.params !== params) return;
        d7 = { stamp, result: res, running: null }; if (state.tab === "interventions") renderTabs();
      } }));
  }
  function siteRationale(s) { return `${s.role === "planner" ? "" : `${s.role}: `}${map.reasonText(s)}`; }
  function siteLandGrid(s) {
    const c = s.context || {}, g = s.subKm === null ? `no ${s.gridLabel} within 100 km` : `${fmt(s.subKm, 1)} km to ${s.gridLabel}`;
    return `grid ${s.gridRisk} risk (${g}; capacity unknown)${c.land ? ` · land: ${c.land}` : ""}`;
  }
  function filteredSites() {
    const q = state.siteQ, sites = state.out.planner.sites, txt = q.q.trim().toLowerCase();
    const list = sites.filter((s) => (!q.role || s.role === q.role) && (!q.cat || s.category === q.cat) && (!q.risk || s.gridRisk === q.risk) && (q.unit === "" || String(s.unit) === q.unit)
      && (!txt || [s.name, s.id, s.kind, s.unit >= 0 ? M.units[s.unit].name : ""].join(" ").toLowerCase().includes(txt)));
    const by = { rank: (a, b) => a.rank - b.rank, planner: (a, b) => (a.role === "redundancy") - (b.role === "redundancy") || a.rank - b.rank, cost: (a, b) => b.cost.public - a.cost.public || a.rank - b.rank, settlements: (a, b) => b.covers.settlements - a.covers.settlements || a.rank - b.rank,
      corridor: (a, b) => b.covers.corridorKm - a.covers.corridorKm || a.rank - b.rank, unit: (a, b) => (a.unit >= 0 ? M.units[a.unit].name : "~").localeCompare(b.unit >= 0 ? M.units[b.unit].name : "~") || a.rank - b.rank }[q.sort] || ((a, b) => a.rank - b.rank);
    return list.slice().sort(by);
  }
  let searchTimer = null;
  function tabSites() {
    const sites = state.out.planner.sites, q = state.siteQ, list = filteredSites(), show = state.tableAll ? list : list.slice(0, 40), st = needStatic();
    const setQ = (k) => (e) => { state.siteQ = { ...state.siteQ, [k]: e.target.value }; renderTabs(); };
    const opt = (vals, cur, all) => [el("option", { value: "" }, all), ...vals.map(([v, l]) => el("option", { value: v, selected: v === cur }, l))];
    const search = el("input", { type: "search", value: q.q, placeholder: "Name, ID, premise or unit", "aria-label": "Search planned sites", "data-site-search": "",
      oninput: (e) => { state.siteQ.q = e.target.value; clearTimeout(searchTimer); searchTimer = setTimeout(() => { renderTabs(); const i = tabBody.querySelector("[data-site-search]"); if (i) { i.focus(); i.setSelectionRange(i.value.length, i.value.length); } }, 200); } });
    const bar = el("div", { class: "sw-filterbar", role: "search" },
      field("Search", search),
      field("Role", el("select", { onchange: setQ("role"), "data-filter": "role" }, opt([["planner", "planner"], ["redundancy", "back-up (redundancy)"], ["locked", "locked"], ["equity floor", "district floor"]], q.role, "All roles"))),
      field("Category", el("select", { onchange: setQ("cat"), "data-filter": "cat" }, opt([["A", "A"], ["B", "B"], ["C", "C"]], q.cat, "All"))),
      field("Grid risk", el("select", { onchange: setQ("risk"), "data-filter": "risk" }, opt([["low", "low"], ["medium", "medium"], ["high", "high"]], q.risk, "All"))),
      field("District unit", el("select", { onchange: setQ("unit"), "data-filter": "unit" }, opt(M.units.map((u, i) => [String(i), u.name]), q.unit, "All units"))),
      field("Sort by", el("select", { onchange: setQ("sort"), "data-filter": "sort" }, [["rank", "Selection order"], ["planner", "Planner order (back-ups last)"], ["cost", "Public cost (high first)"], ["settlements", "Settlements reached"], ["corridor", "Corridor km closed"], ["unit", "District unit"]].map(([v, l]) => el("option", { value: v, selected: v === q.sort }, l)))),
      el("button", { type: "button", class: "sw-btn sw-btn-small", "data-action": "export-csv", onclick: exportSitesCSV }, "Export CSV"));
    const stab = (s) => { if (!st) return "loading"; const x = st.stability.get(s.id); return x ? `${fmt(100 * x.freq, 0)}% (${x.cls})` : "not in default portfolio"; };
    return el("div", {}, el("p", { class: "sw-small", "data-site-count": "", text: `${fmt(list.length)} of ${fmt(sites.length)} sites shown · ${fmt(state.out.planner.eligibleCount)} of ${fmt(state.out.planner.poolSize)} candidates${state.out.planner.interventions === "new" ? "" : " and listed sites"} eligible under the current rules. Ranked in selection order (lazy greedy on coverage per rupee; ≥ ½(1 − 1/e) of the budgeted optimum). Model-selected candidates, not approved sites.` }),
      bar,
      table(["#", "Premise", "Unit", "Role", "Cat", "Chargers", "Public ₹ lakh", "Operator ₹ lakh", "Why selected", "Land / grid context", "ESCOM", "KPTCL substation", "Stability (default config, static)"],
        show.map((s) => [s.rank, s.name || `${s.kind.replace("_", " ")} (unnamed)`, s.unit >= 0 ? M.units[s.unit].name : "—", s.intervention === "upgrade" ? "upgrade" : s.role, s.category, chargersOf(s), fmt(s.cost.public, 2), fmt(s.cost.operator, 2), siteRationale(s), siteLandGrid(s),
          s.context && s.context.escom ? `${s.context.escom}${s.context.escomSection ? ` · ${s.context.escomSection}` : ""}` : "no data", s.context && s.context.kptclKm !== null && s.context.kptclKm !== undefined ? `${fmt(s.context.kptclKm, 1)} km (${s.context.kptclKv} kV)` : "unknown", stab(s)]),
        (i) => { const s = show[i]; handleSelect({ kind: "planned", s }); map.fitPoint(s.lat, s.lon); mapRoot.scrollIntoView({ block: "nearest", behavior: "smooth" }); },
        { selected: (i) => state.selection && state.selection.id === show[i].id }),
      list.length > 40 ? el("button", { type: "button", class: "sw-btn sw-btn-small", onclick: () => { state.tableAll = !state.tableAll; renderTabs(); } }, state.tableAll ? "Show first 40" : `Show all ${list.length}`) : null,
      el("p", { class: "sw-small", text: "Stability: share of 11 parameter variants in which the Python pipeline selected the same candidate at the default configuration (static; not recomputed for this scenario). Select a row to locate the site on the map." }),
      portfolioSummaries());
  }
  function portfolioSummaries() {
    const out = state.out, pl = out.planner, cmp = state.cmpOut || baselineOut, cnt = (arr) => { const c = {}; arr.forEach((k) => { c[k] = (c[k] || 0) + 1; }); return Object.entries(c).sort((a, b) => b[1] - a[1]); };
    const reasons = cnt(pl.ineligible.filter((x) => x !== null).map((x) => x.replace(/\d+(\.\d+)?/g, "#")));
    const readiness = [["Grid risk (distance screen; capacity unknown)", cnt(pl.sites.map((s) => s.gridRisk))], ["Land screen", cnt(pl.sites.map((s) => (s.context && s.context.land) || "unknown"))], ["ESCOM", cnt(pl.sites.map((s) => (s.context && s.context.escom) || "no data"))]];
    const d = diffOutputs(cmp, out), byId = new Map([...pl.sites, ...cmp.planner.sites].map((x) => [x.id, x]));
    return el("div", { class: "sw-summaries" },
      el("details", { "data-eligibility-summary": "" }, el("summary", {}, el("b", { text: `Candidate eligibility: ${fmt(pl.eligibleCount)} of ${fmt(pl.poolSize)} eligible · ${fmt(pl.sites.length)} selected` })),
        table(["Exclusion reason", "Candidates"], reasons.map(([k, v]) => [k, fmt(v)]))),
      el("details", { "data-readiness-summary": "" }, el("summary", {}, el("b", { text: "Grid and land readiness across the portfolio" })),
        ...readiness.map(([t, rows]) => el("div", {}, el("h5", { text: t }), table(["Value", "Sites"], rows.map(([k, v]) => [k, fmt(v)]))))),
      el("details", { "data-sites-in-out": "", open: d.sites.added.length || d.sites.dropped.length ? true : null }, el("summary", {}, el("b", { text: `Sites in / out vs comparison: +${d.sites.added.length} / −${d.sites.dropped.length} (${fmt(100 * d.sites.jaccard, 0)}% kept)` })),
        d.sites.added.length || d.sites.dropped.length ? table(["Change", "Premise", "Unit", "Category"], [...d.sites.added.map((id) => ["in", byId.get(id)]), ...d.sites.dropped.map((id) => ["out", byId.get(id)])].slice(0, 300).map(([k, x]) => [k === "in" ? "added" : "dropped", x.name || x.kind, x.unit >= 0 ? M.units[x.unit].name : "—", x.category])) : el("p", { class: "sw-small", text: "No site differs from the comparison." })));
  }
  // District budget: how the budget is distributed and what each district's allocation achieves; optional caps (plan.unitCaps)
  function tabBudget() {
    const out = state.out, pl = out.planner, iu = out.impact.units, caps = state.params["plan.unitCaps"] || {}, total = pl.newSites.cost + pl.redundancy.cost;
    const ord = M.units.map((_, i) => i).sort((a, b) => pl.perUnit[b].cost - pl.perUnit[a].cost);
    const capIn = (i) => el("input", { type: "number", min: 0, step: 10, value: caps[M.units[i].key] ?? "", placeholder: "none", "aria-label": `Budget cap for ${M.units[i].name} (₹ lakh)`, "data-unit-cap": i, style: "width:86px",
      onchange: (e) => { const t = e.target.value.trim(), nv = { ...caps }; if (t === "") delete nv[M.units[i].key]; else { const n = Math.max(0, +t); if (!Number.isFinite(n)) return; nv[M.units[i].key] = n; } setParam("plan.unitCaps", nv, { note: M.units[i].name }); } });
    const sum = (f) => ord.reduce((t, i) => t + f(i), 0), fl = pl.floor, flRow = (i) => fl.units[i], flCell = (i) => { const f = flRow(i); return f.met ? `${fmt(f.achieved)} of ${fmt(f.requested)}: met` : el("span", { class: "po-warn", title: f.reason }, `${fmt(f.achieved)} of ${fmt(f.requested)}: short (${f.reason})`); };
    const floorNote = fl ? el("p", { class: fl.unitsShort ? "sw-small po-warn" : "sw-small", "data-floor-summary": fl.unitsShort, text: fl.unitsShort ? `Minimum of ${fmt(fl.requested)} new sites per district unit: not met in ${fmt(fl.unitsShort)} of ${fmt(fl.units.length)} units. The plan never adds ineligible or screened-out premises to reach it.` : `Minimum of ${fmt(fl.requested)} new sites per district unit: met in all ${fmt(fl.units.length)} units.` }) : null;
    return el("div", {}, floorNote, el("p", { class: "sw-small", text: `How the ${fmt(pl.measures.sites)} selected sites and ₹${fmt(total, 1)} lakh of site spend are distributed across the 29 district units, and what each allocation achieves. Set a cap to limit a unit's new-site spend: the planner recalculates statewide and redistributes the budget (back-ups, locks and floors are placed first and count toward the cap). Model-selected candidates, not approved sites.` }),
      table(["District unit", "Sites", "Public site spend ₹ lakh", "Share of spend", "People newly within reach (est.)", "Under-served settlements reached / remaining", "Highway gap km closed", "Town squares covered", "₹ per person reached", ...(fl ? ["Minimum new sites"] : []), "Cap ₹ lakh (optional)"],
        [...ord.map((i) => { const u = iu[i], c = pl.perUnit[i]; return [M.units[i].name, fmt(c.sites), fmt(c.cost, 1), total ? `${fmt((100 * c.cost) / total, 1)}%` : "—", fmt(u.peopleReached), `${fmt(u.settlementsReached)} / ${fmt(Math.max(0, u.settlementsBeyond - u.settlementsReached))}`, fmt(u.kmClosed, 0), fmt(u.urbanCovered), u.peopleReached ? fmt((c.cost * 1e5) / u.peopleReached, 0) : "—", ...(fl ? [flCell(i)] : []), capIn(i)]; }),
          ["All units", fmt(sum((i) => pl.perUnit[i].sites)), fmt(sum((i) => pl.perUnit[i].cost), 1), "100%", fmt(sum((i) => iu[i].peopleReached || 0)), `${fmt(sum((i) => iu[i].settlementsReached))} / ${fmt(sum((i) => Math.max(0, iu[i].settlementsBeyond - iu[i].settlementsReached)))}`, fmt(sum((i) => iu[i].kmClosed), 0), fmt(sum((i) => iu[i].urbanCovered)), "", ...(fl ? [fl.unitsShort ? `${fmt(fl.unitsShort)} units short` : "all met"] : []), ""]],
        (k) => { if (k < ord.length) selectUnit(ord[k], true); }),
      el("p", { class: "sw-small", text: "People and settlements reached are deduplicated within each unit (estimate; straight line × detour). Site spend excludes field verification." }));
  }
  // Highways: highway-wise gaps, norm sites needed, km closed and the planned sites along each corridor
  function tabHighways() {
    const out = state.out, bc = out.corridorGap.byCorridor, names = M.b.corridors || [], closed = out.impact.kmByCorridor, sp = state.params["norm.spacing"];
    const along = names.map(() => 0); for (const s of out.planner.sites) { const c = M.items[s.i]; if (s.covers.corridorKm > 0) for (const k of c.corridors) along[k]++; }
    const rows = bc.map((c, k) => ({ k, name: names[k], ...c, closed: closed[k], along: along[k] })).filter((r) => r.gapKm > 0).sort((a, b) => b.gapKm - a.gapKm);
    const plan = corridorView({ el, table, fmt, M, out, cmp: state.cmpOut || baselineOut, onSite: showSite, onTarget: (n) => setParam("plan.siteTarget", n) });
    return el("div", {}, plan ? null : el("div", { class: "po-start" }, el("b", { text: "Plan one highway" }), corridorPicker({ el, M, value: null, gaps: baselineOut.corridorGap.byCorridor, onPick: pickCorridor, id: "sw-corridor-tab" })), plan, plan ? el("h4", { text: "All highways" }) : null,
      el("p", { class: "sw-small", text: `${rows.length} NH/SH corridors with a DC gap at ${sp} km spacing (OSM S23 road samples; a site counts when it lies within ${sp / 2} km on the same corridor). Norm sites are one side of the road. Select a row to show the highway gaps and planned sites on the map.` }),
      table(["Corridor", "Length km", "Gap km", "Within spacing", "Norm sites needed", "Gap km closed by plan", "Planned sites along it", ""],
        rows.map((r) => [r.name.replaceAll(",", " / "), fmt(r.totKm, 0), fmt(r.gapKm, 0), `${fmt((100 * (r.totKm - r.gapKm)) / r.totKm, 0)}%`, fmt(r.sitesOneSide), fmt(r.closed, 0), fmt(r.along), state.params["plan.corridor"] && state.params["plan.corridor"].name === r.name ? "planning this" : el("button", { type: "button", class: "sw-btn sw-btn-small", "data-plan-corridor": r.name, onclick: (e) => { e.stopPropagation(); pickCorridor({ name: r.name, from: null, to: null, directions: "each" }); } }, "Plan this highway")]),
        () => { state.layers.corridorGaps = true; state.layers.roads = true; state.layers.portfolio = true; syncMapControls(); persist(); drawMap(); mapRoot.scrollIntoView({ block: "nearest", behavior: "smooth" }); }));
  }
  function csvCell(v) { const t = v === null || v === undefined ? "" : String(v); return /[",\n]/.test(t) ? `"${t.replace(/"/g, '""')}"` : t; }
  // chargers a planned site gets: the site configuration at the chosen car-charger technology (tech.carKw); an upgrade adds one car DC gun
  const chargersOf = (s) => (s.intervention === "upgrade" ? `+1 car DC charger at ${state.params["tech.carKw"]} kW (upgrade)` : state.out.costs.evse.map((t) => `${t.count} × ${t.type}`).join(" + "));
  function sitesCSV() {
    const st = staticData, head = ["rank", "candidate_id", "name", "premise_kind", "district_unit", "role", "pm_edrive_category_modelled", "chargers_planned", "public_cost_inr_lakh", "operator_contribution_inr_lakh", "total_cost_inr_lakh",
      "covers_corridor_gap_km", "covers_urban_cells", "covers_underserved_settlements", "covers_people_est", "why_selected", "grid_risk", "grid_distance_km", "grid_basis", "land_screen", "escom", "lat", "lon", "stability_default_config", "intervention", "highway_km", "highway_direction_served", "beside_access_controlled_road", "status", "premise_type", "ownership_presumed", "hosting_status"];
    const scopeNote = state.params["plan.corridor"] ? ` · scope ${corridorLabel(state.params["plan.corridor"])}` : "";
    const rows = state.out.planner.sites.map((s) => { const x = st && st.stability.get(s.id), c = s.context || {};
      return [s.rank, s.id, s.name, s.kind, s.unit >= 0 ? M.units[s.unit].name : "", s.role, s.category, chargersOf(s), rnd(s.cost.public, 4), rnd(s.cost.operator, 4), rnd(s.cost.total, 4), rnd(s.covers.corridorKm, 2), s.covers.urbanCells, s.covers.settlements,
        s.covers.people === null || s.covers.people === undefined ? "" : Math.round(s.covers.people), siteRationale(s), s.gridRisk, s.subKm === null ? "" : rnd(s.subKm, 2), s.gridBasis, c.land || "", c.escom || "", rnd(s.lat, 6), rnd(s.lon, 6), x ? x.freq : "", s.intervention, s.corridorKmAt === null ? "" : rnd(s.corridorKmAt, 1), s.corridorDir === null ? "" : s.corridorDir === -1 ? "side unclear" : s.corridorDir ? `towards ${state.out.corridorPlan.start}` : `towards ${state.out.corridorPlan.end}`, s.corridorControlled === null ? "" : s.corridorControlled ? "yes" : "no", "model-selected candidate, not approved", s.premiseType || "", s.intervention === "upgrade" ? "" : ownershipOf(M.items[M.itemIndex.get(s.id)], s.category, taxonomy(M.cfg)), s.hosting || ""]; });
    return [`# EV Infra Karnataka portfolio sites · data ${vintage}${scopeNote.replaceAll(",", ";")} · exported ${new Date().toISOString()}`, head.join(","), ...rows.map((r) => r.map(csvCell).join(","))].join("\n");
  }
  function exportSitesCSV() { const a = el("a", { href: URL.createObjectURL(new Blob([sitesCSV()], { type: "text/csv" })), download: "ev-infra-portfolio-sites.csv" }); document.body.append(a); a.click(); a.remove(); }

  const TODAY = new Date().toISOString().slice(0, 7);
  function unitFlags(r, i) {
    const out = state.out, f = [], d = r.shortage.car.decision, pu = out.planner.perUnit[i], shortNow = r.shortage.car.byScenario.central.startsWith("already");
    if (shortNow) f.push(["short", "Short now"]);
    if (d === "now" || (d && d <= TODAY)) f.push(["due", `Decision due (planning date ${d})`]);
    if (r.capGap.car === "verify first") f.push(["verify", "Verify first"]);
    if ((r.addl.car > 0 || shortNow) && pu.sites === 0) f.push(["nosites", "Short, no planned site"]);
    if (r.state.car.borderline && r.state.car.borderline.length) f.push(["borderline", `Borderline (${r.state.car.borderline.join(", ")})`]);
    return f;
  }
  function tabUnits() {
    const rows = state.out.shortage.rows, cmp = (state.cmpOut || baselineOut).shortage.rows, pu = state.out.planner.perUnit, upop = state.out.access.unitPop, q = state.unitQ, st = needStatic();
    const states = [...new Set(rows.map((r) => r.state.car.state))].sort();
    const dv = (d) => (d === "now" ? -1 : d ? +d.slice(0, 4) * 12 + +d.slice(5, 7) : 1e9);
    const rankOrder = rows.map((_, i) => i).sort((a, b) => dv(rows[a].shortage.car.decision) - dv(rows[b].shortage.car.decision) || rows[b].ratio.car - rows[a].ratio.car), rankOf = new Map(rankOrder.map((ui, k) => [ui, k + 1]));
    const sorters = { rank: (a, b) => rankOf.get(a) - rankOf.get(b), name: (a, b) => rows[a].name.localeCompare(rows[b].name), ratio: (a, b) => rows[b].ratio.car - rows[a].ratio.car, spend: (a, b) => pu[b].cost - pu[a].cost, remaining: (a, b) => (out.impact.units[b].settlementsBeyond - out.impact.units[b].settlementsReached) - (out.impact.units[a].settlementsBeyond - out.impact.units[a].settlementsReached) };
    const out = state.out;
    const idx = rows.map((_, i) => i).filter((i) => { const r = rows[i]; return (!q.q || r.name.toLowerCase().includes(q.q.toLowerCase())) && (!q.state || r.state.car.state === q.state) && (!q.flagged || unitFlags(r, i).length); }).sort(sorters[q.sort || "rank"] || sorters.rank);
    const toggleCmp = (i) => { const c = state.cmpUnits; state.cmpUnits = c.includes(i) ? c.filter((x) => x !== i) : c.length >= 4 ? [...c.slice(1), i] : [...c, i]; renderTabs(); };
    const gapCell = (r) => { if (!st) return "loading"; const g = st.gap.get(`${r.key}|car`); return g ? el("span", { class: "sw-sev-row" }, ["access", "capacity", "reliability", "resilience", "policy"].map((k) => severityChip(k, g[k]))) : "not in register"; };
    const ivCell = (r) => { if (!st) return "loading"; const iv = st.interventions.get(r.key) || []; if (!iv.length) return "none listed"; const c = {}; iv.forEach((x) => { c[x.intervention] = (c[x.intervention] || 0) + 1; }); return Object.entries(c).map(([k, v]) => `${v} × ${k}`).join("; "); };
    const flagCell = (r, i) => { const f = unitFlags(r, i); return f.length ? el("span", { class: "sw-flags" }, f.map(([k, l]) => el("span", { class: `sw-flag sw-flag-${k}`, text: l }))) : "—"; };
    const bar = el("div", { class: "sw-filterbar", role: "search" },
      field("Search", el("input", { type: "search", value: q.q, placeholder: "District unit", "aria-label": "Search district units", onchange: (e) => { state.unitQ.q = e.target.value; renderTabs(); } })),
      field("Car state", el("select", { onchange: (e) => { state.unitQ.state = e.target.value; renderTabs(); } }, [el("option", { value: "" }, "All states"), ...states.map((x) => el("option", { value: x, selected: x === q.state }, x))])),
      field("Sort by", el("select", { "data-filter": "unit-sort", onchange: (e) => { state.unitQ.sort = e.target.value; renderTabs(); } }, [["rank", "Priority rank (planning date)"], ["name", "Name"], ["ratio", "Demand ÷ capacity"], ["spend", "Planned spend"], ["remaining", "Under-served settlements remaining"]].map(([v, l]) => el("option", { value: v, selected: v === (q.sort || "rank") }, l)))),
      el("label", { class: "sw-filter sw-filter-check" }, el("input", { type: "checkbox", checked: q.flagged, "data-filter": "flagged", onchange: (e) => { state.unitQ.flagged = e.target.checked; renderTabs(); } }), "Flagged units only"));
    const cmpBox = state.cmpUnits.length ? unitComparison(state.cmpUnits, st) : el("p", { class: "sw-small", text: "Tick up to four units in the Compare column to see them side by side." });
    return el("div", {}, el("p", { class: "sw-small", "data-unit-count": "", text: `${idx.length} of ${rows.length} district units (RTO groups; demand by registering office, an estimate). Live flags follow the current scenario; gap-register severities and non-build interventions are static evidence from the default configuration.` }),
      bar, cmpBox,
      table(["Compare", "Rank", "Unit", "Priority reason", "Flags (live)", "Car state", "Comparison state", "D/C car", "Shortage (central)", "Planning date", `Extra car chargers (${assessedAt()})`, "Planned sites", "Spend ₹ lakh", "Regs last 12 m", "Population (est.)", "Corridor gap km", "Urban gaps", "Under-served reached / remaining", "Gap register (car, static)", "Non-build interventions (static)"],
        idx.map((i) => { const r = rows[i]; return [el("input", { type: "checkbox", "aria-label": `Compare ${r.name}`, "data-compare-unit": i, checked: state.cmpUnits.includes(i), onclick: (e) => e.stopPropagation(), onchange: () => toggleCmp(i) }),
          rankOf.get(i), r.name, `${r.state.car.action}${r.shortage.car.decision ? ` · planning date ${r.shortage.car.decision}` : ""}`, flagCell(r, i), r.state.car.state, cmp[i].state.car.state, fmt(r.ratio.car, 2), r.shortage.car.byScenario.central, r.shortage.car.decision ?? "—", fmt(r.addl.car), pu[i].sites, fmt(pu[i].cost, 1), fmt(r.last12), upop ? fmt(upop[i]) : "unknown",
          fmt(state.out.corridorGap.unitKm[i]), state.out.urbanGap.unitGap[i], `${fmt(out.impact.units[i].settlementsReached)} / ${fmt(Math.max(0, out.impact.units[i].settlementsBeyond - out.impact.units[i].settlementsReached))}`, gapCell(r), ivCell(r)]; }),
        (k) => selectUnit(idx[k], true), { selected: (k) => state.selection && state.selection.type === "unit" && state.selection.ui === idx[k] }),
      el("p", { class: "sw-small", text: "Planning dates are model-derived (modelled shortage month − lead time − grid delay), not statutory or official deadlines. Decision due = planning date on or before the current month." }));
  }
  function unitComparison(list, st) {
    const out = state.out, rows = out.shortage.rows, pu = out.planner.perUnit;
    const lines = [["Car state", (r) => r.state.car.state], ["Demand ÷ practical capacity (car)", (r) => fmt(r.ratio.car, 2)], ["Shortage (low / central / high)", (r) => `${r.shortage.car.byScenario.low} / ${r.shortage.car.byScenario.central} / ${r.shortage.car.byScenario.high}`],
      ["Planning date", (r) => r.shortage.car.decision ?? "—"], [`Extra car chargers (${assessedAt()})`, (r) => fmt(r.addl.car)], ["Planned sites / spend", (r, i) => `${pu[i].sites} / ₹${fmt(pu[i].cost, 1)} lakh`],
      ["Corridor gap / urban gaps", (r, i) => `${fmt(out.corridorGap.unitKm[i], 0)} km / ${out.urbanGap.unitGap[i]} cells`], ["Flags (live)", (r, i) => unitFlags(r, i).map((x) => x[1]).join("; ") || "—"],
      ...["access", "capacity", "reliability", "resilience", "policy"].map((k) => [`Gap register: ${k} (static)`, (r) => { const g = st && st.gap.get(`${r.key}|car`); return g && g[k] ? `${g[k].severity}${g[k].intervention ? ` · ${g[k].intervention}` : ""}` : st ? "not assessed" : "loading"; }])];
    return el("div", { class: "sw-unit-compare", "data-unit-compare": "" }, el("h4", { text: "District comparison" }),
      table(["", ...list.map((i) => rows[i].name)], lines.map(([label, fn]) => [label, ...list.map((i) => fn(rows[i], i))])),
      el("button", { type: "button", class: "sw-btn sw-btn-small", onclick: () => { state.cmpUnits = []; renderTabs(); } }, "Clear comparison"));
  }

  // ---------------- top-bar panels: Saved plans (presets) and Change history
  function renderPanels() {
    if (state.panel === "history") {
      const h = state.history.slice().reverse();
      historyPanel.replaceChildren(el("div", { class: "sw-panel-head" }, el("h4", { text: "Change history" }), el("span", { class: "sw-small", text: "Every parameter change with its previous and new value and the outputs it moved." }),
        h.length ? el("button", { type: "button", class: "sw-btn sw-btn-small", onclick: () => { state.history = []; state.last = null; persist(); renderAll(); } }, "Clear history") : null),
        h.length ? table(["Time", "Phase", "Parameter", "From → to", "Stages recomputed", "ms", "Outputs moved", "Units changed", "Sites +/−", ""],
          h.map((e) => [e.at.slice(0, 19).replace("T", " "), e.phase ?? "—", e.label, e.from === null ? "several settings" : `${e.from} → ${e.to}`, e.recomputed.length, fmt(e.ms, 0), e.moved.length, e.unitCount, `+${e.sitesAdded}/−${e.sitesDropped}`,
            // removes the record only: the settings stay as they are
            el("button", { type: "button", class: "sw-row-x", "aria-label": `Delete this history entry (${e.label})`, title: "Delete this entry", "data-action": "history-delete", onclick: () => { state.history = state.history.filter((x) => x !== e); if (state.last === e) state.last = null; persist(); renderPanels(); } }, "×")])) : el("p", { class: "sw-empty", text: "No changes yet." }));
    }
    if (state.panel === "plans") {
      const base = kpis(baselineOut);
      const fileIn = el("input", { type: "file", accept: "application/json,.json", "aria-label": "Import a plan from JSON", "data-import": "", onchange: (e) => importPlan(e.target.files[0]) });
      const rows = state.scenarios.map((s) => { const k = s.kpis || {}, older = s.vintage !== vintage;
        return [s.name, s.at.slice(0, 16).replace("T", " "), older ? el("span", { class: "sw-flag sw-flag-due", text: `older data (${s.vintage}): recomputed on current data when loaded` }) : "current", s.econ ? `${s.econ.preset} preset` : "—", fmt(k.sitesPlanned), fmt(k.publicCost, 0),
          el("span", { class: "sw-actions" }, act("Load", () => loadScenario(s)), act("Compare", () => { state.compare = s.id; fillCompare(); state.cmpOut = compareOut(); recalc(null); }), act("Export", () => downloadJSON(planJSON(s.name, s.params, s.kpis, s.vintage, s.econ), `ev-infra-plan-${s.name.replace(/\W+/g, "-")}.json`)),
            act("Delete", () => { state.scenarios = state.scenarios.filter((x) => x.id !== s.id); if (state.compare === s.id) { state.compare = "baseline"; state.cmpOut = baselineOut; } fillCompare(); persist(); renderAll(); }))]; });
      plansPanel.replaceChildren(el("div", { class: "sw-panel-head" }, el("h4", { text: "Saved plans and presets" }),
          el("span", { class: "sw-small", text: `A plan stores all ${P.length} parameters, the operator-economics preset and its headline results as saved (values below are as saved). Load and Compare recompute it on the current data.` })),
        el("div", { class: "sw-panel-actions" }, nameIn, el("button", { type: "button", class: "sw-btn sw-btn-primary", onclick: saveScenario, "data-action": "save" }, "Save current plan"),
          el("button", { type: "button", class: "sw-btn", onclick: exportScenario, "data-action": "export" }, "Export current as JSON"), el("label", { class: "sw-btn sw-file" }, "Import JSON…", fileIn)),
        el("p", { class: "sw-small", "data-import-note": "", "aria-live": "polite" }),
        table(["Plan", "Saved", "Data vintage", "Economics", "Sites (as saved)", "Public ₹ lakh (as saved)", ""], [["Baseline (engine defaults)", "—", "current", "—", fmt(base.sitesPlanned), fmt(base.publicCost, 0), ""], ...rows]));
    }
  }
  function planJSON(name, params, k, vint, econ) { return { format: "ev-infra-plan", version: 1, name, vintage: vint, params, reasons: Object.fromEntries(Object.entries(state.reasons).filter(([id]) => params["plan.locks"] && [...params["plan.locks"].locked, ...params["plan.locks"].excluded].includes(id))), econ: econ || null, kpis: k, exported: new Date().toISOString() }; }
  function downloadJSON(obj, file) { const a = el("a", { href: URL.createObjectURL(new Blob([JSON.stringify(obj, null, 1)], { type: "application/json" })), download: file }); document.body.append(a); a.click(); a.remove(); }
  // Validate an imported plan: known parameters only, type-checked against the defaults; never executes content
  function parsePlan(j, fallbackName) {
    if (!j || typeof j !== "object" || !j.params || typeof j.params !== "object" || Array.isArray(j.params)) return { error: "No 'params' object found: nothing imported." };
    const params = {}, ignored = [], bad = [], mig = migrateParams(j.params);
    for (const [k, v] of Object.entries(mig.params)) {
      if (!(k in PD)) { ignored.push(k); continue; }
      const def = defaults[k];
      const ok = PD[k].type === "corridor" ? v === null || (typeof v === "object" && (M.b.corridors || []).includes(v.name)) : PD[k].type === "town" ? v === null || (!!M.towns && M.towns.has(v)) : PD[k].type === "goal" ? v === null || (!!v && typeof v === "object") : def === null ? v === null || typeof v === "number" : Array.isArray(def) ? Array.isArray(v) : typeof def === "object" ? !!v && typeof v === "object" && !Array.isArray(v) : typeof v === typeof def || v === null;
      if (!ok) { bad.push(k); continue; } params[k] = v;
    }
    return { plan: { id: `sc-${Date.now()}`, name: String(j.name || fallbackName || "Imported plan").slice(0, 60), at: new Date().toISOString(), vintage: String(j.vintage || "unknown (imported)"), params, econ: j.econ && typeof j.econ === "object" ? { ...ECON_DEFAULT, ...j.econ } : null, kpis: j.kpis && typeof j.kpis === "object" ? j.kpis : null, imported: true }, ignored, bad, migrated: mig.notes };
  }
  function importPlan(file) {
    const note = () => plansPanel.querySelector("[data-import-note]");
    if (!file) return;
    file.text().then((txt) => {
      let j; try { j = JSON.parse(txt); } catch { note().textContent = "Not valid JSON: nothing imported."; return; }
      const r = parsePlan(j, file.name.replace(/\.json$/i, ""));
      if (r.error) { note().textContent = r.error; return; }
      const s = r.plan; state.scenarios.push(s); fillCompare(); persist(); renderPanels();
      note().textContent = `Imported "${s.name}": ${Object.keys(s.params).length} parameters${r.ignored.length ? `; ${r.ignored.length} unknown ignored (${r.ignored.slice(0, 4).join(", ")})` : ""}${r.bad.length ? `; ${r.bad.length} with the wrong type kept at default (${r.bad.slice(0, 4).join(", ")})` : ""}. Missing parameters take their defaults.${s.vintage !== vintage ? ` Saved on ${s.vintage}; results are recomputed on the current data.` : ""}${r.migrated.length ? ` ${r.migrated.join(" ")}` : ""}`;
    });
  }

  // ---------------- Advanced validation & reliability (expandable; static evidence + user-triggered live checks)
  let validationCache = null;
  function renderAdvanced() {
    const st = needStatic();
    const live = el("div", { class: "sw-adv-live" }, el("h4", {}, "Live checks on the current scenario ", el("span", { class: "ds-badge is-live", text: "LIVE · ON DEMAND" })),
      el("p", { class: "sw-small", text: "Each check re-runs the engine several times on the current parameters, so it runs only when you press its button." }));
    const runBox = (label, fn) => { const out = el("div", {}); const btn = el("button", { type: "button", class: "sw-btn sw-btn-small", "data-action": label.toLowerCase().replace(/\W+/g, "-"), onclick: () => { btn.disabled = true; out.replaceChildren(el("p", { class: "sw-small", text: "Running…" })); setTimeout(() => { fn(out); btn.disabled = false; }, 20); } }, label); return el("div", { class: "sw-adv-run" }, btn, out); };
    live.append(capacityNow(),
      runBox("Run one-at-a-time sensitivity", runSensitivity), runBox("Compare settlement weightings", runWeightings), runBox("Compare demand factor sets and fleet bases", runDemandSets));
    const stat = el("div", { class: "sw-adv-static" }, el("h4", {}, "Static validation evidence ", el("span", { class: "ds-badge is-static", text: "STATIC · DEFAULT CONFIGURATION" })));
    const s = bundle.interval_study;
    stat.append(el("h5", { text: "Forecast interval calibration (register A8 / H8)" }),
      el("p", { class: "sw-small", text: `${s.protocol}. Engine method: ${s.chosen_for_dynamic_engine} (${s.selection_rule}). Meets the register's 75–85% target: ${s.meets_register_target ? "yes" : "no"}. ${s.caveat}` }),
      table(["Method", "Coverage (target 80%)", "Mean relative width", "Mean relative Winkler (lower is better)", "By horizon (inside / n)"],
        Object.entries(s.methods).map(([k, v]) => [k, `${fmt(100 * v.coverage, 1)}% (${v.inside}/${v.evaluations})`, v.mean_relative_width == null ? "—" : fmt(v.mean_relative_width, 3), v.mean_relative_winkler == null ? "—" : fmt(v.mean_relative_winkler, 3), Object.values(v.coverage_by_horizon).join(" ")])),
      el("h5", { text: "Forecast model selection (13 rolling origins × 12 horizons)" }),
      table(["Model", "Mean MASE"], [...Object.entries(bundle.forecast.backtest_mase).map(([k, v]) => [k, fmt(v, 3)]), [`selected ${bundle.forecast.statewide_model}`, fmt(bundle.forecast.ensemble.mean_mase, 3)]]));
    const par = el("div", {}, el("p", { class: "sw-small", text: "Loading parity…" }));
    stat.append(par, el("div", { "data-static-host": "" }, st ? staticEvidence(st, bundle.provenance.config_sha256) : el("p", { class: "sw-small", text: "Loading migrated static evidence…" })), capacityStudy());
    const eqBox = el("div", { "data-equity-host": "" }); stat.append(eqBox);
    if (equitySweep === undefined) { equitySweep = null; dbFetch(PLANNER_STUDY_URL).then((r) => (r.ok ? r.json() : null)).catch(() => null).then((x) => { equitySweep = x || false; const h = advBody.querySelector("[data-equity-host]"); if (h) h.replaceChildren(equityTable()); }); }
    eqBox.append(equityTable());
    (validationCache ? Promise.resolve(validationCache) : dbFetch(PARITY_URL).then((r) => (r.ok ? r.json() : null)).catch(() => null)).then((p) => { validationCache = p;
      par.replaceChildren(el("h5", { text: "Browser engine vs Python engine (parity at baseline)" }), p ? el("p", { class: "sw-small", text: `${p.passed} of ${p.passed + p.failed} checks pass (gaps G1–G3, statewide D, C and n, all 29 units' states and dates, costs, both planner portfolios and the intervention ladder). Cold run ${p.coldMs} ms; generated by node tests/js/parity.mjs.` }) : el("p", { class: "sw-small", text: "Parity report not found (run node tests/js/parity.mjs --write)." })); });
    advBody.replaceChildren(live, stat);
  }
  function equityTable() {
    const eqBox = el("div", {});
    if (equitySweep) { const es = equitySweep.equity_sweep, stamp = equitySweep.engine_stamp ? equitySweep.engine_stamp.config_sha256 : null, okStamp = stamp === bundle.provenance.config_sha256;
      eqBox.append(el("h5", { text: "Holdout ratio by equity priority (planner method study)" }),
        el("p", { class: `sw-small ${okStamp ? "" : "sw-warn"}`, text: `${okStamp ? "Computed for this configuration." : `Computed for an earlier configuration (${stamp ? stamp.slice(0, 10) : "no stamp"} vs ${bundle.provenance.config_sha256.slice(0, 10)}): re-run before quoting.`} The pre-registered threshold is ≥ 1.50 (not met at 0%: see above); the study's ${es.provisional_benchmark} is a provisional benchmark, not the pre-registered test. It measures resemblance to where operators built, not need.` }),
        table(["Equity priority", "Holdout ratio (95% CI, 5 seeds)", "Sites", "Settlements reached"], es.levels_percent.map((lv) => { const h = es.by_level[String(lv)]; return [`${lv}%`, `${fmt(h.holdout_ratio, 2)} (${fmt(h.holdout_ci95_seed_bootstrap[0], 2)}–${fmt(h.holdout_ci95_seed_bootstrap[1], 2)})`, fmt(h.sites), fmt(h.underserved_settlements_reached)]; }))); }
    return eqBox;
  }
  function capacityNow() { // layered measures of the current scenario: read from state.out, no extra engine runs
    const sec = el("div", { class: "sw-capacity" }), sw = state.out.statewide.horizon, hz = state.params["demand.horizon"];
    sec.append(el("h5", { text: `Capacity model: five measures kept apart, current scenario at ${hz} (register B9–B12)` }));
    if (!sw.car.measures) { sec.append(el("p", { class: "sw-small", text: "Previous capacity model selected (phase 3): capacity = P·H·u·a·confidence. Select the layered model to see the separate measures." })); return sec; }
    sec.append(el("p", { class: "sw-small", text: "Nameplate = rated kW × 24 h. Operational = available guns × open hours × the power vehicles draw (S38). Practical = the energy guns can deliver while the busy-hour wait stays within the service standard (Erlang C, S38 peak). Estimated throughput = nameplate × BESCOM's metered 2.0% (diagnostic). The requirement uses practical capacity. Unvalidated: no session or queue data exist." }),
      table(["Family", "Demand", "Nameplate", "Operational", "Practical", "Est. throughput", "Demand ÷ nameplate", "Demand ÷ operational", "Band", "Extra guns n_min", "Guns before viability floor"],
        ["car", "lev"].map((f) => { const m = sw[f].measures; return [f === "car" ? "Car" : "Light EV", fmt(sw[f].demand), fmt(m.nameplate), fmt(m.operational), fmt(m.practical), fmt(m.throughput),
          `${fmt(100 * m.uNameplate, 1)}%`, `${fmt(100 * m.occOperational, 0)}%`, m.band, fmt(sw[f].additional), fmt(m.nViable)]; })),
      el("p", { class: "sw-small sw-warn", text: sw.lev.measures.band === "exceeds operational capacity" ? "Light EV: demand exceeds what the listed LEV points could deliver even if every available gun were occupied every open hour. The extra-gun count is not a build recommendation: the public share, the LEV inventory (two-thirds one aggregator) or unlisted public sockets must be checked first." : "" }));
    return sec;
  }
  let capacityCache = null;
  function capacityStudy() { // static studies (files written by the Python pipeline)
    const sec = el("div", {}), study = el("div", {}, el("p", { class: "sw-small", text: "Loading the capacity model study…" })), lev = el("div", {}, el("p", { class: "sw-small", text: "Loading the LEV consistency study…" }));
    sec.append(study, lev);
    (capacityCache ? Promise.resolve(capacityCache) : dbFetch(CAPACITY_URL).then((r) => (r.ok ? r.json() : null)).catch(() => null)).then((s) => {
      capacityCache = s;
      if (!s) { study.replaceChildren(el("p", { class: "sw-small", text: "Study not found (run python -m evinfra.prediction.capacity_model_study)." })); return; }
      const v = s.variants, b = s.bescom_fy24_car_test;
      study.replaceChildren(el("h5", { text: `Capacity formulations tested (statewide, ${s.observed_month} fleet, central listings; outputs/capacity/capacity_model_study.json)` }),
        table(["Formulation", "Car capacity kWh/d", "Car D ÷ C", "LEV capacity kWh/d", "LEV D ÷ C", `Extra car guns ${s.horizon}`, `Extra LEV guns ${s.horizon} (diagnostic, not a build target)`],
          Object.entries(v.definitions).map(([k, d]) => [el("span", { title: d, text: k.replaceAll("_", " ") }), fmt(v.observed[k].car.capacity_kwh_day), fmt(v.observed[k].car.demand_to_capacity, 2),
            fmt(v.observed[k].lev.capacity_kwh_day), fmt(v.observed[k].lev.demand_to_capacity, 2), fmt(v.horizon_p50[k].car.additional_chargers), fmt(v.horizon_p50[k].lev.additional_chargers)])),
        el("p", { class: "sw-small", text: `BESCOM test (car, BESCOM units, FY24): engine car demand ${fmt(b.car_public_demand_kwh_day_engine)} kWh/d vs metered LT EV-tariff energy ${fmt(b.metered_lt_kwh_day_all_vehicles)} kWh/d (all vehicles; ratio ${fmt(b.demand_to_metered_lt, 2)}). One ESCOM, one year: a consistency check, not a calibration.` }));
    });
    dbFetch(LEV_CONSISTENCY_URL).then((r) => (r.ok ? r.json() : null)).catch(() => null).then((s) => {
      if (!s) { lev.replaceChildren(el("p", { class: "sw-small", text: "LEV consistency study not found (run python -m evinfra.prediction.lev_consistency_study)." })); return; }
      lev.replaceChildren(el("h5", { text: "Light-EV demand vs listed capacity (outputs/capacity/lev_consistency_study.json)" }),
        el("p", { class: "sw-small", text: `${s.finding} BESCOM FY24 test: engine LEV demand is ${fmt(s.bescom_fy24_metered_test.engine_lev_demand_over_metered_lt, 2)}x all metered LT EV-tariff energy.` }),
        table(["Factor moved to its evidence bound", "Demand ÷ nameplate", "Demand ÷ operational", "Units D > nameplate", "Units D > operational"],
          Object.entries(s.scenarios).map(([k, v]) => [el("span", { title: v.basis, text: k.replaceAll("_", " ") }), fmt(v.statewide.demand_over_nameplate, 2), fmt(v.statewide.demand_over_operational, 2), fmt(v.units_demand_over_nameplate_gt_1), fmt(v.units_demand_over_operational_gt_1)])));
    });
    return sec;
  }
  function runWeightings(box) {
    const cur = state.params["demand.weighting"], opts = PD["demand.weighting"].options.map(([v]) => v);
    const runs = opts.map((w) => [w, engine.run({ ...state.params, "demand.weighting": w }).out]); engine.run(state.params);
    const curIds = runs.find(([w]) => w === cur)[1].planner.chosenIds;
    box.replaceChildren(table(["Weighting", "Sites", "Sites shared with current", "Settlements reached", "People reached (est.)", "Weighted share beyond threshold", "People beyond threshold (est.)"],
      runs.map(([w, o]) => [`${w}${w === cur ? " (current)" : ""}`, fmt(o.planner.chosenIds.size), fmt([...o.planner.chosenIds].filter((x) => curIds.has(x)).length), fmt(o.planner.measures.settlementsReached), fmt(o.planner.measures.peopleReached), `${fmt(100 * o.access.weightedShare, 1)}%`, fmt(o.access.popBeyond)])),
      el("p", { class: "sw-small", text: "The weighting changes where demand sits inside each unit and how under-served settlements count; unit and statewide demand totals come from VAHAN registrations under every option." }));
  }
  function runDemandSets(box) {
    const combos = [["evidence", "registered_stock"], ["evidence", "since_2022"], ["assumption", "registered_stock"], ["assumption", "since_2022"]], cur = [state.params["demand.paramSet"], state.params["demand.fleetBasis"]];
    const runs = combos.map(([ps, fb]) => [ps, fb, kpis(engine.run({ ...state.params, "demand.paramSet": ps, "demand.fleetBasis": fb }).out)]); engine.run(state.params);
    box.replaceChildren(table(["Factor set", "Fleet basis", "Fleet at horizon", "Car demand kWh/day", "LEV demand kWh/day", "Norm sites", "Extra car chargers"],
      runs.map(([ps, fb, k]) => [`${ps}${ps === cur[0] && fb === cur[1] ? " (current)" : ""}`, fb.replace("_", " "), fmt(k.horizonFleet), fmt(k.demandCarKwh), fmt(k.demandLevKwh), fmt(k.normSites), fmt(k.energyCar)])));
  }

  function runSensitivity(box) {
    const base = state.params, variants = [["demand.adoption", 0.8], ["demand.adoption", 1.2], ["demand.quantile", "p10"], ["demand.quantile", "p90"], ["demand.public", "low"], ["demand.public", "high"],
      ["demand.km", "low"], ["demand.km", "high"], ["cap.service", 0.2], ["cap.service", 0.5], ["cap.power", "low"], ["cap.power", "high"], ["cap.scenario", "low"], ["cap.scenario", "high"], ["tech.carKw", 120],
      ["norm.spacing", 25], ["access.threshold", 5], ["access.threshold", 20], ["plan.budget", base["plan.budget"] * 0.5], ["plan.budget", base["plan.budget"] * 1.5],
      ["demand.kwh", "low"], ["demand.kwh", "high"], ["demand.homeBlocked", 0.2],
      ...PD["demand.paramSet"].options.map(([v]) => ["demand.paramSet", v]), ...PD["demand.fleetBasis"].options.map(([v]) => ["demand.fleetBasis", v]),
      ...PD["demand.weighting"].options.map(([w]) => ["demand.weighting", w])];
    const k0 = kpis(engine.run(base).out), rows = [];
    for (const [id, v] of variants) { if (same(base[id], v)) continue; const k = kpis(engine.run({ ...base, [id]: v }).out); rows.push([PD[id].label, showVal(PD[id], v), fmt(k.normSites - k0.normSites), fmt(k.energyCar - k0.energyCar), fmt(k.sitesPlanned - k0.sitesPlanned), fmt(k.criticalUnits - k0.criticalUnits), fmt(k.shortNowCar - k0.shortNowCar)]); }
    engine.run(base);
    box.replaceChildren(table(["Parameter", "Value", "Δ norm sites", "Δ extra car chargers", "Δ planned sites", "Δ critical units", "Δ units already short"], rows),
      el("p", { class: "sw-small", text: "Each row changes one parameter from the current scenario and keeps the rest. Computed live by the same engine." }));
  }

  // Engine input quality (population S37, demand factors S46): static descriptions of the data, rendered in Evidence & Data
  function renderDataQuality() {
    const host = document.querySelector("[data-quality-host]"); if (!host) return;
    const box = el("div", {}), pg = bundle.population, de = bundle.demand_evidence;
    if (pg) { const v = pg.validation, dr = v.district_ratio_2025_to_2011, tg = v.osm_population_tags;
      box.append(el("h3", { class: "ds-panel-title", text: "Population (S37 WorldPop 2025)" }),
        el("p", { class: "sw-small", text: `WorldPop R2025A ${pg.source.year}, ${pg.source.resolution} constrained grid (${pg.licence}; ${pg.nature}). Source ${pg.source.path}, SHA-256 ${pg.source.sha256.slice(0, 12)}…. Inside the Karnataka boundary: ${fmt(pg.totals.population_inside_state)} people; allocated to the nearest OSM settlement within 10 km: ${fmt(pg.totals.allocated)}; unallocated: ${fmt(pg.totals.unallocated)}; conservation check ${v.conservation_ok ? "passes" : "FAILS"}. ${fmt(pg.settlements_without_population)} settlements received no population.` }),
        el("p", { class: "sw-small", text: `District check against Census 2011 (S09): 2025 ÷ 2011 ratio median ${fmt(dr.median, 3)} (range ${fmt(dr.min, 3)}–${fmt(dr.max, 3)}); rank correlation ${fmt(dr.spearman_worldpop_vs_census2011, 3)}. Settlement check against ${tg.settlements_tagged} OSM population tags: rank correlation ${fmt(tg.spearman_tag_vs_allocated, 3)}, median allocated ÷ tag ${fmt(tg.median_ratio_allocated_to_tag, 2)}.` }));
      const dv = (v.districts || []).slice().sort((x, y) => Math.abs(Math.log(y.ratio_2025_to_2011)) - Math.abs(Math.log(x.ratio_2025_to_2011))).slice(0, 8);
      if (dv.length) box.append(el("h4", { text: "Largest WorldPop vs Census 2011 district divergences (why the default is census-scaled)" }),
        table(["Census 2011 district", "Census 2011", "WorldPop 2025 as published", "Ratio", "Census-scaled 2025", "Scaling factor"], dv.map((d) => [d.name, fmt(d.census_2011_population), fmt(d.worldpop_2025), fmt(d.ratio_2025_to_2011, 2), fmt(d.census_scaled_2025), fmt(d.scaling_factor, 2)]))); }
    if (de) box.append(el("h3", { class: "ds-panel-title", text: "Demand factors (S46)" }),
      el("p", { class: "sw-small", text: `Daily km and public charging share: CSTEP (2024) survey of Bengaluru EV owners, 2023 (personal e-2W n=${de.survey.personal_n.two_wheeler}, personal e-car n=${de.survey.personal_n.car_private}; commercial ${de.survey.commercial_n}). Energy per km: certified values weighted by Karnataka VAHAN maker mix 2022–2026. ${fmt(de.pre2022.statewide_total_2003_2021)} BEV registrations before 2022 (VAHAN 2003–2021). Still assumptions: ${de.still_assumptions.join(" ")}` }),
      table(["Parameter", "Segment", "Evidence low / base / high", "Previous low / base / high", "Basis", "Source"], de.parameters.map((r) => [r.parameter.replace("scenario_variables.home_charging_blocked.", ""), r.segment.replaceAll("_", " "), `${r.low} / ${r.base} / ${r.high}`,
        r.previous_base === "" ? "—" : `${r.previous_low || "—"} / ${r.previous_base} / ${r.previous_high || "—"}`, `${r.basis} (was ${r.previous_basis || "—"})`, r.source])));
    host.replaceChildren(box);
  }

  // ---------------- scenarios
  function saveScenario() {
    const name = nameIn.value.trim() || `Plan ${state.scenarios.length + 1}`;
    const s = { id: `sc-${Date.now()}`, name, at: new Date().toISOString(), vintage, params: structuredClone(state.params), econ: { ...state.econ }, kpis: kpis(state.out) };
    state.scenarios.push(s); nameIn.value = ""; for (let n = 1; n <= 5; n++) snapshot(n);
    state.history.push({ at: s.at, phase: null, id: "scenario.save", label: "Saved plan", from: "—", to: name, recomputed: [], reused: [], ms: 0, moved: [], units: [], unitCount: 0, sitesAdded: 0, sitesDropped: 0 });
    fillCompare(); persist(); renderAll();
  }
  function loadScenario(s) {
    state.params = { ...defaults, ...structuredClone(s.params) }; if (s.econ) state.econ = { ...ECON_DEFAULT, ...s.econ }; persist(); renderPhases(); recalc({ id: "scenario.load", label: `Loaded plan: ${s.name}` });
  }
  let resetArmed = null; // two-click confirmation (a native confirm() dialog moves focus to the page top)
  function resetAll(e) {
    const btn = e.currentTarget;
    if (!resetArmed) { btn.textContent = "Click again to reset all phases"; btn.classList.add("sw-btn-warn"); resetArmed = setTimeout(() => { resetArmed = null; btn.textContent = "Reset to baseline"; btn.classList.remove("sw-btn-warn"); }, 4000); return; }
    clearTimeout(resetArmed); resetArmed = null; btn.textContent = "Reset to baseline"; btn.classList.remove("sw-btn-warn");
    state.params = { ...defaults }; persist(); renderPhases(); recalc({ id: "scenario.reset", label: "Reset to the baseline (saved plans and history kept)" });
  }
  function exportScenario() {
    downloadJSON(planJSON(nameIn.value || "current", state.params, kpis(state.out), vintage, state.econ), "ev-infra-plan.json");
  }

  function siteContextRows(c) {
    const x = [["KPTCL substation", `${c.gridKm.kptcl_existing === null ? "none within 100 km" : `${fmt(c.gridKm.kptcl_existing, 1)} km (${c.kptclKv} kV, existing)`}${c.kptclPropKm !== null ? ` · proposed ${fmt(c.kptclPropKm, 1)} km` : ""} · OSM ${c.subKm === null ? "none" : `${fmt(c.subKm, 1)} km`}`],
      ["ESCOM section", c.escom ? `${c.escom} · ${c.escomSection}` : "no data (CESC area not in K-GIS)"]];
    if (c.escom === "BESCOM") x.push(["BESCOM transformer", !c.dtCovered ? "no DT data for this section" : c.dtM === null ? "none within 2 km"
      : `nearest ${fmt(c.dtM)} m (rating ${fmt(c.dtRating)}, unit not stated)${c.dtRatedM !== null ? ` · rated ≥ ${M.cfg.decision.dt_screen.rating_min}: ${fmt(c.dtRatedM)} m` : ""} · loading unknown`]);
    if (c.ulb || c.kiadb) x.push(["Location", [c.ulb ? `inside ULB ${c.ulb}` : null, c.kiadb ? `KIADB estate ${c.kiadb}` : null].filter(Boolean).join(" · ")]);
    // S69 land, network and activity evidence (leads, never availability or capacity)
    const ls = landScreen(c, M.cfg);
    if (ls !== null) {
      x.push(["Land", `${ls}${c.govtPct !== null && !ls.startsWith("government land") ? ` (government share ${fmt(c.govtPct)}%)` : ""}${c.gbM !== null ? ` · government building ${fmt(c.gbM)} m` : ""} · ownership is not availability`]);
      const net = [c.ugM !== null ? `11 kV UG cable ${fmt(c.ugM)} m${c.ugFeeder ? ` (feeder ${c.ugFeeder})` : ""}` : null, c.ipdsM !== null ? `IPDS transformer ${fmt(c.ipdsM)} m (unrated)` : null].filter(Boolean);
      if (net.length) x.push(["Distribution network", `${net.join(" · ")} · loading unknown`]);
      x.push(["Activity", `${c.nres20 === null ? "no GHSL data" : `${fmt(c.nres20 / 1e4, 1)} ha non-residential built-up within 500 m${c.nres10 ? ` (× ${fmt(c.nres20 / c.nres10, 2)} since 2010)` : ""}`}${c.smod !== null ? ` · GHSL class ${SMOD_LABEL[c.smod] || c.smod}` : ""}${c.hubM !== null ? ` · ${c.hubKind.replace(/_/g, " ")} ${fmt(c.hubM)} m` : ""}`]);
    }
    return x;
  }

  // current scenario as GeoJSON: planned sites (points) + district units with their live metrics (Census 2011 polygons)
  function scenarioGeoJSON() {
    const out = state.out, rows = out.shortage.rows;
    const sites = out.planner.sites.map((s) => ({ type: "Feature", geometry: { type: "Point", coordinates: [s.lon, s.lat] },
      properties: { layer: "planned_site", rank: s.rank, candidate_id: s.id, name: s.name, premise_kind: s.kind, role: s.role, unit: s.unit >= 0 ? M.units[s.unit].name : null,
        pm_edrive_category_modelled: s.category, public_cost_inr_lakh: s.cost.public, operator_contribution_inr_lakh: s.cost.operator, grid_risk: s.gridRisk,
        grid_basis: s.gridBasis, grid_distance_km: s.subKm, escom: s.context.escom, escom_section: s.context.escomSection, bescom_dt_screen: s.context.dtScreen,
        nearest_kptcl_km: s.context.kptclKm, nearest_kptcl_kv: s.context.kptclKv, ulb: s.context.ulb, kiadb_estate: s.context.kiadb,
        land_screen: s.context.land, govt_land_pct_of_parcel: s.context.govtPct, nearest_bescom_ug11kv_cable_m: s.context.ugM, bescom_ug11kv_feeder: s.context.ugFeeder,
        nearest_ipds_dt_m: s.context.ipdsM, nearest_transport_hub_m: s.context.hubM, nearest_transport_hub_kind: s.context.hubKind,
        ghsl_nres_m2_within_500m_2020: s.context.nres20, ghsl_nres_ratio_2020_2010: s.context.nresRatio, ghsl_smod_2020: s.context.smod, kgis_public_premise: s.context.kgis, premise_type: s.premiseType || null, hosting_status: s.hosting || null,
        covers_corridor_gap_km: rnd(s.covers.corridorKm, 2), covers_urban_cells: s.covers.urbanCells, covers_underserved_settlements: s.covers.settlements, intervention: s.intervention, highway_km: s.corridorKmAt, status: "model-selected candidate" } }));
    const units = M.b.districts.filter((d) => d.unit >= 0).map((d) => { const r = rows[d.unit], ui = d.unit;
      return { type: "Feature", geometry: { type: "Polygon", coordinates: d.rings },
        properties: { layer: "district_unit", census_2011_district: d.name, unit: r.name, unit_key: r.key, car_state: r.state.car.state, lev_state: r.state.lev.state,
          capacity_gap_car: r.capGap.car, capacity_band_car: r.measures ? r.measures.car.band : null, capacity_band_lev: r.measures ? r.measures.lev.band : null, demand_car_kwh_day: rnd(r.demand.car, 1), capacity_car_central_kwh_day: rnd(r.caps.central.car, 1), demand_to_capacity_car: r.ratio.car,
          shortage_car_central: r.shortage.car.byScenario.central, decision_car: r.shortage.car.decision, extra_car_chargers: r.addl.car,
          corridor_gap_km: rnd(out.corridorGap.unitKm[ui], 1), urban_gap_cells: out.urbanGap.unitGap[ui], planned_sites: out.planner.perUnit[ui].sites,
          planned_public_cost_inr_lakh: rnd(out.planner.perUnit[ui].cost, 2), status: "estimate (registering-office demand)" } }; });
    return { type: "FeatureCollection", name: "planevo_scenario", crs_note: "WGS84 (EPSG:4326) longitude, latitude; district rings simplified (Douglas-Peucker 0.004 deg)",
      vintage, parameters: state.params, features: [...units, ...sites] };
  }
  function exportGeoJSON() {
    const blob = new Blob([JSON.stringify(scenarioGeoJSON())], { type: "application/geo+json" });
    const a = el("a", { href: URL.createObjectURL(blob), download: "planevo-scenario.geojson" }); document.body.append(a); a.click(); a.remove();
  }
  function drawMap() { map.render({ view: state.view || "custom", out: state.out, cmp: state.cmpOut || baselineOut, metric: state.metric, layers: state.layers, selection: state.selection, params: state.params, edit: editMode && editMode.kind !== "locks" ? { ...editMode.pending, mode: editMode.mode } : null, lockEdit: editMode && editMode.kind === "locks" ? editMode.pending : null }); }
  function renderAll() {
    renderPhases(); renderImpactTiles(); renderDetail(); renderTabs(); renderPanels(); drawMap(); companionRuns();
    if (advanced.open) renderAdvanced(); else advBody.replaceChildren();
    root.dataset.ready = "true";
  }
  // test hooks (used by scripts/qa_scenario_workspace.mjs): read-only views of the live state
  root.__sw = { setMode, actFirst: () => actFirstRows({ out: state.out, params: state.params, M, today: TODAY_M }), setView, state, engine, scenarioGeoJSON, kpis: () => kpis(state.out), baseline: () => kpis(baselineOut), defaults, setParam, PD, metricSpec, map, selectUnit, handleSelect, M, sitesCSV, parsePlan, filteredSites, setEcon, assistant, decisionFile, compareMode, lookup };
  fillCompare(); syncMapControls();
  state.cmpOut = compareOut();
  const first = engine.run(state.params); // cold run of the restored scenario (cache is warm only if it equals the baseline)
  const reused = first.trace.every((t) => !t.recomputed);
  status.textContent = reused ? `Engine ready: ${first.trace.length} stages computed; the current scenario equals the baseline` : `Engine ready: baseline computed; restored scenario recomputed ${first.trace.filter((t) => t.recomputed).length} of ${first.trace.length} stages in ${fmt(first.ms, 0)} ms`;
  if (migrated.length) { status.textContent += `. Saved settings from an older version were translated: ${migrated.slice(0, 3).join(" ")}${migrated.length > 3 ? ` (${migrated.length - 3} more)` : ""}`; status.dataset.migrated = String(migrated.length); persist(); }
  state.out = first.out; state.outStamp = stampOf(state.params); state.lastTrace = `${first.trace.filter((t) => t.recomputed).length} stages computed in ${fmt(first.ms, 0)} ms`; busy.hidden = true;
  state.analyst = state.mode === "analyst";
  // ---- where the officer was, kept across a page reload in this tab (sessionStorage): open tab, planning view, table sorting and
  // filters, selected district, expanded map or dashboard, open side panel and the map's zoom and position. Settings, layers, metric
  // and plans are already kept in localStorage by persist(). Scroll position is restored by app.js once every section has loaded.
  const UI_STORE = "voltplan.ui.v1";
  const uiSaved = (() => { try { return JSON.parse(sessionStorage.getItem(UI_STORE) || "null") || {}; } catch { return {}; } })();
  const saveUi = () => { try { sessionStorage.setItem(UI_STORE, JSON.stringify({
    tab: state.tab, view: state.view || "custom", unitSort: state.unitSort, unitsAll: !!state.unitsAll, moneyMetric: state.moneyMetric, tableAll: !!state.tableAll, siteQ: state.siteQ, unitQ: state.unitQ,
    selUnit: state.selection && state.selection.type === "unit" ? state.selection.ui : null, mapExpanded: center.classList.contains("is-expanded"), impactExpanded: right.classList.contains("is-expanded"),
    panel: state.panel, mapView: map.drawn() ? map.view() : uiSaved.mapView || null })); } catch { /* storage blocked: nothing to restore */ } };
  addEventListener("pagehide", saveUi); addEventListener("beforeunload", saveUi); document.addEventListener("visibilitychange", () => { if (document.visibilityState === "hidden") saveUi(); });
  for (const k of ["tab", "unitSort", "moneyMetric"]) if (typeof uiSaved[k] === "string") state[k] = uiSaved[k];
  for (const k of ["unitsAll", "tableAll"]) if (typeof uiSaved[k] === "boolean") state[k] = uiSaved[k];
  for (const k of ["siteQ", "unitQ"]) if (uiSaved[k] && typeof uiSaved[k] === "object") state[k] = { ...state[k], ...uiSaved[k] };
  if (typeof uiSaved.view === "string" && VIEWS[uiSaved.view]) { state.view = uiSaved.view; viewSel.value = uiSaved.view; } // layers and metric are already restored: do not re-apply the preset
  if (Number.isInteger(uiSaved.selUnit) && uiSaved.selUnit >= 0 && uiSaved.selUnit < M.units.length) { state.selection = { type: "unit", ui: uiSaved.selUnit }; state.focus = uiSaved.selUnit; focusSel.value = String(uiSaved.selUnit); }
  if (uiSaved.mapExpanded) setExpanded(true); else if (uiSaved.impactExpanded) setImpactExpanded(true);
  if (uiSaved.mapView) map.setView(uiSaved.mapView); // applied when the map is first sized, instead of the whole-state fit
  renderAll(); renderDataQuality();
  if (["plans", "history", "assistant"].includes(uiSaved.panel)) togglePanel(uiSaved.panel);
  // 01 Overview reads the baseline snapshot from this engine (no second engine instance)
  const b0 = baselineOut, fleetNow = b0.fleet.nowFleet.reduce((a, x) => a + x, 0);
  document.dispatchEvent(new CustomEvent("ev:workspace-ready", { detail: {
    registrationsThrough: bundle.as_of.registrations_through, configHash: bundle.provenance.config_sha256.slice(0, 10),
    snapshot: { fleetNow, listedSites: b0.supply.pub.length, carSites: b0.supply.car.length, dcSites: b0.supply.dc.length, corridorCompliance: b0.corridorGap.compliant, corridorKm: b0.corridorGap.totKm,
      spacingKm: defaults["norm.spacing"], normSites: b0.statewide.norm, corridorSites: b0.statewide.corridorSites, urbanSites: b0.statewide.urbanSites, peopleBeyondShare: b0.access.popShare, accessKm: defaults["access.threshold"] },
    alerts: [`Listed is not operational: no source records operating status for individual sites.`,
      `The registration forecast is validated to 12 months (to ${M.pathMonths[11] || "the 12th forecast month"}); later horizons are scenarios, and the private-car and e-auto paths in them are provisional (independent validation pending).`,
      "Practical charging capacity is modelled and unvalidated: no session, queue or per-charger energy data exist.",
      "Planner backtest: the pre-registered holdout test was not met. The figure is in Advanced validation.",
      "Light-EV supply is incomplete and its ratings have no stated unit: no light-EV requirement is shown."],
    mapSnapshot: () => { if (!map.drawn()) return null; try { return mapRoot.querySelector("canvas").toDataURL("image/png"); } catch { return null; } } } })); // null until the map's first resize and paint
}
