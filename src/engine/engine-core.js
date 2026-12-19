// Dynamic prediction engine: a dependency-aware, cached re-implementation of the rule-based
// stages of src/evinfra/prediction (supply filter, gaps G1-G3, energy demand D, compatible
// capacity C, requirements, region states, shortage/decision dates, PM E-DRIVE costs and the
// budgeted lazy-greedy planner). Pure ES module: no DOM, runs in the browser and in Node.
// Inputs: outputs/dynamic/engine_bundle.json (parameter-independent state exported by
// evinfra.prediction.dynamic_bundle). Parity with the Python engine at the baseline is tested
// in tests/js/parity.mjs. Every formula cites the Python function it mirrors.

import { taxonomy, typeOfKind, expandKinds, hostingOf } from "./premise-types.js";

export const FAMILIES = ["corridor", "urban", "settlement"];
// planner.GRID_LABEL (S68 grid basis)
export const GRID_LABEL = { osm: "OSM substation", kptcl_existing: "KPTCL substation (existing)", kptcl_with_proposed: "KPTCL substation (existing or proposed)" };
// S69 K-GIS public premises (planner.candidate_sources = osm_and_kgis_public; browser premise type "kgis_public")
export const KGIS_KINDS = new Set(["stu_bus_terminal", "stu_depot", "stu_vacant_land", "truck_terminal", "railway_station", "metro_station"]);
// planner.land_screen: public premise / government land (ownership share of the K-GIS survey parcel), never availability
export function landScreen(c, cfg) {
  const ls = cfg.decision.land_screen;
  if (!ls) return null;
  if (c.upgrade) return "existing site: land status not held";
  if (ls.public_kinds.includes(c.kind) || (c.kind === "parking" && c.category0 === "B")) return "public premise";
  if (c.govtPct === null) return "no government parcel recorded";
  return c.govtPct >= ls.govt_land_pct_min ? `government land (${c.govtPct}% of parcel)` : "not public";
}
const R_EARTH = 6371.0088;
const DEG = Math.PI / 180; // Python math.radians(x) == x * (pi / 180)
const COS_REF = Math.cos(15.0 * DEG);
const CHARGER_CLASSES = ["lev", "ac_car", "dc_car", "car_untyped", "legacy_dc", "unknown"];
const CLASS_KW = { lev: "lev", ac_car: "ac_car", dc_car: "dc_car", car_untyped: "ac_car", legacy_dc: "dc_car", unknown: null };
const AVAIL_LEVEL = { low: "low", central: "base", high: "high" };
const CAP_SCENARIOS = ["low", "central", "high"];
const CLASS_FAMILY = { lev: "lev", ac_car: "car", dc_car: "car" };

// ---- layered capacity model  [requirements.erlang_c, max_occupancy, delivered_kw, practical_occupancy, capacity_band]
export function erlangC(c, load) { // M/M/c probability that an arrival waits (Erlang B recursion)
  let b = 1;
  for (let k = 1; k <= c; k++) b = load * b / (k + load * b);
  return c * b / (c - load * (1 - b));
}
const RHO = new Map();
export function maxOccupancy(c, pWait) { // largest per-gun occupancy with busy-hour P(wait) <= pWait (bisection, 60 steps)
  const key = `${c}|${pWait}`;
  let v = RHO.get(key);
  if (v === undefined) {
    let lo = 0, hi = 1;
    for (let i = 0; i < 60; i++) { const mid = (lo + hi) / 2; if (erlangC(c, mid * c) <= pWait) lo = mid; else hi = mid; }
    v = lo; RHO.set(key, v);
  }
  return v;
}
function deliveredKw(vp, lvl, pGun, segs, segDem) { // mean power over occupied time: min(gun, vehicle) mixed by demand
  if (pGun <= 0) return 0;
  const ss = segs.filter((s) => vp[s] !== undefined);
  let dsum = 0; for (const s of ss) dsum += segDem[s] || 0;
  let num = 0, den = 0;
  for (const s of ss) {
    const w = dsum > 0 ? (segDem[s] || 0) / dsum : 1 / ss.length;
    if (w <= 0) continue;
    const v = vp[s][lvl]; num += w; den += w / (v === null ? pGun : Math.min(pGun, v));
  }
  return den > 0 ? num / den : pGun;
}
const practicalOcc = (n, fam, cs) => Math.min(cs.h / 24, maxOccupancy(Math.max(1, Math.trunc(n)), cs.pWait) / cs.peak[fam]);
function capBand(d, m, uVia) {
  if (m.nameplate <= 0) return d > 0 ? "no compatible capacity listed" : "no demand, no listed capacity";
  if (d > m.operational) return "exceeds operational capacity";
  if (d > m.practical) return "above practical capacity";
  return d / m.nameplate >= uVia ? "within practical capacity" : "below viability utilisation";
}
const FUEL_DEFAULT_C = "no brand/operator tag: default C (could be B if a PSU outlet; verify)";
const FUEL_ASSUMED_B = "no brand/operator tag: modelled B by the planner setting for untagged fuel stations (assumed PSU outlet; verify)"; // planner.UNTAGGED_FUEL_B

// ------------------------------------------------------------------ numeric helpers (Python parity)
export const rnd = (x, n = 4) => { // Python round(): half-to-even on exact binary ties
  if (x === null || x === undefined) return null;
  const y = x * 10 ** n;
  if (!Number.isInteger(y) && Number.isInteger(y * 2)) return (2 * Math.round(y / 2)) / 10 ** n;
  return Number(x.toFixed(n));
};
export function haversine(lat1, lon1, lat2, lon2) {
  const p1 = lat1 * DEG, p2 = lat2 * DEG, dp = p2 - p1, dl = (lon2 - lon1) * DEG;
  const a = Math.sin(dp / 2) ** 2 + Math.cos(p1) * Math.cos(p2) * Math.sin(dl / 2) ** 2;
  return 2 * R_EARTH * Math.asin(Math.min(1, Math.sqrt(a)));
}
export function project(lat, lon) { return [lon * DEG * R_EARTH * COS_REF, lat * DEG * R_EARTH]; }
export function unproject(x, y) { return [y / (DEG * R_EARTH), x / (DEG * R_EARTH * COS_REF)]; } // [lat, lon]
export function gridCell(lat, lon, km = 1) { const [x, y] = project(lat, lon); return [Math.floor(x / km), Math.floor(y / km)]; }
export function quantile(values, q) { // common.quantile, type 7
  const s = [...values].sort((a, b) => a - b);
  const pos = (s.length - 1) * q, lo = Math.floor(pos), hi = Math.ceil(pos);
  return lo === hi ? s[lo] : s[lo] + (s[hi] - s[lo]) * (pos - lo);
}
export const monthAdd = (ym, k) => { const i = +ym.slice(0, 4) * 12 + (+ym.slice(5, 7) - 1) + k; return `${String(Math.floor(i / 12)).padStart(4, "0")}-${String((i % 12) + 1).padStart(2, "0")}`; };
export const monthDiff = (a, b) => (+b.slice(0, 4) * 12 + +b.slice(5, 7)) - (+a.slice(0, 4) * 12 + +a.slice(5, 7));
const ceilPos = (x) => Math.ceil(Math.max(0, x));

// Grid-hash spatial index in projected km; distances are haversine (as geo.SpatialIndex).
export class Grid {
  constructor(lats, lons, ids, cellKm = 10) {
    this.lats = lats; this.lons = lons; this.ids = ids; this.k = cellKm; this.map = new Map();
    for (const i of ids) {
      const [x, y] = project(lats[i], lons[i]);
      const key = Math.floor(x / cellKm) * 100003 + Math.floor(y / cellKm);
      let b = this.map.get(key); if (!b) this.map.set(key, (b = [])); b.push(i);
    }
  }
  // all (i, d) with haversine d <= r, sorted by (d, i)  [geo.SpatialIndex.within]
  within(lat, lon, r) {
    const [x, y] = project(lat, lon), k = this.k, reach = Math.ceil((r * 1.06 + 0.05) / k);
    const cx = Math.floor(x / k), cy = Math.floor(y / k), out = [];
    for (let a = cx - reach; a <= cx + reach; a++) for (let b = cy - reach; b <= cy + reach; b++) {
      const bucket = this.map.get(a * 100003 + b); if (!bucket) continue;
      for (const i of bucket) { const d = haversine(lat, lon, this.lats[i], this.lons[i]); if (d <= r) out.push([i, d]); }
    }
    out.sort((p, q) => p[1] - q[1] || p[0] - q[0]);
    return out;
  }
  any(lat, lon, r, pred) {
    const [x, y] = project(lat, lon), k = this.k, reach = Math.ceil((r * 1.06 + 0.05) / k);
    const cx = Math.floor(x / k), cy = Math.floor(y / k);
    for (let a = cx - reach; a <= cx + reach; a++) for (let b = cy - reach; b <= cy + reach; b++) {
      const bucket = this.map.get(a * 100003 + b); if (!bucket) continue;
      for (const i of bucket) if ((!pred || pred(i)) && haversine(lat, lon, this.lats[i], this.lons[i]) <= r) return true;
    }
    return false;
  }
  // nearest (i, d) within maxKm or null  [geo.SpatialIndex.nearest]
  nearest(lat, lon, maxKm = 400) {
    if (!this.ids.length) return null;
    const [x, y] = project(lat, lon), k = this.k, cx = Math.floor(x / k), cy = Math.floor(y / k);
    const maxRing = Math.ceil((maxKm * 1.06) / k) + 1;
    let best = null;
    for (let ring = 0; ring <= maxRing; ring++) {
      for (let a = cx - ring; a <= cx + ring; a++) for (let b = cy - ring; b <= cy + ring; b++) {
        if (Math.max(Math.abs(a - cx), Math.abs(b - cy)) !== ring) continue;
        const bucket = this.map.get(a * 100003 + b); if (!bucket) continue;
        for (const i of bucket) {
          const d = haversine(lat, lon, this.lats[i], this.lons[i]);
          if (!best || d < best[1] || (d === best[1] && i < best[0])) best = [i, d];
        }
      }
      if (best && best[1] < (ring * k) * 0.95) break; // rings beyond are farther (projection scale >= 0.957)
    }
    return best && best[1] <= maxKm ? best : null;
  }
}

// ------------------------------------------------------------------ bundle decoding
function cols(block) { const c = {}; block.columns.forEach((n, i) => { c[n] = i; }); return c; }

// corridor index -> [signed offset m, road bearing deg, motorway 0/1] of the nearest road line (dynamic_bundle.road_offsets); null when not in the bundle
const sidesOf = (row, corridors) => (row ? new Map(corridors.map((c, k) => [c, row[k] && row[k].length ? row[k] : null])) : null);

export function decodeBundle(b) {
  const cfg = b.config;
  const sc = cols(b.sites), sites = b.sites.rows.map((r, i) => {
    const ch = {}; CHARGER_CLASSES.forEach((k) => { const v = r[sc[k]]; ch[k] = v === -1 ? null : v; });
    // classes present on the site (Python keeps a key with None when a BEE row has no count)
    const present = new Set(CHARGER_CLASSES.filter((k) => r[sc[k]] !== 0));
    return { idx: i, id: r[sc.id], lat: r[sc.lat], lon: r[sc.lon], grade: r[sc.grade], access: r[sc.access], sources: r[sc.sources],
      unit: r[sc.unit], conf: r[sc.confidence], car: !!r[sc.is_car_capable], dc: !!r[sc.is_dc_car], ch, present,
      corridors: new Set(r[sc.corridors]), hd: !!r[sc.heavy_duty_screen], census: r[sc.census_code], user: null,
      rkw: Object.fromEntries(CHARGER_CLASSES.map((k, j) => [k, r[sc.rated_kw] ? r[sc.rated_kw][j] : null])), life: r[sc.lifecycle],
      lw: sc.listing_weight === undefined ? 1 : r[sc.listing_weight], sides: sidesOf(b.corridor_sides && b.corridor_sides.sites[i], r[sc.corridors]) };
  });
  const smp = b.samples.rows, S = { n: smp.length, lat: new Float64Array(smp.length), lon: new Float64Array(smp.length),
    len: new Float64Array(smp.length), corr: new Int32Array(smp.length), unit: new Int32Array(smp.length) };
  smp.forEach((r, i) => { S.lat[i] = r[0]; S.lon[i] = r[1]; S.len[i] = r[2]; S.corr[i] = r[3]; S.unit[i] = r[4]; });
  // ulb: 1 inside an S68 K-GIS ULB, 0 outside, null when S68 is not in the bundle
  // smod: S69 GHSL SMOD 2020 urban class (>= 21) or null; undefined in bundles without S69
  const cells = b.cells.rows.map((r, i) => ({ idx: i, cx: r[0], cy: r[1], amen: r[2], town: !!r[3], anchor: r[4], unit: r[5], ulb: r[6] ?? null,
    smod: r.length > 7 ? r[7] : undefined, key: `${r[0]},${r[1]}` }));
  const cellIndex = new Map(cells.map((c) => [c.key, c.idx]));
  const places = b.settlements.places;
  const st = b.settlements.rows, P = { n: st.length, lat: new Float64Array(st.length), lon: new Float64Array(st.length),
    w: new Float64Array(st.length), place: st.map((r) => places[r[3]]), unit: new Int32Array(st.length), name: st.map((r) => r[5]) };
  st.forEach((r, i) => { P.lat[i] = r[0]; P.lon[i] = r[1]; P.w[i] = r[2]; P.unit[i] = r[4]; });
  // Both settlement weights: place type (assumption, previous baseline) and S37 WorldPop 2025 population (estimate).
  // pop = census-scaled (default population weighting); popRaw = WorldPop as published
  P.wPlace = new Float64Array(st.length); P.pop = new Float64Array(st.length); P.popRaw = new Float64Array(st.length);
  P.hasPop = st.length > 0 && st.every((r) => r[7] !== null && r[7] !== undefined && r[8] !== null && r[8] !== undefined);
  st.forEach((r, i) => { P.wPlace[i] = r[6] ?? r[2]; P.pop[i] = r[7] ?? 0; P.popRaw[i] = r[8] ?? 0; });
  const cc = cols(b.candidates), cands = b.candidates.rows.map((r, i) => ({ idx: i, id: r[cc.id], osm: r[cc.osm_id], kind: r[cc.kind],
    name: r[cc.name], lat: r[cc.lat], lon: r[cc.lon], category0: r[cc.category], basis: b.candidates.basis[r[cc.basis]],
    nearCarKm: r[cc.nearest_car_site_km], subKm: r[cc.nearest_substation_km], unit: r[cc.unit], corridors: new Set(r[cc.corridors]),
    // S68 K-GIS context (null when absent): substation distance per grid basis, BESCOM DT screen, ESCOM, ULB, KIADB
    gridKm: { osm: r[cc.nearest_substation_km], kptcl_existing: r[cc.kptcl_km] ?? null, kptcl_with_proposed: r[cc.kptcl_any_km] ?? null },
    kptclKv: r[cc.kptcl_kv] ?? null, kptclPropKm: r[cc.kptcl_proposed_km] ?? null, dtM: r[cc.dt_m] ?? null, dtRating: r[cc.dt_rating] ?? null,
    dtRatedM: r[cc.dt_rated_m] ?? null, dtCovered: !!r[cc.dt_section_dts], escom: r[cc.escom] ?? null, escomSection: r[cc.escom_section] ?? null, ulb: r[cc.ulb] ?? null, kiadb: r[cc.kiadb_estate] ?? null,
    // S69 context (null when absent): government land share of the parcel, 11 kV UG cable, IPDS DT, transport hub, GHSL
    kgis: KGIS_KINDS.has(r[cc.kind]), govtPct: r[cc.govt_land_pct] ?? null, ugM: r[cc.ug11kv_m] ?? null, ugFeeder: r[cc.ug11kv_feeder] ?? null,
    ipdsM: r[cc.ipds_dt_m] ?? null, gbM: r[cc.govt_building_m] ?? null, hubM: r[cc.hub_m] ?? null, hubKind: r[cc.hub_kind] ?? null,
    nres20: r[cc.nres_2020] ?? null, nres10: r[cc.nres_2010] ?? null, smod: r[cc.smod] ?? null,
    sides: sidesOf(b.corridor_sides && b.corridor_sides.candidates[i], r[cc.corridors]),
    // public-access eligibility (evinfra.prediction.eligibility): eligible / unconfirmed / excluded, with a reason
    accessStatus: r[cc.access_status] ?? "eligible", accessCode: r[cc.access_code] ?? null, accessReason: r[cc.access_reason] ?? null,
    // S72 commercial hosts (Portion 8): mapped footprint, hosting status from the source, a candidate within 100 m (possible same premise)
    footprint: r[cc.footprint_m2] ?? null, hosting: r[cc.hosting_status] ?? null, samePremise: r[cc.same_premise_as] ?? null,
    census: r[cc.census_code], cell: gridCell(r[cc.lat], r[cc.lon], cfg.norms.urban_cell_km.value).join(",") }));
  // D7: the planner's items = candidate premises, then every listed site as an upgrade (+1 car DC gun). Same fields, so the
  // planner treats both alike; what is not held for an existing site stays null.
  const blank = Object.fromEntries(Object.keys(cands[0] || {}).map((k) => [k, null]));
  const items = [...cands, ...sites.map((s, i) => { const r = b.sites.rows[i]; return { ...blank, idx: cands.length + i, siteIdx: i, upgrade: true, id: s.id, kind: "existing_site", name: `Listed site ${s.id}`,
    lat: s.lat, lon: s.lon, category0: "C", basis: "upgrade of an existing station: PM E-DRIVE Category C/D proposal (S52 cl. 5.5); MHI decides", unit: s.unit, corridors: s.corridors, census: s.census, cell: null, kgis: false,
    dtCovered: false, sides: s.sides, subKm: r[sc.osm_substation_km] ?? null, gridKm: { osm: r[sc.osm_substation_km] ?? null, kptcl_existing: r[sc.kptcl_km] ?? null, kptcl_with_proposed: null },
    escom: r[sc.escom] ?? null, escomSection: r[sc.escom_section] ?? null }; })];
  const units = b.units;
  const unitPop = new Float64Array(units.length), unitPopRaw = new Float64Array(units.length); // people per unit (S37 estimate)
  for (let i = 0; i < P.n; i++) if (P.unit[i] >= 0) { unitPop[P.unit[i]] += P.pop[i]; unitPopRaw[P.unit[i]] += P.popRaw[i]; }
  const segs = cfg.segments;
  const segInfo = segs.map((s) => b.forecast.segments[s]);
  const pathMonths = b.forecast.segments[segs[0]].rows.map((r) => r[0]);
  const sampleIdsAll = Array.from({ length: S.n }, (_, i) => i);
  const settleIdsAll = Array.from({ length: P.n }, (_, i) => i);
  const candGrid = new Grid(cands.map((c) => c.lat), cands.map((c) => c.lon), cands.map((c) => c.idx), 10);
  // S69 district economy per unit (Economic Survey 2025-26; context only). Multi-district units ("528;738") sum GSDP shares
  // and MSME counts; per-capita income is shown only for single-district units (no population-weighted average is held).
  const eco = b.phase1_layers && b.phase1_layers.economy ? new Map(b.phase1_layers.economy.rows.map((r) => [r[0], r])) : null;
  const unitEcon = units.map((u) => { if (!eco) return null; const parts = u.key.split(";").map((k) => eco.get(k)).filter(Boolean);
    if (!parts.length) return null; const sum = (j) => (parts.every((r) => r[j] !== null) ? parts.reduce((t, r) => t + r[j], 0) : null);
    return { gddpShare: sum(2), industryShare: sum(4), servicesShare: sum(5), pci: parts.length === 1 ? parts[0][6] : null, msmeUnits: sum(7), districts: parts.map((r) => r[1]) }; });
  return { b, cfg, sites, S, cells, cellIndex, P, cands, units, unitPop, unitPopRaw, unitEcon, segs, segInfo, pathMonths,
    sampleGrid: new Grid(S.lat, S.lon, sampleIdsAll, 5), settleGrid: new Grid(P.lat, P.lon, settleIdsAll, 5), candGrid,
    unitIndex: new Map(units.map((u, i) => [u.key, i])), candIndex: new Map(cands.map((c) => [c.id, c.idx])), motorway: new Set(b.corridor_sides ? b.corridor_sides.motorway_samples : []), items, itemIndex: new Map(items.map((c) => [c.id, c.idx])),
    siteIndex: new Map(sites.map((s) => [s.id, s.idx])), observedEnd: b.forecast.months_observed.at(-1), towns: townIndex(b) };
}
// S68 K-GIS urban local bodies: name -> { rings, type, box }. A name can have several polygons; all are tested together (even-odd).
function townIndex(b) {
  const L = b.phase1_layers && b.phase1_layers.ulb; if (!L) return null;
  const m = new Map();
  for (const [name, type, rings] of L.rows) { const t = m.get(name) || { name, type: (type || "").trim() || null, rings: [], box: [Infinity, Infinity, -Infinity, -Infinity] };
    for (const r of rings) { t.rings.push(r); for (const [x, y] of r) { t.box[0] = Math.min(t.box[0], x); t.box[1] = Math.min(t.box[1], y); t.box[2] = Math.max(t.box[2], x); t.box[3] = Math.max(t.box[3], y); } }
    m.set(name, t); }
  return m;
}
export function inTown(t, lat, lon) {
  if (lon < t.box[0] || lon > t.box[2] || lat < t.box[1] || lat > t.box[3]) return false;
  return inRings(t.rings, lat, lon);
}
function inRings(rings, lat, lon) { // even-odd over [lon, lat] rings
  let inside = false;
  for (const r of rings) for (let i = 0, j = r.length - 1; i < r.length; j = i++) { const [xi, yi] = r[i], [xj, yj] = r[j];
    if ((yi > lat) !== (yj > lat) && lon < ((xj - xi) * (lat - yi)) / (yj - yi) + xi) inside = !inside; }
  return inside;
}
/** A map point added in Infrastructure Edit Mode: its district unit and Census 2011 code (S20 polygon it falls in; -1 outside Karnataka)
 *  and the corridors with a road sample within norms.corridor_buffer_km, as the bundle derives them for listed sites. */
export function locatePoint(M, lat, lon) {
  const d = M.b.districts.find((x) => inRings(x.rings, lat, lon));
  if (!M.roadGrid) M.roadGrid = new Grid(M.S.lat, M.S.lon, Array.from({ length: M.S.n }, (_, i) => i), 5);
  const corridors = new Set(M.roadGrid.within(lat, lon, M.cfg.norms.corridor_buffer_km.value).map(([j]) => M.S.corr[j]));
  return { unit: d ? d.unit : -1, census: d ? d.census_code : null, corridors };
}
/** Centre of a 1-km planning cell, the inverse of gridCell. */
export function cellCentre(c, km = 1) { return [((c.cy + 0.5) * km) / (DEG * R_EARTH), ((c.cx + 0.5) * km) / (DEG * R_EARTH * COS_REF)]; }

