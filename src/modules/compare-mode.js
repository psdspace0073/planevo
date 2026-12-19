// Compare Mode : two or three independently editable copies of a plan, side by side.
// Each view has its own engine (the bundle is shared read-only) and its own parameters; the workspace plan is never touched
// until the officer adopts a view. Every number comes from that view's engine run.
import { createEngine, kpis, sameScope } from "../engine/engine-core.js";
import { simpleView } from "./simple-view-panel.js";

export const MAX_VIEWS = 3;
// metric registry: key, label, unit, direction (+1 more is better, -1 less is better, 0 neither), value
export const METRICS = [
  ["sites", "Sites planned", "", 0, (o) => o.planner.measures.sites],
  ["public", "Public money", "₹ lakh", -1, (o) => o.planner.totalPublic],
  ["people", "People newly within reach", "", 1, (o) => o.planner.measures.peopleReached],
  ["settlements", "Settlements newly within reach", "", 1, (o) => o.planner.measures.settlementsReached],
  ["highway", "Highway gap closed", "km", 1, (o) => o.planner.measures.corridorKmClosed],
  ["town", "Empty town squares covered", "", 1, (o) => o.planner.measures.urbanCells],
  ["verify", "Listed sites to field-verify", "", 0, (o) => o.planner.verification.sites],
  ["critical", "District units short of car charging", "", -1, (o) => kpis(o).criticalUnits],
];
/** Per district unit: sites and public money in view b minus view a. Units with no change are left out. */
export function districtDelta(M, a, b) {
  return M.units.map((u, i) => ({ unit: u.name, ui: i, sitesA: a.planner.perUnit[i].sites, sitesB: b.planner.perUnit[i].sites, costA: a.planner.perUnit[i].cost, costB: b.planner.perUnit[i].cost }))
    .map((r) => ({ ...r, dSites: r.sitesB - r.sitesA, dCost: r.costB - r.costA })).filter((r) => r.dSites || Math.abs(r.dCost) > 1e-6)
    .sort((x, y) => Math.abs(y.dSites) - Math.abs(x.dSites) || Math.abs(y.dCost) - Math.abs(x.dCost) || x.unit.localeCompare(y.unit));
}
/** Sites shared by two plans (by id), and those only in one. */
export function siteOverlap(a, b) {
  const A = new Set(a.planner.sites.map((s) => s.id)), B = new Set(b.planner.sites.map((s) => s.id)), both = [...A].filter((x) => B.has(x)).length;
  return { both, onlyA: A.size - both, onlyB: B.size - both, jaccard: A.size + B.size - both ? both / (A.size + B.size - both) : 1 };
}

