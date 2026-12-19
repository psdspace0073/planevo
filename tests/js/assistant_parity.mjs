// A sentence and the same plan set by hand must give the same settings and byte-identical engine results.  node tests/js/assistant_parity.mjs [--json]
import { readFileSync } from "node:fs";
import { createEngine } from "../../src/engine/engine-core.js";
import { PRIORITIES, limitPatch, same, escomAreas } from "../../src/engine/simple-view.js";
import { ruleProvider, serverProvider, propose, cleanProposal, explain } from "../../src/assistant/assistant-core.js";
const bundle = JSON.parse(readFileSync(new URL("../../outputs/dynamic/engine_bundle.json", import.meta.url), "utf8")), A = createEngine(bundle), B = createEngine(bundle), M = A.M, base = A.defaults(), checks = [], check = (name, ok, got) => checks.push({ name, ok: !!ok, got });
const key = (...n) => n.map((x) => M.units.find((u) => u.name.startsWith(x)).key), ctx = (params) => ({ M, params, PARAMS: A.PARAMS });
// every output an officer can see: sites in order, costs, districts, coverage, capacity, demand, requirement, dates
const view = (o) => JSON.stringify({ sites: o.planner.sites, perUnit: o.planner.perUnit, m: o.planner.measures, goal: o.planner.goal, w: o.planner.warnings, cov: o.impact.coverage, units: o.impact.units, planned: o.impact.planned, state: o.statewide, dates: o.shortage.rows, corridor: o.corridorPlan });
const BM = { name: "NH275", from: "Bengaluru", to: "Mysuru", directions: "each" };
const CASES = [
  ["Plan ₹50 crore of charging infrastructure across Mysuru and Mandya.", { "plan.budget": 5000, "plan.area": key("Mysuru", "Mandya") }],
  ["Plan Rs 30 crore in Belgaum, prioritising highway connectivity", { "plan.budget": 3000, "plan.area": key("Belagavi"), ...PRIORITIES.highway.set }],
  ["I want to cover 60% of settlements.", limitPatch("goal", { metric: "settlements", share: 0.6 })],
  ["Find suitable locations for 100 new charging sites along Bengaluru–Mysuru.", { "plan.siteTarget": 100, "plan.corridor": BM }],
  ["Find 12 sites along NH48", { "plan.siteTarget": 12, "plan.corridor": { name: "NH48", from: null, to: null, directions: "each" } }],
  ["Propose 250 charging stations across all Karnataka with at least one per district, by 2030, using public land only", { "plan.siteTarget": 250, "plan.floor": 1, "demand.horizon": "2030-12", "land.screen": "public" }],
  ["Use a fair distribution approach with ₹80 crore and allow upgrades", { "plan.budget": 8000, ...PRIORITIES.fair.set, "plan.interventions": "mixed" }],
  ["Focus on districts running short, high growth forecast", { ...PRIORITIES.capacity.set, "demand.quantile": "p90" }],
  ["Plan 40 sites in Kolar with chargers every 25 km on highways", { "plan.siteTarget": 40, "plan.area": key("Kolar"), "norm.spacing": 25 }],
  ["Plan ₹20 crore in the BESCOM area", { "plan.budget": 2000, "plan.area": escomAreas(M).BESCOM.units }],
  ["Find 15 sites in Mysuru city", { "plan.siteTarget": 15, "plan.town": "MYSURU" }],
  ["Plan ₹5 crore inside Hubli Dharwad city, fair spread", { "plan.budget": 500, "plan.town": "HUBLI DHARWAD", ...PRIORITIES.fair.set }],
];
{ const p = await propose(ruleProvider, "Plan ₹10 crore in the CESC area", ctx(base)); check("CESC is declined with a reason, not guessed", !("plan.area" in p.changes) && p.limits.some((x) => /CESC/.test(x)), p); }
{ const p = await propose(ruleProvider, "Plan ₹10 crore in Mysuru", ctx(base)); check("a bare district name stays a district, not the town", same(p.changes["plan.area"], key("Mysuru")) && !p.changes["plan.town"], p.changes); }
for (const [say, manual] of CASES) {
  const p = await propose(ruleProvider, say, ctx(base)), byHand = { ...base, ...manual }, byWords = { ...base, ...p.changes };
  check(`"${say}": same settings`, p.ready && same(byHand, byWords), { changes: p.changes, q: p.questions, pr: p.problems });
  check(`"${say}": identical results`, view(A.run(byHand).out) === view(B.run(byWords).out));
}
// ---- a conversation keeps everything not mentioned, including an Analyst-only setting
let plan = { ...base, "cap.hours": 12 }, hand = { ...plan };
for (const [say, manual] of [["Plan ₹50 crore across Mysuru and Mandya, prioritising highway connectivity.", { "plan.budget": 5000, "plan.area": key("Mysuru", "Mandya"), ...PRIORITIES.highway.set }], ["Increase the budget to ₹75 crore without changing anything else.", { "plan.budget": 7500 }], ["Now exclude private land.", { "land.screen": "public" }], ["Cut the budget by 20%", { "plan.budget": 6000 }]]) {
  const p = await propose(ruleProvider, say, ctx(plan)); hand = { ...hand, ...manual }; plan = { ...plan, ...p.changes };
  check(`conversation: "${say}" changes only what was said`, same(plan, hand) && plan["cap.hours"] === 12, p.changes); }
