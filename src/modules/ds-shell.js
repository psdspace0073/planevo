// Design-system shell (EV Infra Master UI/UX Design System v1.0): the pieces that sit around the existing modules.
//  - top bar: scenario switch (Low / Central / High = demand.quantile) and the data as-of date (p.12)
//  - command bar, Ctrl/Cmd+K: Go to / Actions / Ask Copilot groups (p.09; pattern of cmdk, https://cmdk.paco.me, MIT, rebuilt without React)
//  - keyboard map (p.12): 1-3 sections, / Copilot, ? shortcuts, Esc closes the top-most overlay
//  - toast, bottom centre, 6 s (p.15), tile-assembly loader for the first engine load (p.15, p.26; Ref 19 uiverse.io/alexruix/neat-tiger-82, MIT)
//  - "View as table" for the workspace map (p.18) and the "listed to usable" waterfall (p.14, p.19), with unknown shown as unknown
// It only reads the workspace through its public handle (root.__sw) and its events; no engine code is touched.

const h = (tag, attrs = {}, ...kids) => {
  const n = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) { if (v === null || v === undefined || v === false) continue; if (k === "text") n.textContent = v; else if (k.startsWith("on")) n.addEventListener(k.slice(2), v); else n.setAttribute(k, v === true ? "" : v); }
  n.append(...kids.flat().filter((x) => x !== null && x !== undefined && x !== false));
  return n;
};
const fmt = (v, d = 0) => (v === null || v === undefined || Number.isNaN(v) ? "unknown" : Number(v).toLocaleString("en-IN", { maximumFractionDigits: d, minimumFractionDigits: d }));
const ws = () => document.querySelector("#scenario-workspace");
const sw = () => (ws() || {}).__sw;
const typing = (t) => t && (/^(INPUT|SELECT|TEXTAREA)$/.test(t.tagName) || t.isContentEditable);

// ---------- toast (p.15: action succeeded, bottom centre, 6 s)
let toastHost = null;
export function toast(text) {
  if (!toastHost) { toastHost = h("div", { class: "ds-toasts", role: "status", "aria-live": "polite" }); document.body.append(toastHost); }
  const t = h("div", { class: "ds-toast", text }); toastHost.append(t);
  setTimeout(() => { t.classList.add("is-leaving"); setTimeout(() => t.remove(), 220); }, 6000);
}

// ---------- top bar: floating search
function topBar(header) {
  const search = h("button", { type: "button", class: "ds-search-btn", "aria-label": "Search and commands (Ctrl+K)", title: "Search and commands (Ctrl+K)", onclick: () => openCommand() },
    h("span", { "aria-hidden": "true", text: "⌕" }), h("span", { class: "ds-search-label", text: "Search" }));
  header.append(h("div", { class: "ds-topctl" }, search));
}

// recalculations are counted on the workspace root (data-recalc-count)
function onRecalc(fn) {
  const go = () => { const r = ws(); if (!r) return; new MutationObserver(fn).observe(r, { attributes: true, attributeFilter: ["data-recalc-count"] }); };
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", go); else go();
}

