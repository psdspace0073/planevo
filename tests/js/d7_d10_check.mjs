// Independent checks of corridor planning (D10) and upgrade-versus-new (D7).  node tests/js/d7_d10_check.mjs [--json]
// The main test needs no knowledge of the planner: feed its chosen sites back as map edits ("commissioned" / "upgraded") and
// the gap and access stages, which never see the plan, must shrink by exactly what the plan claims.
import { readFileSync } from "node:fs";
import { createEngine, corridorTowns, haversine } from "../../src/engine/engine-core.js";
const eng = createEngine(JSON.parse(readFileSync(new URL("../../outputs/dynamic/engine_bundle.json", import.meta.url), "utf8"))), M = eng.M, base = eng.defaults();
const checks = [], near = (a, b, t = 1e-6) => Math.abs(a - b) <= t;
const check = (name, ok, got) => checks.push({ name, ok: !!ok, got });
const run = (p) => eng.run({ ...base, ...p }).out, edits = (o) => ({ "supply.editsOn": true, "supply.edits": { removed: [], upgraded: o.planner.sites.filter((s) => s.intervention === "upgrade").map((s) => s.id), added: o.planner.sites.filter((s) => s.intervention === "new").map((s) => s.id) } });
const BM = { name: "NH275", from: "Bengaluru", to: "Mysuru", directions: "each" };

// ---- defaults: both features off leave no trace
const b = run({});
check("default: no corridor scope, no upgrades, no site target", b.scope === null && b.corridorPlan === null && b.planner.measures.upgrades === 0 && b.planner.sites.every((s) => s.intervention === "new"));
const n100 = run({ "plan.siteTarget": 100, "plan.budgetEntered": true }).planner; // with an entered budget the back-ups come first, as in the budget plan (P55)
check("site target: exactly the first 100 of the full ranking", n100.sites.length === 100 && n100.sites.every((s, i) => s.id === b.planner.sites[i].id));
{ const t = run({ "plan.siteTarget": 2000 }).planner; // P55 (Portion 7): a site target is not capped by the budget; it reports the money it needs
  check("site target above what adds coverage stops at the useful sites, beyond the reference budget", t.sites.length > b.planner.sites.length && t.sites.length <= 2000 && t.totalPublic > b.planner.totalPublic); }

// ---- D10
const towns = corridorTowns(M, "NH275").map((t) => t.name);
check("NH275 towns in road order", ["Hunsur", "Mysuru", "Mandya", "Ramanagara", "Bengaluru"].every((t, i, a) => towns.includes(t) && (!i || towns.indexOf(t) > towns.indexOf(a[i - 1]))), towns);
for (const [label, sel, N] of [["Bengaluru-Mysuru", BM, 10], ["whole NH48", { name: "NH48", from: null, to: null, directions: "each" }, 40], ["whole NH275, either side", { name: "NH275", from: null, to: null, directions: "either" }, 30]]) {
  const p = { "plan.corridor": sel, "plan.siteTarget": N }, o = run(p), c = o.corridorPlan, ci = M.b.corridors.indexOf(sel.name), S = M.S;
  check(`${label}: at most ${N} sites, all within 1 km of the section`, o.planner.sites.length <= N && o.planner.sites.every((s) => o.scope.sec.some((i) => haversine(s.lat, s.lon, S.lat[i], S.lon[i]) <= 1)), o.planner.sites.length);
  // gaps by brute force (no grid, own loop over every listed DC site on the highway)
  const dc = o.supply.dc.filter((s) => s.corridors.has(ci)), gaps = o.scope.dirs.map((d) => o.scope.sec.reduce((t, i) => t + (dc.some((s) => (sel.directions === "either" || [-1, d].includes(o.scope.serves(s))) && haversine(S.lat[i], S.lon[i], s.lat, s.lon) <= 10) ? 0 : S.len[i]), 0));
  check(`${label}: gap km per direction equals a brute-force recount`, gaps.every((g, d) => near(g, c.directions[d].gapKm)), gaps);
  const after = run({ ...p, ...edits(o) }).scope; // the same sites as listed supply
  check(`${label}: commissioning the plan leaves exactly the reported open gap`, near(after.gapKm.reduce((x, y) => x + y, 0), c.openKm), [after.gapKm, c.openKm]);
  const sum = (k) => c.units.reduce((t, u) => t + u[k], 0);
  check(`${label}: district rows add up without loss or double counting`, near(sum("km"), c.mappedKm * c.directions.length) && near(sum("gapKm"), c.directions.reduce((t, d) => t + d.gapKm, 0)) && near(sum("closedKm"), c.directions.reduce((t, d) => t + d.closedKm, 0)) && sum("sites") === o.planner.sites.length && near(sum("cost"), c.publicCost));
  if (sel.directions === "either") check(`${label}: either-side gaps equal the statewide highway stage`, o.scope.sec.every((i) => !!o.corridorGap.gap[i] === o.scope.gap.has(i)));
}
{ const f = run({ "plan.corridor": BM, "plan.siteTarget": 10 }), r = run({ "plan.corridor": { ...BM, from: BM.to, to: BM.from }, "plan.siteTarget": 10 });
  check("reversing the section mirrors the directions and keeps the sites", near(f.corridorPlan.directions[0].gapKm, r.corridorPlan.directions[1].gapKm) && near(f.corridorPlan.directions[1].gapKm, r.corridorPlan.directions[0].gapKm) && f.planner.sites.every((s) => r.planner.chosenIds.has(s.id)));
  const road = haversine(12.9767936, 77.590082, 12.3051828, 76.6553609);
  check("Bengaluru-Mysuru length is plausible (straight line to 1.3 x straight line)", f.corridorPlan.lengthKm > road * 0.9 && f.corridorPlan.lengthKm < road * 1.3, [f.corridorPlan.lengthKm, road]);
  const lock = M.cands.find((c) => !f.scope.onSection(c)).id, w = run({ "plan.corridor": BM, "plan.locks": { locked: [lock], excluded: [] } }).planner;
  check("a lock outside the section is refused with a warning", !w.chosenIds.has(lock) && w.warnings.some((x) => x.includes(lock))); }
{ const one = run({ "plan.corridor": { name: "NH275", from: "Bengaluru", to: null, directions: "each" } }).corridorPlan; check("one town at the default end runs to the opposite end", one.start === "Bengaluru" && one.end === "Puttur" && one.lengthKm > 250, [one.start, one.end, one.lengthKm]); }
for (const bad of [{ name: "NH0", from: null, to: null }, { name: "NH275", from: "Bidar", to: null }, { name: "NH275", from: "Mysuru", to: "Mysuru" }]) { let threw = false; try { run({ "plan.corridor": bad }); } catch { threw = true; } check(`invalid section rejected: ${JSON.stringify(bad)}`, threw); }

