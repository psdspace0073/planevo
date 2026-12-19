// Financial Plan (Scenario Workspace tab). Presents the financial consequences of the active plan: every figure comes from
// financeSummary() (sums of the engine's per-site costs) or from the existing Phase 4 operator-economics arithmetic.
// Assumption controls are the workspace's own controls for the same engine parameters (no second set of assumptions).
// Infrastructure (equipment, GST, grid connection) is kept apart from field verification (public spend on checking listed
// sites): unit costs use infrastructure only. A comparison plan is summarised from its own output and its own settings.
import { financeSummary } from "../engine/finance-summary.js";
import { sameScope } from "../engine/engine-core.js";
import { resolveInputs, portfolioEconomics } from "./operator-economics.js";

export const FP_SECTIONS = [["overview", "Budget overview"], ["costs", "Cost breakdown"], ["funding", "Funding structure"], ["geography", "Geographic budget allocation"],
  ["assumptions", "Financial assumptions"], ["comparison", "Financial comparison"], ["opex", "Operating costs"], ["summary", "Financial decision summary"]];
// engine parameters that set costs, funding or the budget (Phase 3, 4 and 5), grouped by the question they answer;
// rendered with the workspace's own control()
export const FP_GROUPS = [["What a site costs", ["tech.carKw", "cost.gst", "cost.upstream", "cost.upgradeGrid"]],
  ["Who pays", ["cost.otherFunding", "cost.fuelCategory", "plan.catACap"]],
  ["Budget and how it is spent", ["plan.budget", "plan.budgetEntered", "plan.interventions", "plan.redundancyShare", "plan.verifyShare", "plan.verifyCost"]]];
export const FP_PARAMS = FP_GROUPS.flatMap(([, ids]) => ids);

export const money = (fmt, v) => (v === null || v === undefined || !Number.isFinite(v) ? "—" : Math.abs(v) >= 100 ? `₹${fmt(v / 100, 2)} crore` : `₹${fmt(v, 2)} lakh`);
const pctOf = (fmt, v, of) => (of > 0 && Number.isFinite(v) ? `${fmt((100 * v) / of, 1)}%` : "—");

// The budget position in one sentence (used by the overview headline and the decision summary)
function budgetSentence(F, m) {
  const b = F.budget, t = F.totals;
  if (b.gap > 0) return `The public requirement is ${m(b.gap)} above the entered budget of ${m(b.value)}: that amount is unfunded.`;
  if (b.limiting) return b.entered ? `It fits the entered budget of ${m(b.value)}, leaving ${m(Math.max(0, b.remaining))} unallocated.`
    : `${m(b.value)} is a reference amount, not an available or sanctioned budget (${m(Math.max(0, b.remaining))} of it is not allocated). Enter the budget available to plan against it.`;
  return b.entered ? `A site target or coverage goal sets this plan, so the budget does not limit it; the entered budget of ${m(b.value)} leaves ${m(Math.max(0, b.remaining))} unallocated.`
    : `A site target or coverage goal sets this plan, so it reports the public money it needs (${m(t.publicReq)}); no budget has been entered.`;
}

// Lines for the decision summary and the Decision File note (same text in both places)
export function financeLines(F, params, M, fmt) {
  const m = (v) => money(fmt, v), t = F.totals, b = F.budget, u = F.uniform;
  const top = F.byUnit.map((x, i) => [M.units[i].name, x.public + x.verify]).filter(([, v]) => v > 0).sort((a, z) => z[1] - a[1]).slice(0, 3);
  return [
    `Budget: ${budgetSentence(F, m)}`,
    `Total estimated project cost: ${m(t.projectCost)} = infrastructure ${m(t.infra)} for ${fmt(F.all.sites)} sites (${fmt(F.all.newSites)} new, ${fmt(F.all.upgrades)} upgrades; ${fmt(F.all.chargers)} charging points, ${fmt(F.all.kw)} kW connected) + field verification ${m(t.verify)} for ${fmt(F.all.verifySites)} listed sites.`,
    `Infrastructure unit costs: ${m(t.perSite)} per site, ${m(t.perChargingPoint)} per charging point, ${m(t.perKw)} per kW connected (field verification excluded). Every new site is costed at the same benchmark, ${m(u.newSite)}, so totals scale with the number of sites.`,
    `Funding: PM E-DRIVE subsidy ${m(t.central)} (scheme shares applied, not a sanction)${t.otherPublic > 0 ? `, other public funding ${m(t.otherPublic)}` : ""}${t.verify > 0 ? `, field verification ${m(t.verify)} (public)` : ""}, operators ${m(t.operator)}. Public funding required: ${m(t.publicReq)}.`,
    `Largest district allocations of public money: ${top.map(([n, v]) => `${n} ${m(v)}`).join(", ") || "none"}.`,
    `Cost components: charger equipment incl. GST ${m(F.all.evseExcl + F.all.gst)}, grid connection ${m(F.all.upstream)}${t.verify > 0 ? `; outside infrastructure, field verification ${m(t.verify)}` : ""}. Installation, civil works, land and contingency are not costed.`,
    `Assumptions: BEE October 2025 EVSE benchmark at ${fmt(100 * params["cost.gst"], 1)}% GST; grid connection ${u.upstreamUser ? `entered at ${m(u.upstream)} per new site` : `${m(u.upstream)} per new site from the ${u.upstreamSource}`}; ${params["cost.otherFunding"] ? `other public funding ₹${fmt(params["cost.otherFunding"], 1)} lakh per planned site (new or upgrade)` : "no other public funding entered"}; no contingency.`,
    "Unresolved: ESCOM demand notes, site quotes, civil and land costs, a sanctioned budget, and any scheme sanction for these sites.",
  ];
}

