// Scenario Workspace views for two planning decisions, drawn only from engine outputs:
//   D10 corridor planning  -> corridorPicker (control) and corridorView (Highways tab)
//   D7  upgrade or build   -> compareInterventions (engine runs) and interventionView (Upgrade or build tab)
// Design system: p.13 applied filters, p.14 tables and charts, p.17 corridor line, p.20 patterns C and E (Fix > Upgrade > Open access > Build).
import { corridorTowns } from "../engine/engine-core.js";

const NS = "http://www.w3.org/2000/svg";
const svg = (tag, attrs = {}, ...kids) => { const e = document.createElementNS(NS, tag); for (const [k, v] of Object.entries(attrs)) e.setAttribute(k, v); for (const c of kids) e.append(c instanceof Node ? c : document.createTextNode(String(c))); return e; };
const lakh = (fmt, v) => `₹${fmt(v, v >= 100 ? 0 : 1)} lakh`;

// ------------------------------------------------------------------ D10
export const corridorLabel = (s) => (!s ? "All highways" : `${s.name}${s.from || s.to ? ` ${s.from || "start"} → ${s.to || "end"}` : " (whole length)"}, ${s.directions === "either" ? "one side" : "both sides"}`);

/** Highway, section ends and side rule. onPick(selection or null). */
export function corridorPicker({ el, M, value, gaps, onPick, id }) {
  const names = M.b.corridors || [], num = (n) => +(n.match(/\d+/) || [0])[0];
  const order = names.map((n, i) => i).sort((a, b) => (names[a].startsWith("NH") ? 0 : 1) - (names[b].startsWith("NH") ? 0 : 1) || num(names[a]) - num(names[b]) || (names[a] < names[b] ? -1 : 1));
  const v = value || { name: "", from: null, to: null, directions: "each" }, towns = v.name ? corridorTowns(M, v.name) : [];
  const opt = (val, label, cur) => el("option", { value: val, selected: (cur || "") === val }, label);
  const road = el("select", { id, "aria-label": "Highway", "data-corridor": "name", onchange: (e) => onPick(e.target.value ? { name: e.target.value, from: null, to: null, directions: v.directions || "each" } : null) },
    opt("", "All highways (statewide plan)", v.name), order.map((i) => opt(names[i], `${names[i].replaceAll(",", " / ")} · ${Math.round(gaps[i].gapKm)} km gap`, v.name)));
  if (!v.name) return el("div", { class: "sw-corridor" }, road);
  const end = (key, other, label) => el("label", {}, label, el("select", { "data-corridor": key, onchange: (e) => onPick({ ...v, [key]: e.target.value || null }) },
    opt("", "The far end", v[key]), towns.filter((t) => t.name !== v[other]).map((t) => opt(t.name, t.name, v[key]))));
  return el("div", { class: "sw-corridor" }, road, el("div", { class: "sw-corridor-ends" }, end("from", "to", "From"), end("to", "from", "To")),
    // One Side / Both Sides: "both" = each carriageway needs its own site (a site serves the side it is mapped on); "one" = a site anywhere serves both
    el("div", { class: "sw-seg", role: "radiogroup", "aria-label": "Sides of the road", "data-corridor": "directions" }, [["each", "Both sides", "A charger is needed on each side of the road"], ["either", "One side", "A charger on either side serves both directions"]].map(([k, l, t]) =>
      el("button", { type: "button", role: "radio", "aria-checked": String((v.directions || "each") === k), class: (v.directions || "each") === k ? "is-on" : "", title: t, "data-sides": k, onclick: () => onPick({ ...v, directions: k }) }, l))),
    el("button", { type: "button", class: "sw-btn sw-btn-small", "data-action": "corridor-clear", onclick: () => onPick(null) }, "Back to statewide plan"));
}

const dirName = (c, d) => (c.bothDirections ? `${d === 0 ? c.start : c.end} → ${d === 0 ? c.end : c.start}` : "Either side");

