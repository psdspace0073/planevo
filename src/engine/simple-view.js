// One scenario, three ways in: the Simple view, the Analyst view and the assistant all edit the same engine parameters.
// This module is the only place that says which parameters a Simple card stands for. Pure functions, no DOM.
export const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);

// Named priorities. Each fixes the same parameters, so switching between them never leaves a stray weight behind.
const W = (c, u, s, k, mode, equity) => ({ "plan.mode": mode, "plan.equity": equity, "plan.wCorridor": c, "plan.wUrban": u, "plan.wSettlement": s, "plan.wCapacity": k });
export const PRIORITIES = {
  // Planning priority (P57-P58): three positions of one scale, each a tested engine setting. Keys kept for saved plans and the assistant.
  value: { label: "Efficiency", hint: "Most EV demand served per rupee (Efficiency objective, equity priority 0%)", set: W(1, 1, 1, 0, "efficiency", 0) },
  balanced: { label: "Balanced", hint: "Half the settlement weight goes to under-served places (Efficiency objective, equity priority 50%)", set: W(1, 1, 1, 0, "efficiency", 50) },
  fair: { label: "Equity", hint: "Under-served places first, whatever the EV count (Equity objective)", set: W(1, 1, 1, 0, "equity", 0) },
  highway: { label: "Highways first", hint: "Highway gaps count three times as much", set: W(3, 1, 1, 0, "efficiency", 0) },
  capacity: { label: "Where chargers run short", hint: "Car capacity shortfall counts as much as coverage", set: W(1, 1, 1, 1, "efficiency", 0) },
};
export const SITE_RULES = {
  any: { label: "Any premise open to the public", set: { "land.screen": "off" } },
  public: { label: "Public land or premises only", set: { "land.screen": "public" } },
};
export const GOAL_LABELS = { people: "of people", settlements: "of settlements", highway: "of highway length", town: "of town squares" };
// every parameter a Simple card can show; anything else that differs from the default is an advanced setting
export const SIMPLE_PARAMS = ["plan.area", "plan.town", "plan.corridor", "plan.budget", "plan.budgetEntered", "plan.siteTarget", "plan.goal", "plan.mode", "plan.equity", "plan.wCorridor", "plan.wUrban", "plan.wSettlement", "plan.wCapacity", "plan.floor",
  "demand.horizon", "land.screen", "plan.interventions"];

/** ESCOM areas as groups of district units, from the S68 ESCOM section of every mapped premises (candidates).
 *  A unit joins the ESCOM that holds most of its premises; share = premises inside that ESCOM / premises with a section.
 *  CESC sections are not held, so CESC is not offered (its districts have no section at all). */
const AREAS = new WeakMap();
export function escomAreas(M) {
  if (AREAS.has(M)) return AREAS.get(M);
  const by = new Map();
  for (const c of M.cands) { if (c.unit < 0 || !c.escom) continue; const m = by.get(c.unit) || new Map(); m.set(c.escom, (m.get(c.escom) || 0) + 1); by.set(c.unit, m); }
  const out = {};
  for (const [u, m] of by) { const [e, n] = [...m].sort((a, b) => b[1] - a[1] || (a[0] < b[0] ? -1 : 1))[0], tot = [...m.values()].reduce((a, b) => a + b, 0);
    const o = (out[e] ||= { escom: e, units: [], inside: 0, labelled: 0 }); o.units.push(M.units[u].key); o.inside += n; o.labelled += tot; }
  for (const o of Object.values(out)) { o.units.sort(); o.share = o.inside / o.labelled; }
  AREAS.set(M, out); return out;
}
export const escomOf = (areas, keys) => (keys.length ? Object.values(areas).find((a) => same(a.units, [...keys].sort())) : null) || null;
const match = (table, p) => Object.keys(table).find((k) => Object.entries(table[k].set).every(([id, v]) => same(p[id], v))) || "custom";