// ------------------------------------------------------------------ parameter registry
// Reference results of the default scenario under each settlement prioritisation (people newly within reach, settlements
// newly within reach). Not live results: tests/js/portion5_check.mjs recomputes them and fails when they drift.
const SEGMENT_NAMES = { two_wheeler: "Private two-wheelers", two_wheeler_hire: "Hired two-wheelers", e_auto: "E-autos", car_private: "Private cars", car_cab: "Taxis" };
export const WEIGHTING_REFERENCE = { population: [7572395, 3478], population_raw: [7808504, 3474], place_type: [7421805, 3487] };
// phase: 1 evidence & supply, 2 demand & adoption, 3 capacity, norms & need, 4 costs, funding & grid,
// 5 sites, allocation & delivery. A parameter only affects nodes of its own or later phases.
// map: false marks parameters with no independent geographic representation (asterisk in the UI).
// Officer-facing tooltip for every parameter: what it does and what changing it means, in plain words, 30 words at most.
// The technical text (sources, config keys, measured figures) stays on each parameter as `detail` for documentation and tests.
// tests/js/plain_help_check.mjs fails if a parameter has no entry here or an entry runs over 30 words.
export const PLAIN_HELP = {
  "supply.include": "Which charger lists count as existing supply: the government BEE list, crowdsourced maps, and optionally private chargers. A place on several lists counts once.",
  "supply.paramSet": "How listed chargers become usable capacity. Evidence uses each charger's recorded power and Karnataka's reported share of chargers actually working; Previous uses older rough assumptions.",
  "supply.kwLevel": "Power assumed for chargers whose listing has no believable power rating. Higher assumes faster chargers, so more existing capacity.",
  "supply.editsOn": "Turn on to include the changes you made on the map (sites removed, upgraded or added) in this plan. The original records are never changed.",
  "supply.edits": "The changes you made on the map for this plan: listed sites removed, sites upgraded with an extra car charger, or new sites added.",
  "demand.adoption": "Scales how fast EV registrations grow from now on. 1.0 is the central forecast; lower or higher tests slower or faster adoption. Past registrations are unchanged.",
  "demand.weighting": "How each district's charging demand is spread across its towns and villages: by estimated population (default), by the original population estimates, or by settlement size.",
  "demand.quantile": "Which forecast to plan for: Low, Central or High EV growth. Higher means more EVs, more charging demand and earlier shortages.",
  "demand.interval": "How the forecast's low-to-high range is calculated. It changes how wide the uncertainty is, not the central forecast. Leave the default unless testing.",
  "demand.horizon": "The future date the plan is sized for. Later dates mean more EVs, more chargers needed and less certain forecasts.",
  "demand.assessAt": "Judge each district's charging situation on today's EVs (default) or on the EVs forecast for the planning horizon.",
  "demand.segments": "Which vehicle types need public charging in the plan. Buses and goods vehicles are always left out because they charge at their own depots.",
  "demand.paramSet": "Source of the driving and charging figures below: Evidence uses a 2023 Bengaluru EV-owner survey and certified vehicle efficiency; Previous uses older assumptions.",
  "demand.km": "How far each vehicle travels per day. More kilometres means more energy needed, so more charging demand.",
  "demand.kwh": "How much electricity a vehicle uses per kilometre. Higher means more charging demand for the same distance.",
  "demand.public": "Share of charging done at public chargers rather than at home or work. Higher means more demand on public chargers.",
  "demand.publicBySeg": "Optional: set the public charging share separately for each vehicle type. Types not set here follow the general setting above.",
  "demand.homeBlocked": "How many more owners lack charging at home. Owners without home charging rely on public chargers, so a higher value raises public demand.",
  "demand.fleetBasis": "Which EVs count as on the road: all registered since 2003 (default) or only those registered since January 2022.",
  "demand.retirement": "Share of EVs assumed to go off the road each year. Higher means fewer EVs remain, so less charging demand. No official scrappage data exists.",
  "demand.fleetAdditions": "Fleets an agency reports adding, such as taxi or e-auto fleets, counted in a district from their start month. Depot-charged buses are left out.",
  "cap.aggregation": "How the statewide shortfall is totalled: add up each district's shortfall (default), or let spare chargers in one district cover shortages in another.",
  "states.inventoryCheck": "When demand is more than every listed charger could supply running all day, flag the listing as incomplete (default) instead of declaring a shortage.",
  "cap.scenario": "How much of the listed charger supply to trust: Low counts only well-confirmed sites, High counts every listing as mostly working. Affects capacity, shortages and the plan.",
  "cap.model": "Retired setting kept only to reproduce older results. The current capacity model is always used.",
  "cap.service": "How likely a driver may find every charger busy at the peak hour. Lower is stricter, so each charger counts for less and more chargers are needed.",
  "cap.power": "How much power vehicles can actually draw. A fast charger adds nothing if the vehicle can only take a lower power.",
  "cap.viability": "Minimum share of the day a charger must be in use to pay its way. Changes only the viability labels, not charger counts or site choice.",
  "cap.utilisation": "Retired setting kept only to reproduce older results. The current capacity model does not use it.",
  "cap.hours": "Hours per day a charger is open. Fewer hours means less charging capacity from each charger.",
  "cap.compat": "Advanced: which vehicles can use which connectors. Normally follows Charging Supply Confidence; change it only to test compatibility on its own.",
  "tech.carKw": "Power of the car charger at each new site. Faster chargers cost more, so the budget buys fewer sites, and most cars cannot use the extra speed.",
  "norm.spacing": "Maximum distance between fast chargers along highways. A shorter spacing finds more highway gaps, so more sites are needed.",
  "norm.bothSides": "On: highways need a charger on each side of the road. Off: one charger serves traffic in both directions.",
  "norm.urbanK": "For the map-based town definition only: how many shops and amenities nearby make a 1 km square count as town. Higher means fewer town squares.",
  "norm.urbanBasis": "Which areas count as towns for the town charging rule: a map-based estimate, official municipal boundaries (much larger areas), or built-up areas seen from satellite.",
  "norm.anchorR": "For the map-based town definition: how close a square must be to a town centre to count. Stops well-mapped rural areas counting as towns.",
  "access.threshold": "Road distance beyond which a settlement counts as lacking a nearby charger. Also how far a new site is assumed to serve.",
  "access.detour": "Roads are longer than straight lines; this factor turns straight-line distance into road distance. The default, 1.32, was measured on Karnataka roads.",
  "states.pressureQ": "How high a district's demand must rank, compared with other districts, for it to be labelled high pressure.",
  "states.capRatio": "How far demand must exceed capacity for a district to be labelled short of chargers. Lower labels more districts short.",
  "states.risingRatio": "How much faster next year's registrations must be than last year's for a district to be labelled rising.",
  "states.trendMethod": "Whether each district's growth follows the state trend only, or also its own recent share of registrations (default). Most reliable for the next six months.",
  "states.minReg": "Districts with fewer EV registrations than this in the last year are marked 'evidence too weak' instead of being given a shortage label.",
  "cost.gst": "GST rate on charging equipment. GST is paid on top but the subsidy does not cover it, so a higher rate raises the cost.",
  "cost.upstream": "Cost of connecting each site to the grid. Leave blank for the standard estimate, or enter an ESCOM estimate in ₹ lakh.",
  "cost.otherFunding": "Extra public money per site from other schemes, for new sites and upgrades alike. It raises the public cost and lowers what the operator pays.",
  "cost.fuelCategory": "Subsidy category assumed for fuel stations with no known brand: C (other location) or B (oil-company outlet). This changes their cost and which sites the budget buys.",
  "grid.basis": "Which substation map is used to judge how close candidate sites are to the power grid. Distance only: spare grid capacity is unknown.",
  "grid.maxSubKm": "Leave out candidate sites farther than this from a substation. Distance is only a rough guide to how easily a site connects.",
  "grid.dtScreen": "Bengaluru area only: keep candidates only if a large enough distribution transformer is nearby. Spare transformer capacity is not known.",
  "land.screen": "Keep only candidates on public premises or government land. Passing is a lead to check, not proof that the land is available.",
  "grid.constrained": "Districts the ESCOM reports as short of grid capacity. No new sites are planned there until the grid is upgraded.",
  "cost.upgradeGrid": "Share of a new grid connection's cost charged when upgrading an existing site. Default is the full cost; lower it only if the ESCOM confirms spare capacity.",
  "plan.area": "Limit the plan to the ticked districts. None ticked means all of Karnataka.",
  "plan.town": "Limit the plan to one town. Only premises and needs inside the town count; demand still comes from the surrounding district.",
  "plan.corridor": "Limit the plan to one highway, or a stretch between two towns. Only sites within 1 km of the road count.",
  "plan.siteTarget": "Stop after this many sites, best value first. Leave blank to keep adding sites until the budget runs out.",
  "plan.goal": "Set a coverage target and the plan adds the most cost-effective sites until it is met; the result shows the money needed. The budget is ignored.",
  "plan.interventions": "Whether the plan builds new sites, upgrades existing listed sites with an extra car charger, or both. Whether listed sites actually work is unknown.",
  "plan.budget": "Public money available for new sites, in ₹ lakh. The plan picks the best sites within it. ₹50 crore is only a reference figure until you enter a budget.",
  "plan.budgetEntered": "Shows whether you have entered a budget. Off means the ₹50 crore reference figure is being used.",
  "plan.objective": "What makes a site good: bringing people much closer to a charger (default), or bringing more settlements within reach of one.",
  "plan.equity": "How much weight goes to reaching under-served places rather than serving the most EV demand. 0% is pure efficiency; 100% is under-served places only.",
  "plan.mode": "Efficiency favours places with the most EVs; Equity favours under-served places regardless of how many EVs they have.",
  "plan.upgradeFrom": "Which listed sites may be upgraded: only those that already have a car charger (default), or any listed public site.",
  "plan.wCorridor": "How much the plan values closing highway charging gaps, compared with its other goals.",
  "plan.wUrban": "How much the plan values filling town areas that have no charger, compared with its other goals.",
  "plan.wSettlement": "How much the plan values bringing under-served towns and villages within reach, compared with its other goals.",
  "plan.wCapacity": "How much the plan values adding chargers where existing chargers cannot meet car demand. 0 means coverage only.",
  "plan.floor": "Minimum number of new sites in each district, so every district gets some. The remaining budget then goes to the best sites anywhere.",
  "plan.catACap": "Maximum share of the subsidy that can go to Category A sites, which are fully publicly funded. Guidance suggests at most 20%.",
  "plan.kinds": "Which kinds of premises can become new charging sites: fuel stations, parking, bus and railway stations, government premises, depots, or commercial places like malls and hotels.",
  "plan.unconfirmed": "Also allow premises where public access is not confirmed, such as some parking lots and depots. Off by default.",
  "plan.accessOverrides": "Premises you confirmed as publicly accessible on the map, with how access and permission were established. These become eligible sites.",
  "plan.locks": "Sites you forced into the plan or excluded from it using the map.",
  "plan.verifyShare": "Share of the budget spent checking in person whether listed chargers really work, starting in districts where the records are least certain.",
  "plan.verifyCost": "Cost of checking one listed site in person, in ₹ lakh. This is an estimate.",
  "plan.unitCaps": "Optional maximum public spend on new sites in each district, set in the District budget table. Empty means no district limit.",
  "plan.redundancyShare": "Share of the budget for back-up sites beside chargers that a town depends on alone. Once every possible back-up is funded, more money adds nothing.",
  "delivery.lead": "Months from sanction until a charger is working. Each district's decision date is its expected shortage date minus this time.",
  "delivery.gridDelay": "Extra months the ESCOM reports for grid connection, added to the delivery lead time.",
};
// help shown to officers comes from PLAIN_HELP; the previous technical text is kept as `detail`
const withPlainHelp = (list) => list.map((d) => (PLAIN_HELP[d.id] ? { ...d, detail: d.help, help: PLAIN_HELP[d.id] } : d));
export function buildParams(M) {
  const c = M.cfg, e = c.energy, pubSegs = M.segs.filter((s, i) => M.segInfo[i].public_planning);
  return withPlainHelp([
    // ---- phase 1
    { id: "supply.include", phase: 1, reg: ["B1", "B3", "B4"], label: "Chargers Included in Count", type: "multi", nonEmpty: true, def: ["bee", "crowd"], map: true,
      options: [["bee", "B: Government BEE-listed chargers"], ["crowd", "C: Crowdsourced-map chargers (Open Charge Map, OpenStreetMap)"], ["private", "Private: restricted-access or customer-only listed chargers"]],
      help: "A count of included charger listings, not of verified working chargers. Ticking several counts their union: a place listed by BEE and a crowd map is one site, counted once. Private adds the listings tagged restricted or customer-only; they are counted as supply but are not assumed open to the public or working. Default: B + C." },
    { id: "supply.paramSet", phase: 1, reg: ["B5", "B7", "B11"], label: "Supply evidence set", type: "select", def: e.supply_parameter_set.value, map: true,
      options: [["evidence", "Evidence (S48: rated kW, Karnataka operating shares)"], ["assumption", "Previous assumptions (class kW, availability 0.55/0.75/0.95)"]],
      help: `The only control for the working share of listed chargers. Evidence (default): each BEE charger's rating is used as kW when it lies inside its connector standard's range (else the class kW below), and the working share is the Karnataka reported operating share, low ${e.availability.low} (BESCOM EV Mithra app, 166 of 310, Jan 2025), base ${e.availability.base} (the two pooled), high ${e.availability.high} (OMC report, 2,039 of 2,400, Mar 2026). These are low/base/high bounds for all chargers, not values per charger class. Previous assumptions: class kW for every charger and working share ${Object.values(e.previous_supply_assumptions.availability).filter((x) => typeof x === "number").join(" / ")} (unsourced). Phase 3 "Availability" picks low, base or high from the set chosen here. A new ESCOM, CPO or operator report enters through the evidence set (S48), not through a separate control.` },
    { id: "supply.kwLevel", phase: 1, reg: ["B7"], label: "Charger power assumption by class", type: "select", def: "base", map: false,
      options: ["low", "base", "high"].map((k) => [k, `${k[0].toUpperCase()}${k.slice(1)} (Light EV ${e.charger_kw.lev[k]}, AC car ${e.charger_kw.ac_car[k]}, DC car ${e.charger_kw.dc_car[k]} kW)`]), // labels read the config, so they cannot drift from the calculation
      help: "Fallback only: class kW (config energy.charger_kw) for chargers whose listed rating is missing or outside its connector standard's range, and for OCM/OSM-only sites. A plausible recorded rating is never overridden. Under the previous supply set every charger uses class kW. The Simple view uses Base." },
    { id: "supply.editsOn", phase: 1, reg: ["B1"], label: "Include infrastructure changes", type: "toggle", def: false, map: true,
      help: "Off: the listed infrastructure as recorded. On: the changes saved in Infrastructure Edit Mode on the map (remove a listed site, upgrade it, or commission an eligible candidate) are applied to this scenario only. The source registry is never changed, and a change is a hypothesis, not evidence that it can be built." },
    { id: "supply.edits", phase: 1, reg: ["B1"], label: "Infrastructure changes (scenario only)", type: "edits", def: { removed: [], upgraded: [], added: [] }, map: true, showIf: (p) => p["supply.editsOn"],
      help: "Edited on the map in Infrastructure Edit Mode. Remove: the listed site leaves supply. Upgrade: one more car DC charger at a public listed site (its spare load, space and consent are unknown). Commission: an eligible candidate becomes a site with the planner's own configuration (BESCOM Configuration 1: one CCS-II car charger and two light-EV chargers). Edits feed gaps, capacity, requirements and the planner." },
    // ---- phase 2
    { id: "demand.adoption", phase: 2, reg: ["A7"], label: "EV Adoption Scenario Adjustment", type: "range", def: 1.0, min: 0.5, max: 1.6, step: 0.05, map: true,
      help: "Adjust the predicted growth in future EV registrations to test lower or higher adoption scenarios. This does not change observed registrations or replace the forecasting model. 1.0 = the central forecast (the Simple view always uses 1.0). It scales registrations after the last observed month and carries through fleet, demand, requirements, district-unit states, shortage dates and planner weights." },
    { id: "demand.weighting", phase: 2, reg: ["C3"], label: "Settlement Prioritisation", type: "select",
      def: M.P.hasPop ? (M.b.settlements.weighting || "population") : "place_type", map: true,
      options: M.P.hasPop ? [["population", "Population (default): WorldPop 2025 rescaled to Census 2011 district totals"], ["population_raw", "Population (original estimates): WorldPop 2025 without Census rescaling"], ["place_type", "Settlement type: city 10, town 5, village 1"]] : [["place_type", "Settlement type: city 10, town 5, village 1"]],
      refs: WEIGHTING_REFERENCE,
      help: "Where demand sits inside each district unit, and which under-served settlements count most. Spreads each unit's VAHAN-based demand over its settlements and weights under-served settlements, critical sites and back-up sites. Population: WorldPop R2025A 2025 (CC BY 4.0, modelled) allocated to the nearest OSM settlement; the default keeps WorldPop's placement within each Census 2011 district but scales district totals to their 2011 shares, because WorldPop's own district totals diverge strongly from the census (e.g. Udupi 2.7×, Bengaluru Urban 0.9× its 2011 count). Place type: city 10, town 5, suburb 2, village 1, hamlet 0.5 (assumption). Unit and statewide demand totals do not change." },
    { id: "demand.quantile", phase: 2, reg: ["A6", "D6"], label: "Forecast Level", type: "select", ui: "stops", def: "p50", map: true,
      options: [["p10", "Low (P10)"], ["p50", "Central (P50)"], ["p90", "High (P90)"]],
      help: "A planning uncertainty control, not an edit to the forecast: lower means a lower EV adoption forecast, 50 the central forecast, higher a higher one. The forecasting engine produces only the 10th, 50th and 90th percentiles, so only those three positions exist; no intermediate forecast is interpolated. It sets the fleet path that drives demand, requirements and shortage dates." },
    { id: "demand.interval", phase: 2, reg: ["A8", "H8"], label: "Forecast Interval Method", type: "select", def: "pooled", map: false, showIf: (p) => p["demand.quantile"] !== "p50" || p["demand.interval"] === "empirical",
      options: [["pooled", "Pooled sqrt(h), reconciled segments (engine)"], ["empirical", "Empirical per horizon, independent segments (previous)"], ["pooled_level", "Pooled 6/94% level, h^0.25 (experimental, wider bands)"]],
      help: "Changes P10 / P50 / P90 and the cumulative fleet band. Test F coverage on the same 126 evaluations: pooled 68.3%, previous 64.3% (target 80%, not met); see the calibration panel. Pooled P50s of the ten segments sum to the statewide P50. Experimental pooled_level (not the default): same P50, bands from the 6th/94th percentiles of pooled errors widening with h^0.25; Test F coverage 78.6% vs 67.5% for the engine method, at a mean P90/P10 of 2.14 vs 1.60 and a worse interval score. Test F had already been examined, so this is not an untouched holdout. The March 2026 step-up is still missed at every horizon. None of the methods meets the 80% coverage target. Shown only at the low or high Forecast Level, where it matters; pooled and pooled_level leave the central forecast unchanged, but empirical does not reconcile segments and so also moves the central forecast, which is why it stays visible while selected." },
    { id: "demand.horizon", phase: 2, reg: ["D5", "D7"], label: "Planning horizon", type: "select", def: "2027-12", map: true,
      options: ["2026-12", "2027-06", "2027-12", "2028-12", "2029-12", "2030-12"].map((m) => [m, m]), // reliability marks (★) come from the backtest file, not from this list
      help: "Fleet horizon for statewide requirements. All horizons stay available; the ★ beside a horizon and the note above come from the rolling-origin backtest (outputs/web/horizon_validation.json)." },
    { id: "demand.assessAt", phase: 2, reg: ["D2"], label: "Assess district-unit states at", type: "select", def: "now", map: true,
      options: [["now", "Now (observed fleet, as the engine)"], ["horizon", "Planning horizon (forecast fleet)"]],
      help: "Which fleet the district-unit states, capacity gaps and per-unit extra chargers are measured on: the observed fleet now (default) or the forecast fleet at the planning horizon. Expect few state changes: a unit's pressure is ranked against the other units, so growth that lifts every unit alike leaves the ranking as it was; what moves is the capacity test (demand against listed capacity) and the count of extra chargers. At Dec 2027 that is 3 car states and 26 → 392 extra car chargers; at Dec 2030, 20 states. Shortage dates always follow the forecast month by month, so they do not depend on this setting. The statewide requirement always uses the planning horizon; the per-unit count uses this date, so the two differ by design." },
    { id: "demand.segments", phase: 2, reg: ["A4"], label: "Vehicle Categories Included in Public Demand", type: "multi", def: pubSegs, map: false,
      options: pubSegs.map((s) => [s, SEGMENT_NAMES[s] || s.replaceAll("_", " ")]), help: "All five are included by default (config segments.public_planning). Buses and goods vehicles are never included: they are assumed to charge at depots. The public charging share is set per vehicle category by the evidence set (S38 survey, main charging location), not by this control." },
    { id: "demand.paramSet", phase: 2, reg: ["A9", "A10", "A11", "A12"], label: "Demand factor set", type: "select", def: e.parameter_set.value, map: false,
      options: [["evidence", "Evidence (S46: Bengaluru survey, certified kWh/km)"], ["assumption", "Previous assumptions (baseline)"]],
      help: "Which km/day, kWh/km, public-share and home-charging values the low/base/high selectors below use. Evidence = S46 (CSTEP 2023 Bengaluru EV-owner survey; PM E-DRIVE and ICCT certified energy weighted by Karnataka maker mix)." },
    { id: "demand.km", phase: 2, reg: ["A9"], label: "Daily km per vehicle", type: "select", def: "base", map: false, options: [["low", "Low"], ["base", "Base"], ["high", "High"]], help: "Evidence: surveyed daily km (S38 bins: low/base/high = bin lower edges/midpoints/upper edges). Baseline: previous ranges (energy.km_per_day)." },
    { id: "demand.kwh", phase: 2, reg: ["A10"], label: "Energy per km", type: "select", def: "base", map: false, options: [["low", "Low"], ["base", "Base"], ["high", "High"]], help: "Evidence: certified kWh/km weighted by Karnataka maker mix; the high bound keeps the previous assumption where real-world use is unquantified (energy.kwh_per_km)." },
    { id: "demand.public", phase: 2, reg: ["A11"], label: "Public charging share", type: "select", def: "base", map: false, options: [["low", "Low"], ["base", "Base"], ["high", "High"]], help: "Evidence: share of surveyed owners whose main charging location is public; low/high = 95% interval (energy.public_share)." },
    { id: "demand.publicBySeg", phase: 2, reg: ["A11"], label: "Public charging share by vehicle category", type: "levels", def: {}, map: false,
      help: "Optional. The S38 survey gives a separate low, base and high public share for each vehicle category (stated main charging location, not metered energy). A category set here uses its own level; the others follow the level above. Outside Bengaluru these shares are an assumption." },
    { id: "demand.homeBlocked", phase: 2, reg: ["A12"], label: "Change in owners without home charging", type: "range", def: 0, min: -0.1, max: 0.3, step: 0.05, map: false,
      help: "p' = p + Δ·(p_no − p) for private cars and two-wheelers; p_no = public share of owners without home charging (evidence 0.80 from S38; baseline 0.9)." },
    { id: "demand.fleetBasis", phase: 2, reg: ["A3"], label: "Fleet basis", type: "select", def: e.fleet_basis.value, map: true,
      options: [["registered_stock", "Registered stock (VAHAN BEV, 2003 onward)"], ["since_2022", "Since Jan 2022 (previous proxy)"]],
      help: "Registered stock adds the observed pre-2022 VAHAN BEV registrations (S46) to the fleet; deregistrations are not published, so retirement stays the control below." },
    { id: "demand.retirement", phase: 2, reg: ["A3"], label: "Annual EV Retirement Rate (assumption)", type: "range", def: 0, min: 0, max: 0.1, step: 0.01, map: false, pct: true,
      help: "An assumption, not an observed Karnataka scrappage rate: no deregistration data by fuel or vehicle category are held, so one rate applies to every category. Each monthly cohort of registrations (pre-2022 cohorts included under registered stock) survives (1 − r) per year of age. Retired vehicles leave the projected stock before demand is calculated: fleet, demand, capacity adequacy, requirements, district-unit states and shortage dates follow. Observed registrations never change. The planner's site weights use next-12-month registrations (a flow), so retirement does not move the chosen sites. 0% = none." },
    { id: "demand.fleetAdditions", phase: 2, reg: ["A17"], label: "Agency-reported fleet additions", type: "fleet", def: [], map: true, external: true,
      help: "External input: dated fleet procurements (e.g. STU e-buses are depot-charged and excluded; cab or e-auto fleets count). Added to a unit's fleet from the stated month." },
    // ---- phase 3
    { id: "cap.aggregation", phase: 3, reg: ["D6"], label: "Requirement Pooling", type: "select", def: c.energy.requirement_aggregation.value === "unit_sum" ? "unit" : "state", map: false,
      options: [["unit", "Sum of unit shortfalls (engine)"], ["state", "Statewide net (previous: spare capacity anywhere offsets shortfall elsewhere)"]],
      help: "Statewide netting lets surplus chargers in one unit serve demand in another; the unit sum does not. Dec 2027 base: 412 vs 138 car guns." },
    { id: "states.inventoryCheck", phase: 3, reg: ["D2"], label: "Inventory Check", type: "select", def: c.region_states.thresholds.inventory_check.value ? "on" : "off", map: true,
      options: [["on", "Flag as inventory incomplete (engine)"], ["off", "Classify as shortage (previous)"]],
      help: "Where demand exceeds what every listed charger could deliver running 24 h, the listing cannot be the supply: the unit is marked 'listed inventory cannot carry demand' instead of a shortage state." },
    { id: "cap.scenario", phase: 3, reg: ["B9", "D6"], label: "Charging Supply Confidence", type: "select", def: "central", map: true,
      options: [["low", "Low: only well-confirmed sites, conservative working share"], ["central", "Central: listed sites weighted by evidence confidence (default)"], ["high", "High: all listings, optimistic working share"]],
      help: `The one officer-facing supply assumption. It sets which listings count (evidence weight), the working share of listed chargers (supply evidence set: ${e.availability.low} / ${e.availability.base} / ${e.availability.high}) and the linked connector compatibility, and carries through practical capacity, district-unit states and capacity bands, decision dates, the requirement and Impact. Capacity gaps still compare all three. Listed is not operational: no site-level status is held.` },
    { id: "cap.model", phase: 3, reg: ["B9"], label: "Capacity model (retired: layered)", type: "select", def: e.capacity_model.value, map: true, retired: true,
      options: [["layered", "Layered"], ["observed_utilisation", "Previous: P·H·u·a·confidence"]],
      help: "Retired from the interface (Portion 6): the engine uses the layered model. Kept only so tests can reproduce earlier engine versions exactly." },
    { id: "cap.service", phase: 3, reg: ["B10"], label: "Queue Waiting Limit (%)", type: "range", def: e.capacity_model.service_wait_probability[e.capacity_model.levels.service], min: 0.01, max: 1, step: 0.01, map: false, pct: true,
      marks: ["low", "base", "high"].map((l) => [e.capacity_model.service_wait_probability[l], { low: "strict", base: "base", high: "tolerant" }[l]]),
      help: "A modelling assumption, not an Indian service standard: the busy-hour chance that an arriving vehicle finds every gun busy and waits (Erlang C over the guns of a class at a site, with the survey busy-hour peak factor). Lower = stricter = less practical capacity per charger, so more extra chargers; higher = more tolerant. Reference points: 20% strict, 30% base (default), 50% tolerant. Limits: at 0% no arriving vehicle may ever wait, which random arrivals cannot meet, so practical capacity would be zero: the slider starts at 1%. At 100% any wait is accepted and capacity is limited only by operating hours." },
    { id: "cap.power", phase: 3, reg: ["B7"], label: "Power vehicles draw", type: "select", def: e.capacity_model.levels.power, map: false,
      options: [["low", "Low (e-2W all slow 0.78 kW)"], ["base", `Base (S38: e-2W ${e.capacity_model.vehicle_power_kw.lev.two_wheeler.base} kW, car 3.3/25 kW, cab 7.2/50 kW)`], ["high", "High (vehicle never limits: gun rating)"]],
      help: "Layered model: delivered power = min(gun kW, vehicle kW), from S38 Table 6 (CSTEP market review, 2023). Faster guns add no energy capacity where vehicles cannot draw it." },
    { id: "cap.viability", phase: 3, reg: ["B10"], label: "Minimum Utilisation for Viability (%)", type: "range", def: e.capacity_model.viability_utilisation_24h.base, min: 0.01, max: 1, step: 0.01, map: false, pct: true,
      help: "An illustrative assumption, not a Karnataka benchmark: the minimum share of a charger's 24-hour capacity that must be used for a site to count as viable (8–10% is cited, Design doc [7], basis not stated; default 9%). It changes viability labels (the 'below viability' band and the upper end of the build window), never charger counts or site selection. Range 1–100%: at 0% the build-window count divides by zero." },
    { id: "cap.utilisation", phase: 3, reg: ["B10"], label: "Charger utilisation u (retired)", type: "range", def: e.utilisation.base, min: 0.02, max: 0.2, step: 0.01, map: false, retired: true,
      help: "Retired: used only by the previous capacity model, kept for exact reproduction of earlier versions in tests." },
    { id: "cap.hours", phase: 3, reg: ["B12"], label: "Operating hours per day H", type: "range", def: e.hours_per_day.base, min: 8, max: 24, step: 1, map: false, help: "Assumption 12 / 18 / 24: no Karnataka source gives charger hours (S48). Layered model: sets operational capacity and caps practical occupancy at H/24." },
    { id: "cap.compat", phase: 3, reg: ["B6"], label: "Connector Compatibility (technical override)", type: "select", def: "scenario", map: false,
      options: [["scenario", "Linked to capacity scenario"], ["base", "Base"], ["high", "High"]], help: "Optional technical override. By default it follows Charging Supply Confidence (low and central: base matrix; high: high matrix; S33 Annex I / S34 Table 1). Override only to test compatibility on its own." },
    { id: "tech.carKw", phase: 3, reg: ["D5", "F1"], label: "New Car Charger Technology", type: "select", def: 60, map: true,
      options: [[60, "CCS-II 60 kW"], [120, "CCS-II 120 kW"], [240, "CCS-II 240 kW"]],
      help: "Rated power of the car charger in every new site (plus the light-EV chargers of BESCOM Configuration 1, S52). It sets the EVSE benchmark cost, the connected kW and transformer size (upstream cost), and so how many sites the budget buys; site details, the Portfolio table and exports show it. Rated power is not delivered power: cars draw at most 25–50 kW (S38), so a faster charger does not raise practical capacity or cut the number of chargers needed." },
    { id: "norm.spacing", phase: 3, reg: ["C4"], label: "Highway charging spacing", type: "select", def: c.norms.highway_spacing_km.value, map: true,
      options: [[15, "15 km"], [20, "20 km (MoP 2024)"], [25, "25 km (2022 norm)"]], custom: { min: 5, max: 100, step: 1, unit: "km", why: "a spacing set by another guideline" },
      help: "S33 clause 11(1)(b). A road sample is a gap when no DC car site on the same corridor lies within S/2. Another value can be entered when a different guideline applies; it is recorded as entered, not sourced." },
    { id: "norm.bothSides", phase: 3, reg: ["C4"], label: "Count corridor sites on both sides", type: "toggle", def: false, map: false,
      help: "Literal clause 11(1)(b): one site per side. Off = one site serves both directions (opposite side not visible in the data)." },
    { id: "norm.urbanK", phase: 3, reg: ["C5"], label: "Minimum Nearby Amenities", type: "range", def: c.norms.urban_proxy_amenity_min.value, min: 0, max: 20, step: 1, map: true,
      custom: { min: 0, max: 500, step: 1, unit: "amenities", why: "an amenity threshold beyond the slider" }, showIf: (p) => p["norm.urbanBasis"] === "osm_proxy",
      help: "OSM urban proxy only (shown when Urban Area Definition is OSM proxy): a 1 km cell counts as urban if it has a city or town node, or at least this many mapped amenities near an urban place. A proxy, not a notified urban boundary. Default 5." },
    { id: "norm.urbanBasis", phase: 3, reg: ["C5"], label: "Urban area definition", type: "select", def: c.norms.urban_basis.value, map: true,
      options: [["osm_proxy", "OSM proxy: city/town node or amenity rule (previous)"], ["kgis_ulb", "K-GIS ULB boundaries (319 towns, S68)"],
        ...(M.cells.length && M.cells[0].smod !== undefined ? [["ghsl_smod", "GHSL built-up urban classes 2020 (S69)"]] : [])],
      help: "Which 1 km cells the S33 urban grid applies to. K-GIS ULB limits are the closest held proxy for notified urban areas but include large rural tracts (8,662 km², about 8,700 cells vs 1,493 under the proxy), so the urban requirement rises about 4.5-fold. GHSL classes (Degree of Urbanisation: urban centre, dense, semi-dense and suburban clusters) follow built-up and population density, not jurisdiction. Neither is a gazette notification." },
    { id: "norm.anchorR", phase: 3, reg: ["C5"], label: "Urban anchor radius", type: "select", def: c.norms.urban_anchor_radius_km.value, map: true,
      options: [[2, "2 km"], [3, "3 km"], [5, "5 km"]], help: "Guards the amenity proxy against mapping-intensity bias." },
    { id: "access.threshold", phase: 3, reg: ["C2", "E4"], label: "Access threshold (road-equivalent km)", type: "select", def: c.planner.coverage.settlement_radius_km, map: true,
      options: [[5, "5 km"], [10, "10 km"], [20, "20 km"]], custom: { min: 1, max: 50, step: 1, unit: "km", why: "an access standard set by another policy" },
      help: "A settlement is under-served beyond this distance to a car-capable site. Also the planner's settlement coverage radius. Another value can be entered for a different access standard; it is recorded as entered, not sourced." },
    { id: "access.detour", phase: 3, reg: ["C1"], label: "Road detour factor", type: "range", def: c.access.detour_factor.value, min: 1, max: 2, step: 0.01, map: true,
      marks: c.access.detour_factor.sensitivity.map((f, i) => [f, ["P25", "median", "P75"][i] || ""]),
      help: "Straight-line distance × this factor stands in for road distance. Calibrated on routed OSM distances (S56: P25 1.20, median 1.32 = default, P75 1.51; previous 1.3). Range 1.00 (straight line, the physical minimum) to 2.00." },
    { id: "states.pressureQ", phase: 3, reg: ["D2"], label: "Pressure quantile (region states)", type: "range", def: c.region_states.thresholds.pressure_quantile.value, min: 0.25, max: 0.9, step: 0.05, map: true, help: "High pressure = D/C above this quantile of eligible units." },
    { id: "states.capRatio", phase: 3, reg: ["D2"], label: "Capacity-short ratio D/C", type: "range", def: c.region_states.thresholds.capacity_insufficient_ratio.value, min: 0.5, max: 3, step: 0.1, map: true, help: "Short when D / C (central) exceeds this ratio." },
    { id: "states.risingRatio", phase: 3, reg: ["D2"], label: "Rising-trend ratio", type: "range", def: c.region_states.thresholds.rising_ratio.value, min: 0.8, max: 1.5, step: 0.05, map: true, help: "Rising when next-12-month registrations (x the local share-change factor) / last 12 exceeds this." },
    { id: "states.trendMethod", phase: 3, reg: ["D2"], label: "Local EV Growth Trend", type: "select", def: c.region_states.trend_method.value === "statewide_inherited" ? "statewide" : "local", map: true,
      options: [["local", "Statewide growth x local share change (engine: empirical-Bayes shrunk)"], ["statewide", "Statewide growth only (previous: identical in every unit)"]],
      help: "Unit forecasts are trailing share x the statewide forecast, so without a local term every unit gets the statewide ratio. The local factor is each unit's share momentum shrunk toward 1 by its own noise (empirical Bayes). Its forward skill is near-term: momentum ranks barely persist beyond 6 months." },
    { id: "states.minReg", phase: 3, reg: ["D2"], label: "Minimum registrations (last 12 months)", type: "number", def: c.region_states.thresholds.min_registrations_last_12m.value, min: 0, max: 5000, step: 50, map: true, contextual: true, help: "Units with fewer registrations in the last 12 months are classed 'Unknown (evidence too weak)' instead of a shortage state weak evidence cannot support. Shown only when the data contain units it affects; a missing figure is not a zero. Default 300." },
    // ---- phase 4
    { id: "cost.gst", phase: 4, reg: ["F3"], label: "GST on EVSE", type: "select", def: c.costing.gst_rate_on_evse.value, map: false, options: [[0.05, "5% (current)"], [0.18, "18% (pre-2019 / services)"]], custom: { min: 0, max: 0.28, step: 0.005, unit: "%", scale: 100, why: "a GST rate from a tax notification" },
      help: "GST is paid on the EVSE but is not subsidy-eligible (S34 FAQ Q6c): the subsidy is computed on the cost excluding GST. Another rate can be entered (0–28%); it is recorded as entered." },
    { id: "cost.upstream", phase: 4, reg: ["F2"], label: "Upstream (grid connection) cost per site", type: "number", def: null, min: 0, max: 100, step: 0.5, map: false, external: true,
      placeholder: c.costing.upstream_basis && c.costing.upstream_basis.value === "escom_sr_2025_26" ? "blank: ESCOM SR 2025-26 estimate" : "blank: BEE 2022 placeholder",
      help: c.costing.upstream_basis && c.costing.upstream_basis.value === "escom_sr_2025_26"
        ? "Blank = the ESCOMs Common SR 2025-26 deposit-contribution estimate for the site's transformer size, with a 0.5 km 11 kV line assumed; the same amount for every new site, wherever it is. Enter an ESCOM demand-note estimate (₹ lakh) to replace it."
        : "Blank = 2022 BEE benchmark placeholder by connected-kW band. Enter an ESCOM demand-note estimate (₹ lakh) to replace it." },
    { id: "cost.otherFunding", phase: 4, reg: ["F7"], label: "Other public funding per site (₹ lakh)", type: "number", def: c.costing.other_public_funding_inr_lakh.value, min: 0, max: 50, step: 0.5, map: false, help: "Per planned site, new or upgrade (capped at the site's cost). Adds to public cost and reduces the operator share." },
    { id: "cost.fuelCategory", phase: 4, reg: ["F4"], label: "Category for untagged fuel stations", type: "select", def: "C", map: true,
      options: [["C", "C: other location (default, verify)"], ["B", "B: assume PSU oil-company outlet"]], help: "Fuel stations with no brand or operator tag in OSM cannot be told apart. Their category is a model assumption, never verified: it sets their PM E-DRIVE subsidy and public cost, so it changes which sites the budget buys. Stations whose brand or operator is tagged keep their own evidence. Sites given B this way are labelled as assumed in site details and exports." },
    { id: "grid.basis", phase: 4, reg: ["E3"], label: "Substation layer for grid screening", type: "select", def: c.decision.grid_basis.value, map: true,
      options: [["osm", "1. OSM substations, any voltage (previous)"], ["kptcl_existing", "2. KPTCL existing 66-765 kV (K-GIS, S68)"], ["kptcl_with_proposed", "3. KPTCL existing + proposed (no dates)"]],
      help: "Sets the grid-risk band and the distance filter below. KPTCL layers are utility-published and voltage-classed but hold 66 kV and above only (no ESCOM 33/11 kV); OSM includes lower-voltage substations but is mostly unvoltaged. Distance only: no MVA, loading or headroom is published." },
    { id: "grid.maxSubKm", phase: 4, reg: ["E3"], label: "Maximum distance to a substation (selected layer)", type: "select", def: null, map: true,
      options: [[null, "No limit"], [10, "10 km"], [5, "5 km"], [2, "2 km"]], custom: { min: 0.5, max: 50, step: 0.5, unit: "km", why: "an ESCOM's connection distance rule" },
      help: "Distance band only; substation capacity and feeder loading are unknown. Another distance can be entered from an ESCOM rule; it is recorded as entered, not sourced." },
    { id: "grid.dtScreen", phase: 4, reg: ["E3"], label: "BESCOM transformer screen", type: "select", def: null, map: true,
      options: [[null, "Off"], [250, "BESCOM area: DT rated >= 100 within 250 m"], [500, "BESCOM area: DT rated >= 100 within 500 m"]],
      help: "S68: 119,734 BESCOM distribution transformers. Excludes BESCOM-area candidates without a transformer rated at least 100 (unit not stated; probably kVA, the S52 Configuration 1 size) within the distance. Candidates outside BESCOM, or in BESCOM sections the DT layer does not cover (192 of 539, mostly Bengaluru's core), are not screened (no DT data). Nameplate only: loading and spare capacity are unknown." },
    { id: "land.screen", phase: 4, reg: ["E2"], label: "Public land screen", type: "select", def: c.decision.land_screen && c.decision.land_screen.value !== "off" ? "public" : "off", map: true,
      options: [["off", "Off"], ["public", `Public premise or government land (>= ${c.decision.land_screen ? c.decision.land_screen.govt_land_pct_min : 50}% of the survey parcel)`]],
      help: "S69: keeps only candidates that are public premises (government amenity, bus station, municipal parking, K-GIS transport premise) or stand on a K-GIS survey parcel recorded as mostly government-owned (752,102 parcels; 8.6% unlocatable). Ownership is not legal availability, free access or departmental consent: a pass is a lead for the revenue and department checks." },
    { id: "grid.constrained", phase: 4, reg: ["E3"], label: "ESCOM-reported grid-constrained units", type: "units", def: [], map: true, external: true,
      help: "External input: no new sites are planned in these units until augmentation is confirmed." },
    { id: "cost.upgradeGrid", phase: 4, reg: ["F2"], label: "Grid work needed for an upgrade (share of a new connection)", type: "range", def: 1, min: 0.1, max: 1, step: 0.1, map: false,
      help: "Assumption. An upgrade adds one car DC gun to a listed site. Whether its sanctioned load or transformer can take it is not known for any site, so the default charges the full grid cost of a new connection. Lower it only with an ESCOM or operator confirmation." },
    // ---- phase 5
    { id: "plan.area", phase: 5, reg: ["E6"], label: "Plan only these district units", type: "units", def: [], map: true,
      help: "None ticked = all Karnataka. Only sites in the ticked units are eligible, and only their gaps count. A site near the border can still help people next door; that shows in the results but does not drive the choice. Demand is by registering office (estimate)." },
    { id: "plan.town", phase: 5, reg: ["E6"], label: "Plan only inside one town (urban local body)", type: "town", def: null, map: true,
      help: "S68 K-GIS urban local body outline (not a gazette notification). Only premises inside the town are eligible, and only the settlements, town squares and highway inside it count as need. Car capacity shortfall stays at the district unit around the town: demand is by registering office (estimate), never by town." },
    { id: "plan.corridor", phase: 5, reg: ["C4", "E6"], label: "Plan along one highway", type: "corridor", def: null, map: true,
      help: "Limits the plan to one NH/SH or a section of it between two towns. Only sites within 1 km of that road are eligible, and only its gaps count as highway need. Each direction: a site serves the traffic on its own side of the road (map geometry, S23). Demand stays at district units: no corridor traffic data is held." },
    { id: "plan.siteTarget", phase: 5, reg: ["E5"], label: "Number of sites (stop after)", type: "number", def: null, min: 1, max: 2000, step: 1, map: true, placeholder: "no limit",
      help: "Blank = plan until the budget is used. With a number, the planner stops at that many sites, best value first; the budget still applies. Back-ups and locks count toward it." },
    { id: "plan.goal", phase: 5, reg: ["E5"], label: "Coverage goal (finds the money needed)", type: "goal", def: null, map: true,
      help: "With a goal, the planner adds the sites that bring the most towards it per rupee until it is met, and the cost is the answer: the budget and the priority weights do not apply. If eligible sites cannot reach the goal, the plan says how far they get." },
    { id: "plan.interventions", phase: 5, reg: ["E1", "E6"], label: "What the plan may do", type: "select", def: "new", map: true,
      options: [["new", "Build new sites only (engine default)"], ["mixed", "Upgrade listed sites or build new"], ["upgrade", "Upgrade listed sites only"]],
      help: "Upgrade = one more car DC gun at a listed public site. It can close a highway gap (if the site had no DC), bring a car charger within reach (if it had none) and add capacity. It never fills an empty town square. Listed is not operational: operating status, spare load, space and owner consent are not known for any site." },
    { id: "plan.budget", phase: 5, reg: ["E5"], label: "Public budget available (₹ lakh)", type: "range", def: c.planner.budgets_inr_lakh.value, min: 0, max: 15000, step: 250, map: true,
      inactive: (q) => (q["plan.goal"] ? "a coverage goal is set: the plan reports the money it needs" : q["plan.siteTarget"] ? "a number of sites is set: the plan reports the money it needs" : null),
      help: "Budget-based planning: enter the public money actually available; the planner chooses sites within it. The starting value (₹50 crore) is an illustrative reference, not a sanctioned or available allocation, and plans at that value are labelled as reference plans until a budget is entered. With a number of sites or a coverage goal the budget is not used: the plan reports the estimated public money it needs, which is not approved funding." },
    { id: "plan.budgetEntered", phase: 5, reg: ["E5"], label: "Budget entered by the officer", type: "toggle", def: false, map: false,
      help: "Set when a budget is entered anywhere (Simple view, this panel, the assistant). Off = the reference ₹50 crore. Needed only to confirm a budget equal to the reference value." },
    { id: "plan.objective", phase: 5, reg: ["E6"], label: "Settlement objective (efficiency)", type: "select", def: c.planner.coverage.settlement_objective.value === "access_gain" ? "access" : "binary", map: true,
      options: [["access", "Access gained, km x demand (engine)"], ["binary", "Settlements crossing the access threshold (previous)"]],
      help: "Efficiency mode only. Access gained = demand-weighted road-equivalent km by which each settlement gets closer to a car-capable site, up to the access threshold. On the holdout test it beats the previous objective, but the pre-registered 1.50 target is not met (Advanced validation)." },
    { id: "plan.equity", phase: 5, reg: ["E6"], label: "Equity priority (efficiency objective only)", type: "range", inactive: (q) => (q["plan.mode"] === "equity" ? "the Equity objective weights settlements directly, so this slider has no effect" : null), def: Math.round(100 * c.planner.coverage.equity_priority.value), min: 0, max: 100, step: 5, map: true,
      help: "Used only with the Efficiency objective and the access-gain settlement objective. Share of the settlement weight moved from demand-weighted access gained to reaching under-served settlements: 0% = efficiency planner (engine default), 50% = the Balanced planning priority of the Simple view, 100% = under-served coverage only. Recomputes the portfolio, map and ranking. Holdout ratio is precomputed at 0/25/50/75/100% (1.35 = provisional benchmark, not optimised for)." },
    { id: "plan.mode", phase: 5, reg: ["E6"], label: "Objective", type: "select", def: "efficiency", map: true,
      options: [["efficiency", "Efficiency (registrations-weighted)"], ["equity", "Equity (settlement-weighted, see Phase 2)"]], help: "Efficiency spreads each unit's forecast registrations over its under-served settlements; equity weights them directly. Both use the Phase 2 settlement weighting (population by default, or place type). The Simple view's planning priority sets this and the equity priority together: Efficiency = Efficiency + 0%, Balanced = Efficiency + 50%, Equity = Equity (the slider has no effect there)." },
    { id: "plan.upgradeFrom", phase: 5, reg: ["E1"], label: "Which listed sites may be upgraded", type: "select", def: "car", map: true,
      options: [["car", "Sites that already list a car charger"], ["all", "Any listed public site, including light-EV-only points"]],
      help: "Used only when upgrades are allowed. Most listed sites are light-EV or untyped points; a car fast charger there is closer to a new installation at an existing address, so they are left out by default." },
    { id: "plan.wCorridor", phase: 5, reg: ["E6"], label: "Weight: corridor gaps", type: "range", def: 1, min: 0, max: 3, step: 0.25, map: true, help: "Family weight in the objective." },
    { id: "plan.wUrban", phase: 5, reg: ["E6"], label: "Weight: urban grid gaps", type: "range", def: 1, min: 0, max: 3, step: 0.25, map: true, help: "Family weight in the objective." },
    { id: "plan.wSettlement", phase: 5, reg: ["E6"], label: "Weight: under-served settlements", type: "range", def: 1, min: 0, max: 3, step: 0.25, map: true, help: "Family weight in the objective." },
    { id: "plan.wCapacity", phase: 5, reg: ["E6"], label: "Weight: car capacity shortfall", type: "range", def: 0, min: 0, max: 3, step: 0.25, map: true,
      help: "0 = engine default (coverage only). Above 0 the planner also values each car DC gun by the modelled shortfall it can serve in its district unit at the planning horizon, until that shortfall is met. Demand by registering office (estimate)." },
    { id: "plan.floor", phase: 5, reg: ["E6"], label: "Minimum new sites per district unit", type: "number", def: 0, min: 0, max: 10, step: 1, map: true, help: "Equity constraint per district unit (the engine's 29 planning areas, built from transport offices; close to, not identical with, districts). Each unit first receives its best value-for-money eligible premises up to this count, counting back-ups and locked sites already there; the budget then goes to the best remaining sites. Ineligible or screened-out premises are never forced in. Where a unit cannot reach the minimum (too few eligible premises, budget or site target used up), the plan says so per unit." },
    { id: "plan.catACap", phase: 5, reg: ["E7"], label: "Category A share cap of subsidy", type: "range", def: c.planner.category_a_share_cap.value, min: 0, max: 1, step: 0.05, map: false, help: "S34 FAQ Q1(a): preferably <= 20%." },
    { id: "plan.kinds", phase: 5, reg: ["E1"], label: "Candidate premise types", type: "multi", def: [...taxonomy(c).value], map: true,
      // only types with premises in this bundle are offered (Portion 8: one taxonomy with Python, planner.premise_types)
      options: Object.entries(taxonomy(c).types).filter(([, s]) => M.cands.some((x) => s.kinds.includes(x.kind))).map(([k, s]) => [k, `${s.group === "commercial" ? "Commercial host: " : ""}${s.label}`]),
      help: "Public premises: OSM fuel stations, parking, bus stations and government premises (S23); K-GIS bus terminals, railway and metro stations, depots and truck terminals (S69, modelled Category B). Commercial hosts (S72, OSM): malls, large retail complexes, office and IT parks, large hotels, markets, highway services and dhabas, modelled Category C (S52: malls and market complexes are Category C; the operator leases the land from the owner). Private ownership does not rule a premise out, but no commercial premise is deployable until a host agreement and public access are recorded; hotel and office-park parking count as access not confirmed. Footfall, parking capacity and owners are not held. A K-GIS premise within 100 m of an OSM candidate counts as the same premise; a commercial premise within 100 m of another candidate is flagged as possibly the same." },
    { id: "plan.unconfirmed", phase: 5, reg: ["E1", "E2"], label: "Include premises whose public access is not confirmed", type: "toggle", def: !!c.planner.eligibility && c.planner.eligibility.policy.value !== "confirmed_only", /* bundles saved before the rule carry no statuses: every premise reads as eligible */ map: true,
      help: "Off by default. Unconfirmed = parking with no recorded public access, fire stations, depots, courier shops and private halls. Prisons, defence land, police compounds, restricted campuses and private premises stay out either way." },
    { id: "plan.accessOverrides", phase: 5, reg: ["E2"], label: "Premises with access confirmed by an officer", type: "accessOverrides", def: {}, map: true,
      help: "Open a left-out premise on the map and record how public access and permission were established. Both are required." },
    { id: "plan.locks", phase: 5, reg: ["E1"], label: "Locked and excluded candidates", type: "locks", def: { locked: [], excluded: [] }, map: true, help: "Map actions: lock a candidate into the portfolio or exclude it." },
    { id: "plan.verifyShare", phase: 5, reg: ["F10"], label: "Field-verification budget share", type: "range", def: c.decision.verification_budget_share.value, min: 0, max: 0.2, step: 0.01, map: false, help: "Verify listed car-capable sites in 'verify first' or 'unknown' units first." },
    { id: "plan.verifyCost", phase: 5, reg: ["F10"], label: "Verification cost per site (₹ lakh)", type: "number", def: c.decision.field_verification_cost_inr_lakh_per_site.value, min: 0.01, max: 1, step: 0.01, map: false, help: "Unsourced 0.05-0.25." },
    { id: "plan.unitCaps", phase: 5, reg: [], label: "District budget caps (₹ lakh per district unit)", type: "unitcaps", def: {}, map: true,
      help: "Optional ceiling on new-site public spend in a district unit, set in the District budget table. The planner skips candidates that would take a unit over its cap; back-ups, locks and district floors are placed first and count toward it. Empty = statewide budget only (engine default)." },
    { id: "plan.redundancyShare", phase: 5, reg: ["C8"], label: "Redundancy budget share", type: "range", def: c.decision.redundancy_budget_share.value, min: 0, max: 0.5, step: 0.05, map: true, help: `Back-up sites near single points of failure for towns. The pool is ${M.b.redundancy_candidates.length} candidates (one per critical site serving a town, screened at the baseline supply and costed at the plan's own per-site cost), so once the pool is funded larger shares add no further sites.` },
    { id: "delivery.lead", phase: 5, reg: ["G1", "D4"], label: "Lead time: sanction to operational charger (months)", type: "range", def: c.region_states.lead_time_months[c.region_states.lead_time_months.basis_selected].base, min: 3, max: 48, step: 1, map: true, help: "Decision date = shortage date − lead time (Design doc eq. 4). Default 24 = provisional value inside programme evidence: FAME-II planned 12 months; 71% of sanctioned stations operational after 35 months (S65). Previous unsourced value: 12." },
    { id: "delivery.gridDelay", phase: 5, reg: ["G1", "G5"], label: "ESCOM-reported grid connection delay (months)", type: "number", def: 0, min: 0, max: 24, step: 1, map: true, external: true, help: "External input added to the lead time." },
  ]);
}
export function defaultParams(PARAMS) { const p = {}; for (const d of PARAMS) p[d.id] = structuredClone(d.def); return p; }