/** Road strip: kilometres left to right, one lane per direction (India keeps left), gaps, listed DC sites and planned sites. */
function strip(c, sites, towns, onSite) {
  const W = 960, H = c.bothDirections ? 190 : 140, L = 16, R = 16, max = Math.max(c.lengthKm, 1), x = (km) => L + (Math.max(0, Math.min(max, km)) / max) * (W - L - R);
  const lanes = c.bothDirections ? [78, 112] : [92], y = (d) => (d === -1 || !c.bothDirections ? (lanes[0] + lanes.at(-1)) / 2 : lanes[d]); // drawn as on a map with the start on the left: keep-left traffic towards the end uses the upper carriageway
  const g = svg("svg", { viewBox: `0 0 ${W} ${H}`, class: "po-strip", role: "img", "aria-label": `${c.name} from ${c.start} to ${c.end}: ${sites.length} planned sites along ${Math.round(c.lengthKm)} km` });
  lanes.forEach((ly, d) => { g.append(svg("line", { x1: x(0), x2: x(max), y1: ly, y2: ly, class: "po-road" })); if (c.bothDirections) g.append(svg("text", { x: d ? W - R : L, y: d ? ly + 32 : ly - 24, class: "po-dir", "text-anchor": d ? "end" : "start" }, d ? `← to ${c.start}` : `to ${c.end} →`)); });
  for (const s of c.segs) g.append(svg("line", { x1: x(s.fromKm), x2: Math.max(x(s.toKm), x(s.fromKm) + 3), y1: lanes[s.dir] ?? lanes[0], y2: lanes[s.dir] ?? lanes[0], class: "po-gap" }));
  let last = -99; for (const t of towns) { const tx = x(t.km); g.append(svg("line", { x1: tx, x2: tx, y1: lanes[0] - 8, y2: lanes.at(-1) + 8, class: "po-tick" })); if (tx - last < 74) continue; last = tx; g.append(svg("text", { x: tx, y: 24, class: "po-town", "text-anchor": tx < 50 ? "start" : tx > W - 50 ? "end" : "middle" }, t.name)); }
  for (const s of c.listed) if (s.dc && s.km !== null) g.append(svg("circle", { cx: x(s.km), cy: y(s.dir), r: 3.2, class: "po-listed" }));
  sites.forEach((s) => { const m = svg("g", { class: `po-site${s.intervention === "upgrade" ? " is-upgrade" : ""}`, tabindex: 0, role: "button", "aria-label": `Site ${s.rank}, km ${Math.round(s.corridorKmAt)}, ${dirName(c, s.corridorDir)}`, transform: `translate(${x(s.corridorKmAt)},${y(s.corridorDir)})` }, svg("circle", { r: 8 }), svg("text", { y: 3.5, "text-anchor": "middle" }, s.rank));
    m.addEventListener("click", () => onSite(s)); m.addEventListener("keydown", (e) => { if (e.key === "Enter") onSite(s); }); g.append(m); });
  for (const f of [0, 0.25, 0.5, 0.75, 1]) g.append(svg("text", { x: x(f * max), y: H - 6, class: "po-axis", "text-anchor": f === 0 ? "start" : f === 1 ? "end" : "middle" }, `${Math.round(f * max)} km`));
  return g;
}

