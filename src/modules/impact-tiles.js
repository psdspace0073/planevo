// Impact tab: six analytical tiles (IMPACT_TAB_REDESIGN.md revision 2, approved). Reads engine outputs only
// (out.trajectory, out.impact, out.planner, out.statewide, out.shortage, ...). No number is computed from assumptions here
// except presentation arithmetic (shares, differences, interpolation between engine points for the crossing month).
const NS = "http://www.w3.org/2000/svg";
const fmt = (v, d = 0) => (v === null || v === undefined || !Number.isFinite(v) ? "unknown" : v.toLocaleString("en-IN", { maximumFractionDigits: d, minimumFractionDigits: d }));
const pct = (v, d = 1) => (v === null || v === undefined || !Number.isFinite(v) ? "unknown" : `${fmt(100 * v, d)}%`);
const lakh = (v) => `₹${fmt(v, 1)} lakh`;
export const monthAdd = (m, k) => { const t = +m.slice(0, 4) * 12 + (+m.slice(5, 7) - 1) + k; return `${Math.floor(t / 12)}-${String((t % 12) + 1).padStart(2, "0")}`; };
const mIdx = (m) => +m.slice(0, 4) * 12 + (+m.slice(5, 7) - 1);
function el(tag, attrs = {}, ...kids) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) { if (v === undefined || v === null || v === false) continue; if (k === "class") e.className = v; else if (k === "text") e.textContent = v; else if (k.startsWith("on")) e.addEventListener(k.slice(2), v); else e.setAttribute(k, v === true ? "" : v); }
  for (const c of kids.flat()) if (c !== null && c !== undefined && c !== false) e.append(c instanceof Node ? c : document.createTextNode(String(c)));
  return e;
}
function svg(tag, attrs = {}, text) { const e = document.createElementNS(NS, tag); for (const [k, v] of Object.entries(attrs)) if (v !== undefined && v !== null) e.setAttribute(k, v); if (text !== undefined) e.textContent = text; return e; }
const table = (heads, rows) => el("div", { class: "sw-table-wrap" }, el("table", { class: "sw-table" }, el("thead", {}, el("tr", {}, heads.map((h) => el("th", { scope: "col", text: h })))), el("tbody", {}, rows.map((r) => el("tr", {}, r.map((c) => el("td", {}, c)))))));

// Shared tooltip: hover, tap (pins) and keyboard focus all show the same lines; mirrored to an aria-live region.
export function createTip(host) {
  const tip = el("div", { class: "it-tip", role: "tooltip", hidden: true }), live = el("div", { class: "sr-only", "aria-live": "polite" });
  host.append(tip, live); let pinned = null;
  const show = (lines, anchor, x, y) => {
    tip.replaceChildren(...lines.map((l, i) => el(i ? "span" : "b", { text: l }))); tip.hidden = false; live.textContent = lines.join(". ");
    const hb = host.getBoundingClientRect(), ab = anchor ? anchor.getBoundingClientRect() : null;
    const px = x !== undefined ? x : ab.left + ab.width / 2, py = y !== undefined ? y : ab.top;
    tip.style.left = `${Math.max(4, Math.min(hb.width - 260, px - hb.left + 12))}px`; tip.style.top = `${Math.max(4, py - hb.top + 14)}px`;
  };
  const hide = () => { if (!pinned) tip.hidden = true; };
  // bind(el, linesFn): hover, focus (keyboard) and tap/click (pin) on any element
  const bind = (node, linesFn, onClick) => {
    node.setAttribute("tabindex", "0");
    node.addEventListener("pointerenter", (e) => { if (!pinned && e.pointerType === "mouse") show(linesFn(), node, e.clientX, e.clientY); });
    node.addEventListener("pointermove", (e) => { if (!pinned && e.pointerType === "mouse") show(linesFn(), node, e.clientX, e.clientY); });
    node.addEventListener("pointerleave", hide);
    node.addEventListener("focus", () => show(linesFn(), node));
    node.addEventListener("blur", () => { if (pinned === node) pinned = null; hide(); });
    node.addEventListener("click", (e) => { pinned = pinned === node ? null : node; show(linesFn(), node, e.clientX || undefined, e.clientY || undefined); if (onClick) onClick(e); });
    node.addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); node.dispatchEvent(new MouseEvent("click")); } if (e.key === "Escape") { pinned = null; tip.hidden = true; } });
  };
  return { show, hide, bind, clear: () => { pinned = null; tip.hidden = true; } };
}

function tile(id, title, question, badge, body, tableFn, analystFn, analyst) {
  const tbl = el("div", { class: "it-table", hidden: true });
  const btn = el("button", { type: "button", class: "sw-btn sw-btn-small", "aria-expanded": "false", "data-table-toggle": id, onclick: () => { const open = tbl.hidden; tbl.hidden = !open; btn.setAttribute("aria-expanded", String(open)); btn.textContent = open ? "Hide data" : "View data"; if (open && !tbl.childNodes.length) tbl.append(tableFn()); } }, "View data");
  return el("section", { class: "it-tile", "data-tile": id, "aria-labelledby": `it-${id}-h` },
    el("div", { class: "it-head" }, el("div", {}, el("span", { class: "it-kicker", text: id.toUpperCase() }), el("h4", { id: `it-${id}-h`, text: title })), btn),
    question ? el("p", { class: "it-q", text: question }) : null, badge, body, analyst && analystFn ? el("div", { class: "it-analyst" }, analystFn()) : null, tbl);
}

// ---------------- derived values shared by tiles
export function impactFacts(ctx) {
  const { out, params } = ctx, tr = out.trajectory, im = out.impact, today = ctx.today;
  const pts = tr.points, lead = params["delivery.lead"] + (params["delivery.gridDelay"] || 0), commission = monthAdd(today, lead);
  // capacity between engine points: linear by month index (presentation only)
  const capAt = (m, key = "capacity") => { const x = mIdx(m); let a = pts[0], b = pts.at(-1); for (let i = 0; i < pts.length - 1; i++) if (mIdx(pts[i].month) <= x && x <= mIdx(pts[i + 1].month)) { a = pts[i]; b = pts[i + 1]; break; }
    if (x <= mIdx(pts[0].month)) return pts[0][key]; if (x >= mIdx(pts.at(-1).month)) return pts.at(-1)[key]; const f = (x - mIdx(a.month)) / Math.max(1, mIdx(b.month) - mIdx(a.month)); return a[key] + (b[key] - a[key]) * f; };
  const plannedAt = (m) => { if (mIdx(m) < mIdx(commission)) return 0; const pl = im.planned; const x = mIdx(m); let a = pl[0], b = pl.at(-1);
    for (let i = 0; i < pl.length - 1; i++) if (mIdx(pl[i].month) <= x && x <= mIdx(pl[i + 1].month)) { a = pl[i]; b = pl[i + 1]; break; }
    if (x >= mIdx(pl.at(-1).month)) return pl.at(-1).plannedCapacity; if (x <= mIdx(pl[0].month)) return pl[0].plannedCapacity; const f = (x - mIdx(a.month)) / Math.max(1, mIdx(b.month) - mIdx(a.month)); return a.plannedCapacity + (b.plannedCapacity - a.plannedCapacity) * f; };
  const cross = (tr.demandPath.find((d) => d.demand > capAt(d.month)) || {}).month || null;
  const crossPlan = (tr.demandPath.find((d) => mIdx(d.month) >= mIdx(commission) && d.demand > capAt(d.month) + plannedAt(d.month)) || {}).month || null;
  const atCommission = tr.demandPath.find((d) => d.month === commission);
  const ratioAtCommission = atCommission ? atCommission.demand / (capAt(commission) + plannedAt(commission)) : null;
  const rows = out.shortage.rows, due = rows.filter((r) => r.shortage.car.decision === "now" || (r.shortage.car.decision && r.shortage.car.decision <= today)).length;
  const urgent = rows.filter((r) => ["Critical shortage", "Existing shortage", "Imminent risk"].includes(r.state.car.state)).length;
  const shortNow = rows.filter((r) => r.shortage.car.byScenario.central.startsWith("already")).length;
  return { lead, commission, capAt, plannedAt, cross, crossPlan, ratioAtCommission, due, urgent, shortNow };
}

