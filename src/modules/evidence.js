import { dbFetch } from "../data-store.js";
const CATALOGUE_URL = "/outputs/web/evidence_catalogue.json";
const PHASE1_URL = "/outputs/phase1/phase1_context_study.json";

// Phase 1 dataset register: how each acquired dataset is used by the engine (role, status, limits)
async function renderPhase1Register(content) {
  try {
    const r = await dbFetch(PHASE1_URL);
    if (!r.ok) return;
    const rows = (await r.json()).datasets || [];
    if (!rows.length) return;
    const box = element("details", "evidence-source phase1-register");
    const sum = element("summary", "evidence-summary");
    const id = element("span", "evidence-identity");
    id.append(element("b", "", "Phase 1 datasets: how each is used in planning"), element("small", "", "S68 / S69 · K-GIS, GHSL, Economic Survey and held documents"));
    sum.append(id, element("span", "evidence-count", `${rows.length} datasets`), element("span", "evidence-status status-available", "register"));
    box.append(sum);
    const wrap = element("div", "gap-table-wrap"), table = element("table", "gap-table"), head = element("tr");
    ["Dataset", "Coverage", "Engine use", "Role", "Status", "Main limitation"].forEach((h) => { const th = element("th", "", h); th.scope = "col"; head.append(th); });
    const thead = element("thead"); thead.append(head);
    const tbody = element("tbody");
    rows.forEach((d) => { const tr = element("tr"); [d.dataset, d.coverage, d.engine_use, d.role, d.status, d.limitation].forEach((v) => tr.append(element("td", "", v))); tbody.append(tr); });
    table.append(thead, tbody); wrap.append(table); box.append(wrap);
    box.append(element("p", "gap-source-note", "Grid proximity is not spare capacity; land ownership is not availability; built-up surface is not charging demand. Integrated options are off by default and switchable in the scenario workspace."));
    content.prepend(box);
  } catch (e) { /* register is optional; the catalogue stands alone */ }
}

