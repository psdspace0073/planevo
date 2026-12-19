// NUMBERS AT A GLANCE: the officer-facing dashboard that replaced the six Impact tiles (T1-T6).
// Reads engine outputs only (out.planner, out.impact, out.trajectory, out.shortage, out.statewide, out.supply) and the
// budget reruns the workspace runs through the same engine. The only arithmetic here is presentation: unit conversion,
// differences and shares of engine numbers, and the month interpolation already used by impactFacts().
// What leads depends on the planning intent read from the scenario's own settings (no separate intent system):
//   goal / site target · area, highway or town · an entered budget · changed demand settings · otherwise the infrastructure gap.
import { impactFacts, monthAdd } from "./impact-tiles.js";
import { icon } from "../icons.js";
// design system p.07 icons for the cards (by key) and charts (by id)
const KPI_ICON = { gap: "charger", moreBudget: "rupee", listed: "charger", required: "site", shortage: "alerts", priority: "decision", scope: "map", people: "crosshair", highway: "e4w", uncovered: "crosshair", fleet: "e2w", demandH: "charger", capacityH: "grid", goal: "decision" };
const CHART_ICON = { demand: "charger", fleet: "e4w", sites: "site", coverage: "crosshair", districts: "decision", money: "rupee" };

const NS = "http://www.w3.org/2000/svg";
const MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const mIdx = (m) => +m.slice(0, 4) * 12 + (+m.slice(5, 7) - 1);
const ok = (v) => v !== null && v !== undefined && Number.isFinite(v);
const fmt = (v, d = 0) => (ok(v) ? v.toLocaleString("en-IN", { maximumFractionDigits: d, minimumFractionDigits: d }) : "not available");
const mon = (m) => (m && /^\d{4}-\d{2}$/.test(m) ? `${MON[+m.slice(5, 7) - 1]} ${m.slice(0, 4)}` : m || "—");
const money = (l) => (!ok(l) ? "not available" : Math.abs(l) >= 100 ? `₹${fmt(l / 100, Math.abs(l) >= 10000 ? 0 : 1)} crore` : `₹${fmt(l, 1)} lakh`);
const count = (n) => (!ok(n) ? "not available" : Math.abs(n) >= 1e7 ? `${fmt(n / 1e7, 2)} crore` : Math.abs(n) >= 1e5 ? `${fmt(n / 1e5, 1)} lakh` : fmt(n));
const pct = (v, d = 0) => (ok(v) ? `${fmt(100 * v, d)}%` : "not available");
const kwh = (v) => (ok(v) ? `${fmt(v / 1000, v >= 1e5 ? 0 : 1)}k kWh/day` : "not available");
const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);

function el(tag, attrs = {}, ...kids) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) { if (v === undefined || v === null || v === false) continue; if (k === "class") e.className = v; else if (k === "text") e.textContent = v; else if (k.startsWith("on")) e.addEventListener(k.slice(2), v); else e.setAttribute(k, v === true ? "" : v); }
  for (const c of kids.flat()) if (c !== null && c !== undefined && c !== false) e.append(c instanceof Node ? c : document.createTextNode(String(c)));
  return e;
}
const svg = (tag, attrs = {}, text) => { const e = document.createElementNS(NS, tag); for (const [k, v] of Object.entries(attrs)) if (v !== undefined && v !== null) e.setAttribute(k, v); if (text !== undefined) e.textContent = text; return e; };
const table = (heads, rows) => el("div", { class: "sw-table-wrap" }, el("table", { class: "sw-table" }, el("thead", {}, el("tr", {}, heads.map((h) => el("th", { scope: "col", text: h })))), el("tbody", {}, rows.map((r) => el("tr", {}, r.map((c) => el("td", {}, c)))))));

// what kind of number it is: never shown as something it is not
const KIND = { observed: "Observed", listed: "Listed", forecast: "Forecast", modelled: "Modelled", planned: "Planned · not approved", assumption: "Assumption", estimate: "Estimate", target: "Your setting" };
const tag = (kind) => el("span", { class: `gl-kind gl-kind-${kind}`, text: KIND[kind] });

// ---------------- the numbers, from engine outputs (run for the scenario and, for deltas, the comparison)
function facts(out, ctx) {
  const p = ctx.params, f = impactFacts({ ...ctx, out }), tr = out.trajectory, im = out.impact, pl = out.planner, m = pl.measures, cv = im.coverage, hz = p["demand.horizon"];
  const ptH = tr.points.find((x) => x.month === hz) || tr.points.at(-1), plH = im.planned.find((x) => x.month === ptH.month) || im.planned.at(-1);
  const fcH = tr.fleet.forecast.find((x) => x.month === ptH.month) || tr.fleet.forecast.at(-1), fleetH = fcH.chosen.car + fcH.chosen.lev + fcH.chosen.depot;
  // the gap left is read where the selected sites exist: the horizon if they are built by then, else the first engine point after completion
  const built = mIdx(ptH.month) >= mIdx(f.commission), ptG = built ? ptH : tr.points.find((x) => mIdx(x.month) >= mIdx(f.commission)) || tr.points.at(-1), plG = im.planned.find((x) => x.month === ptG.month) || im.planned.at(-1);
  const gapH = ptG.demand - plG.withPlan; // modelled, statewide pooled
  return { f, hz: ptH.month, ptH, plH, builtByHz: built, gapAt: ptG.month, fleetH, carsH: fcH.chosen.car, fleetLo: fcH.p10.car + fcH.p10.lev + fcH.p10.depot, fleetHi: fcH.p90.car + fcH.p90.lev + fcH.p90.depot,
    gapH, gunsH: gapH > 0 && ptG.cNew > 0 ? Math.ceil(gapH / ptG.cNew) : 0, gapDemand: ptG.demand, gapCap: plG.withPlan, unitsShortBefore: ptG.unitsShort, unitsShortAfter: plG.unitsShortAfter,
    sites: m.sites, upgrades: m.upgrades, backups: pl.redundancy.count, newSites: pl.newSites.count - m.upgrades, publicL: pl.totalPublic, operatorL: m.operatorShare,
    totalL: m.totalProjectCost + pl.verification.cost, verifyL: pl.verification.cost, listed: out.supply.car.length, listedDc: out.supply.dc.length, required: out.statewide.norm,
    extraChargers: out.statewide.energyCar, people: m.peopleReached, settlements: m.settlementsReached, peopleLeft: cv.people.beyondAfterUpperBound,
    hwyClosed: cv.highway.gapKm > 0 ? cv.highway.closedKm / cv.highway.gapKm : null, hwyLeftKm: cv.highway.gapKm - cv.highway.closedKm, townLeft: cv.town.gaps - cv.town.covered, cv };
}

// ---------------- planning intent, from the settings the officer has changed
// the intent of the setting changed last leads when several are active (the officer's current question)
const intentOf = (id) => (!id ? null : /^plan\.(goal|siteTarget)$/.test(id) ? "goal" : /^plan\.(area|corridor|town)$/.test(id) ? "geo" : /^plan\.budget/.test(id) ? "budget" : /^(demand|forecast)\./.test(id) ? "demand" : /^(supply|cap|tech|norm|delivery|states)\./.test(id) ? "gap" : null);
export function orderedIntent(p, d, lastId) { const list = planningIntent(p, d), lead = intentOf(lastId); return lead && list.includes(lead) ? [lead, ...list.filter((x) => x !== lead)] : list; }
export function planningIntent(p, d) {
  const changed = (pre) => Object.keys(p).some((k) => pre.some((x) => k.startsWith(x)) && !same(p[k], d[k]));
  const area = (p["plan.area"] || []).length > 0, geo = area || !!p["plan.corridor"] || !!p["plan.town"];
  const goal = !!p["plan.goal"] || !!p["plan.siteTarget"];
  const list = [];
  if (goal) list.push("goal");
  if (geo) list.push("geo");
  if (p["plan.budgetEntered"] && !goal) list.push("budget");
  if (changed(["demand.", "forecast."])) list.push("demand");
  if (!list.length || changed(["supply.", "cap.", "tech.", "norm.", "delivery.", "states."])) list.push("gap");
  return list;
}
const INTENT_LABEL = { goal: "Target or coverage goal", geo: "Area, highway or town", budget: "Budget", demand: "EV demand", gap: "Infrastructure gap" };
const ORDER = {
  budget: ["investment", "public", "operator", "sites", "completion", "verdict", "remaining", "moreBudget"],
  gap: ["listed", "required", "sites", "shortage", "completion", "verdict", "remaining", "priority"],
  geo: ["scope", "sites", "people", "highway", "uncovered", "priority", "public", "completion"],
  demand: ["fleet", "demandH", "capacityH", "shortage", "remaining", "verdict", "completion", "sites"],
  goal: ["goal", "sites", "public", "completion", "verdict", "people", "remaining", "investment"],
};
function pickKpis(intents) { // round-robin over the active intents so each leads with its most important numbers
  const lists = intents.map((i) => ORDER[i]), out = [];
  for (let r = 0; out.length < 8 && r < 8; r++) for (const l of lists) { const k = l[r]; if (k && !out.includes(k) && out.length < 8) out.push(k); }
  return out;
}