// ---------------- T1 status and verdict
function t1(ctx, f, tip) {
  const { out, cmp, params, status } = ctx, im = out.impact, pl = out.planner, cv = im.coverage;
  const chip = el("span", { class: `it-chip it-chip-${status.kind}`, "data-impact-status": status.kind, text: status.kind === "current" ? "Current" : status.kind === "updating" ? "Updating: figures below are for the previous setting" : `Failed: ${status.text}` });
  const hz = params["demand.horizon"], validTo = ctx.validatedTo;
  const basis = el("p", { class: "it-basis", text: `Compared with: ${ctx.compareLabel} · Registrations to ${ctx.registrationsThrough} · config ${ctx.configHash} · Horizon ${hz}${hz > validTo ? `: beyond the statewide forecast validated by backtest (to ${validTo})` : ""}` });
  const verdict = el("p", { class: "it-verdict", "data-verdict": "" },
    el("i", { text: "Modelled, unvalidated: " }),
    f.cross ? `under the current assumptions, statewide car demand exceeds the practical capacity of listed chargers from ${f.cross}. ` : `under the current assumptions, statewide car demand stays within the practical capacity of listed chargers to ${out.trajectory.demandPath.at(-1).month}. `,
    `${out.corridorPlan ? `Planning only ${out.corridorPlan.name} from ${out.corridorPlan.start} to ${out.corridorPlan.end}, the` : "The"} planner selects ${pl.measures.upgrades ? `${fmt(pl.measures.sites - pl.measures.upgrades)} new sites and ${fmt(pl.measures.upgrades)} upgrades of listed sites` : `${fmt(pl.measures.sites)} candidate sites`} (not approved; ${lakh(pl.totalPublic)} public). `,
    `If sanctioned in ${ctx.today} and delivered within the assumed ${f.lead}-month lead time, they would add capacity from ${f.commission}`,
    f.ratioAtCommission !== null ? `, when modelled demand is ${f.ratioAtCommission >= 1 ? `${fmt(100 * (f.ratioAtCommission - 1), 0)}% above` : `${fmt(100 * (1 - f.ratioAtCommission), 0)}% below`} listed plus planned capacity. ` : ". ",
    `The selected sites would bring ${pct(cv.highway.closedKm / Math.max(1e-9, cv.highway.gapKm), out.corridorPlan ? 1 : 0)} of${out.corridorPlan ? " the state's" : ""} highway gap km within DC spacing and ${fmt(pl.measures.peopleReached)} more people within ${params["access.threshold"]} km.`);
  // change vs comparison: top three moved headline measures, coloured by desirability
  const items = [];
  if (cmp && cmp !== out) {
    const fc = impactFacts({ ...ctx, out: cmp });
    const m = [["People newly within reach", pl.measures.peopleReached, cmp.planner.measures.peopleReached, 1, 0], ["Planned sites", pl.measures.sites, cmp.planner.measures.sites, 0, 0],
      ["Public spend (₹ lakh)", pl.totalPublic, cmp.planner.totalPublic, 0, 1], ["Highway gap closed (pp)", 100 * cv.highway.closedKm / cv.highway.gapKm, 100 * cmp.impact.coverage.highway.closedKm / cmp.impact.coverage.highway.gapKm, 1, 1, true],
      ["Town squares covered", pl.measures.urbanCells, cmp.planner.measures.urbanCells, 1, 0], ["Units in urgent states", f.urgent, fc.urgent, -1, 0], ["Decisions due", f.due, fc.due, -1, 0],
      ["Extra fast chargers needed", out.statewide.energyCar, cmp.statewide.energyCar, -1, 0]];
    for (const [label, a, b, good, d, pp] of m) { if (Math.abs(a - b) < 1e-9 || (b && Math.abs(a - b) / Math.abs(b) < 0.001)) continue; items.push({ label, a, b, good, d, pp, rel: b ? Math.abs(a - b) / Math.abs(b) : 1 }); }
    items.sort((x, y) => y.rel - x.rel);
  }
  const kept = ctx.diff ? ctx.diff.sites.jaccard : 1;
  const changeLine = ctx.scopeDiffers ? el("p", { class: "it-change", "data-change-vs-comparison": "" }, el("span", { class: "it-neutral", text: "The comparison plan covers a different area, so the two are not compared here. Save two plans for the same area to compare them." })) : cmp && cmp !== out ? el("p", { class: "it-change", "data-change-vs-comparison": "" }, items.length ? items.slice(0, 3).map((x) => { const up = x.a > x.b, cls = x.good === 0 ? "it-neutral" : (up ? x.good > 0 : x.good < 0) ? "it-good" : "it-bad";
    return el("span", { class: cls, text: `${up ? "▲" : "▼"} ${x.label} ${x.pp ? `${up ? "+" : ""}${fmt(x.a - x.b, 1)}` : `${up ? "+" : ""}${fmt(x.a - x.b, x.d)}${x.b ? ` (${up ? "+" : ""}${fmt(100 * (x.a - x.b) / x.b, 0)}%)` : ""}`}` }); }) : el("span", { class: "it-neutral", text: "No headline change against the comparison" }),
    el("span", { class: "it-neutral", text: `${fmt(100 * kept, 0)}% of sites kept` })) : null;
  const last = ctx.last ? el("p", { class: "it-last", "data-last-change": "" }, el("b", { text: "Last change: " }), `${ctx.last.from === null ? ctx.last.label : `${ctx.last.label} ${ctx.last.from} → ${ctx.last.to}`} · ${ctx.changeGroups || ""}`) : null;
  const screens = pl.eligibleCount < pl.poolSize ? `${fmt(pl.eligibleCount)} of ${fmt(pl.poolSize)} ${pl.interventions === "new" ? "candidates" : "candidates and listed sites"} eligible under the current ${out.corridorPlan ? "highway, " : ""}premise, land and grid rules.` : null;
  const cons = screens || pl.warnings.length ? el("p", { class: "it-cons" }, screens, pl.warnings.length ? ` Planner warnings: ${pl.warnings.slice(0, 3).join("; ")}` : null) : null;
  const limits = el("details", { class: "it-limits" }, el("summary", { text: "What these figures rest on" }), el("ul", {}, [
    "Listed is not operational: no source records operating status for individual sites.", "Practical capacity is modelled and unvalidated: no session, queue or per-charger energy data exist.",
    "Grid proximity is not grid headroom.", "Light-EV supply is incomplete and its ratings have no stated unit: no light-EV requirement is shown.",
    `The forecast is validated to ${validTo}; later horizons are scenarios, and the private-car and e-auto paths in them are provisional (independent validation pending).`, "Planner backtest: the pre-registered test was not met; see Advanced validation for the figure.",
    ...(pl.measures.upgrades ? ["Upgrades assume the listed site works, has space and its owner agrees. None of that is known for any site."] : []),
    ...(out.corridorPlan ? ["The highway plan uses the spacing rule and map geometry only: no corridor traffic or EV demand is held."] : []),
    "Region-state thresholds and the lead time are provisional design choices.", "Not available: operator viability, a site-level deployment pipeline, CO₂ savings."].map((t) => el("li", { text: t }))));
  const analyst = () => el("p", { class: "sw-small", text: `Run stamp ${ctx.stamp} · engine trace: ${ctx.trace || "—"}` });
  return tile("t1", "Scenario status and verdict", null, el("div", { class: "it-status-row" }, chip), el("div", {}, basis, verdict, changeLine, last, cons, limits),
    () => table(["Measure", "This scenario", "Comparison"], items.map((x) => [x.label, fmt(x.a, x.d), fmt(x.b, x.d)])), analyst, ctx.analyst);
}