/** What the five Simple cards show. "custom" = set in the Analyst view to something no card option describes. */
export function toSimple(p, areas = null) {
  return { area: p["plan.corridor"] ? "highway" : p["plan.town"] ? "town" : areas && escomOf(areas, p["plan.area"]) ? "escom" : p["plan.area"].length ? "districts" : "state", limit: p["plan.goal"] ? "goal" : p["plan.siteTarget"] ? "sites" : "budget",
    priority: match(PRIORITIES, p), siteRules: match(SITE_RULES, p), horizon: p["demand.horizon"] };
}
/** Parameter changes for switching what limits the plan. The budget is never cleared: it returns when the limit is budget again. */
export function limitPatch(kind, value) {
  if (kind === "budget") return { "plan.siteTarget": null, "plan.goal": null, ...(value === undefined ? {} : { "plan.budget": value }) };
  if (kind === "sites") return { "plan.siteTarget": value, "plan.goal": null };
  return { "plan.siteTarget": null, "plan.goal": value };
}
/** Settings that differ from the default and have no Simple card: kept, listed, never dropped. */
export function advancedKept(p, defaults, PARAMS) {
  const s = toSimple(p), custom = new Set([...(s.priority === "custom" ? Object.keys(PRIORITIES.value.set) : []), ...(s.siteRules === "custom" ? ["land.screen"] : [])]);
  return PARAMS.filter((d) => !d.retired && !same(p[d.id], defaults[d.id]) && (!SIMPLE_PARAMS.includes(d.id) || custom.has(d.id))).map((d) => d.id);
}

/** A select that also takes an entered value (d.custom): a number in range on the step grid. */
export const customOk = (d, v) => !!d.custom && typeof v === "number" && Number.isFinite(v) && v >= d.custom.min && v <= d.custom.max && Math.abs(v / d.custom.step - Math.round(v / d.custom.step)) < 1e-9;
/** Validate proposed parameter changes against the engine's own definitions. Nothing is clamped or guessed: a bad value is refused. */
export function validateChanges(changes, PARAMS, M) {
  const errors = [], PD = new Map(PARAMS.map((d) => [d.id, d])), unit = (k) => M.unitIndex.has(k);
  for (const [id, v] of Object.entries(changes)) {
    const d = PD.get(id), bad = (why) => errors.push({ id, why });
    if (!d) { bad("no such planning setting"); continue; }
    if (d.retired) { if (!same(v, d.def)) bad("is retired and cannot be changed"); continue; }
    if (d.type === "range" || d.type === "number") { if (v === null ? d.def !== null : typeof v !== "number" || !Number.isFinite(v)) bad("needs a number"); else if (v !== null && (v < d.min || v > d.max) && !customOk(d, v)) bad(`must be between ${d.min} and ${d.max}`); else if (v !== null && id === "plan.siteTarget" && !Number.isInteger(v)) bad("needs a whole number"); }
    else if (d.type === "select") { if (!d.options.some((o) => same(o[0], v)) && !customOk(d, v)) bad(d.custom ? `is not one of the options or a value from ${d.custom.min} to ${d.custom.max} ${d.custom.unit}` : "is not one of the options"); }
    else if (d.type === "toggle") { if (typeof v !== "boolean") bad("is on or off"); }
    else if (d.type === "multi") { if (!Array.isArray(v) || v.some((x) => !d.options.some((o) => o[0] === x))) bad("has an unknown option"); else if (d.nonEmpty && !v.length) bad("needs at least one option"); }
    else if (d.type === "units") { if (!Array.isArray(v) || v.some((k) => !unit(k)) || new Set(v).size !== v.length) bad("has an unknown district unit"); }
    else if (d.type === "town") { if (v !== null && !(typeof v === "string" && M.towns && M.towns.has(v))) bad("is not a town (urban local body) in the data"); }
    else if (d.type === "levels") { if (!v || typeof v !== "object" || Array.isArray(v) || Object.entries(v).some(([k, x]) => !PD.get("demand.segments").options.some((o) => o[0] === k) || !["low", "base", "high"].includes(x))) bad("needs a vehicle category and low, base or high"); }
    else if (d.type === "goal") { if (v !== null && !(v && GOAL_LABELS[v.metric] && v.share > 0 && v.share <= 1)) bad("needs a measure and a share up to 100%"); }
    else if (d.type === "corridor") { if (v !== null && !(v && (M.b.corridors || []).includes(v.name) && ["each", "either"].includes(v.directions))) bad("is not a highway in the data"); }
    else if (d.type === "unitcaps") { if (!v || typeof v !== "object" || Object.entries(v).some(([k, x]) => !unit(k) || !(x >= 0))) bad("has an unknown district unit or amount"); }
    else if (d.type === "locks") { if (!v || [v.locked, v.excluded].some((l) => !Array.isArray(l) || l.some((x) => !M.itemIndex.has(x)))) bad("has an unknown site"); }
    else bad("cannot be set this way; use the Analyst view");
  }
  return errors;
}

