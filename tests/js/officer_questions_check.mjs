// Officer-question library (src/engine/simple-view.js OFFICER_QUESTIONS) and the "Act first" ranking (src/modules/glance.js).
//   node tests/js/officer_questions_check.mjs
// Each question has exactly one action; its one-line answer comes from engine output and is well formed under several settings;
// the ranking puts units due now first, in date order, and its "due" rule matches the planning dates.
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { createEngine } from "../../src/engine/engine-core.js";
import { OFFICER_QUESTIONS, QUESTION_STAGES, questionsFor } from "../../src/engine/simple-view.js";
import { actFirstRows } from "../../src/modules/glance.js";

const ROOT = join(dirname(fileURLToPath(import.meta.url)), "..", "..");
const eng = createEngine(JSON.parse(readFileSync(join(ROOT, "outputs/dynamic/engine_bundle.json"), "utf8")));
const D = eng.defaults(), M = eng.M, fmt = (v, d = 0) => Number(v).toLocaleString("en-IN", { maximumFractionDigits: d, minimumFractionDigits: d });
const checks = [], check = (name, ok, detail) => { checks.push(!!ok); console.log(`${ok ? "PASS" : "FAIL"}  ${name}${ok ? "" : `  ${String(JSON.stringify(detail)).slice(0, 400)}`}`); };
const ACTIONS = ["show", "explain", "ask", "blocked"], TOPICS = ["why", "gaps", "confidence", "summary"];

check("ids are unique", new Set(OFFICER_QUESTIONS.map((q) => q.id)).size === OFFICER_QUESTIONS.length);
check("every question belongs to one of the four stages", OFFICER_QUESTIONS.every((q) => QUESTION_STAGES.some(([k]) => k === q.stage)) && QUESTION_STAGES.length === 4);
check("every question has exactly one action", OFFICER_QUESTIONS.every((q) => ACTIONS.filter((a) => q[a]).length === 1), OFFICER_QUESTIONS.filter((q) => ACTIONS.filter((a) => q[a]).length !== 1).map((q) => q.id));
check("explain topics are ones the engine answers", OFFICER_QUESTIONS.filter((q) => q.explain).every((q) => TOPICS.includes(q.explain)));
check("every stage lists answerable questions before 'not available', most asked first", QUESTION_STAGES.every(([k]) => { const l = questionsFor(k); return l.every((q, i) => !i || !!l[i - 1].blocked < !!q.blocked || (!!l[i - 1].blocked === !!q.blocked && l[i - 1].p <= q.p)); }));
check("Q-B: B1-B7 are all offered (B5 as not available)", ["B1", "B2", "B3", "B4", "B5", "B6", "B7"].every((id) => OFFICER_QUESTIONS.some((q) => q.id === id)) && OFFICER_QUESTIONS.find((q) => q.id === "B5").blocked);

const TODAY = new Date().toISOString().slice(0, 7);
for (const [label, p] of [["defaults", {}], ["budget ₹75 crore entered", { "plan.budget": 7500, "plan.budgetEntered": true }], ["mixed interventions, 120 kW", { "plan.interventions": "mixed", "tech.carKw": 120 }], ["area: Mysuru", { "plan.area": [M.units.find((u) => /Mysuru/.test(u.name)).key] }], ["lead time 6 months", { "delivery.lead": 6 }]]) {
  const params = { ...D, ...p }, out = eng.run(params).out, act = actFirstRows({ out, params, M, today: TODAY }), ctx = { out, params, M, fmt, act };
  const notes = OFFICER_QUESTIONS.filter((q) => q.note).map((q) => [q.id, q.note(ctx)]);
  check(`${label}: every one-line answer is text from the engine, with no NaN or undefined`, notes.every(([, t]) => typeof t === "string" && t.length > 20 && !/NaN|undefined|Infinity|\[object/.test(t)), notes.filter(([, t]) => typeof t !== "string" || /NaN|undefined|Infinity/.test(t)));
  const asks = OFFICER_QUESTIONS.filter((q) => q.askOf).map((q) => q.askOf(ctx));
  check(`${label}: requests built from engine output are complete`, asks.every((t) => /\d/.test(t) && !/undefined|NaN/.test(t)), asks);
  const v = (d) => (d === "now" ? -1 : d ? +d.replace("-", "") : 1e9);
  check(`${label}: Act first is in planning-date order`, act.every((r, i) => !i || v(act[i - 1].decision) <= v(r.decision)), act.slice(0, 5).map((r) => r.decision));
  check(`${label}: 'due' = planning date now or on or before this month`, act.every((r) => !!r.due === (r.decision === "now" || (!!r.decision && r.decision <= TODAY))));
  if (p["plan.area"]) check(`${label}: Act first keeps to the planning area`, act.length === 1 && act[0].key === p["plan.area"][0], act.map((r) => r.name));
}
const failed = checks.filter((x) => !x).length;
console.log(`${checks.length - failed}/${checks.length} passed`);
process.exit(failed ? 1 : 0);