// ---------------- shared time axis for T2 and T3 (2022-01 to the last forecast month)
function axis(ctx, w, h, pad) {
  const first = ctx.bundle.forecast.months_observed[0], last = ctx.out.fleet.months.at(-1), x0 = mIdx(first), x1 = mIdx(last);
  return { first, last, x: (m) => pad.l + ((mIdx(m) - x0) / (x1 - x0)) * (w - pad.l - pad.r), w, h, pad };
}
function yearTicks(g, ax, h) { for (let y = +ax.first.slice(0, 4); y <= +ax.last.slice(0, 4); y++) { const x = ax.x(`${y}-01`); if (x < ax.pad.l - 1) continue; g.append(svg("line", { x1: x, x2: x, y1: ax.pad.t, y2: h - ax.pad.b, class: "it-grid-v" }), svg("text", { x, y: h - 4, class: "it-axis", "text-anchor": "middle" }, String(y))); } }

// ---------------- T2 EV fleet by family
function t2(ctx, tip, hover) {
  const { out, cmp } = ctx, fl = out.trajectory.fleet, W = 340, H = 190, pad = { l: 44, r: 8, t: 10, b: 18 }, ax = axis(ctx, W, H, pad);
  const series = [...fl.observed.map((o) => ({ month: o.month, car: o.car, lev: o.lev, depot: o.depot, obs: true })), ...fl.forecast.map((f) => ({ month: f.month, ...f.chosen, p10: f.p10, p90: f.p90 }))];
  const tot = (s) => s.car + s.lev + s.depot, max = Math.max(...fl.forecast.map((f) => f.p90.car + f.p90.lev + f.p90.depot), ...series.map(tot)) * 1.04;
  const y = (v) => H - pad.b - (v / max) * (H - pad.t - pad.b);
  const s = svg("svg", { viewBox: `0 0 ${W} ${H}`, class: "it-chart", role: "img", "aria-label": `Battery EVs registered, cumulative, by family: ${fmt(tot(series.at(-1)))} by ${series.at(-1).month} (forecast)` });
  const g = svg("g"); s.append(g); yearTicks(g, ax, H);
  const area = (lo, hi, cls) => { const pts = series.map((d) => `${ax.x(d.month)},${y(hi(d))}`).join("L"), back = series.slice().reverse().map((d) => `${ax.x(d.month)},${y(lo(d))}`).join("L"); g.append(svg("path", { d: `M${pts}L${back}Z`, class: cls })); };
  area(() => 0, (d) => d.depot, "it-a-depot"); area((d) => d.depot, (d) => d.depot + d.lev, "it-a-lev"); area((d) => d.depot + d.lev, (d) => tot(d), "it-a-car");
  const fc = series.filter((d) => !d.obs);
  g.append(svg("path", { d: `M${fc.map((d) => `${ax.x(d.month)},${y(d.p90.car + d.p90.lev + d.p90.depot)}`).join("L")}L${fc.slice().reverse().map((d) => `${ax.x(d.month)},${y(d.p10.car + d.p10.lev + d.p10.depot)}`).join("L")}Z`, class: "it-band" }));
  // forecast part hatched (overlay), observed solid
  g.append(svg("rect", { x: ax.x(fc[0].month), y: pad.t, width: ax.x(fc.at(-1).month) - ax.x(fc[0].month), height: H - pad.t - pad.b, class: "it-hatch" }));
  if (cmp && cmp !== out) { const cf = cmp.trajectory.fleet.forecast; g.append(svg("path", { d: `M${cf.map((d) => `${ax.x(d.month)},${y(d.chosen.car + d.chosen.lev + d.chosen.depot)}`).join("L")}`, class: "it-ghost" })); }
  const rule = (m, label, cls, row) => { const x = ax.x(m); g.append(svg("line", { x1: x, x2: x, y1: pad.t, y2: H - pad.b, class: cls }), svg("text", { x: x - 2, y: pad.t + 8 + 10 * row, class: "it-axis", "text-anchor": "end" }, label)); };
  rule(ctx.registrationsThrough, "observed", "it-rule", 0); rule(ctx.validatedTo, "validated", "it-rule-dash", 1); rule(ctx.params["demand.horizon"], "horizon", "it-rule-strong", 2);
  for (const pb of ctx.policyBreaks) { const x = ax.x(pb.date); g.append(svg("path", { d: `M${x},${H - pad.b}l-3,5h6z`, class: "it-tick" })); }
  g.append(svg("text", { x: 2, y: pad.t + 8, class: "it-axis" }, fmt(max / 1e6, 1) + " M"), svg("text", { x: 2, y: H - pad.b, class: "it-axis" }, "0"));
  const famLabel = { car: "Cars (private + cab)", lev: "2W and e-auto", depot: "Depot-charged (not in public demand)" };
  // hover: one focusable hit strip per month (keyboard: arrow keys move month)
  const cross = svg("line", { class: "it-cross", y1: pad.t, y2: H - pad.b, visibility: "hidden" }); g.append(cross);
  const linesFor = (d) => [`${d.month}${d.obs ? " · observed" : " · forecast"}`, `Cars ${fmt(d.car)} · 2W/e-auto ${fmt(d.lev)} · depot ${fmt(d.depot)}`, `Total ${fmt(tot(d))}${d.p10 ? ` (P10–P90 ${fmt(d.p10.car + d.p10.lev + d.p10.depot)}–${fmt(d.p90.car + d.p90.lev + d.p90.depot)})` : ""}`,
    `Monthly new registrations: ${fmt(ctx.monthly(d.month))}`, d.obs ? "Basis: observed registered stock since 2003 (no deregistration data)" : `Basis: forecast at ${ctx.params["demand.quantile"].toUpperCase()}; car public demand ${fmt(ctx.carDemandAt(d.month))} kWh/day`];
  const strip = svg("rect", { x: pad.l, y: pad.t, width: W - pad.l - pad.r, height: H - pad.t - pad.b, class: "it-hit", tabindex: 0, "aria-label": "EV fleet chart: arrow keys move between months" });
  let cur = series.findIndex((d) => d.month === ctx.params["demand.horizon"]); if (cur < 0) cur = series.length - 1;
  const at = (i) => { cur = Math.max(0, Math.min(series.length - 1, i)); const d = series[cur]; cross.setAttribute("x1", ax.x(d.month)); cross.setAttribute("x2", ax.x(d.month)); cross.setAttribute("visibility", "visible"); hover.set(d.month); return d; };
  const nearest = (evt) => { const r = s.getBoundingClientRect(), xv = ((evt.clientX - r.left) / r.width) * W; let best = 0, bd = Infinity; series.forEach((d, i) => { const dd = Math.abs(ax.x(d.month) - xv); if (dd < bd) { bd = dd; best = i; } }); return best; };
  strip.addEventListener("pointermove", (e) => { const d = at(nearest(e)); tip.show(linesFor(d), null, e.clientX, e.clientY); });
  strip.addEventListener("pointerdown", (e) => { const d = at(nearest(e)); tip.show(linesFor(d), null, e.clientX, e.clientY); });
  strip.addEventListener("pointerleave", () => { tip.hide(); cross.setAttribute("visibility", "hidden"); hover.set(null); });
  strip.addEventListener("focus", () => tip.show(linesFor(at(cur)), strip));
  strip.addEventListener("keydown", (e) => { if (e.key === "ArrowRight" || e.key === "ArrowLeft") { e.preventDefault(); tip.show(linesFor(at(cur + (e.key === "ArrowRight" ? 1 : -1))), strip); } if (e.key === "Escape") tip.clear(); });
  strip.addEventListener("blur", () => { tip.clear(); cross.setAttribute("visibility", "hidden"); });
  g.append(strip);
  hover.listen((m) => { if (!m) { cross.setAttribute("visibility", "hidden"); return; } const x = ax.x(m); cross.setAttribute("x1", x); cross.setAttribute("x2", x); cross.setAttribute("visibility", "visible"); });
  const h = series.find((d) => d.month === ctx.params["demand.horizon"]) || series.at(-1);
  const legend = el("p", { class: "it-legend" }, ["car", "lev", "depot"].map((k) => el("span", {}, el("i", { class: `it-sw it-sw-${k}` }), famLabel[k])), el("span", {}, el("i", { class: "it-sw it-sw-band" }), "P10–P90 (total)"), cmp && cmp !== out ? el("span", {}, el("i", { class: "it-sw it-sw-ghost" }), "Comparison total") : null);
  const glance = el("p", { class: "it-glance", text: `${fmt(tot(h) / 1e6, 2)} M EVs by ${h.month} (forecast); cars are about 1 in ${fmt(tot(h) / Math.max(1, h.car), 0)} (${fmt(h.car)}). The forecast interval covered 64.3% of test months against an 80% target.` });
  return tile("t2", "EV fleet by vehicle family", "How many EVs exist now and in each future year, and how many are cars?", null, el("div", {}, s, legend, glance),
    () => table(["Month", "Cars", "2W / e-auto", "Depot-charged", "Total", "Basis"], series.filter((d) => d.month.endsWith("-12") || d.month === ctx.registrationsThrough).map((d) => [d.month, fmt(d.car), fmt(d.lev), fmt(d.depot), fmt(tot(d)), d.obs ? "observed" : "forecast"])),
    () => el("p", { class: "sw-small", text: `Interval method: ${ctx.params["demand.interval"]} · quantile ${ctx.params["demand.quantile"]} · fleet basis ${ctx.params["demand.fleetBasis"]} · retirement ${ctx.params["demand.retirement"]}. Depot classes are excluded from public demand by the engine's family mapping.` }), ctx.analyst);
}