export function financialPlanView(ctx) {
  const { el, fmt, table, M, out, cmp, cmpParams, cmpLabel, params, PD, control, showVal, econ, reruns, open, setOpen, onMap, onPhase, onTab, onUnit, onDecision } = ctx;
  const F = financeSummary(out, M), t = F.totals, b = F.budget, u = F.uniform, m = (v) => money(fmt, v);
  const L = (v) => fmt(v, 2), pct = (v, of) => pctOf(fmt, v, of);
  const kpi = (title, value, sub, cls = "") => el("div", { class: `gl-kpi ${cls}`, "data-fp-kpi": title }, el("span", { class: "gl-kpi-t", text: title }), el("span", { class: "gl-kpi-v", text: value }), sub ? el("p", { class: "gl-kpi-s", text: sub }) : null);
  // stacked bar: segments [label, value, swatch class]; the table under each bar holds the same numbers
  const bar = (label, segs) => { const tot = segs.reduce((s, x) => s + Math.max(0, x[1]), 0) || 1;
    return el("div", { class: "fp-chart" }, el("div", { class: "fp-bar", role: "img", "aria-label": `${label}: ${segs.filter((x) => x[1] > 0).map(([l, v]) => `${l} ${m(v)}`).join(", ")}` },
      segs.filter((x) => x[1] > 0).map(([l, v, c]) => el("span", { class: `fp-seg ${c}`, style: `flex-basis:${(100 * v) / tot}%`, title: `${l}: ${m(v)} (${fmt((100 * v) / tot, 1)}%)` }))),
    el("div", { class: "fp-keys" }, segs.filter((x) => x[1] > 0).map(([l, v, c]) => el("span", { class: "fp-key" }, el("i", { class: c }), `${l} ${m(v)}`)))); };
  const note = (text, attrs = {}) => el("p", { class: "sw-small fp-note", ...attrs, text });
  // sibling sections: each opens and closes on its own; the open set is remembered across recalculations (no re-render on toggle)
  const sec = (key, body) => el("details", { class: "df-sec fp-sec", "data-fp": key, open: open.includes(key) ? true : null, ontoggle: (e) => setOpen(key, e.target.open) },
    el("summary", {}, el("b", { text: FP_SECTIONS.find((x) => x[0] === key)[1] })), body);
  // the uniform-costing statement: true of every plan the engine makes, with this plan's values
  const uniformText = () => `Every new site in this plan is costed the same: ${m(u.newSite)} = charger equipment ${m(u.evseIncl)} (BEE October 2025 benchmark, incl. GST) + grid connection ${m(u.upstream)} (${u.upstreamUser ? "entered by you" : u.upstreamSource}).`
    + (u.subKmMin !== null ? ` Planned new sites lie ${fmt(u.subKmMin, 1)}–${fmt(u.subKmMax, 1)} km from the nearest ${u.gridLabel || "substation"}; that distance does not change the cost.` : "")
    + ` Category A, B or C changes who pays, not what a site costs.${F.all.upgrades ? ` Each upgrade costs ${m(u.upgrade)}.` : ""} Totals therefore scale with the number of sites.`;

  // A. budget overview: the position in one sentence, then the five figures it is made of
  const overview = () => {
    const share = pct(t.operator, t.infra);
    const headline = F.all.sites
      ? `${fmt(F.all.sites)} planned sites would cost ${m(t.projectCost)}: ${m(t.infra)} to build and equip${t.verify > 0 ? `, plus ${m(t.verify)} to check ${fmt(F.all.verifySites)} listed chargers in the field` : ""}. Public money needed: ${m(t.publicReq)}; operators would pay ${m(t.operator)} (${share} of the infrastructure cost). ${budgetSentence(F, m)}`
      : `The plan selects no sites, so it has no infrastructure cost${t.verify > 0 ? ` (field verification ${m(t.verify)})` : ""}. ${budgetSentence(F, m)}`;
    const left = b.gap > 0 ? kpi("Funding gap", m(b.gap), "Public requirement above the entered budget: unfunded", "is-bad")
      : b.limiting || b.entered ? kpi("Remaining budget", m(Math.max(0, b.remaining)), `${pct(t.publicReq, b.value)} of the ${b.entered ? "entered budget" : "reference amount"} allocated`)
      : kpi("Remaining budget", "—", "No budget applies: a target or goal is set and no budget is entered");
    return el("div", {}, el("p", { class: "fp-headline", "data-fp-headline": "", text: headline }),
      el("div", { class: "gl-kpis fp-kpis" },
        kpi("Available budget", b.limiting || b.entered ? m(b.value) : "Not limiting", b.entered ? (b.limiting ? "Entered by the officer" : "Entered, but a site target or coverage goal sets the plan") : b.limiting ? "Reference amount: not an available or sanctioned budget" : "A site target or coverage goal sets the plan"),
        kpi("Required public funding", m(t.publicReq), [["PM E-DRIVE", t.central], ["other public", t.otherPublic], ["field checks", t.verify]].filter(([, v]) => v > 0).map(([l, v]) => `${l} ${m(v)}`).join(" · ") || "None"),
        left,
        kpi("Total estimated project cost", m(t.projectCost), `Infrastructure ${m(t.infra)} + field verification ${m(t.verify)}; ${fmt(F.all.sites)} sites, ${fmt(F.all.chargers)} charging points`),
        kpi("Operator contribution", m(t.operator), `${share} of the infrastructure cost, left to operators by the PM E-DRIVE shares (modelled, not committed)`)),
      el("h5", { text: "How the public money is used" }),
      bar("Public money", [["New sites", F.byKind.new.public - (F.byRole.redundancy ? F.byRole.redundancy.public : 0), "gl-sw-fb"], ["Back-up sites", F.byRole.redundancy ? F.byRole.redundancy.public : 0, "gl-sw-fbk"], ["Upgrades", F.byKind.upgrade.public, "gl-sw-fup"],
        ["Field verification", t.verify, "gl-sw-fver"], ...(b.limiting && b.gap === 0 ? [["Not allocated", Math.max(0, b.remaining), "fp-sw-free"]] : [])]),
      b.gap > 0 ? note(`The bar shows the public requirement; ${m(b.gap)} of it is above the entered budget.`, { "data-fp-gap-note": "" }) : null,
      F.evidence && F.evidence.karnataka_budget_2026_27_para_325 ? el("p", { class: "sw-small", "data-fp-announced": "" }, `For reference: ${F.evidence.karnataka_budget_2026_27_para_325.source} announces ${fmt(F.evidence.karnataka_budget_2026_27_para_325.stations)} stations at an estimated ${m(F.evidence.karnataka_budget_2026_27_para_325.estimated_cost_inr_lakh)} under PM E-DRIVE. This is an announced estimate, not an allocation available to this plan.`) : null);
  };

  // B. cost breakdown: infrastructure components, then what is not infrastructure, unit costs and per-configuration costs
  // (the site-by-site list lives in Portfolio → Planned sites: with uniform costing it repeated one benchmark per row)
  const costs = () => { const a = F.all, per = out.costs.per;
    const comps = [["Charger equipment (EVSE, excl. GST)", a.evseExcl, "BEE October 2025 benchmark (S34 FAQ Q6a)", "gl-sw-fb"], ["GST on charger equipment", a.gst, `${fmt(100 * params["cost.gst"], 1)}% (Phase 4)`, "gl-sw-fc"],
      ["Grid connection and electrical works", a.upstream, u.upstreamUser ? "Entered per site (Phase 4)" : out.costs.upstreamSource, "gl-sw-fa"]];
    const cfgRow = (k, label) => per[k] ? [label, L(per[k].evseIncl), L(per[k].upstream), L(per[k].total), L(per[k].subsidy), L(per[k].other), L(per[k].public), L(per[k].operator)] : null;
    return el("div", {}, note(uniformText(), { "data-fp-uniform": "" }),
      bar("Project cost by component", [...comps.map(([l, v, , c]) => [l, v, c]), ["Field verification (not infrastructure)", t.verify, "gl-sw-fver"]]),
      table(["Component", "₹ lakh", "Share", "Basis"], [...comps.map(([l, v, basis]) => [l, L(v), pct(v, t.projectCost), basis]),
        [el("b", { text: "Infrastructure cost" }), el("b", { text: L(t.infra) }), pct(t.infra, t.projectCost), `${fmt(a.sites)} sites`],
        ["Field verification of listed sites (not infrastructure)", L(t.verify), pct(t.verify, t.projectCost), `${fmt(a.verifySites)} checks at ₹${fmt(out.planner.verification.perCheck, 2)} lakh (Phase 5)`],
        ["Installation and civil works", "not costed", "—", "No benchmark is held; the EVSE benchmark covers equipment"], ["Land and site preparation", "not costed", "—", "Premises are assumed to be provided by the host"], ["Contingency", "none", "—", "None is added to benchmark costs"],
        [el("b", { text: "Total estimated project cost" }), el("b", { text: L(t.projectCost) }), "100%", ""]]),
      el("h5", { text: "Infrastructure unit costs (field verification excluded)" }),
      table(["Measure", "Value", "What is counted"], [["Per site", m(t.perSite), `${fmt(a.sites)} sites (${fmt(a.newSites)} new, ${fmt(a.upgrades)} upgrades)`],
        ["Per charging point", m(t.perChargingPoint), `${fmt(a.chargers)} charging points: ${out.costs.evse.map((x) => `${x.count} × ${x.type}`).join(" + ")} per new site${a.upgrades ? `; 1 × CCS-II ${out.costs.carKw} kW per upgrade` : ""}`],
        ["Per kW connected", m(t.perKw), `${fmt(a.kw)} kW: ${fmt(out.costs.connected)} kW per new site${a.upgrades ? `, ${fmt(out.costs.carKw)} kW per upgrade` : ""}`]]),
      el("h5", { text: "Cost per site configuration (₹ lakh)" }),
      table(["Configuration", "EVSE incl. GST", "Grid connection", "Total", "PM E-DRIVE subsidy", "Other public", "Public", "Operator"],
        [cfgRow("A", `New site, Category A: ${out.costs.evse.map((x) => `${x.count} × ${x.type}`).join(" + ")} (${fmt(out.costs.connected)} kW)`), cfgRow("B", "New site, Category B"), cfgRow("C", "New site, Category C"), a.upgrades || params["plan.interventions"] !== "new" ? cfgRow("U", `Upgrade: +1 × CCS-II ${out.costs.carKw} kW at a listed site (Category C shares)`) : null].filter(Boolean)),
      el("div", { class: "sw-actions" }, el("button", { type: "button", class: "sw-btn sw-btn-small", "data-action": "fp-sites", onclick: () => onTab("sites") }, `Open the ${fmt(a.sites)} planned sites (Portfolio → Planned sites, with costs and CSV export)`))); };

  // C. funding structure: who pays for the infrastructure, then the public spend outside it
  const funding = () => { const sh = M.cfg.costing.subsidy_shares, pm = out.planner.measures, U = F.byCat.U;
    return el("div", {}, bar("Funding structure", [["PM E-DRIVE subsidy", t.central, "gl-sw-fb"], ["Other public funding", t.otherPublic, "gl-sw-fc"], ["Operators", t.operator, "gl-sw-fop"], ["Field verification (public, not infrastructure)", t.verify, "gl-sw-fver"]]),
      table(["Source", "₹ lakh", "Share of project cost", "Status"], [
        ["Central subsidy: PM E-DRIVE", L(t.central), pct(t.central, t.projectCost), "Scheme shares applied to benchmark costs; not a sanction or release for these sites"],
        ["Other public funding (state or other scheme)", L(t.otherPublic), pct(t.otherPublic, t.projectCost), `Entered in Phase 4: ₹${fmt(params["cost.otherFunding"] || 0, 1)} lakh per planned site, new or upgrade (never above the site's cost); not confirmed`],
        ["Private operators", L(t.operator), pct(t.operator, t.projectCost), "The cost the subsidy shares leave to operators (modelled, not committed)"],
        [el("b", { text: "Infrastructure cost" }), el("b", { text: L(t.infra) }), pct(t.infra, t.projectCost), "Sum of the three rows above"],
        ["Field verification (plan budget, public)", L(t.verify), pct(t.verify, t.projectCost), "Share of the plan budget for checking listed sites (Phase 5); not infrastructure"],
        [el("b", { text: "Total estimated project cost" }), el("b", { text: L(t.projectCost) }), "100%", ""],
        ["Public funding required", L(t.publicReq), pct(t.publicReq, t.projectCost), "PM E-DRIVE + other public + field verification"],
        ["Unfunded requirement", L(b.gap), pct(b.gap, t.projectCost), b.gap > 0 ? "Public requirement above the entered budget" : b.entered ? "None: within the entered budget" : "No budget entered: the reference amount is not available money"]]),
      el("h5", { text: "PM E-DRIVE subsidy shares by category" }),
      table(["Category", "Grid connection", "Charger equipment (excl. GST)", "Sites in plan", "Subsidy ₹ lakh"], [...["A", "B", "C"].map((c) => [c, `${fmt(100 * sh[c].upstream)}%`, `${fmt(100 * sh[c].evse)}%`, fmt(F.byCat[c] ? F.byCat[c].sites : 0), L(F.byCat[c] ? F.byCat[c].central : 0)]),
        ...(U ? [["Upgrades (Category C shares)", `${fmt(100 * sh.C.upstream)}%`, `${fmt(100 * sh.C.evse)}%`, fmt(U.sites), L(U.central)]] : [])]),
      note(`Category A sites take ${fmt(100 * pm.catAShare, 1)}% of the subsidy in this plan (cap ${fmt(100 * params["plan.catACap"], 0)}%, Phase 5). ${sh.source}. GST is not subsidy-eligible. No sanctioned or released funding for any site is held: every amount here is an estimate.`)); };

  // D. geographic allocation (reconciles with the totals: the last row equals the totals)
  const geography = () => { const caps = b.caps, up = F.all.upgrades > 0, pub = (x) => x.public + x.verify, ord = M.units.map((_, i) => i).sort((a, z) => pub(F.byUnit[z]) - pub(F.byUnit[a]) || a - z);
    const row = (name, x, cap) => [name, fmt(x.sites), ...(up ? [fmt(x.upgrades)] : []), L(x.public), L(x.verify), pct(pub(x), t.publicReq), L(x.operator), L(x.total), cap];
    const kinds = [["New sites", F.byKind.new], ["Upgrades of listed sites", F.byKind.upgrade]];
    return el("div", {}, note(`Every new site costs ${m(u.newSite)}${up ? ` and every upgrade ${m(u.upgrade)}` : ""}, so a unit's infrastructure cost is its number of sites × that amount; its public money also depends on the PM E-DRIVE category of each site. The table shows where sites are planned, not local differences in cost. Ordered by public money.`),
      el("div", { class: "sw-actions" }, el("button", { type: "button", class: "sw-btn sw-btn-small", "data-action": "fp-map", onclick: () => onMap("spend") }, "Show public site spend by district unit on the map"),
        el("button", { type: "button", class: "sw-btn sw-btn-small", "data-action": "fp-caps", onclick: () => onTab("budget") }, "Set district budget caps")),
      table(["District unit", "Sites", ...(up ? ["of which upgrades"] : []), "Public: sites ₹ lakh", "Field verification ₹ lakh", "Share of public funding", "Operator ₹ lakh", "Infrastructure ₹ lakh", "Cap on public site spend ₹ lakh"],
        [...ord.map((i) => row(M.units[i].name, F.byUnit[i], caps[M.units[i].key] ?? "none")), ...(F.outside.sites || F.outside.verify ? [row("Outside district units", F.outside, "—")] : []), row("All Karnataka", F.all, "")],
        (k) => { if (k < ord.length) onUnit(ord[k]); }),
      note("District units are the engine's 29 planning areas (RTO groups on Census 2011 districts), not districts. Public site spend is the figure the map, District budget and caps use; field verification is placed in the unit of each checked listed site."),
      el("h5", { text: "Cost by charger type" }),
      table(["Charger type", "Chargers", "Sites", "Equipment ₹ lakh (incl. GST)", "Benchmark per charger"], Object.entries(F.byType).map(([k, r]) => [k, fmt(r.count), fmt(r.sites), L(r.cost), `₹${fmt(M.cfg.costing.evse_benchmark_inr_lakh_incl_gst[k], 2)} lakh`])),
      el("h5", { text: "New build and upgrade expenditure" }),
      up ? el("div", {}, bar("New build and upgrade", [["New sites", F.byKind.new.total, "gl-sw-fb"], ["Upgrades", F.byKind.upgrade.total, "gl-sw-fup"]]),
        table(["Intervention", "Sites", "Infrastructure ₹ lakh", "Public", "Operator", "Per site"], kinds.map(([l, k]) => [l, fmt(k.sites), L(k.total), L(k.public), L(k.operator), k.sites ? L(Math.round((k.total / k.sites) * 1e6) / 1e6) : "—"])))
        : note(`This plan builds new sites only, so all ${m(t.infra)} of infrastructure is new build. Choose "What the plan may do" in Financial assumptions to consider upgrading listed sites.`, { "data-fp-new-only": "" }),
      el("h5", { text: "Funding by ESCOM area" }),
      table(["ESCOM", "Sites", "Infrastructure ₹ lakh", "Public", "Operator"], Object.entries(F.byEscom).sort((a, z) => z[1].public - a[1].public).map(([k, r]) => [k === "not recorded" ? "Not recorded (includes CESC Mysore's area, not held)" : k, fmt(r.sites), L(r.total), L(r.public), L(r.operator)]))); };

  // E. assumptions: the engine's own controls (same parameters as Phases 3-5) and the sourced constants they use
  const assumptions = () => { const host = el("div", { "data-fp-controls": "" }, FP_GROUPS.map(([title, ids]) => el("div", { class: "fp-cgroup" }, el("h5", { text: title }), el("div", { class: "fp-controls" }, ids.filter((id) => PD[id]).map((id) => control(PD[id]))))));
    // the phase panel may show the same controls: keep element ids unique
    host.querySelectorAll("[id]").forEach((n) => { n.id = `fp-${n.id}`; });
    for (const a of ["for", "aria-describedby", "aria-controls", "aria-labelledby", "list"]) host.querySelectorAll(`[${a}]`).forEach((n) => n.setAttribute(a, n.getAttribute(a).split(" ").map((x) => `fp-${x}`).join(" ")));
    const bench = M.cfg.costing.evse_benchmark_inr_lakh_incl_gst, e = econ && econ.inp, es = econ && econ.e;
    return el("div", {}, note("These are the engine's cost, funding and budget settings, the same ones as in Phases 3-5. A change here reruns the plan everywhere. District budget caps are set per district unit in Geographic distribution → District budget."), host,
      el("h5", { text: "Sourced values used" }),
      table(["Value", "Amount", "Source"], [...Object.entries(bench).filter(([k]) => k !== "basis" && k !== "source").map(([k, v]) => { const n = out.costs.evse.filter((x) => x.type === k).reduce((s, x) => s + x.count, 0);
          return [`EVSE benchmark: ${k}`, `₹${fmt(v, 2)} lakh incl. GST`, `S34 FAQ Q6(a), BEE October 2025${n ? ` · in this plan: ${n} per new site` : ""}`]; }),
        ["Grid connection per new site", m(u.upstream), u.upstreamUser ? "Entered by you (Phase 4)" : out.costs.upstreamSource], ["Contingency", "none applied", "The engine adds no contingency to benchmark costs"]]),
      el("h5", { text: "Operating assumptions (Phase 4, operator economics)" }),
      e ? table(["Value", "Setting", "Nature"], [["Charging tariff", `₹${fmt(e.tariff, 2)}/kWh`, "assumption"],
        ["Electricity purchase tariff", `₹${fmt(e.purchase, 2)}/kWh`, es.purchase === null || es.purchase === undefined || es.purchase === "" ? "KERC Tariff Order 2025 (S47)" : "entered (assumption)"],
        ["Fixed charge", `₹${fmt(e.common.fixed_charge_inr_per_kw_month)}/kW/month`, "KERC Tariff Order 2025 (S47)"],
        ["Maintenance", `${fmt(100 * e.common.annual_maintenance_rate_of_hardware, 1)}% of EVSE cost a year`, "assumption"], ["Land lease", `₹${fmt(e.common.annual_land_lease_inr)}/year`, "assumption"], ["Software", `₹${fmt(e.common.annual_software_cost_inr)}/year`, "assumption"],
        ["Utilisation", e.util === null || e.util === undefined ? "by district unit" : `${fmt(100 * e.util, 1)}%`, e.utilNote]]) : note(econ === null ? "Operating assumptions are not available in this copy." : "Loading operating assumptions…"),
      el("button", { type: "button", class: "sw-btn sw-btn-small", "data-action": "fp-phase4", onclick: () => onPhase(4) }, "Edit operating assumptions in Phase 4")); };

  // F. comparison: the comparison plan summarised from its own output and its own settings
  const comparison = () => { const same = !cmp || !cmpParams || [...new Set([...Object.keys(params), ...Object.keys(cmpParams)])].every((k) => JSON.stringify(params[k]) === JSON.stringify(cmpParams[k]));
    const runs = [...(reruns || []).filter((r) => r.infraCost !== undefined && r.budget !== b.value), { budget: b.value, sites: F.all.sites, totalCost: t.projectCost, infraCost: t.infra, publicCost: t.publicReq, operator: t.operator, cur: true }].sort((x, z) => x.budget - z.budget);
    const perSite = (r) => (r.sites ? Math.round((r.infraCost / r.sites) * 1e6) / 1e6 : null), varies = new Set(runs.map((r) => perSite(r)?.toFixed(2))).size > 1;
    const budgets = el("div", {}, el("h5", { text: "Alternative budgets (engine reruns, budget only)" }),
      out.planner.goal || out.planner.siteTarget ? note("A site target or coverage goal is set, so other budgets would buy the same sites.")
        : runs.length > 1 ? el("div", {}, table(["Budget", "Sites", "Total project cost", "Public funding required", "Operator contribution", ...(varies ? ["Infrastructure cost per site"] : [])], runs.map((r) => [`${m(r.budget)}${r.cur ? " (this plan)" : ""}`, fmt(r.sites), m(r.totalCost), m(r.publicCost), m(r.operator), ...(varies ? [m(perSite(r))] : [])])),
          varies ? null : note(`Infrastructure cost per site is ${m(perSite(runs[0]))} at every budget: a larger budget buys more sites at the same benchmark cost.`))
        : note("Calculating what other budgets buy…"));
    if (same) return el("div", { "data-fp-compare": "none" }, note(`Compared with: ${cmpLabel}. It has the same settings as this plan, so there is nothing to compare. Choose a saved plan in "Compare with" (top bar) to compare finances.`), budgets);
    const C = financeSummary(cmp, M), budgetOf = (x) => (x.budget.limiting ? `${m(x.budget.value)}${x.budget.entered ? " (entered)" : " (reference)"}` : "not limiting");
    const rows = [["Sites", (x) => x.all.sites, fmt], ["Charging points", (x) => x.all.chargers, fmt], ["Connected kW", (x) => x.all.kw, fmt], ["Infrastructure cost", (x) => x.totals.infra, m], ["Field verification", (x) => x.totals.verify, m],
      ["Total project cost", (x) => x.totals.projectCost, m], ["Public funding required", (x) => x.totals.publicReq, m], ["Operator contribution", (x) => x.totals.operator, m],
      ["Infrastructure cost per site", (x) => x.totals.perSite, m], ["Infrastructure cost per charging point", (x) => x.totals.perChargingPoint, m], ["Infrastructure cost per kW", (x) => x.totals.perKw, m]];
    const diff = (f, d) => { const v = f(F) - f(C); return Number.isFinite(v) ? (Math.abs(v) < 1e-9 ? "same" : `${v > 0 ? "+" : "−"}${d(Math.abs(v))}`) : "—"; };
    const differs = FP_PARAMS.filter((id) => PD[id] && JSON.stringify(params[id]) !== JSON.stringify(cmpParams[id])).map((id) => [PD[id].label, showVal(PD[id], params[id]), showVal(PD[id], cmpParams[id])]);
    return el("div", { "data-fp-compare": "plan" }, el("h5", { text: `This plan against: ${cmpLabel}` }),
      sameScope(out, cmp) ? null : note("The two plans cover different areas (district units, town or highway), so their totals describe different scopes."),
      table(["Measure", "This plan", "Comparison", "Difference"], [["Public budget", budgetOf(F), budgetOf(C), "—"], ...rows.map(([l, f, d]) => [l, d(f(F)), d(f(C)), diff(f, d)])]),
      el("h5", { text: "Financial assumptions that differ" }),
      differs.length ? table(["Setting", "This plan", "Comparison"], differs) : note("Both plans use the same cost, funding and budget settings: the differences above come from the sites each plan selects."),
      note("Each plan is summarised with its own settings. Compare plans (top bar) shows up to three plans side by side."), budgets); };

  // G. operating costs (annual), the Phase 4 operator-economics arithmetic summed over new sites; kept apart from capital costs
  const opex = () => { if (!econ || !econ.inp) return note(econ === null ? "Operating-cost inputs are not available in this copy." : "Loading operating-cost inputs…");
    const civil = econ.e.civil || 0, sumOf = (pf, k) => Object.values(pf.byCat).flat().reduce((s, r) => s + r.metrics[k], 0) / 1e5;
    const pf = portfolioEconomics(econ.inp, out, econ.e, civil), inp = econ.inp;
    const rows = [["Electricity purchase", sumOf(pf, "electricity"), "Energy × purchase tariff; energy depends on the utilisation assumption"], ["Fixed (demand) charge", sumOf(pf, "fixedCharge"), "KERC fixed charge × connected kW (sourced tariff)"],
      ["Maintenance", sumOf(pf, "maintenance"), `Share of EVSE cost (assumption)${inp.multiplier !== 1 ? `, × ${fmt(inp.multiplier, 2)} preset capital-cost multiplier` : ""}`], ["Land lease", sumOf(pf, "lease"), "Per site (assumption)"], ["Software", sumOf(pf, "software"), "Per site (assumption)"]];
    const total = rows.reduce((s, r) => s + r[1], 0);
    // the same arithmetic at the measured BESCOM utilisation, so the default's sensitivity is visible
    let alt = null;
    if (econ.e.utilBasis !== "bescom" && econ.model) { const e2 = { ...econ.e, utilBasis: "bescom" }, i2 = resolveInputs(econ.model, e2, out, M.cfg), p2 = portfolioEconomics(i2, out, e2, civil);
      alt = { util: i2.util, total: ["electricity", "fixedCharge", "maintenance", "lease", "software"].reduce((s, k) => s + sumOf(p2, k), 0) }; }
    return el("div", {}, note(`Annual operating costs of the ${fmt(pf.assessed)} new sites with a utilisation estimate (of ${fmt(pf.total)}), borne by operators. Not capital expenditure, not public funding, and not included in any total above.${F.all.upgrades ? ` The ${fmt(F.all.upgrades)} upgrades are not included: the operating arithmetic is defined for a full new site.` : ""}`),
      el("p", { class: "fp-headline", "data-fp-util": "" }, `Utilisation used: ${inp.util === null || inp.util === undefined ? "each site's district unit (demand-implied)" : `${fmt(100 * inp.util, 1)}% of 24-hour capacity`}. ${inp.utilNote}.`),
      table(["Annual operating cost", "₹ lakh a year", "Basis"], [...rows.map(([l, v, basis]) => [l, L(v), basis]), [el("b", { text: "Total recurring OPEX" }), el("b", { text: L(total) }), ""]]),
      alt ? note(`At the BESCOM measured utilisation (${fmt(100 * alt.util, 1)}%: FY24 metered EV-tariff energy, one ESCOM, one year), the same sites would cost ₹${L(alt.total)} lakh a year to operate. Choose the utilisation basis in Phase 4.`, { "data-fp-opex-alt": "" }) : null,
      note(`${inp.multiplier !== 1 || civil ? `Capital totals above use the benchmark costs: Phase 4's ${[inp.multiplier !== 1 ? `preset capital-cost multiplier (× ${fmt(inp.multiplier, 2)})` : null, civil ? `civil works (₹${fmt(civil, 2)} lakh per site)` : null].filter(Boolean).join(" and ")} feed only its illustrative payback, not these totals. ` : ""}Revenue would follow from the charging tariff, ₹${fmt(inp.tariff, 2)}/kWh, an assumption: no revenue, profit or payback is reported here.`, { "data-fp-opex-capex": "" })); };

  // H. decision summary (the same lines go into the Decision File note)
  const summary = () => el("div", {}, el("ul", { class: "fp-summary", "data-fp-summary": "" }, financeLines(F, params, M, fmt).map((l) => el("li", { text: l }))),
    el("button", { type: "button", class: "sw-btn sw-btn-small", "data-action": "fp-decision", onclick: onDecision }, "Open the Decision file"));

  const body = { overview, costs, funding, geography, assumptions, comparison, opex, summary };
  return el("div", { class: "fp", "data-financial-plan": "" }, FP_SECTIONS.map(([k]) => sec(k, body[k]())));
}