// ---------------- KPI cards
function kpiDefs(ctx, F, C) {
  const { out, params: p } = ctx, f = F.f, pl = out.planner, lead = f.lead, hzQ = p["demand.quantile"].toUpperCase();
  const delta = (a, b, fmtFn, goodUp) => { if (!C || !ok(a) || !ok(b) || Math.abs(a - b) < 1e-9) return null; const up = a > b; return { text: `${up ? "▲" : "▼"} ${fmtFn(Math.abs(a - b))} vs comparison`, cls: goodUp === null ? "" : up === goodUp ? "is-good" : "is-bad" }; };
  const short = f.ratioAtCommission !== null && f.ratioAtCommission >= 1;
  const scopeName = out.corridorPlan ? `${out.corridorPlan.name}: ${out.corridorPlan.start} to ${out.corridorPlan.end}` : p["plan.town"] ? `${p["plan.town"]} (town)` : (p["plan.area"] || []).length ? `${p["plan.area"].length} district unit${p["plan.area"].length === 1 ? "" : "s"}` : "All Karnataka";
  const areaNames = (p["plan.area"] || []).map((k) => (ctx.M.units.find((u) => u.key === k) || { name: k }).name);
  const pr = priorityRows(ctx).slice(0, 3);
  const rr = (ctx.reruns || []).filter((r) => r.budget > p["plan.budget"]).sort((a, b) => a.budget - b.budget)[0];
  const goal = pl.goal;
  return {
    verdict: { title: "Capacity when chargers arrive", value: f.ratioAtCommission === null ? "not available" : short ? "Insufficient" : "Sufficient", tone: f.ratioAtCommission === null ? null : short ? "bad" : "good", kind: "modelled",
      sub: f.ratioAtCommission === null ? "No demand point at the completion month." : short ? `In ${mon(f.commission)} modelled car demand is ${fmt(100 * (f.ratioAtCommission - 1), 0)}% above listed plus selected capacity.` : `In ${mon(f.commission)} listed plus selected capacity exceeds modelled car demand by ${fmt(100 * (1 / f.ratioAtCommission - 1), 0)}%${f.crossPlan ? `; demand overtakes it again from ${mon(f.crossPlan)}` : ""}.`,
      tip: ["Statewide pooled: some district units can be short even when the state total is sufficient.", `Demand at ${hzQ}; practical capacity is modelled and unvalidated (no session or queue data).`, "Listed chargers are not verified operational."] },
    completion: { title: "Expected completion", value: mon(f.commission), kind: "assumption", sub: `If sanctioned in ${mon(ctx.today)}, with the assumed ${lead}-month delivery${p["delivery.gridDelay"] ? ` (incl. ${p["delivery.gridDelay"]}-month grid delay)` : ""}.`,
      tip: ["Lead time is a provisional design choice: 12 months = MHI plan, 36 = FAME-II experience.", "Change it in Phase 5 (delivery lead time)."] },
    sites: { title: "Charging sites selected", value: fmt(F.sites), kind: "planned", sub: [F.newSites ? `${fmt(F.newSites)} new` : null, F.upgrades ? `${fmt(F.upgrades)} upgrades of listed sites` : null, F.backups ? `${fmt(F.backups)} back-ups` : null].filter(Boolean).join(" · ") || "No site selected.", delta: delta(F.sites, C && C.sites, fmt, null),
      tip: ["Model-selected candidate premises, not approved or sanctioned sites.", `Each new site: ${out.costs.evse.map((x) => `${x.count} × ${x.type}`).join(" + ")} (${fmt(out.costs.connected)} kW; BESCOM Configuration 1 with the selected car charger).`] },
    investment: { title: "Total estimated project cost", value: money(F.totalL), kind: "estimate", sub: `Public ${money(F.publicL)} + operators ${money(F.operatorL)}.`, delta: delta(F.totalL, C && C.totalL, money, null),
      tip: [`Benchmark costs, not quotes: every new site costs ${money(out.costs.per.C.total)} = EVSE ${money(out.costs.per.C.evseIncl)} (BEE Oct 2025, incl. GST) + grid connection ${money(out.costs.per.C.upstream)} (${out.costs.upstreamSource}).`, `Includes ${money(F.verifyL)} of field verification (public, not infrastructure).`] },
    public: { title: "Public funding required", value: money(F.publicL), kind: "estimate", sub: pl.budget.entered ? `Budget entered: ${money(pl.budget.value)}${pl.totalPublic > pl.budget.value + 1e-6 ? " (exceeded)" : ""}.` : pl.budget.limiting ? `${money(pl.budget.value)} is a reference amount, not an available budget.` : "No budget entered: a site target or goal sets the plan.", delta: delta(F.publicL, C && C.publicL, money, null),
      tip: [`PM E-DRIVE subsidy shares (grid connection / charger equipment excl. GST): ${["A", "B", "C"].map((k) => { const x = ctx.M.cfg.costing.subsidy_shares[k]; return `${k} ${Math.round(100 * x.upstream)}% / ${Math.round(100 * x.evse)}%`; }).join("; ")}.`, `Includes field checks ${money(F.verifyL)} and back-ups.`, pl.goal || pl.siteTarget ? "A site target or coverage goal is set, so the budget does not limit the plan." : ""].filter(Boolean) },
    operator: { title: "Operator contribution", value: money(F.operatorL), kind: "estimate", sub: "Expected from charge point operators under the subsidy shares.", tip: ["Operator viability is not assessed here (see Phase 4 operator economics, illustrative)."] },
    remaining: { title: `Gap left in ${mon(F.gapAt)}`, value: F.gunsH > 0 ? `≈ ${fmt(F.gunsH)} chargers` : "None statewide", tone: F.gunsH > 0 ? "bad" : F.unitsShortAfter ? "warn" : "good", kind: "modelled",
      sub: `${F.builtByHz ? "" : `First forecast point after completion (horizon ${mon(F.hz)} is before it). `}${fmt(F.unitsShortAfter)} of ${out.shortage.rows.length} district units still short with the selected sites (${fmt(F.unitsShortBefore)} without).`, delta: delta(F.unitsShortAfter, C && C.unitsShortAfter, (x) => `${fmt(x)} units`, false),
      tip: [`Statewide in ${mon(F.gapAt)}: demand ${kwh(F.gapDemand)} vs listed + selected ${kwh(F.gapCap)} at ${hzQ}.`, `Charger count = remaining shortfall ÷ the practical capacity of one new ${p["tech.carKw"]} kW car charger (pooled).`, "Modelled, unvalidated."] },
    moreBudget: rr ? { title: `With ${money(rr.budget)}`, value: `+${fmt(rr.sites - F.sites)} sites`, kind: "modelled", sub: `${F.people !== null && rr.people !== null ? `+${count(rr.people - F.people)} people newly within reach` : ""}; a separate engine run with only the budget changed.`, tip: ["Additional funding needed to close the whole gap is not estimated by the engine: compare budgets in the money chart below."] }
      : { title: "More budget", value: "Calculating…", kind: "modelled", sub: pl.goal || pl.siteTarget ? "A target or goal is set: the budget does not limit the plan." : "Engine reruns at other budgets appear shortly." },
    listed: { title: "Listed car-capable sites today", value: fmt(F.listed), kind: "listed", sub: `${fmt(F.listedDc)} with a DC fast charger. Listed is not verified operational.`, tip: ["BEE, OCM and OSM listings with the selected supply sources.", "No source records operating status for individual sites."] },
    required: { title: "More infrastructure required", value: `${fmt(F.required)} sites`, kind: "modelled", sub: `To close highway and town coverage gaps; ≈ ${fmt(F.extraChargers)} extra fast chargers for car demand at ${mon(F.hz)}.`,
      tip: [`${fmt(out.statewide.corridorSites)} highway sites (${p["norm.spacing"]} km spacing, labelled secondary report, unverified) + ${fmt(out.statewide.urbanSites)} town 1 km squares.`, "Norm-implied: assumes one ideally placed site per gap."] },
    shortage: { title: "Statewide shortage expected", value: f.cross ? mon(f.cross) : "Not before forecast end", tone: f.cross ? "bad" : "good", kind: "forecast", sub: f.cross ? `When modelled car demand passes the practical capacity of listed chargers (no new build).` : `Demand stays within listed capacity to ${mon(out.trajectory.demandPath.at(-1).month)}.`,
      tip: [`${fmt(f.shortNow)} district units already short at ${mon(ctx.registrationsThrough)}.`, `Forecast validated to ${mon(ctx.validatedTo)}; later months are scenarios.`] },
    priority: { title: "District units to act on first", value: `${fmt(f.due)} of ${out.shortage.rows.length}`, tone: f.due ? "warn" : null, kind: "modelled", sub: pr.length ? `Planning date reached: ${pr.map((r) => r.name).join(", ")}${f.due > pr.length ? " …" : ""}` : "No unit has reached its planning date.",
      tip: [`${fmt(f.urgent)} units in urgent states.`, "Planning date = modelled shortage month − lead time. Not a statutory deadline."] },
    scope: { title: "Planning area", value: out.corridorPlan ? out.corridorPlan.name : p["plan.town"] || ((p["plan.area"] || []).length ? `${p["plan.area"].length} unit${p["plan.area"].length === 1 ? "" : "s"}` : "All Karnataka"), kind: "target", sub: out.corridorPlan ? `${out.corridorPlan.start} to ${out.corridorPlan.end}` : areaNames.length ? areaNames.join(", ") : scopeName, tip: ["Demand stays at the district unit; a town plan uses the ULB outline (K-GIS)."] },
    people: { title: "People newly within reach", value: count(F.people), kind: "estimate", sub: `${fmt(F.settlements)} settlements within ${p["access.threshold"]} km road-equivalent of a selected site.`, delta: delta(F.people, C && C.people, count, true),
      tip: ["WorldPop 2025 placement within Census 2011 district totals (modelled estimate).", "Each person counted once, however many sites reach them."] },
    highway: { title: "Highway gap closed", value: pct(F.hwyClosed), kind: "planned", sub: `${fmt(F.hwyLeftKm)} km of highway still beyond DC spacing.`, delta: delta(F.hwyClosed, C && C.hwyClosed, (x) => `${fmt(100 * x, 0)} pts`, true), tip: ["Spacing rule and map geometry only: no corridor traffic or EV demand is held."] },
    uncovered: { title: "Still out of reach", value: ok(F.peopleLeft) ? `${count(F.peopleLeft)} people` : `${fmt(F.townLeft)} town squares`, tone: "warn", kind: "estimate", sub: `${fmt(F.townLeft)} town 1 km squares and ${fmt(F.hwyLeftKm)} highway km remain without a site.`, tip: ["People: upper bound (estimate).", "See the coverage chart for the ceiling reachable with eligible premises."] },
    fleet: { title: `EVs on the road by ${mon(F.hz)}`, value: count(F.fleetH), kind: "forecast", sub: `${count(F.carsH)} cars; range ${count(F.fleetLo)}–${count(F.fleetHi)} (P10–P90).`, delta: delta(F.fleetH, C && C.fleetH, count, null),
      tip: ["Registered battery EVs since 2003, no deregistration data.", "The forecast interval covered 64.3% of test months against an 80% target."] },
    demandH: { title: `Car charging demand, ${mon(F.hz)}`, value: kwh(F.ptH.demand), kind: "forecast", sub: `Public charging energy at ${hzQ}; range ${kwh(F.ptH.demandP10)}–${kwh(F.ptH.demandP90)}.`, delta: delta(F.ptH.demand, C && C.ptH.demand, kwh, null), tip: ["Public share is a surveyed main charging location (Bengaluru), not metered energy."] },
    capacityH: { title: `Practical capacity, ${mon(F.hz)}`, value: kwh(F.builtByHz ? F.plH.withPlan : F.ptH.capacity), kind: "modelled", sub: F.builtByHz ? `Listed ${kwh(F.ptH.capacity)} + selected sites ${kwh(F.plH.plannedCapacity)}.` : `Listed chargers only: the selected sites are not built until ${mon(f.commission)}.`, tip: ["Practical capacity at the busy-hour wait standard; modelled, unvalidated."] },
    goal: goal ? { title: "Coverage goal", value: `${pct(goal.reached)} of ${pct(goal.target)}`, tone: goal.met ? "good" : "bad", kind: "target", sub: `${{ people: "People", settlements: "Settlements", highway: "Highway km", town: "Town squares" }[goal.metric] || goal.metric} covered: ${pct(goal.before)} before the plan. ${goal.met ? "Goal met." : "Not met with eligible premises."}` }
      : { title: "Site target", value: `${fmt(F.sites)} of ${fmt(pl.siteTarget)}`, tone: F.sites >= pl.siteTarget ? "good" : "bad", kind: "target", sub: F.sites >= pl.siteTarget ? "Target met." : "Fewer eligible premises than the target." },
  };
}
function card(k, d, tip) {
  const c = el("div", { class: `gl-kpi${d.tone ? ` is-${d.tone}` : ""}`, "data-kpi": k, role: "group", "aria-label": d.title },
    el("div", { class: "gl-kpi-top" }, el("span", { class: "gl-kpi-t" }, icon(KPI_ICON[k]), d.title), tag(d.kind)),
    el("b", { class: "gl-kpi-v", text: d.value }), el("p", { class: "gl-kpi-s", text: d.sub }), d.delta ? el("small", { class: `gl-delta ${d.delta.cls}`, text: d.delta.text }) : null);
  if (d.tip && d.tip.length) tip.bind(c, () => [d.title, `${d.value}: ${d.sub}`, ...d.tip]);
  return c;
}