check("conversation: final plans are identical", view(A.run(plan).out) === view(B.run(hand).out));
const c = await propose(ruleProvider, "Compare this with a fair-distribution approach.", ctx(plan)); check("compare: the current plan is not touched; the alternative is fair spread", c.intent === "compare" && c.ready && !Object.keys(c.changes).length && same(c.alternative, PRIORITIES.fair.set));
const w = await propose(ruleProvider, "What happens if I exclude private land?", ctx(base)); check("what if: proposed as a comparison, not applied", w.intent === "compare" && same(w.alternative, { "land.screen": "public" }) && !Object.keys(w.changes).length);
// ---- asks or declines instead of guessing
for (const [say, f] of [["Plan ₹20 crore in Bengaluru", (p) => !p.ready && /Urban or Bengaluru Rural/.test(p.questions[0])], ["Plan ₹900 crore", (p) => !p.ready && /between 0 and 15000/.test(p.problems[0])], ["Cover 80% of settlements in Hunsur taluk", (p) => /Taluk/.test(p.limits[0])], ["Plan 10 sites along NH999", (p) => !p.ready && /NH999 is not/.test(p.questions[0])],
  ["Plan 50 sites by 2035", (p) => /2035 is not a planning year/.test(p.limits.join()) && !("demand.horizon" in p.changes)], ["Make it nicer", (p) => !p.ready && p.questions.length === 1], ["Plan 5 sites in Vijayanagara", (p) => /planned together/.test(p.limits.join())]]) { const p = await propose(ruleProvider, say, ctx(base)); check(`"${say}": asks or states the limit`, f(p), p); }
// ---- a language model is untrusted: wrong, extra or invented fields never reach the engine
const fake = (proposal) => serverProvider("fake", "m", async () => ({ ok: true, json: async () => ({ proposal }) }));
check("model: an equivalent reply gives the same plan as the built-in reader", same((await propose(fake({ intent: "plan", changes: { "plan.budget": 5000, "plan.area": key("Mysuru", "Mandya") } }), "x", ctx(base))).changes, (await propose(ruleProvider, CASES[0][0], ctx(base))).changes));
for (const [why, x] of [["an unknown setting", { "plan.magic": 1 }], ["text for a number", { "plan.budget": "5000" }], ["a value out of range", { "plan.budget": 1e9 }], ["an invented highway", { "plan.corridor": { name: "NH1234", from: null, to: null, directions: "each" } }], ["map edits", { "supply.edits": { removed: [], upgraded: [], added: [] } }], ["an access override", { "plan.accessOverrides": { a: { access: "x", permission: "y" } } }]]) { const p = await propose(fake({ intent: "plan", changes: x }), "x", ctx(base)); check(`model: ${why} is refused`, !p.ready && p.problems.length === 1, p); }
check("model: invented results are dropped", !("sites" in cleanProposal({ intent: "plan", changes: {}, sites: [1], cost: 5 })) && same(cleanProposal("DROP TABLE"), cleanProposal(null)));
let failed = false; try { await propose(serverProvider("x", "m", async () => ({ ok: false, status: 503 })), "x", ctx(base)); } catch { failed = true; } check("model: a failed service raises an error, never a made-up plan", failed);
const o = A.run(base).out, txt = explain("summary", { out: o, params: base, M, fmt: (v, d = 0) => v.toLocaleString("en-IN", { maximumFractionDigits: d, minimumFractionDigits: d }) })[0]; check("explain: numbers are the engine's", txt.startsWith(`${o.planner.measures.sites} sites in Karnataka`) && txt.includes(Math.round(o.planner.measures.peopleReached).toLocaleString("en-IN")), txt);
const bad = checks.filter((x) => !x.ok); if (process.argv.includes("--json")) console.log(JSON.stringify({ passed: checks.length - bad.length, total: checks.length, failures: bad })); else { for (const x of checks) console.log(`${x.ok ? "PASS" : "FAIL"}  ${x.name}${x.ok ? "" : `  got ${JSON.stringify(x.got ?? null).slice(0, 500)}`}`); console.log(`${checks.length - bad.length}/${checks.length} checks passed`); } process.exit(bad.length ? 1 : 0);
