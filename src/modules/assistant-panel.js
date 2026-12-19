// Conversation panel of the Scenario Workspace. It proposes settings, waits for the officer, and reports what the engine returned.
// The scenario itself lives in the workspace: this panel holds only the conversation and its audit record.
import { same, QUESTION_STAGES, questionsFor } from "../engine/simple-view.js";
import { serverProvider, browserGeminiProvider, propose, explain } from "../assistant/assistant-core.js";
// Requests are read only by Gemini. Where the local server has Gemini set up, the request goes through the server. Everywhere else,
// including dist/ opened as a file, the page calls Gemini directly with the key and model built into dist/voltplan-data.js by
// scripts/build_site.py from .env (window.EVINFRA_ASSISTANT_CONFIG). Nothing is asked of the officer. There is no built-in rule
// reader in the panel and no fallback to one. (ruleProvider stays in assistant-core for tests.)
const OLD_KEY_STORE = "evinfra.assistant.gemini"; // a key typed into an earlier version of this panel; no longer used, removed on load
const NOT_SET = "Gemini is not set up in this copy of the site: add GEMINI_API_KEY and EVINFRA_GEMINI_MODEL to .env and rebuild with python scripts/build_site.py.";

// what a question from the library does, shown on its button (simple-view.js OFFICER_QUESTIONS)
const KIND = (x) => (x.blocked ? ["Not available", "is-blocked"] : x.ask ? ["Fill in and send", "is-ask"] : x.explain ? ["Answer", "is-answer"] : ["Opens the view", "is-show"]);