/** An access override counts only with both records: how the public gets in, and who gave permission. */
export const validOverride = (o) => !!(o && typeof o.access === "string" && o.access.trim() && typeof o.permission === "string" && o.permission.trim());

// ------------------------------------------------------------------ D10: one highway as a planning scope
// The road samples of a corridor form a graph (links <= 1.5 km). OSM tagging breaks many highways into pieces, so pieces are
// joined by their shortest straight gap; joined km are reported, never counted as road. Distances along it order the towns.
const LINK_KM = 1.5, TOWN_KM = { town: 5, city: 15 }, SIDE_MIN_M = 10; // a city point is its centre, often well off the highway
function corridorGraph(M, ci) {
  M.corrCache = M.corrCache || new Map();
  if (M.corrCache.has(ci)) return M.corrCache.get(ci);
  const ids = []; for (let i = 0; i < M.S.n; i++) if (M.S.corr[i] === ci) ids.push(i);
  const n = ids.length, xy = ids.map((i) => project(M.S.lat[i], M.S.lon[i])), adj = ids.map(() => []), comp = ids.map((_, k) => k);
  const find = (a) => { while (comp[a] !== a) a = comp[a] = comp[comp[a]]; return a; };
  const cells = new Map(), key = (x, y) => `${Math.floor(x / LINK_KM)},${Math.floor(y / LINK_KM)}`;
  xy.forEach(([x, y], k) => { const c = key(x, y); if (!cells.has(c)) cells.set(c, []); cells.get(c).push(k); });
  const join = (a, b, d) => { adj[a].push([b, d]); adj[b].push([a, d]); comp[find(a)] = find(b); };
  xy.forEach(([x, y], a) => { for (let u = -1; u <= 1; u++) for (let v = -1; v <= 1; v++) for (const b of cells.get(key(x + u * LINK_KM, y + v * LINK_KM)) || []) {
    if (b <= a) continue; const d = haversine(M.S.lat[ids[a]], M.S.lon[ids[a]], M.S.lat[ids[b]], M.S.lon[ids[b]]); if (d <= LINK_KM) join(a, b, d); } });
  // joins between pieces: nearest pair per pair of pieces, shortest first (Kruskal)
  const best = new Map();
  if (new Set(xy.map((_, k) => find(k))).size > 1) for (let a = 0; a < n; a++) for (let b = a + 1; b < n; b++) { const ca = find(a), cb = find(b); if (ca === cb) continue;
    const d = Math.hypot(xy[a][0] - xy[b][0], xy[a][1] - xy[b][1]), k = ca < cb ? `${ca},${cb}` : `${cb},${ca}`, h = best.get(k); if (!h || d < h[0]) best.set(k, [d, a, b]); }
  const joins = new Map();
  for (const [, a, b] of [...best.values()].sort((p, q) => p[0] - q[0])) if (find(a) !== find(b)) { const d = haversine(M.S.lat[ids[a]], M.S.lon[ids[a]], M.S.lat[ids[b]], M.S.lon[ids[b]]); join(a, b, d); joins.set(a < b ? `${a},${b}` : `${b},${a}`, d); }
  const dijkstra = (src) => { const dist = new Float64Array(n).fill(Infinity), par = new Int32Array(n).fill(-1), h = new Heap((p, q) => p[0] - q[0] || p[1] - q[1]); dist[src] = 0; h.push([0, src]);
    while (h.size) { const [d, a] = h.pop(); if (d > dist[a]) continue; for (const [b, w] of adj[a]) if (d + w < dist[b] - 1e-12) { dist[b] = d + w; par[b] = a; h.push([d + w, b]); } } return { dist, par }; };
  const far = (r) => r.dist.reduce((m, d, k) => (d > r.dist[m] ? k : m), 0);
  let a = far(dijkstra(0)), b = far(dijkstra(a));
  if (xy[a][0] > xy[b][0]) [a, b] = [b, a]; // west end first
  const fromA = dijkstra(a);
  const grid = new Grid(M.S.lat, M.S.lon, ids, 5), at = new Map(ids.map((i, k) => [i, k]));
  const towns = [];
  for (let i = 0; i < M.P.n; i++) { if (!M.P.name[i] || (M.P.place[i] !== "city" && M.P.place[i] !== "town")) continue;
    const hit = grid.nearest(M.P.lat[i], M.P.lon[i], TOWN_KM[M.P.place[i]]); if (hit) towns.push({ name: M.P.name[i], k: at.get(hit[0]), km: fromA.dist[at.get(hit[0])], offKm: hit[1] }); }
  towns.sort((p, q) => p.km - q.km || (p.name < q.name ? -1 : 1));
  const g = { ids, at, dijkstra, joins, grid, ends: [a, b], towns, lengthKm: fromA.dist[b] };
  M.corrCache.set(ci, g); return g;
}
/** Towns on a highway in road order, for the picker. */
export function corridorTowns(M, name) { const ci = (M.b.corridors || []).indexOf(name); return ci < 0 ? [] : corridorGraph(M, ci).towns.map(({ name: n, km }) => ({ name: n, km })); }

