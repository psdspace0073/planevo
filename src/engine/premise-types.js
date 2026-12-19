// Candidate premise taxonomy (Portion 8, parameter 64). The table is configs/prediction_engine.json planner.premise_types,
// the same one Python's planner.premise_type_of / selected_types read. Pure functions, no DOM.
const GOVT = ["townhall", "public_building", "courthouse", "police", "fire_station", "post_office"];
// bundles built before Portion 8 carry no taxonomy: the previous five options, unchanged
const LEGACY = { value: ["fuel", "parking", "bus_station", "government"], legacy_keys: {}, hosting_statuses: {},
  types: { fuel: { label: "Fuel stations", group: "public", kinds: ["fuel"] }, parking: { label: "Public parking", group: "public", kinds: ["parking"] },
    bus_station: { label: "Bus stations", group: "public", kinds: ["bus_station"] }, government: { label: "Government premises", group: "public", kinds: GOVT },
    kgis_public: { label: "K-GIS public transport premises (S69)", group: "public", kinds: ["stu_bus_terminal", "stu_depot", "stu_vacant_land", "truck_terminal", "railway_station", "metro_station"] } } };

export const taxonomy = (cfg) => cfg.planner.premise_types || LEGACY;

/** kind -> premise type key: the first type whose kinds list it (Python premise_type_of). */
export function typeOfKind(tax) { const m = new Map(); for (const [t, s] of Object.entries(tax.types)) for (const k of s.kinds) if (!m.has(k)) m.set(k, t); return m; }

/** Selected keys with legacy keys expanded (a saved plan with 'kgis_public' keeps all three K-GIS types). */
export function expandKinds(sel, tax) { const out = new Set(); for (const k of sel) for (const x of (tax.legacy_keys || {})[k] || [k]) out.add(x); return out; }

/** Hosting / deployability status of a candidate premise (planner.premise_types.hosting_statuses). */
export function hostingOf(c, params) {
  const ov = (params["plan.accessOverrides"] || {})[c.id];
  if (c.accessStatus === "excluded" || (params["plan.locks"] && params["plan.locks"].excluded.includes(c.id))) return "not_available";
  if (ov) return "agreement_confirmed";
  return c.hosting || "potential_host";
}

/** Ownership as far as the sources show it. Never verified: always labelled presumed. */
export function ownershipOf(c, category, tax) {
  const t = typeOfKind(tax).get(c.kind), s = t && tax.types[t];
  if (s && s.group === "commercial") return "Private commercial (presumed from premise type; owner not identified)";
  if (category === "A") return "Government (presumed from premise type)";
  if (category === "B") return "PSU, STU or municipal (presumed from tags or source)";
  return "Unknown";
}