// ---------------- district priority rows (shared by the KPI and the chart)
// The one ranking of district units by when they must decide (planning date, then demand ÷ capacity): the "Act first" panel, the
// "Which district units need action first?" chart (date order) and the decision notice (ds-shell.js) all read it.
// ctx needs out, params, M and today ("YYYY-MM"); due = planning date now or on or before today.
export const actFirstRows = (ctx) => priorityRows({ ...ctx, unitSort: "date" });
function priorityRows(ctx) {
  const { out, params: p } = ctx, rows = out.shortage.rows, pu = out.planner.perUnit, iu = out.impact.units;
  const inScope = (p["plan.area"] || []).length ? new Set(p["plan.area"]) : null;
  const v = (d) => (d === "now" ? -1 : d ? mIdx(d) : 1e9), key = ctx.unitSort || "date";
  return rows.map((r, i) => ({ i, name: r.name, key: ctx.M.units[i].key, state: r.state.car.state, ratio: r.ratio.car, decision: r.shortage.car.decision, central: r.shortage.car.byScenario.central, sites: pu[i].sites, cost: pu[i].cost, beyond: iu[i].peopleBeyond, reached: iu[i].peopleReached, shortAfter: iu[i].shortAfterPlan }))
    .filter((r) => !inScope || inScope.has(r.key))
    .sort((a, b) => (key === "spend" ? b.cost - a.cost : key === "people" ? (b.beyond || 0) - (a.beyond || 0) : v(a.decision) - v(b.decision) || b.ratio - a.ratio))
    .map((r) => ({ ...r, due: r.decision === "now" || (r.decision && r.decision <= ctx.today) }));
}