// Download the data: open-licence files on the project's GitHub release (scripts/publish_data.py writes the index);
// every other source links to its publisher, because its licence does not clearly allow redistribution.
const DOWNLOADS_URL = "/outputs/web/data_downloads.json";
const mb = (b) => (b >= 1e6 ? `${(b / 1e6).toFixed(1)} MB` : `${Math.max(1, Math.round(b / 1e3))} KB`);
function link(href, text) { const a = element("a", "", text); a.href = href; a.target = "_blank"; a.rel = "noopener"; return a; }
async function renderDownloads(content) {
  try {
    const r = await dbFetch(DOWNLOADS_URL);
    if (!r.ok) return;
    const idx = await r.json(), open = idx.sources.filter((s) => s.files.length), other = idx.sources.filter((s) => !s.files.length);
    const box = element("details", "evidence-source data-downloads");
    box.open = true;
    const sum = element("summary", "evidence-summary"), id = element("span", "evidence-identity");
    id.append(element("b", "", "Download the data"), element("small", "", `Open-licence files, free on GitHub · release ${idx.release.tag}`));
    sum.append(id, element("span", "evidence-count", `${idx.files} files · ${mb(idx.bytes)}`), element("span", "evidence-status status-available", "download"));
    box.append(sum);
    const table = (rows, cols, cell) => {
      const wrap = element("div", "gap-table-wrap"), t = element("table", "gap-table"), head = element("tr"), body = element("tbody"), thead = element("thead");
      cols.forEach((h) => { const th = element("th", "", h); th.scope = "col"; head.append(th); });
      thead.append(head);
      rows.forEach((s) => { const tr = element("tr"); cell(s).forEach((v) => { const td = element("td"); td.append(v); tr.append(td); }); body.append(tr); });
      t.append(thead, body); wrap.append(t); return wrap;
    };
    const name = (s) => { const f = document.createDocumentFragment(); f.append(element("b", "", s.id), ` ${s.name}`); return f; };
    box.append(table(open, ["Source", "Licence", "Files"], (s) => {
      const ul = element("ul", "data-files");
      s.files.forEach((f) => { const li = element("li"), a = link(f.url, f.name); a.title = `SHA-256 ${f.sha256}`; li.append(a, ` ${mb(f.bytes)}`); ul.append(li); });
      return [name(s), s.licence, ul];
    }));
    const rest = element("details", "data-other");
    rest.append(element("summary", "", `${other.length} other sources: get them from the publisher`));
    rest.append(table(other, ["Source", "Licence or terms", "Where to get it"], (s) => [name(s), s.licence || "Not recorded",
      /^https?:\/\//.test(s.source_url) ? link(s.source_url, "Publisher's page") : element("span", "", s.source_url || "Not recorded")]));
    box.append(rest);
    const note = element("p", "gap-source-note");
    note.append("Hover a file for its SHA-256. Keep the attribution each licence asks for: OpenStreetMap under ODbL (copies stay ODbL), India Data Portal under ODC-BY, WorldPop under CC BY 4.0. ",
      link(idx.release.url, "All files on GitHub"), ".");
    box.append(note);
    content.prepend(box);
  } catch (e) { /* the download index is optional; the catalogue stands alone */ }
}

function element(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

function displayCount(source) {
  if (source.record_count === null) return "Not available";
  return `${Number(source.record_count).toLocaleString()} ${source.record_unit}`;
}

function renderSource(source) {
  const card = element("details", "evidence-source");
  const summary = element("summary", "evidence-summary");
  const identity = element("span", "evidence-identity");
  identity.append(element("b", "", source.source_name), element("small", "", `${source.source_id} · ${source.source_type}`));
  const count = element("span", "evidence-count", displayCount(source));
  const badge = element("span", `evidence-status status-${source.availability_status}`, source.availability_status);
  summary.append(identity, count, badge);
  card.append(summary);

  const body = element("div", "evidence-detail");
  const facts = element("dl", "evidence-facts");
  const values = [
    ["Files", source.filenames.length ? source.filenames.join(" · ") : "No local file"],
    ["Geography", source.geographic_coverage],
    ["Time coverage", source.time_coverage || "Not recorded"],
    ["Retrieved", source.retrieval_date || "Not recorded"],
    ["Licence / reuse", source.licence_or_reuse || "Not recorded"],
    ["Data type", source.source_type],
  ];
  values.forEach(([label, value]) => {
    facts.append(element("dt", "", label), element("dd", "", value));
  });
  body.append(facts);
  const limitsTitle = element("h4", "", "Limitations and interpretation");
  const limits = element("ul", "evidence-limitations");
  source.limitations.forEach((limitation) => limits.append(element("li", "", limitation)));
  body.append(limitsTitle, limits);
  card.append(body);
  return card;
}

export async function initEvidenceModule(root) {
  if (!root) return;
  const content = root.querySelector("[data-evidence-content]");
  const search = root.querySelector("#evidence-search");
  const statusFilter = root.querySelector("#evidence-status-filter");
  const resultCount = root.querySelector("#evidence-result-count");
  const list = root.querySelector("#evidence-list");

  try {
    const response = await dbFetch(CATALOGUE_URL);
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    const catalogue = await response.json();
    const sources = catalogue.sources;
    content.hidden = false;
    root.querySelector("[data-evidence-loading]").hidden = true;

    const render = () => {
      const query = search.value.trim().toLowerCase();
      const wantedStatus = statusFilter.value;
      const filtered = sources.filter((source) => {
        const text = [source.source_id, source.source_name, source.geographic_coverage, source.time_coverage, ...source.filenames].join(" ").toLowerCase();
        return (!query || text.includes(query)) && (wantedStatus === "all" || source.availability_status === wantedStatus);
      });
      list.replaceChildren(...filtered.map(renderSource));
      resultCount.textContent = `${filtered.length} of ${sources.length} sources`;
    };

    renderPhase1Register(content).then(() => renderDownloads(content)); // downloads end up first
    search.addEventListener("input", render);
    statusFilter.addEventListener("change", render);
    render();
  } catch (error) {
    content.hidden = true;
    root.querySelector("[data-evidence-loading]").textContent = `Evidence catalogue could not load (${error.message}). Serve the project with python3 -m http.server 8000.`;
  }
}
