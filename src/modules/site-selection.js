import { dbFetch } from "../data-store.js";
const CANDIDATES_URL = "/outputs/site_selection/candidate_analysis.json";
const ZONES_URL = "/outputs/site_selection/candidate_zones.geojson";

function make(tag, className, text) {
  const element = document.createElement(tag);
  if (className) element.className = className;
  if (text !== undefined && text !== null) element.textContent = String(text);
  return element;
}

function polygonPath(coordinates, project) {
  return coordinates.map((ring) => ring.map((point, index) => {
    const [x, y] = project(point[0], point[1]);
    return `${index ? "L" : "M"}${x.toFixed(2)} ${y.toFixed(2)}`;
  }).join(" ") + " Z").join(" ");
}

function renderZoneMap(svg, geojson, candidateByCode, selectCandidate) {
  const features = geojson.features;
  const points = features.flatMap((feature) => feature.geometry.coordinates.flat(1));
  const lons = points.map((point) => point[0]);
  const lats = points.map((point) => point[1]);
  const minLon = Math.min(...lons); const maxLon = Math.max(...lons);
  const minLat = Math.min(...lats); const maxLat = Math.max(...lats);
  const midLat = (minLat + maxLat) / 2;
  const xScaleFactor = Math.cos(midLat * Math.PI / 180);
  const width = 820; const height = 740; const padding = 26;
  const spanX = Math.max(0.001, (maxLon - minLon) * xScaleFactor);
  const spanY = Math.max(0.001, maxLat - minLat);
  const scale = Math.min((width - padding * 2) / spanX, (height - padding * 2) / spanY);
  const usedWidth = spanX * scale; const usedHeight = spanY * scale;
  const offsetX = (width - usedWidth) / 2; const offsetY = (height - usedHeight) / 2;
  const project = (lon, lat) => [offsetX + (lon - minLon) * xScaleFactor * scale, height - offsetY - (lat - minLat) * scale];
  const title = document.createElementNS("http://www.w3.org/2000/svg", "title");
  title.textContent = "Census 2011 district context and investigation zone";
  const description = document.createElementNS("http://www.w3.org/2000/svg", "desc");
  description.textContent = `${candidateByCode.size} evidence-verification zones are highlighted. District polygons are historical context, not candidate site points.`;
  const group = document.createElementNS("http://www.w3.org/2000/svg", "g");
  features.forEach((feature) => {
    const path = document.createElementNS("http://www.w3.org/2000/svg", "path");
    const code = String(feature.properties.census_2011_district_code);
    const candidate = candidateByCode.get(code);
    path.setAttribute("d", polygonPath(feature.geometry.coordinates, project));
    path.setAttribute("class", candidate ? "candidate-zone-shape" : "candidate-context-shape");
    path.setAttribute("fill-rule", "evenodd");
    path.setAttribute("aria-label", candidate ? `${candidate.candidate_name}; evidence-verification zone` : `${feature.properties.census_2011_district_name}, Census 2011 context boundary`);
    if (candidate) {
      path.setAttribute("tabindex", "0");
      path.setAttribute("role", "button");
      path.addEventListener("click", () => selectCandidate(candidate));
      path.addEventListener("keydown", (event) => {
        if (event.key === "Enter" || event.key === " ") { event.preventDefault(); selectCandidate(candidate); }
      });
      const zoneTitle = document.createElementNS("http://www.w3.org/2000/svg", "title");
      zoneTitle.textContent = `${candidate.candidate_name} · ${candidate.priority_label}`;
      path.append(zoneTitle);
    }
    group.append(path);
  });
  svg.replaceChildren(title, description, group);
}

function renderCandidateDetails(host, candidate) {
  host.replaceChildren();
  host.append(
    make("span", "candidate-priority-tag", candidate.priority_label),
    make("h3", "", candidate.candidate_name),
    make("p", "candidate-unit", candidate.geographic_unit),
    make("p", "candidate-confidence", `Snapshot record-absence confidence: ${candidate.confidence.snapshot_record_absence}`),
    make("p", "candidate-confidence candidate-confidence-low", `Confidence about actual infrastructure shortage: ${candidate.confidence.actual_infrastructure_shortage}`),
  );
  const evidence = make("div", "candidate-evidence");
  evidence.append(make("h4", "", "Evidence supporting review"));
  const list = make("ul", "");
  candidate.evidence_supporting_consideration.forEach((item) => list.append(make("li", "", item)));
  evidence.append(list);
  host.append(evidence);
  const missing = make("div", "candidate-evidence");
  missing.append(make("h4", "", "Missing evidence / limitations"));
  const limitations = make("ul", "");
  candidate.data_limitations.forEach((item) => limitations.append(make("li", "", item)));
  missing.append(limitations);
  host.append(missing);
  const checks = make("details", "candidate-field-checks");
  checks.append(make("summary", "", "Required field checks before site assessment"));
  const checksList = make("ul", "");
  candidate.field_verification_requirements.forEach((item) => checksList.append(make("li", "", item)));
  checks.append(checksList);
  host.append(checks);
}

function renderMethod(host, analysis) {
  host.replaceChildren();
  host.append(make("p", "", analysis.methodology.method));
  host.append(make("p", "", analysis.weight_sensitivity));
  host.append(make("p", "", `Demand join applied: ${analysis.demand_join_applied ? "yes" : "no"}. ${analysis.demand_join_reason}`));
  const limits = make("ul", "");
  analysis.methodology.limitations.forEach((text) => limits.append(make("li", "", text)));
  host.append(limits);
}

export async function initSiteSelectionModule(root) {
  if (!root) return;
  const loading = root.querySelector("[data-site-loading]");
  const content = root.querySelector("[data-site-content]");
  try {
    const [candidateResponse, zonesResponse] = await Promise.all([dbFetch(CANDIDATES_URL), dbFetch(ZONES_URL)]);
    if (!candidateResponse.ok || !zonesResponse.ok) throw new Error(`HTTP ${candidateResponse.status}/${zonesResponse.status}`);
    const [analysis, zones] = await Promise.all([candidateResponse.json(), zonesResponse.json()]);
    const byCode = new Map(analysis.candidate_zones.map((candidate) => [candidate.census_2011_district_code, candidate]));
    const list = root.querySelector("#site-candidate-list");
    const details = root.querySelector("#site-candidate-detail");
    list.replaceChildren();
    root.querySelector("#site-method-content").replaceChildren();
    if (!analysis.candidate_zones.length) {
      list.append(make("p", "", "No district qualifies under the stated no-record rule in this data snapshot."));
      details.textContent = "This is a rule-based evidence result, not a finding that all districts are adequately served.";
    } else {
      analysis.candidate_zones.forEach((candidate) => {
        const button = make("button", "site-candidate-button");
        button.type = "button";
        button.append(make("b", "", candidate.candidate_name), make("small", "", candidate.priority_label));
        button.addEventListener("click", () => renderCandidateDetails(details, candidate));
        list.append(button);
      });
      renderCandidateDetails(details, analysis.candidate_zones[0]);
    }
    renderZoneMap(root.querySelector("#site-zone-map"), zones, byCode, (candidate) => renderCandidateDetails(details, candidate));
    renderMethod(root.querySelector("#site-method-content"), analysis);
    loading.hidden = true;
    content.hidden = false;
  } catch (error) {
    loading.textContent = `Candidate-zone data could not load (${error.message}). Regenerate the site-selection outputs and serve the project locally.`;
  }
}
