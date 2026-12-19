// Portion 4 decision support: calculations only (no DOM). Everything here is a rerun of, or a reading from, the planning engine.
import { Grid, gridCell } from "./engine-core.js";
import { same, PRIORITIES } from "./simple-view.js";

const pause = () => new Promise((r) => setTimeout(r, 0));
/** Run jobs [{params, take}] one per tick, then restore the engine cache for the current plan. step returning false stops. */
export async function runJobs(engine, params, jobs, step = () => true) {
  for (let i = 0; i < jobs.length; i++) { if (step(i, jobs.length) === false) return false; jobs[i].take(engine.run({ ...params, ...jobs[i].params }).out); await pause(); }
  engine.run(params); return true;
}
export const facts = (o) => ({ sites: o.planner.measures.sites, cost: o.planner.totalPublic, people: o.planner.measures.peopleReached, km: o.planner.measures.corridorKmClosed, squares: o.planner.measures.urbanCells });
const kept = (base, o) => { let n = 0; for (const id of base.planner.chosenIds) if (o.planner.chosenIds.has(id)) n++; return base.planner.chosenIds.size ? n / base.planner.chosenIds.size : 1; };

// ---------------- robust sites: the plan under five documented profiles (officer document, section 6.3)
export const PROFILES = [
  { id: "current", label: "Current plan", set: {} },
  { id: "conservative", label: "Conservative evidence", set: { "demand.quantile": "p10", "supply.include": ["bee"], "norm.urbanBasis": "kgis_ulb" } },
  { id: "prudent", label: "Prudent capacity", set: { "demand.quantile": "p90", "cap.scenario": "low", "cap.service": 0.2 } },
  { id: "public", label: "Public land only", set: { "land.screen": "public" } },
  { id: "grid", label: "Grid cautious", set: { "grid.maxSubKm": 5 } },
  { id: "fair", label: "Fair spread", set: PRIORITIES.fair.set },
];
/** Sites by how many profiles select them. A robust site is robust to assumptions only: land, grid and access are still to be checked. */
export async function robustSites(engine, params, out, step) {
  const defs = new Map(engine.PARAMS.map((d) => [d.id, d])), usable = PROFILES.filter((p) => Object.entries(p.set).every(([id, v]) => defs.has(id) && (defs.get(id).type !== "select" || defs.get(id).options.some((o) => same(o[0], v)))));
  const hits = new Map([...out.planner.chosenIds].map((id) => [id, ["current"]]));
  const ok = await runJobs(engine, params, usable.slice(1).map((p) => ({ params: p.set, take: (o) => { for (const id of o.planner.chosenIds) if (hits.has(id)) hits.get(id).push(p.id); } })), step);
  if (!ok) return null;
  const n = usable.length, classOf = (k) => (k === n ? "every" : k > n / 2 ? "most" : "some");
  return { profiles: usable.map(({ id, label }) => ({ id, label })), sites: new Map([...hits].map(([id, list]) => [id, { count: list.length, of: n, cls: classOf(list.length), missing: usable.filter((p) => !list.includes(p.id)).map((p) => p.label) }])) };
}

// ---------------- what would change the plan, and what information would be worth
const V = (id, value, why) => ({ id, value, why });
/** Stress test kept from the retired grade control (grade A): drop every listing found in fewer than two of BEE, OCM and OSM (added to the plan's own edits). */
export const corroboratedOnly = (p, M) => { const e = p["supply.editsOn"] ? p["supply.edits"] : { removed: [], upgraded: [], added: [] }; return { "supply.editsOn": true, "supply.edits": { ...e, removed: [...new Set([...e.removed, ...M.sites.filter((s) => [1, 2, 4].filter((b) => s.sources & b).length < 2).map((s) => s.id)])] } }; };
/** A variation's settings: one setting, or several when its value is a function of the plan (the grade-A stress test). */
const patchOf = (v, p, M) => (typeof v.value === "function" ? v.value(p, M) : { [v.id]: v.value });
const changes = (v, p, M) => Object.entries(patchOf(v, p, M)).some(([k, x]) => !same(p[k], x));
export const VARIATIONS = [V("demand.quantile", "p10", "EV growth is low"), V("demand.quantile", "p90", "EV growth is high"), V("access.threshold", 5, "only 5 km counts as within reach"), V("access.threshold", 20, "20 km counts as within reach"), V("norm.spacing", 25, "highway sites are needed only every 25 km"),
  V("demand.weighting", "place_type", "demand follows town type, not population"), V("norm.urbanBasis", "kgis_ulb", "every town-council area counts as urban"), V("supply.edits", corroboratedOnly, "only chargers listed in at least two sources really exist"), V("grid.maxSubKm", 5, "sites must be within 5 km of a substation"), V("plan.unconfirmed", true, "premises with unconfirmed access are allowed"), V("cost.otherFunding", 4, "each site gets ₹4 lakh more public money")];
