import { dbFetch } from "../data-store.js";
// BEE inventory audit summary shown next to the BEE location map.
// Every number is read from the map's build report; nothing is computed or assumed here.
const BEE_REPORT_URL = "/outputs/maps/karnataka_bee_inventory_map_build_report.json";

const fmt = (value) => Number(value).toLocaleString("en-IN");

export async function initBeeInventoryModule(root) {
  if (!root) return;
  const loading = root.querySelector("[data-bee-loading]");
  const content = root.querySelector("[data-bee-content]");
  const set = (id, text) => { root.querySelector(`#${id}`).textContent = text; };
  try {
    const response = await dbFetch(BEE_REPORT_URL);
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    const report = await response.json();
    const a = report.audit;
    const reasons = a.rows_excluded_by_reason;
    set("bee-total-rows", fmt(a.karnataka_bee_rows));
    set("bee-valid-rows", fmt(a.coordinate_valid_rows_plotted));
    set("bee-locations", fmt(a.plotted_map_locations));
    set("bee-locations-note", `Distinct coordinates · ${fmt(a.plotted_locations_with_s19_site_id)} S19 candidate sites + ${fmt(a.plotted_locations_without_s19_site_id)} not in S19`);
    set("bee-excluded-rows", fmt(a.rows_excluded));
    set("bee-excluded-note", `${fmt(reasons.latitude_equals_longitude)} latitude = longitude · ${fmt(a.rows_outside_karnataka_boundary)} outside Karnataka · ${fmt(reasons.missing_coordinate + reasons.non_numeric_coordinate + reasons.out_of_range)} missing or out of range`);
    set("bee-outside-rows", fmt(a.rows_outside_karnataka_boundary));
    set("bee-duplicate-rows", fmt(a.duplicates.rows_in_exact_duplicate_groups));
    set("bee-duplicate-note", `${fmt(a.duplicates.exact_duplicate_groups_among_plotted_rows)} groups of identical rows · flagged, kept`);
    set("bee-suspicious", fmt(a.suspicious.locations_with_nearby_location_within_25m));
    set("bee-suspicious-note", `Locations within 25 m of another · plus ${fmt(a.suspicious.rows_stated_district_differs_from_point)} rows with a district mismatch and ${fmt(a.suspicious.locations_inside_only_one_karnataka_boundary)} boundary disagreements`);
    set("bee-reconciliation", `${report.reconciliation} No row carries an operational status; none is inferred.`);
    content.hidden = false;
    loading.hidden = true;
  } catch (error) {
    content.hidden = true;
    loading.textContent = `BEE inventory audit could not load (${error.message}). Run python3 src/maps/build_karnataka_bee_map.py and serve the project locally.`;
  }
}
