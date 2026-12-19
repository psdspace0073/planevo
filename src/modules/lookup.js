// INTELLIGENCE LOOKUP (a Scenario Workspace view, beside Compare mode, Saved plans and History).
// A read-only dashboard of the current recorded state. Hierarchy (geography selector, categories A-J, the nested groups of G,
// metric options and their output types) = mermaid-diagram (3).png; data audit = LOOKUP_DATA_INTEGRATION_GAPS.md.
// It reads the workspace's BASELINE engine run (default settings, computed once at start-up) and the bundle, plus the re-packed
// tables in outputs/lookup/lookup_layers.json. It never reads or writes the scenario being edited, never runs the engine and
// never calls setParam, so a change of budget, sites or assumptions cannot change what it shows.
// The only arithmetic here is presentation: counting, summing and dividing records that fall inside the chosen geography.
import { createScenarioMap, valueSpec, TOK } from "./scenario-map.js";
import { createTip } from "./impact-tiles.js";
import { Grid, cellCentre, haversine, inTown, project } from "../engine/engine-core.js";
import { escomAreas } from "../engine/simple-view.js";
import { dbFetch } from "../data-store.js";

const LAYERS_URL = "outputs/lookup/lookup_layers.json", OBS_URL = "outputs/web/observed_demand.json", COUNTS_URL = "outputs/web/charger_counts.json";
const NS = "http://www.w3.org/2000/svg";
const ok = (v) => v !== null && v !== undefined && Number.isFinite(v);
const fmt = (v, d = 0) => (ok(v) ? v.toLocaleString("en-IN", { maximumFractionDigits: d, minimumFractionDigits: d }) : "—");
const pct = (v, d = 1) => (ok(v) ? `${fmt(100 * v, d)}%` : "—");
const sum = (a, f = (x) => x) => a.reduce((s, x) => s + (f(x) || 0), 0);
const svg = (tag, attrs = {}, text) => { const e = document.createElementNS(NS, tag); for (const [k, v] of Object.entries(attrs)) if (v !== undefined && v !== null) e.setAttribute(k, v); if (text !== undefined) e.textContent = text; return e; };
const boxOf = (rings) => { const b = [Infinity, Infinity, -Infinity, -Infinity]; for (const r of rings) for (const [x, y] of r) { b[0] = Math.min(b[0], x); b[1] = Math.min(b[1], y); b[2] = Math.max(b[2], x); b[3] = Math.max(b[3], y); } return b; };
const ringsArea = (rings) => rings.reduce((a, r) => { let s = 0; for (let i = 0, j = r.length - 1; i < r.length; j = i++) { const [x1, y1] = project(r[j][1], r[j][0]), [x2, y2] = project(r[i][1], r[i][0]); s += x1 * y2 - x2 * y1; } return a + Math.abs(s) / 2; }, 0);
const centre = (b) => [(b[1] + b[3]) / 2, (b[0] + b[2]) / 2];

// ---------------- the hierarchy (mermaid-diagram (3).png): category > [group >] metric, with the diagram's output types
const O = { N: "NUMBER", T: "TABLE", G: "GRAPH", M: "MAP" };
const m = (id, label, outs) => ({ id, label, outs: outs.split("").map((c) => O[c]) });
export const CATEGORIES = [
  { id: "A", label: "Charging Infrastructure", metrics: [m("a1", "Number of charging locations", "N"), m("a2", "Operator-wise distribution", "MT"), m("a3", "Public charging supply", "NT"), m("a4", "Number of charging points", "N"),
    m("a5", "Source-wise distribution", "T"), m("a6", "Power rating distribution", "MT"), m("a7", "Connector distribution", "T"), m("a8", "Infrastructure concentration", "M")] },
  { id: "B", label: "EV Population & Registrations", metrics: [m("b1", "New EV registrations", "NG"), m("b2", "Total registered EVs", "N"), m("b3", "EV population distribution", "M"), m("b4", "EV share by vehicle category", "G"),
    m("b5", "EVs by vehicle category", "TG"), m("b6", "Historical registrations", "G"), m("b7", "Registration growth", "G")] },
  { id: "C", label: "Current Charging Demand", metrics: [m("c1", "Estimated public charging demand", "N"), m("c2", "Estimated current charging demand", "N"), m("c3", "Demand relative to existing supply", "G"),
    m("c4", "Demand by vehicle category", "TG"), m("c5", "Demand concentration", "M"), m("c6", "EV-to-charger ratio", "NT")] },
  { id: "D", label: "Infrastructure Gap & Shortage", metrics: [m("d1", "Population outside charger access", "NT"), m("d2", "Current infrastructure deficit / surplus", "N"), m("d3", "Urban charging gaps", "MT"),
    m("d4", "EV-to-public-charger ratio", "NT"), m("d5", "Areas without nearby chargers", "M"), m("d6", "Infrastructure redundancy", "M"), m("d7", "Settlements outside charger access", "TM"),
    m("d8", "Highway charging gaps", "MT"), m("d9", "Single-point-of-failure locations", "MT")] },
  { id: "E", label: "Geographic Coverage & Accessibility", metrics: [m("e1", "Settlements covered", "NTM"), m("e2", "Population within access distance", "NT"), m("e3", "Coverage by charger type", "MT"),
    m("e4", "Population outside access distance", "NT"), m("e5", "Settlements not covered", "NTM"), m("e6", "Geographic area within access distance", "NM")] },
  { id: "F", label: "Electricity & Grid Data", metrics: [m("f1", "BESCOM transformer data", "MT"), m("f2", "Substations in selected region", "MN"), m("f3", "Recorded grid constraints", "MT"),
    m("f4", "Substations near charging locations", "MT"), m("f5", "Nearby 11 kV cable infrastructure", "MT"), m("f6", "Grid infrastructure around chargers", "MT")] },
  { id: "G", label: "Additional Urban & Area Statistics", groups: [
    { id: "G1", label: "Land Use & Distribution", metrics: [m("g11", "Residential land share", "NM"), m("g12", "Industrial land share", "NM"), m("g13", "Vacant land share", "NM"), m("g14", "Institutional land share", "NM"), m("g15", "Commercial land share", "NM")] },
    { id: "G2", label: "Population & Settlement Profile", metrics: [m("g21", "Total population", "NT"), m("g22", "Households", "NT"), m("g23", "Settlement count", "NT"), m("g24", "Population growth", "G")] },
    { id: "G3", label: "Commercial & Retail Activity", metrics: [m("g31", "Retail establishments", "NT"), m("g32", "Number of malls", "NT"), m("g33", "Shopping centres", "NM"), m("g34", "Commercial area", "NM"), m("g35", "Mall density per area / population", "NM")] },
    { id: "G4", label: "Urbanisation & Built Environment", metrics: [m("g41", "Urban population", "NT"), m("g42", "Urban population share", "NG"), m("g43", "Population density", "M"), m("g44", "Built-up area", "NM"), m("g45", "Built-up area share", "N"), m("g46", "Built-up area trend", "G")] },
    { id: "G5", label: "Public & Civic Amenities", metrics: [m("g51", "Educational institutions", "NM"), m("g52", "Public facility density", "M"), m("g53", "Hospitals and healthcare facilities", "NM"), m("g54", "Parks and recreation spaces", "NM"), m("g55", "Government offices", "NM"), m("g56", "Sports and entertainment facilities", "NM")] }] },
  { id: "H", label: "Mobility & Activity Centres", metrics: [m("h1", "Metro stations", "MN"), m("h2", "Bus terminals and depots", "MN"), m("h3", "Distance to nearest transport hub", "NT"), m("h4", "Railway stations", "MN"), m("h5", "Airports", "MN"), m("h6", "Major transport hubs", "MN")] },
  { id: "I", label: "Employment & Employment Activity", metrics: [m("i1", "Employment concentration", "M"), m("i2", "Office and business centres", "MN"), m("i3", "Employment centres", "MN"), m("i4", "Estimated employment", "NT")] },
  { id: "J", label: "Charger Financials", metrics: [m("j1", "Cost per charger / charging point", "N"), m("j2", "Recorded charger equipment costs", "NT"), m("j3", "Recorded operating and maintenance costs", "NT"), m("j4", "Subsidy sanctioned / released", "NT"),
    m("j5", "Installation and civil-work costs", "NT"), m("j6", "Recorded public and private investment", "NT"), m("j7", "Cost per kW", "N"), m("j8", "Operator-wise charging tariffs", "T"), m("j9", "Recorded charging revenue", "NT")] },
];
export const GEO_TYPES = [["district", "District"], ["town", "Town"], ["estate", "Industrial estate"], ["discom", "Electricity distribution company (BESCOM / MESCOM / HESCOM / GESCOM / CESC)"], ["corridor", "Highway or corridor"], ["custom", "Custom map area"]];
export const allMetrics = () => CATEGORIES.flatMap((c) => (c.groups ? c.groups.flatMap((g) => g.metrics) : c.metrics));

