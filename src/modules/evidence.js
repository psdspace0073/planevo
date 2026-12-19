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

// Downloads and previews inside each card: open-licence files sit on the project's GitHub release (scripts/publish_data.py
// writes the index, with the first rows of each file); a source whose licence does not clearly allow redistribution links to its publisher.
const DOWNLOADS_URL = "/outputs/web/data_downloads.json";
const mb = (b) => (b >= 1e6 ? `${(b / 1e6).toFixed(1)} MB` : `${Math.max(1, Math.round(b / 1e3))} KB`);
function link(href, text) { const a = element("a", "", text); a.href = href; a.target = "_blank"; a.rel = "noopener"; return a; }
// "S02/S10/S11" and "S29–S35" -> the register IDs a catalogue card covers
function idsOf(sourceId) {
  return String(sourceId).split("/").flatMap((part) => {
    const m = part.trim().match(/^S(\d+)\D+S(\d+)$/);
    if (!m) return [part.trim()];
    return Array.from({ length: +m[2] - +m[1] + 1 }, (_, i) => `S${String(+m[1] + i).padStart(2, "0")}`);
  });
}
const REGISTER_STATUS = { acquired: "available", derived: "available", verified_and_acquired: "available", acquired_provenance_incomplete: "partial", verified_but_not_acquired: "pending", inaccessible: "unavailable" };
// a card for a register source the curated catalogue does not describe
function cardFromRegister(s) {
  return { source_id: s.id, source_name: s.name, source_type: s.publisher, filenames: s.files.map((f) => f.name), geographic_coverage: s.geography,
    time_coverage: s.period, retrieval_date: (s.retrieved_at || "").slice(0, 10), licence_or_reuse: s.licence, record_count: null, record_unit: "",
    availability_status: REGISTER_STATUS[s.status] || "available", limitations: s.limitations ? [s.limitations] : [],
    count_text: s.files.length ? `${s.files.length} file${s.files.length === 1 ? "" : "s"} to download · ${mb(s.files.reduce((t, f) => t + f.bytes, 0))}` : "Get it from the publisher" };
}
function previewTable(p) {
  if (p.lines) { const pre = element("pre", "data-preview-lines"); pre.textContent = p.lines.join("\n"); return pre; }
  const wrap = element("div", "gap-table-wrap data-preview"), t = element("table", "gap-table"), thead = element("thead"), head = element("tr"), body = element("tbody");
  p.columns.forEach((c) => { const th = element("th", "", c); th.scope = "col"; head.append(th); });
  thead.append(head);
  p.rows.forEach((r) => { const tr = element("tr"); r.forEach((v) => tr.append(element("td", "", v))); body.append(tr); });
  t.append(thead, body); wrap.append(t); return wrap;
}
// Download and Preview sections of one card (built when the card is first opened)
function dataSections(entries) {
  const frag = document.createDocumentFragment();
  if (!entries.length) return frag;
  frag.append(element("h4", "", "Download"));
  const files = entries.flatMap((s) => s.files);
  if (files.length) {
    const ul = element("ul", "data-files");
    files.forEach((f) => { const li = element("li"), a = link(f.url, f.name); a.title = `SHA-256 ${f.sha256}`; li.append(a, element("small", "", ` ${mb(f.bytes)}`)); ul.append(li); });
    frag.append(ul, element("p", "gap-source-note", "Free from the project's GitHub release. Hover a file for its SHA-256 and keep the attribution its licence asks for."));
    if (entries.some((s) => s.files.length && !s.terms_confirmed)) {
      frag.append(element("p", "gap-source-note data-terms-note", "Reuse terms not stated or not confirmed by the publisher. Provided as-is for research and reference; all rights stay with the publisher. Check the publisher's terms before reuse; a file is removed on the rights holder's request."));
    }
  }
  entries.filter((s) => !s.files.length).forEach((s) => {
    const p = element("p", "gap-source-note");
    p.append(`${s.id} is not copied here. ${s.note || ""} `,
      /^https?:\/\//.test(s.source_url) ? link(s.source_url, "Get it from the publisher") : "It is derived in this project; rebuild it from its inputs (see configs/source_register.csv)", ".");
    frag.append(p);
  });
  const previews = files.filter((f) => f.preview);
  if (previews.length) {
    frag.append(element("h4", "", "Preview"));
    const holder = element("div");
    const show = (f) => holder.replaceChildren(element("p", "gap-source-note", `First rows of ${f.name}`), previewTable(f.preview));
    if (previews.length > 1) {
      const pick = element("select", "data-preview-pick");
      pick.setAttribute("aria-label", "File to preview");
      previews.forEach((f, i) => { const o = element("option", "", f.name); o.value = i; pick.append(o); });
      pick.addEventListener("change", () => show(previews[+pick.value]));
      frag.append(pick);
    }
    show(previews[0]);
    frag.append(holder);
  }
  return frag;
}

function element(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

function displayCount(source) {
  if (source.count_text) return source.count_text;
  if (source.record_count === null) return "Not available";
  return `${Number(source.record_count).toLocaleString()} ${source.record_unit}`;
}

function renderSource(source, entries = []) {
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
  card.addEventListener("toggle", () => { if (card.open && !card.dataset.filled) { card.dataset.filled = "1"; body.append(dataSections(entries)); } });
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
    let index = { sources: [] };
    try { const d = await dbFetch(DOWNLOADS_URL); if (d.ok) index = await d.json(); } catch (e) { /* downloads are optional */ }
    const byId = new Map(index.sources.map((s) => [s.id, s]));
    const covered = new Set(catalogue.sources.flatMap((s) => idsOf(s.source_id)));
    const sources = [...catalogue.sources, ...index.sources.filter((s) => !covered.has(s.id)).map(cardFromRegister)];
    const entriesOf = (source) => idsOf(source.source_id).map((id) => byId.get(id)).filter(Boolean);
    content.hidden = false;
    root.querySelector("[data-evidence-loading]").hidden = true;

    const render = () => {
      const query = search.value.trim().toLowerCase();
      const wantedStatus = statusFilter.value;
      const filtered = sources.filter((source) => {
        const text = [source.source_id, source.source_name, source.geographic_coverage, source.time_coverage, ...source.filenames].join(" ").toLowerCase();
        return (!query || text.includes(query)) && (wantedStatus === "all" || source.availability_status === wantedStatus);
      });
      list.replaceChildren(...filtered.map((source) => renderSource(source, entriesOf(source))));
      resultCount.textContent = `${filtered.length} of ${sources.length} sources`;
    };

    renderPhase1Register(content);
    search.addEventListener("input", render);
    statusFilter.addEventListener("change", render);
    render();
  } catch (error) {
    content.hidden = true;
    root.querySelector("[data-evidence-loading]").textContent = `Evidence catalogue could not load (${error.message}). Serve the project with python3 -m http.server 8000.`;
  }
}