/** Section of one highway: its road samples, the two travel directions, and which of them each site can serve. */
function corridorSection(M, sel, buffer) {
  const ci = M.b.corridors.indexOf(sel.name); if (ci < 0) throw new Error(`unknown highway ${sel.name}`);
  const g = corridorGraph(M, ci), townK = (name, end) => { if (!name) return end; const t = g.towns.find((x) => x.name === name); if (!t) throw new Error(`${name} is not a town on ${sel.name}`); return t.k; };
  let a = townK(sel.from, g.ends[0]), b = townK(sel.to, g.ends[1]), flip = false;
  // one town chosen that itself sits at the default other end (NH275 from Bengaluru): run to the opposite end instead
  if (!sel.from !== !sel.to) { const t = sel.from ? a : b, other = sel.from ? b : a; if (g.dijkstra(t).dist[other] < 15) { flip = true; if (sel.from) b = g.ends[0]; else a = g.ends[1]; } }
  if (a === b) throw new Error("the two ends of the section are the same place");
  const west = (g.towns[0] || {}).name || "west end", east = (g.towns.at(-1) || {}).name || "east end";
  const A = g.dijkstra(a), B = g.dijkstra(b), D = A.dist[b], whole = !sel.from && !sel.to;
  // parallel alignments (old road and bypass) belong to the section; spurs and the rest of the highway do not
  const slack = Math.max(3, 0.1 * D), sec = [], inSec = new Uint8Array(M.S.n), km = new Float64Array(M.S.n);
  g.ids.forEach((i, k) => { if (whole || A.dist[k] + B.dist[k] <= D + slack) { sec.push(i); inSec[i] = 1; km[i] = A.dist[k]; } });
  let joinedKm = 0; for (let k = b; A.par[k] >= 0; k = A.par[k]) joinedKm += g.joins.get(k < A.par[k] ? `${k},${A.par[k]}` : `${A.par[k]},${k}`) || 0;
  // travel direction a -> b at a sample: from the point 3 km back along the road to the point 3 km on, so a -> b and b -> a mirror each other
  const back = (T, k) => { let j = k; while (T.par[j] >= 0 && T.dist[k] - T.dist[j] < 3) j = T.par[j]; return j; };
  const vec = (p, q) => { const [x1, y1] = project(M.S.lat[g.ids[p]], M.S.lon[g.ids[p]]), [x2, y2] = project(M.S.lat[g.ids[q]], M.S.lon[g.ids[q]]); return [x2 - x1, y2 - y1]; };
  const heading = (i) => { const k = g.at.get(i), [x, y] = vec(back(A, k), back(B, k)); return Math.atan2(x, y) / DEG; };
  const secGrid = new Grid(M.S.lat, M.S.lon, sec, 5);
  // 0 = serves a -> b traffic, 1 = b -> a, -1 = side unclear (counted for both, and reported)
  const serves = (t) => { if (!sel.directions || sel.directions === "either") return -1; const s = t.sides && t.sides.get(ci); if (!s || Math.abs(s[0]) < SIDE_MIN_M) return -1;
    const hit = g.grid.nearest(t.lat, t.lon, 5); if (!hit) return -1; const c = Math.cos((s[1] + (s[0] > 0 ? 0 : 180) - heading(hit[0])) * DEG); return Math.abs(c) < 0.5 ? -1 : c > 0 ? 0 : 1; };
  // nearest road line is a motorway (access-controlled): the premise may not be enterable from the highway
  const controlled = (t) => { const s = t.sides && t.sides.get(ci); return !!(s && s[2]); };
  const onSection = (t) => t.corridors.has(ci) && secGrid.any(t.lat, t.lon, buffer, () => true);
  const kmAt = (t) => { const h = secGrid.nearest(t.lat, t.lon, 25); return h ? km[h[0]] : null; };
  return { ci, name: sel.name, fromName: sel.from || null, toName: sel.to || null, startTown: sel.from || (flip ? east : west), endTown: sel.to || (flip ? west : east), D, townsKm: g.towns.filter((t) => inSec[g.ids[t.k]]).map((t) => ({ name: t.name, km: A.dist[t.k] })).sort((p, q) => p.km - q.km), sec, inSec, km, joinedKm, secGrid, serves, controlled, onSection, kmAt, towns: g.towns };
}