export function createAssistant({ el, fmt, M, PARAMS, showVal, get, apply, compare, restore, persist, go = () => null }) {
  const defs = new Map(PARAMS.map((d) => [d.id, d])); const providers = []; let active = null, checked = false, busy = false, open = null; // open = a request still waiting for the officer's answer
  try { localStorage.removeItem(OLD_KEY_STORE); } catch { /* storage blocked */ }
  const log = el("div", { class: "as-log", role: "log", "aria-live": "polite" }), input = el("textarea", { rows: 2, maxlength: 1000, "aria-label": "Ask for a plan or a change", placeholder: "For example: increase the budget to ₹75 crore" });
  const send = el("button", { type: "button", class: "sw-btn sw-btn-primary", "data-action": "assistant-send", onclick: () => ask(input.value) }, "Send"), mode = el("select", { "aria-label": "Language model", onchange: (e) => { active = providers.find((p) => p.id === e.target.value) || providers[0] || null; note(); } }), about = el("p", { class: "sw-small" });
  const model = el("span", { class: "as-model", "data-assistant-model": "" }); // the model's name when it is the only one (no menu with a single choice)
  input.addEventListener("keydown", (e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); ask(input.value); } });
  const built = () => { const g = typeof window !== "undefined" && window.EVINFRA_ASSISTANT_CONFIG && window.EVINFRA_ASSISTANT_CONFIG.gemini; return g && typeof g.key === "string" && g.key && typeof g.model === "string" && g.model ? g : null; };
  const note = () => { about.textContent = active ? `Requests are sent to ${active.id} (${active.model}) to be read. It only proposes settings; the planning engine does every calculation.` : checked ? NOT_SET : "Connecting to the language model…";
    about.classList.toggle("po-warn", checked && !active); input.disabled = send.disabled = !active || busy; };
  const fill = () => { mode.replaceChildren(...providers.map((p) => el("option", { value: p.id, selected: p === active }, `${p.id} · ${p.model}`))); mode.hidden = providers.length < 2; model.hidden = providers.length !== 1; model.textContent = providers.length === 1 ? `${providers[0].id} · ${providers[0].model}` : ""; };
  // shared record: on the local server every exchange is also appended to one file that every officer using that server sees
  let audit = false; const shared = el("div", { class: "as-shared", "data-shared-record": "", hidden: true });
  const recordBtn = el("button", { type: "button", class: "sw-btn sw-btn-small", "data-action": "assistant-record", hidden: true, onclick: () => showShared() }, "Shared record");
  const root = el("section", { class: "sw-panel as-panel", id: "sw-panel-assistant", hidden: true, "aria-label": "Planning assistant" }, el("div", { class: "sw-panel-head" }, el("h4", { text: "Planning assistant" }), mode, model, recordBtn), about, shared, log, el("div", { class: "as-ask" }, input, send));
  fill(); note();
  // asked once, when the panel is first opened: the server's Gemini (over the web) first, otherwise the key built into this copy
  let ready = null;
  const connect = () => { if (ready) return ready;
    const server = location.protocol.startsWith("http") ? fetch("/api/assistant").then((r) => (r.ok && /json/.test(r.headers.get("content-type") || "") ? r.json() : null)).catch(() => null) : Promise.resolve(null);
    return (ready = server.then((j) => { for (const p of (j && j.providers) || []) if (p.configured && typeof p.model === "string") providers.push(serverProvider(p.id, p.model)); audit = !!(j && j.audit); recordBtn.hidden = !audit; })
      .finally(() => { const g = built(); if (g && !providers.some((p) => p.id === "gemini")) providers.unshift(browserGeminiProvider(g.key, g.model));
        checked = true; active = providers.find((p) => p.id === "gemini") || providers[0] || null; fill(); note(); })); }; // Gemini is the default

  const say = (who, ...kids) => { const m = el("div", { class: `as-msg as-${who}` }, ...kids); log.append(m); log.scrollTop = log.scrollHeight; return m; };
  const row = (id, from, to, words) => el("tr", {}, el("th", { scope: "row", text: defs.get(id).label }), el("td", { text: from }), el("td", { text: to }), el("td", {}, words ? el("q", { text: words }) : "—"));
  const val = (id, v) => { const d = defs.get(id); return d.type === "units" ? (v.length ? v.map((k) => M.units[M.unitIndex.get(k)].name).join(", ") : "All Karnataka") : v === null ? d.placeholder || "none" : id === "plan.budget" ? `₹${fmt(v / 100, 2).replace(/\.?0+$/, "")} crore` : showVal(d, v); };
  const answer = (topic) => explain(topic, { ...get(), M, fmt });
  const texts = (list) => list.map((t) => el("p", { text: t }));
  // the browser keeps the last 60 with the scenario; the server, when there is one, keeps every exchange (lines appended, merged by id)
  const share = (e) => { if (audit) fetch("/api/assistant/log", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(e) }).catch(() => {}); };
  function record(e) { const s = get(), entry = { id: `as-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 7)}`, at: new Date().toISOString(), ...e }; s.log.push(entry); if (s.log.length > 60) s.log.splice(0, s.log.length - 60); persist(); share(entry); }
  async function showShared() {
    if (!shared.hidden) { shared.hidden = true; return; }
    const j = await fetch("/api/assistant/log").then((r) => r.json()).catch(() => null), rows = ((j && j.entries) || []).slice(-30).reverse();
    shared.replaceChildren(el("p", { class: "sw-small", text: `Every request made through this server${j && j.entries ? ` (${j.entries.length} kept, latest 30 shown)` : ""}: who read it, what was proposed, whether it was confirmed, and the run it produced. File: outputs/assistant/audit_log.jsonl.` }),
      rows.length ? el("div", { class: "sw-table-wrap" }, el("table", { class: "sw-table" }, el("thead", {}, el("tr", {}, ["When", "Request", "Read by", "Proposed", "Confirmed", "Run"].map((h) => el("th", { scope: "col", text: h })))),
        el("tbody", {}, rows.map((r) => el("tr", {}, el("td", { text: (r.at || "").slice(0, 16).replace("T", " ") }), el("td", { text: r.request || "" }), el("td", { text: r.model ? `${r.provider} · ${r.model}` : r.provider || "" }),
          el("td", { text: r.error ? `error: ${r.error}` : Object.keys({ ...(r.changes || {}), ...(r.alternative || {}) }).map((k) => (defs.has(k) ? defs.get(k).label : k)).join("; ") || r.intent || "" }),
          el("td", { text: r.confirmed === true ? "yes" : r.confirmed === false ? "no" : "—" }), el("td", { text: r.run || "—" })))))) : el("p", { class: "sw-empty", text: "Nothing recorded on this server yet." }));
    shared.hidden = false;
  }

  async function ask(textIn) {
    const request = textIn.trim(); if (!request || busy) return; await connect();
    if (!active) { say("me", el("p", { text: request })); say("bot", el("p", { class: "po-warn", text: `${NOT_SET} Nothing was changed.` })); return; }
    busy = true; send.disabled = true; input.value = ""; say("me", el("p", { text: request }));
    const s = get(), wait = say("bot", el("p", { class: "sw-small", text: "Reading…" })); let p;
    const asked = open ? `${open.request}\nYou asked: ${open.question}\nAnswer: ${request}`.slice(-1000) : request; open = null; const ctx = { M, params: s.params, PARAMS };
    try { p = await propose(active, asked, ctx); } catch (err) { wait.replaceChildren(el("p", { class: "po-warn", text: `${err.message} Nothing was changed. Please try again.` })); record({ request, provider: active.id, model: active.model, error: err.message }); busy = false; note(); return; }
    busy = false; note(); const stamp = JSON.stringify(s.params), limits = p.limits.map((t) => el("p", { class: "sw-small po-warn", text: t }));
    const entry = { request, provider: p.provider, model: p.model, intent: p.intent, changes: p.changes, alternative: p.alternative, problems: p.problems, questions: p.questions, limits: p.limits };
    if (p.intent === "explain" && p.ready) { wait.replaceChildren(...texts(answer(p.topic)), ...limits); return record(entry); }
    if (p.questions.length) open = { request: asked, question: p.questions.join(" ") };
    if (!p.ready) { wait.replaceChildren(...texts([...p.problems, ...p.questions, ...(p.unchanged ? ["The plan already has these settings, so nothing would change."] : [])]), ...limits); return record(entry); }
    const already = p.already.filter((id) => p.quotes[id] && !["plan.siteTarget", "plan.goal", "plan.corridor"].includes(id) && !/^plan\.(mode|equity|w[A-Z])/.test(id)).map((id) => `${defs.get(id).label}, ${val(id, s.params[id])}`);
    const diff = p.intent === "compare" ? p.alternative : p.changes, buttons = el("div", { class: "sw-actions" }), head = p.intent === "compare" ? "I would keep your plan and compare it with one that has:" : "I would change:";
    wait.replaceChildren(el("p", { text: head }), el("div", { class: "sw-table-wrap" }, el("table", { class: "sw-table as-diff" }, el("thead", {}, el("tr", {}, ["Setting", "Now", "New", "From your words"].map((h) => el("th", { scope: "col", text: h })))), el("tbody", {}, Object.keys(diff).filter((id) => p.intent !== "compare" || !same({ ...s.params, ...p.changes }[id], diff[id])).map((id) => row(id, val(id, p.intent === "compare" ? { ...s.params, ...p.changes }[id] : s.params[id]), val(id, diff[id]), p.quotes[id]))))), el("p", { class: "sw-small", text: `${already.length ? `Already set: ${already.join("; ")}. ` : ""}Every other setting stays as it is.` }), ...limits, buttons);
    const finish = async (ok) => {
      if (ok && JSON.stringify(get().params) !== stamp) { buttons.replaceChildren(el("p", { class: "sw-small po-warn", text: "The plan has changed since this was proposed. Please ask again." })); return; }
      buttons.replaceChildren(el("span", { class: "sw-small", text: ok ? "Confirmed by you. Calculating…" : "Not applied." })); record({ ...entry, confirmed: ok }); if (!ok) return;
      const before = structuredClone(s.params), r = p.intent === "compare" ? await compare(p.changes, p.alternative, request) : await apply(p.changes, request);
      if (!r) { buttons.replaceChildren(el("p", { class: "po-warn", text: "The engine could not calculate this plan. The previous plan is still in place." })); return; }
      const g = get(), last = g.log.at(-1); Object.assign(last, { run: r.run, vintage: r.vintage, config: r.config, result: r.result, before }); persist(); share({ id: last.id, run: r.run, vintage: r.vintage, config: r.config, result: r.result });
      buttons.replaceChildren(el("span", { class: "sw-small", text: "Done. The map, Impact tiles and tables show this plan." }), el("button", { type: "button", class: "sw-btn sw-btn-small", "data-action": "assistant-undo", onclick: (e) => { restore(before); e.target.disabled = true; } }, "Go back to the plan before this"));
      say("bot", ...texts(p.intent === "compare" ? r.lines : answer("summary"))); };
    buttons.append(el("button", { type: "button", class: "sw-btn sw-btn-primary", "data-action": "assistant-apply", onclick: () => finish(true) }, p.intent === "compare" ? "Compare them" : "Apply and calculate"), el("button", { type: "button", class: "sw-btn", "data-action": "assistant-discard", onclick: () => finish(false) }, "Do not apply"));
    log.scrollTop = log.scrollHeight;
  }
  // the question library: opening a view, an answer from engine output or a "not available" needs no language model; only
  // "Fill in and send" goes to the model, and only after the officer has edited and sent it
  async function pick(x) {
    const s = get(), ctx = { out: s.out, params: s.params, M, fmt, act: s.act }, note = x.note ? x.note(ctx) : null;
    say("me", el("p", { text: x.q }));
    if (x.blocked) return say("bot", el("p", { class: "po-warn", text: `Not answerable with the data held: ${x.blocked}` }));
    if (x.explain) return say("bot", ...texts(answer(x.explain)));
    if (x.ask) { await connect(); if (!active) return say("bot", el("p", { class: "po-warn", text: NOT_SET }));
      input.value = x.askOf ? x.askOf(ctx) : x.ask; input.focus(); input.select();
      return say("bot", ...texts([note, "The request is in the box below. Change the amount, places or number to yours, then Send. I show the settings first and change nothing until you confirm."].filter(Boolean))); }
    const where = go(x.show);
    say("bot", ...texts([note, where ? `Opened ${where}.` : "That view is not available in this copy of the site."].filter(Boolean)));
  }
  const menu = () => el("div", { class: "as-qs", "data-question-menu": "" }, el("p", { class: "sw-small", text: "Questions officers ask, by stage of planning. The most asked come first in each stage." }),
    QUESTION_STAGES.map(([k, title]) => { const list = questionsFor(k);
      return el("details", { class: "as-qs-stage", "data-question-stage": k }, el("summary", {}, el("b", { text: title }), el("small", { text: ` ${list.filter((x) => !x.blocked).length} questions` })),
        el("ul", {}, list.map((x) => { const [kind, cls] = KIND(x); return el("li", {}, el("button", { type: "button", class: `as-q ${cls}`, "data-question": x.id, onclick: () => pick(x) }, el("span", { text: x.q }), el("small", { text: kind }))); }))); }));
  const menuBtn = el("button", { type: "button", class: "sw-btn sw-btn-small", "data-action": "assistant-questions", onclick: () => say("bot", menu()) }, "Question list");
  root.querySelector(".sw-panel-head").append(menuBtn);
  const hello = say("bot", el("p", { text: "Pick a question below, or describe the plan you want or a change to this one. I show the settings first and change nothing until you confirm." }), menu());
  return { root, ask, pick, hello, connect };
}