// ---------------- chart frame: title answers a question; numbers table and notes on demand
function chart(id, title, question, body, legend, tableFn, notes) {
  const tbl = el("div", { class: "gl-table", hidden: true });
  const btn = el("button", { type: "button", class: "sw-btn sw-btn-small", "aria-expanded": "false", "data-table-toggle": id, onclick: () => { const open = tbl.hidden; tbl.hidden = !open; btn.setAttribute("aria-expanded", String(open)); btn.textContent = open ? "Hide data" : "View data"; if (open && !tbl.childNodes.length) tbl.append(tableFn()); } }, "View data");
  return el("section", { class: "gl-chart", "data-chart": id, "aria-labelledby": `gl-${id}-h` },
    el("div", { class: "gl-chart-head" }, el("div", {}, el("h4", { id: `gl-${id}-h` }, icon(CHART_ICON[id]), title), el("p", { class: "gl-q", text: question })), btn),
    body, legend ? el("p", { class: "gl-legend" }, legend) : null, notes ? el("details", { class: "gl-notes" }, el("summary", { text: "About these figures" }), el("ul", {}, notes.filter(Boolean).map((t) => el("li", { text: t })))) : null, tbl);
}
const key = (cls, label) => el("span", {}, el("i", { class: `gl-sw ${cls}` }), label);
const W = 360;
const axisY = (g, y, max, H, pad, fmtTick) => { for (const t of [0, 0.5, 1]) { const v = max * t, yy = y(v); g.append(svg("line", { x1: pad.l, x2: W - pad.r, y1: yy, y2: yy, class: "gl-grid" }), svg("text", { x: pad.l - 4, y: yy + 3, class: "gl-ax", "text-anchor": "end" }, fmtTick(v))); } };
const yearAxis = (g, x, first, last, H, pad) => { const y0 = +first.slice(0, 4), y1 = +last.slice(0, 4), step = y1 - y0 > 8 ? 2 : 1; for (let yr = y0 + (first.endsWith("-01") ? 0 : 1); yr <= y1; yr += step) { const xx = x(`${yr}-01`); g.append(svg("text", { x: xx, y: H - pad.b + 13, class: "gl-ax", "text-anchor": "middle" }, String(yr))); } };
function hoverStrip(s, g, months, x, H, pad, tip, lines) {
  const cross = svg("line", { class: "gl-cross", y1: pad.t, y2: H - pad.b, visibility: "hidden" }); g.append(cross);
  const strip = svg("rect", { x: pad.l, y: pad.t, width: W - pad.l - pad.r, height: H - pad.t - pad.b, class: "gl-hit", tabindex: 0, "aria-label": "Chart: arrow keys move between months" });
  let cur = months.length - 1;
  const at = (i) => { cur = Math.max(0, Math.min(months.length - 1, i)); const xx = x(months[cur]); cross.setAttribute("x1", xx); cross.setAttribute("x2", xx); cross.setAttribute("visibility", "visible"); return months[cur]; };
  const near = (e) => { const r = s.getBoundingClientRect(), xv = ((e.clientX - r.left) / r.width) * W; let b = 0, bd = Infinity; months.forEach((m, i) => { const d = Math.abs(x(m) - xv); if (d < bd) { bd = d; b = i; } }); return b; };
  strip.addEventListener("pointermove", (e) => tip.show(lines(at(near(e))), null, e.clientX, e.clientY));
  strip.addEventListener("pointerdown", (e) => tip.show(lines(at(near(e))), null, e.clientX, e.clientY));
  strip.addEventListener("pointerleave", () => { tip.hide(); cross.setAttribute("visibility", "hidden"); });
  strip.addEventListener("focus", () => tip.show(lines(at(cur)), strip));
  strip.addEventListener("keydown", (e) => { if (e.key === "ArrowRight" || e.key === "ArrowLeft") { e.preventDefault(); tip.show(lines(at(cur + (e.key === "ArrowRight" ? 1 : -1))), strip); } });
  strip.addEventListener("blur", () => { tip.clear(); cross.setAttribute("visibility", "hidden"); });
  g.append(strip);
}

// 1. Will charging keep up? demand against listed and listed + selected capacity
function chartDemand(ctx, F, tip) {
  const { out } = ctx, f = F.f, tr = out.trajectory, pts = tr.points, path = tr.demandPath, H = 220, pad = { l: 46, r: 64, t: 14, b: 22 };
  const months = [pts[0].month, ...path.map((d) => d.month).filter((m) => mIdx(m) > mIdx(pts[0].month))];
  const dem = (m) => (m === pts[0].month ? pts[0].demand : (path.find((d) => d.month === m) || {}).demand);
  const rows = months.map((m) => ({ m, d: dem(m), c: f.capAt(m), w: f.capAt(m) + f.plannedAt(m) }));
  const band = pts.slice(1).map((p) => ({ m: p.month, lo: p.demandP10, hi: p.demandP90 }));
  const max = Math.max(...rows.map((r) => Math.max(r.d, r.w)), ...band.map((b) => b.hi)) * 1.08;
  const x0 = mIdx(months[0]), x1 = mIdx(months.at(-1)), x = (m) => pad.l + ((mIdx(m) - x0) / Math.max(1, x1 - x0)) * (W - pad.l - pad.r), y = (v) => H - pad.b - (v / max) * (H - pad.t - pad.b);
  const s = svg("svg", { viewBox: `0 0 ${W} ${H}`, class: "gl-svg", role: "img", "aria-label": `Car charging demand against capacity: ${f.cross ? `demand passes listed capacity in ${mon(f.cross)}` : "demand stays within listed capacity"}; selected sites ready ${mon(f.commission)}` });
  const g = svg("g"); s.append(g); axisY(g, y, max, H, pad, (v) => `${fmt(v / 1000, 0)}k`); yearAxis(g, x, months[0], months.at(-1), H, pad);
  for (let i = 0; i < rows.length - 1; i++) { const a = rows[i], b = rows[i + 1]; if ((a.d + b.d) / 2 > (a.w + b.w) / 2) g.append(svg("path", { d: `M${x(a.m)},${y(a.d)}L${x(b.m)},${y(b.d)}L${x(b.m)},${y(b.w)}L${x(a.m)},${y(a.w)}Z`, class: "gl-short" })); }
  if (band.length > 1) g.append(svg("path", { d: `M${band.map((b) => `${x(b.m)},${y(b.hi)}`).join("L")}L${band.slice().reverse().map((b) => `${x(b.m)},${y(b.lo)}`).join("L")}Z`, class: "gl-band" }));
  const line = (key, cls) => g.append(svg("path", { d: `M${rows.map((r) => `${x(r.m)},${y(r[key])}`).join("L")}`, class: cls }));
  line("c", "gl-l-listed"); line("w", "gl-l-plan"); line("d", "gl-l-demand");
  const end = rows.at(-1), lbl = [["d", "Demand", "gl-t-demand"], ["w", "With selected", "gl-t-plan"], ["c", "Listed only", "gl-t-listed"]].map(([k, t, c]) => ({ y: y(end[k]), t, c })).sort((a, b) => a.y - b.y);
  for (let i = 1; i < lbl.length; i++) if (lbl[i].y - lbl[i - 1].y < 11) lbl[i].y = lbl[i - 1].y + 11;
  for (const l of lbl) g.append(svg("text", { x: W - pad.r + 4, y: l.y + 3, class: `gl-endlbl ${l.c}` }, l.t));
  const mark = (m, label, cls, row) => { if (!m || mIdx(m) < x0 || mIdx(m) > x1) return; const xx = x(m); g.append(svg("line", { x1: xx, x2: xx, y1: pad.t, y2: H - pad.b, class: cls }), svg("text", { x: xx + 3, y: pad.t + 9 + 11 * row, class: `gl-mk ${cls}` }, label)); };
  mark(f.cross, `Shortage ${mon(f.cross)}`, "gl-m-short", 0); mark(f.commission, `Sites ready ${mon(f.commission)}`, "gl-m-ready", 1);
  hoverStrip(s, g, months, x, H, pad, tip, (m) => { const r = rows.find((z) => z.m === m); return [`${mon(m)}${m === pts[0].month ? " · observed fleet" : " · forecast"}`, `Car demand ${kwh(r.d)}`, `Listed chargers ${kwh(r.c)}`, `With selected sites ${kwh(r.w)}${mIdx(m) < mIdx(f.commission) ? " (not yet built)" : ""}`, r.d > r.w ? `Short by ${kwh(r.d - r.w)} (modelled)` : `Headroom ${kwh(r.w - r.d)} if evenly spread`]; });
  const legend = [key("gl-sw-demand", "Car charging demand (forecast)"), key("gl-sw-listed", "Listed chargers, no new build"), key("gl-sw-plan", "With selected sites, from completion"), key("gl-sw-short", "Shortfall"), key("gl-sw-band", "Demand range P10–P90")];
  return chart("demand", "Will charging keep up with car demand?", short(f) ? `No: demand exceeds capacity${f.cross ? ` from ${mon(f.cross)}` : ""}, and is still ${fmt(100 * (f.ratioAtCommission - 1), 0)}% above it when the selected sites are ready.` : `When the selected sites are ready (${mon(f.commission)}) capacity covers modelled demand${f.crossPlan ? ` until ${mon(f.crossPlan)}` : ""}.`, s, legend,
    () => table(["Point", "Demand kWh/day", "P10–P90", "Listed", "With selected sites", "Units short (before plan)"], pts.map((p) => [mon(p.month), fmt(p.demand), p.label === "observed" ? "observed fleet" : `${fmt(p.demandP10)}–${fmt(p.demandP90)}`, fmt(p.capacity), fmt(f.capAt(p.month) + f.plannedAt(p.month)), `${p.unitsShort} (${fmt(p.unitSum)} chargers)`])),
    ["Modelled and unvalidated: no charging-session, queue or per-charger energy data exist for Karnataka.", "Statewide pooled: a sufficient state total can hide short district units (see District priorities).", "Listed chargers are not verified operational.", `Demand at ${ctx.params["demand.quantile"].toUpperCase()}; capacity scenario ${ctx.params["cap.scenario"]}.`]);
}
const short = (f) => f.ratioAtCommission !== null && f.ratioAtCommission >= 1;