/** One change at a time: share of the plan's sites kept, biggest movers first. */
export async function whatChanges(engine, params, out, step) {
  const rows = [], ids = new Set(engine.PARAMS.map((d) => d.id)), base = facts(out);
  const ok = await runJobs(engine, params, VARIATIONS.filter((v) => ids.has(v.id) && changes(v, params, engine.M)).map((v) => ({ params: patchOf(v, params, engine.M), take: (o) => rows.push({ ...v, kept: kept(out, o), facts: facts(o) }) })), step);
  return ok ? { base, rows: rows.sort((a, b) => a.kept - b.kept) } : null;
}
/** Data requests the project has drafted or listed as blocked, each tied to the settings the answer would fix. runs = null: no calculation possible. */
export const DATA_REQUESTS = [
  { id: "status", ask: "Which listed chargers work today", who: "Operators, OMCs, BESCOM", runs: [V("supply.edits", corroboratedOnly), V("supply.include", ["bee"])], shows: "If single-source listings turned out not to exist" },
  { id: "access", ask: "Which parking areas, depots and fire stations the public may enter", who: "Local bodies, transport undertakings", runs: [V("plan.unconfirmed", true)], shows: "If all of them were open" },
  { id: "grid", ask: "Spare load at substations and transformers", who: "ESCOMs", runs: [V("grid.maxSubKm", 5), V("grid.maxSubKm", 2)], shows: "If only sites near a substation could connect (distance stands in for headroom)" },
  { id: "urban", ask: "The notified urban areas", who: "Urban Development Department", runs: [V("norm.urbanBasis", "kgis_ulb")], shows: "If every town-council area were notified" },
  { id: "demandNote", ask: "Grid connection estimates per site", who: "ESCOMs", runs: [V("cost.upstream", 4), V("cost.upstream", 16)], shows: "If connections cost about half or twice the estimate" },
  { id: "growth", ask: "EV registrations after September 2026", who: "VAHAN (monthly)", runs: [V("demand.quantile", "p10"), V("demand.quantile", "p90")], shows: "If growth follows the low or the high forecast" },
  { id: "sanctioned", ask: "Sites already sanctioned under FAME-II, PM E-DRIVE or OMC schemes", who: "MHI, nodal agency, OMCs", runs: null, shows: "Could remove planned sites that duplicate them; which ones cannot be known without the list" },
  { id: "title", ask: "Land title and encumbrance", who: "Revenue Department", runs: null, shows: "Could remove any planned site; no calculation possible" },
  { id: "sessions", ask: "Charging sessions and energy per station", who: "Operators", runs: null, shows: "Would test the capacity model, which today is unvalidated" },
];
export async function dataValue(engine, params, out, step) {
  const rows = DATA_REQUESTS.map((r) => ({ ...r, effects: [] })), jobs = [];
  for (const r of rows) for (const v of r.runs || []) if (changes(v, params, engine.M)) jobs.push({ params: patchOf(v, params, engine.M), take: (o) => r.effects.push({ moved: 1 - kept(out, o), people: facts(o).people - facts(out).people }) });
  if (!(await runJobs(engine, params, jobs, step))) return null;
  for (const r of rows) r.moved = r.effects.length ? Math.max(...r.effects.map((e) => e.moved)) : null;
  return rows.sort((a, b) => (b.moved ?? -1) - (a.moved ?? -1));
}