export function createLookup({ el, M, out, params, bundle }) {
  let open = false, L = null, OBS = null, COUNTS = null, loading = null, map = null;
  const st = { geoType: "district", geoKey: "1", custom: null, radius: 10, cat: null, group: null, metric: null };
  const root = el("section", { class: "lk", "data-lookup": "", hidden: true, role: "dialog", "aria-modal": "false", "aria-label": "Intelligence Lookup", tabindex: "-1" });
  const tipHost = el("div", { class: "lk-tiphost" }); const tip = createTip(tipHost);

  // ---------------- geography
  const D = M.b.districts.map((d) => ({ ...d, shape: { rings: d.rings, box: boxOf(d.rings) } }));
  const unitShapes = M.units.map((_, ui) => D.filter((d) => d.unit === ui).map((d) => d.shape));
  const inUnits = (units, lat, lon) => units.some((ui) => unitShapes[ui].some((s) => inTown(s, lat, lon)));
  const AREAS = (() => { const a = escomAreas(M), o = {}; for (const k of ["BESCOM", "MESCOM", "HESCOM", "GESCOM"]) if (a[k]) o[k] = a[k].units.map((u) => M.unitIndex.get(u));
    const taken = new Set(Object.values(o).flat()); o.CESC = M.units.map((_, i) => i).filter((i) => !taken.has(i)); return o; })(); // CESC: the five district units no K-GIS section reaches
  const ESTATES = (() => { const m2 = new Map(); for (const r of (M.b.phase1_layers || {}).kiadb?.rows || []) { const t = m2.get(r[0]) || { name: r[0], rings: [] }; t.rings.push(...r.at(-1)); m2.set(r[0], t); } for (const t of m2.values()) t.box = boxOf(t.rings); return m2; })();
  const CORR = (M.b.corridors || []).map((name, ci) => ({ name, ci, km: out.corridorGap.byCorridor[ci].totKm })).filter((c) => c.km > 0).sort((a, b) => a.name.localeCompare(b.name, "en", { numeric: true }));
  const BUF = M.cfg.norms.corridor_buffer_km.value;
  const items = (type) => type === "district" ? M.units.map((u, i) => [String(i), u.name]).sort((a, b) => a[1].localeCompare(b[1]))
    : type === "town" ? [...M.towns.values()].map((t) => [t.name, `${t.name}${t.type ? ` (${t.type})` : ""}`]).sort((a, b) => a[1].localeCompare(b[1]))
    : type === "estate" ? [...ESTATES.keys()].sort().map((k) => [k, k]) : type === "discom" ? Object.keys(AREAS).map((k) => [k, k])
    : type === "corridor" ? CORR.map((c) => [String(c.ci), `${c.name.replaceAll(",", " / ")} (${fmt(c.km)} km mapped)`]) : [];
  const unitName = (ui) => M.units[ui].name;
  const unitOfPoint = (lat, lon) => { const d = D.find((x) => inTown(x.shape, lat, lon)); return d ? d.unit : -1; };

  function geoFor() {
    const { geoType: t, geoKey: k } = st;
    const unitGeo = (label, units, subs) => ({ t, label, units, has: (lat, lon, u) => (u !== undefined && u !== null && u >= 0 ? units.includes(u) : inUnits(units, lat, lon)),
      subs, area: sum(units.flatMap((ui) => unitShapes[ui]), (s) => ringsArea(s.rings)), rings: units.flatMap((ui) => unitShapes[ui].flatMap((s) => s.rings)), census: D.filter((d) => units.includes(d.unit)).map((d) => d.census_code) });
    if (t === "district") { const ui = +k, ds = D.filter((d) => d.unit === ui);
      return unitGeo(`${unitName(ui)} (district unit)`, [ui], ds.length > 1 ? ds.map((d) => ({ label: `${d.name} (Census 2011 district)`, census: [d.census_code], has: (lat, lon) => inTown(d.shape, lat, lon) })) : []); }
    if (t === "discom") { const units = AREAS[k] || [];
      return unitGeo(`${k} area (by district unit)`, units, units.map((ui) => ({ label: unitName(ui), units: [ui], census: D.filter((d) => d.unit === ui).map((d) => d.census_code), has: (lat, lon, u) => (u !== undefined && u >= 0 ? u === ui : inUnits([ui], lat, lon)) }))); }
    if (t === "town" || t === "estate") { const s = t === "town" ? M.towns.get(k) : ESTATES.get(k); if (!s) return null; const [la, lo] = centre(s.box);
      return { t, label: `${s.name} (${t === "town" ? `urban local body${s.type ? `, ${s.type}` : ""}` : "KIADB industrial estate"})`, has: (lat, lon) => inTown(s, lat, lon), subs: [], area: ringsArea(s.rings), rings: s.rings, key: s.name, inUnit: unitOfPoint(la, lo) }; }
    if (t === "corridor") { const ci = +k, c = CORR.find((x) => x.ci === ci); if (!c) return null;
      const ids = []; for (let i = 0; i < M.S.n; i++) if (M.S.corr[i] === ci) ids.push(i);
      const g = new Grid(M.S.lat, M.S.lon, ids, 5), units = [...new Set(ids.map((i) => M.S.unit[i]).filter((u) => u >= 0))];
      const has = (lat, lon) => g.any(lat, lon, BUF);
      return { t, label: `${c.name.replaceAll(",", " / ")} (within ${BUF} km of the mapped road)`, ci, samples: ids, has, area: null, rings: null, unitsCrossed: units,
        subs: units.length > 1 ? units.map((ui) => ({ label: unitName(ui), has: (lat, lon, u) => has(lat, lon) && (u !== undefined && u >= 0 ? u === ui : inUnits([ui], lat, lon)), sampleUnit: ui })) : [] }; }
    if (t === "custom") { if (!st.custom) return { t, label: "Custom map area (not set)", empty: true, has: () => false, subs: [] }; const { lat, lon } = st.custom, r = st.radius;
      return { t, label: `Circle of ${r} km around ${lat.toFixed(4)}, ${lon.toFixed(4)}`, has: (la, lo) => haversine(lat, lon, la, lo) <= r, subs: [], area: Math.PI * r * r, circle: { lat, lon, km: r }, inUnit: unitOfPoint(lat, lon) }; }
    return null;
  }
  // members of the geography: listed sites use the bundle's own corridor link (as the engine does); everything else by location
  const siteIn = (g, s) => (g.ci !== undefined ? s.corridors.has(g.ci) : g.has(s.lat, s.lon, s.unit));
  const memo = new Map();
  const cached = (g, key, fn) => { const k = `${st.geoType}|${st.geoKey}|${st.custom ? `${st.custom.lat},${st.custom.lon},${st.radius}` : ""}|${key}`; if (!memo.has(k)) { if (memo.size > 400) memo.clear(); memo.set(k, fn()); } return memo.get(k); };
  const sites = (g) => cached(g, "sites", () => out.supply.all.filter((s) => siteIn(g, s)));
  const settl = (g) => cached(g, "settl", () => { const r = []; for (let i = 0; i < M.P.n; i++) if (g.units ? g.units.includes(M.P.unit[i]) : g.has(M.P.lat[i], M.P.lon[i])) r.push(i); return r; });
  const ptsIn = (g, key, rows, ll) => cached(g, key, () => rows.filter((r) => { const [la, lo] = ll(r); return g.has(la, lo); }));
  const subOf = (g, la, lo, u) => g.subs.findIndex((sb) => sb.has(la, lo, u));
  const amen = (g, group) => { const types = L.amenities.groups[group].map((t) => L.amenities.types.indexOf(t)); return ptsIn(g, `am-${group}`, L.amenities.rows.filter((r) => types.includes(r[2])), (r) => [r[0], r[1]]); };
  const comm = (g, types) => ptsIn(g, `cm-${types}`, L.commercial.rows.filter((r) => types.includes(L.commercial.types[r[2]])), (r) => [r[0], r[1]]);
  const prem = (g, kinds) => ptsIn(g, `pr-${kinds}`, (M.b.phase1_layers.public_premises?.rows || []).filter((r) => kinds.includes(r[3])), (r) => [r[1], r[2]]);
  const kptcl = (g) => ptsIn(g, "kptcl", M.b.phase1_layers.kptcl.rows, (r) => [r[0], r[1]]);
  const thr = params["access.threshold"], detour = params["access.detour"];
  const reach = `within ${thr} km road-equivalent (straight line × ${detour}) of a listed car-capable site`;

  // ---------------- result helpers
  const ONLY_UNITS = (what) => ({ none: `${what} Choose a District or an Electricity distribution company to see it.` });
  const needUnits = (g, what) => (!g.units ? ONLY_UNITS(what) : null);
  const RTO_NOTE = "Registrations are recorded by the registering office (RTO), and an office's area is not a town, estate, corridor or drawn area. They are summed to district units through the verified RTO-to-district crosswalk; they are never split across smaller areas.";
  const DEMAND_NOTE = "Charging demand is estimated where vehicles are registered (district unit), not where they charge, so it is not divided among towns, estates, corridors or drawn areas.";
  // one value per subdivision plus the total; a single number when the data has no smaller areas for this geography
  function breakdown(g, label, unit, total, perSub, d = 0) {
    const kpis = [{ label, value: `${fmt(total, d)}${unit ? ` ${unit}` : ""}` }];
    if (!g.subs.length || !perSub) return { kpis };
    const rows = g.subs.map((sb, i) => [sb.label, fmt(perSub[i], d)]);
    return { kpis, table: { cols: ["Area", `${label}${unit ? ` (${unit})` : ""}`], rows: [...rows, ["Total", fmt(total, d)]], total: true } };
  }
  const countBy = (g, list, ll) => g.subs.map((sb, i) => list.filter((x) => { const [la, lo, u] = ll(x); return subOf(g, la, lo, u) === i; }).length);
  const ptStyle = (c, round = true) => ({ color: c, round });
  const P = (lat, lon, color, lines, extra = {}) => ({ lat, lon, color, lines, ...extra });
  const siteLines = (s) => [`${s.id}`, `${s.access.replace("_", " ")} · grade ${s.grade} (A two or more lists, B BEE only, C OCM/OSM only)`, `${s.life}`];
  const unitVals = (fn) => M.units.map((_, ui) => fn(ui));
  const unitsOf = (g) => g.units || [];
  const segLabel = { two_wheeler: "Two-wheelers (private)", two_wheeler_hire: "Two-wheelers (hire)", e_auto: "E-autos", e_rickshaw: "E-rickshaws", three_wheeler_goods: "Three-wheeler goods", car_private: "Cars (private)", car_cab: "Cars (cab)", bus: "Buses", goods: "Goods vehicles", other: "Other" };
  const SRC = {
    supply: `Engine supply stage: BEE list to ${M.b.as_of.bee_list_through}, OCM ${M.b.as_of.ocm_snapshot}, OSM ${M.b.as_of.osm_extract}, matched within 100 m`,
    vahan: `VAHAN registrations (S26/S29) through ${M.b.as_of.registrations_through}, RTO level, summed to district units`,
    pop: "WorldPop 2025 (S37, 100 m) placed within Census 2011 district totals; people assigned to the nearest OSM settlement within 10 km",
    osm: `OpenStreetMap (S23 extract ${M.b.as_of.osm_extract})`, kgis: "K-GIS layers (S67/S68/S69)", census: "Census 2011 (S09, Primary Census Abstract by district)", ghsl: "GHSL R2023A non-residential built-up surface (S69), 2 km display grid",
    econ: "Economic Survey of Karnataka 2025-26 (S69): Udyam MSME units and employment to Dec 2025", engine: `Engine baseline run at default settings (config ${M.b.provenance.config_sha256.slice(0, 10)})`,
  };

  // ---------------- metrics (each returns a result, or { none } with the plain reason when the data cannot answer it here)
  const RUN = {
    a1(g) { const S = sites(g), pub = S.filter((s) => s.access === "public_listed").length;
      return { kind: "observed", period: `Lists to ${M.b.as_of.bee_list_through} (BEE), ${M.b.as_of.ocm_snapshot} (OCM)`, source: SRC.supply, ...breakdown(g, "Listed charging locations", "", S.length, countBy(g, S, (s) => [s.lat, s.lon, s.unit])),
        extra: [{ label: "Public access", value: fmt(pub) }, { label: "Restricted access", value: fmt(S.length - pub) }],
        notes: ["A location is a distinct place after matching the BEE, OCM and OSM lists within 100 m. Listed is not confirmed operational: no list records operating status per site."] }; },
    a2(g) { const S = sites(g), by = new Map(); let none = 0;
      for (const s of S) { const b = L.bee_sites.sites[s.id]; if (!b || !b[0].length) { none++; continue; } for (const o of b[0]) { const n = L.bee_sites.operators[o]; by.set(n, (by.get(n) || 0) + 1); } }
      const rows = [...by].sort((a, b) => b[1] - a[1]);
      return { kind: "observed", period: `BEE list to ${M.b.as_of.bee_list_through}`, source: L.bee_sites.source, chart: { kind: "bar", title: "Listed locations by operator (BEE list)", unit: "locations", rows: rows.slice(0, 15).map(([l, v]) => ({ label: l, value: v })) },
        table: { cols: ["Operator (as written in the BEE list)", "Locations"], rows: [...rows.map(([l, v]) => [l, fmt(v)]), ["No operator in the BEE list (OCM/OSM only)", fmt(none)]] },
        map: { layers: {}, points: S.map((s) => { const b = L.bee_sites.sites[s.id], op = b && b[0].length ? L.bee_sites.operators[b[0][0]] : null; return P(s.lat, s.lon, op ? TOK.cobalt600 : TOK.slate300, [op || "No BEE operator", ...siteLines(s)]); }),
          legend: [[TOK.cobalt600, "Location with a BEE operator (name on hover)"], [TOK.slate300, "No operator recorded (OCM/OSM only)"]] },
        notes: ["Operator names are only in the BEE list; OCM and OSM-only locations have none here. A location shared by several operators counts once for each."] }; },
    a3(g) { const S = sites(g).filter((s) => s.access === "public_listed"); const cls = ["ac_car", "dc_car", "car_untyped", "legacy_dc", "lev", "unknown"], lab = { ac_car: "Car AC", dc_car: "Car DC", car_untyped: "Car, type not stated", legacy_dc: "Legacy DC (Bharat DC-001)", lev: "Light EV (2W/3W)", unknown: "Unknown class" };
      const rows = cls.map((k) => { const n = sum(S, (s) => (s.ch[k] > 0 ? s.ch[k] : 0)), kw = sum(S, (s) => (s.ch[k] > 0 && s.rkw[k] ? s.ch[k] * s.rkw[k] : 0)), unc = S.filter((s) => s.ch[k] === -1).length; return [lab[k], n, kw, unc]; });
      const cap = g.units ? sum(g.units, (ui) => out.shortage.rows[ui].caps.central.car + out.shortage.rows[ui].caps.central.lev) : null;
      return { kind: "observed", period: `Lists to ${M.b.as_of.bee_list_through}`, source: SRC.supply,
        kpis: [{ label: "Public listed chargers (counted)", value: fmt(sum(rows, (r) => r[1])) }, { label: "Listed rating total", value: `${fmt(sum(rows, (r) => r[2]))}`, sub: "sum of BEE rating values (no stated unit; read as kW by the engine)" },
          ...(cap !== null ? [{ label: "Practical capacity (modelled)", value: `${fmt(cap)} kWh/day`, sub: "engine layered capacity model, central listing scenario" }] : [])],
        table: { cols: ["Charger class", "Chargers", "Rating total", "Sites with the class but no count"], rows: rows.map((r) => [r[0], fmt(r[1]), fmt(r[2]), fmt(r[3])]) },
        notes: ["Chargers listed with public access; ratings come from the BEE list and have no stated unit.", "Practical capacity is modelled (availability, hours and service standard are assumptions or survey values) and exists only for district units."] }; },
    a4(g) { const S = sites(g), n = (s) => sum(Object.values(s.ch), (v) => (v > 0 ? v : 0));
      return { kind: "observed", period: `Lists to ${M.b.as_of.bee_list_through}`, source: SRC.supply, ...breakdown(g, "Listed charging points (chargers)", "", sum(S, n), g.subs.map((_, i) => sum(S.filter((s) => subOf(g, s.lat, s.lon, s.unit) === i), n))),
        extra: [{ label: "Locations with a class but no count", value: fmt(S.filter((s) => Object.values(s.ch).some((v) => v === -1)).length) }], notes: ["One BEE row is one charger entry; OCM/OSM records add chargers only where they give a count. Listed, not confirmed operational."] }; },
    a5(g) { const S = sites(g), rows = [["A: in two or more lists", S.filter((s) => s.grade === "A").length], ["B: BEE list only", S.filter((s) => s.grade === "B").length], ["C: OCM or OSM only", S.filter((s) => s.grade === "C").length], ["Officer-added or other", S.filter((s) => !"ABC".includes(s.grade)).length]].filter((r) => r[1]);
      return { kind: "observed", period: `BEE ${M.b.as_of.bee_list_through} · OCM ${M.b.as_of.ocm_snapshot} · OSM ${M.b.as_of.osm_extract}`, source: SRC.supply, table: { cols: ["Evidence grade (lists the location appears in)", "Locations", "Share"], rows: [...rows.map(([l, v]) => [l, fmt(v), pct(v / Math.max(1, S.length))]), ["Total", fmt(S.length), "100%"]], total: true },
        notes: ["BEE = Bureau of Energy Efficiency public charger list; OCM = Open Charge Map; OSM = OpenStreetMap. Appearing in more lists is stronger evidence that a site exists, not that it works."] }; },
    a6(g) { const S = sites(g), band = (v) => (v < 7.5 ? "under 7.5" : v < 22.5 ? "7.5–22" : v < 50 ? "22.5–49" : v < 100 ? "50–99" : "100 and above"), by = new Map(), order = ["under 7.5", "7.5–22", "22.5–49", "50–99", "100 and above"];
      let none = 0; const top = (s) => Math.max(0, ...Object.values(s.rkw).filter(ok));
      for (const s of S) { const t = top(s); if (!t) { none++; continue; } by.set(band(t), (by.get(band(t)) || 0) + 1); }
      const col = { "under 7.5": TOK.cobalt200, "7.5–22": TOK.cobalt300, "22.5–49": TOK.cobalt600, "50–99": TOK.cobalt800, "100 and above": TOK.navy };
      return { kind: "observed", period: `BEE list to ${M.b.as_of.bee_list_through}`, source: SRC.supply, chart: { kind: "bar", title: "Locations by highest listed rating value", unit: "locations", rows: order.map((k) => ({ label: k, value: by.get(k) || 0 })) },
        table: { cols: ["Highest rating value at the location", "Locations"], rows: [...order.map((k) => [k, fmt(by.get(k) || 0)]), ["No rating listed", fmt(none)]] },
        map: { layers: {}, points: S.filter((s) => top(s)).map((s) => P(s.lat, s.lon, col[band(top(s))], [`Highest rating value ${fmt(top(s), 1)}`, ...siteLines(s)])), legend: order.map((k) => [col[k], `Highest rating ${k}`]) },
        notes: ["Rating values come from the BEE list, which states no unit; the engine reads them as kW where they fall in a connector standard's range. Not a measured power output."] }; },
    a7(g) { const S = sites(g), by = new Map(); let n = 0;
      for (const s of S) { const b = L.bee_sites.sites[s.id]; if (!b) continue; n++; for (const [k, v] of Object.entries(b[1])) { const nm = L.bee_sites.standards[k]; by.set(nm, (by.get(nm) || 0) + v); } }
      const rows = [...by].sort((a, b) => b[1] - a[1]);
      return { kind: "observed", period: `BEE list to ${M.b.as_of.bee_list_through}`, source: L.bee_sites.source, table: { cols: ["Charger standard (as written in the BEE list)", "Charger entries", "Share"], rows: rows.map(([l, v]) => [l, fmt(v), pct(v / Math.max(1, sum(rows, (r) => r[1])))]) },
        notes: [`From ${fmt(n)} BEE-listed locations in this area. OCM/OSM-only locations carry no standard here. Spelling variants (e.g. "CHAdeMO" and "CHAdeMo") are kept as written.`] }; },
    a8(g) { const S = sites(g); const per = g.area ? S.length / g.area : null;
      return { kind: "derived", period: `Lists to ${M.b.as_of.bee_list_through}`, source: SRC.supply, kpis: per !== null ? [{ label: "Listed locations per 100 km²", value: fmt(100 * per, 1) }] : [],
        map: { layers: { chargers: true }, unit: { values: unitVals((ui) => { const p = out.access.unitPop[ui]; return p ? (1e5 * out.supply.all.filter((s) => s.unit === ui).length) / p : null; }), label: "Listed charging locations per 1 lakh people (WorldPop estimate)", d: 1 } },
        notes: ["Unit colours: listed locations per 1 lakh people by district unit. Points: listed locations (clustered when zoomed out)."] }; },

    b1(g) { const no = needUnits(g, RTO_NOTE); if (no) return no; const U = g.units, rows = U.map((ui) => out.shortage.rows[ui].last12);
      const yr = annual(U), full = yr.filter((y) => y.full);
      return { kind: "recorded", period: `12 months to ${M.b.as_of.registrations_through}`, source: SRC.vahan, ...breakdown({ subs: g.t === "discom" ? g.subs : [] }, "New EV registrations, last 12 months", "", sum(rows), g.t === "discom" ? rows : null),
        chart: { kind: "bar", title: "New battery-EV registrations per year (published RTO values summed)", unit: "registrations", rows: yr.map((y) => ({ label: `${y.year}${y.full ? "" : " (partial)"}`, value: y.n })) },
        notes: [RTO_NOTE, "Battery EVs = Electric(BOV) + Pure EV; hybrids excluded. RTO-months not published in VAHAN stay blank, not zero.", ...(full.length ? [] : ["No full calendar year in range."])] }; },
    b2(g) { const no = needUnits(g, RTO_NOTE); if (no) return no; const tot = (ui) => sum(M.units[ui].cumulative_by_segment) + sum(M.units[ui].pre2022_by_segment);
      return { kind: "recorded", period: `Registered 2003 to ${M.b.as_of.registrations_through}`, source: SRC.vahan, ...breakdown({ subs: g.t === "discom" ? g.subs : [] }, "Battery EVs registered (cumulative)", "", sum(g.units, tot), g.t === "discom" ? g.units.map(tot) : null),
        notes: ["Cumulative registrations since 2003 with no deregistration data, so retired vehicles are still counted: this is registered stock, not vehicles on the road.", RTO_NOTE] }; },
    b3() { return { kind: "recorded", period: `Registered to ${M.b.as_of.registrations_through}`, source: SRC.vahan, map: { layers: {}, unit: { values: unitVals((ui) => sum(M.units[ui].cumulative_by_segment) + sum(M.units[ui].pre2022_by_segment)), label: "Battery EVs registered (cumulative) by district unit", d: 0 } }, notes: [RTO_NOTE, "Shown for all district units; the selected geography is outlined."] }; },
    b4(g) { const no = needUnits(g, RTO_NOTE); if (no) return no; const v = segTotals(g.units), t = sum(v);
      return { kind: "recorded", period: `Registered to ${M.b.as_of.registrations_through}`, source: SRC.vahan, chart: { kind: "pct", title: "Share of registered battery EVs by vehicle category", rows: M.segs.map((k, i) => ({ label: segLabel[k], value: t ? v[i] / t : 0 })).filter((r) => r.value > 0) }, notes: ["Cumulative registrations (no deregistrations). Categories follow the VAHAN class-to-segment map (S46)."] }; },
    b5(g) { const no = needUnits(g, RTO_NOTE); if (no) return no; const v = segTotals(g.units);
      return { kind: "recorded", period: `Registered to ${M.b.as_of.registrations_through}`, source: SRC.vahan, table: { cols: ["Vehicle category", "Battery EVs registered"], rows: [...M.segs.map((k, i) => [segLabel[k], fmt(v[i])]), ["Total", fmt(sum(v))]], total: true },
        chart: { kind: "bar", title: "Battery EVs registered by vehicle category", unit: "vehicles", rows: M.segs.map((k, i) => ({ label: segLabel[k], value: v[i] })).filter((r) => r.value > 0) }, notes: ["Cumulative registrations since 2003 (no deregistrations)."] }; },
    b6(g) { const no = needUnits(g, RTO_NOTE); if (no) return no; const yr = annual(g.units);
      return { kind: "recorded", period: `${yr[0]?.year}–${yr.at(-1)?.year} (latest year partial to ${M.b.as_of.registrations_through})`, source: OBS.source ? `S26 VAHAN RTO-month table (recreated from S24), annual RTO sums` : SRC.vahan,
        chart: { kind: "line", title: "New battery-EV registrations per calendar year", unit: "registrations", rows: yr.map((y) => ({ label: String(y.year), value: y.n, note: y.full ? "full year" : "partial year" })) },
        table: { cols: ["Year", "Registrations (published RTO values)", "RTO offices", "Coverage"], rows: yr.map((y) => [String(y.year), fmt(y.n), fmt(y.rtos), y.full ? y.gaps ? "full year; some RTO-months unpublished" : "full year" : "partial year"]) },
        notes: [RTO_NOTE, "Sums of published values only; unpublished RTO-months are left out, never filled."] }; },
    b7(g) { const no = needUnits(g, RTO_NOTE); if (no) return no; const yr = annual(g.units).filter((y) => y.full), rows = yr.slice(1).map((y, i) => ({ label: `${yr[i].year}→${y.year}`, value: yr[i].n ? (y.n - yr[i].n) / yr[i].n : null })).filter((r) => r.value !== null);
      return rows.length ? { kind: "derived", period: `Full calendar years ${yr[0].year}–${yr.at(-1).year}`, source: SRC.vahan, chart: { kind: "pct", signed: true, title: "Year-on-year change in new battery-EV registrations (full years only)", rows }, notes: ["Partial years are left out so growth is not understated.", RTO_NOTE] } : { none: "Fewer than two full calendar years of published registrations for this area." }; },

    c1(g) { const no = needUnits(g, DEMAND_NOTE); if (no) return no; const v = (ui) => out.shortage.rows[ui].demand.car + out.shortage.rows[ui].demand.lev;
      return { kind: "estimated", period: `Fleet at ${M.b.as_of.registrations_through}`, source: SRC.engine, ...breakdown({ subs: g.t === "discom" ? g.subs : [] }, "Estimated public charging demand", "kWh/day", sum(g.units, v), g.t === "discom" ? g.units.map(v) : null),
        extra: [{ label: "Cars", value: `${fmt(sum(g.units, (ui) => out.shortage.rows[ui].demand.car))} kWh/day` }, { label: "Two- and three-wheelers", value: `${fmt(sum(g.units, (ui) => out.shortage.rows[ui].demand.lev))} kWh/day` }],
        notes: ["Estimate = registered fleet × daily km × kWh/km × public share (S46 evidence; km/day and public share outside Bengaluru are assumptions). Not measured charging sessions or metered energy.", DEMAND_NOTE] }; },
    c2(g) { const no = needUnits(g, DEMAND_NOTE); if (no) return no; const tot = sum(g.units, (ui) => sum(Object.entries(out.factors), ([k, f]) => out.fleet.unitNow[ui][M.segs.indexOf(k)] * f.km * f.kwh));
      return { kind: "estimated", period: `Fleet at ${M.b.as_of.registrations_through}`, source: SRC.engine, kpis: [{ label: "Estimated charging energy, all locations", value: `${fmt(tot)} kWh/day`, sub: "home, work and public together" }],
        notes: ["Fleet × daily km × kWh/km for the five segments the engine models (buses and goods are depot-charged and not counted). Includes home charging; an estimate, not metered energy.", DEMAND_NOTE] }; },
    c3(g) { const no = needUnits(g, DEMAND_NOTE); if (no) return no; const R = out.shortage.rows;
      const rows = g.units.flatMap((ui) => [{ label: `${unitName(ui)} · cars`, value: R[ui].ratio.car }, { label: `${unitName(ui)} · 2W/3W`, value: R[ui].ratio.lev }]).filter((r) => ok(r.value));
      return { kind: "modelled", period: `Fleet at ${M.b.as_of.registrations_through}`, source: SRC.engine, chart: { kind: "bar", ref: 1, title: "Estimated public demand ÷ practical capacity of listed chargers (1 = demand equals capacity)", unit: "×", d: 2, rows },
        notes: ["Above 1: estimated demand exceeds the modelled practical capacity of listed chargers. Capacity uses the layered model (central listing scenario); light-EV supply data are incomplete, so 2W/3W ratios are high.", DEMAND_NOTE] }; },
    c4(g) { const no = needUnits(g, DEMAND_NOTE); if (no) return no; const rows = Object.entries(out.factors).map(([k, f]) => ({ label: segLabel[k], value: sum(g.units, (ui) => out.fleet.unitNow[ui][M.segs.indexOf(k)] * f.km * f.kwh * f.pub) }));
      return { kind: "estimated", period: `Fleet at ${M.b.as_of.registrations_through}`, source: SRC.engine, chart: { kind: "bar", title: "Estimated public charging demand by vehicle category", unit: "kWh/day", rows }, table: { cols: ["Vehicle category", "kWh/day (public)", "km/day", "kWh/km", "Public share"], rows: Object.entries(out.factors).map(([k, f], i) => [segLabel[k], fmt(rows[i].value), fmt(f.km, 1), fmt(f.kwh, 3), pct(f.pub, 0)]) },
        notes: ["Per-vehicle factors are the engine's S46 evidence values; public share is the surveyed main charging location (Bengaluru, CSTEP 2024).", DEMAND_NOTE] }; },
    c5() { return { kind: "estimated", period: `Fleet at ${M.b.as_of.registrations_through}`, source: SRC.engine, map: { layers: {}, metric: "demandCar" }, notes: ["Estimated public charging demand for cars by district unit (registering-office basis). The two- and three-wheeler map is the workspace colour option “Public charging demand, 2W/3W”.", DEMAND_NOTE] }; },
    c6(g) { return evRatio(g, false); },

    d1(g) { return peopleAccess(g, true); },
    d2(g) { const no = needUnits(g, DEMAND_NOTE); if (no) return no; const R = out.shortage.rows, rows = g.units.map((ui) => [unitName(ui), R[ui].demand.car - R[ui].caps.central.car, R[ui].demand.lev - R[ui].caps.central.lev, R[ui].addl.car, R[ui].addl.lev]);
      const car = sum(rows, (r) => r[1]), lev = sum(rows, (r) => r[2]);
      return { kind: "modelled", period: `Fleet at ${M.b.as_of.registrations_through}`, source: SRC.engine, kpis: [{ label: car > 0 ? "Car deficit" : "Car surplus", value: `${fmt(Math.abs(car))} kWh/day` }, { label: lev > 0 ? "2W/3W deficit" : "2W/3W surplus", value: `${fmt(Math.abs(lev))} kWh/day` }],
        table: rows.length > 1 ? { cols: ["District unit", "Car demand − capacity (kWh/day)", "2W/3W demand − capacity (kWh/day)", "Extra car chargers", "Extra 2W/3W chargers"], rows: rows.map((r) => [r[0], fmt(r[1]), fmt(r[2]), fmt(r[3]), fmt(r[4])]) } : null,
        notes: ["Estimated public demand minus the modelled practical capacity of listed chargers (central listing scenario). Positive = deficit. Listed chargers are not confirmed operational.", DEMAND_NOTE] }; },
    d3(g) { const C = cached(g, "ucells", () => out.urbanGap.urban.map((i) => M.cells[i]).filter((c) => { const [la, lo] = cellCentre(c); return g.units ? g.units.includes(c.unit) : g.has(la, lo); })), gaps = C.filter((c) => out.urbanGap.gapSet.has(c.idx));
      const ulb = (c) => (c.ulb >= 0 ? M.b.phase1_layers.ulb.rows[c.ulb][0] : "outside a ULB outline");
      const byT = new Map(); for (const c of gaps) byT.set(ulb(c), (byT.get(ulb(c)) || 0) + 1);
      return { kind: "derived", period: `Lists to ${M.b.as_of.bee_list_through}`, source: `${SRC.supply}; urban 1 km cells (engine, ${params["norm.urbanBasis"].replace(/_/g, " ")})`,
        kpis: [{ label: "Urban 1 km cells without a listed public site", value: `${fmt(gaps.length)} of ${fmt(C.length)}` }], map: { layers: { urbanGaps: true }, notes: [] },
        table: gaps.length ? { cols: ["Town (K-GIS ULB)", "Urban cells without a site"], rows: [...byT].sort((a, b) => b[1] - a[1]).map(([t, n]) => [t, fmt(n)]) } : null,
        notes: ["An urban cell is a 1 km square the engine classes as urban; a gap is one with no listed public charging site inside. Derived from listed (not verified) sites."] }; },
    d4(g) { return evRatio(g, true); },
    d5(g) { const I = settl(g).filter((i) => out.access.under[i]);
      return { kind: "derived", period: `Lists to ${M.b.as_of.bee_list_through}; population 2025`, source: `${SRC.supply}; ${SRC.pop}`, map: { layers: { underserved: true }, unit: { values: out.access.unitPopBeyond, label: "People beyond the access distance (WorldPop estimate)", red: true, d: 0 } },
        kpis: [{ label: "Settlements beyond the access distance", value: fmt(I.length) }], notes: [`A settlement is beyond the access distance when no listed car-capable site is ${reach.replace("within ", "within ")}.`] }; },
    d6(g) { const C = ptsIn(g, "crit", M.b.critical_sites, (c) => [c.lat, c.lon]), R = ptsIn(g, "red", M.b.redundancy_candidates || [], (c) => [c.lat, c.lon]);
      return { kind: "derived", period: `Lists to ${M.b.as_of.bee_list_through}`, source: SRC.supply, kpis: [{ label: "Sites that are the only car-capable option nearby", value: fmt(C.length) }, { label: "Back-up candidate premises identified", value: fmt(R.length) }],
        map: { layers: { critical: true, chargers: true }, points: R.map((c) => P(c.lat, c.lon, TOK.cobalt600, [`Back-up candidate: ${c.name || c.premise_kind}`, `For ${c.backs_up_site}, ${fmt(c.distance_to_critical_site_km, 1)} km away`, "Candidate premise: land, grid and consent unverified"], { square: true })),
          legend: [[TOK.cobalt600, "Back-up candidate premise (bundle redundancy list)"]] },
        notes: ["Redundancy: where settlements depend on a single listed car-capable site, losing it leaves them without one. Red rings = such single points of failure (recomputed from listed supply)."] }; },
    d7(g) { const I = settl(g).filter((i) => out.access.under[i]).sort((a, b) => (M.P.pop[b] || 0) - (M.P.pop[a] || 0));
      return { kind: "derived", period: `Lists to ${M.b.as_of.bee_list_through}; population 2025`, source: `${SRC.supply}; ${SRC.pop}`,
        table: { cols: ["Settlement (OSM)", "Type", "People (estimate)", "Straight-line km to nearest car-capable site"], rows: I.slice(0, 150).map((i) => [M.P.name[i] || "unnamed", M.P.place[i], fmt(M.P.pop[i]), fmt(out.carDist[i], 1)]), more: I.length > 150 ? `Showing the 150 largest of ${fmt(I.length)} settlements.` : null },
        map: { layers: { underserved: true } }, notes: [`Beyond the access distance: no listed car-capable site ${reach}.`, "Population is a WorldPop 2025 modelled estimate assigned to the nearest OSM settlement."] }; },
    d8(g) { const idx = g.samples || cached(g, "samp", () => { const r = []; for (let i = 0; i < M.S.n; i++) if (g.units ? g.units.includes(M.S.unit[i]) : g.has(M.S.lat[i], M.S.lon[i])) r.push(i); return r; });
      const by = new Map(); for (const i of idx) { const c = M.S.corr[i], o = by.get(c) || { tot: 0, gap: 0 }; o.tot += M.S.len[i]; if (out.corridorGap.gap[i]) o.gap += M.S.len[i]; by.set(c, o); }
      const rows = [...by].map(([c, o]) => [(M.b.corridors[c] || "unnamed").replaceAll(",", " / "), o.tot, o.gap]).filter((r) => r[1] > 0.5).sort((a, b) => b[2] - a[2]);
      return { kind: "derived", period: `Lists to ${M.b.as_of.bee_list_through}`, source: `${SRC.supply}; OSM NH/SH road samples`, kpis: [{ label: "Highway km beyond DC spacing", value: `${fmt(sum(rows, (r) => r[2]))} of ${fmt(sum(rows, (r) => r[1]))} km` }],
        map: { layers: { roads: true, corridorGaps: true } }, table: { cols: ["Highway", "km mapped here", "km without a listed DC site within half the spacing", "Share"], rows: rows.map((r) => [r[0], fmt(r[1]), fmt(r[2]), pct(r[2] / r[1], 0)]) },
        notes: [`Gap: a 1 km road sample with no listed DC site within ${params["norm.spacing"] / 2} km (spacing ${params["norm.spacing"]} km, a secondary-report norm, unverified). No traffic or EV flow data are held.`] }; },
    d9(g) { const C = ptsIn(g, "crit", M.b.critical_sites, (c) => [c.lat, c.lon]);
      return { kind: "derived", period: `Lists to ${M.b.as_of.bee_list_through}`, source: SRC.supply, kpis: [{ label: "Single-point-of-failure sites", value: fmt(C.length) }], map: { layers: { critical: true } },
        table: C.length ? { cols: ["Site", "Settlements depending on it", "Towns or cities depending on it"], rows: C.map((c) => [c.site_id, fmt(c.dependent_settlements), c.dependent_towns_cities.join(", ") || "none"]) } : null,
        notes: ["The bundle's list of the 50 most depended-on single points of failure (baseline supply). The map recomputes them for all listed supply."] }; },

    e1(g) { return settleAccess(g, false); },
    e2(g) { return peopleAccess(g, false); },
    e3(g) { const I = settl(g), pub = out.supply.pub, mk = (f) => { const ids = pub.filter(f).map((s) => s.idx); return new Grid(out.supply.all.map((s) => s.lat), out.supply.all.map((s) => s.lon), ids, 10); };
      const grids = cached(g, "e3g", () => [["Any listed public charger", mk(() => true)], ["Car-capable (AC or DC)", mk((s) => s.car)], ["Car DC fast", mk((s) => s.dc)], ["Light-EV (2W/3W)", mk((s) => s.ch.lev !== 0)]]);
      const rows = cached(g, "e3r", () => grids.map(([l, gr]) => { let n = 0, p = 0; for (const i of I) if (gr.any(M.P.lat[i], M.P.lon[i], thr / detour)) { n++; p += M.P.pop[i] || 0; } return [l, n, p]; }));
      const P0 = sum(I, (i) => M.P.pop[i]);
      return { kind: "derived", period: `Lists to ${M.b.as_of.bee_list_through}; population 2025`, source: `${SRC.supply}; ${SRC.pop}`, chart: { kind: "pct", title: `Share of people ${`within ${thr} km road-equivalent`} of each charger type`, rows: rows.map((r) => ({ label: r[0], value: P0 ? r[2] / P0 : 0 })) },
        table: { cols: ["Charger type", "Settlements reached", "People reached (estimate)", "Share of people"], rows: rows.map((r) => [r[0], `${fmt(r[1])} of ${fmt(I.length)}`, fmt(r[2]), pct(P0 ? r[2] / P0 : null)]) },
        map: { layers: { chargers: true, underserved: true } }, notes: [`Reach = a listed site of the type within ${fmt(thr / detour, 1)} km straight line (${thr} km road-equivalent at detour ${detour}).`, "Listed, not confirmed operational."] }; },
    e4(g) { return peopleAccess(g, true); },
    e5(g) { return settleAccess(g, true); },
    e6(g) { if (!g.area) return { none: "An area figure needs a bounded geography (a district, town, estate, distribution company or drawn area); a corridor has no area." };
      const C = cached(g, "pcells", () => M.b.population.rows.filter((r) => g.has(r[0], r[1]))), car = out.supply.carGrid, cg = car.any ? car : new Grid(car.lats, car.lons, car.ids, car.k);
      const near = cached(g, "pnear", () => C.filter((r) => cg.any(r[0], r[1], thr / detour)));
      const cell = M.b.population.grid_km ** 2;
      return { kind: "derived", period: `Lists to ${M.b.as_of.bee_list_through}`, source: `${SRC.supply}; WorldPop 2 km display grid`, kpis: [{ label: "Area within the access distance (approx.)", value: `${fmt(near.length * cell)} km²`, sub: `${pct((near.length * cell) / g.area, 0)} of ${fmt(g.area)} km²` }],
        map: { layers: { chargers: true }, points: near.map((r) => P(r[0], r[1], TOK.successLight, ["2 km cell within the access distance", `centre within ${fmt(thr / detour, 1)} km of a listed car-capable site`], { square: true, size: 4 })), legend: [[TOK.successLight, "2 km populated cell within the access distance"]] },
        notes: [`Counted on the 2 km population display grid (populated cells only): a cell counts when its centre is within ${fmt(thr / detour, 1)} km straight line of a listed car-capable site. An approximation at cell resolution, not a surveyed area.`] }; },

    f1(g) { const D1 = L.dt, cls = D1.classes; let v = null, rows = null;
      if (g.census) { const per = g.census.map((c) => D1.by_census_code[c] || null); if (per.every((x) => !x)) return { none: "No BESCOM transformer is recorded here: K-GIS publishes transformer ratings for the BESCOM area only." }; v = per.reduce((a, x) => (x ? a.map((y, i) => y + x[i]) : a), cls.map(() => 0));
        if (g.subs.length) rows = g.subs.map((sb) => { const t = (sb.census || []).reduce((a, c) => (D1.by_census_code[c] ? a.map((y, i) => y + D1.by_census_code[c][i]) : a), cls.map(() => 0)); return [sb.label, ...t.map((x) => fmt(x)), fmt(sum(t))]; }); }
      else if (g.t === "town" || g.t === "estate") { v = (g.t === "town" ? D1.by_ulb : D1.by_kiadb)[g.key] || null; if (!v) return { none: "No BESCOM transformer is recorded inside this outline (K-GIS covers the BESCOM area only)." }; }
      else return { none: "Transformer counts are packed for districts, distribution companies, towns and industrial estates. For a corridor or drawn area, choose one of those." };
      return { kind: "recorded", period: "K-GIS layer as exported (S68)", source: D1.source, kpis: [{ label: "BESCOM distribution transformers", value: fmt(sum(v)) }],
        table: { cols: rows ? ["Area", ...cls.map((c) => `${c}`), "Total"] : ["Nameplate rating value (unit not stated; standard kVA sizes)", "Transformers"], rows: rows ? [...rows, ["Total", ...v.map((x) => fmt(x)), fmt(sum(v))]] : cls.map((c, i) => [c, fmt(v[i])]), total: !!rows },
        map: { layers: {}, unit: { values: unitVals((ui) => { const t = D.filter((d) => d.unit === ui).map((d) => D1.by_census_code[d.census_code]).filter(Boolean); return t.length ? sum(t, (x) => sum(x)) : null; }), label: "BESCOM distribution transformers by district unit (grey = no BESCOM data)", d: 0 } },
        notes: D1.limitations }; },
    f2(g) { const K = kptcl(g), by = new Map(); for (const r of K) by.set(`${r[2]} kV${r[3] ? " (proposed)" : ""}`, (by.get(`${r[2]} kV${r[3] ? " (proposed)" : ""}`) || 0) + 1);
      return { kind: "recorded", period: "K-GIS layer as exported (S68)", source: SRC.kgis, kpis: [{ label: "KPTCL substations", value: fmt(K.filter((r) => !r[3]).length), sub: `${fmt(K.filter((r) => r[3]).length)} more proposed (no dates)` }],
        table: { cols: ["Voltage class", "Substations"], rows: [...by].sort((a, b) => parseInt(a[0], 10) - parseInt(b[0], 10)).map(([k, n]) => [k, fmt(n)]) }, map: { layers: { kptcl: true } },
        notes: M.b.phase1_layers.kptcl.limitations }; },
    f3() { return { none: "No recorded grid-constraint data is held: no ESCOM has supplied feeder or transformer loading, and the workspace's grid-constrained units are an officer input, empty by default." }; },
    f4(g) { const S = sites(g).filter((s) => s.car), band = (k) => (k === null || k === undefined ? "no KPTCL substation located" : k < 2 ? "under 2 km" : k < 5 ? "2–5 km" : k < 10 ? "5–10 km" : "10 km or more"), by = new Map();
      const kmOf = (s) => M.b.sites.rows[s.idx][M.b.sites.columns.indexOf("kptcl_km")];
      for (const s of S) { const b = band(kmOf(s)); by.set(b, (by.get(b) || 0) + 1); }
      const order = ["under 2 km", "2–5 km", "5–10 km", "10 km or more", "no KPTCL substation located"];
      return { kind: "derived", period: "Lists and K-GIS layer as held", source: `${SRC.supply}; ${SRC.kgis}`, table: { cols: ["Straight-line distance from a listed car-capable site to the nearest KPTCL substation", "Sites"], rows: order.filter((k) => by.get(k)).map((k) => [k, fmt(by.get(k))]) },
        map: { layers: { kptcl: true, chargers: true } }, notes: ["Distance only: substation capacity, loading and headroom are not known, so nearness is not grid capacity."] }; },
    f5(g) { const C = ptsIn(g, "ug", M.cands.filter((c) => c.ugM !== null && c.ugM !== undefined), (c) => [c.lat, c.lon]);
      if (!C.length) return { none: "BESCOM 11 kV underground-cable distances are held only for candidate premises inside the BESCOM area; none falls in this geography." };
      const band = (m2) => (m2 < 100 ? "under 100 m" : m2 < 250 ? "100–250 m" : m2 < 500 ? "250–500 m" : m2 < 1000 ? "500 m–1 km" : "1 km or more"), order = ["under 100 m", "100–250 m", "250–500 m", "500 m–1 km", "1 km or more"], by = new Map();
      for (const c of C) by.set(band(c.ugM), (by.get(band(c.ugM)) || 0) + 1);
      const col = { "under 100 m": TOK.cobalt800, "100–250 m": TOK.cobalt600, "250–500 m": TOK.cobalt300, "500 m–1 km": TOK.cobalt200, "1 km or more": TOK.slate300 };
      return { kind: "derived", period: "K-GIS BESCOM layer as exported (S69)", source: `${SRC.kgis}: BESCOM 11 kV underground cables, measured at candidate premises`,
        table: { cols: ["Distance from a candidate premise to the nearest BESCOM 11 kV underground cable", "Candidate premises"], rows: order.map((k) => [k, fmt(by.get(k) || 0)]) },
        map: { layers: {}, points: C.map((c) => P(c.lat, c.lon, col[band(c.ugM)], [`${c.name || c.kind.replace(/_/g, " ")} (candidate premise)`, `${fmt(c.ugM)} m to an 11 kV underground cable${c.ugFeeder ? ` (feeder ${c.ugFeeder})` : ""}`, "Cable proximity, not spare capacity"], { square: true })), legend: order.map((k) => [col[k], k]) },
        notes: ["Measured for the engine's candidate premises (not for existing chargers, whose cable distances are not packed). Underground network only; overhead lines are not in the layer. Distance is not grid capacity."] }; },
    f6(g) { const S = sites(g).filter((s) => s.car), col = (k) => M.b.sites.columns.indexOf(k), row = (s) => M.b.sites.rows[s.idx];
      const esc = new Map(); for (const s of S) { const e = row(s)[col("escom")] || "no K-GIS section (CESC or outside sections)"; esc.set(e, (esc.get(e) || 0) + 1); }
      const kd = S.map((s) => row(s)[col("kptcl_km")]).filter(ok).sort((a, b) => a - b), od = S.map((s) => row(s)[col("osm_substation_km")]).filter(ok).sort((a, b) => a - b), med = (a) => (a.length ? a[Math.floor(a.length / 2)] : null);
      return { kind: "derived", period: "Lists and K-GIS/OSM layers as held", source: `${SRC.supply}; ${SRC.kgis}; ${SRC.osm}`,
        kpis: [{ label: "Median km to a KPTCL substation", value: fmt(med(kd), 1), sub: `${fmt(kd.length)} listed car-capable sites` }, { label: "Median km to an OSM-mapped substation", value: fmt(med(od), 1) }],
        table: { cols: ["ESCOM section the site falls in (K-GIS)", "Listed car-capable sites"], rows: [...esc].sort((a, b) => b[1] - a[1]).map(([k, n]) => [k, fmt(n)]) }, map: { layers: { kptcl: true, chargers: true } },
        notes: ["Location context only. No substation or transformer loading, headroom or connection status is held."] }; },

    g11() { return { none: "No land-use map is held: residential land cannot be measured from the project's layers." }; },
    g12(g) { if (!g.area) return { none: "A land share needs a bounded geography; a corridor has no area." };
      const E = [...ESTATES.values()].filter((e) => { const [la, lo] = centre(e.box); return g.has(la, lo); }), a = sum(E, (e) => ringsArea(e.rings));
      return { kind: "derived", period: "K-GIS layer as exported (S67/S68)", source: `${SRC.kgis}: KIADB industrial estate outlines`, kpis: [{ label: "KIADB industrial-estate land", value: `${fmt(a, 1)} km²`, sub: `${pct(a / g.area, 2)} of ${fmt(g.area)} km² (${fmt(E.length)} estates)` }],
        map: { layers: { kiadb: true } }, notes: ["KIADB estates only (counted where the estate's centre lies in the geography): private industrial land outside estates is not mapped, so this is a lower bound of industrial land, not a land-use share."] }; },
    g13() { return { none: "No land-use or vacancy map is held: vacant land cannot be measured. (Government-land parcels in K-GIS record ownership, not vacancy.)" }; },
    g14() { return { none: "No land-use map is held: institutional land cannot be measured." }; },
    g15(g) { if (!g.area) return { none: "A land share needs a bounded geography; a corridor has no area." }; const C = nres(g), a = sum(C, (r) => r[2]) / 1e6;
      return { kind: "modelled", period: "GHSL epoch 2020", source: SRC.ghsl, kpis: [{ label: "Non-residential built-up surface", value: `${fmt(a, 1)} km²`, sub: `${pct(a / g.area, 2)} of the area: commercial and industrial together` }], map: { layers: { nres: true } },
        notes: ["No commercial land-use map is held. Shown instead: GHSL non-residential built-up surface, which mixes commercial, industrial and public buildings and is modelled from satellite imagery. It is not commercial land.", ...M.b.phase1_layers.nres_grid.limitations] }; },
    g21(g) { const I = settl(g), per = g.subs.map((sb) => sum(I.filter((i) => subOf(g, M.P.lat[i], M.P.lon[i], M.P.unit[i]) === (g.subs.indexOf(sb))), (i) => M.P.pop[i]));
      return { kind: "estimated", period: "2025", source: SRC.pop, ...breakdown(g, "Population (estimate)", "", sum(I, (i) => M.P.pop[i]), per), extra: censusExtra(g, "population_total", "Census 2011 population"),
        notes: ["WorldPop 2025 is a modelled estimate; district totals are scaled to Census 2011 shares. People are counted at the OSM settlement they were assigned to (nearest within 10 km), so a town's figure includes its immediate surroundings."] }; },
    g22(g) { if (!g.census) return { none: "Households are recorded by the Census 2011 for whole districts only; they are not divided among towns, estates, corridors or drawn areas." }; const C = L.census.by_census_code;
      return { kind: "recorded", period: "Census 2011", source: L.census.source, ...breakdown(g, "Households (Census 2011)", "", sum(g.census, (c) => C[c]?.households_total), g.subs.length ? g.subs.map((sb) => sum(sb.census || [], (c) => C[c]?.households_total)) : null), notes: L.census.limitations }; },
    g23(g) { const I = settl(g), by = new Map(); for (const i of I) by.set(M.P.place[i], (by.get(M.P.place[i]) || 0) + 1);
      return { kind: "observed", period: `OSM ${M.b.as_of.osm_extract}`, source: SRC.osm, ...breakdown(g, "Settlements mapped in OSM", "", I.length, g.subs.map((_, k) => I.filter((i) => subOf(g, M.P.lat[i], M.P.lon[i], M.P.unit[i]) === k).length)),
        table2: { cols: ["OSM place type", "Settlements"], rows: [...by].sort((a, b) => b[1] - a[1]).map(([k, n]) => [k, fmt(n)]) }, extra: censusExtra(g, "villages_inhabited", "Census 2011 inhabited villages"), notes: ["OSM place nodes (city, town, village, hamlet, suburb, neighbourhood, quarter). OSM completeness is not known."] }; },
    g24() { return { none: "Only one population vintage is held per source (Census 2011; WorldPop 2025), and the two are built differently, so a growth rate between them would not be meaningful." }; },
    g31(g) { const R = comm(g, ["retail_centre", "market"]);
      return { kind: "observed", period: `OSM ${M.b.as_of.osm_extract}`, source: L.commercial.source, ...breakdown(g, "Large retail premises and markets mapped in OSM", "", R.length, countBy(g, R, (r) => [r[0], r[1]])),
        table2: R.length ? { cols: ["Name", "Type"], rows: R.slice(0, 150).map((r) => [r[3] || "unnamed", L.commercial.types[r[2]].replace("_", " ")]), more: R.length > 150 ? `Showing 150 of ${fmt(R.length)}.` : null } : null,
        notes: ["Only identifiable large premises (department stores, wholesale, large supermarkets, markets): individual shops are not counted, so this is not the number of retail establishments.", ...L.commercial.limitations] }; },
    g32(g) { const R = comm(g, ["mall"]); return { kind: "observed", period: `OSM ${M.b.as_of.osm_extract}`, source: L.commercial.source, ...breakdown(g, "Malls mapped in OSM", "", R.length, countBy(g, R, (r) => [r[0], r[1]])),
      table2: R.length ? { cols: ["Mall", "Mapped footprint (m²)"], rows: R.map((r) => [r[3] || "unnamed", fmt(r[4])]) } : null, notes: L.commercial.limitations }; },
    g33(g) { const R = comm(g, ["mall", "retail_centre"]); return { kind: "observed", period: `OSM ${M.b.as_of.osm_extract}`, source: L.commercial.source, kpis: [{ label: "Shopping centres mapped in OSM (malls and large retail centres)", value: fmt(R.length) }],
      map: { layers: {}, points: R.map((r) => P(r[0], r[1], r[2] === L.commercial.types.indexOf("mall") ? TOK.copper700 : TOK.cobalt600, [r[3] || "unnamed", L.commercial.types[r[2]].replace("_", " "), "OSM; footfall and floor area not held"])), legend: [[TOK.copper700, "Mall"], [TOK.cobalt600, "Large retail centre"]] }, notes: L.commercial.limitations }; },
    g34(g) { return { ...RUN.g15(g), notes: ["No commercial floor-area or land-use data is held. Shown instead: GHSL non-residential built-up surface (commercial, industrial and public buildings together, modelled from satellite imagery)."] }; },
    g35(g) { const R = comm(g, ["mall"]), pop = sum(settl(g), (i) => M.P.pop[i]);
      return { kind: "derived", period: `OSM ${M.b.as_of.osm_extract}; population 2025`, source: `${L.commercial.source}; ${SRC.pop}`, kpis: [...(g.area ? [{ label: "Malls per 100 km²", value: fmt((100 * R.length) / g.area, 2) }] : []), { label: "Malls per 1 lakh people", value: pop ? fmt((1e5 * R.length) / pop, 2) : "—" }],
        map: { layers: {}, points: R.map((r) => P(r[0], r[1], TOK.copper700, [r[3] || "unnamed mall", "OSM"])), legend: [[TOK.copper700, "Mall mapped in OSM"]] }, notes: ["Malls as mapped in OSM (completeness unknown) divided by area and by the WorldPop 2025 estimate."] }; },
    g41(g) { if (!g.census) return { none: "Urban population is recorded by the Census 2011 for whole districts. For a town, the town's population is under Total population." }; const C = L.census.by_census_code;
      return { kind: "recorded", period: "Census 2011", source: L.census.source, ...breakdown(g, "Urban population (Census 2011)", "", sum(g.census, (c) => C[c]?.population_urban), g.subs.length ? g.subs.map((sb) => sum(sb.census || [], (c) => C[c]?.population_urban)) : null), extra: [{ label: "Census towns", value: fmt(sum(g.census, (c) => C[c]?.towns)) }], notes: L.census.limitations }; },
    g42(g) { if (!g.census) return { none: "The urban share is recorded by the Census 2011 for whole districts only." }; const C = L.census.by_census_code, sh = (cs) => sum(cs, (c) => C[c]?.population_urban) / Math.max(1, sum(cs, (c) => C[c]?.population_total));
      return { kind: "recorded", period: "Census 2011", source: L.census.source, kpis: [{ label: "Urban share of population (Census 2011)", value: pct(sh(g.census)) }],
        chart: { kind: "pct", title: "Urban share of population, Census 2011", rows: [...(g.subs.length ? g.subs.map((sb) => ({ label: sb.label, value: sh(sb.census || []) })) : []), { label: "Karnataka", value: sh(Object.keys(C)) }] }, notes: L.census.limitations }; },
    g43(g) { const pop = sum(settl(g), (i) => M.P.pop[i]); return { kind: "estimated", period: "2025", source: SRC.pop, kpis: g.area ? [{ label: "People per km² (estimate)", value: fmt(pop / g.area) }] : [], map: { layers: { population: true }, metric: "population" }, notes: ["WorldPop 2025 people per km² on the 2 km display grid (modelled estimate)."] }; },
    g44(g) { return { ...RUN.g15(g), notes: ["Total built-up area is not held. Shown instead: GHSL non-residential built-up surface (modelled; homes are not included)."] }; },
    g45(g) { const r = RUN.g15(g); if (r.none) return r; return { ...r, map: null, notes: ["Total built-up share is not held. Shown instead: the share of land covered by GHSL non-residential built-up surface (modelled; homes are not included)."] }; },
    g46(g) { if (!g.area && g.t !== "corridor") return { none: "" }; const C = nres(g), a20 = sum(C, (r) => r[2]) / 1e6, a10 = sum(C, (r) => r[3]) / 1e6;
      return { kind: "modelled", period: "GHSL epochs 2010 and 2020", source: SRC.ghsl, chart: { kind: "line", title: "Non-residential built-up surface (km²)", unit: "km²", d: 2, rows: [{ label: "2010", value: a10 }, { label: "2020", value: a20 }] },
        notes: ["Two GHSL epochs only (2010 back-cast, 2020 anchored on 2018 imagery); non-residential buildings only. Modelled, not surveyed. Total built-up area is not held."] }; },
    g51(g) { return amenityMetric(g, "education", "Educational institutions mapped in OSM", TOK.cobalt600); },
    g52(g) { const groups = ["education", "health", "government", "entertainment"], A = groups.flatMap((gr) => amen(g, gr));
      return { kind: "derived", period: `OSM ${M.b.as_of.osm_extract}`, source: L.amenities.source, kpis: g.area ? [{ label: "Public facilities per km² (OSM)", value: fmt(A.length / g.area, 2) }] : [],
        map: { layers: {}, points: A.map((r) => P(r[0], r[1], TOK.cobalt600, [r[3] || "unnamed", L.amenities.types[r[2]].replace("_", " "), "OSM"], { size: 2.5 })), legend: [[TOK.cobalt600, "Education, health, government or entertainment facility (OSM)"]] }, notes: L.amenities.limitations }; },
    g53(g) { return amenityMetric(g, "health", "Hospitals and healthcare facilities mapped in OSM", TOK.critical700); },
    g54() { return { none: "Parks and recreation areas are not in the project's OSM extracts (only amenity points were extracted), and no other park layer is held." }; },
    g55(g) { return amenityMetric(g, "government", "Government and civic offices mapped in OSM", TOK.steel); },
    g56(g) { const r = amenityMetric(g, "entertainment", "Entertainment venues mapped in OSM", TOK.copper700); if (r.none) return r; return { ...r, notes: ["Cinemas, theatres, events venues and arts centres only: sports grounds and stadiums are not in the project's OSM extracts.", ...L.amenities.limitations] }; },

    h1(g) { return premMetric(g, ["metro_station"], "Metro stations (K-GIS)", ["Metro stations carry only a phase label; operational status is not verified."]); },
    h2(g) { const r = premMetric(g, ["stu_bus_terminal", "stu_depot"], "STU bus terminals and depots (K-GIS)", []), B = amen(g, "bus_station");
      return { ...r, extra: [...(r.extra || []), { label: "Bus stations mapped in OSM (may overlap)", value: fmt(B.length) }] }; },
    h3(g) { const H = (M.b.phase1_layers.public_premises?.rows || []).filter((r) => ["railway_station", "metro_station", "stu_bus_terminal"].includes(r[3]));
      const gr = cached(g, "hubg", () => new Grid(H.map((r) => r[1]), H.map((r) => r[2]), H.map((_, i) => i), 10)), I = settl(g);
      const d = cached(g, "hubd", () => I.map((i) => { const n = gr.nearest(M.P.lat[i], M.P.lon[i], 400); return [i, n ? n[1] : null, n ? H[n[0]] : null]; }));
      const P0 = sum(I, (i) => M.P.pop[i]), band = (k) => (k === null ? "none within 400 km" : k < 5 ? "under 5 km" : k < 10 ? "5–10 km" : k < 25 ? "10–25 km" : "25 km or more"), order = ["under 5 km", "5–10 km", "10–25 km", "25 km or more", "none within 400 km"], by = new Map();
      for (const [i, k] of d) { const b = band(k), o = by.get(b) || [0, 0]; o[0]++; o[1] += M.P.pop[i] || 0; by.set(b, o); }
      const wmean = P0 ? sum(d, ([i, k]) => (k === null ? 0 : (M.P.pop[i] || 0) * k)) / P0 : null;
      return { kind: "derived", period: "K-GIS layer as exported; population 2025", source: `${SRC.kgis}; ${SRC.pop}`, kpis: [{ label: "Average straight-line distance to a railway station, metro station or bus terminal", value: `${fmt(wmean, 1)} km`, sub: "population-weighted" }],
        table: { cols: ["Distance to the nearest hub", "Settlements", "People (estimate)"], rows: order.filter((k) => by.get(k)).map((k) => [k, fmt(by.get(k)[0]), fmt(by.get(k)[1])]) }, notes: ["Hubs = K-GIS railway stations, metro stations and STU bus terminals; airports are not held. Straight-line distance."] }; },
    h4(g) { return premMetric(g, ["railway_station"], "Railway stations (K-GIS)", ["Station names and locations from K-GIS; services and passenger numbers are not held."]); },
    h5() { return { none: "No airport layer is held (neither K-GIS nor the project's OSM extracts include aerodromes)." }; },
    h6(g) { return premMetric(g, ["railway_station", "metro_station", "stu_bus_terminal"], "Railway stations, metro stations and STU bus terminals (K-GIS)", ["Airports are not held, so they are not included."]); },
    i1() { return { kind: "recorded", period: "Udyam registrations to Dec 2025", source: SRC.econ, map: { layers: {}, unit: { values: unitVals((ui) => { const e = M.b.phase1_layers.economy.rows.filter((r) => (M.unitEcon[ui]?.districts || []).includes(r[1])); return e.length ? sum(e, (r) => r[8]) : null; }), label: "Employment in Udyam-registered MSMEs by district unit", d: 0 } },
      notes: ["Udyam-registered MSME employment only (Economic Survey of Karnataka 2025-26, Table 8.7): large firms, government and unregistered work are not included. Shown by district unit."] }; },
    i2(g) { const R = comm(g, ["office_park"]); return { kind: "observed", period: `OSM ${M.b.as_of.osm_extract}`, source: L.commercial.source, kpis: [{ label: "Office and IT/business parks mapped in OSM", value: fmt(R.length) }],
      map: { layers: {}, points: R.map((r) => P(r[0], r[1], TOK.cobalt800, [r[3] || "unnamed park", "Office / IT park (OSM)", r[4] ? `${fmt(r[4])} m² mapped footprint` : ""], { square: true })), legend: [[TOK.cobalt800, "Office or IT/business park (OSM)"]] }, notes: ["Named office, IT and business parks with a mapped footprint only; single office buildings are not counted.", ...L.commercial.limitations] }; },
    i3(g) { const R = comm(g, ["office_park"]), E = [...ESTATES.values()].filter((e) => { const [la, lo] = centre(e.box); return g.has(la, lo); });
      return { kind: "observed", period: "OSM and K-GIS as held", source: `${L.commercial.source}; ${SRC.kgis} KIADB estates`, kpis: [{ label: "Employment centres", value: fmt(R.length + E.length), sub: `${fmt(E.length)} KIADB industrial estates + ${fmt(R.length)} office/IT parks` }],
        map: { layers: { kiadb: true }, points: R.map((r) => P(r[0], r[1], TOK.cobalt800, [r[3] || "unnamed park", "Office / IT park (OSM)"], { square: true })), legend: [[TOK.cobalt800, "Office or IT/business park (OSM)"]] }, notes: ["Employment centres here = KIADB industrial estates and mapped office/IT parks; how many people work in them is not recorded."] }; },
    i4(g) { if (!g.units) return { none: "Employment figures are recorded by district only (Udyam MSME registrations); they are not divided among towns, estates, corridors or drawn areas." };
      const e = (ui) => { const r = M.b.phase1_layers.economy.rows.filter((x) => (M.unitEcon[ui]?.districts || []).includes(x[1])); return [sum(r, (x) => x[7]), sum(r, (x) => x[8])]; };
      const rows = g.units.map((ui) => [unitName(ui), ...e(ui)]);
      return { kind: "recorded", period: "Udyam registrations to Dec 2025", source: SRC.econ, kpis: [{ label: "Employment in Udyam-registered MSMEs", value: fmt(sum(rows, (r) => r[2])) }, { label: "Udyam-registered MSME units", value: fmt(sum(rows, (r) => r[1])) }],
        table: rows.length > 1 ? { cols: ["District unit", "MSME units", "MSME employment"], rows: [...rows.map((r) => [r[0], fmt(r[1]), fmt(r[2])]), ["Total", fmt(sum(rows, (r) => r[1])), fmt(sum(rows, (r) => r[2]))]], total: true } : null,
        notes: ["Registered MSME employment only, not total employment: large firms, government and informal work are not included."] }; },

    j1() { const c = M.b.config.costing.evse_benchmark_inr_lakh_incl_gst, rows = Object.entries(c).filter(([, v]) => typeof v === "number");
      return { kind: "recorded", geoFree: true, period: "BEE revised benchmark, October 2025", source: c.source, table: { cols: ["Charger (EVSE)", "Benchmark cost incl. GST (₹ lakh)"], rows: rows.map(([k, v]) => [k, fmt(v, 2)]) }, kpis: [{ label: "CCS-II 60 kW charger benchmark", value: `₹${fmt(c["CCS-II 60 kW"], 2)} lakh` }],
        notes: ["Official benchmark costs used for subsidy, the same everywhere in the state; not prices paid at any recorded site."] }; },
    j2() { return { none: "No recorded equipment costs for existing chargers are held; only the BEE benchmark (see Cost per charger)." }; },
    j3() { return { none: "No recorded operating or maintenance costs are held." }; },
    j4() { if (!COUNTS) return { none: "" }; const R = COUNTS.rows.filter((r) => /FAME|PM E-DRIVE/.test(r.what));
      return { kind: "recorded", geoFree: true, period: R.map((r) => r.as_on).join(", "), source: "S49 parliamentary answers (Lok Sabha Starred Q.227)", table: { cols: ["Scheme record", "Stations", "As on", "Source"], rows: R.map((r) => [r.what, fmt(r.figure), r.as_on, r.source]) },
        notes: ["Station counts sanctioned or installed under central schemes, statewide. Amounts sanctioned or released are not held, and the counts are not split by district."] }; },
    j5() { const c = out.costs; return { kind: "modelled", geoFree: true, period: "ESCOMs Common Schedule of Rates 2025-26", source: `${c.upstreamSource}`, kpis: [{ label: "Upstream (connection and civil) estimate per site", value: `₹${fmt(c.per.C.upstream, 2)} lakh`, sub: `${fmt(c.connected)} kW site configuration` }],
      table: { cols: ["Cost item per site (engine reference configuration)", "₹ lakh"], rows: [["Upstream: line, transformer and civil works (estimate)", fmt(c.per.C.upstream, 2)], ["Chargers (benchmark incl. GST)", fmt(c.per.C.evseIncl, 2)], ["Total", fmt(c.per.C.total, 2)]], total: true },
      notes: ["An estimate built from the ESCOMs' Schedule of Rates for the BESCOM site configuration (0.5 km line extension is an assumption), statewide. Not a recorded project cost."] }; },
    j6() { return { none: "No recorded public or private investment is held. (The 2026-27 Budget's 1,250 stations and ₹777 crore are an announcement, not spending.)" }; },
    j7() { const c = out.costs; return { kind: "modelled", geoFree: true, period: "Benchmarks as configured", source: "Engine reference site: BEE benchmark (2025) + ESCOM SR 2025-26 estimate", kpis: [{ label: "Cost per kW of connected capacity", value: `₹${fmt((1e5 * c.per.C.total) / c.connected)}`, sub: `₹${fmt(c.per.C.total, 2)} lakh for ${fmt(c.connected)} kW (reference configuration)` }],
      notes: ["Reference site cost ÷ its connected kW; the same everywhere in the state. Not a recorded cost."] }; },
    j8() { return { none: "No operator charging tariffs are held. (The KERC EV tariff is what the ESCOM charges the operator, not what drivers pay.)" }; },
    j9() { return { none: "No charging revenue is recorded. BESCOM's EV-tariff sales (FY24) are energy, not revenue, and not by operator." }; },
  };

  // shared builders
  function annual(units) { const codes = new Set(units.flatMap((ui) => M.units[ui].rtos)), by = new Map();
    for (const r of OBS.annual_rto) { if (!codes.has(r.rto_code)) continue; const o = by.get(r.year) || { year: r.year, n: 0, rtos: 0, full: r.year_status === "full calendar period", gaps: false }; o.n += r.published_bev_sum || 0; o.rtos++; if (r.months_without_published_bev) o.gaps = true; by.set(r.year, o); }
    return [...by.values()].sort((a, b) => a.year - b.year); }
  function segTotals(units) { return M.segs.map((_, k) => sum(units, (ui) => M.units[ui].cumulative_by_segment[k] + M.units[ui].pre2022_by_segment[k])); }
  function evRatio(g, publicOnly) { const no = needUnits(g, RTO_NOTE); if (no) return no;
    const pts = (ui) => sum(out.supply.all.filter((s) => s.unit === ui && (!publicOnly || s.access === "public_listed")), (s) => sum(Object.values(s.ch), (v) => (v > 0 ? v : 0)));
    const ev = (ui) => sum(M.units[ui].cumulative_by_segment) + sum(M.units[ui].pre2022_by_segment), E = sum(g.units, ev), C = sum(g.units, pts);
    return { kind: "derived", period: `Registrations to ${M.b.as_of.registrations_through}; lists to ${M.b.as_of.bee_list_through}`, source: `${SRC.vahan}; ${SRC.supply}`, kpis: [{ label: `Registered EVs per listed ${publicOnly ? "public " : ""}charging point`, value: C ? fmt(E / C, 1) : "—", sub: `${fmt(E)} EVs ÷ ${fmt(C)} charging points` }],
      table: g.units.length > 1 ? { cols: ["District unit", "EVs registered", "Charging points", "EVs per point"], rows: g.units.map((ui) => [unitName(ui), fmt(ev(ui)), fmt(pts(ui)), pts(ui) ? fmt(ev(ui) / pts(ui), 1) : "—"]) } : null,
      notes: ["Cumulative registrations (no deregistrations) over listed chargers with a count (not confirmed operational). Most EVs are two-wheelers charged at home, so the ratio is not an adequacy measure.", RTO_NOTE] }; }
  function peopleAccess(g, outside) { const I = settl(g), P0 = sum(I, (i) => M.P.pop[i]), sel = I.filter((i) => !!out.access.under[i] === outside), v = sum(sel, (i) => M.P.pop[i]);
    const per = g.subs.map((_, k) => sum(sel.filter((i) => subOf(g, M.P.lat[i], M.P.lon[i], M.P.unit[i]) === k), (i) => M.P.pop[i]));
    const r = breakdown(g, outside ? "People beyond the access distance (estimate)" : "People within the access distance (estimate)", "", v, per);
    return { kind: "derived", period: `Lists to ${M.b.as_of.bee_list_through}; population 2025`, source: `${SRC.supply}; ${SRC.pop}`, ...r, extra: [{ label: "Share of the area's people", value: pct(P0 ? v / P0 : null) }],
      notes: [`Access distance: a listed car-capable site ${reach}. People are WorldPop 2025 estimates at their nearest OSM settlement.`] }; }
  function settleAccess(g, outside) { const I = settl(g), sel = I.filter((i) => !!out.access.under[i] === outside);
    const r = breakdown(g, outside ? "Settlements beyond the access distance" : "Settlements within the access distance", "", sel.length, g.subs.map((_, k) => sel.filter((i) => subOf(g, M.P.lat[i], M.P.lon[i], M.P.unit[i]) === k).length));
    return { kind: "derived", period: `Lists to ${M.b.as_of.bee_list_through}`, source: `${SRC.supply}; ${SRC.osm}`, ...r, extra: [{ label: "Share of settlements", value: pct(I.length ? sel.length / I.length : null) }],
      table2: { cols: ["Settlement (OSM)", "Type", "People (estimate)", "km to nearest car-capable site"], rows: sel.sort((a, b) => (M.P.pop[b] || 0) - (M.P.pop[a] || 0)).slice(0, 100).map((i) => [M.P.name[i] || "unnamed", M.P.place[i], fmt(M.P.pop[i]), fmt(out.carDist[i], 1)]), more: sel.length > 100 ? `Showing the 100 largest of ${fmt(sel.length)}.` : null },
      map: { layers: { chargers: true }, points: sel.map((i) => P(M.P.lat[i], M.P.lon[i], outside ? TOK.critical700 : TOK.success, [M.P.name[i] || "Settlement", `${M.P.place[i]} · ${outside ? "beyond" : "within"} the access distance`, `${fmt(out.carDist[i], 1)} km straight line to the nearest car-capable site`], { hollow: true, size: 3 })),
        legend: [[outside ? TOK.critical700 : TOK.success, outside ? "Settlement beyond the access distance" : "Settlement within the access distance"]] },
      notes: [`Within the access distance: a listed car-capable site ${reach}. Settlements are OSM place nodes.`] }; }
  function amenityMetric(g, group, label, color) { const A = amen(g, group), by = new Map(); for (const r of A) by.set(L.amenities.types[r[2]], (by.get(L.amenities.types[r[2]]) || 0) + 1);
    return { kind: "observed", period: `OSM ${M.b.as_of.osm_extract}`, source: L.amenities.source, ...breakdown(g, label, "", A.length, countBy(g, A, (r) => [r[0], r[1]])), extra: [...by].sort((a, b) => b[1] - a[1]).map(([k, n]) => ({ label: `OSM amenity=${k}`, value: fmt(n) })),
      map: { layers: {}, points: A.map((r) => P(r[0], r[1], color, [r[3] || "unnamed", `OSM amenity=${L.amenities.types[r[2]]}`])), legend: [[color, label]] }, notes: L.amenities.limitations }; }
  function premMetric(g, kinds, label, notes) { const R = prem(g, kinds);
    return { kind: "recorded", period: "K-GIS layer as exported (S69)", source: `${SRC.kgis}: public transport premises`, ...breakdown(g, label, "", R.length, countBy(g, R, (r) => [r[1], r[2]])),
      map: { layers: { publicPremises: true }, points: R.map((r) => P(r[1], r[2], TOK.steel, [r[4] || r[3].replace(/_/g, " "), `${r[3].replace(/_/g, " ")}${r[5] ? ` · ${r[5]}` : ""}`, "K-GIS"], { square: true })), legend: [[TOK.steel, label]] },
      notes: [...notes, ...M.b.phase1_layers.public_premises.limitations.slice(0, 1)] }; }
  function censusExtra(g, field, label) { return g.census ? [{ label, value: fmt(sum(g.census, (c) => L.census.by_census_code[c]?.[field])) }] : []; }
  function nres(g) { return cached(g, "nres", () => M.b.phase1_layers.nres_grid.rows.filter((r) => g.has(r[0], r[1]))); }

  // ---------------- rendering
  const geoSel = el("select", { "aria-label": "Geography type", "data-lk-geotype": "", onchange: (e) => { st.geoType = e.target.value; st.geoKey = (items(st.geoType)[0] || [""])[0]; renderGeo(); renderResult(); } }, GEO_TYPES.map(([v, l]) => el("option", { value: v }, l)));
  const keySel = el("select", { "aria-label": "Place", "data-lk-geokey": "", onchange: (e) => { st.geoKey = e.target.value; renderResult(); } });
  const radiusSel = el("select", { "aria-label": "Radius", onchange: (e) => { st.radius = +e.target.value; renderResult(); } }, [2, 5, 10, 25, 50].map((r) => el("option", { value: r, selected: r === st.radius }, `${r} km radius`)));
  const geoHint = el("span", { class: "lk-hint" });
  const geoBar = el("div", { class: "lk-geo", role: "group", "aria-label": "1. Geography" }, el("span", { class: "lk-step", text: "1 · Geography" }), geoSel, keySel, radiusSel, geoHint);
  const catBar = el("div", { class: "lk-cats", role: "group", "aria-label": "2. Information category" });
  const groupBar = el("div", { class: "lk-opts lk-groups", role: "group", "aria-label": "Category groups", hidden: true });
  const metricBar = el("div", { class: "lk-opts", role: "group", "aria-label": "Metrics", hidden: true });
  const result = el("div", { class: "lk-result", "aria-live": "polite" });
  const mapRoot = el("div", { class: "sw-map lk-map" }, el("canvas", { role: "img", "aria-label": "Lookup map: the selected geography and the selected metric's records" }), el("div", { class: "sw-tip", "data-map-tip": "", hidden: true }),
    el("div", { class: "sw-zoom" }, el("button", { type: "button", "data-zoom-in": "", "aria-label": "Zoom in", title: "Zoom in" }, "+"), el("button", { type: "button", "data-zoom-out": "", "aria-label": "Zoom out", title: "Zoom out" }, "−"), el("button", { type: "button", "data-zoom-all": "", "aria-label": "Show all Karnataka", title: "Show all Karnataka" }, "⤢")));
  const legend = el("div", { class: "sw-legend lk-legend", role: "region", "aria-label": "Map legend" });
  const mapCol = el("div", { class: "lk-mapcol" }, el("p", { class: "lk-mapnote", "data-lk-mapnote": "" }), mapRoot, legend);
  const body = el("div", { class: "lk-body" }, result, mapCol);
  const closeBtn = el("button", { type: "button", class: "ds-close-x", "data-action": "lk-close", "aria-label": "Close Intelligence Lookup", title: "Close", onclick: () => close() }, "×");
  root.append(closeBtn, el("div", { class: "cm-head" }, el("div", {}, el("p", { class: "cm-kicker", text: "Scenario Workspace" }), el("h3", { text: "Intelligence Lookup" }),
    el("p", { class: "sw-small", text: "What is recorded today, for any place: chargers, vehicles, demand estimates, gaps, grid, land and activity. Read-only: it shows the current state at the baseline settings and does not change, or change with, the plan you are editing. Esc closes." }))),
    geoBar, el("div", { class: "lk-step", text: "2 · Information category" }), catBar, groupBar, metricBar, body, tipHost);

  function renderGeo() {
    geoSel.value = st.geoType; const it = items(st.geoType);
    keySel.hidden = st.geoType === "custom"; radiusSel.hidden = st.geoType !== "custom";
    keySel.replaceChildren(...it.map(([v, l]) => el("option", { value: v, selected: v === st.geoKey }, l)));
    geoHint.textContent = st.geoType === "custom" ? (st.custom ? "Click the map to move the centre." : "Click the map to set the centre of the area.") : st.geoType === "discom" ? "Areas are whole district units (ESCOM jurisdictions follow districts); CESC = the five units no K-GIS ESCOM section reaches." : "";
  }
  function renderCats() {
    catBar.replaceChildren(...CATEGORIES.map((c) => el("button", { type: "button", class: `lk-cat${st.cat === c.id ? " is-active" : ""}`, "aria-pressed": String(st.cat === c.id), "data-lk-cat": c.id,
      onclick: () => { st.cat = st.cat === c.id ? null : c.id; st.group = null; st.metric = null; renderCats(); renderResult(); } }, `${c.id}. ${c.label}`)));
    const cat = CATEGORIES.find((c) => c.id === st.cat);
    groupBar.hidden = !cat || !cat.groups; metricBar.hidden = !cat || (cat.groups && !st.group);
    if (cat && cat.groups) groupBar.replaceChildren(...cat.groups.map((g) => el("button", { type: "button", class: `lk-opt lk-group${st.group === g.id ? " is-active" : ""}`, "aria-pressed": String(st.group === g.id), "data-lk-group": g.id,
      onclick: () => { st.group = st.group === g.id ? null : g.id; st.metric = null; renderCats(); renderResult(); } }, g.label)));
    const list = !cat ? [] : cat.groups ? (cat.groups.find((g) => g.id === st.group) || { metrics: [] }).metrics : cat.metrics;
    metricBar.replaceChildren(...list.map((mt) => el("button", { type: "button", class: `lk-opt${st.metric === mt.id ? " is-active" : ""}`, "aria-pressed": String(st.metric === mt.id), "data-lk-metric": mt.id,
      onclick: () => { st.metric = mt.id; renderCats(); renderResult(); } }, el("span", { text: mt.label }), el("small", { text: mt.outs.join(" · ") }))));
  }
  const kpi = (k) => el("div", { class: "gl-kpi lk-kpi" }, el("span", { class: "gl-kpi-t", text: k.label }), el("b", { class: "gl-kpi-v", text: k.value }), k.sub ? el("p", { class: "gl-kpi-s", text: k.sub }) : null);
  const tableEl = (t) => el("div", { class: "sw-table-wrap lk-table" }, el("table", { class: "sw-table" }, el("thead", {}, el("tr", {}, t.cols.map((h, i) => el("th", { scope: "col", class: i ? "num" : null, text: h })))),
    el("tbody", {}, t.rows.map((r, j) => el("tr", { class: t.total && j === t.rows.length - 1 ? "lk-total" : null }, r.map((c, i) => el("td", { class: i ? "num" : "lk-rowhead", text: c })))))), t.more ? el("p", { class: "sw-small", text: t.more }) : null);
  function chartEl(c) {
    const W = 560, rows = c.rows.filter((r) => ok(r.value)), d = c.d ?? (c.kind === "pct" ? 1 : 0), val = (v) => (c.kind === "pct" ? pct(v, d) : `${fmt(v, d)}${c.unit && c.unit !== "×" ? "" : c.unit || ""}`);
    if (!rows.length) return null;
    const s = svg("svg", { class: "gl-svg lk-svg", role: "img", "aria-label": `${c.title}: ${rows.map((r) => `${r.label} ${val(r.value)}`).join("; ")}` });
    if (c.kind === "line") { const H = 220, pad = { l: 56, r: 24, t: 14, b: 26 }, max = Math.max(...rows.map((r) => r.value)) * 1.1 || 1, x = (i) => pad.l + (rows.length === 1 ? 0.5 : i / (rows.length - 1)) * (W - pad.l - pad.r), y = (v) => H - pad.b - (v / max) * (H - pad.t - pad.b);
      s.setAttribute("viewBox", `0 0 ${W} ${H}`);
      for (const t of [0, 0.5, 1]) s.append(svg("line", { x1: pad.l, x2: W - pad.r, y1: y(max * t), y2: y(max * t), class: "gl-grid" }), svg("text", { x: pad.l - 6, y: y(max * t) + 3, class: "gl-ax", "text-anchor": "end" }, fmt(max * t, max < 10 ? 1 : 0)));
      s.append(svg("path", { d: `M${rows.map((r, i) => `${x(i)},${y(r.value)}`).join("L")}`, class: "lk-line" }));
      rows.forEach((r, i) => { const dot = svg("circle", { cx: x(i), cy: y(r.value), r: 4.5, class: `lk-dot${r.note === "partial year" ? " is-partial" : ""}`, tabindex: 0 }); tip.bind(dot, () => [r.label, `${val(r.value)}${c.unit && c.unit !== "×" ? ` ${c.unit}` : ""}`, r.note || ""].filter(Boolean)); s.append(dot, svg("text", { x: x(i), y: H - pad.b + 15, class: "gl-ax", "text-anchor": "middle" }, r.label)); });
      return s; }
    const rowH = 26, lab = 190, H = rows.length * rowH + 8, vals = rows.map((r) => r.value), lo = Math.min(0, ...vals), hi = Math.max(c.kind === "pct" && !c.signed ? 1 : 0, ...vals, c.ref || 0) || 1, x = (v) => lab + ((v - lo) / (hi - lo)) * (W - lab - 70);
    s.setAttribute("viewBox", `0 0 ${W} ${H}`);
    if (c.ref) s.append(svg("line", { x1: x(c.ref), x2: x(c.ref), y1: 0, y2: H, class: "lk-ref" }));
    rows.forEach((r, i) => { const y0 = 4 + i * rowH, x0 = x(Math.min(0, r.value)), w = Math.max(1, Math.abs(x(r.value) - x(0)));
      const bar = svg("rect", { x: x0, y: y0 + 5, width: w, height: rowH - 12, rx: 3, class: `lk-bar${r.value < 0 ? " is-neg" : ""}`, tabindex: 0 });
      tip.bind(bar, () => [r.label, `${val(r.value)}${c.unit && c.unit !== "×" && c.kind !== "pct" ? ` ${c.unit}` : ""}`]);
      s.append(svg("text", { x: lab - 8, y: y0 + rowH / 2 + 3, class: "gl-ax lk-blabel", "text-anchor": "end" }, r.label.length > 32 ? `${r.label.slice(0, 31)}…` : r.label), bar, svg("text", { x: Math.max(x0 + w, x(0)) + 5, y: y0 + rowH / 2 + 3, class: "gl-ax lk-bval" }, val(r.value)));
    });
    return s;
  }
  const KIND = { recorded: "Recorded", observed: "Observed (listed or mapped)", derived: "Derived", estimated: "Estimated", modelled: "Modelled" };
  // A "nothing to show" message that another district, town, ESCOM, corridor or drawn area could answer gets a prominent
  // button to the geography dropdown; messages about data the project does not hold at all ("No airport layer is held") do not.
  const GEO_DEPENDENT = /choose|district|distribution compan|bounded geography|corridor|drawn area|\btown|this area|this geography|this outline|recorded here|this selection|selected area/i;
  // take the officer to the step that is missing: scroll to it, outline it for a moment, focus its first control
  function pointTo(bar, target) {
    bar.scrollIntoView({ block: "center", behavior: "smooth" });
    bar.classList.add("is-attention"); setTimeout(() => bar.classList.remove("is-attention"), 1800);
    if (target) target.focus({ preventScroll: true });
  }
  function chooseGeo() {
    const target = st.geoType === "custom" ? radiusSel : (geoFor() && !geoFor().empty ? geoSel : keySel); // wrong kind of place: the type; no place yet: the place list
    pointTo(geoBar, target);
    try { if (typeof target.showPicker === "function") target.showPicker(); } catch { /* the browser opens pickers only on some elements; focus is enough */ }
  }
  const chooseGeoBtn = () => el("button", { type: "button", class: "lk-choose lk-choose-geo", "data-action": "lk-choose-geo", onclick: chooseGeo }, "Choose a district or area");
  // no metric yet: the category row, then (category G) the group row, then the metric row
  function chooseNextBtn() {
    const cat = CATEGORIES.find((c) => c.id === st.cat), step = !cat ? ["cat", catBar, "Choose an information category"] : cat.groups && !st.group ? ["group", groupBar, "Choose a group"] : ["metric", metricBar, "Choose a metric"];
    return el("button", { type: "button", class: "lk-choose", "data-action": "lk-choose-metric", "data-lk-step": step[0], onclick: () => pointTo(step[1], step[1].querySelector("button")) }, step[2]);
  }
  const noneBlock = (text, mark = true) => el("div", { class: "lk-none-block" }, el("p", { class: "lk-none", "data-lk-none": mark ? "" : null, text }), GEO_DEPENDENT.test(text) ? chooseGeoBtn() : null);
  function renderResult() {
    renderGeo();
    const g = geoFor(), mt = allMetrics().find((x) => x.id === st.metric), note = mapCol.querySelector("[data-lk-mapnote]");
    if (!mt) { result.replaceChildren(el("div", { class: "lk-empty lk-none-block" }, el("p", { text: st.cat ? (CATEGORIES.find((c) => c.id === st.cat).groups && !st.group ? "Choose a group, then one of its metrics." : "Choose a metric.") : "Choose an information category. The geography stays selected as you move between categories and metrics." }), chooseNextBtn()));
      mapCol.hidden = false; note.textContent = st.geoType === "custom" && !st.custom ? "Click the map to set the centre of the area." : ""; drawMap(g, null); return; }
    const head = (r) => el("div", { class: "lk-rhead" }, el("div", {}, el("h4", { text: mt.label }), el("p", { class: "lk-geoline", text: r.geoFree ? "Karnataka (statewide figure: not recorded for smaller areas)" : g ? g.label : "" })),
      r.kind ? el("span", { class: `lk-kind is-${r.kind}`, text: KIND[r.kind] }) : null);
    let r;
    if (!g || g.empty) r = { none: st.geoType === "custom" ? "Click the map to set the centre of the area, then choose its radius." : "Choose a place." };
    else { try { r = RUN[mt.id](g); } catch (err) { r = { none: `This result could not be calculated: ${err.message}` }; } }
    if (r.none !== undefined) { result.replaceChildren(head({}), noneBlock(r.none || "No record held for this selection.")); mapCol.hidden = st.geoType !== "custom"; note.textContent = ""; if (!mapCol.hidden) drawMap(g, null); return; }
    const parts = [head(r), el("p", { class: "lk-meta" }, el("span", { text: `Reference period: ${r.period}` }), el("span", { text: `Source: ${r.source}` }))];
    const ks = [...(r.kpis || []), ...(r.extra || [])]; if (ks.length) parts.push(el("div", { class: "lk-kpis" }, ks.map(kpi)));
    if (r.chart) { const c = chartEl(r.chart); if (c) parts.push(el("section", { class: "gl-chart lk-chart" }, el("div", { class: "gl-chart-head" }, el("h4", { text: r.chart.title })), c)); }
    for (const t of [r.table, r.table2]) if (t && t.rows.length) parts.push(tableEl(t));
    if (parts.length === 2 && !(st.metric && allMetrics().find((x) => x.id === st.metric).outs.includes("MAP") && r.map)) parts.push(noneBlock("No record of this kind falls inside the selected area.", false));
    if (r.notes && r.notes.length) parts.push(el("details", { class: "gl-notes", open: true }, el("summary", { text: "About these figures" }), el("ul", {}, r.notes.filter(Boolean).map((t) => el("li", { text: t })))));
    result.replaceChildren(...parts);
    const wantMap = mt.outs.includes("MAP") && r.map, keep = st.geoType === "custom";
    mapCol.hidden = !(wantMap || keep); note.textContent = wantMap ? "" : keep ? "Map shown to place the drawn area." : "";
    if (!mapCol.hidden) drawMap(g, wantMap ? r.map : null);
  }
  let lastFit = null;
  function drawMap(g, spec) {
    if (!map) map = createScenarioMap(mapRoot, M, { legend, onSelect: (h) => { if (st.geoType === "custom" && h.kind === "place") { st.custom = { lat: h.lat, lon: h.lon }; renderResult(); } } });
    const layers = Object.fromEntries(Object.keys(EMPTY_LAYERS).map((k) => [k, !!(spec && spec.layers && spec.layers[k])]));
    const unit = spec && spec.unit ? valueSpec(spec.unit.values, spec.unit.label, spec.unit.red, spec.unit.d) : null;
    map.render({ view: "custom", out, cmp: out, metric: (spec && spec.metric) || "population", layers, selection: null, params, edit: null, lockEdit: null,
      lookup: { unit, quiet: !unit && !(spec && spec.metric), points: (spec && spec.points) || [], legend: (spec && spec.legend) || [], rings: g && g.rings, circle: g && g.circle, corridor: g && g.samples, pick: st.geoType === "custom" } });
    const fitKey = `${st.geoType}|${st.geoKey}|${st.custom ? `${st.custom.lat},${st.custom.lon},${st.radius}` : ""}`;
    if (fitKey !== lastFit && g && !g.empty) { lastFit = fitKey; const tryFit = (n) => (map.drawn() ? fitGeo(g) : n > 0 && setTimeout(() => tryFit(n - 1), 80)); requestAnimationFrame(() => tryFit(40)); } // the canvas is sized a frame after it is shown
  }
  function fitGeo(g) {
    if (g.circle) return map.fitPoint(g.circle.lat, g.circle.lon, g.circle.km * 1.3);
    const pts = g.rings ? g.rings.flat() : g.samples ? g.samples.map((i) => [M.S.lon[i], M.S.lat[i]]) : null; if (!pts || !pts.length) return map.fitAll();
    const b = boxOf([pts]), [la, lo] = centre(b), half = Math.max(2, (Math.max(b[2] - b[0], b[3] - b[1]) * 111) / 2 * 1.1);
    map.fitPoint(la, lo, half);
  }
  const EMPTY_LAYERS = { roads: 0, chargers: 0, corridorGaps: 0, urbanGaps: 0, underserved: 0, critical: 0, candidates: 0, portfolio: 0, diff: 0, population: 0, kptcl: 0, ulb: 0, kiadb: 0, assembly: 0, publicPremises: 0, nres: 0 };

  async function load() {
    const get = async (u) => { const r = await dbFetch(u); if (!r.ok) throw new Error(`${u} could not be loaded (${r.status})`); return r.json(); };
    [L, OBS, COUNTS] = await Promise.all([get(LAYERS_URL), get(OBS_URL), get(COUNTS_URL).catch(() => null)]);
  }
  async function show() {
    open = true; root.hidden = false; document.body.classList.add("sw-lookup-open"); root.focus();
    if (!L) { result.replaceChildren(el("p", { class: "sw-small", text: "Loading the lookup layers…" })); try { await (loading ||= load()); } catch (err) { result.replaceChildren(el("p", { class: "po-warn", text: err.message })); return; } }
    renderCats(); renderResult();
  }
  function close() { open = false; root.hidden = true; document.body.classList.remove("sw-lookup-open"); }
  root.addEventListener("keydown", (e) => { if (e.key === "Escape" && !e.defaultPrevented) { e.preventDefault(); close(); } });
  return { root, show, close, get open() { return open; }, state: st, ids: allMetrics().map((x) => x.id), run: (id) => { const g = geoFor(); return g && RUN[id] ? RUN[id](g) : null; }, render: renderResult, select: (o) => { Object.assign(st, o); if (L) { renderCats(); renderResult(); } } };
}