// 2. How many EVs? cumulative registered BEVs by family, registered then forecast
function chartFleet(ctx, F, tip) {
  const { out, params: p } = ctx, fl = out.trajectory.fleet, H = 210, pad = { l: 46, r: 74, t: 14, b: 22 };
  const series = [...fl.observed.map((o) => ({ m: o.month, car: o.car, lev: o.lev, depot: o.depot, obs: true })), ...fl.forecast.map((x) => ({ m: x.month, ...x.chosen, p10: x.p10, p90: x.p90 }))];
  const tot = (d) => d.car + d.lev + d.depot, totQ = (q) => q.car + q.lev + q.depot, max = Math.max(...series.map((d) => (d.p90 ? totQ(d.p90) : tot(d)))) * 1.06;
  const x0 = mIdx(series[0].m), x1 = mIdx(series.at(-1).m), x = (m) => pad.l + ((mIdx(m) - x0) / Math.max(1, x1 - x0)) * (W - pad.l - pad.r), y = (v) => H - pad.b - (v / max) * (H - pad.t - pad.b);
  const s = svg("svg", { viewBox: `0 0 ${W} ${H}`, class: "gl-svg", role: "img", "aria-label": `EVs registered: ${count(tot(series.at(-1)))} by ${mon(series.at(-1).m)} (forecast), of which ${count(series.at(-1).car)} cars` });
  const g = svg("g"); s.append(g);
  const fx = x(fl.forecast[0].month); g.append(svg("rect", { x: fx, y: pad.t, width: W - pad.r - fx, height: H - pad.t - pad.b, class: "gl-fcbg" }), svg("text", { x: fx + 4, y: pad.t + 10, class: "gl-mk gl-fc-lbl" }, "Forecast →"), svg("text", { x: fx - 4, y: pad.t + 10, class: "gl-mk gl-obs-lbl", "text-anchor": "end" }, "← Registered"));
  axisY(g, y, max, H, pad, (v) => (v >= 1e5 ? `${fmt(v / 1e5, 0)}L` : fmt(v))); yearAxis(g, x, series[0].m, series.at(-1).m, H, pad);
  const area = (lo, hi, cls) => g.append(svg("path", { d: `M${series.map((d) => `${x(d.m)},${y(hi(d))}`).join("L")}L${series.slice().reverse().map((d) => `${x(d.m)},${y(lo(d))}`).join("L")}Z`, class: cls }));
  area(() => 0, (d) => d.car, "gl-a-car"); area((d) => d.car, (d) => d.car + d.lev, "gl-a-lev"); area((d) => d.car + d.lev, tot, "gl-a-depot");
  const fc = series.filter((d) => !d.obs);
  for (const q of ["p10", "p90"]) g.append(svg("path", { d: `M${fc.map((d) => `${x(d.m)},${y(totQ(d[q]))}`).join("L")}`, class: "gl-l-range" }));
  const e = series.at(-1), lbl = [[e.car / 2, `Cars ${count(e.car)}`, "gl-t-car"], [e.car + e.lev / 2, `2W/e-auto ${count(e.lev)}`, "gl-t-lev"], [tot(e) - e.depot / 2, `Depot ${count(e.depot)}`, "gl-t-depot"]].map(([v, t, c]) => ({ y: y(v), t, c })).sort((a, b) => a.y - b.y);
  for (let i = 1; i < lbl.length; i++) if (lbl[i].y - lbl[i - 1].y < 11) lbl[i].y = lbl[i - 1].y + 11;
  for (const l of lbl) g.append(svg("text", { x: W - pad.r + 4, y: l.y + 3, class: `gl-endlbl ${l.c}` }, l.t));
  const hz = p["demand.horizon"]; if (mIdx(hz) <= x1) { const xx = x(hz); g.append(svg("line", { x1: xx, x2: xx, y1: pad.t + 14, y2: H - pad.b, class: "gl-m-hz" }), svg("text", { x: xx - 3, y: pad.t + 22, class: "gl-mk gl-m-hz", "text-anchor": "end" }, `Horizon ${mon(hz)}`)); }
  hoverStrip(s, g, series.map((d) => d.m), x, H, pad, tip, (m) => { const d = series.find((z) => z.m === m); return [`${mon(m)} · ${d.obs ? "registered (observed)" : "forecast"}`, `Total ${count(tot(d))}${d.p10 ? ` (range ${count(totQ(d.p10))}–${count(totQ(d.p90))})` : ""}`, `Cars ${count(d.car)} · 2W/e-auto ${count(d.lev)} · depot-charged ${count(d.depot)}`, `New registrations that month: ${fmt(ctx.monthly(m))}`]; });
  const h = series.find((d) => d.m === hz) || e;
  return chart("fleet", "How many EVs will need charging?", `${count(tot(h))} EVs by ${mon(h.m)} (forecast), ${count(h.car)} of them cars.`, s,
    [key("gl-sw-car", "Cars (private + cab)"), key("gl-sw-lev", "2-wheelers and e-autos"), key("gl-sw-depot", "Depot-charged (buses etc., not public demand)"), key("gl-sw-range", "Total range P10–P90")],
    () => table(["Month", "Cars", "2W / e-auto", "Depot-charged", "Total", "Basis"], series.filter((d) => d.m.endsWith("-12") || d.m === ctx.registrationsThrough).map((d) => [mon(d.m), fmt(d.car), fmt(d.lev), fmt(d.depot), fmt(tot(d)), d.obs ? "observed" : "forecast"])),
    ["Registered battery EVs since 2003 (VAHAN); no deregistration data, so the fleet is not reduced for retirements.", `Forecast validated by backtest to ${mon(ctx.validatedTo)}; later months are scenarios. The interval covered 64.3% of test months against an 80% target.`, "Depot-charged classes are excluded from public charging demand."]);
}