// ---------------- the cost of a constraint: the same plan without it
export function activeConstraints(p, PARAMS) {
  const d = new Map(PARAMS.map((x) => [x.id, x])), list = [], add = (on, label, relax) => on && list.push({ label, relax });
  add(!p["plan.unconfirmed"], "Only premises with confirmed public access", { "plan.unconfirmed": true });
  add(p["plan.catACap"] < 1, `At most ${Math.round(100 * p["plan.catACap"])}% of subsidy to Category A`, { "plan.catACap": 1 });
  add(p["plan.redundancyShare"] > 0, `${Math.round(100 * p["plan.redundancyShare"])}% of the budget for back-up sites`, { "plan.redundancyShare": 0 });
  add(p["plan.floor"] > 0, `At least ${p["plan.floor"]} site${p["plan.floor"] === 1 ? "" : "s"} in every district unit`, { "plan.floor": 0 });
  add(p["land.screen"] !== "off", "Public land or premises only", { "land.screen": "off" });
  add(p["grid.maxSubKm"] !== null, `Within ${p["grid.maxSubKm"]} km of a substation`, { "grid.maxSubKm": null });
  add(p["grid.dtScreen"] !== null, "Near a large BESCOM transformer", { "grid.dtScreen": null });
  add(p["grid.constrained"].length > 0, `${p["grid.constrained"].length} grid-constrained district unit(s) left out`, { "grid.constrained": [] });
  add(Object.keys(p["plan.unitCaps"]).length > 0, "District budget caps", { "plan.unitCaps": {} });
  add(p["plan.locks"].locked.length > 0, `${p["plan.locks"].locked.length} committed site(s)`, { "plan.locks": { ...p["plan.locks"], locked: [] } });
  add(p["plan.locks"].excluded.length > 0, `${p["plan.locks"].excluded.length} site(s) ruled out by an officer`, { "plan.locks": { ...p["plan.locks"], excluded: [] } });
  add(d.has("plan.kinds") && d.get("plan.kinds").def.some((k) => !p["plan.kinds"].includes(k)), "Only some premise types", { "plan.kinds": d.get("plan.kinds").def });
  return list;
}
export async function constraintCosts(engine, params, out, step) {
  const rows = [], base = facts(out);
  const ok = await runJobs(engine, params, activeConstraints(params, engine.PARAMS).map((c) => ({ params: c.relax, take: (o) => rows.push({ ...c, without: facts(o), changed: 1 - kept(out, o) }) })), step);
  return ok ? { base, rows } : null;
}