// ------------------------------------------------------------------ engine with dependency-aware cache
export function createEngine(bundle) {
  const M = decodeBundle(bundle);
  const PARAMS = buildParams(M);
  const weightsFor = (p) => ({ population: M.P.pop, population_raw: M.P.popRaw }[p["demand.weighting"]] || M.P.wPlace);
  // people counts (KPIs, tooltips) follow the selected population variant; place-type weighting reports census-scaled people
  const peopleFor = (p) => (p["demand.weighting"] === "population_raw" ? M.P.popRaw : M.P.pop);
  const cfgG = M.cfg.decision;
  // planner.grid_risk (band from the selected substation layer) and planner.grid_context / dt_screen (S68)
  const gridRisk = (km) => (km === null ? "unknown" : km <= cfgG.grid_risk_bands_km.low ? "low" : km <= cfgG.grid_risk_bands_km.medium ? "medium" : "high");
  const siteContext = (c) => ({ kptclKm: c.gridKm.kptcl_existing, kptclKv: c.kptclKv, kptclPropKm: c.kptclPropKm, dtM: c.dtM, dtRating: c.dtRating,
    dtScreen: c.escom !== "BESCOM" ? "no DT data (outside BESCOM)" : !c.dtCovered ? "no DT data (section not in the DT layer)" : c.dtRatedM !== null && c.dtRatedM <= cfgG.dt_screen.radius_m ? "pass" : "fail",
    escom: c.escom, escomSection: c.escomSection, ulb: c.ulb, kiadb: c.kiadb,
    land: landScreen(c, M.cfg), govtPct: c.govtPct, ugM: c.ugM, ugFeeder: c.ugFeeder, ipdsM: c.ipdsM, gbM: c.gbM, hubM: c.hubM, hubKind: c.hubKind,
    nres20: c.nres20, nresRatio: c.nres20 !== null && c.nres10 ? rnd(c.nres20 / c.nres10, 3) : null, smod: c.smod, kgis: c.kgis });
  const cache = new Map();
  let trace = [];
  // node(name, paramIds, depNames, fn): recompute only when its parameter values or upstream versions change
  const nodes = {};
  function node(name, paramIds, deps, fn) { nodes[name] = { paramIds, deps, fn }; }
  function get(name, params) {
    const n = nodes[name];
    const depVals = n.deps.map((d) => get(d, params));
    const key = JSON.stringify([n.paramIds.map((k) => params[k]), n.deps.map((d) => cache.get(d).version)]);
    const hit = cache.get(name);
    if (hit && hit.key === key) { if (!trace.some((t) => t.node === name)) trace.push({ node: name, recomputed: false, ms: 0 }); return hit.value; }
    const t0 = (globalThis.performance || Date).now();
    const value = n.fn(params, ...depVals);
    const ms = (globalThis.performance || Date).now() - t0;
    const off = hit && hit.value === null && value === null; // an optional stage that stays off changes nothing downstream
    cache.set(name, { key, value, version: off ? hit.version : (hit ? hit.version : 0) + 1 });
    trace.push({ node: name, recomputed: !off, ms: Math.round(ms * 10) / 10 });
    return value;
  }
  const cfg = M.cfg, E = cfg.energy;
  // planning area: no unit ticked = all Karnataka (including the few points outside every unit)
  // Planning area: district units, and optionally one town inside them. inArea(u) tests a unit; .seg/.cell/.place/.at test points.
  // No unit ticked and no town = all Karnataka (including the few points outside every unit).
  const townFlags = new Map(); // town name -> point flags, computed once per town
  const areaTest = (p) => {
    const keys = p["plan.area"], town = p["plan.town"];
    const s = keys.length ? new Set(keys.map((k) => { if (!M.unitIndex.has(k)) throw new Error(`unknown district unit ${k}`); return M.unitIndex.get(k); })) : null;
    const unit = s ? (u) => s.has(u) : () => true;
    if (!town) return Object.assign(unit, { seg: (i) => unit(M.S.unit[i]), cell: (ci) => unit(M.cells[ci].unit), place: (i) => unit(M.P.unit[i]), at: (o) => unit(o.unit) });
    const t = M.towns && M.towns.get(town); if (!t) throw new Error(`unknown town ${town}`);
    if (!townFlags.has(town)) { const km = cfg.norms.urban_cell_km.value, f = { seg: Uint8Array.from({ length: M.S.n }, (_, i) => inTown(t, M.S.lat[i], M.S.lon[i])),
      cell: Uint8Array.from(M.cells, (c) => inTown(t, ...cellCentre(c, km))), place: Uint8Array.from({ length: M.P.n }, (_, i) => inTown(t, M.P.lat[i], M.P.lon[i])) };
      f.units = new Set([...M.items.filter((c) => inTown(t, c.lat, c.lon)).map((c) => c.unit), ...M.P.unit.filter((u, i) => f.place[i])].filter((u) => u >= 0)); townFlags.set(town, f); }
    const f = townFlags.get(town), tu = (u) => f.units.has(u) && unit(u);
    return Object.assign(tu, { seg: (i) => !!f.seg[i] && unit(M.S.unit[i]), cell: (ci) => !!f.cell[ci] && unit(M.cells[ci].unit), place: (i) => !!f.place[i] && unit(M.P.unit[i]), at: (o) => inTown(t, o.lat, o.lon) && unit(o.unit) });
  };

  // ---- supply (stage 1 filter + map edits)
  // B = listed by BEE (sources bit 1); C = listed by a crowd map (OCM 2, OSM 4); a site in both is one site
  const included = (s, inc) => (s.access === "restricted" ? inc.has("private") || ((s.sources & 1 && inc.has("bee")) || (s.sources & 6 && inc.has("crowd"))) : (s.sources & 1 && inc.has("bee")) || (s.sources & 6 && inc.has("crowd")));
  // commissioned site = planner.site_configuration (S52 BESCOM Configuration 1): guns and kW read from the config  [supply.apply_edits]
  const SITE_CFG = (() => { const ev = cfg.planner.site_configuration.evse, kw = (t) => +(t.type.match(/(\d+(?:\.\d+)?)\s*kW/) || [0, 0])[1];
    const car = ev.find((t) => /^CCS/.test(t.type)), lev = ev.filter((t) => /^LEV/.test(t.type));
    return { dc: car ? car.count : 1, dcKw: car ? car.count * kw(car) : E.charger_kw.dc_car.base, lev: lev.reduce((n, t) => n + t.count, 0), levKw: lev.reduce((n, t) => n + t.count * kw(t), 0) }; })();
  const NO_EDITS = { removed: [], upgraded: [], added: [] };
  // typed infrastructure from the edit modes (infra-edits.js INFRA_TYPES): "site" = the planner's site configuration, else one gun of that class at its class kW
  const typed = (type) => {
    const ch = Object.fromEntries(CHARGER_CLASSES.map((k) => [k, 0])), rkw = Object.fromEntries(CHARGER_CLASSES.map((k) => [k, null]));
    if (type === "site") { ch.lev = SITE_CFG.lev; ch.dc_car = SITE_CFG.dc; rkw.lev = SITE_CFG.levKw; rkw.dc_car = SITE_CFG.dcKw; }
    else if (["lev", "ac_car", "dc_car"].includes(type)) { ch[type] = 1; rkw[type] = E.charger_kw[type].base; }
    else throw new Error(`unknown infrastructure type ${type}`);
    return { ch, rkw, present: new Set(CHARGER_CLASSES.filter((k) => ch[k])), car: ch.dc_car + ch.ac_car > 0, dc: ch.dc_car > 0 };
  };
  node("supply", ["supply.include", "supply.editsOn", "supply.edits"], [], (p) => {
    const inc = new Set(p["supply.include"]);
    const ed = p["supply.editsOn"] ? p["supply.edits"] : NO_EDITS, removed = new Set(ed.removed), upgraded = new Set(ed.upgraded), mods = new Map((ed.modified || []).map((m) => [m.id, m.type]));
    const list = [];
    for (const s of M.sites) {
      if (removed.has(s.id) || !included(s, inc)) continue;
      let t = s;
      if (inc.has("private") && s.access === "restricted") t = { ...t, access: "private_included" }; // counted as supply, not assumed public
      if (mods.has(s.id) && mods.get(s.id) !== "dc_plus") t = { ...t, ...typed(mods.get(s.id)), user: "modified" };
      else if (upgraded.has(s.id) || mods.get(s.id) === "dc_plus") t = { ...t, ch: { ...t.ch, dc_car: (t.ch.dc_car || 0) + 1 }, present: new Set([...t.present, "dc_car"]), dc: true, car: true, user: "upgraded",
        rkw: { ...t.rkw, dc_car: t.rkw && t.rkw.dc_car !== null && t.rkw.dc_car !== undefined ? t.rkw.dc_car + E.charger_kw.dc_car.base : null } }; // +1 charger at the class kW
      list.push(t);
    }
    for (const id of ed.added) { // a commissioned candidate: the planner's site configuration, scenario-only (user-added, not listed)
      const c = M.cands[M.candIndex.get(id)]; if (!c) continue;
      list.push({ idx: -1, id: `USER-${c.id}`, lat: c.lat, lon: c.lon, grade: "A", access: "public_listed", sources: 0, unit: c.unit, conf: 1, lw: 1, car: true, dc: true,
        ch: { lev: SITE_CFG.lev, ac_car: 0, dc_car: SITE_CFG.dc, car_untyped: 0, legacy_dc: 0, unknown: 0 }, present: new Set(["lev", "dc_car"]),
        rkw: { lev: SITE_CFG.levKw, ac_car: null, dc_car: SITE_CFG.dcKw, car_untyped: null, legacy_dc: null, unknown: null }, corridors: c.corridors, sides: c.sides, hd: false, census: c.census, user: "added", candId: c.id });
    }
    for (const pt of ed.points || []) { // a site placed on the map or entered by coordinates; outside Karnataka's units it is not counted
      const loc = locatePoint(M, pt.lat, pt.lon); if (loc.unit < 0) continue;
      list.push({ idx: -1, id: `USER-${pt.id}`, lat: pt.lat, lon: pt.lon, grade: "A", access: "public_listed", sources: 0, unit: loc.unit, conf: 1, lw: 1, ...typed(pt.type),
        corridors: loc.corridors, sides: null, hd: false, census: loc.census, user: "added", pointId: pt.id });
    }
    const pub = list.filter((s) => s.access !== "restricted");
    const mk = (arr) => new Grid(arr.map((s) => s.lat), arr.map((s) => s.lon), arr.map((_, i) => i), 10);
    const car = pub.filter((s) => s.car), dc = pub.filter((s) => s.dc);
    const grades = { A: 0, B: 0, C: 0 }; list.forEach((s) => { grades[s.grade] = (grades[s.grade] || 0) + 1; });
    const chargers = {}; pub.forEach((s) => CHARGER_CLASSES.forEach((k) => { if (s.ch[k]) chargers[k] = (chargers[k] || 0) + s.ch[k]; }));
    return { all: list, pub, car, dc, carGrid: mk(car), dcGrid: mk(dc), pubGrid: mk(pub), grades, chargers,
      edits: { removed: ed.removed.length, upgraded: ed.upgraded.length, added: ed.added.length + (ed.points || []).length, modified: (ed.modified || []).length } };
  });

  // ---- G1 corridor gaps  [gaps.corridor_gaps + gap_segments]
  node("corridorGap", ["norm.spacing"], ["supply"], (p, sup) => {
    const half = p["norm.spacing"] / 2, S = M.S, gap = new Uint8Array(S.n);
    let gapKm = 0, totKm = 0;
    const unitKm = new Float64Array(M.units.length), unitTot = new Float64Array(M.units.length);
    for (let i = 0; i < S.n; i++) {
      const corr = S.corr[i];
      const hit = sup.dcGrid.any(S.lat[i], S.lon[i], half, (j) => sup.dc[j].corridors.has(corr));
      totKm += S.len[i];
      if (S.unit[i] >= 0) unitTot[S.unit[i]] += S.len[i];
      if (!hit) { gap[i] = 1; gapKm += S.len[i]; if (S.unit[i] >= 0) unitKm[S.unit[i]] += S.len[i]; }
    }
    // union contiguous gap samples of the same corridor within 1.5 x sample step
    const ids = []; for (let i = 0; i < S.n; i++) if (gap[i]) ids.push(i);
    const parent = new Map(ids.map((i) => [i, i]));
    const find = (a) => { while (parent.get(a) !== a) { parent.set(a, parent.get(parent.get(a))); a = parent.get(a); } return a; };
    const g = new Grid(S.lat, S.lon, ids, 5), link = 1.5 * cfg.norms.road_sample_km.value;
    for (const i of ids) for (const [j] of g.within(S.lat[i], S.lon[i], link)) {
      if (S.corr[j] !== S.corr[i]) continue;
      const ri = find(i), rj = find(j); if (ri !== rj) parent.set(Math.max(ri, rj), Math.min(ri, rj));
    }
    const segLen = new Map(); for (const i of ids) { const r = find(i); segLen.set(r, (segLen.get(r) || 0) + S.len[i]); }
    let oneSide = 0; for (const L of segLen.values()) if (L > 0) oneSide += Math.ceil(L / p["norm.spacing"]);
    const byCorridor = (M.b.corridors || []).map(() => ({ totKm: 0, gapKm: 0, sitesOneSide: 0, segments: 0 }));
    for (let i = 0; i < S.n; i++) { const c = byCorridor[S.corr[i]]; if (!c) continue; c.totKm += S.len[i]; if (gap[i]) c.gapKm += S.len[i]; }
    for (const [r, L] of segLen) { const c = byCorridor[S.corr[r]]; if (c && L > 0) { c.sitesOneSide += Math.ceil(L / p["norm.spacing"]); c.segments++; } }
    return { gap, gapKm, totKm, compliant: 1 - gapKm / totKm, segments: segLen.size, sitesOneSide: oneSide, unitKm, unitTot, byCorridor };
  });

  // ---- D10 corridor scope: the chosen section, its gaps per direction and who can serve them; null = statewide planning
  let secMemo = { key: null, sec: null };
  node("scope", ["plan.corridor", "norm.spacing"], ["supply"], (p, sup) => {
    const sel = p["plan.corridor"]; if (!sel) return null;
    const key = JSON.stringify(sel); if (secMemo.key !== key) secMemo = { key, sec: corridorSection(M, sel, cfg.norms.corridor_buffer_km.value) };
    const C = secMemo.sec, S = p["norm.spacing"], half = S / 2, n = M.S.n, dirs = sel.directions === "either" ? [0] : [0, 1];
    const serve = new Map(); const dcServe = (j) => { if (!serve.has(j)) serve.set(j, C.serves(sup.dc[j])); return serve.get(j); };
    // gap units: sample + n x direction. A site of unclear side counts for both directions, so gaps are never overstated by it
    const gap = new Map(), len = [0, 0], gapKm = [0, 0], norm = [0, 0], segs = [];
    for (const d of dirs) {
      const ids = [];
      for (const i of C.sec) { len[d] += M.S.len[i];
        if (!sup.dcGrid.any(M.S.lat[i], M.S.lon[i], half, (j) => sup.dc[j].corridors.has(C.ci) && (dirs.length === 1 || dcServe(j) === -1 || dcServe(j) === d))) { gap.set(i + n * d, M.S.len[i]); gapKm[d] += M.S.len[i]; ids.push(i); } }
      const g = new Grid(M.S.lat, M.S.lon, ids, 5), seen = new Set();
      for (const i0 of ids) { if (seen.has(i0)) continue; const st = [i0]; seen.add(i0); let L = 0, lo = Infinity, hi = -Infinity;
        while (st.length) { const i = st.pop(); L += M.S.len[i]; lo = Math.min(lo, C.km[i]); hi = Math.max(hi, C.km[i]); for (const [j] of g.within(M.S.lat[i], M.S.lon[i], 1.5 * cfg.norms.road_sample_km.value)) if (!seen.has(j)) { seen.add(j); st.push(j); } }
        if (L > 0) { norm[d] += Math.ceil(L / S); segs.push({ dir: d, fromKm: lo, toKm: hi, km: L }); } }
    }
    const listed = sup.pub.filter((s) => C.onSection(s)).map((s) => ({ id: s.id, dc: s.dc, car: s.car, grade: s.grade, unit: s.unit, km: C.kmAt(s), dir: dirs.length === 1 ? -1 : C.serves(s) }));
    return { ...C, dirs, n, gap, len, gapKm, norm, segs: segs.sort((a, b) => a.fromKm - b.fromKm || a.dir - b.dir), listed, spacing: S };
  });

  // ---- G2 urban 1 km grid  [gaps.urban_gap]
  node("urbanGap", ["norm.urbanK", "norm.anchorR", "norm.urbanBasis"], ["supply"], (p, sup) => {
    const ulbBasis = p["norm.urbanBasis"] === "kgis_ulb", smodBasis = p["norm.urbanBasis"] === "ghsl_smod";
    if (ulbBasis && M.cells.length && M.cells[0].ulb === null) throw new Error("urban basis kgis_ulb needs the S68 ULB layer in the bundle");
    if (smodBasis && M.cells.length && M.cells[0].smod === undefined) throw new Error("urban basis ghsl_smod needs the S69 GHSL urban cells in the bundle");
    const km = cfg.norms.urban_cell_km.value, occ = new Set(sup.pub.map((s) => gridCell(s.lat, s.lon, km).join(",")));
    const urban = [], gaps = [], unitGap = new Int32Array(M.units.length), unitUrban = new Int32Array(M.units.length);
    for (const c of M.cells) {
      const isU = ulbBasis ? c.ulb === 1 : smodBasis ? c.smod !== null : c.town || (c.amen >= p["norm.urbanK"] && c.anchor !== null && c.anchor <= p["norm.anchorR"]);
      if (!isU) continue;
      urban.push(c.idx); if (c.unit >= 0) unitUrban[c.unit]++;
      if (!occ.has(c.key)) { gaps.push(c.idx); if (c.unit >= 0) unitGap[c.unit]++; }
    }
    return { urban, gaps, gapSet: new Set(gaps), unitGap, unitUrban };
  });

  // ---- G3 access: nearest car-capable site per settlement  [gaps.nearest_distances]
  node("carDist", [], ["supply"], (p, sup) => {
    const d = new Float64Array(M.P.n);
    for (let i = 0; i < M.P.n; i++) { const h = sup.carGrid.nearest(M.P.lat[i], M.P.lon[i], 400); d[i] = h ? h[1] : Infinity; }
    return d;
  });
  node("access", ["access.threshold", "access.detour", "demand.weighting"], ["carDist"], (p, dist) => {
    const tau = p["access.threshold"], f = p["access.detour"], under = new Uint8Array(M.P.n), W = weightsFor(p), PEOPLE = peopleFor(p);
    const nu = M.units.length, uBeyond = new Float64Array(nu), uTot = new Float64Array(nu), uPopB = new Float64Array(nu);
    let n = 0, wB = 0, wT = 0, popB = 0, popT = 0;
    for (let i = 0; i < M.P.n; i++) {
      const u = M.P.unit[i], w = W[i];
      wT += w; popT += PEOPLE[i]; if (u >= 0) uTot[u] += w;
      if (dist[i] * f > tau) { under[i] = 1; n++; wB += w; popB += PEOPLE[i]; if (u >= 0) { uBeyond[u] += w; uPopB[u] += PEOPLE[i]; } }
    }
    return { under, n, share: n / M.P.n, weightedShare: wT ? wB / wT : 0, weighting: p["demand.weighting"],
      popBeyond: M.P.hasPop ? popB : null, popShare: M.P.hasPop && popT ? popB / popT : null,
      unitShare: Array.from(uTot, (t, u) => (t ? uBeyond[u] / t : null)), unitPopBeyond: M.P.hasPop ? Array.from(uPopB) : null,
      unitPop: M.P.hasPop ? Array.from(p["demand.weighting"] === "population_raw" ? M.unitPopRaw : M.unitPop) : null };
  });

  // ---- fleet: forecast paths, adoption, quantile, interval, retirement, agency additions
  node("fleet", ["demand.adoption", "demand.quantile", "demand.interval", "demand.horizon", "demand.retirement", "demand.fleetAdditions", "demand.fleetBasis"], [], (p) => {
    // path columns [dynamic_bundle.series_paths]: 1-3 monthly band, 4-6 cumulative-flow band; 7-12 the previous method; 13-18 experimental pooled_level
    const q = p["demand.quantile"], qi = { p10: 0, p50: 1, p90: 2 }[q], prevM = p["demand.interval"] === "empirical", expM = p["demand.interval"] === "pooled_level";
    const band0 = prevM ? 7 : expM ? 13 : 1, cumCol = band0 + 3 + qi;
    const m = p["demand.adoption"], r = p["demand.retirement"], hz = p["demand.horizon"];
    const stock = p["demand.fleetBasis"] === "registered_stock"; // add observed pre-2022 registrations [requirements.pre2022_stock]
    const pre = M.segInfo.map((si) => (stock ? si.registered_before_2022 : 0));
    const preM = M.segInfo.map((si) => (stock ? si.pre2022_monthly : []));
    const months = M.pathMonths, obsMonths = M.b.forecast.months_observed, nOb = obsMonths.length;
    const segCum = M.segInfo.map((si) => si.rows.map((row) => row[cumCol] * m)); // forecast registrations after the last observed month
    const segPath = segCum.map((c) => c.map((v, t) => v - (t ? c[t - 1] : 0)));
    // survival ratio per segment per path month (statewide cohorts; applied to units as a shortcut)
    const surv = M.segInfo.map((si, k) => {
      if (!r) return null;
      const regs = [...preM[k], ...si.observed_monthly, ...segPath[k]], out = new Float64Array(months.length);
      for (let t = 0; t < months.length; t++) {
        const T = preM[k].length + nOb + t; let alive = 0, all = 0;
        for (let j = 0; j <= T; j++) { all += regs[j]; alive += regs[j] * (1 - r) ** ((T - j) / 12); }
        out[t] = all ? alive / all : 1;
      }
      return out;
    });
    const survNow = M.segInfo.map((si, k) => {
      if (!r) return 1;
      const regs = [...preM[k], ...si.observed_monthly], last = regs.length - 1; let alive = 0, all = 0;
      regs.forEach((v, j) => { all += v; alive += v * (1 - r) ** ((last - j) / 12); });
      return all ? alive / all : 1;
    });
    const adds = p["demand.fleetAdditions"].filter((a) => a.vehicles > 0);
    const addAt = (month, unit) => { const o = new Float64Array(M.segs.length); for (const a of adds) if (a.month <= month && (unit === undefined || M.unitIndex.get(a.unit) === unit)) o[M.segs.indexOf(a.segment)] += a.vehicles; return o; };
    const hIdx = months.indexOf(hz);
    const stateAt = (t) => M.segInfo.map((si, k) => { // statewide cumulative at path index t (rounded as forecast.forecast_series)
      const base = rnd(si.observed_cumulative + segCum[k][t], 0) + pre[k]; return base * (surv[k] ? surv[k][t] : 1);
    });
    const horizonFleet = stateAt(hIdx).map((v, k) => v + addAt(hz)[k]);
    const nowFleet = M.segInfo.map((si, k) => (si.observed_cumulative + pre[k]) * survNow[k] + addAt(M.observedEnd)[k]);
    const upre = (u, k) => (stock ? u.pre2022_by_segment[k] : 0);
    // unit fleet: observed cumulative + trailing share x running path (requirements.run shortage loop)
    const unitNow = M.units.map((u, ui) => { const a = addAt(M.observedEnd, ui); return u.cumulative_by_segment.map((v, k) => (v + upre(u, k)) * survNow[k] + a[k]); });
    const running = M.segs.map(() => 0), unitPath = []; // unitPath[t][u][k]
    for (let t = 0; t < months.length; t++) {
      M.segs.forEach((_, k) => { running[k] = segCum[k][t]; });
      unitPath.push(M.units.map((u, ui) => { const a = addAt(months[t], ui);
        return u.cumulative_by_segment.map((v, k) => (v + upre(u, k) + u.share_by_segment[k] * running[k]) * (surv[k] ? surv[k][t] : 1) + a[k]); }));
    }
    const unitNext12 = M.units.map((u) => (prevM ? u.next_12_months_prev : expM ? u.next_12_months_exp : u.next_12_months)[qi] * m);
    // statewide monthly totals for the chart
    const state = M.b.forecast.statewide_paths.rows.map((row) => ({ month: row[0], value: row[band0 + qi] * m, p10: row[band0] * m, p50: row[band0 + 1] * m, p90: row[band0 + 2] * m }));
    // statewide cumulative at path index t for any quantile (Impact trajectory band, E1/E4); survival uses the chosen path's ratio
    const cumQ = [0, 1, 2].map((q) => M.segInfo.map((si) => si.rows.map((row) => row[band0 + 3 + q] * m)));
    const stateAtQ = (q, t) => M.segInfo.map((si, k) => (rnd(si.observed_cumulative + cumQ[q][k][t], 0) + pre[k]) * (surv[k] ? surv[k][t] : 1));
    return { horizon: hz, hIdx, horizonFleet, nowFleet, unitNow, unitPath, unitNext12, months, state, basis: p["demand.fleetBasis"], preTotal: pre.reduce((a, b) => a + b, 0), stateAtQ, addAt, pre, qi,
      status: monthDiff(M.observedEnd, hz) <= cfg.forecast.horizons ? "modelled" : "scenario_unvalidated",
      addsTotal: adds.reduce((s, a) => s + a.vehicles, 0) };
  });

  // ---- energy factor set  [requirements.segment_demand_kwh, with_home_blocked]
  node("factors", ["demand.km", "demand.kwh", "demand.public", "demand.publicBySeg", "demand.homeBlocked", "demand.segments", "demand.paramSet"], [], (p) => {
    const prev = p["demand.paramSet"] === "assumption", src = prev ? E.previous_assumptions : E; // [common.apply_parameter_set]
    const hb = cfg.scenario_variables.find((v) => v.id === "home_charging_blocked"), pNo = prev ? src.p_without_home.value : hb.p_without_home.value;
    const f = {}; const inc = new Set(p["demand.segments"]);
    M.segs.forEach((s, k) => {
      if (!M.segInfo[k].public_planning || !inc.has(s)) return;
      let ps = src.public_share[s][p["demand.publicBySeg"][s] || p["demand.public"]]; // a category's own level, else the common one
      if (hb.applies_to.includes(s) && p["demand.homeBlocked"]) ps = Math.max(0, Math.min(1, ps + p["demand.homeBlocked"] * (pNo - ps)));
      f[s] = { km: src.km_per_day[s][p["demand.km"]], kwh: src.kwh_per_km[s][p["demand.kwh"]], pub: ps, family: M.segInfo[k].family };
    });
    return f;
  });
  const segDemand = (fleetArr, F) => { const d = {}; M.segs.forEach((s, k) => { if (F[s]) d[s] = fleetArr[k] * F[s].km * F[s].kwh * F[s].pub; }); return d; };
  const famSum = (obj, fam) => { let t = 0; for (const [s, v] of Object.entries(obj)) if (familyOf(s) === fam) t += v; return t; };
  const familyOf = (s) => { const k = M.segs.indexOf(s); return k >= 0 ? M.segInfo[k].family : null; };

  // capacity parameter set for a capacity scenario  [requirements.allocate_capacity]
  function capSet(p, capScen) {
    const sc = E.capacity_scenarios[capScen];
    const availLevel = AVAIL_LEVEL[capScen]; // the working share follows Charging Supply Confidence (Portion 6: no standalone availability control)
    const ev = p["supply.paramSet"] === "evidence", avail = ev ? E.availability : E.previous_supply_assumptions.availability; // [common.apply_parameter_set]
    const a = avail[availLevel]; // one source of truth: the supply evidence set (phase 1) and the availability level (phase 3)
    const CM = E.capacity_model, layered = p["cap.model"] === "layered";
    return { capScen, rated: ev, compat: E.compatibility[p["cap.compat"] === "scenario" ? sc.compatibility : p["cap.compat"]], a, h: p["cap.hours"], u: p["cap.utilisation"],
      kw: Object.fromEntries(Object.entries(E.charger_kw).filter(([, v]) => typeof v === "object").map(([k, v]) => [k, v[p["supply.kwLevel"]]])),
      minConf: layered ? CM.listing_weight.low_min_weight : sc.min_confidence, layered,
      pWait: p["cap.service"], power: p["cap.power"], peak: CM.peak_factor, vp: CM.vehicle_power_kw,
      uObs: CM.observed_utilisation_24h.base, uVia: p["cap.viability"] };
  }
  // practical kWh/day of one new gun (c = 1, weight 1)  [requirements.new_charger_practical]
  const newGun = (fam, kw, key, dem, cs) => cs.a * 24 * deliveredKw(cs.vp[key] || {}, cs.power, kw, Object.keys(E.compatibility.base[key]), dem) * practicalOcc(1, fam, cs);
  function allocate(sites, segDem, cs) {
    const alloc = {}, meas = { nameplate: {}, operational: {}, practical: {} }; let unalloc = 0, total = 0, weighted = 0;
    for (const s of sites) {
      const conf = cs.layered ? s.lw : s.conf;
      const w = s.access === "restricted" ? 0 : cs.capScen === "low" ? (conf >= cs.minConf ? 1 : 0) : cs.capScen === "central" ? conf : 1;
      if (w <= 0) continue;
      for (const cls of CHARGER_CLASSES) {
        if (!s.present.has(cls)) continue;
        let n = s.ch[cls];
        if (n === null) n = cs.capScen === "high" && cls === "car_untyped" ? 1 : 0;
        const kwKey = CLASS_KW[cls]; if (!n || kwKey === null) continue;
        const pkw = cs.rated && s.rkw && s.rkw[cls] !== null && s.rkw[cls] !== undefined ? s.rkw[cls] : n * cs.kw[kwKey]; // [requirements.allocate_capacity]
        const comp = cs.compat[cls] || {}, segs = Object.keys(comp);
        let energy, m = null;
        if (cs.layered) {
          const pDel = deliveredKw(cs.vp[kwKey] || {}, cs.power, pkw / n, segs, segDem);
          m = { nameplate: w * pkw * 24, operational: w * cs.a * cs.h * n * pDel, practical: w * cs.a * 24 * n * pDel * practicalOcc(n, CLASS_FAMILY[kwKey], cs) };
          energy = m.practical;
        } else energy = pkw * cs.h * cs.u * cs.a * w;
        total += energy; weighted += n * w;
        if (!segs.length) { unalloc += energy; continue; }
        let dsum = 0; for (const sg of segs) dsum += segDem[sg] || 0;
        for (const sg of segs) {
          const share = dsum > 0 ? (segDem[sg] || 0) / dsum : 1 / segs.length;
          alloc[sg] = (alloc[sg] || 0) + energy * comp[sg] * share;
          if (m) for (const k of ["nameplate", "operational", "practical"]) meas[k][sg] = (meas[k][sg] || 0) + m[k] * comp[sg] * share;
        }
      }
    }
    return { bySeg: alloc, meas: cs.layered ? meas : null, unalloc, total, weighted };
  }
  // layered measures of one family from an allocation, with demand-implied utilisation and band
  const measuresOf = (al, d, fam, cs, kwNew) => {
    if (!al.meas) return null;
    const m = { nameplate: famSum(al.meas.nameplate, fam), operational: famSum(al.meas.operational, fam), practical: famSum(al.meas.practical, fam) };
    return { ...m, throughput: m.nameplate * cs.uObs, uNameplate: m.nameplate ? d / m.nameplate : null, occOperational: m.operational ? d / m.operational : null,
      band: capBand(d, m, cs.uVia), nViable: kwNew ? Math.max(0, Math.floor((d / cs.uVia - m.nameplate) / (24 * kwNew))) : null };
  };
  const capParams = ["cap.model", "cap.service", "cap.power", "cap.viability", "cap.utilisation", "cap.hours", "cap.compat", "supply.kwLevel", "supply.paramSet"];

  // ---- statewide requirement  [requirements.requirement_alloc + norm requirement]
  node("statewide", ["cap.scenario", "cap.aggregation", "tech.carKw", "norm.bothSides", ...capParams], ["supply", "fleet", "factors", "corridorGap", "urbanGap"], (p, sup, fl, F, g1, g2) => {
    const cs = capSet(p, p["cap.scenario"]);
    // sum of unit shortfalls at the horizon  [requirements.requirement_unit_sum]
    const bySite = M.units.map(() => []); for (const s of sup.all) if (s.unit >= 0) bySite[s.unit].push(s);
    const unitSum = { car: 0, lev: 0, unitsShortCar: 0 };
    M.units.forEach((u, ui) => {
      const dem = segDemand(fl.unitPath[fl.hIdx][ui], F), al = allocate(bySite[ui], dem, cs);
      for (const [fam, kw] of [["car", p["tech.carKw"]], ["lev", 12]]) {
        const resid = famSum(dem, fam) - famSum(al.bySeg, fam);
        const cNew = cs.layered ? newGun(fam, kw, fam === "car" ? "dc_car" : "lev", dem, cs) : kw * cs.h * cs.u * cs.a;
        const add = cNew > 0 ? Math.ceil(Math.max(0, resid) / cNew) : 0;
        unitSum[fam] += add; if (fam === "car" && add > 0) unitSum.unitsShortCar++;
      }
    });
    const res = {};
    for (const [label, fleetArr] of [["now", fl.nowFleet], ["horizon", fl.horizonFleet]]) {
      const dem = segDemand(fleetArr, F), al = allocate(sup.all, dem, cs), r = {};
      for (const [fam, kw] of [["car", p["tech.carKw"]], ["lev", 12]]) {
        const d = famSum(dem, fam), cap = famSum(al.bySeg, fam), residual = d - cap;
        const cNew = cs.layered ? newGun(fam, kw, fam === "car" ? "dc_car" : "lev", dem, cs) : kw * cs.h * cs.u * cs.a;
        r[fam] = { demand: d, capacity: cap, residual, cNew, additional: cNew > 0 ? Math.ceil(Math.max(0, residual) / cNew) : null, ratio: cap ? d / cap : null,
          measures: measuresOf(al, d, fam, cs, kw) };
      }
      r.bySegment = dem; res[label] = r;
    }
    const norm = (g1.sitesOneSide * (p["norm.bothSides"] ? 2 : 1)) + g2.gaps.length;
    const eCar = p["cap.aggregation"] === "unit" ? unitSum.car : (res.horizon.car.additional || 0);
    return { ...res, norm, unitSum, energyCar: eCar, corridorSites: g1.sitesOneSide * (p["norm.bothSides"] ? 2 : 1), urbanSites: g2.gaps.length,
      requirement: Math.max(norm, eCar), binding: norm >= eCar ? "norm" : "energy", capacityScenario: p["cap.scenario"], capacityModel: p["cap.model"],
      heavyDuty: M.b.heavy_duty };
  });

  // ---- district units: capacity scenarios, gaps, region states, shortage and decision dates
  node("units", ["states.pressureQ", "states.capRatio", "states.risingRatio", "states.trendMethod", "states.inventoryCheck", "states.minReg", "demand.assessAt", "tech.carKw", "cap.scenario", ...capParams],
    ["supply", "fleet", "factors"], (p, sup, fl, F) => {
    const bySite = M.units.map(() => []); for (const s of sup.all) if (s.unit >= 0) bySite[s.unit].push(s);
    const css = Object.fromEntries(CAP_SCENARIOS.map((c) => [c, capSet(p, c)]));
    const sel = capSet(p, p["cap.scenario"]);
    const rows = M.units.map((u, ui) => {
      const fleet = p["demand.assessAt"] === "horizon" ? fl.unitPath[fl.hIdx][ui] : fl.unitNow[ui];
      const demSeg = segDemand(fleet, F), dem = { car: famSum(demSeg, "car"), lev: famSum(demSeg, "lev") };
      const caps = {};
      let measures = null;
      for (const c of CAP_SCENARIOS) {
        const al = allocate(bySite[ui], demSeg, css[c]); caps[c] = { car: famSum(al.bySeg, "car"), lev: famSum(al.bySeg, "lev") };
        if (c === p["cap.scenario"] && al.meas) measures = { car: measuresOf(al, dem.car, "car", css[c], null), lev: measuresOf(al, dem.lev, "lev", css[c], null) };
      }
      const pubU = bySite[ui].filter((s) => s.access !== "restricted");
      const compat = { car: pubU.reduce((t, s) => t + (s.ch.ac_car || 0) + (s.ch.dc_car || 0), 0), lev: pubU.reduce((t, s) => t + (s.ch.lev || 0), 0) };
      const capGap = {}, ratio = {}, addl = {};
      for (const f of ["car", "lev"]) {
        const short = Object.fromEntries(CAP_SCENARIOS.map((c) => [c, dem[f] > caps[c][f]]));
        capGap[f] = short.high ? "short in all scenarios" : short.central ? "verify first" : short.low ? "at risk" : "sufficient";
        ratio[f] = caps[p["cap.scenario"]][f] ? rnd(dem[f] / caps[p["cap.scenario"]][f], 3) : null; // states and bands follow Charging Supply Confidence  [requirements.run: region_states.capacity_scenario]
        const kwN = f === "car" ? p["tech.carKw"] : 12;
        const cNew = sel.layered ? newGun(f, kwN, f === "car" ? "dc_car" : "lev", demSeg, sel) : kwN * sel.h * sel.u * sel.a;
        addl[f] = cNew > 0 ? Math.ceil(Math.max(0, dem[f] - caps[p["cap.scenario"]][f]) / cNew) : null;
      }
      return { ui, key: u.key, name: u.name, last12: u.last_12_months, next12: fl.unitNext12[ui], lgf: p["states.trendMethod"] === "local" ? u.local_growth_factor : 1, fleet, demand: dem, caps, compat, capGap, ratio, addl, measures,
        sites: pubU.length, carSites: pubU.filter((s) => s.car).length };
    });
    const th = { q: p["states.pressureQ"], cap: p["states.capRatio"], rise: p["states.risingRatio"], minReg: p["states.minReg"], minCh: cfg.region_states.thresholds.min_listed_chargers.value };
    const STATE = { "high|rising|short": ["Critical shortage", "Fix, then build"], "high|rising|enough": ["Imminent risk", "Reserve land, grid"],
      "high|falling|short": ["Existing shortage", "Diagnose constraint"], "high|falling|enough": ["Busy, served", "Maintain"],
      "low|rising|short": ["Emerging shortage", "Verify, prepare"], "low|rising|enough": ["Growth zone", "Reserve land, grid"],
      "low|falling|short": ["Possible mismatch", "Investigate first"], "low|falling|enough": ["Low priority", "Monitor"] };
    const cuts = {};
    for (const f of ["car", "lev"]) {
      // demand above the 24 h nameplate of every listed charger: not assessable from the listing  [requirements.classify_region_states]
      const impossible = new Set(p["states.inventoryCheck"] === "on" ? rows.filter((r) => r.measures && r.measures[f].nameplate !== null && r.measures[f].nameplate !== undefined && r.demand[f] > r.measures[f].nameplate).map((r) => r.ui) : []);
      const pop = rows.filter((r) => r.ratio[f] !== null && !impossible.has(r.ui) && r.last12 >= th.minReg && r.compat[f] >= th.minCh);
      const cut = pop.length ? quantile(pop.map((r) => r.ratio[f]), th.q) : null; cuts[f] = cut;
      const elig = new Set(pop.map((r) => r.ui));
      for (const r of rows) {
        r.state = r.state || {};
        if (impossible.has(r.ui)) { r.state[f] = { state: "Unknown (listed inventory cannot carry demand)", action: "Survey unlisted charging; verify demand", reason: "estimated public demand exceeds the 24-hour nameplate of every listed charger" }; continue; }
        if (!elig.has(r.ui)) { r.state[f] = { state: "Unknown (evidence too weak)", action: "Field verification", reason: "fewer than the minimum registrations or no compatible listed charger" }; continue; }
        const pressure = r.ratio[f] > cut ? "high" : "low", tr = r.last12 ? r.next12 * r.lgf / r.last12 : null; // [requirements.classify_region_states]
        const trend = tr !== null && tr > th.rise ? "rising" : "falling", capacity = r.ratio[f] > th.cap ? "short" : "enough";
        const [state, action] = STATE[`${pressure}|${trend}|${capacity}`];
        const mg = cfg.region_states.thresholds.stability_margin, borderline = [];
        if (mg && cut && Math.abs(r.ratio[f] - cut) / cut < mg.pressure_relative) borderline.push("pressure");
        if (mg && tr !== null && Math.abs(tr - th.rise) < mg.trend_ratio) borderline.push("trend");
        r.state[f] = { state, action, pressure, trend, capacity, trendRatio: tr, cut, borderline };
      }
    }
    return { rows, cuts };
  });

  node("shortage", ["delivery.lead", "delivery.gridDelay", "cap.scenario"], ["units", "fleet", "factors"], (p, U, fl, F) => {
    const lead = p["delivery.lead"] + (p["delivery.gridDelay"] || 0), end = M.observedEnd;
    // new row objects: cached upstream rows are never mutated (baseline diffs stay valid)
    const rows = U.rows.map((r0) => ({ ...r0, shortage: {} }));
    for (const r of rows) {
      for (const f of ["car", "lev"]) {
        const res = {};
        for (const c of CAP_SCENARIOS) {
          const cap = r.caps[c][f];
          if (cap === 0) { res[c] = "no compatible capacity listed"; continue; }
          const dNow = famSum(segDemand(fl.unitNow[r.ui], F), f);
          if (dNow > cap) { res[c] = `already short at ${end}`; continue; }
          let found = null;
          for (let t = 0; t < fl.months.length; t++) if (famSum(segDemand(fl.unitPath[t][r.ui], F), f) > cap) { found = fl.months[t]; break; }
          res[c] = found || `not before ${cfg.forecast.scenario_end}`;
        }
        const cc = res[p["cap.scenario"]];
        const decision = cc.startsWith("already") ? "now" : /^\d{4}/.test(cc) ? monthAdd(cc, -lead) : null;
        r.shortage[f] = { byScenario: res, decision, status: /^\d{4}/.test(cc) && monthDiff(end, cc) <= cfg.forecast.horizons ? "modelled" : "scenario_unvalidated" };
      }
    }
    return { lead, rows };
  });

  // ---- optional capacity family: shortfall each unit has at the planning horizon and what one new car DC gun serves; null = off
  node("capNeed", ["plan.wCapacity", "demand.horizon", "plan.area", "plan.town"], ["trajectory"], (p, tr) => {
    if (!(p["plan.wCapacity"] > 0)) return null;
    const pt = tr.points.find((x) => x.month === p["demand.horizon"]) || tr.points.at(-1), inArea = areaTest(p), need = Float64Array.from(pt.units, (u, ui) => (inArea(ui) ? Math.max(0, u.resid) : 0));
    return { need, gun: Float64Array.from(pt.units, (u) => u.cNew), total: need.reduce((a, b) => a + b, 0), month: pt.month };
  });

  // ---- PM E-DRIVE cost per category  [costing.site_cost]
  node("costs", ["tech.carKw", "cost.gst", "cost.upstream", "cost.otherFunding", "cost.upgradeGrid"], [], (p) => {
    const C = cfg.costing, bench = C.evse_benchmark_inr_lakh_incl_gst, kw = p["tech.carKw"];
    const lev = cfg.planner.site_configuration.evse.filter((t) => t.type.startsWith("LEV")).reduce((s, t) => s + t.count, 0);
    const evse = [{ type: `CCS-II ${kw} kW`, count: 1 }, { type: "LEVDC/LECCS 12 kW", count: lev }];
    const connected = kw + 12 * lev;
    const band = connected <= 50 ? "up_to_50kW" : connected <= 100 ? "up_to_100kW" : connected <= 150 ? "up_to_150kW" : "above_150kW";
    // [costing.upstream_estimate] ESCOMs SR 2025-26 deposit-contribution estimate (S60 via S57)
    const S = C.upstream_escom_sr_2025_26, sizes = S ? Object.keys(S.transformer_inr_lakh).map(Number).sort((a, b) => a - b) : [];
    const kva = sizes.find((s) => connected <= S.max_kw_per_kva * s + 1e-9);
    const useSr = C.upstream_basis && C.upstream_basis.value === "escom_sr_2025_26" && kva !== undefined;
    const user = p["cost.upstream"] !== null && p["cost.upstream"] !== "";
    const up = user ? +p["cost.upstream"] : useSr ? S.deposit_multiplier * (S.transformer_inr_lakh[String(kva)] + S.extension_km.value * S.line_11kv_overhead_inr_lakh_per_km) : C.upstream_placeholder_inr_lakh[band];
    const g = p["cost.gst"]; let incl = 0; for (const it of evse) incl += bench[it.type] * it.count;
    const excl = incl / (1 + g), other = p["cost.otherFunding"] || 0;
    const per = {};
    for (const cat of ["A", "B", "C"]) {
      const sh = C.subsidy_shares[cat], sub = sh.upstream * up + sh.evse * excl, total = up + incl, pub = sub + other;
      per[cat] = { total: rnd(total, 4), subsidy: rnd(sub, 4), other: rnd(other, 4), public: rnd(Math.min(pub, total), 4), operator: rnd(total - Math.min(pub, total), 4), upstream: up, evseIncl: incl, evseExcl: excl };
    }
    // D7 upgrade: one car DC gun; grid work = share of a new connection of that size; Category C shares (S52 cl. 5.5 admits upgrades to C/D)
    { const uKva = sizes.find((s) => kw <= S.max_kw_per_kva * s + 1e-9), uBand = kw <= 50 ? "up_to_50kW" : kw <= 100 ? "up_to_100kW" : kw <= 150 ? "up_to_150kW" : "above_150kW";
      const full = user ? +p["cost.upstream"] : useSr && uKva !== undefined ? S.deposit_multiplier * (S.transformer_inr_lakh[String(uKva)] + S.extension_km.value * S.line_11kv_overhead_inr_lakh_per_km) : C.upstream_placeholder_inr_lakh[uBand];
      const uUp = full * p["cost.upgradeGrid"], gun = bench[`CCS-II ${kw} kW`], sh = C.subsidy_shares.C, sub = sh.upstream * uUp + sh.evse * gun / (1 + g), total = uUp + gun, pub = Math.min(sub + other, total);
      per.U = { total: rnd(total, 4), subsidy: rnd(sub, 4), other: rnd(other, 4), public: rnd(pub, 4), operator: rnd(total - pub, 4), upstream: uUp, upstreamFull: full, evseIncl: gun, evseExcl: gun / (1 + g) }; }
    return { per, evse, connected, band, carKw: kw, upstreamUser: user, upstreamSource: user ? "ESCOM estimate (user input)" : useSr ? `ESCOMs SR 2025-26 estimate (${kva} kVA, ${S.extension_km.value} km 11 kV line assumed)` : `2022 benchmark placeholder (${band})` };
  });

  // ---- planner demand units  [planner.demand_units]
  node("demandUnits", ["plan.mode", "plan.objective", "norm.spacing", "access.threshold", "access.detour", "demand.weighting", "norm.urbanBasis", "plan.area", "plan.town"], ["corridorGap", "urbanGap", "carDist", "fleet", "scope"], (p, g1, g2, dist, fl, sc) => {
    const inArea = areaTest(p); // only gaps inside the chosen district units count as need
    const S = p["norm.spacing"], corridor = new Map(), urban = new Map(), settlement = new Map();
    for (let i = 0; i < M.S.n; i++) if (g1.gap[i] && inArea.seg(i)) corridor.set(i, M.S.len[i] / S);
    for (const ci of g2.gaps) { const c = M.cells[ci]; if (!inArea.cell(ci)) continue; let w = Math.min(c.amen, 20) / 20; if (c.town || (p["norm.urbanBasis"] === "kgis_ulb" && c.ulb === 1) || (p["norm.urbanBasis"] === "ghsl_smod" && c.smod)) w = Math.max(w, 0.25); urban.set(ci, w); }
    const tau = p["access.threshold"], f = p["access.detour"], P = M.P, W = weightsFor(p);
    const unitW = new Float64Array(M.units.length); for (let i = 0; i < P.n; i++) if (P.unit[i] >= 0) unitW[P.unit[i]] += W[i];
    const unitDemand = fl.unitNext12;
    for (let i = 0; i < P.n; i++) {
      if (!(dist[i] * f > tau) || !inArea.place(i)) continue;
      if (p["plan.mode"] === "equity") settlement.set(i, W[i]);
      else { const u = P.unit[i]; if (u >= 0 && unitW[u] > 0) settlement.set(i, unitDemand[u] * W[i] / unitW[u]); }
    }
    // access_gain: every settlement in a unit, weighted by its demand share  [planner.demand_units]
    let access = null;
    if (p["plan.mode"] === "efficiency" && p["plan.objective"] === "access") {
      const w = new Float64Array(P.n);
      for (let i = 0; i < P.n; i++) { const u = P.unit[i]; if (u >= 0 && unitW[u] > 0 && inArea.place(i)) w[i] = unitDemand[u] * W[i] / unitW[u]; }
      access = { w };
    }
    // D10: in a corridor plan the highway family is the chosen section only, per direction
    const section = sc ? new Map([...sc.gap].filter(([u]) => inArea.seg(u % sc.n)).map(([u, km]) => [u, km / S])) : null;
    return { corridor, section, urban, settlement, tau, detour: f, unitW, access };
  });

  // ---- candidate coverage sets  [planner.coverage_sets]
  // depends on which units are gaps (not on their weights), so adoption or mode changes reuse it
  node("coverage", ["norm.spacing", "access.threshold", "access.detour", "plan.mode", "plan.objective", "plan.interventions"], ["corridorGap", "urbanGap", "access", "carDist", "scope", "supply"], (p, g1, g2, acc, dist, sc, sup) => {
    const half = p["norm.spacing"] / 2, gapIds = []; for (let i = 0; i < M.S.n; i++) if (g1.gap[i]) gapIds.push(i);
    const gapGrid = new Grid(M.S.lat, M.S.lon, gapIds, 5);
    // efficiency mode drops under-served settlements of units with no registering-office weight
    const und = []; for (let i = 0; i < M.P.n; i++) if (acc.under[i] && (p["plan.mode"] === "equity" || M.P.unit[i] >= 0)) und.push(i);
    const setGrid = new Grid(M.P.lat, M.P.lon, und, 5), r = p["access.threshold"] / p["access.detour"];
    // access_gain: settlements a candidate would bring closer, (index, road-equivalent km)  [planner.coverage_sets]
    const tau = p["access.threshold"], f = p["access.detour"], accessOn = p["plan.mode"] === "efficiency" && p["plan.objective"] === "access";
    let accIds = null, cur0 = null, accGrid = null;
    if (accessOn) {
      accIds = []; cur0 = new Float64Array(M.P.n);
      for (let i = 0; i < M.P.n; i++) if (M.P.unit[i] >= 0) { accIds.push(i); cur0[i] = Math.min(tau, dist[i] * f); }
      accGrid = new Grid(M.P.lat, M.P.lon, accIds, 5);
    }
    const secGap = sc ? [...new Set([...sc.gap.keys()].map((u) => u % sc.n))] : null, secGrid = sc ? new Grid(M.S.lat, M.S.lon, secGap, 5) : null;
    // gap units of the section a site would close: its own side of the road, or both when the side is unclear
    const section = (c) => { if (!c.corridors.has(sc.ci)) return []; const d0 = sc.dirs.length === 1 ? -1 : sc.serves(c), o = [];
      for (const [j] of secGrid.within(c.lat, c.lon, half)) for (const d of sc.dirs) if ((d0 === -1 || d0 === d) && sc.gap.has(j + sc.n * d)) o.push(j + sc.n * d); return o.sort((a, b) => a - b); };
    const live = p["plan.interventions"] === "new" ? null : new Map(sup.all.map((s) => [s.id, s])), none = { corridor: [], urban: [], settlement: [], access: accessOn ? [] : null, section: sc ? [] : null };
    const out = (live ? M.items : M.cands).map((c) => {
      // an upgrade adds DC: it closes a highway gap only if the site had no DC, and brings access only if it had no car charger
      const t = c.upgrade ? live.get(c.id) : null, addsDc = !c.upgrade || (t && !t.dc), addsCar = !c.upgrade || (t && !t.car);
      if (!addsDc && !addsCar) return none;
      return {
      corridor: addsDc ? gapGrid.within(c.lat, c.lon, half).filter(([j]) => c.corridors.has(M.S.corr[j])).map(([j]) => j).sort((a, b) => a - b) : [],
      urban: !c.upgrade && g2.gapSet.has(M.cellIndex.get(c.cell)) ? [M.cellIndex.get(c.cell)] : [],
      settlement: addsCar ? setGrid.within(c.lat, c.lon, r).map(([j]) => j).sort((a, b) => a - b) : [],
      access: !accessOn ? null : addsCar ? accGrid.within(c.lat, c.lon, r).map(([j, d]) => [j, d * f]).filter(([j, d]) => d < cur0[j]).sort((a, b) => a[0] - b[0]) : [],
      section: sc ? (addsDc ? section(c) : []) : null,
    }; });
    out.accIds = accIds; out.cur0 = cur0;
    return out;
  });

  // coverage goal: share of people, settlements, highway km or town squares within reach, inside the planning area and section
  const GOALS = { people: "settlement", settlements: "settlement", highway: "corridor", town: "urban" };
  function goalState(p, acs, g1, g2, sc, inArea) {
    const { metric, share: target } = p["plan.goal"], family = GOALS[metric]; if (!family || !(target > 0 && target <= 1)) throw new Error("the coverage goal needs a measure and a share between 0 and 100%");
    const PEOPLE = peopleFor(p), n = M.S.n; let total = 0, missing = 0, value;
    if (family === "settlement") { value = (i) => (metric === "people" ? PEOPLE[i] : 1); for (let i = 0; i < M.P.n; i++) if (M.P.unit[i] >= 0 && inArea.place(i)) { total += value(i); if (acs.under[i]) missing += value(i); } }
    else if (family === "urban") { value = () => 1; for (const ci of g2.urban) if (inArea.cell(ci)) { total++; if (g2.gapSet.has(ci)) missing++; } }
    else { value = (u) => M.S.len[u % n]; const ids = sc ? sc.sec : Array.from({ length: n }, (_, i) => i), dirs = sc ? sc.dirs : [0]; for (const i of ids) if (inArea.seg(i)) for (const d of dirs) { total += M.S.len[i]; if (sc ? sc.gap.has(i + n * d) : g1.gap[i]) missing += M.S.len[i]; } }
    const inside = family === "settlement" ? inArea.place : family === "urban" ? inArea.cell : (u) => inArea.seg(u % n);
    const share = (set) => { let got = 0; for (const u of set) if (inside(u)) got += value(u); return total > 0 ? (total - missing + got) / total : 1; };
    return { metric, target, family, value, share };
  }

  // ---- planner + intervention ladder  [planner.greedy, decision.intervention_portfolio]
  node("planner", ["plan.budget", "plan.equity", "plan.wCorridor", "plan.wUrban", "plan.wSettlement", "plan.catACap", "plan.kinds", "plan.locks", "plan.floor",
    "plan.verifyShare", "plan.verifyCost", "plan.redundancyShare", "plan.unitCaps", "cost.fuelCategory", "grid.basis", "grid.maxSubKm", "grid.dtScreen", "land.screen", "grid.constrained", "plan.mode", "demand.adoption",
    "supply.edits", "demand.weighting", "plan.siteTarget", "plan.interventions", "plan.upgradeFrom", "plan.wCapacity", "plan.unconfirmed", "plan.accessOverrides", "plan.area", "plan.town", "plan.goal", "plan.budgetEntered"],
  ["coverage", "demandUnits", "costs", "units", "supply", "scope", "capNeed", "access", "corridorGap", "urbanGap"], (p, cover, du, costs, U, sup, sc, cn, acs, g1, g2) => {
    const inArea = areaTest(p), goal = p["plan.goal"] ? goalState(p, acs, g1, g2, sc, inArea) : null;
    const mode = p["plan.interventions"], ITEMS = mode === "new" ? M.cands : M.items; // D7: listed sites compete as upgrades only when asked
    const limit = p["plan.siteTarget"] || Infinity;
    const budget = p["plan.budget"], fw = { corridor: p["plan.wCorridor"], urban: p["plan.wUrban"], settlement: p["plan.wSettlement"] };
    const PEOPLE = peopleFor(p);
    // D10: in a corridor plan the highway family is the section's gaps per direction; what a site covers statewide is still measured below
    const unitW = { corridor: du.section || du.corridor, urban: du.urban, settlement: du.settlement }, set = (i, f) => (f === "corridor" && sc ? cover[i].section : cover[i][f]);
    const scaleCap = !goal && cn && cn.total > 0 ? p["plan.wCapacity"] / cn.total : 0;
    const capGain = (i, left) => { const u = ITEMS[i].unit; return u >= 0 ? Math.min(cn.gun[u], left[u]) : 0; };
    const scale = {}; for (const f of FAMILIES) { let t = 0; for (const v of unitW[f].values()) t += v; scale[f] = t > 0 ? fw[f] / t : 0; }
    // access_gain replaces the binary settlement family in the objective  [planner.Problem]
    if (goal) { // cheapest way to the goal: only the family the goal is measured in, in the goal's own units
      for (const f of FAMILIES) scale[f] = 0; const keys = [...unitW[goal.family].keys()]; unitW[goal.family] = new Map(keys.map((u) => [u, goal.value(u)])); const t = keys.reduce((s, u) => s + goal.value(u), 0); scale[goal.family] = t > 0 ? 1 / t : 0; }
    const acc = !goal && du.access && cover.accIds ? { w: du.access.w, ids: cover.accIds, cur0: cover.cur0 } : null;
    let scaleA = 0;
    // equity priority b: share of the settlement weight moved from access gained to under-served coverage  [planner.Problem]
    if (acc) { const b = p["plan.equity"] / 100; let t = 0; for (const i of acc.ids) t += acc.w[i] * acc.cur0[i];
      scaleA = t > 0 ? fw.settlement / t * (1 - b) : 0; scale.settlement = scale.settlement * b; }
    const start = () => { const st = { corridor: new Set(), urban: new Set(), settlement: new Set() }; if (acc) st.cur = Float64Array.from(acc.cur0); if (scaleCap) st.left = Float64Array.from(cn.need); return st; };
    const take = (i, st) => { for (const f of FAMILIES) set(i, f).forEach((u) => st[f].add(u)); if (scaleCap && ITEMS[i].unit >= 0) st.left[ITEMS[i].unit] -= capGain(i, st.left); if (acc) for (const [u, d] of cover[i].access) if (d < st.cur[u]) st.cur[u] = d; };
    const TAX = taxonomy(cfg), TYPE = typeOfKind(TAX), kinds = expandKinds(p["plan.kinds"], TAX);
    const cons = new Set(p["grid.constrained"].map((k) => M.unitIndex.get(k))), locks = p["plan.locks"], excl = new Set(locks.excluded);
    const added = new Set(p["supply.editsOn"] ? p["supply.edits"].added : []);
    if (!["B", "C"].includes(p["cost.fuelCategory"])) throw new Error(`untagged fuel category must be B or C, not ${p["cost.fuelCategory"]}`);
    const assumedB = (c) => c.kind === "fuel" && c.basis === FUEL_DEFAULT_C && p["cost.fuelCategory"] === "B"; // P49: model-assigned, labelled
    const cat = ITEMS.map((c) => (assumedB(c) ? "B" : c.category0));
    const live = new Map(mode === "new" ? [] : sup.all.map((s) => [s.id, s])), secOk = sc ? ITEMS.map((c) => sc.onSection(c)) : null;
    const open = (c) => c.upgrade || c.accessStatus === "eligible" || validOverride(p["plan.accessOverrides"][c.id]) || (c.accessStatus === "unconfirmed" && p["plan.unconfirmed"]);
    const eligible = ITEMS.map((c) => {
      if (!open(c)) return `public access ${c.accessStatus === "excluded" ? "ruled out" : "not confirmed"}: ${c.accessReason}`;
      if (secOk && !secOk[c.idx]) return "outside the selected highway section";
      if (!inArea.at(c)) return "outside the planning area";
      if (c.upgrade) {
        const s = live.get(c.id);
        if (!s) return "listed site not counted as supply (grade filter or officer edit)";
        if (s.access === "restricted") return "restricted-access site";
        if (p["plan.upgradeFrom"] === "car" && !s.car) return "no car charger listed (light-EV or untyped point)";
        if (s.user === "upgraded") return "already upgraded (phase 1 edit)";
        if (s.user === "modified") return "type changed (phase 1 edit)";
      } else if (mode === "upgrade") return "new sites not considered (plan option)";
      const k = TYPE.get(c.kind) || c.kind; // planner.premise_type_of
      if (!c.upgrade && !kinds.has(k)) return "premise type not selected";
      if (excl.has(c.id)) return "excluded by officer";
      if (added.has(c.id)) return "commissioned as an existing site (phase 1 edit)";
      if (cons.has(c.unit)) return "unit grid-constrained (ESCOM input)";
      const gk = c.gridKm[p["grid.basis"]];
      if (p["grid.maxSubKm"] !== null && c.upgrade && p["grid.basis"] === "kptcl_with_proposed") return "grid distance not held for this substation layer";
      if (p["grid.maxSubKm"] !== null && (gk === null || gk > p["grid.maxSubKm"])) return `no ${GRID_LABEL[p["grid.basis"]]} within ${p["grid.maxSubKm"]} km`;
      if (p["grid.dtScreen"] !== null && c.escom === "BESCOM" && c.dtCovered && (c.dtRatedM === null || c.dtRatedM > p["grid.dtScreen"])) return `no BESCOM DT rated >= ${cfg.decision.dt_screen.rating_min} within ${p["grid.dtScreen"]} m`;
      if (p["land.screen"] === "public") { const ls = landScreen(c, cfg); if (!(ls === "public premise" || ls.startsWith("government land"))) return `public land screen: ${ls}`; }
      return null;
    });
    const costOf = (i) => costs.per[ITEMS[i].upgrade ? "U" : cat[i]];
    const costs1 = cat.map((_, i) => costOf(i).public), subsidy = cat.map((_, i) => costOf(i).subsidy), cap = p["plan.catACap"];
    const gain = (i, covered) => { let g = 0; for (const f of FAMILIES) { if (scale[f] === 0) continue; const w = unitW[f]; let s = 0; for (const u of set(i, f)) if (!covered[f].has(u)) s += w.get(u) || 0; g += scale[f] * s; }
      if (scaleCap) g += scaleCap * capGain(i, covered.left);
      if (acc && scaleA) { let s = 0; for (const [u, d] of cover[i].access) if (d < covered.cur[u]) s += acc.w[u] * (covered.cur[u] - d); g += scaleA * s; }
      return g; };
    const objective = (chosen) => { const cov = { corridor: new Set(), urban: new Set(), settlement: new Set() }, best = new Map();
      const left = scaleCap ? Float64Array.from(cn.need) : null; let served = 0;
      for (const i of chosen) { for (const f of FAMILIES) set(i, f).forEach((u) => cov[f].add(u));
        if (left) { const s = capGain(i, left); served += s; if (ITEMS[i].unit >= 0) left[ITEMS[i].unit] -= s; }
        if (acc) for (const [u, d] of cover[i].access) if (d < (best.has(u) ? best.get(u) : acc.cur0[u])) best.set(u, d); }
      let o = 0; for (const f of FAMILIES) { let s = 0; for (const u of cov[f]) s += unitW[f].get(u) || 0; o += scale[f] * s; }
      if (left) o += scaleCap * served;
      // only settlements the chosen sites bring closer; ascending index as planner.Problem.objective
      if (acc && scaleA) { let s = 0; for (const u of [...best.keys()].sort((x, y) => x - y)) s += acc.w[u] * (acc.cur0[u] - best.get(u)); o += scaleA * s; }
      return o; };
    const feasibleCap = (i, aSub, totSub) => cat[i] !== "A" || aSub + subsidy[i] <= cap * (totSub + subsidy[i]) + 1e-9;

    // 1. field verification  2. redundancy  3. planner on the remaining budget (redundancy preselected)
    const verifyUnits = new Set(U.rows.filter((r) => r.capGap.car === "verify first" || r.state.car.state.startsWith("Unknown")).map((r) => r.ui));
    const toVerify = sup.all.filter((s) => (!sc || sc.onSection(s)) && inArea.at(s) && verifyUnits.has(s.unit) && s.car && s.access !== "restricted" && !s.user).sort((a, b) => a.conf - b.conf || (a.id < b.id ? -1 : 1));
    // P55: with a site target or a goal the plan finds the money; the budget is used only once an officer has entered one
    const REF_BUDGET = cfg.planner.budgets_inr_lakh.value, target = !!(goal || p["plan.siteTarget"]), entered = p["plan.budgetEntered"] || budget !== REF_BUDGET, shareBase = target && !entered ? 0 : budget;
    const perV = p["plan.verifyCost"], capV = p["plan.verifyShare"] * shareBase;
    const nV = perV > 0 ? Math.min(toVerify.length, Math.floor(capV / perV + 1e-12)) : 0, spendV = nV * perV;
    const capR = p["plan.redundancyShare"] * shareBase, key = p["plan.mode"] === "efficiency" ? "efficiency_weight" : "equity_weight";
    const pools = M.b.redundancy_candidates_by_weighting;
    if (pools && !pools[p["demand.weighting"]]) throw new Error(`bundle has no redundancy pool for weighting ${p["demand.weighting"]}`);
    const red = (pools ? pools[p["demand.weighting"]] : M.b.redundancy_candidates).map((r) => ({ ...r, i: M.candIndex.get(r.candidate_id), w: r[key] * (key === "efficiency_weight" ? p["demand.adoption"] : 1) }))
      .filter((r) => eligible[r.i] === null).map((r) => ({ ...r, cost: costs1[r.i] }))
      .sort((a, b) => -(a.w / a.cost) + (b.w / b.cost) || (a.candidate_id < b.candidate_id ? -1 : 1));
    const chosenR = []; let spendR = 0;
    for (const r of red) if (spendR + r.cost <= capR + 1e-9) { chosenR.push(r.i); spendR += r.cost; }
    const remaining = target ? Infinity : budget - spendV; // a target finds the money; the budget does not stop it
    const pre = [...chosenR]; const warnings = [];
    if (!target && !entered) warnings.push(`Reference plan: ₹${REF_BUDGET / 100} crore is an illustrative amount, not an available or sanctioned budget. Enter the public budget available.`);
    if (target && !entered && (p["plan.verifyShare"] > 0 || p["plan.redundancyShare"] > 0)) warnings.push("Field checks and back-up sites take a share of a budget; none is entered, so none are planned.");
    for (const id of locks.locked) { const i = M.itemIndex.get(id); if (i === undefined || pre.includes(i)) continue;
      if (i < ITEMS.length && !open(ITEMS[i])) { warnings.push(`${id} is locked but not planned: ${eligible[i]}`); continue; }
      if (i < ITEMS.length && !ITEMS[i].upgrade && !kinds.has(TYPE.get(ITEMS[i].kind))) { warnings.push(`${id} is locked but not planned: premise type ${TYPE.get(ITEMS[i].kind) || ITEMS[i].kind} not selected`); continue; }
      if (i < ITEMS.length && !inArea.at(ITEMS[i])) { warnings.push(`${id} is locked but outside the planning area`); continue; }
      if (i >= ITEMS.length || (sc && !secOk[i])) { warnings.push(`${id} is locked but not part of this plan (${i >= ITEMS.length ? "upgrades are off" : "outside the selected highway section"})`); continue; }
      pre.push(i); }
    // equity floor: best value-for-money candidates per unit first
    if (p["plan.floor"] > 0) {
      const empty = start();
      M.units.forEach((u, ui) => {
        const have = pre.filter((i) => ITEMS[i].unit === ui).length;
        const opts = ITEMS.filter((c) => c.unit === ui && eligible[c.idx] === null && !pre.includes(c.idx))
          .map((c) => [c.idx, gain(c.idx, empty) / costs1[c.idx]]).sort((a, b) => b[1] - a[1] || (ITEMS[a[0]].id < ITEMS[b[0]].id ? -1 : 1));
        for (let k = 0; k < p["plan.floor"] - have && k < opts.length; k++) pre.push(opts[k][0]);
      });
    }
    const covered = start(), done = () => goal && goal.share(covered[goal.family]) >= goal.target - 1e-12;
    const chosen = [], gains = new Map(); let spent = 0, aSub = 0, totSub = 0;
    const caps = p["plan.unitCaps"] || {}, capOf = (i) => { const u = ITEMS[i].unit; if (u < 0) return Infinity; const v = caps[M.units[u].key]; return v === undefined || v === null || v === "" ? Infinity : +v; };
    const unitSpent = new Float64Array(M.units.length), addSpent = (i) => { const u = ITEMS[i].unit; if (u >= 0) unitSpent[u] += costs1[i]; };
    const overCap = (i) => { const u = ITEMS[i].unit; return u >= 0 && unitSpent[u] + costs1[i] > capOf(i) + 1e-9; };
    for (const i of pre) {
      if (chosen.length >= limit) { warnings.push(`${ITEMS[i].id} could not be preselected: the site target (${limit}) is reached`); continue; }
      if (spent + costs1[i] > remaining + 1e-9) { warnings.push(`${ITEMS[i].id} could not be preselected: budget exhausted`); continue; }
      gains.set(i, gain(i, covered)); chosen.push(i); spent += costs1[i]; totSub += subsidy[i]; if (cat[i] === "A") aSub += subsidy[i]; addSpent(i);
      take(i, covered);
    }
    M.units.forEach((u, ui) => { const v = caps[u.key]; if (v !== undefined && v !== null && v !== "" && unitSpent[ui] > +v + 1e-9) warnings.push(`${u.name}: preselected sites (back-ups, locks, floor) already exceed its cap of ₹${v} lakh`); });
    const preSet = new Set(chosen);
    const floorOf = () => { const n = p["plan.floor"]; if (!(n > 0)) return null; // P62: requested against achieved; a short unit is never shown as met
      const elig = new Int32Array(M.units.length), got = new Int32Array(M.units.length);
      ITEMS.forEach((c, i) => { if (c.unit >= 0 && eligible[i] === null) elig[c.unit]++; }); chosen.forEach((i) => { if (ITEMS[i].unit >= 0) got[ITEMS[i].unit]++; });
      const rows = M.units.map((u, ui) => ({ unit: u.name, key: u.key, requested: n, achieved: got[ui], met: got[ui] >= n,
        reason: got[ui] >= n ? null : elig[ui] < n ? `only ${elig[ui]} eligible premises` : chosen.length >= limit ? "the site target was reached first" : "the budget ran out before the floor was reached" }));
      return { requested: n, units: rows, unitsShort: rows.filter((r) => !r.met).length }; };
    const heap = new Heap((a, b) => a[0] - b[0] || (a[1] < b[1] ? -1 : a[1] > b[1] ? 1 : 0));
    for (let i = 0; i < ITEMS.length; i++) {
      if (preSet.has(i) || eligible[i] !== null || !(spent + costs1[i] <= remaining) || overCap(i)) continue;
      const g = gain(i, covered); if (g > 0) heap.push([-g / costs1[i], ITEMS[i].id, i, g]);
    }
    let deferred = [];
    while (heap.size && chosen.length < limit && !done()) {
      const item = heap.pop(), [, cid, i, gOld] = item;
      if (spent + costs1[i] > remaining + 1e-9 || overCap(i)) continue;
      const g = gain(i, covered); if (g <= 0) continue;
      if (g < gOld - 1e-12) { heap.push([-g / costs1[i], cid, i, g]); continue; }
      if (!feasibleCap(i, aSub, totSub)) { deferred.push(item); continue; }
      chosen.push(i); gains.set(i, g); spent += costs1[i]; totSub += subsidy[i]; if (cat[i] === "A") aSub += subsidy[i]; addSpent(i);
      take(i, covered);
      for (const d of deferred) heap.push(d); deferred = [];
    }
    if (goal && !done() && chosen.length < limit) warnings.push(`The goal is out of reach: eligible sites get to ${(100 * goal.share(covered[goal.family])).toFixed(1)}%, not ${(100 * goal.target).toFixed(0)}%`);
    let used = "greedy"; const greedyObj = objective(chosen);
    if (!pre.length && !goal) {
      let best = null;
      for (let i = 0; i < ITEMS.length; i++) if (eligible[i] === null && costs1[i] <= remaining && feasibleCap(i, 0, 0)) { const v = objective([i]); if (!best || v > best[0]) best = [v, i]; }
      if (best && best[0] > greedyObj) { chosen.length = 0; chosen.push(best[1]); gains.clear(); gains.set(best[1], best[0]); used = "best_single"; }
    }
    const floor = floorOf();
    if (floor && floor.unitsShort) warnings.push(`Minimum of ${floor.requested} new sites per district unit not met in ${floor.unitsShort} unit(s): ${floor.units.filter((u) => !u.met).slice(0, 3).map((u) => `${u.unit} ${u.achieved} of ${u.requested}`).join(", ")}${floor.unitsShort > 3 ? ", ..." : ""}`);
    // measures  [planner.measures]
    const cov = start(), plainW = { corridor: du.corridor, urban: du.urban, settlement: du.settlement };
    for (const i of chosen) { take(i, cov); }
    if (sc) { cov.corridor = new Set(); for (const i of chosen) cover[i].corridor.forEach((u) => cov.corridor.add(u)); } // statewide measures count road km once, whatever the direction
    let wSum = 0, accBefore = 0, accAfter = 0; if (acc) for (const u of acc.ids) { wSum += acc.w[u]; accBefore += acc.w[u] * acc.cur0[u]; accAfter += acc.w[u] * cov.cur[u]; }
    const sumW = (f, set) => { let s = 0; for (const u of set) s += plainW[f].get(u) || 0; return s; };
    const totW = (f) => { let s = 0; for (const v of plainW[f].values()) s += v; return s; };
    let corrKm = 0; for (const u of cov.corridor) corrKm += M.S.len[u];
    const subByCat = { A: 0, B: 0, C: 0 }; chosen.forEach((i) => { subByCat[cat[i]] += subsidy[i]; });
    const totalSub = subByCat.A + subByCat.B + subByCat.C, publicSites = chosen.reduce((t, i) => t + costs1[i], 0);
    const redSet = new Set(chosenR), lockSet = new Set(locks.locked.map((id) => M.itemIndex.get(id)));
    const perUnit = M.units.map(() => ({ sites: 0, cost: 0 }));
    const siteRows = chosen.map((i, rank) => {
      const c = ITEMS[i], cv = cover[i]; if (c.unit >= 0) { perUnit[c.unit].sites++; perUnit[c.unit].cost += costs1[i]; }
      return { rank: rank + 1, i, id: c.id, name: c.name, kind: c.kind, lat: c.lat, lon: c.lon, unit: c.unit, category: cat[i], categoryBasis: assumedB(c) ? FUEL_ASSUMED_B : c.basis, intervention: c.upgrade ? "upgrade" : "new",
        corridorKmAt: sc ? sc.kmAt(c) : null, corridorDir: sc && sc.dirs.length === 2 ? sc.serves(c) : null, corridorControlled: sc ? sc.controlled(c) : null, capacityKwh: scaleCap && c.unit >= 0 ? cn.gun[c.unit] : null,
        cost: costOf(i), gain: gains.get(i) || 0, role: redSet.has(i) ? "redundancy" : lockSet.has(i) ? "locked" : preSet.has(i) ? "equity floor" : "planner",
        premiseType: c.upgrade ? "existing_site" : TYPE.get(c.kind) || c.kind, hosting: c.upgrade ? null : hostingOf(c, p),
        covers: { corridorKm: cv.corridor.reduce((t, u) => t + M.S.len[u], 0), urbanCells: cv.urban.length, settlements: cv.settlement.length,
          people: M.P.hasPop ? cv.settlement.reduce((t, u) => t + PEOPLE[u], 0) : null,
          towns: cv.settlement.filter((u) => M.P.place[u] === "city" || M.P.place[u] === "town").map((u) => M.P.name[u]).filter(Boolean) },
        subKm: c.gridKm[p["grid.basis"]], gridBasis: p["grid.basis"], gridLabel: GRID_LABEL[p["grid.basis"]], osmSubKm: c.subKm,
        gridRisk: gridRisk(c.gridKm[p["grid.basis"]]), context: siteContext(c) };
    });
    return {
      sites: siteRows, chosenIds: new Set(siteRows.map((s) => s.id)), used, floor, objective: objective(chosen), greedyObjective: greedyObj, warnings,
      eligibleCount: eligible.filter((x) => x === null).length, ineligible: eligible, categories: cat, poolSize: ITEMS.length, area: p["plan.area"], town: p["plan.town"], goal: goal ? { metric: goal.metric, target: goal.target, before: goal.share(new Set()), reached: goal.share(covered[goal.family]), met: done() } : null, siteTarget: p["plan.siteTarget"] || null, interventions: mode,
      measures: { sites: chosen.length, publicCost: publicSites, corridorKmClosed: corrKm, corridorShare: sumW("corridor", cov.corridor) / Math.max(1e-9, totW("corridor")),
        urbanCells: cov.urban.size, urbanShare: sumW("urban", cov.urban) / Math.max(1e-9, totW("urban")), settlementsReached: cov.settlement.size,
        peopleReached: M.P.hasPop ? [...cov.settlement].reduce((t, u) => t + PEOPLE[u], 0) : null,
        townsReached: [...cov.settlement].filter((u) => M.P.place[u] === "city" || M.P.place[u] === "town").length,
        settlementShare: sumW("settlement", cov.settlement) / Math.max(1e-9, totW("settlement")),
        accessKmBefore: acc ? accBefore / Math.max(1e-9, wSum) : null, accessKmAfter: acc ? accAfter / Math.max(1e-9, wSum) : null, catAShare: totalSub ? subByCat.A / totalSub : 0,
        categories: chosen.reduce((o, i) => { o[cat[i]] = (o[cat[i]] || 0) + 1; return o; }, {}),
        operatorShare: chosen.reduce((t, i) => t + costOf(i).operator, 0), totalProjectCost: chosen.reduce((t, i) => t + costOf(i).total, 0),
        upgrades: chosen.filter((i) => ITEMS[i].upgrade).length, upgradeCost: chosen.reduce((t, i) => t + (ITEMS[i].upgrade ? costs1[i] : 0), 0),
        capacityServed: scaleCap ? cn.total - cov.left.reduce((a, b) => a + b, 0) : null, capacityShortfall: cn ? cn.total : null },
      verification: { units: [...verifyUnits].map((u) => M.units[u].key), sites: nV, eligible: toVerify.length, cost: spendV, perCheck: perV, siteIds: toVerify.slice(0, nV).map((s) => s.id) },
      // the budget rules this plan ran under (P55), so a plan's financial summary never needs another plan's settings
      budget: { value: budget, reference: REF_BUDGET, entered: !!entered, limiting: !target, unitCaps: caps },
      redundancy: { count: chosenR.length, cost: spendR },
      newSites: { count: chosen.length - chosenR.length, cost: publicSites - spendR },
      totalPublic: spendV + publicSites, withinBudget: goal ? null : spendV + publicSites <= budget + 1e-6, perUnit,
    };
  });

  // ---- Impact tab (IMPACT_TAB_REDESIGN.md, E1-E5, E8, E9). New outputs only: no existing node reads them, so every
  // existing result and the Python parity are unchanged. Validated against single-horizon engine runs (tests/js/impact_check.mjs).
  // E1 + E4: trajectory at the last observed month and every horizon option; cumulative fleet by family per month and quantile
  node("trajectory", ["cap.scenario", "tech.carKw", ...capParams], ["supply", "fleet", "factors"], (p, sup, fl, F) => {
    const cs = capSet(p, p["cap.scenario"]), kw = p["tech.carKw"];
    const cNewOf = (dem) => (cs.layered ? newGun("car", kw, "dc_car", dem, cs) : kw * cs.h * cs.u * cs.a);
    const bySite = M.units.map(() => []); for (const s of sup.all) if (s.unit >= 0) bySite[s.unit].push(s);
    const opts = (PARAMS.find((d) => d.id === "demand.horizon").options || []).map((o) => o[0]);
    const add = (a, b) => a.map((v, k) => v + b[k]);
    const pointAt = (label, month, stateFleetByQ, unitFleet) => {
      const demQ = stateFleetByQ.map((f) => segDemand(f, F)), dem = demQ[3];
      const al = allocate(sup.all, dem, cs), cap = famSum(al.bySeg, "car"), d = famSum(dem, "car"), cNew = cNewOf(dem);
      const units = M.units.map((u, ui) => { const ud = segDemand(unitFleet[ui], F), ua = allocate(bySite[ui], ud, cs), resid = famSum(ud, "car") - famSum(ua.bySeg, "car"), cn = cNewOf(ud);
        return { demand: famSum(ud, "car"), capacity: famSum(ua.bySeg, "car"), resid, cNew: cn, add: cn > 0 ? Math.ceil(Math.max(0, resid) / cn) : 0 }; });
      return { label, month, demand: d, demandP10: famSum(demQ[0], "car"), demandP50: famSum(demQ[1], "car"), demandP90: famSum(demQ[2], "car"), capacity: cap, cNew,
        unitSum: units.reduce((t, u) => t + u.add, 0), unitsShort: units.filter((u) => u.add > 0).length, units };
    };
    const nowQ = [0, 1, 2].map(() => fl.nowFleet); // observed: no forecast spread
    const points = [pointAt("observed", M.observedEnd, [...nowQ, fl.nowFleet], fl.unitNow)];
    for (const m of opts) {
      const t = fl.months.indexOf(m); if (t < 0) continue;
      const a = fl.addAt(m), byQ = [0, 1, 2].map((q) => add(fl.stateAtQ(q, t), a));
      points.push(pointAt("horizon", m, [...byQ, add(fl.stateAtQ(fl.qi, t), a)], fl.unitPath[t]));
    }
    // monthly demand path at the chosen quantile (for the crossing month) against capacity interpolated between points
    const demandPath = fl.months.map((m, t) => ({ month: m, demand: famSum(segDemand(add(fl.stateAtQ(fl.qi, t), fl.addAt(m)), F), "car") }));
    // E4 cumulative fleet by family: observed months (VAHAN) then forecast months for P10/P50/P90
    const fam = (arr) => { const o = { car: 0, lev: 0, depot: 0 }; arr.forEach((v, k) => { o[M.segInfo[k].family] = (o[M.segInfo[k].family] || 0) + v; }); return o; };
    const obsMonths = M.b.forecast.months_observed, run = M.segInfo.map((si, k) => fl.pre[k]);
    const observed = obsMonths.map((mo, j) => { M.segInfo.forEach((si, k) => { run[k] += si.observed_monthly[j] || 0; }); return { month: mo, ...fam(run) }; });
    const forecast = fl.months.map((mo, t) => ({ month: mo, p10: fam(add(fl.stateAtQ(0, t), fl.addAt(mo))), p50: fam(add(fl.stateAtQ(1, t), fl.addAt(mo))), p90: fam(add(fl.stateAtQ(2, t), fl.addAt(mo))), chosen: fam(add(fl.stateAtQ(fl.qi, t), fl.addAt(mo))) }));
    return { points, demandPath, fleet: { observed, forecast, families: ["car", "lev", "depot"] }, quantile: p["demand.quantile"] };
  });

  // E2, E3, E5, E8, E9: planned capacity, after-plan coverage and ceilings, selection-order prefix, per-unit reach and shortfall
  node("impact", ["cap.scenario", "tech.carKw", "demand.weighting", ...capParams], ["trajectory", "planner", "coverage", "corridorGap", "urbanGap", "access", "supply"], (p, tr, pl, cover, g1, g2, acc, sup) => {
    const PEOPLE = peopleFor(p);
    // E2: practical capacity of the planned sites' new car guns at each trajectory point, each site at its unit's demand mix
    const perUnitSites = M.units.map(() => 0); let outside = 0;
    for (const s of pl.sites) { if (s.unit >= 0) perUnitSites[s.unit]++; else outside++; }
    const planned = tr.points.map((pt) => { let c = 0; pt.units.forEach((u, ui) => { c += perUnitSites[ui] * u.cNew; }); c += outside * pt.cNew;
      return { month: pt.month, plannedCapacity: c, withPlan: pt.capacity + c, unitsShortAfter: pt.units.filter((u, ui) => u.resid - perUnitSites[ui] * u.cNew > 1e-9).length }; });
    // E3: after-plan coverage (reached sets are subsets of the gap sets) and the ceiling reachable by all eligible candidates
    const m = pl.measures, urbanTotal = g2.urban.length;
    const ceil = { corridor: new Set(), urban: new Set(), settlement: new Set() };
    cover.forEach((c, i) => { if (pl.ineligible[i] !== null) return; c.corridor.forEach((u) => ceil.corridor.add(u)); c.urban.forEach((u) => ceil.urban.add(u)); c.settlement.forEach((u) => ceil.settlement.add(u)); });
    let ceilKm = 0; for (const u of ceil.corridor) ceilKm += M.S.len[u];
    let ceilPeople = 0; if (M.P.hasPop) for (const u of ceil.settlement) ceilPeople += PEOPLE[u];
    const popTotal = acc.popShare ? acc.popBeyond / acc.popShare : null;
    const coverage = {
      highway: { baseKm: g1.totKm, gapKm: g1.gapKm, closedKm: m.corridorKmClosed, before: g1.compliant, after: (g1.totKm - g1.gapKm + m.corridorKmClosed) / g1.totKm, ceilingKm: ceilKm, ceiling: (g1.totKm - g1.gapKm + ceilKm) / g1.totKm },
      town: { base: urbanTotal, gaps: g2.gaps.length, covered: m.urbanCells, before: urbanTotal ? (urbanTotal - g2.gaps.length) / urbanTotal : null, after: urbanTotal ? (urbanTotal - g2.gaps.length + m.urbanCells) / urbanTotal : null, ceilingCells: ceil.urban.size, ceiling: urbanTotal ? (urbanTotal - g2.gaps.length + ceil.urban.size) / urbanTotal : null },
      people: { base: popTotal, beyond: acc.popBeyond, reached: m.peopleReached, before: acc.popShare === null ? null : 1 - acc.popShare, after: popTotal ? 1 - (acc.popBeyond - m.peopleReached) / popTotal : null, ceilingPeople: M.P.hasPop ? ceilPeople : null, ceiling: popTotal ? 1 - (acc.popBeyond - ceilPeople) / popTotal : null,
        beyondAfterUpperBound: acc.popBeyond === null ? null : acc.popBeyond - m.peopleReached },
      settlements: { base: M.P.n, beyond: acc.n, reached: m.settlementsReached, ceiling: ceil.settlement.size, before: 1 - acc.share, after: (M.P.n - acc.n + m.settlementsReached) / M.P.n },
    };
    // E5: prefix series in the planner's selection order (back-ups first), replaying the coverage sets of the chosen sites
    const cur = { corridor: new Set(), urban: new Set(), settlement: new Set() }; let km = 0, people = 0, cost = 0;
    const prefix = pl.sites.map((s) => { const c = cover[s.i];
      for (const u of c.corridor) if (!cur.corridor.has(u)) { cur.corridor.add(u); km += M.S.len[u]; }
      for (const u of c.urban) cur.urban.add(u);
      for (const u of c.settlement) if (!cur.settlement.has(u)) { cur.settlement.add(u); if (M.P.hasPop) people += PEOPLE[u]; }
      cost += s.cost.public;
      return { rank: s.rank, role: s.role, cost, km, urban: cur.urban.size, settlements: cur.settlement.size, people: M.P.hasPop ? people : null }; });
    // reached settlements (Plan view) and achievement by district unit and by corridor (district budget, Highway view)
    const reached = new Uint8Array(M.P.n); for (const u of cur.settlement) reached[u] = 1;
    const kmByUnit = new Float64Array(M.units.length), kmByCorr = new Float64Array((M.b.corridors || []).length), urbanByUnit = new Int32Array(M.units.length), beyondByUnit = new Int32Array(M.units.length);
    for (const u of cur.corridor) { if (M.S.unit[u] >= 0) kmByUnit[M.S.unit[u]] += M.S.len[u]; kmByCorr[M.S.corr[u]] += M.S.len[u]; }
    for (const ci of cur.urban) { const c = M.cells[ci]; if (c.unit >= 0) urbanByUnit[c.unit]++; }
    for (let i = 0; i < M.P.n; i++) if (acc.under[i] && M.P.unit[i] >= 0) beyondByUnit[M.P.unit[i]]++;
    // E8: per-unit people beyond the threshold and newly reached (deduplicated across sites)
    const reachedByUnit = M.units.map(() => ({ settlements: 0, people: 0 }));
    for (const u of cur.settlement) { const ui = M.P.unit[u]; if (ui >= 0) { reachedByUnit[ui].settlements++; if (M.P.hasPop) reachedByUnit[ui].people += PEOPLE[u]; } }
    // E9: per-unit car shortfall at the selected horizon, before and after the planned sites' new guns
    const hz = tr.points.find((x) => x.month === (p["demand.horizon"])) || tr.points.at(-1);
    const units = M.units.map((u, ui) => { const x = hz.units[ui], after = x.resid - perUnitSites[ui] * x.cNew;
      return { shortfallKwh: Math.max(0, x.resid), extraChargers: x.add, plannedSites: perUnitSites[ui], shortAfterKwh: Math.max(0, after), shortAfterPlan: after > 1e-9,
        peopleBeyond: acc.unitPopBeyond ? acc.unitPopBeyond[ui] : null, peopleReached: M.P.hasPop ? reachedByUnit[ui].people : null, settlementsReached: reachedByUnit[ui].settlements,
        settlementsBeyond: beyondByUnit[ui], kmClosed: kmByUnit[ui], urbanCovered: urbanByUnit[ui] }; });
    return { planned, coverage, prefix, units, horizonMonth: hz.month, reached, kmByCorridor: Array.from(kmByCorr) };
  });

  // ---- D10 result: what the plan does for the chosen section, per direction and per district unit; null = no section chosen
  node("corridorPlan", [], ["scope", "planner", "coverage"], (p, sc, pl, cover) => {
    if (!sc) return null;
    const n = sc.n, closed = new Set(), can = new Set(), kmOf = (u) => M.S.len[u % n];
    cover.forEach((c, i) => { if (pl.ineligible[i] === null) c.section.forEach((u) => can.add(u)); });
    let toClose = null; const closable = can.size;
    const steps = pl.sites.map((s) => { for (const u of cover[s.i].section) closed.add(u); if (toClose === null && closable > 0 && [...can].every((u) => closed.has(u))) toClose = s.rank; return { rank: s.rank, km: [...closed].reduce((t, u) => t + kmOf(u), 0) }; });
    const sum = (set, d) => { let t = 0; for (const u of set) if (Math.floor(u / n) === d) t += kmOf(u); return t; };
    const directions = sc.dirs.map((d) => ({ dir: d, km: sc.len[d], gapKm: sc.gapKm[d], closedKm: sum(closed, d), closableKm: sum(can, d), norm: sc.norm[d], listedDc: sc.listed.filter((s) => s.dc && (s.dir === -1 || s.dir === d)).length }));
    // each road sample belongs to one district unit (or none), so a highway crossing units is split without loss or double counting
    const units = new Map(), row = (u) => { if (!units.has(u)) units.set(u, { ui: u, km: 0, gapKm: 0, closedKm: 0, listedDc: 0, sites: 0, upgrades: 0, cost: 0, escoms: new Set() }); return units.get(u); };
    for (const i of sc.sec) row(M.S.unit[i]).km += M.S.len[i] * sc.dirs.length;
    for (const u of sc.gap.keys()) row(M.S.unit[u % n]).gapKm += kmOf(u);
    for (const u of closed) row(M.S.unit[u % n]).closedKm += kmOf(u);
    for (const s of sc.listed) if (s.dc) row(s.unit).listedDc++;
    for (const s of pl.sites) { const r = row(s.unit); r.sites++; r.cost += s.cost.public; if (s.intervention === "upgrade") r.upgrades++; r.escoms.add(s.context.escom || "no data"); }
    const left = sc.segs.map((g) => ({ ...g })), open = [...sc.gap.keys()].filter((u) => !closed.has(u));
    return { name: sc.name, start: sc.startTown, end: sc.endTown, lengthKm: sc.D, joinedKm: sc.joinedKm, mappedKm: sc.len[0], bothDirections: sc.dirs.length === 2, spacing: sc.spacing, directions, steps, sitesToCloseAll: toClose,
      closableAll: closable > 0 && closable === sc.gap.size, openKm: open.reduce((t, u) => t + kmOf(u), 0), open, segs: left, units: [...units.values()].sort((a, b) => b.km - a.km).map((u) => ({ ...u, escoms: [...u.escoms] })),
      listed: sc.listed, norm: sc.norm.reduce((a, b) => a + b, 0), unclearSide: pl.sites.filter((s) => s.corridorDir === -1).length, controlledSites: pl.sites.filter((s) => s.corridorControlled).length,
      controlledKm: sc.sec.reduce((t, i) => t + (M.motorway.has(i) ? M.S.len[i] : 0), 0), publicCost: pl.sites.reduce((t, s) => t + s.cost.public, 0) };
  });

  // public API ---------------------------------------------------------
  function run(params) {
    trace = [];
    const t0 = (globalThis.performance || Date).now();
    const out = {};
    for (const n of ["supply", "corridorGap", "urbanGap", "carDist", "access", "fleet", "factors", "statewide", "units", "shortage", "costs", "demandUnits", "coverage", "planner", "trajectory", "impact", "scope", "corridorPlan"]) out[n] = get(n, params);
    out.unitEcon = M.unitEcon; // parameter-independent context (S69)
    return { out, trace: trace.slice(), ms: Math.round(((globalThis.performance || Date).now() - t0) * 10) / 10 };
  }
  return { M, PARAMS, run, defaults: () => defaultParams(PARAMS), nodes: Object.keys(nodes), clearCache: () => cache.clear(),
    graph: Object.fromEntries(Object.entries(nodes).map(([k, v]) => [k, { params: v.paramIds, deps: v.deps }])) };
}