// ---------------- T3 car charging position
function t3(ctx, f, tip, hover) {
  const { out, cmp } = ctx, tr = out.trajectory, im = out.impact, W = 340, H = 210, pad = { l: 44, r: 8, t: 12, b: 18 }, ax = axis(ctx, W, H, pad);
  const pts = tr.points, path = tr.demandPath;
  const withPlan = (m) => f.capAt(m) + f.plannedAt(m);
  const max = Math.max(...pts.map((p) => Math.max(p.demandP90, p.capacity + (im.planned.find((x) => x.month === p.month) || { plannedCapacity: 0 }).plannedCapacity))) * 1.06;
  const y = (v) => H - pad.b - (v / max) * (H - pad.t - pad.b);
  const s = svg("svg", { viewBox: `0 0 ${W} ${H}`, class: "it-chart", role: "img", "aria-label": `Car charging position: demand ${f.cross ? `exceeds listed practical capacity from ${f.cross}` : "stays within listed practical capacity"}; planned sites assumed commissioned from ${f.commission}` });
  const g = svg("g"); s.append(g); yearTicks(g, ax, H);
  g.append(svg("text", { x: pad.l + 4, y: H / 2, class: "it-axis" }, "No listed-capacity history"));
  // gap shading between demand and with-plan capacity, monthly
  const mon = path.map((d) => ({ m: d.month, d: d.demand, c: withPlan(d.month) }));
  for (let i = 0; i < mon.length - 1; i++) { const a = mon[i], b = mon[i + 1], short = (a.d + b.d) / 2 > (a.c + b.c) / 2;
    g.append(svg("path", { d: `M${ax.x(a.m)},${y(a.d)}L${ax.x(b.m)},${y(b.d)}L${ax.x(b.m)},${y(b.c)}L${ax.x(a.m)},${y(a.c)}Z`, class: short ? "it-gap-short" : "it-gap-head" })); }
  // bars: listed practical capacity, no new build
  const bw = 9; for (const p of pts) { const x = ax.x(p.month); const bar = svg("rect", { x: x - bw / 2, y: y(p.capacity), width: bw, height: H - pad.b - y(p.capacity), class: "it-bar" });
    tip.bind(bar, () => [`${p.month} · listed practical capacity (no new build)`, `${fmt(p.capacity)} kWh/day, modelled`, `Operating share ${fmt(ctx.availability, 4)} (reported point-in-time station shares, S50 + S49; not uptime)`, "Listed, not verified operational", ctx.analyst ? `Analyst: nameplate ${fmt(ctx.nameplate)} · operational ${fmt(ctx.operational)} kWh/day at the horizon` : "Basis: modelled; class split not shown until parity-tested"]);
    g.append(bar); }
  // P10-P90 band at points (observed point has no spread)
  g.append(svg("path", { d: `M${pts.map((p) => `${ax.x(p.month)},${y(p.demandP90)}`).join("L")}L${pts.slice().reverse().map((p) => `${ax.x(p.month)},${y(p.demandP10)}`).join("L")}Z`, class: "it-band" }));
  if (cmp && cmp !== out) { const cf = impactFacts({ ...ctx, out: cmp }); g.append(svg("path", { d: `M${cmp.trajectory.demandPath.map((d) => `${ax.x(d.month)},${y(d.demand)}`).join("L")}`, class: "it-ghost" }), svg("path", { d: `M${cmp.trajectory.demandPath.map((d) => `${ax.x(d.month)},${y(cf.capAt(d.month) + cf.plannedAt(d.month))}`).join("L")}`, class: "it-ghost" })); }
  g.append(svg("path", { d: `M${mon.map((x) => `${ax.x(x.m)},${y(x.c)}`).join("L")}`, class: "it-line-plan" }));
  g.append(svg("path", { d: `M${ax.x(pts[0].month)},${y(pts[0].demand)}L${path.map((d) => `${ax.x(d.month)},${y(d.demand)}`).join("L")}`, class: "it-line-demand" }));
  g.append(svg("circle", { cx: ax.x(pts[0].month), cy: y(pts[0].demand), r: 2.6, class: "it-dot-obs" }));
  const mark = (m, label, cls, row) => { if (!m) return; const x = ax.x(m); g.append(svg("line", { x1: x, x2: x, y1: pad.t, y2: H - pad.b, class: cls }), svg("text", { x: x - 2, y: pad.t + 8 + 10 * row, class: "it-axis", "text-anchor": "end" }, label)); };
  mark(f.cross, `demand passes listed capacity ${f.cross}`, "it-rule-crit", 0); mark(f.commission, `selected sites assumed commissioned ${f.commission}`, "it-rule-copper", 1);
  g.append(svg("text", { x: 2, y: pad.t + 8, class: "it-axis" }, `${fmt(max / 1e3, 0)}k`), svg("text", { x: 2, y: H - pad.b, class: "it-axis" }, "0"));
  // focusable year points with gap hover; click pins and lists the short units
  const pinned = el("div", { class: "it-pinned", "aria-live": "polite" });
  for (const p of pts.slice(1)) {
    const c = withPlan(p.month), gap = p.demand - c, hit = svg("circle", { cx: ax.x(p.month), cy: y(p.demand), r: 5, class: "it-pt", "data-year": p.month, "aria-label": `${p.month}: demand ${fmt(p.demand)} kWh/day` });
    tip.bind(hit, () => [`${p.month} · car public demand ${fmt(p.demand)} kWh/day (${ctx.params["demand.quantile"].toUpperCase()}; P10–P90 ${fmt(p.demandP10)}–${fmt(p.demandP90)})`,
      `Listed + selected sites (if commissioned as assumed, ${f.commission}): ${fmt(c)} kWh/day`, gap > 0 ? `Modelled shortfall ${fmt(gap)} kWh/day; ${pct(c / p.demand)} of demand within capacity; ≈ ${fmt(gap / p.cNew)} extra 60 kW guns pooled` : `Headroom if demand were evenly spread: ${fmt(-gap)} kWh/day`,
      `Unit-sum view: ${p.unitsShort} unit(s) short, ${fmt(p.unitSum)} extra chargers (before the plan)`, `Status: ${mIdx(p.month) <= mIdx(ctx.unitValidatedTo) ? "modelled" : "scenario unvalidated"}`], () => {
      pinned.replaceChildren(el("p", { class: "sw-small" }, el("b", { text: `${p.month}: short units (unit sum) ` }), ...p.units.map((u, ui) => [u, ui]).filter(([u]) => u.add > 0).map(([u, ui]) => el("button", { type: "button", class: "sw-btn sw-btn-small", onclick: () => ctx.onSelectUnit(ui) }, `${ctx.M.units[ui].name} (${u.add})`))));
    });
    g.append(hit);
  }
  hover.listen((m) => {});
  const hzPt = pts.find((p) => p.month === ctx.params["demand.horizon"]) || pts.at(-1);
  const legend = el("p", { class: "it-legend" }, el("span", {}, el("i", { class: "it-sw it-sw-bar" }), "Listed practical capacity (no new build)"), el("span", {}, el("i", { class: "it-sw it-sw-demand" }), "Car demand (requirement)"), el("span", {}, el("i", { class: "it-sw it-sw-plan" }), "With selected sites, if commissioned as assumed"), el("span", {}, el("i", { class: "it-sw it-sw-short" }), "Modelled shortfall"), el("span", {}, el("i", { class: "it-sw it-sw-head" }), "Headroom if evenly spread"));
  const glance = el("p", { class: "it-glance", text: `${f.cross ? `Under the current assumptions car demand overtakes listed practical capacity in ${f.cross}.` : "Car demand stays within listed practical capacity over the forecast."} If the selected sites are sanctioned now and take ${f.lead} months, their chargers arrive in ${f.commission}${f.ratioAtCommission !== null ? `, when demand is ${f.ratioAtCommission >= 1 ? `${fmt(100 * (f.ratioAtCommission - 1), 0)}% above` : `${fmt(100 * (1 - f.ratioAtCommission), 0)}% below`} listed plus planned capacity` : ""}${f.crossPlan ? `; at ${ctx.params["demand.quantile"].toUpperCase()} demand stays above capacity with the selected sites from ${f.crossPlan}` : ""}. Unit sum at ${hzPt.month}: ${hzPt.unitsShort} unit(s) short, ${fmt(hzPt.unitSum)} extra chargers.` });
  const badge = el("p", { class: "it-badge-model", text: "Modelled · unvalidated: no charging-session, queue or per-charger energy data exist for Karnataka. Statewide pooled." });
  const sens = el("div", { class: "it-sens" });
  const analyst = () => el("div", {}, el("p", { class: "sw-small", text: `Q = w × a × 24 h × n × p_del × min(H/24, ρ*(n, P_wait)/k). Statewide D ≤ ΣQ is "headroom if evenly spread", never "adequate". BESCOM FY24 metered utilisation 2.0% (diagnostic). Measured 2026-12-12 at defaults, single-setting D/Q at 2027-12 ranged 0.49–2.11.` }),
    el("button", { type: "button", class: "sw-btn sw-btn-small", "data-action": "sensitivity-bracket", onclick: () => ctx.onBracket(sens) }, "Compute capacity sensitivity bracket (E10b)"), sens);
  return tile("t3", "Car charging position: demand vs practical capacity", "Under the model's assumptions, will listed public chargers keep up with car demand, with and without the selected sites?", badge, el("div", {}, s, legend, glance, pinned),
    () => table(["Point", "Demand kWh/day", "P10–P90", "Listed capacity", "With selected sites", "Unit-sum extra chargers"], pts.map((p) => [p.month, fmt(p.demand), p.label === "observed" ? "observed fleet" : `${fmt(p.demandP10)}–${fmt(p.demandP90)}`, fmt(p.capacity), fmt(withPlan(p.month)), fmt(p.unitSum)])),
    analyst, ctx.analyst);
}