// ---------- command bar (p.09): 560 wide, centred, over a 40% Navy scrim; Go to / Actions / Ask Copilot
let cmd = null;
function commands(q) {
  const s = sw(), items = [];
  const go = (label, hint, run) => items.push({ group: "Go to", label, hint, run });
  const act = (label, hint, run) => items.push({ group: "Actions", label, hint, run });
  const scrollTo = (sel) => () => document.querySelector(sel)?.scrollIntoView({ behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth" });
  go("01 Overview", "Section", scrollTo("#home")); go("02 Scenario workspace", "Section", scrollTo("#scenario-workspace")); go("03 Evidence & data", "Section", scrollTo("#evidence-data"));
  if (s) {
    (s.state.out?.shortage?.rows || []).forEach((r, i) => go(r.name, "District unit", () => { scrollTo("#scenario-workspace")(); s.selectUnit(i, true); }));
    document.querySelectorAll("#scenario-workspace [data-tab]").forEach((b) => b.textContent.trim() && go(b.textContent.trim(), "Workspace tab", () => { scrollTo("#scenario-workspace")(); b.click(); }));
    document.querySelectorAll("#scenario-workspace [data-phase]").forEach((b) => b.textContent.trim() && go(b.textContent.trim().replace(/\s+/g, " "), "Phase", () => { scrollTo("#scenario-workspace")(); b.click(); }));
    [["p10", "Low"], ["p50", "Central"], ["p90", "High"]].forEach(([v, l]) => act(`Scenario: ${l}`, "Forecast level", () => s.setParam("demand.quantile", v)));
    for (const [a, label] of [["expand-map", "Expand or restore the map"], ["compare-mode", "Compare mode"], ["reset", "Reset to baseline (asks to confirm)"], ["export-geojson", "Export GeoJSON"], ["export-csv", "Export sites as CSV"], ["panel-plans", "Saved plans"], ["panel-history", "History"]]) {
      const b = document.querySelector(`#scenario-workspace [data-action="${a}"]`); if (b) act(label, "Workspace", () => { scrollTo("#scenario-workspace")(); b.click(); });
    }
    const am = document.querySelector('#scenario-workspace [data-action="analyst-mode"]'); if (am) act(am.getAttribute("aria-pressed") === "true" ? "Simple view (Analyst mode off)" : "Analyst mode", "Workspace mode", () => am.click());
  }
  document.querySelectorAll("#evidence-list [data-source-id], #evidence-list article").forEach((a) => { const t = (a.querySelector("h3, h4, b, strong") || a).textContent.trim().slice(0, 80); if (t) go(t, "Evidence", () => { document.querySelector("#evidence-data")?.scrollIntoView(); a.scrollIntoView({ block: "center" }); }); });
  const words = q.toLowerCase().split(/\s+/).filter(Boolean);
  const hit = words.length ? items.filter((it) => words.every((w) => `${it.label} ${it.hint}`.toLowerCase().includes(w))) : items.filter((it) => it.hint === "Section" || it.group === "Actions");
  const out = hit.slice(0, 40);
  if (q.trim()) out.push({ group: "Ask Copilot", label: `Ask Copilot: ${q.trim()}`, hint: "/", run: () => askCopilot(q.trim()) });
  return out;
}
function openCommand() {
  if (cmd) return;
  const back = document.activeElement;
  const input = h("input", { type: "text", class: "ds-cmd-input", role: "combobox", "aria-expanded": "true", "aria-controls": "ds-cmd-list", "aria-autocomplete": "list", "aria-label": "Search districts, tabs, evidence and actions", placeholder: "Search districts, tabs, evidence, actions…" });
  const list = h("div", { class: "ds-cmd-list", id: "ds-cmd-list", role: "listbox" });
  const box = h("div", { class: "ds-cmd", role: "dialog", "aria-modal": "true", "aria-label": "Command bar" }, input, list, h("p", { class: "ds-cmd-foot", text: "↑ ↓ move · Enter runs · Esc closes" }));
  const scrim = h("div", { class: "ds-scrim", onmousedown: (e) => { if (e.target === scrim) close(); } }, box);
  let rows = [], at = 0;
  const close = () => { scrim.remove(); cmd = null; back?.focus?.(); };
  const run = (i) => { const r = rows[i]; if (!r) return; close(); r.run(); };
  const draw = () => {
    rows = commands(input.value); at = Math.min(at, Math.max(0, rows.length - 1)); list.replaceChildren();
    let g = null;
    rows.forEach((r, i) => {
      if (r.group !== g) { g = r.group; list.append(h("div", { class: "ds-cmd-group", role: "presentation", text: g })); }
      list.append(h("div", { class: `ds-cmd-item${i === at ? " is-active" : ""}`, role: "option", id: `ds-cmd-${i}`, "aria-selected": String(i === at), onmousemove: () => { if (at !== i) { at = i; draw(); } }, onclick: () => run(i) }, h("span", { text: r.label }), h("small", { text: r.hint })));
    });
    if (!rows.length) list.append(h("p", { class: "ds-cmd-empty", text: "Nothing matches. Try a district name, a tab or an action." }));
    input.setAttribute("aria-activedescendant", rows.length ? `ds-cmd-${at}` : "");
    list.querySelector(".is-active")?.scrollIntoView({ block: "nearest" });
  };
  input.addEventListener("input", () => { at = 0; draw(); });
  input.addEventListener("keydown", (e) => {
    if (e.key === "ArrowDown") { e.preventDefault(); at = Math.min(rows.length - 1, at + 1); draw(); }
    else if (e.key === "ArrowUp") { e.preventDefault(); at = Math.max(0, at - 1); draw(); }
    else if (e.key === "Enter") { e.preventDefault(); run(at); }
    else if (e.key === "Escape") { e.preventDefault(); e.stopPropagation(); close(); }
    else if (e.key === "Tab") e.preventDefault(); // focus stays in the dialog
  });
  document.body.append(scrim); cmd = scrim; draw(); input.focus();
}

// ---------- EV Copilot = the planning assistant panel of the workspace
function askCopilot(text) {
  const btn = document.querySelector('#scenario-workspace [data-action="panel-assistant"]'); if (!btn) return;
  if (btn.getAttribute("aria-expanded") !== "true") btn.click();
  const ta = document.querySelector("#sw-panel-assistant textarea");
  if (!ta) return;
  if (text) { ta.value = text; if (!ta.disabled) document.querySelector('#sw-panel-assistant [data-action="assistant-send"]')?.click(); }
  ta.focus();
}

// ---------- keyboard map (p.12) and its help popover
function shortcutsHelp() {
  const existing = document.querySelector(".ds-keys"); if (existing) { existing.remove(); return; }
  const rows = [["Ctrl K", "Command bar"], ["/", "Open EV Copilot"], ["1 – 3", "Go to section 01 – 03"], ["?", "Show or hide these shortcuts"], ["Esc", "Close the top-most overlay"]];
  const pop = h("div", { class: "ds-keys", role: "dialog", "aria-label": "Keyboard shortcuts" }, h("b", { text: "Keyboard shortcuts" }), h("table", {}, h("tbody", {}, rows.map(([k, a]) => h("tr", {}, h("th", { scope: "row" }, h("kbd", { text: k })), h("td", { text: a }))))));
  document.body.append(pop);
}
function keys() {
  document.addEventListener("keydown", (e) => {
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") { e.preventDefault(); openCommand(); return; }
    if (e.key === "Escape") { document.querySelector(".ds-keys")?.remove(); return; }
    if (e.ctrlKey || e.metaKey || e.altKey || typing(e.target) || cmd) return;
    const sec = { 1: "#home", 2: "#scenario-workspace", 3: "#evidence-data" }[e.key];
    if (sec) { e.preventDefault(); document.querySelector(sec)?.scrollIntoView(); document.querySelector(sec)?.focus?.({ preventScroll: true }); }
    else if (e.key === "/") { e.preventDefault(); document.querySelector("#scenario-workspace")?.scrollIntoView(); askCopilot(""); }
    else if (e.key === "?") { e.preventDefault(); shortcutsHelp(); }
  });
}

// ---------- tile-assembly loader while the engine bundle loads (shown after 1 s, so fast loads never see it)
function loader() {
  const host = document.querySelector("#scenario-workspace [data-sw-root]"); if (!host || ws()?.dataset.ready === "true") return;
  host.prepend(h("div", { class: "ds-tiles-loader", role: "status", "aria-label": "Assembling Karnataka: loading the engine bundle" },
    h("div", { class: "ds-tiles", "aria-hidden": "true" }, h("i"), h("i"), h("i")), h("span", { text: "Assembling Karnataka · loading the engine bundle" })));
}

// ---------- map "View as table" (p.18): same rows as the map colours, linked to the map selection
function mapTable() {
  let panel = null, btn = null;
  const draw = () => {
    const s = sw(); if (!s || !panel || panel.hidden) return;
    const out = s.state.out, spec = s.metricSpec(s.state.metric, out), rows = out.shortage.rows;
    const vals = rows.map((r, i) => { let v; try { v = spec.value(r, i); } catch { v = null; } return { i, name: r.name, v }; });
    panel.replaceChildren(h("div", { class: "ds-maptable-head" }, h("b", { text: spec.label }), h("small", { text: `${rows.length} district units · same values as the map colours. Select a row to select the unit on the map.` })),
      h("div", { class: "ds-maptable-scroll" }, h("table", { class: "ds-table" }, h("thead", {}, h("tr", {}, h("th", { scope: "col", text: "District unit" }), h("th", { scope: "col", class: "num", text: "Value" }))),
        h("tbody", {}, vals.map(({ i, name, v }) => h("tr", { tabindex: "0", class: s.state.focus === i ? "is-selected" : null, onclick: () => s.selectUnit(i, true), onkeydown: (e) => { if (e.key === "Enter") s.selectUnit(i, true); } },
          h("th", { scope: "row", text: name }), h("td", { class: `num${v === null || v === undefined ? " cm-unknown" : ""}`, text: v === null || v === undefined ? "unknown" : typeof v === "number" ? spec.fmt(v) : String(v) })))))));
  };
  const mount = () => {
    const bar = document.querySelector("#scenario-workspace .sw-map-toolbar"); if (!bar || bar.querySelector("[data-map-table-toggle]")) return;
    panel = h("div", { class: "ds-maptable", id: "ds-map-table", hidden: true, role: "region", "aria-label": "Map as table" });
    btn = h("button", { type: "button", class: "sw-btn sw-btn-small", "aria-expanded": "false", "aria-controls": "ds-map-table", "data-map-table-toggle": "", onclick: () => { panel.hidden = !panel.hidden; btn.setAttribute("aria-expanded", String(!panel.hidden)); btn.textContent = panel.hidden ? "View as table" : "Hide table"; draw(); } }, "View as table");
    bar.append(btn); bar.closest(".sw-center")?.append(panel);
  };
  document.addEventListener("ev:workspace-ready", () => { mount(); draw(); }, { once: true });
  onRecalc(draw);
}

// ---------- listed to usable waterfall (p.14 moat chart, p.19 item 4). Operating status is not recorded by any source: hatched, "unknown".
function waterfall() {
  const host = document.querySelector("[data-ds-waterfall]"); if (!host) return;
  document.addEventListener("ev:workspace-ready", (e) => {
    const s = e.detail.snapshot, max = s.listedSites || 1;
    const steps = [["Listed public sites", s.listedSites, "BEE, OCM, OSM; listed, not verified"], ["Car-capable", s.carSites, "has a car connector"], ["With DC charging", s.dcSites, "fast charging listed"], ["Verified working", null, "no source records operating status"]];
    host.replaceChildren(h("div", { class: "ds-wf", role: "img", "aria-label": `From listed to usable: ${fmt(s.listedSites)} listed public sites, ${fmt(s.carSites)} car-capable, ${fmt(s.dcSites)} with DC; how many work is unknown` },
      steps.map(([label, v, note]) => h("div", { class: `ds-wf-col${v === null ? " is-unknown" : ""}` },
        h("div", { class: "ds-wf-bar" }, h("i", { style: `height:${v === null ? 100 : Math.max(2, (100 * v) / max)}%` })),
        h("b", { class: "num", text: v === null ? "unknown" : fmt(v) }), h("span", { text: label }), h("small", { text: v === null || v === max ? note : `${fmt((100 * v) / max, 0)}% · ${note}` })))),
      h("details", { class: "ds-viewdata" }, h("summary", { text: "View data" }), h("table", { class: "ds-table" }, h("thead", {}, h("tr", {}, h("th", { scope: "col", text: "Step" }), h("th", { scope: "col", class: "num", text: "Sites" }), h("th", { scope: "col", text: "Note" }))),
        h("tbody", {}, steps.map(([l, v, n]) => h("tr", {}, h("th", { scope: "row", text: l }), h("td", { class: "num", text: fmt(v) }), h("td", { text: n })))))));
  }, { once: true });
}

// ---------- scale-up tile cartogram (p.19 item 8, Ref 08): one square per state, no boundary drawn. Only Karnataka is live.
const STATES = [["HP", "Himachal Pradesh", 2, 0], ["PB", "Punjab", 1, 1], ["HR", "Haryana", 2, 1], ["UK", "Uttarakhand", 3, 1], ["RJ", "Rajasthan", 1, 2], ["UP", "Uttar Pradesh", 3, 2], ["BR", "Bihar", 5, 2], ["SK", "Sikkim", 6, 2], ["AR", "Arunachal Pradesh", 8, 2],
  ["GJ", "Gujarat", 0, 3], ["MP", "Madhya Pradesh", 2, 3], ["JH", "Jharkhand", 5, 3], ["WB", "West Bengal", 6, 3], ["AS", "Assam", 7, 3], ["NL", "Nagaland", 8, 3], ["MH", "Maharashtra", 1, 4], ["CG", "Chhattisgarh", 3, 4], ["OD", "Odisha", 5, 4], ["ML", "Meghalaya", 7, 4], ["MN", "Manipur", 8, 4],
  ["GA", "Goa", 1, 5], ["TS", "Telangana", 3, 5], ["TR", "Tripura", 7, 5], ["MZ", "Mizoram", 8, 5], ["KA", "Karnataka", 2, 6], ["AP", "Andhra Pradesh", 3, 6], ["KL", "Kerala", 2, 7], ["TN", "Tamil Nadu", 3, 7]];
function tileMap() {
  const host = document.querySelector("[data-ds-tilemap]"); if (!host) return;
  host.replaceChildren(...STATES.map(([code, name, c, r]) => h("span", { class: `ds-tile${code === "KA" ? " is-live" : ""}`, style: `grid-column:${c + 1};grid-row:${r + 1}`, title: `${name}: ${code === "KA" ? "live" : "not started"}` }, code)));
}

// landing-only motion: the closing line illustration draws once when it scrolls into view (p.25 storyboard B)
function lineArt() {
  const art = document.querySelector("#plan-cta .ds-lineart"); if (!art) return;
  if (!("IntersectionObserver" in window)) { art.classList.add("is-drawn"); return; }
  const io = new IntersectionObserver((es) => { if (es.some((e) => e.isIntersecting)) { art.classList.add("is-drawn"); io.disconnect(); } }, { threshold: 0.4 }); io.observe(art);
}

// ---------- breadcrumb = map extent (p.12): Karnataka, then the focused district unit
function breadcrumb(header) {
  const crumb = h("nav", { class: "ds-crumb", "aria-label": "Map extent" }, h("span", { text: "Karnataka" }));
  header.querySelector(".brand")?.after(crumb);
  const sync = () => { const s = sw(); if (!s) return; const f = s.state.focus, row = f !== null && f >= 0 ? s.state.out.shortage.rows[f] : null;
    crumb.replaceChildren(h("span", { text: "Karnataka" }), ...(row ? [h("span", { "aria-hidden": "true", text: "›" }), h("b", { text: row.name })] : [])); };
  document.addEventListener("ev:workspace-ready", sync, { once: true }); onRecalc(sync);
  document.addEventListener("click", (e) => { if (e.target.closest?.("#scenario-workspace, .ds-cmd")) setTimeout(sync, 60); });
}

// ---------- decision-date notification (p.15 Ref 22, p.26 storyboard F): checked once at load, stays until acted on or snoozed 7 days
// 24 px line icon, 1.5 px stroke, round caps (p.07)
const bell = () => { const sp = h("span", { class: "ds-notice-bell", "aria-hidden": "true" }); sp.innerHTML = '<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M6 16V11a6 6 0 0 1 12 0v5l1.5 2h-15zM10 20a2 2 0 0 0 4 0"/></svg>'; return sp; };
const SNOOZE = "voltplan.decisionSnooze.v1";
function decisionNotice() {
  document.addEventListener("ev:workspace-ready", () => {
    try { if (Date.now() < +(localStorage.getItem(SNOOZE) || 0)) return; } catch { /* storage blocked */ }
    const s = sw(); if (!s) return;
    const due = s.actFirst().filter((r) => r.due); // the workspace's "Act first" ranking and rule: planning date now or on or before this month
    if (!due.length) return;
    const close = () => card.remove();
    const card = h("div", { class: "ds-notice", role: "alertdialog", "aria-labelledby": "ds-notice-t", "aria-describedby": "ds-notice-d" },
      bell(), h("i", { class: "ds-notice-dot", "aria-hidden": "true" }),
      h("b", { id: "ds-notice-t", text: `Decision date reached in ${due.length} district unit${due.length > 1 ? "s" : ""}` }),
      h("p", { id: "ds-notice-d", text: `${due.slice(0, 3).map((r) => r.name).join(", ")}${due.length > 3 ? ` and ${due.length - 3} more` : ""}: the most urgent first. Sanction is due now to have car charging capacity before the central-scenario shortage date (lead time ${s.state.params["delivery.lead"]} months).` }),
      h("div", { class: "ds-notice-actions" },
        h("button", { type: "button", class: "button button-primary", onclick: () => { close(); document.querySelector("#scenario-workspace")?.scrollIntoView(); s.setView("priority"); s.selectUnit(due[0].i, true); } }, `Open ${due[0].name}`),
        h("button", { type: "button", class: "button button-secondary", onclick: () => { try { localStorage.setItem(SNOOZE, String(Date.now() + 7 * 864e5)); } catch { /* storage blocked */ } close(); } }, "Snooze 7 days")));
    document.body.append(card);
  }, { once: true });
}

export function initDesignShell() {
  { const hd = document.querySelector(".site-header"); if (hd) breadcrumb(hd); }
  decisionNotice();
  document.querySelectorAll("[data-ds-copilot]").forEach((a) => a.addEventListener("click", (e) => { e.preventDefault(); document.querySelector("#scenario-workspace")?.scrollIntoView(); askCopilot(""); }));
  tileMap(); lineArt();
  const header = document.querySelector(".site-header"); if (header) topBar(header);
  keys(); loader(); mapTable(); waterfall();
  // a toast confirms an officer's action, never a change made while the page loads
  let acted = 0; for (const ev of ["pointerdown", "keydown"]) addEventListener(ev, () => { acted = Date.now(); }, { capture: true, passive: true });
  document.addEventListener("ev:plans-changed", () => { if (Date.now() - acted < 3000) toast("Saved plans updated in this browser."); });
}