// ---- D7
for (const [label, p] of [["mixed", { "plan.interventions": "mixed" }], ["mixed, any listed site", { "plan.interventions": "mixed", "plan.upgradeFrom": "all" }], ["upgrade only", { "plan.interventions": "upgrade" }], ["new only", {}]]) {
  const o = run(p), m = o.planner.measures, a = run(edits(o)), ups = o.planner.sites.filter((s) => s.intervention === "upgrade");
  check(`${label}: highway gap falls by exactly the claimed km`, near(o.corridorGap.gapKm - a.corridorGap.gapKm, m.corridorKmClosed), [o.corridorGap.gapKm - a.corridorGap.gapKm, m.corridorKmClosed]);
  // the planner leaves out settlements that belong to no district unit (no registering-office weight), so count those inside units
  const beyond = (x) => x.access.under.reduce((t, v, i) => t + (v && M.P.unit[i] >= 0 ? 1 : 0), 0);
  check(`${label}: settlements beyond reach fall by exactly the claimed count`, beyond(o) - beyond(a) === m.settlementsReached, [beyond(o) - beyond(a), m.settlementsReached]);
  check(`${label}: within budget, all money accounted for`, o.planner.totalPublic <= base["plan.budget"] + 1e-6 && near(m.publicCost, o.planner.sites.reduce((t, s) => t + s.cost.public, 0)));
  check(`${label}: upgrades are listed public sites and never claim a town square`, ups.every((s) => { const t = M.sites.find((x) => x.id === s.id); return t && t.access !== "restricted" && s.covers.urbanCells === 0 && (p["plan.upgradeFrom"] === "all" || t.car); }), ups.length);
  if (label === "upgrade only") check("upgrade only: no new site", ups.length === o.planner.sites.length);
}
check("allowing upgrades never lowers the best objective by more than greedy noise (1%)", run({ "plan.interventions": "mixed" }).planner.objective >= 0.99 * b.planner.objective);
{ const C = M.cfg.costing, S = C.upstream_escom_sr_2025_26, full = S.deposit_multiplier * (S.transformer_inr_lakh["100"] + S.extension_km.value * S.line_11kv_overhead_inr_lakh_per_km), gun = C.evse_benchmark_inr_lakh_incl_gst["CCS-II 60 kW"];
  for (const k of [1, 0.4]) { const u = run({ "cost.upgradeGrid": k }).costs.per.U; check(`upgrade cost by hand at grid share ${k}`, near(u.total, full * k + gun, 1e-3) && near(u.public, 0.8 * full * k, 1e-3), u); } }
{ const o = run({ "plan.wCapacity": 1, "plan.wCorridor": 0, "plan.wUrban": 0, "plan.wSettlement": 0, "plan.budget": 1000 }), served = o.impact.units.reduce((t, u) => t + u.shortfallKwh - u.shortAfterKwh, 0);
  check("capacity weight: shortfall served equals the Impact stage's before-after", near(served, o.planner.measures.capacityServed, 1e-3), [served, o.planner.measures.capacityServed]);
  check("capacity weight: sites only in short units", o.planner.sites.filter((s) => s.role === "planner").every((s) => s.unit >= 0 && o.impact.units[s.unit].shortfallKwh > 0)); }