// ---------------- T4 deployment and coverage
function t4(ctx, tip) {
  const { out, cmp } = ctx, cv = out.impact.coverage, pl = out.planner, cur = out.supply.car.length, norm = out.statewide.norm, red = pl.redundancy.count, newS = pl.newSites.count, ann = 1250;
  const total = Math.max(cur + norm, cur + ann, cur + pl.measures.sites) * 1.02, W = 340, BH = 16, sx = (v) => (v / total) * (W - 8);
  const s = svg("svg", { viewBox: `0 0 ${W} 84`, class: "it-chart", role: "img", "aria-label": `Sites: ${fmt(cur)} listed car-capable, ${fmt(pl.measures.sites)} selected, ${fmt(norm)} norm-implied` });
  const seg = (row, x0, v, cls, lines) => { const r = svg("rect", { x: 4 + sx(x0), y: 6 + row * 22, width: Math.max(0.5, sx(v)), height: BH, class: cls }); tip.bind(r, () => lines); s.append(r); };
  seg(0, 0, cur, "it-s-listed", [`${fmt(cur)} car-capable listed public sites (${fmt(out.supply.dc.length)} with DC)`, "Listed, not verified operational"]);
  seg(0, cur, newS, "it-s-new", [`${fmt(newS)} new selected sites`, "BESCOM Configuration 1 (60 kW CCS2 + 2 × 12 kW LEV)", "Model-selected candidates, not approved sites"]);
  seg(0, cur + newS, red, "it-s-backup", [`${fmt(red)} back-up sites beside existing critical sites`, "Back-up pool fixed at the baseline supply"]);
  seg(1, 0, cur, "it-s-listed", ["Listed today", `${fmt(cur)} sites`]);
  seg(1, cur, out.statewide.corridorSites, "it-s-norm", [`${fmt(out.statewide.corridorSites)} highway sites (one side, ${ctx.params["norm.spacing"]} km spacing; spacing labelled "secondary report, unverified")`]);
  seg(1, cur + out.statewide.corridorSites, out.statewide.urbanSites, "it-s-norm2", [`${fmt(out.statewide.urbanSites)} town 1 km squares without a site`, "Assumes one ideally placed site per gap"]);
  const ax = 4 + sx(cur + ann); const annM = svg("path", { d: `M${ax},2l4,6h-8z`, class: "it-ann" }); tip.bind(annM, () => ["Announced: +1,250 stations (Budget Speech 2026-27 para 325, S58)", "Announced, not sanctioned at site level", "PM E-DRIVE: 1,571 allocated, 0 installed (S49, statewide)"]); s.append(annM);
  s.append(svg("text", { x: 4, y: 62, class: "it-axis", "data-site-states": `${cur}|${cur}|${cur + norm}|${cur + pl.measures.sites}` }, `Current ${fmt(cur)} = forecast without plan (no new build)`));
  s.append(svg("text", { x: 4, y: 76, class: "it-axis" }, `Planned ${fmt(cur + pl.measures.sites)} · required ${fmt(cur + norm)} · ▲ +1,250 announced`));
  const rows = [["highway", "Highways within DC spacing", cv.highway.before, cv.highway.after, cv.highway.ceiling, `${fmt(cv.highway.baseKm)} km`, `${fmt(cv.highway.gapKm - cv.highway.closedKm)} km of gap remain`, `${fmt(cv.highway.closedKm)} of ${fmt(cv.highway.gapKm)} gap km closed · ceiling ${fmt(cv.highway.ceilingKm)} km reachable by eligible candidates`, "corridorGaps", cmp && cmp !== out ? cmp.impact.coverage.highway.after : null],
    ["town", "Town 1 km squares with a charger", cv.town.before, cv.town.after, cv.town.ceiling, `${fmt(cv.town.base)} squares`, `${fmt(cv.town.gaps - cv.town.covered)} squares remain`, `${fmt(cv.town.covered)} of ${fmt(cv.town.gaps)} gap squares covered · ceiling ${fmt(cv.town.ceilingCells)}`, "urbanGaps", cmp && cmp !== out ? cmp.impact.coverage.town.after : null],
    ["people", `People within ${ctx.params["access.threshold"]} km road-equivalent`, cv.people.before, cv.people.after, cv.people.ceiling, `${fmt(cv.people.base / 1e6, 2)} M people (WorldPop est.)`, `${fmt(cv.people.beyondAfterUpperBound / 1e6, 2)} M people remain (upper bound)`, `Settlements ${pct(cv.settlements.before)} → ${pct(cv.settlements.after)} (${fmt(cv.settlements.reached)} of ${fmt(cv.settlements.beyond)} under-served reached; ceiling ${fmt(cv.settlements.ceiling)})`, "underserved", cmp && cmp !== out ? cmp.impact.coverage.people.after : null]];
  const list = el("div", { class: "it-rows" }, rows.map(([k, label, b, a, c, base, rem, more, layer, ghost]) => {
    const bar = el("div", { class: "it-row-bar", role: "img", "aria-label": `${label}: ${pct(b)} today, ${pct(a)} after the selected sites, ceiling ${pct(c)}` },
      el("i", { class: "it-r-today", style: `width:${100 * b}%` }), el("i", { class: "it-r-added", style: `left:${100 * b}%;width:${Math.max(0, 100 * (a - b))}%` }),
      c !== null ? el("i", { class: "it-r-ceil", style: `left:${100 * c}%` }) : null, ghost !== null ? el("i", { class: "it-r-ghost", style: `left:${100 * ghost}%` }) : null);
    const row = el("div", { class: "it-row", "data-coverage-row": k }, el("div", { class: "it-row-l" }, el("b", { text: label }), el("span", { text: `${pct(b)} → ${pct(a)}` })), bar, el("small", { text: `${base} · ${rem}` }));
    tip.bind(row, () => [`${label}`, `Today ${pct(b)} · with selected sites ${pct(a)} · ceiling with eligible candidates ${pct(c)}`, more, "Back-up sites included; straight line × detour for people; WorldPop placement (estimate)", "Click to show this gap on the map"], () => ctx.onShowLayer(layer));
    return row; }));
  const caption = el("p", { class: "it-caption", text: "Counts of sites, not coverage. Norm-implied sites assume one ideally placed site per gap, including gaps with no candidate premise. Coverage achieved is shown below; the dashed rule is the most any eligible candidate could reach." });
  const glance = el("p", { class: "it-glance", text: `The selection deploys ${fmt(pl.measures.sites)} sites against ${fmt(norm)} norm-implied sites. Highway coverage ${pct(cv.highway.before, 0)} → ${pct(cv.highway.after, 0)}, town squares ${pct(cv.town.before, 0)} → ${pct(cv.town.after, 0)}, close to the ceiling the current candidate premises allow (${pct(cv.highway.ceiling, 0)} / ${pct(cv.town.ceiling, 0)}). ${fmt(cv.people.beyondAfterUpperBound / 1e6, 1)} M people remain beyond ${ctx.params["access.threshold"]} km.` });
  const legend = el("p", { class: "it-legend" }, el("span", {}, el("i", { class: "it-sw it-sw-today" }), "Covered today"), el("span", {}, el("i", { class: "it-sw it-sw-added" }), "Added by selected sites"), el("span", {}, el("i", { class: "it-sw it-sw-ceil" }), "Ceiling (eligible candidates)"), cmp && cmp !== out ? el("span", {}, el("i", { class: "it-sw it-sw-ghost" }), "Comparison") : null);
  return tile("t4", "Deployment and coverage", "How much infrastructure does the selection deploy, and, separately, how much coverage does it achieve?", null, el("div", {}, s, caption, list, legend, glance),
    () => table(["Goal", "Base", "Today", "With selected sites", "Ceiling", "Remaining"], rows.map(([, label, b, a, c, base, rem]) => [label, base, pct(b), pct(a), pct(c), rem])),
    () => el("p", { class: "sw-small", text: `Norms: spacing ${ctx.params["norm.spacing"]} km, urban basis ${ctx.params["norm.urbanBasis"]}, access threshold ${ctx.params["access.threshold"]} km, detour × ${ctx.params["access.detour"]}, weighting ${ctx.params["demand.weighting"]}.` }), ctx.analyst);
}

