// Financial Plan aggregation. Every figure is a sum of engine outputs: the per-site PM E-DRIVE costs of the costs node
// (planner.sites[].cost) and the planner's field-verification spend. No cost, share or rate is computed here, so Phase 4
// (cost assumptions) and Phase 5 (budget, sites, interventions) changes reach the Financial Plan through the engine only.
// A plan is summarised from its own output alone (costs.carKw, planner.budget, verification.perCheck): a comparison plan
// therefore always carries its own assumptions, never the active plan's.
// Pure ES module: no DOM; runs in the browser and in Node (tests/js/financial_plan_check.mjs).

const r6 = (v) => Math.round(v * 1e6) / 1e6; // ₹1 = 1e-5 lakh: removes division noise only (e.g. 9,067.65 / 610 → 14.865, not 14.86499…)
const zero = () => ({ sites: 0, newSites: 0, upgrades: 0, chargers: 0, kw: 0, evseExcl: 0, gst: 0, upstream: 0, total: 0, central: 0, other: 0, public: 0, operator: 0, verify: 0, verifySites: 0 });
const addTo = (a, b) => { for (const k of Object.keys(a)) a[k] += b[k] || 0; return a; };

// one planned site as financial lines (₹ lakh). central = the PM E-DRIVE subsidy actually counted inside the public cost
// (public = min(subsidy + other public funding, total) in the engine), other = the rest of the public cost.
// An upgrade adds one CCS-II gun of the plan's car charger power (costs.carKw) to a listed site.
export function siteLines(s, costs) {
  const c = s.cost, up = s.intervention === "upgrade", central = Math.min(c.subsidy, c.public);
  return { sites: 1, newSites: up ? 0 : 1, upgrades: up ? 1 : 0, chargers: up ? 1 : costs.evse.reduce((t, x) => t + x.count, 0), kw: up ? costs.carKw : costs.connected,
    evseExcl: c.evseExcl, gst: c.evseIncl - c.evseExcl, upstream: c.upstream, total: c.total, central, other: c.public - central, public: c.public, operator: c.operator };
}

export function financeSummary(out, M) {
  const pl = out.planner, costs = out.costs, bench = M.cfg.costing.evse_benchmark_inr_lakh_incl_gst;
  const all = zero(), byUnit = M.units.map(zero), outside = zero(), byKind = { new: zero(), upgrade: zero() }, byCat = {}, byRole = {}, byEscom = {}, byType = {};
  const sites = pl.sites.map((s) => {
    const x = siteLines(s, costs);
    addTo(all, x); addTo(s.unit >= 0 ? byUnit[s.unit] : outside, x); addTo(byKind[s.intervention === "upgrade" ? "upgrade" : "new"], x);
    addTo((byCat[s.intervention === "upgrade" ? "U" : s.category] ||= zero()), x); addTo((byRole[s.role] ||= zero()), x);
    addTo((byEscom[(s.context && s.context.escom) || "not recorded"] ||= zero()), x);
    // charger equipment by type: the engine's EVSE benchmark × count (the same sum as the costs node's evseIncl)
    const types = s.intervention === "upgrade" ? [{ type: `CCS-II ${costs.carKw} kW`, count: 1 }] : costs.evse;
    for (const t of types) { const r = (byType[t.type] ||= { count: 0, sites: 0, cost: 0 }); r.count += t.count; r.sites += 1; r.cost += t.count * bench[t.type]; }
    return { s, x };
  });
  // field verification: public spend on checking listed sites (not infrastructure), placed in the unit of each checked site
  const perV = pl.verification.perCheck, ids = new Set(pl.verification.siteIds);
  for (const t of out.supply.all) if (ids.has(t.id)) { const r = t.unit >= 0 ? byUnit[t.unit] : outside; r.verify += perV; r.verifySites += 1; }
  all.verify = pl.verification.cost; all.verifySites = pl.verification.sites;
  // budget: the rules the planner applied (P55): a site target or a goal finds the money; the budget applies once entered
  const B = pl.budget, publicReq = pl.totalPublic, infra = all.total, projectCost = infra + all.verify;
  const remaining = B.value - publicReq, gap = B.entered && publicReq > B.value + 1e-9 ? publicReq - B.value : 0;
  // uniform costing: the engine prices every new site of a plan identically (one benchmark configuration, one grid estimate)
  const subKm = pl.sites.filter((s) => s.intervention !== "upgrade" && Number.isFinite(s.subKm)).map((s) => s.subKm);
  return {
    all, byUnit, outside, byKind, byCat, byRole, byEscom, byType, sites,
    budget: { value: B.value, reference: B.reference, entered: B.entered, limiting: B.limiting, remaining, gap, utilisation: B.value > 0 ? publicReq / B.value : null, caps: B.unitCaps || {} },
    // infra = the cost of the planned sites (equipment, GST, grid); verification is public spend on checking listed sites, not infrastructure
    totals: { infra, projectCost, publicReq, publicSites: all.public, operator: all.operator, central: all.central, otherPublic: all.other, verify: all.verify,
      perChargingPoint: all.chargers ? r6(infra / all.chargers) : null, perKw: all.kw ? r6(infra / all.kw) : null, perSite: all.sites ? r6(infra / all.sites) : null },
    uniform: { newSite: costs.per.C.total, evseIncl: costs.per.C.evseIncl, upstream: costs.per.C.upstream, upstreamSource: costs.upstreamSource, upstreamUser: !!costs.upstreamUser,
      upgrade: costs.per.U.total, subKmMin: subKm.length ? Math.min(...subKm) : null, subKmMax: subKm.length ? Math.max(...subKm) : null, gridLabel: pl.sites.length ? pl.sites[0].gridLabel : null },
    // reconciliation against the engine's own totals (₹ lakh); each should be ~0
    check: { publicVsEngine: all.public + all.verify - pl.totalPublic, totalVsEngine: all.total - pl.measures.totalProjectCost, operatorVsEngine: all.operator - pl.measures.operatorShare,
      fundingVsCost: all.central + all.other + all.operator - all.total, componentsVsCost: all.evseExcl + all.gst + all.upstream - all.total,
      unitsVsAll: byUnit.reduce((t, u) => t + u.total + u.verify, 0) + outside.total + outside.verify - projectCost,
      verifyUnitsVsEngine: byUnit.reduce((t, u) => t + u.verify, 0) + outside.verify - all.verify,
      typesVsEvse: Object.values(byType).reduce((t, r) => t + r.cost, 0) - (all.evseExcl + all.gst) },
    evidence: M.cfg.planner.budgets_inr_lakh.evidence || null,
  };
}