// ---- public-access eligibility
{ const bad = M.cands.filter((c) => c.accessStatus !== "eligible"), police = bad.find((c) => c.kind === "police"), park = bad.find((c) => c.accessStatus === "unconfirmed"), ok = { access: "gate open 24 h, site visit", permission: "order 12/2026" };
  const why = (o, c) => o.planner.ineligible[c.idx];
  check("access: no planned site is unconfirmed or excluded, in any plan type", [{}, { "plan.corridor": BM, "plan.siteTarget": 10 }, { "plan.interventions": "mixed" }, { "plan.mode": "equity" }].every((p) => run(p).planner.sites.every((s) => s.intervention === "upgrade" || M.cands[s.i].accessStatus === "eligible")));
  check("access: every left-out premise states a reason", bad.length > 1000 && bad.every((c) => /^public access (ruled out|not confirmed): .+/.test(why(b, c))), bad.length);
  const u = run({ "plan.unconfirmed": true }); check("access: the switch admits unconfirmed premises only", why(u, park) === null && /ruled out/.test(why(u, police)));
  check("access: an override needs both records", why(run({ "plan.accessOverrides": { [police.id]: ok } }), police) === null && [{ access: "x" }, { access: "x", permission: " " }, {}].every((o) => why(run({ "plan.accessOverrides": { [police.id]: o } }), police) !== null));
  const l = run({ "plan.locks": { locked: [police.id], excluded: [] } }).planner; check("access: a lock cannot bypass the rule", !l.chosenIds.has(police.id) && l.warnings.some((w) => w.includes(police.id)));
  check("access: the same lock works once access and permission are recorded", run({ "plan.locks": { locked: [police.id], excluded: [] }, "plan.accessOverrides": { [police.id]: ok } }).planner.chosenIds.has(police.id)); }

// ---- planning area and coverage goal
{ const keys = ["Mysuru", "Mandya"].map((n) => M.units.find((u) => u.name.startsWith(n)).key), ui = new Set(keys.map((k) => M.unitIndex.get(k))), o = run({ "plan.area": keys, "plan.budget": 1000 }), a = run({ "plan.area": keys, "plan.budget": 1000, ...edits(o) });
  check("area: every site is in the chosen district units", o.planner.sites.length > 0 && o.planner.sites.every((s) => ui.has(s.unit)), o.planner.sites.length);
  check("area: claimed coverage survives commissioning", near(o.corridorGap.gapKm - a.corridorGap.gapKm, o.planner.measures.corridorKmClosed));
  check("area: the whole state ticked one by one equals no area", run({ "plan.area": M.units.map((u) => u.key) }).planner.sites.filter((s) => !b.planner.chosenIds.has(s.id)).length <= 2);
  const within = (x, f) => { let t = 0, w = 0; for (let i = 0; i < M.P.n; i++) if (M.P.unit[i] >= 0 && f(M.P.unit[i])) { t++; if (!x.access.under[i]) w++; } return w / t; };
  for (const [label, p, f] of [["state", {}, () => true], ["two districts", { "plan.area": keys }, (u) => ui.has(u)]]) { const g = run({ ...p, "plan.goal": { metric: "settlements", share: 0.6 } }), c = run({ ...p, ...edits(g) }), all = g.planner.sites;
    check(`goal, ${label}: 60% of settlements is reached when the plan is commissioned`, g.planner.goal.met && within(c, f) >= 0.6 - 1e-9 && near(within(c, f), g.planner.goal.reached, 1e-9), [within(c, f), g.planner.goal]);
    const less = run({ ...p, "supply.edits": { removed: [], upgraded: [], added: all.slice(0, -1).map((s) => s.id) } }); check(`goal, ${label}: one site fewer misses it`, within(less, f) < 0.6, within(less, f)); }
  const far = run({ "plan.goal": { metric: "people", share: 1 } }).planner; check("goal: an unreachable goal says how far it gets", !far.goal.met && far.goal.reached < 1 && far.warnings.some((w) => /out of reach/.test(w)), far.goal); }

const failures = checks.filter((c) => !c.ok);
if (process.argv.includes("--json")) console.log(JSON.stringify({ passed: checks.length - failures.length, total: checks.length, failures }));
else { for (const c of checks) console.log(`${c.ok ? "PASS" : "FAIL"}  ${c.name}${c.ok ? "" : `  got ${JSON.stringify(c.got)}`}`); console.log(`${checks.length - failures.length}/${checks.length} checks passed`); }
process.exit(failures.length ? 1 : 0);