// Binary min-heap (heapq equivalent for the planner's (ratio, id) ordering)
class Heap {
  constructor(cmp) { this.a = []; this.cmp = cmp; }
  get size() { return this.a.length; }
  push(x) { const a = this.a; a.push(x); let i = a.length - 1; while (i > 0) { const p = (i - 1) >> 1; if (this.cmp(a[i], a[p]) >= 0) break; [a[i], a[p]] = [a[p], a[i]]; i = p; } }
  pop() {
    const a = this.a, top = a[0], last = a.pop();
    if (a.length) { a[0] = last; let i = 0; for (;;) { const l = 2 * i + 1, r = l + 1; let m = i;
      if (l < a.length && this.cmp(a[l], a[m]) < 0) m = l; if (r < a.length && this.cmp(a[r], a[m]) < 0) m = r;
      if (m === i) break; [a[i], a[m]] = [a[m], a[i]]; i = m; } }
    return top;
  }
}

// ------------------------------------------------------------------ summaries and diffs
/** Two plans are comparable site by site only when both cover the same highway section and district units, or both the whole state. */
export function sameScope(a, b) { const k = (o) => [...o.planner.area].sort().join() + "@" + (o.planner.town || "") + (o.corridorPlan ? [o.corridorPlan.name, ...[o.corridorPlan.start, o.corridorPlan.end].sort()].join("|") : "state"); return k(a) === k(b); }
export function kpis(out) {
  const sw = out.statewide, pl = out.planner, U = out.shortage.rows;
  const count = (f, pred) => U.filter((r) => pred(r.state[f].state)).length;
  return {
    horizonFleet: out.fleet.horizonFleet.reduce((a, b) => a + b, 0),
    demandCarKwh: sw.horizon.car.demand, demandLevKwh: sw.horizon.lev.demand,
    capacityCarKwh: sw.horizon.car.capacity, capacityLevKwh: sw.horizon.lev.capacity,
    bandCar: sw.horizon.car.measures ? sw.horizon.car.measures.band : null, bandLev: sw.horizon.lev.measures ? sw.horizon.lev.measures.band : null,
    energyCar: sw.energyCar, energyCarStatewideNet: sw.horizon.car.additional, energyLev: sw.horizon.lev.additional,
    normSites: sw.norm, requirement: sw.requirement, binding: sw.binding,
    corridorGapKm: out.corridorGap.gapKm, corridorCompliance: out.corridorGap.compliant, urbanGapCells: out.urbanGap.gaps.length,
    accessShare: out.access.share, sitesSupply: out.supply.pub.length, peopleBeyond: out.access.popBeyond,
    criticalUnits: count("car", (s) => s === "Critical shortage" || s === "Existing shortage" || s === "Imminent risk"),
    unknownUnits: count("car", (s) => s.startsWith("Unknown")),
    shortNowCar: U.filter((r) => r.shortage.car.byScenario.central.startsWith("already")).length,
    sitesPlanned: pl.measures.sites, publicCost: pl.totalPublic, corridorShareClosed: pl.measures.corridorShare,
    settlementsReached: pl.measures.settlementsReached, peopleReached: pl.measures.peopleReached, objective: pl.objective, verifySites: pl.verification.sites, redundancySites: pl.redundancy.count,
  };
}

