import { dbFetch } from "../data-store.js";
const COVERAGE_URL = "/outputs/gap_analysis/coverage_analysis.json";
const INVENTORY_URL = "/outputs/gap_analysis/charging_inventory.json";
const PAGE_SIZE = 50;

function node(tag, className, text) {
  const item = document.createElement(tag);
  if (className) item.className = className;
  if (text !== undefined && text !== null) item.textContent = String(text);
  return item;
}

function percent(value) {
  return value === null || value === undefined ? "—" : `${(value * 100).toFixed(1)}%`;
}

function display(value, fallback = "Not recorded") {
  return value === null || value === undefined || value === "" ? fallback : String(value);
}

function renderDistricts(root, coverage) {
  const body = root.querySelector("#gap-district-rows");
  const sorted = [...coverage.districts].sort((a, b) => {
    const aEmpty = a.evidence_status === "no_records_in_selected_snapshots";
    const bEmpty = b.evidence_status === "no_records_in_selected_snapshots";
    return Number(bEmpty) - Number(aEmpty) || a.census_2011_district_name.localeCompare(b.census_2011_district_name);
  });
  body.replaceChildren();
  sorted.forEach((district) => {
    const row = document.createElement("tr");
    if (district.evidence_status === "no_records_in_selected_snapshots") row.className = "gap-no-record-row";
    row.append(
      node("th", "", district.census_2011_district_name),
      node("td", "gap-num", district.ocm_record_count),
      node("td", "gap-num", district.osm_record_count),
      node("td", "", district.evidence_status === "no_records_in_selected_snapshots" ? "No records in these snapshots · verify" : "Records present · completeness unknown"),
      node("td", "gap-boundary-note", district.boundary_note || "2011 district polygon"),
    );
    body.append(row);
  });
  root.querySelector("#gap-district-caption").textContent = `${coverage.overview.districts_with_records_in_either_snapshot} of ${coverage.overview.district_polygons} districts have at least one assigned record`;
}

function renderConcentration(root, coverage) {
  const host = root.querySelector("#gap-concentration");
  if (!host) return;
  host.replaceChildren();
  ["OCM", "OSM"].forEach((source) => {
    const group = node("section", "gap-source-concentration");
    const top = node("h4", "", `${source} · ${coverage.concentration.denominators[source]} district-assigned records`);
    group.append(top);
    coverage.concentration.top_districts_by_source[source].forEach((entry) => {
      const line = node("div", "gap-bar-row");
      const label = node("span", "gap-bar-label", entry.census_2011_district_name);
      const track = node("span", "gap-bar-track");
      const bar = node("i", `gap-bar-fill gap-bar-${source.toLowerCase()}`);
      bar.style.width = `${Math.max(0, Math.min(100, (entry.share_of_district_assigned_records || 0) * 100))}%`;
      track.append(bar);
      line.append(label, track, node("b", "gap-bar-value", `${entry.record_count} · ${percent(entry.share_of_district_assigned_records)}`));
      group.append(line);
    });
    host.append(group);
  });
}

function renderQuality(root, coverage) {
  const host = root.querySelector("#gap-quality");
  host.replaceChildren();
  ["OCM", "OSM"].forEach((source) => {
    const section = node("section", "gap-source-quality");
    section.append(node("h4", "", `${source} · ${coverage.source_quality[source].record_count} records`));
    Object.values(coverage.source_quality[source].fields).forEach((field) => {
      const row = node("div", "gap-quality-row");
      row.append(
        node("span", "", field.label),
        node("b", "", `${field.missing_count.toLocaleString()} missing`),
        node("small", "", `${percent(field.missing_fraction)} of source rows`),
      );
      section.append(row);
    });
    host.append(section);
  });
}

function recordName(record) {
  const attrs = record.attributes;
  return [attrs.name, attrs.operator].filter(Boolean).join(" · ") || "Name/operator not recorded";
}

function recordGeography(record) {
  return record.geography.census_2011_district_name || "Not assigned to 2011 district";
}

function recordStatus(record, source) {
  if (source === "OCM") return `OCM reported: ${display(record.attributes.reported_status)}`;
  return `Operational status: not recorded · Access: ${display(record.attributes.access_class, "unknown")}`;
}

function renderRecords(root, allRecords, page = 0) {
  const source = root.querySelector("#gap-source-filter").value;
  const query = root.querySelector("#gap-record-search").value.trim().toLowerCase();
  const filtered = allRecords.filter((record) => {
    const sourceName = record.source_id.startsWith("S13") ? "OCM" : "OSM";
    const attributes = record.attributes;
    const haystack = [
      sourceName,
      record.record_id,
      recordName(record),
      recordGeography(record),
      recordStatus(record, sourceName),
      ...(record.missing_attributes || []),
    ].join(" ").toLowerCase();
    return (source === "ALL" || source === sourceName) && (!query || haystack.includes(query));
  });
  const body = root.querySelector("#gap-record-rows");
  body.replaceChildren();
  filtered.slice(0, (page + 1) * PAGE_SIZE).forEach((record) => {
    const sourceName = record.source_id.startsWith("S13") ? "OCM" : "OSM";
    const row = document.createElement("tr");
    const coordinates = `${record.coordinates.latitude.toFixed(5)}, ${record.coordinates.longitude.toFixed(5)}`;
    const missing = record.missing_attributes?.length ? record.missing_attributes.join(", ") : "Selected fields recorded";
    row.append(
      node("td", "", `${sourceName} · ${record.record_id}`),
      node("td", "", recordName(record)),
      node("td", "gap-coordinates", coordinates),
      node("td", "", recordGeography(record)),
      node("td", "", recordStatus(record, sourceName)),
      node("td", "gap-missing", missing),
    );
    body.append(row);
  });
  const shown = Math.min(filtered.length, (page + 1) * PAGE_SIZE);
  root.querySelector("#gap-inventory-count").textContent = `${shown.toLocaleString()} shown · ${filtered.length.toLocaleString()} matching source records`;
  let more = root.querySelector("#gap-record-more");
  if (!more) {
    more = node("button", "gap-more-button", "Show more records");
    more.type = "button";
    more.id = "gap-record-more";
    root.querySelector(".gap-record-wrap").after(more);
    more.addEventListener("click", () => {
      const current = Number(more.dataset.page || "0") + 1;
      more.dataset.page = String(current);
      renderRecords(root, allRecords, current);
    });
  }
  more.dataset.page = String(page);
  more.hidden = shown >= filtered.length;
}