// ---------------- someone else's list
const REQUIRED = ["site_ref", "latitude", "longitude"];
export function parseSiteList(text) {
  const lines = text.replace(/^﻿/, "").split(/\r?\n/).filter((l) => l.trim() && !l.startsWith("#"));
  const cells = (l) => { const o = []; let c = "", q = false; for (let i = 0; i < l.length; i++) { const ch = l[i]; if (q) { if (ch === '"') { if (l[i + 1] === '"') { c += '"'; i++; } else q = false; } else c += ch; } else if (ch === '"') q = true; else if (ch === ",") { o.push(c); c = ""; } else c += ch; } return [...o, c].map((x) => x.trim()); };
  if (!lines.length) return { error: "The file is empty." };
  const head = cells(lines[0]).map((h) => h.toLowerCase()), miss = REQUIRED.filter((r) => !head.includes(r)); if (miss.length) return { error: `Missing column${miss.length > 1 ? "s" : ""}: ${miss.join(", ")}.` };
  if (lines.length > 2001) return { error: "The list is too long: 2,000 sites at most." };
  const rows = [], rejected = [], seen = new Set();
  lines.slice(1).forEach((l, i) => { const r = Object.fromEntries(cells(l).map((v, k) => [head[k], v])), lat = Number(r.latitude), lon = Number(r.longitude), no = (why) => rejected.push({ line: i + 2, ref: r.site_ref || "", why });
    if (!r.site_ref) return no("no site_ref"); if (seen.has(r.site_ref)) return no("site_ref used twice"); if (r.latitude === "" || r.longitude === "" || !Number.isFinite(lat) || !Number.isFinite(lon)) return no("latitude or longitude is not a number");
    const cat = (r.subsidy_category_claimed || "").toUpperCase(); if (cat && !["A", "B", "C"].includes(cat)) return no("category is not A, B or C");
    seen.add(r.site_ref); rows.push({ ref: r.site_ref, name: r.site_name || "", lat, lon, cat: cat || null, capex: r.capex_inr_lakh ? Number(r.capex_inr_lakh) : null }); });
  return { rows, rejected };
}
const inRing = (x, y, ring) => { let s = false; for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) { const [x1, y1] = ring[i], [x2, y2] = ring[j]; if (y1 > y !== y2 > y && x < ((x2 - x1) * (y - y1)) / (y2 - y1) + x1) s = !s; } return s; };
const unitAt = (M, lat, lon) => { const d = M.b.districts.find((z) => z.rings.reduce((s, r) => s !== inRing(lon, lat, r), false)); return d ? d.unit : -1; };
/** Coverage of any set of points under the current settings, with the same rules the planner uses for its own candidates. */
export function evaluateSites(M, out, params, points) {
  const S = M.S, P = M.P, cfg = M.cfg, gapIds = []; for (let i = 0; i < S.n; i++) if (out.corridorGap.gap[i]) gapIds.push(i);
  const all = new Grid(S.lat, S.lon, Array.from({ length: S.n }, (_, i) => i), 5), gaps = new Grid(S.lat, S.lon, gapIds, 5), und = []; for (let i = 0; i < P.n; i++) if (out.access.under[i] && P.unit[i] >= 0) und.push(i);
  const set = new Grid(P.lat, P.lon, und, 5), r = params["access.threshold"] / params["access.detour"], half = params["norm.spacing"] / 2, buf = cfg.norms.corridor_buffer_km.value, people = params["demand.weighting"] === "population_raw" ? P.popRaw : P.pop;
  const done = { km: new Set(), set: new Set(), cell: new Set() }, cands = new Grid(M.cands.map((c) => c.lat), M.cands.map((c) => c.lon), M.cands.map((c) => c.idx), 5);
  const total = { km: 0, people: 0, settlements: 0, squares: 0 };
  const sites = points.map((p) => {
    const near = out.supply.pubGrid.nearest(p.lat, p.lon, 0.1), c = cands.nearest(p.lat, p.lon, 0.1), cand = c ? M.cands[c[0]] : null;
    const drawn = unitAt(M, p.lat, p.lon), unit = drawn >= 0 || !cand ? drawn : cand.unit; // map outlines are simplified; a held premise knows its unit exactly
    if (unit < 0 && !cand) return { ...p, unit, outside: true, adds: null }; // a held premise on the border may lie outside every district outline
    const roads = new Set(all.within(p.lat, p.lon, buf).map(([j]) => S.corr[j])), adds = { km: 0, people: 0, settlements: 0, squares: 0 };
    for (const [j] of gaps.within(p.lat, p.lon, half)) if (roads.has(S.corr[j]) && !done.km.has(j)) { done.km.add(j); adds.km += S.len[j]; }
    for (const [j] of set.within(p.lat, p.lon, r)) if (!done.set.has(j)) { done.set.add(j); adds.settlements++; adds.people += people[j]; }
    const cell = M.cellIndex.get(gridCell(p.lat, p.lon, cfg.norms.urban_cell_km.value).join(",")); if (cell !== undefined && out.urbanGap.gapSet.has(cell) && !done.cell.has(cell)) { done.cell.add(cell); adds.squares++; }
    for (const k of Object.keys(total)) total[k] += adds[k];
    return { ...p, unit, adds, duplicate: near ? { id: out.supply.pub[near[0]].id, m: Math.round(near[1] * 1000) } : null, candidate: cand, inPlan: !!cand && out.planner.chosenIds.has(cand.id), cost: out.costs.per[p.cat || (cand && cand.category0) || "C"].public };
  });
  const inside = sites.filter((s) => !s.outside);
  return { sites, total, cost: inside.reduce((t, s) => t + s.cost, 0), outside: sites.length - inside.length };
}
/** Advice per site, from stated facts only. An officer decides. */
export function siteAdvice(s) {
  if (s.outside) return { advice: "Reject", why: "Outside Karnataka's district units" };
  if (s.duplicate) return { advice: "Reject", why: `A listed charger (${s.duplicate.id}) is ${s.duplicate.m} m away` };
  if (s.candidate && s.candidate.accessStatus === "excluded") return { advice: "Reject", why: `Public access ruled out: ${s.candidate.accessReason}` };
  if (!(s.adds.km || s.adds.settlements || s.adds.squares)) return { advice: "Reject", why: "Adds no coverage beyond listed chargers and earlier sites on the list" };
  if (s.candidate && s.candidate.accessStatus === "unconfirmed") return { advice: "Check first", why: `Public access not confirmed: ${s.candidate.accessReason}` };
  return s.inPlan ? { advice: "Accept", why: "Also in the current plan" } : { advice: "Consider", why: "Adds coverage, but the planner prefers other sites for the same money" };
}
/** The submitted list against the planner's best list for the same public money. */
export function reviewList(engine, params, out, rows) {
  const M = engine.M, r = evaluateSites(M, out, params, rows);
  const best = engine.run({ ...params, "plan.budget": r.cost, "plan.siteTarget": null, "plan.goal": null, "plan.corridor": null, "plan.area": [], "plan.town": null, "plan.verifyShare": 0, "plan.interventions": "new", "plan.locks": { locked: [], excluded: [] } }).out; engine.run(params);
  const g = new Grid(rows.map((x) => x.lat), rows.map((x) => x.lon), rows.map((_, i) => i), 5), overlap = best.planner.sites.filter((s) => g.nearest(s.lat, s.lon, 0.1)).length;
  const b = best.planner.measures; return { ...r, best: { sites: b.sites, cost: b.publicCost, km: b.corridorKmClosed, people: b.peopleReached, settlements: b.settlementsReached, squares: b.urbanCells, overlap, missed: best.planner.sites.filter((s) => !g.nearest(s.lat, s.lon, 0.1)).slice(0, 10) } };
}