// 3. Sites: listed today, selected, required (counts of sites, not coverage)
function chartSites(ctx, F, tip) {
  const { out } = ctx, pl = out.planner, ann = 1250, H = 150, L = 112, R = 92, rowH = 30; // R leaves room for the value label
  const total = Math.max(F.listed + F.required, F.listed + F.sites, F.listed + ann) * 1.04, sx = (v) => (v / total) * (W - L - R);
  const s = svg("svg", { viewBox: `0 0 ${W} ${H}`, class: "gl-svg", role: "img", "aria-label": `Sites: ${fmt(F.listed)} listed today, ${fmt(F.sites)} selected, ${fmt(F.required)} more required by coverage norms` });
  const row = (i, label, segs, total, note) => { const yy = 8 + i * rowH; s.append(svg("text", { x: L - 6, y: yy + 12, class: "gl-rowlbl", "text-anchor": "end" }, label)); let acc = 0;
    for (const [v, cls, lines] of segs) { const r = svg("rect", { x: L + sx(acc), y: yy, width: Math.max(v > 0 ? 1 : 0, sx(v)), height: 17, class: cls }); tip.bind(r, () => lines); s.append(r); acc += v; }
    s.append(svg("text", { x: L + sx(acc) + 4, y: yy + 12, class: "gl-val" }, `${fmt(total)}${note ? ` ${note}` : ""}`)); };
  row(0, "Listed today", [[F.listed, "gl-b-listed", [`${fmt(F.listed)} listed car-capable public sites`, `${fmt(F.listedDc)} with DC`, "Listed, not verified operational"]]], F.listed);
  row(1, "After selection", [[F.listed, "gl-b-listed", ["Listed today"]], [F.newSites + F.upgrades, "gl-b-new", [`${fmt(F.newSites)} new sites${F.upgrades ? ` + ${fmt(F.upgrades)} upgrades` : ""}`, "Model-selected, not approved"]], [F.backups, "gl-b-backup", [`${fmt(F.backups)} back-up sites beside critical sites`]]], F.listed + F.sites - F.upgrades, `(+${fmt(F.sites)})`);
  row(2, "Required (norms)", [[F.listed, "gl-b-listed", ["Listed today"]], [F.required, "gl-b-req", [`${fmt(out.statewide.corridorSites)} highway sites + ${fmt(out.statewide.urbanSites)} town squares without a site`, "Norm-implied: one ideally placed site per gap"]]], F.listed + F.required, `(+${fmt(F.required)})`);
  row(3, "Announced", [[F.listed, "gl-b-listed", ["Listed today"]], [ann, "gl-b-ann", ["+1,250 stations announced (Budget Speech 2026-27 para 325)", "Announced, not sanctioned at site level", "PM E-DRIVE: 1,571 allocated, 0 installed (statewide)"]]], F.listed + ann, "(+1,250)");
  const left = F.required - F.sites;
  return chart("sites", "How much infrastructure: listed, selected and required?", left > 0 ? `The selection adds ${fmt(F.sites)} sites; coverage norms imply ${fmt(F.required)}, so about ${fmt(left)} more would be needed.` : `The selection adds ${fmt(F.sites)} sites, at or above the ${fmt(F.required)} implied by coverage norms.`, s,
    [key("gl-sw-listed", "Listed (not verified operational)"), key("gl-sw-new", "Selected new sites (not approved)"), key("gl-sw-backup", "Back-ups"), key("gl-sw-req", "Required by coverage norms"), key("gl-sw-ann", "Announced")],
    () => table(["", "Sites"], [["Listed car-capable today", fmt(F.listed)], ["…of which with DC", fmt(F.listedDc)], ["Selected new sites", fmt(F.newSites)], ["Selected upgrades of listed sites", fmt(F.upgrades)], ["Back-up sites", fmt(F.backups)], ["Required by norms: highway", fmt(out.statewide.corridorSites)], ["Required by norms: towns", fmt(out.statewide.urbanSites)], [`Extra fast chargers for car demand (${mon(F.hz)})`, fmt(F.extraChargers)], ["Announced (Budget 2026-27)", "1,250"]]),
    ["Counts of sites, not coverage: coverage achieved is in the next chart.", "Norm-implied sites assume one ideally placed site per gap, including gaps with no candidate premise.", `Highway spacing ${ctx.params["norm.spacing"]} km is from a secondary report (unverified).`, pl.measures.upgrades ? "Upgrades assume the listed site works, has space and its owner agrees; none of that is known." : null]);
}

// 4. Coverage: highways, towns, people (today, added by the selection, most reachable)
function chartCoverage(ctx, F, tip) {
  const { out, params: p } = ctx, cv = F.cv;
  const rows = [["highway", "Highways within fast-charger spacing", cv.highway, `${fmt(F.hwyLeftKm)} km of gap remain`, "corridorGaps"], ["town", "Town 1 km squares with a charger", cv.town, `${fmt(F.townLeft)} squares remain`, "urbanGaps"], ["people", `People within ${p["access.threshold"]} km`, cv.people, ok(F.peopleLeft) ? `${count(F.peopleLeft)} people remain (upper bound)` : "", "underserved"]];
  const list = el("div", { class: "gl-cov" }, rows.map(([k, label, c, rem, layer]) => {
    const r = el("button", { type: "button", class: "gl-cov-row", "data-coverage-row": k },
      el("span", { class: "gl-cov-l" }, el("b", { text: label }), el("span", { class: "gl-cov-n" }, el("span", { text: pct(c.before) }), " → ", el("b", { text: pct(c.after) }))),
      el("span", { class: "gl-cov-bar", role: "img", "aria-label": `${label}: ${pct(c.before)} today, ${pct(c.after)} with the selected sites, at most ${pct(c.ceiling)} with eligible premises` },
        el("i", { class: "gl-cov-today", style: `width:${100 * (c.before || 0)}%` }), el("i", { class: "gl-cov-add", style: `left:${100 * (c.before || 0)}%;width:${Math.max(0, 100 * ((c.after || 0) - (c.before || 0)))}%` }), ok(c.ceiling) ? el("i", { class: "gl-cov-ceil", style: `left:${100 * c.ceiling}%` }) : null),
      el("small", { text: rem }));
    tip.bind(r, () => [label, `Today ${pct(c.before)} · with selected sites ${pct(c.after)} · most reachable with eligible premises ${pct(c.ceiling)}`, rem, "Click to show this gap on the map"], () => ctx.onShowLayer(layer));
    return r; }));
  return chart("coverage", "Where will chargers be within reach?", `Highways ${pct(cv.highway.before)} → ${pct(cv.highway.after)}, town squares ${pct(cv.town.before)} → ${pct(cv.town.after)}, people ${pct(cv.people.before)} → ${pct(cv.people.after)}.`, list,
    [key("gl-sw-today", "Covered today"), key("gl-sw-add", "Added by selected sites"), key("gl-sw-ceil", "Most reachable with eligible premises")],
    () => table(["Goal", "Base", "Today", "With selected sites", "Most reachable", "Remaining"], rows.map(([, label, c, rem]) => [label, label.startsWith("Highways") ? `${fmt(c.baseKm)} km` : label.startsWith("Town") ? `${fmt(c.base)} squares` : `${count(c.base)} people`, pct(c.before), pct(c.after), pct(c.ceiling), rem])),
    [`Settlements: ${pct(cv.settlements.before)} → ${pct(cv.settlements.after)} (${fmt(cv.settlements.reached)} of ${fmt(cv.settlements.beyond)} under-served reached).`, "People: WorldPop 2025 placement (estimate); straight line × detour factor, back-up sites included.", out.corridorPlan ? "Highway plan: spacing rule and map geometry only; no corridor traffic or EV demand is held." : null]);
}

// 5. Which district units first? ranked by planning date
function chartDistricts(ctx, F, tip) {
  const all = priorityRows(ctx), shown = ctx.unitsAll ? all : all.slice(0, 8), maxR = Math.max(2, ...shown.map((r) => r.ratio || 0));
  const sortSel = el("select", { "aria-label": "Order district units by", onchange: (e) => ctx.onUnitSort(e.target.value) }, [["date", "Planning date"], ["spend", "Planned spend"], ["people", "People beyond reach"]].map(([v, l]) => el("option", { value: v, selected: v === (ctx.unitSort || "date") }, l)));
  const stateCls = (st) => (/critical|existing/i.test(st) ? "is-bad" : /imminent/i.test(st) ? "is-warn" : /growth/i.test(st) ? "is-watch" : "is-ok");
  const list = el("div", { class: "gl-units", role: "list", "data-unit-summary": "" }, shown.map((r) => {
    const row = el("button", { type: "button", class: "gl-unit", role: "listitem", "data-unit-row": r.i },
      el("span", { class: "gl-unit-n" }, el("b", { text: r.name }), el("span", { class: `gl-state ${stateCls(r.state)}`, text: r.state })),
      el("span", { class: "gl-unit-date" }, el("small", { text: "Act by" }), el("b", { class: r.due ? "is-due" : "", text: r.decision === "now" ? "Now" : r.due ? `Overdue (${mon(r.decision)})` : r.decision ? mon(r.decision) : "Not needed" })),
      el("span", { class: "gl-ratio", role: "img", "aria-label": `Demand is ${fmt(r.ratio, 2)} times practical capacity` }, el("i", { class: r.ratio >= 1 ? "is-over" : "", style: `width:${Math.min(100, (100 * (r.ratio || 0)) / maxR)}%` }), el("u", { style: `left:${100 / maxR}%` })),
      el("span", { class: "gl-unit-plan" }, el("b", { text: `${fmt(r.sites)} site${r.sites === 1 ? "" : "s"}` }), el("small", { text: money(r.cost) })));
    tip.bind(row, () => [`${r.name}: ${r.state}`, `Car demand is ${fmt(r.ratio, 2)} × practical capacity (modelled)`, `Shortage (central): ${r.central}`, `Act by (model): ${r.decision === "now" ? "now" : r.decision ? mon(r.decision) : "no date before the forecast end"} = shortage − ${F.f.lead} months`, `Selected: ${r.sites} sites, ${money(r.cost)} · people beyond reach ${count(r.beyond)} · newly reached ${count(r.reached)}`, r.shortAfter && r.sites === 0 ? "Still short at the horizon with no selected site" : "", "Click to show on the map"].filter(Boolean), () => ctx.onSelectUnit(r.i));
    return row; }));
  const ctl = el("div", { class: "gl-units-ctl" }, el("label", { class: "sw-small" }, "Order by ", sortSel), all.length > 8 ? el("button", { type: "button", class: "sw-btn sw-btn-small", "data-action": "units-all", onclick: () => ctx.onUnitsAll() }, ctx.unitsAll ? "Top 8" : `All ${all.length}`) : null);
  const due = all.filter((r) => r.due).length;
  return chart("districts", "Which district units need action first?", due ? `${due} of ${all.length} units have reached their planning date${(ctx.params["plan.area"] || []).length ? " in the planning area" : ""}.` : `No unit${(ctx.params["plan.area"] || []).length ? " in the planning area" : ""} has reached its planning date yet.`, el("div", {}, ctl, list),
    [key("gl-sw-ratio", "Car demand ÷ practical capacity (line = 1, capacity fully used)"), key("gl-sw-over", "Demand above capacity")],
    () => table(["Unit", "State", "Shortage (central)", "Act by", "Selected sites", "₹ lakh", "People beyond", "Newly reached"], all.map((r) => [r.name, r.state, r.central, r.decision ?? "—", fmt(r.sites), fmt(r.cost, 1), fmt(r.beyond), fmt(r.reached)])),
    ["Act-by dates are model-derived (modelled shortage month − lead time − grid delay). They are not statutory or official deadlines.", `Lead time ${ctx.params["delivery.lead"]} months (provisional); dates after ${mon(ctx.unitValidatedTo)} rest on the unvalidated forecast.`, "District unit = RTO group; demand is by registering office (estimate).", "Statutory connection deadlines (KERC SoP 2022: 7/15/30 clear working days) are a different thing."]);
}