export function corridorView({ el, table, fmt, M, out, cmp, onSite, onTarget }) {
  const c = out.corridorPlan; if (!c) return null;
  const sites = out.planner.sites.slice().sort((a, b) => a.corridorKmAt - b.corridorKmAt), tot = (k) => c.directions.reduce((t, d) => t + d[k], 0), gap = tot("gapKm"), closed = tot("closedKm");
  const ups = sites.filter((s) => s.intervention === "upgrade").length, per = c.bothDirections ? ", counting each direction" : "";
  const towns = out.scope.townsKm.filter((t) => t.km >= 0 && t.km <= c.lengthKm);
  const between = (x) => { const a = towns.filter((t) => t.km <= x.fromKm + 1).at(-1), b = towns.find((t) => t.km >= x.toKm - 1); return `${a ? a.name : c.start} and ${b ? b.name : c.end}`; };
  const finding = gap < 0.5 ? `${c.name}, ${c.start} to ${c.end}, already has a listed DC charger within spacing all along. Any sites below add access, not highway coverage.`
    : `${fmt(sites.length)} site${sites.length === 1 ? "" : "s"} for ${lakh(fmt, c.publicCost)} would close ${fmt(closed)} of ${fmt(gap)} km of gap on ${c.name} from ${c.start} to ${c.end}${per}.`;
  const next = gap < 0.5 ? null : c.sitesToCloseAll ? `${c.sitesToCloseAll < sites.length ? `The first ${c.sitesToCloseAll} close` : "That is"} everything the eligible sites can close${c.closableAll ? "" : `; ${fmt(gap - tot("closableKm"))} km has no eligible site within spacing`}.${c.sitesToCloseAll < sites.length ? " Later ones only add access." : ""}`
    : `More sites would close more: eligible sites could reach ${fmt(tot("closableKm"))} of the ${fmt(gap)} km. Spacing alone implies about ${c.norm} sites.`;
  const cc = cmp && cmp !== out ? cmp.corridorPlan : null;
  return el("section", { class: "po-panel", "data-corridor-plan": "", "aria-label": "Corridor plan" },
    el("h4", { text: finding }), next ? el("p", { class: "sw-small" }, next, c.sitesToCloseAll && c.sitesToCloseAll < sites.length ? el("button", { type: "button", class: "sw-btn sw-btn-small", "data-action": "corridor-trim", onclick: () => onTarget(c.sitesToCloseAll) }, `Keep the first ${c.sitesToCloseAll}`) : null) : null,
    c.controlledSites ? el("p", { class: "sw-small po-warn", "data-controlled": "", text: `${fmt(c.controlledSites)} of the ${fmt(sites.length)} sites sit beside an access-controlled road. Check that drivers can reach them from the highway before relying on this plan.` }) : null,
    ...out.planner.warnings.slice(0, 2).map((w) => el("p", { class: "sw-small po-warn", text: w })),
    el("div", { class: "po-strip-wrap" }, strip(c, sites, towns, onSite)),
    el("p", { class: "it-legend" }, el("span", {}, el("i", { class: "po-k po-k-gap" }), `More than ${c.spacing / 2} km from a listed DC site`), el("span", {}, el("i", { class: "po-k po-k-listed" }), "Listed DC site (not verified working)"), el("span", {}, el("i", { class: "po-k po-k-site" }), "Planned new site, by selection order"), ups ? el("span", {}, el("i", { class: "po-k po-k-up" }), "Planned upgrade") : null),
    table(["Direction", "Road km", "Gap km", "Closed by plan", "Closable by eligible sites", "Listed DC sites", "Sites implied by spacing"], c.directions.map((d) => [dirName(c, d.dir), fmt(d.km), fmt(d.gapKm, 1), fmt(d.closedKm, 1), fmt(d.closableKm, 1), fmt(d.listedDc), fmt(d.norm)])),
    c.segs.length ? el("div", {}, el("h5", { text: "Stretches without a fast charger within spacing" }),
      table(["Direction", "From km", "To km", "Between", "Gap km"], c.segs.filter((x) => x.km >= 0.5).map((x) => [dirName(c, x.dir), fmt(x.fromKm), fmt(x.toKm), between(x), fmt(x.km, 1)]))) : null,
    cc ? el("div", { "data-corridor-compare": "" }, el("h5", { text: "Against the comparison plan" }), table(["", "This plan", "Comparison"], [["Section", `${c.name} ${c.start} → ${c.end}`, `${cc.name} ${cc.start} → ${cc.end}`], ["Sites", fmt(sites.length), fmt(cmp.planner.sites.length)], ["Public cost ₹ lakh", fmt(c.publicCost, 1), fmt(cc.publicCost, 1)],
      ["Gap km", fmt(gap, 1), fmt(cc.directions.reduce((t, d) => t + d.gapKm, 0), 1)], ["Gap km closed", fmt(closed, 1), fmt(cc.directions.reduce((t, d) => t + d.closedKm, 0), 1)], ["People newly within reach", fmt(out.planner.measures.peopleReached), fmt(cmp.planner.measures.peopleReached)]])) : null,
    el("h5", { text: "By district unit along the road" }),
    table(["District unit", "Road km", "Gap km", "Closed by plan", "Listed DC sites", "Planned sites", "Public ₹ lakh", "ESCOM of planned sites"], c.units.filter((u) => u.km > 0.5 || u.sites).map((u) => [u.ui >= 0 ? M.units[u.ui].name : "Outside district units", fmt(u.km), fmt(u.gapKm, 1), fmt(u.closedKm, 1), fmt(u.listedDc), fmt(u.sites), fmt(u.cost, 1), u.escoms.length ? u.escoms.join(", ") : "—"])),
    el("h5", { text: "Planned sites in road order" }),
    table(["Km", "Site", "Serves", "Action", "District unit", "Public ₹ lakh", "Highway entry", "Selected"], sites.map((s) => [fmt(s.corridorKmAt), s.name || `${s.kind.replace("_", " ")} (unnamed)`, s.corridorDir === -1 ? (c.bothDirections ? "Side unclear: counted for both" : "Both") : dirName(c, s.corridorDir), s.intervention === "upgrade" ? "Upgrade" : "New", s.unit >= 0 ? M.units[s.unit].name : "—", fmt(s.cost.public, 1), s.corridorControlled ? "Check: beside an access-controlled road" : "Not checked", `#${s.rank}`]), (i) => onSite(sites[i])),
    el("details", { class: "it-limits" }, el("summary", { text: "What this plan rests on" }), el("ul", {}, [
      `Road geometry is OpenStreetMap (S23). The mapped road is ${fmt(c.mappedKm)} km because old road and bypass both count where both carry the highway number${c.joinedKm > 0.5 ? `; ${fmt(c.joinedKm, 1)} km of breaks in the tagging are bridged to trace the route and are not counted as road` : ""}.`,
      "Which direction a site serves comes from the side of the road it is mapped on. Medians, service roads and entry points are not checked.",
      c.controlledKm > 0.5 ? `${fmt(c.controlledKm)} km of this section is access-controlled. ${fmt(c.controlledSites)} planned site${c.controlledSites === 1 ? " sits" : "s sit"} beside it and may not be reachable from the highway.` : "No access-controlled stretch is tagged on this section.",
      "Highway need is the spacing rule (MoP 2024, clause 11(1)(b)). No traffic or EV count for this highway is held, so no corridor demand is shown.",
      "Listed is not operational. If a listed DC site does not work, the gap is longer than shown."].map((t) => el("li", { text: t })))));
}

