// Canvas map for the scenario workspace. Draws only engine outputs (no independent values):
// district-unit choropleths, gap layers, settlements, listed chargers, candidates, the planned
// portfolio and its difference from the comparison scenario. No basemap or external tiles.
import { project, unproject, sameScope } from "../engine/engine-core.js";
import { createBasemap } from "./basemap.js";

// Canvas palette = the design-system tokens (src/design-system.css). Semantics are fixed across layers: critical red = worse
// outcome, success green = better, Cobalt = neutral magnitude, Copper = priority / decision, Silver/Mist = none.
export const TOK = { navy: "#101827", graphite: "#1d2b3d", steel: "#344b66", cobalt: "#4b78b8", cobalt100: "#dce6f3", cobalt200: "#b4c9e6", cobalt300: "#6f95cc", cobalt600: "#3f67a0", cobalt800: "#2b4a77",
  copper: "#d98558", copper100: "#f6e1d5", copper700: "#a65a33", mist: "#e9eef3", cloud: "#f5f7fa", silver: "#d4dce5", slate: "#657487", slate300: "#8a98ab", ink: "#182536",
  success: "#648c7a", successLight: "#c9dbd2", warning: "#d6a04b", critical: "#c65d5d", critical700: "#a94848", criticalLight: "#edc4c4", white: "#ffffff" };
const STATE_COLORS = {
  "Critical shortage": TOK.critical700, "Existing shortage": TOK.critical, "Imminent risk": TOK.copper, "Emerging shortage": TOK.warning,
  "Possible mismatch": TOK.slate300, "Growth zone": TOK.cobalt200, "Busy, served": TOK.successLight, "Low priority": TOK.mist, "Unknown (evidence too weak)": TOK.silver,
};
const GAP_COLORS = { "short in all scenarios": TOK.critical700, "verify first": TOK.warning, "at risk": TOK.copper100, sufficient: TOK.successLight };
// layered capacity model: where demand sits against operational / practical capacity (central)
const BAND_COLORS = { "exceeds operational capacity": TOK.critical700, "above practical capacity": TOK.critical, "within practical capacity": TOK.successLight,
  "below viability utilisation": TOK.cobalt100, "no compatible capacity listed": TOK.slate300, "no demand, no listed capacity": TOK.mist };
const SEQ = [TOK.mist, TOK.cobalt200, TOK.cobalt300, TOK.cobalt600, TOK.cobalt800];      // neutral magnitude (more is not better or worse)
const SEQ_RED = [TOK.copper100, "#edb89c", TOK.copper, TOK.critical, TOK.critical700];  // more is worse (gaps, shortfalls, people left out)
const NO_DATA = TOK.silver;
const fmt = (v, d = 0) => (v === null || v === undefined || Number.isNaN(v) ? "—" : Number(v).toLocaleString("en-IN", { maximumFractionDigits: d, minimumFractionDigits: d }));

function bins(values, palette) {
  const v = values.filter((x) => x !== null && Number.isFinite(x)).sort((a, b) => a - b);
  if (!v.length) return { color: () => NO_DATA, legend: [{ color: NO_DATA, label: "no data" }] };
  const max = v[v.length - 1], min = v[0], d = max < 10 ? 2 : 0;
  if (max === min) return { color: (x) => (x === null || !Number.isFinite(x) ? NO_DATA : palette[2]), legend: [{ color: palette[2], label: `${fmt(max, d)} (all units)` }] };
  // quantile breaks: equal numbers of district units per class, so differences between units stay visible (one large unit no longer flattens the rest)
  const q = (f) => v[Math.min(v.length - 1, Math.floor(f * v.length))];
  const edges = [...new Set(palette.map((_, i) => q(i / palette.length)))];
  const pal = edges.length < palette.length ? palette.slice(palette.length - edges.length) : palette;
  const color = (x) => { if (x === null || !Number.isFinite(x)) return NO_DATA; let k = 0; while (k + 1 < edges.length && x >= edges[k + 1]) k++; return pal[k]; };
  const counts = edges.map(() => 0); v.forEach((x) => { let k = 0; while (k + 1 < edges.length && x >= edges[k + 1]) k++; counts[k]++; });
  const legend = edges.map((e, i) => ({ color: pal[i], label: `${fmt(e, d)}–${fmt(i + 1 < edges.length ? edges[i + 1] : max, d)} (${counts[i]} unit${counts[i] === 1 ? "" : "s"})`, n: counts[i] })).filter((l) => l.n > 0);
  if (values.some((x) => x === null || !Number.isFinite(x))) legend.push({ color: NO_DATA, label: "no data" });
  return { color, legend, classing: "quantile classes (equal numbers of units)" };
}

// Intelligence Lookup: unit colours from any per-unit value list (same quantile classes as the workspace metrics)
export function valueSpec(values, label, red = false, d = 0) { const b = bins(values, red ? SEQ_RED : SEQ); return { label, value: (r, ui) => values[ui], color: (r, ui) => b.color(values[ui]), legend: b.legend, classing: b.classing, fmt: (x) => fmt(x, d) }; }
const QUIET = { label: "District units (outline only)", value: () => null, color: () => TOK.mist, legend: [], fmt: () => "" };
const specOf = (data) => (data.lookup ? data.lookup.unit || (data.lookup.quiet ? QUIET : metricSpec(data.metric, data.out, data.cmp)) : metricSpec(data.metric, data.out, data.cmp));

// metric -> {label, value(row,ui), color(row,ui), legend, fmt}
export function metricSpec(metric, out, cmp) {
  const rows = out.shortage.rows, pu = out.planner.perUnit;
  const present = (fn) => new Set(rows.map((r, ui) => fn(r, ui)));
  const cat = (fn, colors, label, order) => { const have = present(fn); return { label, value: fn, color: (r, ui) => colors[fn(r, ui)] || NO_DATA,
    legend: (order || Object.keys(colors)).filter((k) => have.has(k)).map((k) => ({ color: colors[k], label: k })), fmt: (x) => x }; };
  const seq = (fn, label, palette, d = 0, unit = "") => { const b = bins(rows.map((r, ui) => fn(r, ui)), palette); return { label, value: fn, color: (r, ui) => b.color(fn(r, ui)), legend: b.legend, classing: b.classing, fmt: (x) => `${fmt(x, d)}${unit}` }; };
  switch (metric) {
    case "stateCar": return cat((r) => r.state.car.state, STATE_COLORS, "Region state (car family)");
    case "stateLev": return cat((r) => r.state.lev.state, STATE_COLORS, "Region state (light EV)");
    case "capGapCar": return cat((r) => r.capGap.car, GAP_COLORS, "Capacity gap (car): demand above capacity in LOW / CENTRAL / HIGH listing scenarios", ["short in all scenarios", "verify first", "at risk", "sufficient"]);
    case "ratioCar": return seq((r) => r.ratio.car, out.statewide.capacityModel === "layered" ? "Demand / practical capacity, car (central)" : "Demand / capacity ratio, car (central)", SEQ_RED, 2, "×");
    case "bandCar": case "bandLev": { const f = metric === "bandCar" ? "car" : "lev";
      return cat((r) => (r.measures ? r.measures[f].band : "previous model: no band"), BAND_COLORS, `Capacity band (${f === "car" ? "car" : "light EV"}): demand vs operational and practical capacity; 'exceeds operational' = not servable by listed chargers even at full occupancy (check demand and inventory)`); }
    case "shortageCar": {
      const yr = (r) => { const s = r.shortage.car.byScenario.central; return s.startsWith("already") ? "Already short" : /^\d{4}/.test(s) ? (s < "2028" ? "Short by 2027" : s < "2030" ? "Short 2028–29" : "Short 2030") : s.startsWith("no compatible") ? "No compatible capacity" : "Not before 2030-12"; };
      return cat(yr, { "Already short": TOK.critical700, "Short by 2027": TOK.critical, "Short 2028–29": TOK.copper, "Short 2030": TOK.copper100, "Not before 2030-12": TOK.successLight, "No compatible capacity": TOK.slate300 }, "Car shortage date (central capacity, P-path)");
    }
    case "decisionCar": {
      const end = out.fleet.months[0];
      const f = (r) => { const d = r.shortage.car.decision; if (d === "now") return "Decide now (already short)"; if (!d) return "No decision date"; return d < end ? "Decision date passed" : d <= `${+end.slice(0, 4) + 1}${end.slice(4)}` ? "Within 12 months" : "Later"; };
      return cat(f, { "Decide now (already short)": TOK.critical700, "Decision date passed": TOK.critical, "Within 12 months": TOK.copper, Later: TOK.copper100, "No decision date": TOK.successLight }, "Planning-date urgency (modelled shortage − lead time; not a statutory deadline)");
    }
    case "addlCar": return seq((r) => r.addl.car, "Additional car chargers needed in unit (selected capacity)", SEQ_RED, 0);
    case "demand": case "demandCar": return seq((r) => r.demand.car, "Public charging demand, cars (kWh/day; registering-office estimate)", SEQ, 0, " kWh/d");
    case "demandLev": return seq((r) => r.demand.lev, "Public charging demand, 2W/3W (kWh/day; light-EV supply data incomplete)", SEQ, 0, " kWh/d");
    case "access": return seq((r, ui) => out.access.unitShare[ui], `Share of settlement ${out.access.weighting === "population" ? "population" : "place-type weight"} beyond access threshold`, SEQ_RED, 2);
    case "population": return seq((r, ui) => (out.access.unitPop ? out.access.unitPop[ui] : null), "Population (WorldPop 2025, estimate)", SEQ, 0);
    case "regsPerK": return seq((r, ui) => (out.access.unitPop && out.access.unitPop[ui] > 0 ? (1000 * r.last12) / out.access.unitPop[ui] : null), "EV registrations, last 12 months, per 1,000 people", SEQ, 2);
    case "peopleBeyond": return seq((r, ui) => (out.access.unitPopBeyond ? out.access.unitPopBeyond[ui] : null), "People beyond access threshold (WorldPop 2025, estimate)", SEQ_RED, 0);
    case "corridorGap": return seq((r, ui) => out.corridorGap.unitKm[ui], "Corridor DC-gap km (norm spacing)", SEQ_RED, 0, " km");
    case "gddpShare": return seq((r, ui) => (out.unitEcon && out.unitEcon[ui] ? out.unitEcon[ui].gddpShare : null), "Share of state GSDP, 2024-25 (Economic Survey 2025-26; context)", SEQ, 1, "%");
    case "msmePerK": return seq((r, ui) => (out.unitEcon && out.unitEcon[ui] && out.unitEcon[ui].msmeUnits !== null && out.access.unitPop && out.access.unitPop[ui] > 0 ? (1000 * out.unitEcon[ui].msmeUnits) / out.access.unitPop[ui] : null),
      "Udyam MSME units per 1,000 people (Dec 2025; population WorldPop estimate)", SEQ, 1);
    case "sites": return seq((r, ui) => pu[ui].sites, "Planned new sites (portfolio)", SEQ, 0);
    case "spend": return seq((r, ui) => pu[ui].cost, "Planned public site spend (₹ lakh, excl. field verification)", SEQ, 0);
    case "deltaSites": {
      const f = (r, ui) => pu[ui].sites - (cmp ? cmp.planner.perUnit[ui].sites : pu[ui].sites);
      const c = (x) => (x > 0 ? (x > 3 ? TOK.success : TOK.successLight) : x < 0 ? (x < -3 ? TOK.critical : TOK.criticalLight) : TOK.mist);
      const all = [{ color: TOK.success, label: "+4 or more", t: (x) => x > 3 }, { color: TOK.successLight, label: "+1 to +3", t: (x) => x > 0 && x <= 3 }, { color: TOK.mist, label: "no change", t: (x) => x === 0 }, { color: TOK.criticalLight, label: "−1 to −3", t: (x) => x < 0 && x >= -3 }, { color: TOK.critical, label: "−4 or fewer", t: (x) => x < -3 }];
      const vals = rows.map((r, ui) => f(r, ui));
      return { label: "Change in planned sites vs comparison", value: f, color: (r, ui) => c(f(r, ui)), fmt: (x) => (x > 0 ? `+${x}` : `${x}`), legend: all.filter((l) => vals.some(l.t)) };
    }
    default: return metricSpec("stateCar", out, cmp);
  }
}