// ---------------- work packets
const LAND = { fuel: "Fuel station owner or oil company", bus_station: "Bus stand owner (KSRTC, sister corporation or local body)", parking: "Parking owner or local body", post_office: "India Post", courthouse: "Court administration and PWD", townhall: "Local body or department in occupation", public_building: "Department in occupation",
  railway_station: "Indian Railways", metro_station: "BMRCL", stu_bus_terminal: "Transport undertaking", stu_depot: "Transport undertaking", stu_vacant_land: "Transport undertaking", truck_terminal: "Truck terminal operator", existing_site: "Present charger operator" };
export function workPackets(M, out) {
  const rows = out.shortage.rows, escom = new Map(), land = new Map(), put = (map, key, s) => { if (!map.has(key)) map.set(key, []); map.get(key).push(s); };
  for (const s of out.planner.sites) { const by = s.unit >= 0 ? rows[s.unit].shortage.car.decision : null, r = { ...s, unitName: s.unit >= 0 ? M.units[s.unit].name : "", by };
    put(escom, s.context.escom ? `${s.context.escom} · ${s.context.escomSection || "section not held"}` : "ESCOM not held (CESC area or outside the section maps)", r); put(land, LAND[s.kind] || "Department in occupation", r); }
  const pack = (map, action) => [...map].map(([name, sites]) => ({ name, action, sites, first: sites.map((s) => s.by).filter(Boolean).sort().at(0) || null })).sort((a, b) => b.sites.length - a.sites.length || (a.name < b.name ? -1 : 1));
  return { escom: pack(escom, "Feasibility report: spare capacity, connection route and estimate"), land: pack(land, "No-objection for a public charging site, with public access hours and permission to dig") };
}