// ------------------------------------------------------------------ D7
const OPTIONS = [["new", "Build new only"], ["mixed", "Upgrade or build"], ["upgrade", "Upgrade only"]];
const ONLY = (k) => ({ "plan.wCorridor": 0, "plan.wUrban": 0, "plan.wSettlement": 0, "plan.wCapacity": 0, [k]: 1 });
const PRIORITIES = [["now", "Current priorities", null, (o) => o.planner.objective, null], ["people", "Bring chargers within reach", ONLY("plan.wSettlement"), (o) => o.planner.measures.peopleReached, "people"],
  ["highway", "Close highway gaps", ONLY("plan.wCorridor"), (o) => o.planner.measures.corridorKmClosed, "km"], ["capacity", "Add car capacity where short", ONLY("plan.wCapacity"), (o) => o.planner.measures.capacityServed, "kWh/day"]];
export const MATERIAL = 0.01; // differences below 1% are within what the greedy planner can resolve

/** Which option serves one measure best; a lead under 1% is reported as no real difference. */
export function verdict(v) {
  const base = v.new || 0, best = Math.max(v.new, v.mixed, v.upgrade);
  if (!(best > 0)) return { pick: null, text: "Nothing to gain" };
  if (v.mixed > base * (1 + MATERIAL) && v.mixed >= v.upgrade * (1 - MATERIAL)) return { pick: "mixed", text: "Upgrade or build" };
  if (v.upgrade > base * (1 + MATERIAL)) return { pick: "upgrade", text: "Upgrade only" };
  return { pick: "new", text: v.upgrade >= base * (1 - MATERIAL) ? "No real difference" : "Build new" };
}

/** All engine runs the view needs, one per tick so the page stays responsive. step(done, total) returns false to stop. */
export async function compareInterventions(engine, params, step) {
  const jobs = [], B = params["plan.budget"], horizon = params["demand.horizon"];
  const take = (o) => ({ m: o.planner.measures, cost: o.planner.totalPublic, objective: o.planner.objective, capacity: (o.impact.planned.find((x) => x.month === horizon) || o.impact.planned.at(-1)).plannedCapacity, sites: o.planner.sites, warnings: o.planner.warnings });
  const res = { options: {}, priority: {}, budget: {}, grid: [], access: null };
  for (const [k] of OPTIONS) jobs.push([{ "plan.interventions": k }, (o) => { res.options[k] = take(o); (res.priority.now ||= {})[k] = o.planner.objective; (res.budget[B] ||= {})[k] = o.planner.objective; }]);
  for (const [p, , set, val] of PRIORITIES.slice(1)) for (const [k] of OPTIONS) jobs.push([{ ...set, "plan.interventions": k }, (o) => { (res.priority[p] ||= {})[k] = val(o) || 0; }]);
  for (const b of [B / 2, B * 2]) for (const [k] of OPTIONS) jobs.push([{ "plan.budget": b, "plan.interventions": k }, (o) => { (res.budget[b] ||= {})[k] = o.planner.objective; }]);
  for (const g of [0.5, 0.2]) jobs.push([{ "plan.interventions": "mixed", "cost.upgradeGrid": g }, (o) => { res.grid.push({ share: g, upgrades: o.planner.measures.upgrades, sites: o.planner.measures.sites }); }]);
  jobs.push([{ "supply.include": [...new Set([...params["supply.include"], "private"])] }, (o) => { res.access = { sites: engine.M.sites.filter((s) => s.access === "restricted").length, beyond: o.access.popBeyond, gapKm: o.corridorGap.gapKm }; }]);
  for (let i = 0; i < jobs.length; i++) { if (step(i, jobs.length) === false) return null; jobs[i][1](engine.run({ ...params, ...jobs[i][0] }).out); await new Promise((r) => setTimeout(r, 0)); }
  return res;
}