// 6. Money: where it goes, and what other budgets buy (separate engine runs)
function chartMoney(ctx, F, tip) {
  const { out, params: p } = ctx, pl = out.planner, H = 64, L = 4, R = 4;
  const sub = { A: 0, B: 0, C: 0 }; for (const st of pl.sites) if (st.role !== "redundancy" && st.intervention !== "upgrade") sub[st.category] += st.cost.public;
  const segs = [["A", sub.A, "gl-f-a", `Category A sites (100% public)`], ["B", sub.B, "gl-f-b", "Category B sites (public share)"], ["C", sub.C, "gl-f-c", "Category C sites (public share)"], ...(F.upgrades ? [["upgrade", pl.measures.upgradeCost, "gl-f-up", "Upgrades of listed sites"]] : []), ["backup", pl.redundancy.cost, "gl-f-bk", "Back-up sites"], ["verify", F.verifyL, "gl-f-ver", "Field verification"], ["operator", F.operatorL, "gl-f-op", "Operators"]].filter((x) => x[1] > 0);
  const tot = segs.reduce((t, x) => t + x[1], 0) || 1, sx = (v) => (v / tot) * (W - L - R);
  const s = svg("svg", { viewBox: `0 0 ${W} ${H}`, class: "gl-svg", role: "img", "aria-label": `Funding: ${money(F.publicL)} public and ${money(F.operatorL)} from operators, ${money(F.totalL)} in all` });
  let acc = 0; for (const [k, v, cls, label] of segs) { const r = svg("rect", { x: L + sx(acc), y: 18, width: Math.max(1, sx(v)), height: 22, class: cls, "data-fund": k }); tip.bind(r, () => [label, money(v), `${fmt((100 * v) / tot, 0)}% of the total`]); s.append(r); acc += v; }
  const pubW = sx(F.publicL); s.append(svg("text", { x: L, y: 12, class: "gl-val" }, `Public ${money(F.publicL)}`), svg("text", { x: W - R, y: 12, class: "gl-val", "text-anchor": "end" }, `Operators ${money(F.operatorL)}`), svg("line", { x1: L + pubW, x2: L + pubW, y1: 14, y2: 44, class: "gl-split" }), svg("text", { x: L, y: 56, class: "gl-ax" }, `Total ${money(F.totalL)} for ${fmt(F.sites)} sites${ok(F.people) ? `, ${count(F.people)} people newly within reach` : ""}`));
  // other budgets: the current plan plus engine reruns with only the budget changed
  const fixed = !!(pl.goal || pl.siteTarget), runs = [...(ctx.reruns || []).map((r) => ({ budget: r.budget, sites: r.sites, people: r.people, cur: false })), { budget: p["plan.budget"], sites: F.sites, people: F.people, cur: true }].filter((r, i, a) => a.findIndex((z) => z.budget === r.budget) === i).sort((a, b) => a.budget - b.budget);
  const maxS = Math.max(1, ...runs.map((r) => r.sites));
  const budgets = fixed ? el("p", { class: "sw-small", text: "A site target or coverage goal is set, so the budget does not limit the plan: other budgets would buy the same sites." }) : runs.length < 2 ? el("p", { class: "sw-small", text: "Calculating what other budgets buy…" })
    : el("div", { class: "gl-budgets", "data-budget-runs": "" }, runs.map((r, i) => { const prev = runs[i - 1];
      return el("div", { class: `gl-bud${r.cur ? " is-cur" : ""}` }, el("span", { class: "gl-bud-l", text: `${money(r.budget)}${r.cur ? " (this plan)" : ""}` }), el("span", { class: "gl-bud-bar" }, el("i", { style: `width:${(100 * r.sites) / maxS}%` })),
        el("span", { class: "gl-bud-v" }, el("b", { text: `${fmt(r.sites)} sites` }), el("small", { text: ok(r.people) ? `${count(r.people)} people` : "" })),
        prev ? el("small", { class: "gl-bud-d", text: `next ${money(r.budget - prev.budget)}: +${fmt(r.sites - prev.sites)} sites${ok(r.people) && ok(prev.people) ? `, +${count(r.people - prev.people)} people` : ""}` }) : el("small", { class: "gl-bud-d", text: "" })); }));
  const pp = ok(F.people) && F.people > 0 ? (F.publicL * 1e5) / F.people : null;
  return chart("money", "What does it cost, and what would more money buy?", `${money(F.totalL)} in all: ${money(F.publicL)} public and ${money(F.operatorL)} from operators${pp ? `; ₹${fmt(pp, 0)} public per person newly within reach` : ""}.`, el("div", {}, s, el("h5", { class: "gl-sub", text: "Other budgets (separate engine runs, budget only)" }), budgets),
    [key("gl-sw-fa", "Category A"), key("gl-sw-fb", "B"), key("gl-sw-fc", "C"), F.upgrades ? key("gl-sw-fup", "Upgrades") : null, key("gl-sw-fbk", "Back-ups"), key("gl-sw-fver", "Field checks"), key("gl-sw-fop", "Operators")],
    () => table(["Item", "₹ lakh"], [["Public: new sites (A/B/C)", fmt(pl.newSites.cost - pl.measures.upgradeCost, 1)], ...(F.upgrades ? [["Public: upgrades of listed sites", fmt(pl.measures.upgradeCost, 1)]] : []), ["Public: back-ups", fmt(pl.redundancy.cost, 1)], ["Public: field verification", fmt(F.verifyL, 1)], ["Public outlay", fmt(F.publicL, 1)], ["Operator contribution", fmt(F.operatorL, 1)], ["Total (public + operators)", fmt(F.totalL, 1)], ...runs.filter((r) => !r.cur).map((r) => [`Rerun at ₹${fmt(r.budget)} lakh: sites / people`, `${fmt(r.sites)} / ${fmt(r.people)}`])]),
    [`Benchmark costs, not quotes: every new site costs ${money(out.costs.per.C.total)} (grid connection: ${out.costs.upstreamSource}); the budget is not a sanction.`, `Category A is ${pct(pl.measures.catAShare)} of subsidy (cap ${pct(p["plan.catACap"])}).`, "Additional funding to close the whole gap is not estimated by the engine; the reruns above show what larger budgets buy.", "Operator viability is not assessed here (Phase 4 operator economics is illustrative)."]);
}

const CHART_ORDER = { budget: ["money", "demand", "sites", "districts", "coverage", "fleet"], gap: ["demand", "sites", "districts", "coverage", "money", "fleet"], geo: ["coverage", "districts", "sites", "money", "demand", "fleet"], demand: ["fleet", "demand", "districts", "sites", "money", "coverage"], goal: ["coverage", "sites", "money", "demand", "districts", "fleet"] };
const CHARTS = { demand: chartDemand, fleet: chartFleet, sites: chartSites, coverage: chartCoverage, districts: chartDistricts, money: chartMoney };