function renderMethodology(root, coverage, inventory) {
  const host = root.querySelector("#gap-methodology");
  host.replaceChildren();
  const facts = node("ul", "gap-method-list");
  facts.append(
    node("li", "", `Spatial assignment uses the existing map builder's point-in-polygon operation against ${inventory.district_assignment.boundary_count} Census 2011 district polygons.`),
    node("li", "", `${inventory.possible_cross_source_overlaps.count} cross-source pairs within ${inventory.possible_cross_source_overlaps.radius_m} m are proximity flags only; no records are merged or confirmed duplicates.`),
    node("li", "", `Records not assigned to a district: OCM ${coverage.overview.unassigned_ocm_records}; OSM ${coverage.overview.unassigned_osm_records}.`),
    node("li", "", "The Census 2011 boundary source licence/retrieval details have not been verified; review terms before redistributing derived spatial products."),
    node("li", "", "No RTO-to-district mapping, demand-to-charger ratio, charger utilization estimate, or infrastructure shortage score is calculated."),
    node("li", "", "OCM is crowd-sourced; OSM is volunteered mapping. Neither source is guaranteed complete or independently field-verified."),
    node("li", "", "BEE S18/S19 and statewide government aggregates are not added to these source-layer totals: their record units, coordinate-grouping, completeness or operational status are not comparable."),
  );
  host.append(facts);
  coverage.indicators.forEach((indicator) => {
    const card = node("article", "gap-indicator-method");
    card.append(node("h4", "", indicator.id.replaceAll("_", " ")));
    card.append(node("p", "", indicator.definition));
    card.append(node("p", "", `Formula: ${indicator.formula}`));
    card.append(node("p", "", `Inputs: ${indicator.inputs.join(", ")}`));
    card.append(node("p", "", `Assumptions: ${indicator.assumptions.join(" ")}`));
    card.append(node("p", "", `Confidence: ${indicator.confidence}`));
    card.append(node("p", "", `Limitations: ${indicator.limitations.join(" ")}`));
    host.append(card);
  });
  coverage.comparisons_omitted.forEach((comparison) => {
    const card = node("article", "gap-indicator-method gap-omitted-method");
    card.append(node("h4", "", `Omitted · ${comparison.comparison}`));
    card.append(node("p", "", comparison.reason));
    host.append(card);
  });
}

export async function initGapAnalysisModule(root) {
  if (!root) return;
  const loading = root.querySelector("[data-gap-loading]");
  const content = root.querySelector("[data-gap-content]");
  try {
    const [coverageResponse, inventoryResponse] = await Promise.all([dbFetch(COVERAGE_URL), dbFetch(INVENTORY_URL)]);
    if (!coverageResponse.ok || !inventoryResponse.ok) {
      throw new Error(`HTTP ${coverageResponse.status}/${inventoryResponse.status}`);
    }
    const [coverage, inventory] = await Promise.all([coverageResponse.json(), inventoryResponse.json()]);
    const counts = inventory.source_counts;
    // The KPI strip, record map and concentration panel were removed from the portal (Portion 1); completeness, district coverage and the inventory remain.
    const set = (sel, text) => { const node = root.querySelector(sel); if (node) node.textContent = text; };
    set("#gap-ocm-total", counts.OCM.toLocaleString());
    set("#gap-osm-total", counts.OSM.toLocaleString());
    set("#gap-district-total", coverage.overview.district_polygons.toLocaleString());
    set("#gap-empty-district-total", coverage.overview.districts_with_no_records_in_either_snapshot.toLocaleString());
    renderDistricts(root, coverage);
    renderConcentration(root, coverage);
    renderQuality(root, coverage);
    const allRecords = [...inventory.sources.OCM.records, ...inventory.sources.OSM.records];
    renderRecords(root, allRecords);
    root.querySelector("#gap-source-filter").addEventListener("change", () => renderRecords(root, allRecords));
    root.querySelector("#gap-record-search").addEventListener("input", () => renderRecords(root, allRecords));
    renderMethodology(root, coverage, inventory);
    loading.hidden = true;
    content.hidden = false;
  } catch (error) {
    loading.textContent = `Coverage analysis could not load (${error.message}). Regenerate outputs and serve this project from its root directory.`;
  }
}