export function interventionView({ el, table, fmt, M, out, params, result, running, onRun, onUse, onSite }) {
  const head = [el("p", { class: "sw-small", text: "Should the same money upgrade chargers that are already listed, or build new sites? Both use your current budget, highway scope, weights and rules. An upgrade means one more car DC gun at a listed public site." })];
  const run = el("button", { type: "button", class: "sw-btn sw-btn-primary", disabled: !!running, "data-action": "compare-interventions", onclick: onRun }, running ? `Comparing… ${running}` : result ? "Compare again" : "Compare the options");
  const unknown = el("div", {}, el("h5", { text: "Not known for any listed site" }), table(["What an upgrade depends on", "Who holds it", "How the plan treats it"], [
    ["Whether the charger works today", "Operators, OMCs, BESCOM EV Mithra", "Listed is not operational; field checks are budgeted separately"], ["Spare sanctioned load or transformer room", "ESCOMs", `Charged ${fmt(100 * params["cost.upgradeGrid"])}% of a new connection (Phase 4 setting)`],
    ["Space for another gun, and the owner's consent", "Site owner or operator", "Not checked"], ["MHI sanction for the upgrade", "MHI, through the nodal agency", "Costed at Category C shares: proposals to upgrade are admitted (BESCOM EoI clause 5.5), but MHI decides each one"], ["What a repair would cost", "Operators", "No repair cost is held, so repairs are not costed"]]));
  if (!result) return el("section", { class: "po-panel", "data-interventions": "" }, ...head, run, unknown);
  const r = result.options, n = r.new, m = r.mixed, u = r.upgrade, pv = verdict(result.priority.now), scoped = !!out.corridorPlan;
  const dP = m.m.peopleReached - n.m.peopleReached, dK = m.m.corridorKmClosed - n.m.corridorKmClosed, word = (v, unit) => (Math.abs(v) < 0.5 ? null : `${v > 0 ? "" : "but "}${fmt(Math.abs(v))} ${v > 0 ? "more" : "fewer"} ${unit}`);
  const moves = [[dK, "km of highway gap closed"], [dP, "people brought within reach"]].sort((a, b) => b[0] - a[0]).map(([v, t]) => word(v, t)).filter(Boolean);
  const title = !m.m.upgrades ? "Upgrades do not earn a place: every rupee does more as a new site" : pv.pick === "new" ? `Upgrades change little: ${fmt(m.m.upgrades)} would be chosen, with under 1% overall gain`
    : `Mixing in ${fmt(m.m.upgrades)} upgrade${m.m.upgrades === 1 ? "" : "s"} scores ${fmt(100 * (result.priority.now.mixed / Math.max(1e-9, result.priority.now.new) - 1), 1)}% higher than building new only, for the same money`;
  const ladder = [["Fix", out.planner.verification.sites ? `${fmt(out.planner.verification.sites)} field checks` : "No field checks planned", `${fmt(out.planner.verification.eligible)} listed car sites need one first. Repairs cannot be counted: no site status is held.`],
    ["Upgrade", `${fmt(m.m.upgrades)} sites`, m.m.upgrades ? `In the best mix, ${lakh(fmt, m.m.upgradeCost)} public` : "None chosen in the best mix"],
    ["Open access", `${fmt(result.access.sites)} restricted sites`, out.access.popBeyond - result.access.beyond >= 1 ? `Opening them reaches ${fmt(out.access.popBeyond - result.access.beyond)} more people. Cost and consent not held.` : "Opening them would bring nobody new within reach"],
    ["Build new", `${fmt(m.m.sites - m.m.upgrades)} sites`, `In the best mix, ${lakh(fmt, m.m.publicCost - m.m.upgradeCost)} public`]];
  const row = (label, f) => [label, ...OPTIONS.map(([k]) => f(r[k]))], chosen = m.sites.filter((s) => s.intervention === "upgrade");
  const budgets = Object.keys(result.budget).map(Number).sort((a, b) => a - b), pct = (v) => (v.new > 0 ? `${v.mixed >= v.new ? "+" : "−"}${fmt(Math.abs(100 * (v.mixed / v.new - 1)), 1)}%` : "—");
  return el("section", { class: "po-panel", "data-interventions": "" }, el("h4", { text: title }), moves.length && m.m.upgrades ? el("p", { text: `It is a trade: ${moves.join(", ")}. The score weighs both by your current priorities.` }) : null, ...head, run,
    el("ol", { class: "po-ladder" }, ladder.map(([t, v, d], i) => el("li", { class: i === 3 ? "is-build" : "" }, el("span", { text: t }), el("b", { text: v }), el("small", { text: d })))),
    table(["For the same budget", ...OPTIONS.map(([, l]) => l)], [row("New sites / upgrades", (x) => `${fmt(x.m.sites - x.m.upgrades)} / ${fmt(x.m.upgrades)}`), row("Public money ₹ lakh", (x) => fmt(x.cost)), row("Operator share ₹ lakh", (x) => fmt(x.m.operatorShare)), row("People newly within reach (est.)", (x) => fmt(x.m.peopleReached)),
      row(`Highway gap km closed${scoped ? " (one count per road km)" : ""}`, (x) => fmt(x.m.corridorKmClosed)), row("Town squares covered", (x) => fmt(x.m.urbanCells)), row(`Car capacity added, kWh/day at ${params["demand.horizon"]} (modelled)`, (x) => fmt(x.capacity)),
      ["", ...OPTIONS.map(([k]) => (params["plan.interventions"] === k ? el("b", { text: "In use" }) : el("button", { type: "button", class: "sw-btn sw-btn-small", "data-use": k, onclick: () => onUse(k) }, "Use this")))]]),
    u.cost < params["plan.budget"] * 0.98 ? el("p", { class: "sw-small", text: `Upgrading only runs out of useful sites at ${lakh(fmt, u.cost)}: the rest of the budget has nothing to buy.` }) : null,
    el("h5", { text: "When does the answer change?" }),
    table(["If you put first", "Best choice", "Gain from allowing upgrades"], PRIORITIES.map(([k, l]) => [l, verdict(result.priority[k]).text, pct(result.priority[k])])),
    table(["At a budget of", "Best choice", "Gain from allowing upgrades"], budgets.map((b) => [lakh(fmt, b), verdict(result.budget[b]).text, pct(result.budget[b])])),
    el("p", { class: "sw-small", text: `Grid cost decides much of this. Upgrades chosen if one needs ${fmt(100 * params["cost.upgradeGrid"])}% of a new connection's grid work: ${fmt(m.m.upgrades)}${result.grid.map((g) => `; ${fmt(100 * g.share)}%: ${fmt(g.upgrades)}`).join("")}. The real share is unknown for every site.` }),
    chosen.length ? el("div", {}, el("h5", { text: `Upgrades in the best mix (first ${Math.min(25, chosen.length)} of ${fmt(chosen.length)})` }),
      table(["Listed site", "District unit", "Chargers listed", "Evidence grade", "What the upgrade adds", "Grid distance", "ESCOM"], chosen.slice(0, 25).map((s) => { const t = M.sites[M.items[s.i].siteIdx];
        return [t.id, s.unit >= 0 ? M.units[s.unit].name : "—", Object.entries(t.ch).filter(([, v]) => v !== 0).map(([k, v]) => `${k.replace("_", " ")}${v === null ? "" : ` × ${v}`}`).join(", "), t.grade, [s.covers.corridorKm ? `${fmt(s.covers.corridorKm)} km of highway gap` : null, s.covers.settlements ? `${fmt(s.covers.settlements)} settlements within reach` : null].filter(Boolean).join(", ") || "capacity", s.subKm === null ? "not held" : `${fmt(s.subKm, 1)} km to ${s.gridLabel}`, s.context.escom || "no data"]; }), (i) => onSite(chosen[i]))) : null,
    unknown);
}
