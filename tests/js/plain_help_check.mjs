// Every parameter tooltip is a plain explanation: one PLAIN_HELP entry per parameter, at most 30 words, no source codes or
// engine internals. The technical text stays on each parameter as `detail`.   node tests/js/plain_help_check.mjs
import { readFileSync } from "node:fs";
import { PLAIN_HELP } from "../../src/engine/engine-core.js";

const src = readFileSync(new URL("../../src/engine/engine-core.js", import.meta.url), "utf8");
const body = src.slice(src.indexOf("export function buildParams(M) {"), src.indexOf("export function defaultParams"));
const ids = [...body.matchAll(/\{ id: "([\w.]+)"/g)].map((m) => m[1]);
const JARGON = /\bS\d{2}\b|\bconfig\b|energy\.|planner\.|\bPortion\b|\bErlang\b|\bWAPE\b|\bP10\b|\bP90\b|\bholdout\b|\bTest F\b|\bengine default\b|\bnode\b/i;
let failed = 0; const fail = (msg) => { failed++; console.log(`FAIL ${msg}`); };
if (ids.length < 80) fail(`expected the full parameter list, found ${ids.length} ids`);
for (const id of ids) {
  const t = PLAIN_HELP[id];
  if (!t) { fail(`${id}: no plain tooltip`); continue; }
  const words = t.trim().split(/\s+/).length;
  if (words > 30) fail(`${id}: ${words} words (max 30)`);
  if (JARGON.test(t)) fail(`${id}: technical wording "${t.match(JARGON)[0]}"`);
}
for (const id of Object.keys(PLAIN_HELP)) if (!ids.includes(id)) fail(`${id}: tooltip for a parameter that does not exist`);
if (!/withPlainHelp\(\[/.test(body)) fail("buildParams does not apply the plain tooltips");
console.log(failed ? `${failed} failure(s)` : `PASS ${ids.length} parameters: every tooltip plain and at most 30 words (longest ${Math.max(...ids.map((i) => PLAIN_HELP[i].split(/\s+/).length))})`);
process.exit(failed ? 1 : 0);
