// Evidence & Data: why published charger counts differ, and which one to quote. Figures come from outputs/web/charger_counts.json.
import { dbFetch } from "../data-store.js";
const URL_COUNTS = "/outputs/web/charger_counts.json", n = (v) => v.toLocaleString("en-IN");
function el(tag, cls, text) { const e = document.createElement(tag); if (cls) e.className = cls; if (text !== undefined) e.textContent = text; return e; }
export const quoteText = (q) => `${n(q.stations)} public charging stations were registered in Karnataka on ${q.as_on} (${q.source}). Registered does not mean working. For oil-company stations, ${n(q.working)} of ${n(q.of)} were reported working on ${q.working_as_on}.`;
export async function initChargerCounts(host) {
  if (!host) return; let d; try { const r = await dbFetch(URL_COUNTS); d = r.ok ? await r.json() : null; } catch { d = null; }
  if (!d) { host.append(el("p", "sw-small", "The charger count table is not available in this copy.")); return; }
  const text = quoteText(d.quote), copy = el("button", "sw-btn sw-btn-small", "Copy this statement"); copy.type = "button"; copy.addEventListener("click", () => navigator.clipboard.writeText(text).then(() => { copy.textContent = "Copied"; }, () => { copy.textContent = "Copy failed: select the text instead"; }));
  const wrap = el("div", "sw-table-wrap"), t = el("table", "sw-table"), hr = el("tr"); for (const h of ["Figure", "Counts", "What it is", "Who says so", "As on", "Use it for", "Careful"]) { const th = el("th", null, h); th.scope = "col"; hr.append(th); }
  const head = el("thead"), body = el("tbody"); head.append(hr); for (const r of d.rows) { const tr = el("tr"); for (const v of [n(r.figure), r.counts, r.what, r.who, r.as_on, r.use, r.not]) tr.append(el("td", null, v)); tr.title = r.source; body.append(tr); } t.append(head, body); wrap.append(t);
  host.append(el("p", null, "Published figures differ because they count different things on different dates. None of them is wrong, and they must not be added together."), el("blockquote", "cc-quote", text), copy, wrap);
}