// ---------------- T5 district priorities
function t5(ctx, f, tip) {
  const { out, cmp } = ctx, rows = out.shortage.rows, pu = out.planner.perUnit, iu = out.impact.units, cmpRows = cmp && cmp !== out ? cmp.shortage.rows : null;
  const y0 = mIdx("2024-01"), y1 = mIdx(out.fleet.months.at(-1)), W = 150, X = (m) => 4 + ((Math.max(y0, Math.min(y1, mIdx(m))) - y0) / (y1 - y0)) * (W - 8);
  const dateOf = (s) => (s.startsWith("already") ? ctx.registrationsThrough : /^\d{4}-\d{2}$/.test(s) ? s : null);
  const sortKey = ctx.unitSort || "date";
  const order = rows.map((_, i) => i).sort((a, b) => { if (sortKey === "spend") return pu[b].cost - pu[a].cost; if (sortKey === "people") return (iu[b].peopleBeyond || 0) - (iu[a].peopleBeyond || 0);
    const da = rows[a].shortage.car.decision, db = rows[b].shortage.car.decision, v = (d) => (d === "now" ? -1 : d ? mIdx(d) : 1e9); return v(da) - v(db); });
  const shown = ctx.unitsAll ? order : order.slice(0, 10);
  const maxSpend = Math.max(...pu.map((x) => x.cost), 1);
  const head = el("p", { class: "it-assume", text: `Planning dates are model-derived (modelled shortage month − lead time − grid delay). They are not statutory or official deadlines. Lead time ${ctx.params["delivery.lead"]} months (provisional choice; 12 = MHI plan, 36 = FAME-II experience) · grid delay ${ctx.params["delivery.gridDelay"] || 0} months · forecast ${ctx.params["demand.quantile"].toUpperCase()} · capacity scenario ${ctx.params["cap.scenario"]} · dates after ${ctx.unitValidatedTo} rest on the unvalidated forecast.` });
  const summary = el("p", { class: "it-summary", "data-unit-summary": "", text: `${f.due} of ${rows.length} units have a planning date of now or on or before ${ctx.today} · ${f.urgent} in urgent states · ${f.shortNow} short at ${ctx.registrationsThrough}` });
  const sortSel = el("select", { "aria-label": "Sort district units", onchange: (e) => ctx.onUnitSort(e.target.value) }, [["date", "Planning date"], ["spend", "Planned ₹"], ["people", "People beyond reach"]].map(([v, l]) => el("option", { value: v, selected: v === sortKey }, l)));
  const list = el("div", { class: "it-units", role: "list" }, shown.map((i) => {
    const r = rows[i], sh = r.shortage.car, d = sh.decision, lo = dateOf(sh.byScenario.low), ce = dateOf(sh.byScenario.central), hi = dateOf(sh.byScenario.high);
    const t = svg("svg", { viewBox: `0 0 ${W} 16`, class: "it-tl", "aria-hidden": "true" });
    t.append(svg("line", { x1: X(ctx.today), x2: X(ctx.today), y1: 0, y2: 16, class: "it-today" }));
    if (lo || hi) t.append(svg("rect", { x: X(lo || ce || hi), y: 6, width: Math.max(2, X(hi || ce || lo) - X(lo || ce || hi)), height: 4, class: "it-win" }));
    if (!hi && ce) t.append(svg("path", { d: `M${W - 6},4l4,4l-4,4`, class: "it-arrow" }));
    if (ce) t.append(svg("circle", { cx: X(ce), cy: 8, r: 3, class: "it-ce" }));
    if (d) { const dx = d === "now" ? X(ctx.registrationsThrough) : X(d); t.append(svg("path", { d: `M${dx},3l4,5l-4,5l-4,-5z`, class: mIdx(ce || ctx.today) > mIdx(ctx.unitValidatedTo) ? "it-dec it-dec-hollow" : "it-dec" })); }
    if (cmpRows && cmpRows[i].shortage.car.decision && cmpRows[i].shortage.car.decision !== d) { const cd = cmpRows[i].shortage.car.decision; t.append(svg("path", { d: `M${cd === "now" ? X(ctx.registrationsThrough) : X(cd)},3l4,5l-4,5l-4,-5z`, class: "it-dec-ghost" })); }
    const flags = [];
    if (sh.byScenario.central.startsWith("already")) flags.push("short now");
    if (d === "now" || (d && d <= ctx.today)) flags.push("⏱ planning date passed");
    if (iu[i].shortAfterPlan && pu[i].sites === 0) flags.push("⚠ short at horizon, no selected site");
    const row = el("div", { class: `it-unit it-state-${r.state.car.state.split(" ")[0].toLowerCase()}`, role: "listitem", "data-unit-row": i },
      el("span", { class: "it-unit-n", text: r.name }), t,
      el("span", { class: "it-alloc" }, el("i", { style: `width:${(100 * pu[i].cost) / maxSpend}%` }), el("b", { text: `${pu[i].sites} · ₹${fmt(pu[i].cost, 0)} L` })),
      flags.length ? el("span", { class: "it-unit-f", text: flags.join(" · ") }) : null);
    tip.bind(row, () => [`${r.name} · ${r.state.car.state}${r.state.car.borderline && r.state.car.borderline.length ? ` (borderline: ${r.state.car.borderline.join(", ")})` : ""}`,
      `Demand ÷ practical capacity ${fmt(r.ratio.car, 2)} · capacity gap ${r.capGap.car}`, `Shortage (low / central / high): ${sh.byScenario.low} / ${sh.byScenario.central} / ${sh.byScenario.high}`,
      `Planning date (model): ${d ?? "none before the forecast end"}${d && d !== "now" ? ` = ${sh.byScenario.central} − ${f.lead} months` : ""}`, `Selected sites ${pu[i].sites} · ₹${fmt(pu[i].cost, 1)} lakh · people beyond reach ${fmt(iu[i].peopleBeyond)} · newly reached ${fmt(iu[i].peopleReached)} (est.)`,
      "District unit = RTO group; demand by registering office (estimate). Statutory connection deadlines (KERC SoP 2022: 7/15/30 clear working days) are a different thing."], () => ctx.onSelectUnit(i));
    return row; }));
  const more = el("div", { class: "it-units-ctl" }, el("label", { class: "sw-small" }, "Sort ", sortSel), el("button", { type: "button", class: "sw-btn sw-btn-small", "data-action": "units-all", onclick: () => ctx.onUnitsAll() }, ctx.unitsAll ? "Top 10" : `All ${rows.length}`));
  const legend = el("p", { class: "it-legend" }, el("span", {}, el("i", { class: "it-sw it-sw-win" }), "Shortage window (low–high capacity)"), el("span", {}, el("i", { class: "it-sw it-sw-ce" }), "Central"), el("span", {}, el("i", { class: "it-sw it-sw-dec" }), "Planning date (model)"), el("span", {}, el("i", { class: "it-sw it-sw-hollow" }), "Unvalidated forecast"), el("span", {}, el("i", { class: "it-sw it-sw-todayl" }), "Today"));
  return tile("t5", "District priorities", "Which district units need a sanction decision first, and does the selection put sites there?", head, el("div", {}, summary, more, list, legend),
    () => table(["Unit", "State", "Shortage (central)", "Planning date", "Selected sites", "₹ lakh", "People beyond", "Newly reached"], order.map((i) => [rows[i].name, rows[i].state.car.state, rows[i].shortage.car.byScenario.central, rows[i].shortage.car.decision ?? "—", pu[i].sites, fmt(pu[i].cost, 1), fmt(iu[i].peopleBeyond), fmt(iu[i].peopleReached)])),
    () => el("p", { class: "sw-small", text: `Thresholds: pressure quantile ${ctx.params["states.pressureQ"]}, capacity ratio ${ctx.params["states.capRatio"]}, rising ratio ${ctx.params["states.risingRatio"]}, trend ${ctx.params["states.trendMethod"]}, minimum registrations ${ctx.params["states.minReg"]} (provisional).` }), ctx.analyst);
}

