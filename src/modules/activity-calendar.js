// Activity calendar (design system p.14, Ref 06 calendar grid), at the top of the Scenario Workspace. One square per month, one row per year.
// Past months: statewide BEV registrations (VAHAN, observed; S29/S26 segments in the engine bundle), in three shades of the window's range.
// Months after the last published month: hatched, "no record yet" (never zero). Today and later: the months in which district units reach
// their planning date (the Act first ranking, glance.js actFirstRows; modelled). No station uptime is held, so the p.14 uptime use is not shown.
const MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const mIdx = (m) => +m.slice(0, 4) * 12 + (+m.slice(5, 7) - 1);
const mOf = (i) => `${Math.floor(i / 12)}-${String((i % 12) + 1).padStart(2, "0")}`;
const mon = (m) => `${MON[+m.slice(5, 7) - 1]} ${m.slice(0, 4)}`;

/** Nodes for the calendar section. rows = actFirstRows(...) ({ i, name, decision: "now" | "YYYY-MM" | null, due }); today = "YYYY-MM". */
export function activityCalendar({ el, fmt, M, rows, today, onUnit }) {
  const fc = M.b.forecast, obs = fc.months_observed, total = new Map(obs.map((m, j) => [m, M.segInfo.reduce((a, si) => a + (si.observed_monthly[j] ?? 0), 0)]));
  const due = rows.filter((r) => r.due), byMonth = new Map();
  for (const r of rows) if (r.decision && !r.due) byMonth.set(r.decision, [...(byMonth.get(r.decision) || []), r]);
  if (due.length) byMonth.set(today, [...due, ...(byMonth.get(today) || [])]);
  const y0 = +obs[0].slice(0, 4), yDec = Math.max(0, ...[...byMonth.keys()].map((m) => +m.slice(0, 4))), y1 = Math.min(y0 + 9, Math.max(+today.slice(0, 4) + 2, yDec));
  const vals = [...total.values()].sort((a, b) => a - b), t1 = vals[Math.floor(vals.length / 3)], t2 = vals[Math.floor((2 * vals.length) / 3)];
  const last = obs.at(-1), last12 = obs.slice(-12).reduce((a, m) => a + total.get(m), 0);
  const cell = (m) => {
    const units = byMonth.get(m), isToday = m === today, cls = ["ac-c"];
    let tip;
    if (total.has(m)) { const v = total.get(m); cls.push(v >= t2 ? "is-high" : v >= t1 ? "is-mid" : "is-low"); tip = `${mon(m)}: ${fmt(v)} battery EVs registered (VAHAN, observed)`; }
    else if (m <= today) { cls.push("is-none"); tip = `${mon(m)}: no registration record yet (not zero)`; }
    else tip = mon(m);
    if (units) { cls.push("is-decide"); tip += `. Planning date${isToday && due.length ? " reached" : ""}: ${units.map((r) => r.name).join(", ")} (modelled)`; }
    if (isToday) cls.push("is-today");
    const c = el("span", { class: cls.join(" "), title: tip, "aria-label": tip, role: units ? "button" : "img", tabindex: units ? "0" : null, "data-month": m },
      units ? el("b", { text: units.length }) : null);
    if (units) { const go = () => onUnit(units[0].i); c.addEventListener("click", go); c.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); go(); } }); }
    return c;
  };
  const grid = el("div", { class: "ac-grid", role: "group", "aria-label": "Months by year" }, el("span"), MON.map((x) => el("span", { class: "ac-mh", text: x[0], title: x })),
    Array.from({ length: y1 - y0 + 1 }, (_, k) => [el("span", { class: "ac-yr", text: y0 + k }), MON.map((_, j) => cell(mOf((y0 + k) * 12 + j)))]).flat(2));
  const next = [...byMonth.keys()].filter((m) => m > today).sort()[0];
  const finding = due.length ? `${fmt(due.length)} district unit${due.length === 1 ? " has" : "s have"} reached the planning date${next ? `; the next ${byMonth.get(next).length === 1 ? "unit reaches" : `${byMonth.get(next).length} reach`} it in ${mon(next)}` : ""}.`
    : next ? `The next planning date is ${mon(next)}: ${byMonth.get(next).map((r) => r.name).join(", ")}.` : "No district unit reaches its planning date within the forecast.";
  const key = (c, t) => el("span", {}, el("i", { class: `ac-c ${c}` }), t);
  const dates = [...byMonth.entries()].sort(([a], [b]) => a.localeCompare(b));
  return [
    el("div", { class: "ac-head" }, el("div", {},
      el("span", { class: "ac-kicker", text: "Activity calendar · registrations and planning dates" }),
      el("h3", { id: "ac-title", text: finding }),
      el("p", { class: "ac-sub", text: `${fmt(last12)} battery EVs registered in Karnataka in the 12 months to ${mon(last)} (VAHAN, observed). Planning date = modelled shortage month − lead time; select a copper month to open its first district unit.` }))),
    grid,
    el("div", { class: "ac-key" }, key("is-high", "many registrations"), key("is-mid", "some"), key("is-low", "few"), key("is-none", "no record yet"), key("is-decide", "planning date (number of units)"), key("is-today", "this month")),
    el("details", { class: "ac-data" }, el("summary", { text: "View data" }),
      dates.length ? el("table", { class: "sw-table" }, el("thead", {}, el("tr", {}, el("th", { scope: "col", text: "Planning date" }), el("th", { scope: "col", text: "District units" }))),
        el("tbody", {}, dates.map(([m, us]) => el("tr", {}, el("td", { text: m === today && due.length ? `${mon(m)} or earlier (reached)` : mon(m) }), el("td", { text: us.map((r) => r.name).join(", ") })))))
        : el("p", { class: "sw-small", text: "No planning dates within the forecast." })),
  ];
}