export function renderGlance(host, ctx) {
  const tip = ctx.tip, { out, cmp, params: p, status } = ctx;
  const F = facts(out, ctx), C = cmp && cmp !== out && !ctx.scopeDiffers ? facts(cmp, ctx) : null, intents = orderedIntent(p, ctx.defaults, ctx.last && ctx.last.id), f = F.f;
  const chip = el("span", { class: `it-chip it-chip-${status.kind}`, "data-impact-status": status.kind, text: status.kind === "current" ? "Current" : status.kind === "updating" ? "Updating: figures below are for the previous setting" : `Failed: ${status.text}` });
  const verdictShort = short(f), pl = out.planner;
  const verdict = el("div", { class: `gl-verdict ${f.ratioAtCommission === null ? "" : verdictShort ? "is-bad" : "is-good"}`, "data-verdict": "" },
    el("b", { text: f.ratioAtCommission === null ? "Verdict not available" : verdictShort ? `Not enough charging when the selected sites are ready (${mon(f.commission)})` : `Enough charging when the selected sites are ready (${mon(f.commission)})` }),
    el("span", { text: `${fmt(F.sites)} sites selected (not approved) for ${money(F.publicL)} public · ${F.gunsH > 0 ? `≈ ${fmt(F.gunsH)} more chargers still needed in ${mon(F.gapAt)}` : `no statewide gap in ${mon(F.gapAt)}`} · ${fmt(F.unitsShortAfter)} district units still short. Modelled, unvalidated.` }));
  const lens = el("p", { class: "gl-lens", "data-intent": intents.join(" ") }, "Showing first: ", intents.map((i) => el("span", { class: "gl-lens-chip", text: INTENT_LABEL[i] })), el("span", { class: "gl-lens-cmp", text: ctx.scopeDiffers ? " · The comparison plan covers a different area, so changes are not shown." : C ? ` · Changes vs ${ctx.compareLabel}` : "" }));
  const act = actFirstPanel(ctx);
  const defs = kpiDefs(ctx, F, C), kpis = el("div", { class: "gl-kpis", "data-kpis": "" }, pickKpis(intents).map((k) => card(k, defs[k], tip)));
  const order = CHART_ORDER[intents[0]] || CHART_ORDER.gap;
  const charts = el("div", { class: "gl-charts" }, order.map((k) => CHARTS[k](ctx, F, tip)));
  const limits = el("details", { class: "gl-more" }, el("summary", { text: "What these figures rest on" }), el("ul", {}, [
    "Listed is not operational: no source records operating status for individual sites.", "Practical capacity is modelled and unvalidated: no session, queue or per-charger energy data exist.",
    "Grid proximity is not grid headroom.", "Light-EV supply is incomplete and its ratings have no stated unit: no light-EV requirement is shown.",
    `The forecast is validated to ${mon(ctx.validatedTo)}; later horizons are scenarios, and the private-car and e-auto paths in them are provisional.`, "Planner backtest: the pre-registered test was not met; see Advanced validation.",
    pl.eligibleCount < pl.poolSize ? `${fmt(pl.eligibleCount)} of ${fmt(pl.poolSize)} candidate premises are eligible under the current premise, land and grid rules.` : null,
    pl.warnings.length ? `Planner warnings: ${pl.warnings.slice(0, 3).join("; ")}` : null,
    "Region-state thresholds and the lead time are provisional design choices.", "Not available: operator viability, a site-level deployment pipeline, CO₂ savings."].filter(Boolean).map((t) => el("li", { text: t }))));
  const sens = el("div", { class: "it-sens" });
  const tech = ctx.analyst ? el("details", { class: "gl-more", "data-analyst": "" }, el("summary", { text: "Technical details (Analyst mode)" }),
    el("p", { class: "sw-small", text: `Compared with: ${ctx.compareLabel} · registrations to ${ctx.registrationsThrough} · config ${ctx.configHash} · run ${ctx.stamp} · engine trace: ${ctx.trace || "—"}` }),
    el("p", { class: "sw-small", text: `Forecast: interval ${p["demand.interval"]}, quantile ${p["demand.quantile"]}, fleet basis ${p["demand.fleetBasis"]}, retirement ${p["demand.retirement"]}. Norms: spacing ${p["norm.spacing"]} km, urban basis ${p["norm.urbanBasis"]}, access ${p["access.threshold"]} km, detour × ${p["access.detour"]}, weighting ${p["demand.weighting"]}.` }),
    el("p", { class: "sw-small", text: `Thresholds: pressure quantile ${p["states.pressureQ"]}, capacity ratio ${p["states.capRatio"]}, rising ratio ${p["states.risingRatio"]}, trend ${p["states.trendMethod"]}, minimum registrations ${p["states.minReg"]} (provisional).` }),
    el("p", { class: "sw-small", text: `Q = w × a × 24 h × n × p_del × min(H/24, ρ*(n, P_wait)/k). Operating share ${fmt(ctx.availability, 4)}; at the horizon nameplate ${fmt(ctx.nameplate)} and operational ${fmt(ctx.operational)} kWh/day. BESCOM FY24 metered utilisation ${fmt(100 * ctx.M.cfg.energy.capacity_model.observed_utilisation_24h.base, 1)}% (diagnostic).` }),
    el("div", { class: "sw-actions" }, el("button", { type: "button", class: "sw-btn sw-btn-small", "data-action": "sensitivity-bracket", onclick: () => ctx.onBracket(sens) }, "Compute capacity sensitivity bracket"), el("button", { type: "button", class: "sw-btn sw-btn-small", "data-action": "extend-curve", onclick: () => ctx.onExtend() }, "Add a rerun at 3× budget")), sens) : null;
  host.replaceChildren(el("div", { class: "gl" }, el("div", { class: "gl-status" }, chip), verdict, act, lens, kpis, charts, limits, tech));
  return F;
}
// "Act first": the district units that must decide soonest, each with its reason, pinned under the verdict (B1, B4, H3)
function actFirstPanel(ctx) {
  const all = actFirstRows(ctx), due = all.filter((r) => r.due), area = (ctx.params["plan.area"] || []).length > 0;
  const rows = (due.length ? due : all.filter((r) => r.decision)).slice(0, 5), more = (due.length || all.filter((r) => r.decision).length) - rows.length;
  const head = due.length ? `${fmt(due.length)} of ${fmt(all.length)} district units${area ? " in the planning area" : ""} must decide now` : rows.length ? `No district unit${area ? " in the planning area" : ""} has reached its planning date; the next to decide:` : `No district unit${area ? " in the planning area" : ""} has a planning date before the forecast end.`;
  const reason = (r) => [r.state, ok(r.ratio) ? `car demand ${fmt(r.ratio, 2)} × practical capacity` : null, `shortage (central) ${String(r.central).replace(/\d{4}-\d{2}/, mon)}`, r.sites ? `${fmt(r.sites)} site${r.sites === 1 ? "" : "s"} in this plan` : "no site in this plan"].filter(Boolean).join(" · ");
  return el("section", { class: "gl-act", "data-act-first": due.length, "aria-labelledby": "gl-act-t" },
    el("div", { class: "gl-act-head" }, el("b", { id: "gl-act-t" }, icon("alerts"), "Act first"), el("span", { text: head })),
    rows.length ? el("ol", { class: "gl-act-list" }, rows.map((r) => el("li", {}, el("button", { type: "button", class: "gl-act-row", "data-act-unit": r.i, onclick: () => ctx.onSelectUnit(r.i) },
      el("span", { class: "gl-act-n" }, el("b", { text: r.name }), el("em", { class: r.due ? "is-due" : "", text: r.decision === "now" ? "Act now" : r.due ? `Overdue since ${mon(r.decision)}` : `Act by ${mon(r.decision)}` })),
      el("small", { text: reason(r) }))))) : null,
    el("div", { class: "sw-actions" }, ctx.onActFirstView ? el("button", { type: "button", class: "sw-btn sw-btn-small", "data-action": "act-first-map", onclick: () => ctx.onActFirstView() }, `All ${fmt(all.length)} on the map by planning date`) : null,
      ctx.onUnitsTab ? el("button", { type: "button", class: "sw-btn sw-btn-small", "data-action": "act-first-table", onclick: () => ctx.onUnitsTab() }, more > 0 ? `${fmt(more)} more: District units table` : "District units table") : null),
    el("p", { class: "sw-small", text: `Planning date = modelled shortage month − ${ctx.params["delivery.lead"]}-month lead time${ctx.params["delivery.gridDelay"] ? ` − ${ctx.params["delivery.gridDelay"]}-month grid delay` : ""}. Model dates, not statutory deadlines.` }));
}

// the month the selected sites are assumed ready, for callers that need it without rendering
export const completionMonth = (today, p) => monthAdd(today, p["delivery.lead"] + (p["delivery.gridDelay"] || 0));