export function diffOutputs(a, b) {
  // which outputs moved between two runs (b relative to a): numeric KPIs, unit states, shortage dates, selected sites
  const ka = kpis(a), kb = kpis(b), moved = [];
  for (const k of Object.keys(ka)) if (ka[k] !== kb[k] && !(typeof ka[k] === "number" && Math.abs(ka[k] - kb[k]) < 1e-9)) moved.push({ key: k, from: ka[k], to: kb[k] });
  const units = [];
  a.shortage.rows.forEach((r, i) => {
    const s = b.shortage.rows[i], ch = [];
    if (r.state.car.state !== s.state.car.state) ch.push(`car state ${r.state.car.state} → ${s.state.car.state}`);
    if (r.state.lev.state !== s.state.lev.state) ch.push(`LEV state ${r.state.lev.state} → ${s.state.lev.state}`);
    if (r.capGap.car !== s.capGap.car) ch.push(`car capacity gap ${r.capGap.car} → ${s.capGap.car}`);
    if (r.shortage.car.byScenario.central !== s.shortage.car.byScenario.central) ch.push(`car shortage ${r.shortage.car.byScenario.central} → ${s.shortage.car.byScenario.central}`);
    if (r.shortage.car.decision !== s.shortage.car.decision) ch.push(`decision ${r.shortage.car.decision ?? "none"} → ${s.shortage.car.decision ?? "none"}`);
    const pa = a.planner.perUnit[i].sites, pb = b.planner.perUnit[i].sites; if (pa !== pb) ch.push(`planned sites ${pa} → ${pb}`);
    if (ch.length) units.push({ unit: r.key, name: r.name, changes: ch });
  });
  const added = [...b.planner.chosenIds].filter((x) => !a.planner.chosenIds.has(x)), dropped = [...a.planner.chosenIds].filter((x) => !b.planner.chosenIds.has(x));
  const inter = [...b.planner.chosenIds].filter((x) => a.planner.chosenIds.has(x)).length, union = new Set([...a.planner.chosenIds, ...b.planner.chosenIds]).size;
  return { kpis: moved, units, sites: { added, dropped, jaccard: union ? inter / union : 1 } };
}