// ---------------- T6 money
function t6(ctx, tip) {
  const { out, cmp } = ctx, pl = out.planner, im = out.impact, metric = ctx.moneyMetric || "people";
  const ZERO = { rank: 0, role: "none", cost: 0, km: 0, urban: 0, settlements: 0, people: 0 }, pre = im.prefix.length ? im.prefix : [ZERO]; // a ₹0 budget selects nothing
  const endOf = (o) => (o.impact.prefix.length ? o.impact.prefix.at(-1) : ZERO);
  const val = (x) => (metric === "people" ? x.people : metric === "settlements" ? x.settlements : metric === "km" ? x.km : x.urban);
  const unit = { people: "people newly within reach", settlements: "settlements reached", km: "highway gap km closed", urban: "town squares covered" }[metric];
  const reruns = ctx.reruns || [];
  const xmax = Math.max(1, pre.at(-1).cost + pl.verification.cost, ...reruns.map((r) => r.budget), pl.measures.totalProjectCost + pl.verification.cost, ctx.params["plan.budget"]) * 1.02; // ≥ 1: a ₹0 budget still draws an axis
  const ymax = Math.max(val(pre.at(-1)), ...reruns.map((r) => val(r)), ...(cmp && cmp !== out ? [val(endOf(cmp))] : [])) * 1.08 || 1;
  const W = 340, H = 170, pad = { l: 44, r: 8, t: 10, b: 48 }, x = (v) => pad.l + (v / xmax) * (W - pad.l - pad.r), y = (v) => pad.t + (1 - v / ymax) * (H - pad.t - pad.b - 22);
  const s = svg("svg", { viewBox: `0 0 ${W} ${H}`, class: "it-chart", role: "img", "aria-label": `Public money: ${lakh(pl.totalPublic)} public, ${lakh(pl.measures.operatorShare)} operator; selection-order curve of ${unit}` });
  s.append(svg("path", { d: `M${x(0)},${y(0)}L${pre.map((p) => `${x(p.cost)},${y(val(p))}`).join("L")}`, class: "it-curve" }));
  if (cmp && cmp !== out) s.append(svg("path", { d: `M${x(0)},${y(0)}L${cmp.impact.prefix.map((p) => `${x(p.cost)},${y(val(p))}`).join("L")}`, class: "it-ghost" }));
  const bx = x(ctx.params["plan.budget"]); s.append(svg("line", { x1: bx, x2: bx, y1: pad.t, y2: H - pad.b + 20, class: "it-rule-strong" }), svg("text", { x: Math.min(bx + 2, W - 40), y: pad.t + 8, class: "it-axis" }, "budget"));
  // focusable curve points every 5% of spend (keyboard reachable); rerun markers
  const step = Math.max(1, Math.floor(pre.length / 20));
  for (let i = step - 1; i < pre.length; i += step) { const p = pre[i], c = svg("circle", { cx: x(p.cost), cy: y(val(p)), r: 3, class: "it-pt-small" });
    tip.bind(c, () => [`Selection order: first ${lakh(p.cost)}`, `${fmt(p.rank)} sites (back-ups first) · ${fmt(val(p))} ${unit}`, i >= step ? `Last ${fmt(pre[i].cost - pre[i - step].cost, 0)} lakh added ${fmt(val(pre[i]) - val(pre[i - step]))} ${unit}` : "", "Not a rerun: a smaller budget may choose slightly differently"]); s.append(c); }
  for (const r of reruns) { const c = svg("rect", { x: x(r.budget) - 3.5, y: y(val(r)) - 3.5, width: 7, height: 7, class: "it-rerun" }); tip.bind(c, () => [`Rerun at ₹${fmt(r.budget)} lakh budget`, `${fmt(r.sites)} sites · ${fmt(val(r))} ${unit}`, "A separate engine run with only the budget changed"]); s.append(c); }
  // funding bar on the same ₹ axis: public by category, back-ups, field checks (outside the infrastructure total), operator
  const yb = H - pad.b + 8, bh = 12; let acc = 0;
  const sub = { A: 0, B: 0, C: 0 }; for (const st of pl.sites) if (st.role !== "redundancy" && st.intervention !== "upgrade") sub[st.category] += st.cost.public;
  const nC = pl.sites.filter((st) => st.category === "C" && st.intervention !== "upgrade").length;
  const segs = [["A", sub.A, "it-f-a", `Category A new sites: ${pl.measures.categories.A || 0} sites (100% subsidy)`], ["B", sub.B, "it-f-b", `Category B new sites: ${pl.measures.categories.B || 0} sites`], ["C", sub.C, "it-f-c", `Category C new sites: ${nC} sites`],
    ...(pl.measures.upgrades ? [["upgrade", pl.measures.upgradeCost, "it-f-up", `Upgrades of listed sites: ${pl.measures.upgrades} (Category C shares)`]] : []),
    ["backup", pl.redundancy.cost, "it-f-bk", `Back-up sites: ${pl.redundancy.count}`], ["operator", pl.measures.operatorShare, "it-f-op", "Operator contribution (PM E-DRIVE shares)"]];
  for (const [k, v, cls, label] of segs) { const r = svg("rect", { x: x(acc), y: yb, width: Math.max(0.5, x(acc + v) - x(acc)), height: bh, class: cls, "data-fund": k });
    tip.bind(r, () => k === "upgrade" ? [label, lakh(v), `Per upgrade ${lakh(out.costs.per.U.total)} = one car DC gun + ${fmt(100 * ctx.params["cost.upgradeGrid"])}% of a new connection's grid work (assumption)`] : [label, lakh(v), `Per site ${lakh(out.costs.per.C.total)} = EVSE ${lakh(out.costs.per.C.evseIncl)} (BEE Oct 2025 benchmark, incl. GST) + grid connection ${lakh(out.costs.per.C.upstream)} (${out.costs.upstreamSource})`, "Subsidy shares: A 100%; B 80% upstream + 70% EVSE (excl. GST); C 80% upstream"]); s.append(r); acc += v; }
  const vr = svg("rect", { x: x(acc) + 2, y: yb, width: Math.max(2, x(pl.verification.cost) - x(0)), height: bh, class: "it-f-ver" }); tip.bind(vr, () => [`Field verification: ${pl.verification.sites} sites, ${lakh(pl.verification.cost)}`, "Public outlay outside the infrastructure total"]); s.append(vr);
  if (cmp && cmp !== out) s.append(svg("rect", { x: x(0), y: yb - 2, width: x(cmp.planner.totalPublic + cmp.planner.measures.operatorShare) - x(0), height: bh + 4, class: "it-ghost-box" }));
  for (const t of [0, xmax / 2, xmax]) s.append(svg("text", { x: x(t), y: H - 6, class: "it-axis", "text-anchor": t === 0 ? "start" : t === xmax ? "end" : "middle" }, `₹${fmt(t / 100, 0)} cr`));
  s.append(svg("text", { x: 2, y: pad.t + 8, class: "it-axis" }, fmt(ymax >= 1e6 ? ymax / 1e6 : ymax, ymax >= 1e6 ? 1 : 0) + (ymax >= 1e6 ? " M" : "")));
  const metricSel = el("select", { "aria-label": "Outcome on the curve", onchange: (e) => ctx.onMoneyMetric(e.target.value) }, [["people", "People"], ["settlements", "Settlements"], ["km", "Highway km"], ["urban", "Town squares"]].map(([v, l]) => el("option", { value: v, selected: v === metric }, l)));
  const perPerson = pl.measures.peopleReached ? (pl.totalPublic * 1e5) / pl.measures.peopleReached : null;
  const glance = el("p", { class: "it-glance", text: `${lakh(pl.totalPublic)} public (including ${lakh(pl.verification.cost)} field checks) funds ${fmt(pl.measures.sites)} selected sites; with ${lakh(pl.measures.operatorShare)} from operators that is ${lakh(pl.measures.totalProjectCost)} of infrastructure. ₹${fmt(perPerson, 1)} public per person newly within reach · Category A ${pct(pl.measures.catAShare)} of subsidy (cap ${pct(ctx.params["plan.catACap"], 0)}).${reruns.length ? ` In separate reruns: ${reruns.map((r) => `₹${fmt(r.budget / 100, 0)} cr → ${fmt(val(r))}`).join(", ")} ${unit}.` : ""}` });
  const legend = el("p", { class: "it-legend" }, el("span", {}, el("i", { class: "it-sw it-sw-curve" }), "Selection-order curve (not a rerun)"), el("span", {}, el("i", { class: "it-sw it-sw-rerun" }), "Rerun at another budget"), el("span", {}, el("i", { class: "it-sw it-sw-fa" }), "A"), el("span", {}, el("i", { class: "it-sw it-sw-fb" }), "B"), el("span", {}, el("i", { class: "it-sw it-sw-fc" }), "C"), pl.measures.upgrades ? el("span", {}, el("i", { class: "it-sw it-sw-fup" }), "Upgrades") : null, el("span", {}, el("i", { class: "it-sw it-sw-fbk" }), "Back-ups"), el("span", {}, el("i", { class: "it-sw it-sw-fop" }), "Operator"), el("span", {}, el("i", { class: "it-sw it-sw-fver" }), "Field checks"));
  const analyst = () => el("div", {}, el("p", { class: "sw-small", text: "Benchmark costs, not quotes; the 0.5 km line length is assumed; the budget is not a sanction. Operator viability is not assessed here (see Phase 4 operator economics, illustrative)." }),
    el("button", { type: "button", class: "sw-btn sw-btn-small", "data-action": "extend-curve", onclick: () => ctx.onExtend() }, "Add a rerun at 3× budget"));
  return tile("t6", "Money: cost, funding and budget response", "What does the selection cost, who else contributes, and how do outcomes respond to the budget?", el("label", { class: "sw-small" }, "Curve shows ", metricSel), el("div", {}, s, legend, glance),
    () => table(["Item", "₹ lakh"], [["Public: new sites (A/B/C)", fmt(pl.newSites.cost - pl.measures.upgradeCost, 1)], ...(pl.measures.upgrades ? [["Public: upgrades of listed sites", fmt(pl.measures.upgradeCost, 1)]] : []), ["Public: back-ups", fmt(pl.redundancy.cost, 1)], ["Public: field verification", fmt(pl.verification.cost, 1)], ["Public outlay", fmt(pl.totalPublic, 1)], ["Operator contribution", fmt(pl.measures.operatorShare, 1)], ["Infrastructure total (excl. field checks)", fmt(pl.measures.totalProjectCost, 1)], ...reruns.map((r) => [`Rerun ₹${fmt(r.budget)} lakh: ${unit}`, fmt(val(r))])]),
    analyst, ctx.analyst);
}

export function renderImpact(host, ctx) {
  const tip = ctx.tip, f = impactFacts(ctx);
  const listeners = []; const hover = { set: (m) => listeners.forEach((fn) => fn(m)), listen: (fn) => listeners.push(fn) };
  host.replaceChildren(t1(ctx, f, tip), t2(ctx, tip, hover), t3(ctx, f, tip, hover), t4(ctx, tip), t5(ctx, f, tip), t6(ctx, tip));
  return f;
}