// ---- forecast reliability per planning horizon (outputs/web/horizon_validation.json, built from the rolling-origin backtest)
const monthsAfter = (a, b) => (+b.slice(0, 4) - +a.slice(0, 4)) * 12 + (+b.slice(5, 7) - +a.slice(5, 7));
const pct = (x) => `${(100 * x).toFixed(1)}%`;
export const HORIZON_STATUS = { validated: "validated", indicative: "indicative only (few held-out origins)", outside: "outside the accuracy rule", insufficient: "not enough validation data", unvalidated: "not validated" };
/** Status of a horizon month, or null when the validation file is not loaded. A star marks anything not validated. */
export function horizonReliability(hv, observedEnd, month) {
  if (!hv) return null;
  const h = monthsAfter(observedEnd, month), r = hv.rows.find((x) => x.h === h) || { h, status: "unvalidated", test: null, all: null, car_private_beats_m0: null };
  return { ...r, star: r.status !== "validated", stale: hv.data_last_month !== observedEnd };
}
export const horizonLabel = (label, r) => (r && r.star ? `${label} ★` : label);
export function horizonNote(r, hv) {
  if (!r) return "Forecast reliability is not available in this copy.";
  const head = `${r.h} months after the last observed month: ${HORIZON_STATUS[r.status]}.`;
  const score = r.test ? ` Statewide error (WAPE) ${pct(r.test.wape)} on ${r.test.origins} held-out origins, against ${pct(r.test.m0_wape)} for repeating last year; bias ${pct(r.test.bias)}.`
    : r.all ? ` Only ${r.all.origins} origin${r.all.origins === 1 ? "" : "s"} inside the model-selection window could be scored (WAPE ${pct(r.all.wape)}): not an independent test.` : " No backtest can score this horizon.";
  const car = r.car_private_beats_m0 === false ? " Private cars do worse than repeating last year at this horizon." : "";
  return `★ marks a horizon that is not validated. ${head}${score}${car} Rule: the forecast must beat repeating last year on WAPE; no absolute WAPE limit exists. Validated needs at least ${hv.min_test_origins} held-out origins. Exploratory horizons stay available; treat their results as scenarios.${r.stale ? ` The validation was run on data to ${hv.data_last_month}.` : ""}`;
}

// ---- settings saved before Portions 5-6 changed the parameter list
/** Translate retired settings where the meaning carries over; otherwise drop them and say so. Never guesses a value. */
export function migrateParams(p) {
  const out = { ...p }, notes = [], drop = (k, why) => { if (k in out) { if (why) notes.push(why); delete out[k]; } };
  if ("supply.grades" in out || "supply.restricted" in out) {
    const g = out["supply.grades"], r = out["supply.restricted"] === true;
    if (!("supply.include" in out)) {
      out["supply.include"] = [...(g === "AB" ? ["bee"] : ["bee", "crowd"]), ...(r ? ["private"] : [])];
      if (g === "AB") notes.push("'Grades A + B' became 'B: BEE-listed'; the few sites listed by both crowd maps but not BEE drop out.");
      if (g === "A") notes.push("'Grade A only' has no equivalent in 'Chargers Included in Count'; B + C is used (the Decision file still tests grade A).");
    }
    drop("supply.grades"); drop("supply.restricted");
  }
  const ed = out["supply.edits"];
  if (!("supply.editsOn" in out) && ed && [ed.removed, ed.upgraded, ed.added, ed.points, ed.modified].some((l) => Array.isArray(l) && l.length)) out["supply.editsOn"] = true; // edits made before the switch existed stay in force
  // Portion 6: one supply-confidence control; layered capacity model only; queue limit as a percentage
  const SERVICE = { low: 0.2, base: 0.3, high: 0.5 }; // energy.capacity_model.service_wait_probability (Strict / Base / Tolerant)
  if (typeof out["cap.service"] === "string" && out["cap.service"] in SERVICE) out["cap.service"] = SERVICE[out["cap.service"]];
  const av = out["cap.availability"];
  drop("cap.availability", av !== undefined && av !== "scenario" ? `The separate availability choice '${av}' was dropped: availability now follows Charging Supply Confidence.` : null);
  if (out["cap.model"] !== undefined && out["cap.model"] !== "layered") { notes.push("The previous capacity model is retired; the layered model is used."); out["cap.model"] = "layered"; } // retired keys stay at their defaults
  const ws = out["supply.workingShare"];
  drop("supply.workingShare", ws !== null && ws !== undefined && ws !== "" ? `The entered working share ${ws} was dropped: the supply evidence set now supplies it.` : null);
  // Portion 8: the single K-GIS premise type became three (planner.premise_types.legacy_keys)
  const kinds = out["plan.kinds"];
  if (Array.isArray(kinds) && kinds.includes("kgis_public")) { out["plan.kinds"] = [...new Set(kinds.flatMap((k) => (k === "kgis_public" ? ["kgis_bus", "rail_metro", "depot"] : [k])))]; notes.push("'K-GIS public transport premises' became three types: bus terminals, railway and metro stations, depots and truck terminals. All three are kept."); }
  return { params: out, notes };
}