export function createCompareMode({ el, fmt, M, bundle, PARAMS, defaults, gaps, current, saved, load, store, onAdopt, onSaveSet }) {
  const engines = [], views = [];
  let open = false, other = 1, seq = 0;
  const root = el("section", { class: "cm", "data-compare-mode": "", hidden: true, role: "dialog", "aria-modal": "false", "aria-label": "Compare mode", tabindex: "-1" });
  const make = (name, params) => ({ id: `v${++seq}`, name: name.slice(0, 40), params: structuredClone(params), out: null, error: null });
  const save = () => store(views.map((v) => ({ name: v.name, params: v.params })));
  function runView(i) {
    const v = views[i]; engines[i] ||= createEngine(bundle);
    try { v.out = engines[i].run(v.params).out; v.error = null; } catch (err) { v.out = null; v.error = err.message; }
  }
  function set(i, values) { Object.assign(views[i].params, structuredClone(values)); runView(i); save(); render(); }
  function add(name, params) { if (views.length >= MAX_VIEWS) return; views.push(make(name, params)); runView(views.length - 1); save(); render(); }
  function remove(i) { views.splice(i, 1); engines.splice(i, 1); if (other >= views.length) other = Math.max(1, views.length - 1); save(); render(); }

  const cell = (v, d) => (v === null || v === undefined || Number.isNaN(v) ? el("td", { class: "cm-unknown", text: "unknown" }) : el("td", { class: "num", text: fmt(v, d) }));
  function delta(m, a, b, scopeOk) {
    if (!scopeOk) return el("td", { class: "cm-na", text: "different area" });
    const d = m[4](b) - m[4](a); if (Math.abs(d) < 1e-9) return el("td", { class: "num cm-same", text: "same" });
    const good = m[3] === 0 ? "" : d * m[3] > 0 ? " cm-up" : " cm-down";
    return el("td", { class: `num${good}`, text: `${d > 0 ? "+" : "−"}${fmt(Math.abs(d), m[2] === "km" ? 1 : 0)}${m[4](a) ? ` (${d > 0 ? "+" : "−"}${fmt(Math.abs((100 * d) / m[4](a)), 0)}%)` : ""}` });
  }
  function column(v, i) {
    const nameIn = el("input", { type: "text", value: v.name, maxlength: 40, "aria-label": `Name of view ${i + 1}`, onchange: (e) => { v.name = e.target.value.trim() || `View ${i + 1}`; save(); render(); } });
    const act = (label, fn, extra = {}) => el("button", { type: "button", class: "sw-btn sw-btn-small", onclick: fn, ...extra }, label);
    const head = el("div", { class: "cm-col-head" }, nameIn, el("div", { class: "sw-actions" },
      act("Duplicate", () => add(`${v.name} (copy)`, v.params), { disabled: views.length >= MAX_VIEWS, "data-action": "cm-duplicate" }),
      act("Reset", () => { views[i].params = structuredClone(current()); runView(i); save(); render(); }, { title: "Back to the workspace plan", "data-action": "cm-reset" }),
      act("Remove", () => remove(i), { disabled: views.length <= 1, "data-action": "cm-remove" }),
      act("Adopt this view", () => onAdopt(v.params, v.name), { class: "sw-btn sw-btn-small sw-btn-primary", "data-action": "cm-adopt" })));
    const body = v.error ? el("p", { class: "po-warn", text: `This view cannot be calculated: ${v.error}.` })
      : simpleView({ el, fmt, M, PARAMS, params: v.params, defaults, out: v.out, gaps, onSet: (values) => set(i, values), onCorridor: (sel) => set(i, { "plan.corridor": sel, "plan.town": null }), onAnalyst: () => {}, prefix: `cm${v.id}` });
    const figs = v.out ? el("dl", { class: "cm-figs" }, METRICS.slice(0, 5).flatMap((m) => [el("dt", { text: m[1] }), el("dd", { text: `${fmt(m[4](v.out), m[2] === "km" ? 1 : 0)}${m[2] ? ` ${m[2]}` : ""}` })])) : null;
    return el("section", { class: "cm-col", role: "region", "aria-label": v.name, "data-view": i, tabindex: "-1" }, head, figs, body);
  }
  function summary() {
    if (views.length < 2 || views.some((v) => !v.out)) return null;
    const a = views[0].out, ok = views.map((v) => sameScope(a, v.out));
    const t = el("table", { class: "sw-table cm-table" }, el("thead", {}, el("tr", {}, el("th", { scope: "col", text: "Measure" }), views.map((v) => el("th", { scope: "col", class: "num", text: v.name })), views.slice(1).map((v) => el("th", { scope: "col", class: "num", text: `${v.name} − ${views[0].name}` })))),
      el("tbody", {}, METRICS.map((m) => el("tr", {}, el("th", { scope: "row", text: `${m[1]}${m[2] ? ` (${m[2]})` : ""}` }), views.map((v) => cell(m[4](v.out), m[2] === "km" ? 1 : 0)), views.slice(1).map((v, j) => delta(m, a, v.out, ok[j + 1]))))));
    const pick = views.length > 2 ? el("select", { "aria-label": "View to compare with the first", onchange: (e) => { other = +e.target.value; render(); } }, views.slice(1).map((v, j) => el("option", { value: j + 1, selected: j + 1 === other }, v.name))) : null;
    const b = views[other].out, o = siteOverlap(a, b), rows = ok[other] ? districtDelta(M, a, b) : [];
    return el("div", { class: "cm-summary", "data-cm-summary": "" }, el("h4", { text: "Across the views" }),
      ok.every(Boolean) ? null : el("p", { class: "sw-small po-warn", text: "Some views plan a different area. Their differences are not shown: plans for different areas are not compared." }),
      el("div", { class: "sw-table-wrap" }, t),
      el("h4", {}, `${views[0].name} against `, pick || views[other].name),
      ok[other] ? el("p", { "data-cm-overlap": "", text: `${fmt(o.both)} sites are in both, ${fmt(o.onlyA)} only in ${views[0].name}, ${fmt(o.onlyB)} only in ${views[other].name} (${fmt(100 * o.jaccard)}% the same).` }) : el("p", { class: "sw-small", text: "Different areas: not compared." }),
      rows.length ? el("div", { class: "sw-table-wrap" }, el("table", { class: "sw-table", "data-cm-districts": "" }, el("thead", {}, el("tr", {}, ["District unit", `Sites: ${views[0].name}`, `Sites: ${views[other].name}`, "Change", "Public ₹ lakh change"].map((h, k) => el("th", { scope: "col", class: k ? "num" : "", text: h })))),
        el("tbody", {}, rows.map((r) => el("tr", {}, el("th", { scope: "row", text: r.unit }), el("td", { class: "num", text: fmt(r.sitesA) }), el("td", { class: "num", text: fmt(r.sitesB) }), el("td", { class: `num ${r.dSites > 0 ? "cm-up" : r.dSites < 0 ? "cm-down" : ""}`, text: `${r.dSites > 0 ? "+" : r.dSites < 0 ? "−" : ""}${fmt(Math.abs(r.dSites))}` }), el("td", { class: "num", text: `${r.dCost >= 0 ? "+" : "−"}${fmt(Math.abs(r.dCost), 1)}` })))))) : ok[other] ? el("p", { class: "sw-small", text: "No district unit gains or loses sites or money." }) : null);
  }
  function render() {
    if (!open) return;
    const plans = saved(), fromSaved = el("select", { "aria-label": "Add a view from a saved plan", disabled: views.length >= MAX_VIEWS || !plans.length, onchange: (e) => { const s = plans.find((x) => x.id === e.target.value); if (s) add(s.name, { ...defaults, ...s.params }); } },
      el("option", { value: "" }, plans.length ? "Add from a saved plan…" : "No saved plans"), plans.map((s) => el("option", { value: s.id }, s.name)));
    root.replaceChildren(
      el("button", { type: "button", class: "ds-close-x", "data-action": "cm-close", "aria-label": "Close Compare mode", title: "Close", onclick: close }, "×"),
      el("div", { class: "cm-head" }, el("div", {}, el("p", { class: "cm-kicker", text: "Scenario Workspace" }), el("h3", { text: "Compare mode" }),
        el("p", { class: "sw-small", text: `Up to ${MAX_VIEWS} copies of the plan, each with its own settings and its own engine run. The workspace plan does not change until you adopt a view. Keys: [ and ] move between views, Esc closes.` })),
        el("div", { class: "sw-actions" }, el("button", { type: "button", class: "sw-btn", "data-action": "cm-add", disabled: views.length >= MAX_VIEWS, onclick: () => add(`View ${views.length + 1}`, current()) }, "Add a copy of the workspace plan"), fromSaved,
          el("button", { type: "button", class: "sw-btn", "data-action": "cm-save", onclick: () => onSaveSet(views.map((v) => ({ name: v.name, params: v.params, out: v.out })).filter((v) => v.out)) }, "Save views to Saved plans"),
        )),
      el("div", { class: "cm-cols", style: `--cm-n: ${views.length}` }, views.map(column)), summary());
  }
  function show() {
    if (!views.length) { const kept = load(); for (const k of kept.length ? kept.slice(0, MAX_VIEWS) : [{ name: "Workspace plan", params: current() }, { name: "Alternative", params: current() }]) views.push(make(k.name, { ...defaults, ...k.params })); views.forEach((_, i) => runView(i)); }
    open = true; root.hidden = false; document.body.classList.add("sw-compare-open"); render(); root.focus();
  }
  function close() { open = false; root.hidden = true; document.body.classList.remove("sw-compare-open"); }
  root.addEventListener("keydown", (e) => {
    if (e.key === "Escape") { e.preventDefault(); close(); return; }
    if ((e.key === "[" || e.key === "]") && !/^(INPUT|TEXTAREA|SELECT)$/.test(e.target.tagName)) {
      const cols = [...root.querySelectorAll(".cm-col")], at = cols.findIndex((c) => c.contains(document.activeElement)), n = (at + (e.key === "]" ? 1 : -1) + cols.length) % cols.length;
      if (cols[n]) { e.preventDefault(); cols[n].focus(); }
    }
  });
  return { root, show, close, get views() { return views; } };
}