export function createScenarioMap(root, M, { onSelect, legend }) {
  const canvas = root.querySelector("canvas"), tip = root.querySelector("[data-map-tip]"), legendEl = legend;
  const ctx = canvas.getContext("2d");
  // street base map (separate canvas below; provider replaceable in basemap.js); built-in base when unavailable
  const base = createBasemap(root, { onChange: () => { syncBaseToggle(); draw(); } });
  // no on/off control (removed at the user's request): the street map is always on; the root flags when tiles fall back to the built-in base
  if (!base.isOn()) base.setOn(true);
  function syncBaseToggle() { const off = base.isOn() && !base.active() && base.status().skipped !== "no_provider"; root.classList.toggle("is-basemap-unavailable", off);
    root.title = off ? "Street tiles unavailable here (offline, refused, or opened from disk without a key): the built-in base is shown" : ""; }
  syncBaseToggle();
  const KM_PER_DEG_LON = project(0, 1)[0], KM_PER_DEG_LAT = project(1, 0)[1]; // inverse of the engine projection (separable)
  const districts = M.b.districts.map((d) => ({ ...d, proj: d.rings.map((ring) => ring.map(([lon, lat]) => project(lat, lon))) }));
  for (const d of districts) {
    let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
    d.proj.forEach((r) => r.forEach(([x, y]) => { x0 = Math.min(x0, x); x1 = Math.max(x1, x); y0 = Math.min(y0, y); y1 = Math.max(y1, y); }));
    d.bbox = [x0, y0, x1, y1];
  }
  const all = districts.reduce((b, d) => [Math.min(b[0], d.bbox[0]), Math.min(b[1], d.bbox[1]), Math.max(b[2], d.bbox[2]), Math.max(b[3], d.bbox[3])], [Infinity, Infinity, -Infinity, -Infinity]);
  const proj = (lat, lon) => project(lat, lon);
  const sP = Array.from({ length: M.S.n }, (_, i) => proj(M.S.lat[i], M.S.lon[i]));
  const pP = Array.from({ length: M.P.n }, (_, i) => proj(M.P.lat[i], M.P.lon[i]));
  // WorldPop display grid (S37, 2 km cells): density classes on a log scale, drawn under every point layer
  const POP = M.b.population ? M.b.population.rows.map(([lat, lon, n, raw]) => ({ xy: proj(lat, lon), n, raw })) : [];
  const POP_KM = M.b.population ? M.b.population.grid_km : 2, POP_AREA = POP_KM * POP_KM;
  // translucent so the unit colours stay readable underneath; the sparsest class is not drawn
  const POP_CLASSES = [[25, null, "< 25 people/km² (not drawn)"], [100, "rgba(16,24,39,.06)", "25–100"], [400, "rgba(16,24,39,.12)", "100–400"],
    [1600, "rgba(16,24,39,.20)", "400–1,600"], [Infinity, "rgba(16,24,39,.30)", "≥ 1,600 people/km²"]]; // grey stipple: never competes with the choropleth
  const popColour = (n) => { const d = n / POP_AREA; for (const [lim, c] of POP_CLASSES) if (d < lim) return c; return POP_CLASSES.at(-1)[1]; };
  // S68 K-GIS layers (display; polygons simplified about 30 m in the bundle)
  const L1 = M.b.phase1_layers || null;
  const KV_COLOURS = { 66: TOK.slate300, 110: TOK.slate, 220: TOK.steel, 400: TOK.navy, 765: TOK.navy }; // greys by voltage: no clash with outcome colours
  const KPTCL = L1 ? L1.kptcl.rows.map(([lat, lon, kv, proposed, name]) => ({ xy: proj(lat, lon), kv, proposed: !!proposed, name })) : [];
  const projPolys = (rows, nameAt) => rows.map((r) => ({ name: r[0], type: nameAt ? r[1] : null, rings: r.at(-1).map((ring) => ring.map(([lon, lat]) => proj(lat, lon))) }));
  const ULB = L1 ? projPolys(L1.ulb.rows, true) : [], KIADB = L1 ? projPolys(L1.kiadb.rows, false) : [];
  // S70: Assembly Constituency outlines (K-GIS). Geography only: no EV, demand or charger value belongs to a constituency
  const AC = M.b.assembly_constituencies ? projPolys(M.b.assembly_constituencies.rows, true).map((g, i) => { const big = g.rings.reduce((a, b) => (b.length > a.length ? b : a)), xs = big.map((p) => p[0]), ys = big.map((p) => p[1]);
    return { ...g, pc: M.b.assembly_constituencies.rows[i][2], x: (Math.min(...xs) + Math.max(...xs)) / 2, y: (Math.min(...ys) + Math.max(...ys)) / 2 }; }) : [];
  // S69: K-GIS public premises (points) and GHSL non-residential built-up on the 2 km grid (display)
  const PREM_COLOURS = { stu_bus_terminal: TOK.steel, stu_depot: TOK.steel, stu_vacant_land: TOK.steel, truck_terminal: TOK.steel, railway_station: TOK.steel, metro_station: TOK.steel }; // one family; kind on hover
  const PREM = L1 && L1.public_premises ? L1.public_premises.rows.map(([id, lat, lon, kind, name, op]) => ({ xy: proj(lat, lon), id, kind, name, op })) : [];
  const NRES = L1 && L1.nres_grid ? L1.nres_grid.rows.map(([lat, lon, a, b]) => ({ xy: proj(lat, lon), a, b })) : [];
  const NRES_KM = L1 && L1.nres_grid ? L1.nres_grid.grid_km : 2;
  // classes on non-residential built-up share of the 2 km cell (m2 / 4 km2)
  const NRES_CLASSES = [[0.002, null, "< 0.2% of land (not drawn)"], [0.01, "rgba(52,75,102,.12)", "0.2–1%"], [0.03, "rgba(52,75,102,.22)", "1–3%"],
    [0.08, "rgba(52,75,102,.32)", "3–8%"], [Infinity, "rgba(52,75,102,.45)", "≥ 8% of land non-residential built-up"]];
  const nresColour = (m2) => { const f = m2 / (NRES_KM * NRES_KM * 1e6); for (const [lim, c] of NRES_CLASSES) if (f < lim) return c; return NRES_CLASSES.at(-1)[1]; };
  let polyHits = [];
  // Single points of failure, recomputed live: a listed car-capable site is critical when settlements within the access
  // threshold (road-equivalent) have no other car-capable site. Memoised on the supply object and the access settings.
  let critMemo = { key: null, list: [] };
  function criticalSites(out, params) {
    const sup = out.supply, tau = params["access.threshold"], f = params["access.detour"], key = [sup, tau, f];
    if (critMemo.key && critMemo.key[0] === key[0] && critMemo.key[1] === tau && critMemo.key[2] === f) return critMemo.list;
    const r = tau / f, dep = new Map();
    for (let i = 0; i < M.P.n; i++) { const hits = sup.carGrid.within(M.P.lat[i], M.P.lon[i], r); if (hits.length !== 1) continue;
      const j = hits[0][0]; let d = dep.get(j); if (!d) dep.set(j, (d = { n: 0, towns: [] })); d.n++; const pl = M.P.place[i]; if ((pl === "city" || pl === "town") && M.P.name[i]) d.towns.push(M.P.name[i]); }
    const list = [...dep.entries()].map(([j, d]) => ({ site_id: sup.car[j].id, lat: sup.car[j].lat, lon: sup.car[j].lon, dependent: d.n, towns: d.towns }))
      .sort((a, b) => b.towns.length - a.towns.length || b.dependent - a.dependent).slice(0, 50);
    critMemo = { key, list }; return list;
  }
  // labels: district names at state zoom, towns and highway numbers when closer; 2 px halo (design system p.05)
  const distLabels = districts.map((d) => ({ name: d.name, x: (d.bbox[0] + d.bbox[2]) / 2, y: (d.bbox[1] + d.bbox[3]) / 2 }));
  const towns = []; for (let i = 0; i < M.P.n; i++) if ((M.P.place[i] === "city" || M.P.place[i] === "town") && M.P.name[i]) towns.push({ name: M.P.name[i], xy: pP[i], city: M.P.place[i] === "city", pop: M.P.hasPop ? M.P.pop[i] : 0 });
  towns.sort((a, b) => (b.city - a.city) || b.pop - a.pop);
  let labelCount = 0;
  function labelText(t, x, y, size, weight, colour) { labelCount++; ctx.font = `${weight} ${size}px Inter, system-ui, sans-serif`; ctx.lineWidth = 2.5; ctx.strokeStyle = "rgba(255,255,255,.92)"; ctx.strokeText(t, x, y); ctx.fillStyle = colour; ctx.fillText(t, x, y); }
  function drawLabels(z, inView, layers) {
    ctx.textAlign = "center"; ctx.textBaseline = "middle"; labelCount = 0;
    const taken = []; const free = (x, y, w, h) => { if (taken.some((b) => Math.abs(b[0] - x) < (b[2] + w) / 2 && Math.abs(b[1] - y) < (b[3] + h) / 2)) return false; taken.push([x, y, w, h]); return true; };
    if (z < 2.2) for (const d of distLabels) { const [x, y] = toScreen(d.x, d.y); if (inView(x, y) && free(x, y, d.name.length * 6, 12)) labelText(d.name, x, y, 11, 600, TOK.ink); }
    if (layers.assembly && z >= 1.6) for (const g of AC) { const [x, y] = toScreen(g.x, g.y), t = `${g.type} ${g.name}`; if (inView(x, y) && free(x, y, t.length * 6, 12)) labelText(t, x, y, 10, 600, TOK.copper700); }
    if (z >= 1.1 && !base.active()) { let n = 0; for (const t of towns) { if (n > (z >= 3 ? 120 : 40)) break; if (!t.city && z < 1.8) continue; const [x, y] = toScreen(...t.xy); if (!inView(x, y)) continue;
      if (!free(x, y - 8, t.name.length * 6, 11)) continue; ctx.fillStyle = TOK.ink; ctx.beginPath(); ctx.arc(x, y, t.city ? 2.4 : 1.6, 0, 6.283); ctx.fill(); labelText(t.name, x, y - 8, t.city ? 11 : 10, t.city ? 600 : 500, TOK.ink); n++; } }
    // highway name boxes: with the street map on they fade with the unit colours (the street map labels its own roads when zoomed in)
    const hwLabelVis = base.active() ? unitVis : 1;
    if ((layers.roads || layers.corridorGaps) && z >= 1.3 && M.b.corridors && hwLabelVis > 0) { const seen = new Set(); ctx.globalAlpha = hwLabelVis;
      for (let i = 0; i < M.S.n; i += 7) { const c = M.S.corr[i]; if (seen.has(c)) continue; const [x, y] = toScreen(...sP[i]); if (!inView(x, y) || x < 40 || x > W - 40) continue; const name = M.b.corridors[c].split(",")[0];
        if (!free(x, y, name.length * 6 + 8, 13)) continue; seen.add(c); ctx.font = "600 10px Inter, system-ui, sans-serif"; const w = ctx.measureText(name).width + 8;
        ctx.fillStyle = TOK.white; ctx.strokeStyle = TOK.steel; ctx.lineWidth = 1; ctx.fillRect(x - w / 2, y - 7, w, 14); ctx.strokeRect(x - w / 2, y - 7, w, 14); ctx.fillStyle = TOK.steel; ctx.fillText(name, x, y); }
      ctx.globalAlpha = 1; }
    ctx.textAlign = "start"; ctx.textBaseline = "alphabetic";
  }
  let view = { cx: (all[0] + all[2]) / 2, cy: (all[1] + all[3]) / 2, s: 1 }, W = 0, H = 0, data = null, hits = [], anim = null;
  // district-unit colours fade with zoom RELATIVE to the whole-state view on this canvas (so the map size and district size do not
  // matter): full up to 1.6× the whole-state scale, hidden from 2.6×. Focusing any district lands at ≥ 3.3× (Belagavi, the largest),
  // Bengaluru Urban at ≈ 9×, so a focused district is never covered by its own colour; zooming back out brings the colours back.
  const UNIT_FADE = [1.6, 2.6]; let unitVis = 1;
  const stateScale = () => Math.min(W / ((all[2] - all[0]) * 1.16 || 1), H / ((all[3] - all[1]) * 1.16 || 1)); // = fit(all) with its default 8% pad
  const toScreen = (x, y) => [(x - view.cx) * view.s + W / 2, H / 2 - (y - view.cy) * view.s];
  const fromScreen = (sx, sy) => [(sx - W / 2) / view.s + view.cx, view.cy - (sy - H / 2) / view.s];

  function fit(b, animate = true, pad = 0.08) {
    const s = Math.min(W / ((b[2] - b[0]) * (1 + 2 * pad) || 1), H / ((b[3] - b[1]) * (1 + 2 * pad) || 1));
    const target = { cx: (b[0] + b[2]) / 2, cy: (b[1] + b[3]) / 2, s };
    if (!animate) { view = target; draw(); return; }
    const from = { ...view }, t0 = performance.now();
    cancelAnimationFrame(anim);
    const step = (t) => { const k = Math.min(1, (t - t0) / 350), e = k * (2 - k);
      view = { cx: from.cx + (target.cx - from.cx) * e, cy: from.cy + (target.cy - from.cy) * e, s: from.s * (target.s / from.s) ** e }; draw();
      if (k < 1) anim = requestAnimationFrame(step); };
    anim = requestAnimationFrame(step);
  }
  const unitBBox = (ui) => districts.filter((d) => d.unit === ui).reduce((b, d) => [Math.min(b[0], d.bbox[0]), Math.min(b[1], d.bbox[1]), Math.max(b[2], d.bbox[2]), Math.max(b[3], d.bbox[3])], [Infinity, Infinity, -Infinity, -Infinity]);

  // While a workspace column bar is dragged the map is frozen: both canvases keep their pixel size (the panel crops or reveals them)
  // and nothing is redrawn; on release it resizes and redraws once. Resizing a canvas clears it, so per-frame resizes cost a full redraw.
  let frozen = false;
  function freeze(on) {
    const cs = [canvas, root.querySelector("canvas.sw-basemap")].filter(Boolean);
    // frozen canvases stay centred in the panel (the view is centred on view.cx), so the redraw on release lands where the map already is
    if (on && !frozen && W > 0) { frozen = true; for (const c of cs) { c.style.width = `${W}px`; c.style.height = `${H}px`; if (c === canvas) c.style.marginLeft = `calc(50% - ${W / 2}px)`; else { c.style.left = `calc(50% - ${W / 2}px)`; c.style.right = "auto"; } } }
    else if (!on && frozen) { frozen = false; for (const c of cs) { c.style.width = c.style.height = c.style.marginLeft = c.style.left = c.style.right = ""; } resize(); }
  }
  function resize() {
    if (frozen) return;
    const r = canvas.getBoundingClientRect(), dpr = window.devicePixelRatio || 1;
    if (W > 0 && Math.abs(r.width - W) < 0.5 && Math.abs(r.height - H) < 0.5 && canvas.width === Math.round(r.width * dpr)) return; // same size and pixel density: nothing to redo
    const first = W === 0;
    W = r.width; H = r.height; canvas.width = Math.round(W * dpr); canvas.height = Math.round(H * dpr); ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    if (first && W > 0) { if (pendingView) { view = pendingView; pendingView = null; draw(); } else fit(all, false, 0.04); } else draw(); // a view restored after a page reload wins over the default fit
  }
  let pendingView = null;

  function ringPath(rings) { const p = new Path2D(); for (const ring of rings) ring.forEach(([x, y], i) => { const [a, b] = toScreen(x, y); i ? p.lineTo(a, b) : p.moveTo(a, b); }); p.closePath(); return p; }

  function draw() {
    if (!data || !W) return;
    const { out, cmp, layers, selection } = data, spec = specOf(data), rows = out.shortage.rows;
    const [vx0, vy1] = fromScreen(0, 0), [vx1, vy0] = fromScreen(W, H);
    base.paint({ W, H, dpr: window.devicePixelRatio || 1, pxPerDegLon: view.s * KM_PER_DEG_LON, corner: (la, lo) => toScreen(...proj(la, lo)),
      bounds: [vy0 / KM_PER_DEG_LAT, vx0 / KM_PER_DEG_LON, vy1 / KM_PER_DEG_LAT, vx1 / KM_PER_DEG_LON] });
    const street = base.active(), fillAlpha = street ? Math.max(0.3, Math.min(0.72, 0.72 - 0.12 * Math.log2(Math.max(1, view.s / 1.5)))) : 1; // streets show through more as you zoom in
    ctx.clearRect(0, 0, W, H); if (!street) { ctx.fillStyle = TOK.cloud; ctx.fillRect(0, 0, W, H); }
    const viewMode = data.view || "custom", focusUi = viewMode === "district" && selection && selection.type === "unit" ? selection.ui : null;
    hits = [];
    const constrained = new Set(data.params["grid.constrained"].map((k) => M.unitIndex.get(k)));
    // unit colours fade out between UNIT_FADE[0] and UNIT_FADE[1] times the whole-state scale, so they never cover a focused district or the streets
    const zoomRel = view.s / Math.max(1e-9, stateScale());
    unitVis = zoomRel <= UNIT_FADE[0] ? 1 : zoomRel >= UNIT_FADE[1] ? 0 : 1 - (zoomRel - UNIT_FADE[0]) / (UNIT_FADE[1] - UNIT_FADE[0]);
    for (const d of districts) {
      d.path = ringPath(d.proj);
      if (unitVis > 0) { ctx.globalAlpha = fillAlpha * unitVis; ctx.fillStyle = d.unit >= 0 ? spec.color(rows[d.unit], d.unit) : TOK.mist; ctx.fill(d.path); ctx.globalAlpha = 1; }
      if (focusUi !== null && d.unit !== focusUi && unitVis > 0) { ctx.fillStyle = `rgba(16,24,39,${(.45 * unitVis).toFixed(3)})`; ctx.fill(d.path); } // district-scoped view: others dimmed 45% Navy
      if (constrained.has(d.unit) && unitVis > 0) { ctx.save(); ctx.clip(d.path); ctx.globalAlpha = unitVis; ctx.strokeStyle = "rgba(16,24,39,.45)"; ctx.lineWidth = 1;
        for (let k = -H; k < W; k += 9) { ctx.beginPath(); ctx.moveTo(k, H); ctx.lineTo(k + H, 0); ctx.stroke(); } ctx.restore(); }
    }
    // district boundaries (Census 2011): white over the colours; as the colours fade, a dark line takes over so boundaries stay visible on the street map
    if (unitVis > 0) { ctx.lineWidth = 0.8; ctx.strokeStyle = `rgba(255,255,255,${(.9 * unitVis).toFixed(3)})`; districts.forEach((d) => ctx.stroke(d.path)); }
    if (unitVis < 1) { ctx.lineWidth = 1.2; ctx.strokeStyle = `rgba(16,24,39,${(.55 * (1 - unitVis)).toFixed(3)})`; districts.forEach((d) => ctx.stroke(d.path)); }
    if (selection && selection.type === "unit") { ctx.lineWidth = 2.2; ctx.strokeStyle = TOK.cobalt600; districts.filter((d) => d.unit === selection.ui).forEach((d) => ctx.stroke(d.path)); }
    const inView = (sx, sy) => sx > -10 && sy > -10 && sx < W + 10 && sy < H + 10;
    const z = view.s; // px per km
    if (layers.population && POP.length) { // WorldPop 2 km cells (S37 estimate), translucent over the unit colours
      const half = Math.max(1, (POP_KM * z) / 2);
      const raw = out.access.weighting === "population_raw";
      for (const c of POP) { const [sx, sy] = toScreen(...c.xy); if (!inView(sx, sy)) continue; const n = raw ? c.raw : c.n; if (!(n > 0)) continue; const col = popColour(n); if (!col) continue; ctx.fillStyle = col; ctx.fillRect(sx - half, sy - half, 2 * half, 2 * half); }
    }
    if (layers.nres && NRES.length) { // GHSL non-residential built-up (S69), 2 km cells
      const half = Math.max(1, (NRES_KM * z) / 2);
      for (const c of NRES) { const [sx, sy] = toScreen(...c.xy); if (!inView(sx, sy)) continue; const col = nresColour(c.a); if (!col) continue; ctx.fillStyle = col; ctx.fillRect(sx - half, sy - half, 2 * half, 2 * half);
        if (half >= 3) hits.push({ sx, sy, r: half, kind: "nres", c }); } // hover only when zoomed in
    }
    polyHits = [];
    const polyLayer = (polys, fill, stroke, kind) => { ctx.lineWidth = 1; ctx.strokeStyle = stroke; ctx.fillStyle = fill;
      for (const g of polys) { const p = ringPath(g.rings); ctx.fill(p, "evenodd"); ctx.stroke(p); polyHits.push({ p, kind, g }); } };
    if (layers.assembly) { ctx.lineWidth = 1.1; ctx.strokeStyle = TOK.copper700; for (const g of AC) { g.path = ringPath(g.rings); ctx.stroke(g.path); } } // outline only: colours stay those of the district units
    if (layers.ulb && ULB.length) polyLayer(ULB, "rgba(63,103,160,.10)", TOK.cobalt600, "ulb");
    if (layers.kiadb && KIADB.length) polyLayer(KIADB, "rgba(166,90,51,.30)", TOK.copper700, "kiadb");
    // roads and gaps follow the unit-colour zoom rule (unitVis): zoomed in over a district they must not cover the street map
    const roadVis = street ? unitVis : 1; // with the street map on it already draws these roads; offline they are the only roads, so they stay
    if ((layers.roads || !street) && roadVis > 0) { // built-in base: NH/SH road samples (OSM S23), faint; the "roads" layer emphasises them and labels highways
      ctx.globalAlpha = roadVis; ctx.fillStyle = layers.roads ? "rgba(52,75,102,.65)" : "rgba(52,75,102,.22)"; const sz = Math.max(1, Math.min(2.2, z * 0.7));
      for (let i = 0; i < M.S.n; i++) { const [sx, sy] = toScreen(...sP[i]); if (!inView(sx, sy)) continue; ctx.fillRect(sx - sz / 2, sy - sz / 2, sz, sz); if (layers.roads && z >= 1.2) hits.push({ sx, sy, r: 4, kind: "road", i }); }
      ctx.globalAlpha = 1;
    }
    if (layers.urbanGaps) { // town 1 km squares without a site: solid when zoomed out; zoomed in, the fill fades to a thin outline so the streets show
      const sz = Math.max(1.6, z);
      ctx.fillStyle = TOK.copper700; ctx.strokeStyle = TOK.copper700; ctx.lineWidth = 1.2;
      for (const ci of out.urbanGap.gaps) { const c = M.cells[ci]; const [sx, sy] = toScreen(c.cx + 0.5, c.cy + 0.5); if (!inView(sx, sy)) continue;
        if (unitVis > 0) { ctx.globalAlpha = unitVis; ctx.fillRect(sx - sz / 2, sy - sz / 2, sz, sz); }
        if (unitVis < 1 && sz >= 4) { ctx.globalAlpha = 0.85 * (1 - unitVis); ctx.strokeRect(sx - sz / 2 + 0.6, sy - sz / 2 + 0.6, sz - 1.2, sz - 1.2); }
        ctx.globalAlpha = 1; hits.push({ sx, sy, r: Math.max(4, sz / 2 + 1), kind: "urbanGap", c }); }
    }
    if (layers.corridorGaps) { // highway DC-gap samples: never hidden (they are the finding), drawn lighter when zoomed in
      ctx.globalAlpha = 0.45 + 0.55 * unitVis; ctx.fillStyle = TOK.critical700; const sz = Math.max(1.6, Math.min(3.2, z * 0.9));
      for (let i = 0; i < M.S.n; i++) if (out.corridorGap.gap[i]) { const [sx, sy] = toScreen(...sP[i]); if (!inView(sx, sy)) continue; ctx.fillRect(sx - sz / 2, sy - sz / 2, sz, sz); hits.push({ sx, sy, r: Math.max(4, sz), kind: "corridorGap", i }); }
      ctx.globalAlpha = 1;
    }
    if (out.scope) { // D10: the planned highway section (Cobalt line with soft casing, design system p.17); gaps Critical, gaps the plan closes Success
      const sc = out.scope, open = new Set(out.corridorPlan.open.map((u) => u % sc.n)), gapS = new Set([...sc.gap.keys()].map((u) => u % sc.n)), w = Math.max(2.4, Math.min(5, z * 1.4));
      ctx.fillStyle = "rgba(255,255,255,.85)"; for (const i of sc.sec) { const [sx, sy] = toScreen(...sP[i]); if (inView(sx, sy)) ctx.fillRect(sx - w / 2 - 1.5, sy - w / 2 - 1.5, w + 3, w + 3); }
      for (const i of sc.sec) { const [sx, sy] = toScreen(...sP[i]); if (!inView(sx, sy)) continue; ctx.fillStyle = open.has(i) ? TOK.critical : gapS.has(i) ? TOK.success : TOK.cobalt; ctx.fillRect(sx - w / 2, sy - w / 2, w, w); hits.push({ sx, sy, r: 5, kind: "section", i, pr: 6 }); }
    }
    if (layers.underserved) { // hollow marks keep the district colours readable; reached (by the plan) vs still unreached
      const byPop = out.access.weighting !== "place_type", PEOPLE = out.access.weighting === "population_raw" ? M.P.popRaw : M.P.pop, reached = out.impact ? out.impact.reached : null;
      ctx.lineWidth = 1;
      for (let i = 0; i < M.P.n; i++) if (out.access.under[i]) {
        const [sx, sy] = toScreen(...pP[i]); if (!inView(sx, sy)) continue;
        const big = byPop ? PEOPLE[i] >= 2000 : M.P.wPlace[i] >= 5, r = byPop ? Math.max(1.4, Math.min(7, Math.sqrt(PEOPLE[i]) / 18)) : big ? 2.6 : 1.4;
        const isR = reached && reached[i];
        if (z < 1.5 && !(byPop ? PEOPLE[i] >= 5000 : big)) continue; // state zoom: only settlements of 5,000+ people, so district colours stay readable; all appear when zoomed in
        ctx.strokeStyle = isR ? TOK.success : TOK.critical700; ctx.beginPath(); ctx.arc(sx, sy, r, 0, 6.283); ctx.stroke();
        if (big || z >= 2) hits.push({ sx, sy, r: Math.max(4, r + 1), kind: "settlement", i, reached: !!isR, pr: 3 });
      }
    }
    if (layers.candidates) {
      for (const c of M.cands) { const [sx, sy] = toScreen(...proj(c.lat, c.lon)); if (!inView(sx, sy)) continue;
        const sel = out.planner.chosenIds.has(c.id), excl = out.planner.ineligible[c.idx] !== null;
        if (sel) { ctx.fillStyle = TOK.cobalt600; ctx.fillRect(sx - 2, sy - 2, 4, 4); }
        else if (excl) { ctx.strokeStyle = TOK.slate300; ctx.lineWidth = 1; ctx.beginPath(); ctx.moveTo(sx - 2, sy - 2); ctx.lineTo(sx + 2, sy + 2); ctx.moveTo(sx + 2, sy - 2); ctx.lineTo(sx - 2, sy + 2); ctx.stroke(); }
        else { ctx.strokeStyle = TOK.cobalt600; ctx.lineWidth = 1; ctx.strokeRect(sx - 1.8, sy - 1.8, 3.6, 3.6); }
        hits.push({ sx, sy, r: 4, kind: "candidate", i: c.idx, pr: 4 }); }
    }
    if (layers.chargers) {
      const removed = new Set(data.params["supply.editsOn"] ? data.params["supply.edits"].removed : []);
      for (const s of M.sites) if (removed.has(s.id)) { const [sx, sy] = toScreen(...proj(s.lat, s.lon)); if (!inView(sx, sy)) continue;
        ctx.strokeStyle = "#555"; ctx.lineWidth = 1.5; ctx.beginPath(); ctx.moveTo(sx - 4, sy - 4); ctx.lineTo(sx + 4, sy + 4); ctx.moveTo(sx + 4, sy - 4); ctx.lineTo(sx - 4, sy + 4); ctx.stroke(); hits.push({ sx, sy, r: 5, kind: "removed", i: s.idx }); }
      if (z < 1.6) { // state / district zoom: clusters on a 40 px grid, bubble area by number of listed sites
        const cell = 40, cl = new Map();
        for (const st of out.supply.all) { const [sx, sy] = toScreen(...proj(st.lat, st.lon)); if (!inView(sx, sy)) continue; const k = `${Math.floor(sx / cell)},${Math.floor(sy / cell)}`; let c = cl.get(k); if (!c) { c = { n: 0, car: 0, dc: 0, x: 0, y: 0, lat: 0, lon: 0 }; cl.set(k, c); } c.n++; c.car += st.car ? 1 : 0; c.dc += st.dc ? 1 : 0; c.x += sx; c.y += sy; c.lat += st.lat; c.lon += st.lon; }
        ctx.font = "600 10px Inter, system-ui, sans-serif"; ctx.textAlign = "center"; ctx.textBaseline = "middle";
        for (const c of cl.values()) { const x = c.x / c.n, y = c.y / c.n, r = Math.min(18, 3 + 2.2 * Math.sqrt(c.n));
          ctx.fillStyle = "rgba(29,43,61,.78)"; ctx.strokeStyle = TOK.white; ctx.lineWidth = 1; ctx.beginPath(); ctx.arc(x, y, r, 0, 6.283); ctx.fill(); ctx.stroke();
          if (r >= 8) { ctx.fillStyle = TOK.white; ctx.fillText(String(c.n), x, y); }
          hits.push({ sx: x, sy: y, r: r + 1, kind: "cluster", c: { ...c, lat: c.lat / c.n, lon: c.lon / c.n }, pr: 2 }); }
        ctx.textAlign = "start"; ctx.textBaseline = "alphabetic";
      } else {
        for (const s of out.supply.all) {
          const [sx, sy] = toScreen(...proj(s.lat, s.lon)); if (!inView(sx, sy)) continue;
          const r = s.dc ? 3 : s.car ? 2.4 : 1.7;
          ctx.fillStyle = s.access === "restricted" ? TOK.slate300 : TOK.graphite; ctx.strokeStyle = TOK.white; ctx.lineWidth = 0.8;
          ctx.beginPath(); ctx.arc(sx, sy, r, 0, 6.283); ctx.fill(); ctx.stroke();
          if (s.user) { ctx.strokeStyle = TOK.cobalt600; ctx.lineWidth = 1.5; ctx.beginPath(); ctx.arc(sx, sy, 5.5, 0, 6.283); ctx.stroke(); }
          hits.push({ sx, sy, r: Math.max(3, r + 1), kind: "site", site: s, pr: 2 });
        }
      }
    }
    if (layers.critical) {
      ctx.strokeStyle = TOK.critical700; ctx.lineWidth = 1.6;
      for (const c of criticalSites(out, data.params)) { const [sx, sy] = toScreen(...proj(c.lat, c.lon)); if (!inView(sx, sy)) continue; ctx.beginPath(); ctx.arc(sx, sy, 5, 0, 6.283); ctx.stroke(); ctx.beginPath(); ctx.moveTo(sx - 3, sy); ctx.lineTo(sx + 3, sy); ctx.stroke(); hits.push({ sx, sy, r: 6, kind: "critical", c, pr: 2 }); }
    }
    if (layers.kptcl && KPTCL.length) { // KPTCL substations: filled = existing, hollow = proposed (no dates); colour = voltage
      const r = Math.max(2.5, Math.min(5, z * 1.2));
      for (const k of KPTCL) { const [sx, sy] = toScreen(...k.xy); if (!inView(sx, sy)) continue;
        ctx.beginPath(); ctx.moveTo(sx, sy - r); ctx.lineTo(sx + r, sy); ctx.lineTo(sx, sy + r); ctx.lineTo(sx - r, sy); ctx.closePath();
        if (k.proposed) { ctx.strokeStyle = KV_COLOURS[k.kv]; ctx.lineWidth = 1.3; ctx.stroke(); } else { ctx.fillStyle = KV_COLOURS[k.kv]; ctx.fill(); }
        hits.push({ sx, sy, r: r + 2, kind: "kptcl", k, pr: 1 }); }
    }
    if (layers.publicPremises && PREM.length) { // K-GIS public premises (S69): squares coloured by kind
      const r = Math.max(2.2, Math.min(4.5, z * 1.1));
      for (const k of PREM) { const [sx, sy] = toScreen(...k.xy); if (!inView(sx, sy)) continue;
        ctx.fillStyle = TOK.white; ctx.strokeStyle = PREM_COLOURS[k.kind] || TOK.steel; ctx.lineWidth = 1.4; ctx.fillRect(sx - r, sy - r, 2 * r, 2 * r); ctx.strokeRect(sx - r, sy - r, 2 * r, 2 * r);
        hits.push({ sx, sy, r: r + 2, kind: "premise", k, pr: 1 }); }
    }
    if (layers.portfolio) {
      for (const s of out.planner.sites) {
        const [sx, sy] = toScreen(...proj(s.lat, s.lon)); if (!inView(sx, sy)) continue;
        ctx.fillStyle = TOK.navy; ctx.strokeStyle = TOK.copper; ctx.lineWidth = 1.8;
        ctx.beginPath();
        if (s.intervention === "upgrade") { // upgrade of a listed site: white disc with a plus
          ctx.fillStyle = TOK.white; ctx.strokeStyle = TOK.navy; ctx.arc(sx, sy, 5, 0, 6.283); ctx.fill(); ctx.stroke();
          ctx.beginPath(); ctx.moveTo(sx - 2.8, sy); ctx.lineTo(sx + 2.8, sy); ctx.moveTo(sx, sy - 2.8); ctx.lineTo(sx, sy + 2.8); ctx.stroke(); hits.push({ sx, sy, r: 6, kind: "planned", s, pr: 0 }); continue; }
        if (s.role === "redundancy") { ctx.moveTo(sx, sy - 5.5); ctx.lineTo(sx + 5, sy + 4); ctx.lineTo(sx - 5, sy + 4); ctx.closePath(); }
        else if (s.role === "locked" || s.role === "equity floor") ctx.rect(sx - 4, sy - 4, 8, 8);
        else ctx.arc(sx, sy, 4, 0, 6.283);
        ctx.fill(); ctx.stroke();
        hits.push({ sx, sy, r: 6, kind: "planned", s, pr: 0 });
      }
    }
    if (layers.diff && cmp && sameScope(out, cmp)) { // a highway plan against a statewide one would mark hundreds of sites as dropped
      const added = new Set([...out.planner.chosenIds].filter((x) => !cmp.planner.chosenIds.has(x)));
      ctx.lineWidth = 2;
      for (const s of out.planner.sites) if (added.has(s.id)) { const [sx, sy] = toScreen(...proj(s.lat, s.lon)); if (!inView(sx, sy)) continue; ctx.strokeStyle = TOK.success; ctx.beginPath(); ctx.arc(sx, sy, 8, 0, 6.283); ctx.stroke(); }
      for (const s of cmp.planner.sites) if (!out.planner.chosenIds.has(s.id)) { const [sx, sy] = toScreen(...proj(s.lat, s.lon)); if (!inView(sx, sy)) continue;
        ctx.lineWidth = 4; ctx.strokeStyle = TOK.white; ctx.beginPath(); ctx.moveTo(sx - 5, sy - 5); ctx.lineTo(sx + 5, sy + 5); ctx.moveTo(sx + 5, sy - 5); ctx.lineTo(sx - 5, sy + 5); ctx.stroke(); // halo: readable on dark-red districts
        ctx.lineWidth = 2; ctx.strokeStyle = TOK.navy; ctx.beginPath(); ctx.moveTo(sx - 5, sy - 5); ctx.lineTo(sx + 5, sy + 5); ctx.moveTo(sx + 5, sy - 5); ctx.lineTo(sx - 5, sy + 5); ctx.stroke(); hits.push({ sx, sy, r: 6, kind: "dropped", s, pr: 1 }); }
    }
    if (selection && (selection.type === "planned" || selection.type === "candidate" || selection.type === "site")) {
      const [sx, sy] = toScreen(...proj(selection.lat, selection.lon)); ctx.strokeStyle = TOK.cobalt600; ctx.lineWidth = 2.2; ctx.beginPath(); ctx.arc(sx, sy, 10, 0, 6.283); ctx.stroke();
    }
    drawLabels(z, inView, layers);
    // scale bar
    if (data.edit) { // Infrastructure Edit Mode: pending changes (copper = not yet saved; decision colour of the design system)
      const at = (o) => { const [sx, sy] = toScreen(...proj(o.lat, o.lon)); return inView(sx, sy) ? [sx, sy] : null; };
      ctx.lineWidth = 2; ctx.strokeStyle = TOK.copper700; ctx.fillStyle = TOK.copper;
      for (const id of data.edit.removed) { const s = M.sites[M.siteIndex.get(id)], p = s && at(s); if (!p) continue; const [x, y] = p;
        ctx.beginPath(); ctx.moveTo(x - 6, y - 6); ctx.lineTo(x + 6, y + 6); ctx.moveTo(x + 6, y - 6); ctx.lineTo(x - 6, y + 6); ctx.stroke(); hits.push({ sx: x, sy: y, r: 7, kind: "site", site: s, pr: 6 }); }
      for (const id of data.edit.upgraded) { const s = M.sites[M.siteIndex.get(id)], p = s && at(s); if (!p) continue; const [x, y] = p;
        ctx.beginPath(); ctx.arc(x, y, 7, 0, 6.283); ctx.stroke(); ctx.beginPath(); ctx.moveTo(x - 3.5, y); ctx.lineTo(x + 3.5, y); ctx.moveTo(x, y - 3.5); ctx.lineTo(x, y + 3.5); ctx.stroke(); hits.push({ sx: x, sy: y, r: 8, kind: "site", site: s, pr: 6 }); }
      for (const id of data.edit.modified ? data.edit.modified.map((m) => m.id) : []) { const s = M.sites[M.siteIndex.get(id)], p = s && at(s); if (!p) continue; const [x, y] = p;
        ctx.beginPath(); ctx.arc(x, y, 7, 0, 6.283); ctx.stroke(); ctx.beginPath(); ctx.arc(x, y, 3, 0, 6.283); ctx.fill(); hits.push({ sx: x, sy: y, r: 8, kind: "site", site: s, pr: 6 }); }
      for (const pt of data.edit.points || []) { const p = at(pt); if (!p) continue; const [x, y] = p; // placed in Edit Mode, not yet saved or saved
        ctx.beginPath(); ctx.moveTo(x, y - 7); ctx.lineTo(x + 7, y); ctx.lineTo(x, y + 7); ctx.lineTo(x - 7, y); ctx.closePath(); ctx.fill(); ctx.stroke(); hits.push({ sx: x, sy: y, r: 8, kind: "point", point: pt, pr: 4 }); }
      for (const id of data.edit.added) { const c = M.cands[M.candIndex.get(id)], p = c && at(c); if (!p) continue; const [x, y] = p;
        ctx.beginPath(); ctx.moveTo(x, y - 7); ctx.lineTo(x + 7, y); ctx.lineTo(x, y + 7); ctx.lineTo(x - 7, y); ctx.closePath(); ctx.fill(); ctx.stroke(); hits.push({ sx: x, sy: y, r: 8, kind: "candidate", i: c.idx, pr: 6 }); }
    }
    // Modify Candidate Sites (Portion 8, parameter 65): saved locks in navy, pending ones in copper; lock = square, exclude = cross
    const lk = data.lockEdit || (data.params && data.params["plan.locks"]);
    if (lk && (lk.locked.length || lk.excluded.length)) {
      const pend = !!data.lockEdit, at = (o) => { const [sx, sy] = toScreen(...proj(o.lat, o.lon)); return inView(sx, sy) ? [sx, sy] : null; }, item = (id) => M.items && M.items[M.itemIndex.get(id)];
      ctx.lineWidth = 2; ctx.strokeStyle = pend ? TOK.copper700 : TOK.navy;
      for (const id of lk.locked) { const c = item(id), p = c && at(c); if (!p) continue; const [x, y] = p; ctx.strokeRect(x - 7, y - 7, 14, 14); ctx.beginPath(); ctx.moveTo(x - 3.5, y); ctx.lineTo(x - 1, y + 3); ctx.lineTo(x + 4, y - 3); ctx.stroke(); if (pend) hits.push({ sx: x, sy: y, r: 8, kind: c.upgrade ? "site" : "candidate", i: c.idx, site: c.upgrade ? M.sites[c.siteIdx] : undefined, pr: 6 }); }
      for (const id of lk.excluded) { const c = item(id), p = c && at(c); if (!p) continue; const [x, y] = p; ctx.beginPath(); ctx.moveTo(x - 6, y - 6); ctx.lineTo(x + 6, y + 6); ctx.moveTo(x + 6, y - 6); ctx.lineTo(x - 6, y + 6); ctx.stroke(); if (pend) hits.push({ sx: x, sy: y, r: 8, kind: c.upgrade ? "site" : "candidate", i: c.idx, site: c.upgrade ? M.sites[c.siteIdx] : undefined, pr: 6 }); }
    }
    const lkp = data.lookup; // Intelligence Lookup overlay: selected geography outline, corridor, drawn circle and the metric's own points
    if (lkp) {
      if (lkp.corridor) { ctx.fillStyle = TOK.cobalt600; const sz = Math.max(2, Math.min(4, z)); for (const i of lkp.corridor) { const [sx, sy] = toScreen(...sP[i]); if (inView(sx, sy)) ctx.fillRect(sx - sz / 2, sy - sz / 2, sz, sz); } }
      if (lkp.rings && lkp.rings.length) { const p = ringPath(lkp.rings.map((r) => r.map(([lon, lat]) => proj(lat, lon)))); ctx.lineWidth = 2.4; ctx.strokeStyle = TOK.cobalt600; ctx.stroke(p); }
      if (lkp.circle) { const [cx, cy] = toScreen(...proj(lkp.circle.lat, lkp.circle.lon)); ctx.setLineDash([6, 4]); ctx.lineWidth = 2; ctx.strokeStyle = TOK.cobalt600; ctx.beginPath(); ctx.arc(cx, cy, lkp.circle.km * view.s, 0, 2 * Math.PI); ctx.stroke(); ctx.setLineDash([]); ctx.fillStyle = TOK.cobalt600; ctx.fillRect(cx - 2, cy - 2, 4, 4); }
      const many = lkp.points.length > 3000;
      for (const pt of lkp.points) { const [sx, sy] = toScreen(...proj(pt.lat, pt.lon)); if (!inView(sx, sy)) continue; const r = pt.size || (many ? 2.2 : 3.4);
        ctx.beginPath(); if (pt.square) ctx.rect(sx - r, sy - r, 2 * r, 2 * r); else ctx.arc(sx, sy, r, 0, 2 * Math.PI);
        if (pt.hollow) { ctx.lineWidth = 1.5; ctx.strokeStyle = pt.color; ctx.stroke(); } else { ctx.fillStyle = pt.color; ctx.fill(); if (!many) { ctx.lineWidth = 0.8; ctx.strokeStyle = TOK.white; ctx.stroke(); } }
        hits.push({ sx, sy, r: r + 3, kind: "lookup", p: pt, pr: 3 }); }
    }
    const km = [0.05, 0.1, 0.2, 0.5, 1, 2, 5, 10, 25, 50, 100, 200].find((k) => k * view.s > 70) || 200, px = km * view.s; // sub-km steps for street zoom
    ctx.fillStyle = TOK.ink; ctx.fillRect(14, H - 46, px, 3); ctx.font = "500 11px Inter, system-ui, sans-serif"; labelText(km < 1 ? `${Math.round(km * 1000)} m` : `${km} km`, 14 + px / 2, H - 53, 11, 500, TOK.ink);
    ctx.textAlign = "end"; labelText("N ↑", W - 12, H - 30, 11, 600, TOK.ink); ctx.textAlign = "start"; // above the tile attribution
    if (unitVis < 1) { // say why the unit colours are gone (or going) at this zoom
      const msg = unitVis === 0 ? "Unit colours hidden at this zoom · zoom out to see them" : "Unit colours fading at this zoom";
      ctx.font = "600 11px Inter, system-ui, sans-serif"; const tw = ctx.measureText(msg).width;
      ctx.fillStyle = "rgba(16,24,39,.82)"; ctx.beginPath(); ctx.roundRect ? ctx.roundRect(10, 10, tw + 20, 24, 12) : ctx.rect(10, 10, tw + 20, 24); ctx.fill();
      ctx.fillStyle = TOK.white; ctx.textBaseline = "middle"; ctx.fillText(msg, 20, 22.5); ctx.textBaseline = "alphabetic";
    }
    legendEl.replaceChildren(...legendNodes(spec, layers, cmp));
  }

  function legendNodes(spec, layers, cmp) {
    const mk = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text) e.textContent = text; return e; };
    // one table row per kind of symbol; each row's items flow through the same column grid, so kinds never share a row
    const groups = [], grp = (name, note) => { cur = { name, note, items: [] }; groups.push(cur); }; let cur;
    const add = (style, label) => { const li = mk("li"); if (style) { const i = mk("i", "pt"); Object.assign(i.style, style); li.append(i); } li.append(document.createTextNode(label)); cur.items.push(li); };
    grp(`Unit colour: ${spec.label}`, unitVis === 0 ? `${spec.classing ? `${spec.classing}. ` : ""}Hidden at this zoom: zoom out to see the colours.` : spec.classing);
    spec.legend.forEach((l) => add({ background: l.color, border: "1px solid rgba(0,0,0,.12)", borderRadius: "2px" }, l.label));
    grp("Selection and scope");
    const dot = (bg, border, round = true) => ({ background: bg, border: border || "none", borderRadius: round ? "50%" : "1px" });
    if (data.params["grid.constrained"].length) add({ background: "repeating-linear-gradient(135deg, rgba(16,24,39,.45) 0 1px, transparent 1px 4px)", border: `1px solid ${TOK.slate300}`, borderRadius: "1px" }, "Grid-constrained unit (ESCOM input)");
    if (data.selection && data.selection.type === "unit") add({ background: "transparent", border: `2px solid ${TOK.cobalt600}`, borderRadius: "1px" }, data.view === "district" ? "Focused district unit (others dimmed)" : "Selected district unit");
    if (data.selection && data.selection.type !== "unit") add({ background: "transparent", border: `2px solid ${TOK.cobalt600}` }, "Selected site");
    grp("Edits (not saved)");
    if (data.edit) { add({ background: "transparent", border: `2px solid ${TOK.copper700}` }, "Pending upgrade (not saved)"); add({ background: TOK.copper, border: `1px solid ${TOK.copper700}`, borderRadius: "1px", transform: "rotate(45deg)" }, "Pending commissioning (not saved)");
      add({ background: `linear-gradient(45deg, transparent 42%, ${TOK.copper700} 42% 58%, transparent 58%)`, border: "none", borderRadius: "0" }, "Pending removal (not saved)"); }
    if (data.lookup) { grp("Lookup"); if (data.lookup.rings || data.lookup.circle || data.lookup.corridor) add({ background: "transparent", border: `2px solid ${TOK.cobalt600}`, borderRadius: data.lookup.circle ? "50%" : "1px" }, "Selected geography");
      for (const [c, label] of data.lookup.legend) add(dot(c), label); }
    grp("Highway section");
    if (data.out.scope) { const sq = (c) => ({ background: c, border: "none", borderRadius: "1px" }); add(sq(TOK.cobalt), `${data.out.scope.name}: planned section`); add(sq(TOK.critical), "Highway gap left open"); add(sq(TOK.success), "Highway gap the plan closes"); }
    grp("Plan");
    if (layers.portfolio && data.out.planner.measures.upgrades) add({ ...dot(TOK.white, `2px solid ${TOK.navy}`), backgroundImage: `linear-gradient(${TOK.navy}, ${TOK.navy}), linear-gradient(${TOK.navy}, ${TOK.navy})`, backgroundSize: "5px 1.5px, 1.5px 5px", backgroundPosition: "center", backgroundRepeat: "no-repeat" }, "Planned upgrade of a listed site");
    if (layers.portfolio) { add(dot(TOK.navy, `2px solid ${TOK.copper}`), `Planned site (model-selected, not approved): CCS-II ${data.params["tech.carKw"]} kW + light-EV chargers; category on hover`); add({ ...dot(TOK.navy, `2px solid ${TOK.copper}`, false), clipPath: "polygon(50% 0, 100% 100%, 0 100%)" }, "Back-up site"); add(dot(TOK.navy, `2px solid ${TOK.copper}`, false), "Locked / district floor"); }
    grp("Listed chargers");
    if (layers.chargers) { if (view.s < 1.6) add(dot("rgba(29,43,61,.78)", `1px solid ${TOK.white}`), "Cluster of listed sites (number inside; zoom in for sites)"); else { add(dot(TOK.graphite), "Listed site (larger = DC); evidence grade on hover"); add(dot(TOK.slate300), "Restricted access"); } add(dot("transparent", `1.5px solid ${TOK.cobalt600}`), "Officer-added site"); }
    grp("Roads and gaps", unitVis === 0 && (layers.roads || layers.corridorGaps || layers.urbanGaps) ? `Drawn lightly at this zoom${base.active() ? ": the street map shows the roads," : ":"} town squares as outlines, highway gaps lighter. Zoom out for full strength.` : undefined);
    if (layers.roads) add({ background: "rgba(52,75,102,.65)", borderRadius: "1px" }, "NH / SH road (OSM S23) with highway labels");
    if (layers.corridorGaps) add({ background: TOK.critical700, borderRadius: "1px" }, "Highway DC gap (1 km samples; hover for highway name)");
    if (layers.urbanGaps) add({ background: TOK.copper700, borderRadius: "1px" }, "Town 1 km square without a public site");
    grp("Settlements");
    if (layers.underserved) { add(dot("transparent", `1.5px solid ${TOK.critical700}`), "Under-served settlement, not reached by the plan"); add(dot("transparent", `1.5px solid ${TOK.success}`), "Under-served settlement, reached by the plan"); }
    grp("Candidates");
    if (layers.candidates) { add({ background: TOK.cobalt600, borderRadius: "1px" }, "Candidate: selected"); add({ background: "transparent", border: `1px solid ${TOK.cobalt600}`, borderRadius: "1px" }, "Candidate: eligible, not selected"); add({ background: `linear-gradient(45deg, transparent 45%, ${TOK.slate300} 45% 55%, transparent 55%)`, borderRadius: "1px" }, "Candidate: excluded (reason on hover)"); add({ background: "transparent", border: `2px solid ${TOK.navy}`, borderRadius: "1px" }, "Locked by officer (square; copper while unsaved)"); add({ background: `linear-gradient(45deg, transparent 42%, ${TOK.navy} 42% 58%, transparent 58%)` }, "Excluded by officer (cross)"); }
    grp("Population");
    if (layers.population && POP.length) POP_CLASSES.filter(([, c]) => c).forEach(([, c, label]) => add({ background: c, border: `1px solid ${TOK.silver}`, borderRadius: "1px" }, `Population density ${label}`));
    grp("Settlements");
    if (layers.critical) add(dot("transparent", `1.6px solid ${TOK.critical700}`), "Single point of failure (recomputed from current supply)");
    grp("Substations");
    if (layers.kptcl && KPTCL.length) { add({ background: TOK.slate300, transform: "rotate(45deg)", borderRadius: "1px" }, "KPTCL 66 kV"); add({ background: TOK.slate, transform: "rotate(45deg)", borderRadius: "1px" }, "110 kV"); add({ background: TOK.steel, transform: "rotate(45deg)", borderRadius: "1px" }, "220 kV"); add({ background: TOK.navy, transform: "rotate(45deg)", borderRadius: "1px" }, "400 / 765 kV"); add({ background: "transparent", border: `1px solid ${TOK.steel}`, transform: "rotate(45deg)", borderRadius: "1px" }, "Proposed (hollow; no dates)"); }
    grp("Boundaries and premises");
    if (layers.assembly && AC.length) add({ background: "transparent", border: `1px solid ${TOK.copper700}`, borderRadius: "1px" }, "Assembly Constituency boundary (K-GIS, 2020 export; no constituency-level EV data)");
    if (layers.ulb && ULB.length) add({ background: "rgba(63,103,160,.10)", border: `1px solid ${TOK.cobalt600}`, borderRadius: "1px" }, "ULB boundary (K-GIS; not a gazette notification)");
    if (layers.kiadb && KIADB.length) add({ background: "rgba(166,90,51,.30)", border: `1px solid ${TOK.copper700}`, borderRadius: "1px" }, "KIADB industrial estate");
    if (layers.publicPremises && PREM.length) add({ background: TOK.white, border: `1.4px solid ${TOK.steel}`, borderRadius: "1px" }, "Public transport premise (K-GIS); kind on hover");
    grp("Built-up area");
    if (layers.nres && NRES.length) NRES_CLASSES.filter(([, c]) => c).forEach(([, c, label]) => add({ background: c, border: `1px solid ${TOK.silver}`, borderRadius: "1px" }, `Commercial/industrial built-up ${label}`));
    grp("Comparison");
    if (layers.diff && cmp && sameScope(data.out, cmp)) { const same = cmp === data.out || (cmp.planner.chosenIds.size === data.out.planner.chosenIds.size && [...data.out.planner.chosenIds].every((x) => cmp.planner.chosenIds.has(x)));
      if (same) add(null, "Difference vs comparison: no site differs (comparison equals the current plan)"); else { add(dot("transparent", `2px solid ${TOK.success}`), "New vs comparison"); add({ background: `linear-gradient(45deg, transparent 42%, ${TOK.navy} 42% 58%, transparent 58%)`, borderRadius: "1px" }, "Dropped vs comparison"); } }
    const rows = new Map(); for (const g of groups) if (g.items.length) { const r = rows.get(g.name) || { ...g, items: [] }; r.items.push(...g.items); rows.set(g.name, r); } // a kind split across layers joins one row
    const table = mk("table", "sw-legend-table"), body = mk("tbody");
    for (const g of rows.values()) { const tr = mk("tr"), th = mk("th", null, g.name), td = mk("td"), ul = mk("ul", "sw-legend-grid"); th.scope = "row"; if (g.note) th.append(mk("small", "sw-legend-note", g.note)); ul.append(...g.items); td.append(ul); tr.append(th, td); body.append(tr); }
    table.append(body);
    return [mk("b", "sw-legend-title", "Legend"), table];
  }

  function hitAt(mx, my) {
    let best = null;
    for (const h of hits) { const d = Math.hypot(h.sx - mx, h.sy - my); if (d > h.r) continue; const pr = h.pr ?? 5;
      if (!best || pr < best.pr || (pr === best.pr && d < best.d)) best = { ...h, d, pr }; }
    if (best) return best;
    // isPointInPath works in canvas pixels; the context is scaled by devicePixelRatio
    const dpr = window.devicePixelRatio || 1;
    for (const h of [...polyHits].reverse()) if (ctx.isPointInPath(h.p, mx * dpr, my * dpr, "evenodd")) return h;
    for (const d of districts) if (d.path && ctx.isPointInPath(d.path, mx * dpr, my * dpr)) return { kind: "unit", ui: d.unit, district: d.name,
      ac: data.layers.assembly ? AC.find((g) => ctx.isPointInPath(g.path, mx * dpr, my * dpr, "evenodd")) : null }; // clicks still select the district unit
    return null;
  }
  function describe(h) {
    const out = data.out, rows = out.shortage.rows, spec = specOf(data);
    if (h.kind === "unit" && h.ui >= 0) { const r = rows[h.ui]; return [`${r.name}`, `${spec.label}: ${spec.fmt(spec.value(r, h.ui))}`, `Car state: ${r.state.car.state} · capacity gap: ${r.capGap.car}`, `Census 2011 district: ${h.district}`,
      ...(h.ac ? [`Assembly Constituency ${h.ac.type} ${h.ac.name} (PC ${h.ac.pc}) · boundary only, figures above are for the district unit`] : [])]; }
    if (h.kind === "planned") { const s = h.s; return [`#${s.rank} ${s.name || s.kind.replace("_", " ")} (${s.role})`, `Cat ${s.category} (modelled) · public ₹${fmt(s.cost.public, 2)} lakh`, reasonText(s), `Grid: ${s.gridRisk} (${s.subKm === null ? `no ${s.gridLabel} within 100 km` : `${fmt(s.subKm, 1)} km to ${s.gridLabel}`})`,
      ...(s.context && s.context.escom !== undefined ? [`${s.context.escom ? `${s.context.escom} · ${s.context.escomSection}` : "ESCOM section: no data (CESC not in K-GIS)"} · DT screen: ${s.context.dtScreen}`] : [])]; }
    if (h.kind === "section") { const sc = out.scope, pl = out.corridorPlan, openD = pl.open.filter((u) => u % sc.n === h.i).map((u) => Math.floor(u / sc.n)), gapD = sc.dirs.filter((d) => sc.gap.has(h.i + sc.n * d)), to = (d) => (pl.bothDirections ? `towards ${d ? pl.start : pl.end}` : "either side");
      return [`${sc.name} · km ${fmt(sc.km[h.i])} from ${pl.start}`, gapD.length ? `No listed DC site within ${sc.spacing / 2} km: ${gapD.map(to).join(" and ")}` : `A listed DC site within ${sc.spacing / 2} km`, ...(gapD.length ? [openD.length ? `Still open after the plan: ${openD.map(to).join(" and ")}` : "Closed by the plan"] : []), "Spacing rule only: no traffic data held for this road"]; }
    if (h.kind === "lookup") return h.p.lines.filter(Boolean);
    if (h.kind === "kptcl") return [`${h.k.name || "KPTCL substation"}`, `${h.k.kv} kV · ${h.k.proposed ? "proposed (no sanction year or date)" : "existing"}`, "K-GIS (KPTCL), S68 · location and voltage only; capacity and loading unknown"];
    if (h.kind === "ulb") return [`${h.g.name}`, `Urban local body${h.g.type ? ` (${h.g.type})` : ""} · K-GIS boundary`, "Not a gazette notification of urban area"];
    if (h.kind === "kiadb") return [`${h.g.name}`, "KIADB industrial estate (K-GIS)", "Estate boundary only; plot allotment not used"];
    if (h.kind === "premise") { const k = h.k; const c = M.cands[M.candIndex.get(k.id)];
      return [`${k.name || k.kind.replace(/_/g, " ")}`, `${k.kind.replace(/_/g, " ")}${k.op ? ` · ${k.op}` : ""} · K-GIS (S69)`,
        c ? (out.planner.chosenIds.has(c.id) ? "Candidate · selected in the portfolio" : out.planner.ineligible[c.idx] ? `Candidate · not eligible: ${out.planner.ineligible[c.idx]}` : "Candidate · eligible, not selected") : "Same premise as an OSM candidate or within 100 m of a listed site (not a separate candidate)",
        "Ownership, access and consent unverified"]; }
    if (h.kind === "nres") { const c = h.c; return ["Commercial/industrial built-up (GHSL)", `${fmt(c.a / 1e4, 1)} ha non-residential built-up in this 2 km cell (2020)`,
      c.b ? `2010: ${fmt(c.b / 1e4, 1)} ha (× ${fmt(c.a / c.b, 2)})` : "2010: none", "Modelled from satellite imagery; context, not a demand value"]; }
    if (h.kind === "site") { const s = h.site; return [`${s.id}${s.user ? ` (${s.user})` : ""}`, `Evidence grade ${s.grade} (A = two sources, B = BEE only, C = OCM/OSM only) · ${s.access.replace("_", " ")}`, Object.entries(s.ch).filter(([, v]) => v !== 0).map(([k, v]) => `${k.replace("_", " ")} ${v === null ? "?" : v}`).join(" · "), `Confidence ${fmt(s.conf, 2)} · listed, not confirmed operational`]; }
    if (h.kind === "candidate") { const c = M.cands[h.i], why = out.planner.ineligible[h.i]; return [`${c.name || c.kind.replace("_", " ")}`, `Candidate · ${c.kind.replace("_", " ")} · cat ${out.planner.categories[h.i]}`, out.planner.chosenIds.has(c.id) ? "Selected in the portfolio" : why ? `Not eligible: ${why}` : "Eligible; not selected (lower value per rupee)"]; }
    if (h.kind === "settlement") return [`${M.P.name[h.i] || "Settlement"}`, `${M.P.place[h.i]} · beyond the access threshold · ${h.reached ? "reached by the selected sites" : "not reached by the selected sites"}`,
      M.P.hasPop ? `Population ≈ ${fmt(M.P.pop[h.i])} (WorldPop 2025 catchment, census-scaled; ${fmt(M.P.popRaw[h.i])} as published) · estimate` : "No population data in this bundle", `Place-type weight ${fmt(M.P.wPlace[h.i], 1)}`];
    const corrName = (i) => { const k = M.S.corr[i], n = M.b.corridors ? M.b.corridors[k] : null; return n ? n.replaceAll(",", " / ") : "Unnamed NH/SH corridor"; };
    if (h.kind === "corridorGap") return [`${corrName(h.i)} · corridor DC gap`, `No listed DC site within ${data.params["norm.spacing"] / 2} km on this highway (spacing ${data.params["norm.spacing"]} km)`,
      `${M.S.unit[h.i] >= 0 ? `District unit: ${rows[M.S.unit[h.i]].name} · ` : ""}gap in this unit: ${fmt(out.corridorGap.unitKm[M.S.unit[h.i]] || 0, 0)} km`, "1 km road sample (OSM S23); derived, listed not operational"];
    if (h.kind === "road") return [`${corrName(h.i)}`, `NH / SH road sample (OSM S23)${out.corridorGap.gap[h.i] ? " · within a DC gap" : " · within DC spacing of a listed site"}`];
    if (h.kind === "urbanGap") { const c = h.c; return ["Urban 1 km cell without a public site", `${c.town ? "Town or city node" : `${fmt(c.amen)} amenities`}${c.unit >= 0 ? ` · ${rows[c.unit].name}` : ""}`, `Urban definition: ${data.params["norm.urbanBasis"].replace(/_/g, " ")} · derived`]; }
    if (h.kind === "critical") return [`Single point of failure: ${h.c.site_id}`, `${h.c.dependent} settlement(s) within ${data.params["access.threshold"]} km road-equivalent have no other car-capable listed site`, h.c.towns.length ? `Towns: ${h.c.towns.slice(0, 3).join(", ")}` : "No town or city depends on it alone", "Recomputed from the current supply and access settings"];
    if (h.kind === "cluster") return [`${fmt(h.c.n)} listed sites`, `${fmt(h.c.car)} car-capable · ${fmt(h.c.dc)} with DC`, "Listed, not verified operational · click or zoom in for individual sites"];
    if (h.kind === "dropped") return [`Dropped: ${h.s.name || h.s.kind}`, "In the comparison portfolio, not in this scenario"];
    if (h.kind === "removed") return [`${M.sites[h.i].id} removed`, "Officer edit (phase 1)"];
    if (h.kind === "point") return [`Added: ${h.point.type.replace("_", " ")}`, `${h.point.lat.toFixed(5)}, ${h.point.lon.toFixed(5)} · officer edit (phase 1)`];
    return null;
  }
  function reasonText(s) {
    const parts = [];
    if (s.intervention === "upgrade") parts.push("adds a car DC gun at a listed site");
    if (s.covers.corridorKm > 0) parts.push(`closes ${fmt(s.covers.corridorKm, 0)} km of corridor DC gap`);
    if (s.covers.urbanCells) parts.push("fills an uncovered urban 1 km cell");
    if (s.covers.settlements) parts.push(`reaches ${s.covers.settlements} under-served settlements${s.covers.people !== null && s.covers.people !== undefined ? ` (≈ ${fmt(s.covers.people)} people, WorldPop estimate)` : ""}${s.covers.towns.length ? ` incl. ${s.covers.towns.slice(0, 2).join(", ")}` : ""}`);
    if (s.capacityKwh && s.role === "planner") parts.push(`adds about ${fmt(s.capacityKwh)} kWh/day of car capacity`);
    return parts.join("; ") || "no new coverage (preselected)";
  }

  // interaction
  let drag = null, pinch = null;
  const touches = new Map();
  canvas.style.touchAction = "none"; // the map owns pinch and pan gestures
  canvas.addEventListener("pointerdown", (e) => {
    touches.set(e.pointerId, { x: e.clientX, y: e.clientY }); try { canvas.setPointerCapture(e.pointerId); } catch { /* synthetic or already-released pointer */ }
    if (touches.size === 2) { const [a, b] = [...touches.values()]; const r = canvas.getBoundingClientRect(); pinch = { d: Math.hypot(a.x - b.x, a.y - b.y), s: view.s, mid: fromScreen((a.x + b.x) / 2 - r.left, (a.y + b.y) / 2 - r.top) }; drag = null; tip.hidden = true; return; }
    drag = { x: e.clientX, y: e.clientY, cx: view.cx, cy: view.cy, moved: false };
  });
  const endPointer = (e) => { touches.delete(e.pointerId); if (touches.size < 2) pinch = null; };
  canvas.addEventListener("pointercancel", (e) => { endPointer(e); drag = null; });
  canvas.addEventListener("pointermove", (e) => {
    const r = canvas.getBoundingClientRect(), mx = e.clientX - r.left, my = e.clientY - r.top;
    if (touches.has(e.pointerId)) touches.set(e.pointerId, { x: e.clientX, y: e.clientY });
    if (pinch && touches.size === 2) { // pinch: scale about the gesture midpoint, which stays under the fingers
      const [a, b] = [...touches.values()], d = Math.hypot(a.x - b.x, a.y - b.y), smx = (a.x + b.x) / 2 - r.left, smy = (a.y + b.y) / 2 - r.top;
      view.s = Math.max(0.3, Math.min(800, pinch.s * (d / Math.max(1, pinch.d)))); view.cx = pinch.mid[0] - (smx - W / 2) / view.s; view.cy = pinch.mid[1] + (smy - H / 2) / view.s; draw(); return; }
    if (drag) { const dx = e.clientX - drag.x, dy = e.clientY - drag.y; if (Math.abs(dx) + Math.abs(dy) > 3) drag.moved = true;
      if (drag.moved) { view.cx = drag.cx - dx / view.s; view.cy = drag.cy + dy / view.s; draw(); tip.hidden = true; return; } }
    const h = hitAt(mx, my), lines = h && describe(h);
    if (!lines) { tip.hidden = true; canvas.style.cursor = data.edit && data.edit.mode === "add" ? "crosshair" : "grab"; return; }
    canvas.style.cursor = "pointer";
    tip.replaceChildren(...lines.map((l, i) => { const e2 = document.createElement(i ? "span" : "b"); e2.textContent = l; return e2; }));
    tip.hidden = false; tip.style.left = `${Math.min(mx + 14, W - 270)}px`; tip.style.top = `${Math.min(my + 14, H - 110)}px`;
  });
  canvas.addEventListener("pointerup", (e) => {
    const wasPinch = touches.size === 2 || pinch; endPointer(e);
    const wasDrag = drag && drag.moved; drag = null; if (wasDrag || wasPinch) return;
    const r = canvas.getBoundingClientRect(), h = hitAt(e.clientX - r.left, e.clientY - r.top);
    if (data.lookup && data.lookup.pick) { const [lat, lon] = unproject(...fromScreen(e.clientX - r.left, e.clientY - r.top)); onSelect({ kind: "place", lat, lon }); return; }
    if (data.edit && data.edit.mode === "add" && (!h || h.kind !== "point")) { const [lat, lon] = unproject(...fromScreen(e.clientX - r.left, e.clientY - r.top)); onSelect({ kind: "place", lat, lon }); return; }
    if (h) { if (h.kind === "cluster") { const [x, y] = proj(h.c.lat, h.c.lon); fit([x - 18, y - 18, x + 18, y + 18]); return; } onSelect(h); }
  });
  canvas.addEventListener("pointerleave", () => { tip.hidden = true; });
  canvas.addEventListener("wheel", (e) => {
    e.preventDefault(); const r = canvas.getBoundingClientRect(), mx = e.clientX - r.left, my = e.clientY - r.top;
    const [x, y] = fromScreen(mx, my), k = Math.exp(-e.deltaY * 0.0015);
    view.s = Math.max(0.3, Math.min(800, view.s * k)); view.cx = x - (mx - W / 2) / view.s; view.cy = y + (my - H / 2) / view.s; draw();
  }, { passive: false });
  root.querySelector("[data-zoom-in]").addEventListener("click", () => { view.s = Math.min(800, view.s * 1.5); draw(); });
  root.querySelector("[data-zoom-out]").addEventListener("click", () => { view.s /= 1.5; draw(); });
  root.querySelector("[data-zoom-all]").addEventListener("click", () => fit(all));
  new ResizeObserver(resize).observe(canvas);
  return {
    render(d) { data = d; draw(); },
    fitUnit(ui) { if (W) fit(unitBBox(ui)); },
    fitPoint(lat, lon, km = 25) { const [x, y] = proj(lat, lon); fit([x - km, y - km, x + km, y + km]); },
    fitAll() { fit(all); },
    fitSection(sc) { if (!sc || !W) return; const b = [Infinity, Infinity, -Infinity, -Infinity]; for (const i of sc.sec) { const [x, y] = sP[i]; b[0] = Math.min(b[0], x); b[1] = Math.min(b[1], y); b[2] = Math.max(b[2], x); b[3] = Math.max(b[3], y); } fit(b, true, 0.12); },
    view: () => ({ ...view }),
    freeze, // freeze(true) while a column bar is dragged; freeze(false) resizes and redraws once
    setView(v) { if (!v || !(v.s > 0) || !Number.isFinite(v.cx) || !Number.isFinite(v.cy)) return; const nv = { cx: v.cx, cy: v.cy, s: Math.max(0.3, Math.min(800, v.s)) }; if (W === 0) pendingView = nv; else { cancelAnimationFrame(anim); view = nv; draw(); } },
    drawn: () => W > 0 && !!data, // the canvas has been sized and painted at least once
    reasonText,
    // QA hooks (read-only): drawn-marker counts, and per-district pixel vs model colour audit
    stats() { const c = {}; hits.forEach((h) => { c[h.kind] = (c[h.kind] || 0) + 1; }); c.labels = labelCount; return c; },
    basemap: () => base.status(),
    basemapStyles: () => base.styles(),
    setBasemapOn(v) { base.setOn(v); }, // QA only: compares tiles on and off
    setBasemapStyle(id) { base.setStyle(id); }, // redraw follows through the basemap's onChange
    zoomTo(lat, lon, s) { const [x, y] = proj(lat, lon); view = { cx: x, cy: y, s }; draw(); },
    unitColours: () => unitVis, // 1 = full district-unit colours, 0 = hidden at this zoom
    criticalSites: () => (data ? criticalSites(data.out, data.params) : []),
    firstHit(kind) { const h = hits.find((x) => x.kind === kind && x.sx > 20 && x.sy > 20 && x.sx < W - 20 && x.sy < H - 20); return h ? { x: h.sx, y: h.sy, lines: describe(h) } : null; },
    audit() {
      const spec = specOf(data), rows = data.out.shortage.rows, dpr = window.devicePixelRatio || 1, res = [];
      const hex = (h) => [1, 3, 5].map((k) => parseInt(h.slice(k, k + 2), 16));
      for (const d of districts) {
        if (d.unit < 0 || !d.path) continue;
        const [ax, ay] = toScreen(d.bbox[0], d.bbox[3]), [bx, by] = toScreen(d.bbox[2], d.bbox[1]);
        let found = null;
        for (let gy = 1; gy < 16 && !found; gy++) for (let gx = 1; gx < 16 && !found; gx++) {
          const px = Math.round(ax + ((bx - ax) * gx) / 16), py = Math.round(ay + ((by - ay) * gy) / 16);
          if (px < 2 || py < 2 || px > W - 3 || py > H - 3) continue;
          if (![[0, 0], [4, 0], [-4, 0], [0, 4], [0, -4]].every(([dx, dy]) => ctx.isPointInPath(d.path, (px + dx) * dpr, (py + dy) * dpr))) continue;
          const img = ctx.getImageData((px - 1) * dpr, (py - 1) * dpr, 3 * dpr, 3 * dpr).data;
          let uniform = true; for (let k = 4; k < img.length; k += 4) if (Math.abs(img[k] - img[0]) + Math.abs(img[k + 1] - img[1]) + Math.abs(img[k + 2] - img[2]) > 3) { uniform = false; break; }
          if (uniform) found = [px, py, [img[0], img[1], img[2]]];
        }
        const want = hex(spec.color(rows[d.unit], d.unit));
        if (!found) { res.push({ district: d.name, unit: rows[d.unit].name, ok: null, reason: "no uniform interior pixel in view" }); continue; }
        const diff = Math.max(...want.map((v, k) => Math.abs(v - found[2][k])));
        res.push({ district: d.name, unit: rows[d.unit].name, value: spec.fmt(spec.value(rows[d.unit], d.unit)), expected: want, actual: found[2], ok: diff <= 3 });
      }
      return { metric: data.metric, label: spec.label, legend: legendEl.textContent.includes(spec.label), districts: res };
    },
  };
}