// ---------------- Officer questions (OFFICER_QUESTIONS_AND_PRODUCT_GAPS.md section 3, statuses as in P1_P2_TRACEABILITY.md),
// grouped by the stage of planning the officer is in. The planning assistant lists them when it opens. Each question does one of:
//   show:    opens the view that answers it (a map view, a tab, a Financial plan or Decision file section, a phase, Lookup, Evidence);
//   explain: answers from engine output only (assistant-core explain(), no language model);
//   ask:     puts a request in the box for the officer to edit and send (the model proposes settings, the officer confirms);
//   blocked: says why it cannot be answered (the data are not held). Nothing here invents an answer.
// note(ctx) adds one line from the current engine output where that is the answer itself; ctx = { out, params, M, fmt }.
export const QUESTION_STAGES = [["plan", "Making and comparing a plan"], ["geo", "Studying the geography"], ["money", "Financial planning and viability"], ["deliver", "Phasing, implementation and feasibility"]];
const Q = (id, stage, p, q, act) => ({ id, stage, p, q, ...act });
const km = (ctx, v) => `${ctx.fmt(v)} km`;
const crore = (ctx, v) => `₹${ctx.fmt(v / 100, 1)} crore`;
export const OFFICER_QUESTIONS = [
  // 1. making and comparing a plan
  Q("D1", "plan", 1, "With a budget for an area, which sites, and what do we gain?", { ask: "Plan ₹50 crore across Mysuru and Mandya" }),
  Q("D2", "plan", 1, "Which sites, if only a fixed number can be built?", { ask: "Find the best 100 sites in Karnataka" }),
  Q("C1", "plan", 1, "How many new car-capable sites does Karnataka need?", { show: { glance: true }, note: ({ out, fmt, params }) => `${fmt(out.statewide.norm)} more sites by the coverage norms (${fmt(out.statewide.corridorSites)} for highways, ${fmt(out.statewide.urbanSites)} for towns) and about ${fmt(out.statewide.energyCar)} extra fast chargers for car demand at ${params["demand.horizon"]}. Modelled; later horizons are scenarios.` }),
  Q("C5", "plan", 1, "Does the announced 1,250 stations meet the need, and where would they go?", { ask: "Find the best 1,250 sites in Karnataka", note: ({ out, fmt }) => `The coverage norms imply ${fmt(out.statewide.norm)} more sites; the announcement (S58) is 1,250 stations, announced only.` }),
  Q("C2", "plan", 1, "What is the need under low, central and high EV growth?", { show: { phase: 2 } }),
  Q("D3", "plan", 1, "Every district unit must get at least a few sites: what does that cost?", { ask: "Give every district unit at least 5 new sites", note: () => "After it runs, the Decision file's \"What each rule costs\" prices the minimum." }),
  Q("D6", "plan", 1, "Why were these sites selected?", { explain: "why" }),
  Q("D8", "plan", 1, "Which sites are chosen whatever the assumptions?", { show: { tab: "decision", df: "robust" } }),
  Q("E2", "plan", 1, "If the budget changes, which sites drop out or come in?", { ask: "What happens if the budget is cut to ₹40 crore?" }),
  Q("F1", "plan", 1, "Best value against a fair spread: what does each district gain or lose?", { ask: "Compare this plan with a fair-spread plan" }),
  Q("F2", "plan", 1, "Why does one district get more than another, or nothing?", { show: { tab: "budget" }, note: () => "District budget shows each unit's sites, spend and what they achieve. A written reason per district is not produced." }),
  Q("J1", "plan", 1, "How good is a list of sites someone has proposed, and does it duplicate listed chargers?", { show: { tab: "decision", df: "review" } }),
  Q("K1", "plan", 1, "Which numbers are observed, which estimated, which assumed?", { explain: "confidence" }),
  Q("K2", "plan", 1, "Which assumption, if wrong, would change this plan?", { show: { tab: "decision", df: "changes" } }),
  Q("C3", "plan", 2, "How much of the need comes from norms and how much from demand?", { show: { glance: true }, note: ({ out, fmt }) => `Norms: ${fmt(out.statewide.corridorSites)} highway + ${fmt(out.statewide.urbanSites)} town sites. Energy demand: about ${fmt(out.statewide.energyCar)} extra car chargers.` }),
  Q("D7", "plan", 2, "Upgrade listed sites or build new ones?", { show: { tab: "interventions" } }),
  Q("D10", "plan", 2, "Plan one highway, with sites in both directions", { ask: "Find 10 sites along Bengaluru–Mysuru" }),
  Q("J2", "plan", 2, "Would a requested site rank, and what would it displace?", { show: { tab: "decision", df: "review" } }),
  Q("K4", "plan", 3, "Did the planner work in the past (backtest)?", { show: { advanced: true }, note: () => "No: the pre-registered recall test was not met. The figures are under Advanced validation." }),
  Q("C6", "plan", 2, "How many two- and three-wheeler chargers are needed?", { blocked: "Listed light-EV chargers cannot carry the modelled demand even at 24 hours a day, so no light-EV build number is shown." }),
  // 2. studying the geography
  Q("B1", "geo", 1, "Which district units need action first, and why?", { show: { view: "priority" }, note: (ctx) => actLine(ctx) }),
  Q("B4", "geo", 1, "Which units run short first, and when must we sanction?", { show: { view: "priority" }, note: () => "The map is coloured by planning date (shortage month − lead time); the District units table lists each unit's shortage and planning dates." }),
  Q("B2", "geo", 1, "Which highway stretches have no fast charger within the spacing norm?", { show: { view: "highway" }, note: (ctx) => `${km(ctx, ctx.out.corridorGap.gapKm)} of ${km(ctx, ctx.out.corridorGap.totKm)} of NH/SH lie beyond the ${ctx.params["norm.spacing"]} km spacing; the Highways view lists the stretches by road.` }),
  Q("A6", "geo", 1, "How many people are far from a car charger?", { show: { view: "access" }, note: ({ out, params, fmt }) => `About ${fmt(out.impact.coverage.people.beyond / 1e5, 1)} lakh people live more than ${params["access.threshold"]} km from a listed car charger (estimate); this plan brings ${fmt(out.impact.coverage.people.reached / 1e5, 1)} lakh within reach.` }),
  Q("A1", "geo", 1, "How many chargers and EVs does a district, town or place have?", { show: { lookup: true } }),
  Q("A2", "geo", 1, "Which official charger count do I quote?", { show: { evidence: "#charger-counts" } }),
  Q("B3", "geo", 2, "Which towns have 1 km squares with no charger?", { show: { view: "towns" }, note: ({ out, fmt }) => `${fmt(out.urbanGap.gaps.length)} of ${fmt(out.urbanGap.urban.length)} town squares have no listed charger.` }),
  Q("B6", "geo", 2, "Which industrial estates and transport hubs lack nearby charging?", { show: { view: "hubs" }, note: () => "Shown on the map against listed chargers. A ranked list of hubs without a charger is not produced." }),
  Q("B7", "geo", 3, "Where does a single charger serve a whole town?", { show: { view: "single" } }),
  Q("A4", "geo", 2, "How do districts compare on EV demand against charging capacity?", { show: { tab: "units" } }),
  Q("B5", "geo", 2, "Where will the private sector build anyway?", { blocked: "No operator pipelines or dated listing snapshots are held." }),
  Q("D11", "geo", 2, "Which sites fall in a constituency or taluk?", { blocked: "No EV data exist by constituency, and taluk boundaries are not held." }),
  // 3. financial planning and viability
  Q("E4", "money", 1, "What do the central scheme, other public funds and operators pay?", { show: { tab: "finance", fp: "funding" } }),
  Q("I1", "money", 1, "What does a site cost, in total and for the grid connection?", { show: { tab: "finance", fp: "costs" } }),
  Q("E1", "money", 1, "What does each extra ₹25 crore buy?", { show: { tab: "finance", fp: "comparison" } }),
  Q("E3", "money", 1, "What is the least money to reach a coverage goal?", { ask: "Cover 60% of settlements at the least cost" }),
  Q("D4", "money", 1, "How is the money split across districts, and can a district be capped?", { show: { tab: "finance", fp: "geography" } }),
  Q("C4", "money", 1, "What would the whole requirement cost?", { ask: "Find the best 1,942 sites in Karnataka", askOf: ({ out }) => `Find the best ${out.statewide.norm} sites in Karnataka` }),
  Q("E5", "money", 2, "Is the 20% cap on Category A subsidy respected?", { show: { tab: "finance", fp: "funding" }, note: ({ out, params, fmt }) => `Category A takes ${fmt(100 * out.planner.measures.catAShare, 1)}% of the subsidy (cap ${fmt(100 * params["plan.catACap"])}%).` }),
  Q("E6", "money", 2, "What is the cost per person reached?", { show: { tab: "budget" }, note: ({ out, fmt }) => (out.planner.measures.peopleReached > 0 ? `About ₹${fmt((out.planner.totalPublic * 1e5) / out.planner.measures.peopleReached)} of public money per person newly within reach (people are an estimate).` : "This plan brings no one newly within reach.") }),
  Q("I3", "money", 2, "Which sites may need operating support (low expected use)?", { show: { phase: 4 }, note: () => "Phase 4's operator economics is illustrative: expected use is by district unit, not per site." }),
  Q("I2", "money", 2, "What are a site's use, revenue and payback?", { blocked: "No session, energy or revenue data per site are held. Phase 4's calculator is illustrative only." }),
  // 4. phasing, implementation and feasibility
  Q("H3", "deliver", 1, "Which district units must decide now?", { show: { view: "priority" }, note: (ctx) => actLine(ctx) }),
  Q("H2", "deliver", 1, "Can sites be ready before the scheme deadline?", { show: { phase: 5 }, note: ({ params }) => `Sites sanctioned now are assumed ready after ${params["delivery.lead"]} months${params["delivery.gridDelay"] ? ` plus ${params["delivery.gridDelay"]} months of grid delay` : ""} (provisional). The scheme's closing date is not verified in the data held.` }),
  Q("G2", "deliver", 1, "Which sites go to each ESCOM for a feasibility check?", { show: { tab: "decision", df: "packets" } }),
  Q("G3", "deliver", 1, "Which sites need consent from each land-owning agency?", { show: { tab: "decision", df: "packets" } }),
  Q("G1", "deliver", 1, "Which planned sites are near a substation?", { show: { view: "feasibility" }, note: () => "Distance to a substation is not spare capacity." }),
  Q("G4", "deliver", 1, "Which sites have the fewest known constraints, to do first?", { show: { tab: "sites" } }),
  Q("G7", "deliver", 2, "How long will a grid connection take?", { show: { phase: 5 }, note: () => "Only legal maxima are held (KERC SoP 2022), not observed connection times." }),
  Q("K3", "deliver", 2, "Which data request would improve the plan most?", { show: { tab: "decision", df: "info" } }),
  Q("H1", "deliver", 1, "Which sites in which financial year?", { blocked: "No year-by-year phasing is produced. Planning dates by district unit are in \"Act first\"." }),
  Q("H4", "deliver", 1, "What has been sanctioned, tendered or commissioned?", { blocked: "No project milestone records are held." }),
  Q("G5", "deliver", 1, "Is there spare grid capacity at a site?", { blocked: "No ESCOM loading or headroom data are held." }),
  Q("G6", "deliver", 1, "Is the land legally available?", { blocked: "No title or encumbrance records are held." }),
  Q("G8", "deliver", 1, "Is a site already sanctioned under another scheme?", { blocked: "No list of sanctioned sites is held." }),
];
// the B1/H3 answer line: the same ranking as the workspace's "Act first" panel (rows = actFirstRows(...), passed in as ctx.act)
function actLine({ act, fmt }) {
  if (!act) return null; const due = act.filter((r) => r.due);
  return due.length ? `${fmt(due.length)} of ${fmt(act.length)} district units must decide now, most urgent first: ${due.slice(0, 5).map((r) => r.name).join(", ")}${due.length > 5 ? " …" : ""}.` : "No district unit has reached its planning date.";
}
// stage order: P1 first, then P2 and P3, answerable before blocked
export const questionsFor = (stage) => OFFICER_QUESTIONS.filter((x) => x.stage === stage).sort((a, z) => !!a.blocked - !!z.blocked || a.p - z.p);
