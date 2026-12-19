// Browser QA, Portion 4 completion: ESCOM-area and town planning, Compare mode, the shared assistant record.
//   node scripts/qa_portion4_completion.mjs  -> outputs/overhaul/portion4/ (qa_portion4_completion.json + screenshots)
import { mkdirSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { launch, startServer } from "./cdp.mjs";
const ROOT = new URL("..", import.meta.url).pathname.replace(/^\/([A-Za-z]:)/, "$1"); process.chdir(ROOT);
const OUT = join(ROOT, "outputs", "overhaul", "portion4"); mkdirSync(OUT, { recursive: true });
const report = { started: new Date().toISOString(), checks: [] }, check = (name, ok, detail) => { report.checks.push({ name, ok: !!ok, detail }); console.log(`${ok ? "PASS" : "FAIL"} ${name}${!ok && detail !== undefined ? ` · ${JSON.stringify(detail).slice(0, 320)}` : ""}`); };
const srv = await startServer(8798), b = await launch({ port: 9372, width: 1440, height: 1000 }), W = "document.querySelector('#scenario-workspace')", q = (s) => `${W}.querySelector(${JSON.stringify(s)})`;
const sw = (e) => b.evaluate(`(() => { const S = ${W}.__sw, o = S.state.out; return (${e}); })()`), text = (s) => b.evaluate(`(${q(s)} || {}).textContent || ""`), count = async () => +(await b.evaluate(`${W}.dataset.recalcCount || 0`));
const act = async (e) => { const n = await count(); await b.evaluate(e); await b.waitFor(`+(${W}.dataset.recalcCount || 0) > ${n}`, 30000); await b.sleep(450); }, click = (s) => b.evaluate(`${q(s)}.click()`);
const plan = () => sw("JSON.stringify(S.state.params)");
const shot = async (name, sel) => { await b.evaluate(`${q(sel)}.scrollIntoView({ block: 'start' })`); await b.sleep(700); writeFileSync(join(OUT, `${name}.png`), Buffer.from((await b.send("Page.captureScreenshot", { format: "png" })).data, "base64")); };
const change = (sel, v) => `(() => { const i = ${sel}; i.value = ${JSON.stringify(String(v))}; i.dispatchEvent(new Event('change', { bubbles: true })); })()`;
try {
  // a server with the shared record on, simulated in the page (the test server runs with --no-assistant, which turns the record off)
  await b.send("Page.addScriptToEvaluateOnNewDocument", { source: `(() => { const real = window.fetch, J = (x) => new Response(JSON.stringify(x), { headers: { "Content-Type": "application/json" } }); window.__log = [];
    window.fetch = async (u, o) => { if (String(u) === "/api/assistant") return J({ providers: [], audit: true }); if (String(u) !== "/api/assistant/log") return real(u, o);
      if (o && o.method === "POST") { window.__log.push(JSON.parse(o.body)); return J({ ok: true }); } const m = new Map(); for (const e of window.__log) m.set(e.id, { ...(m.get(e.id) || {}), ...e }); return J({ entries: [...m.values()], on: true }); }; })()` });
  await b.goto("http://127.0.0.1:8798/index.html"); await b.waitFor(`${W}.dataset.ready === 'true'`, 90000); await b.sleep(600);
  await b.evaluate("document.querySelector('#scenario-workspace').__sw.setMode('simple')"); await b.sleep(300);
  // ---- ESCOM area
  await act(`${W}.querySelector('.sv input[value="escom"]').click()`);
  const bescom = await sw("JSON.stringify([...S.state.params['plan.area']].sort())"), note = await text("[data-escom-note]");
  check("ESCOM area: BESCOM ticks its district units", JSON.parse(bescom).length >= 5 && /BESCOM sections \(S68\)/.test(note), note);
  check("ESCOM area: the CESC option is shown as not held and cannot be picked", await b.evaluate(`[...${q('[data-simple="escom"]')}.options].some((o) => /CESC/.test(o.text) && o.disabled)`));
  await act(change(q('[data-simple="escom"]'), "MESCOM"));
  check("ESCOM area: MESCOM plan, every tagged site in MESCOM sections", await sw("o.planner.sites.length > 0 && o.planner.sites.every((s) => { const c = S.M.cands[S.M.candIndex.get(s.id)]; return !c || !c.escom || c.escom === 'MESCOM'; })"));
  await shot("10_simple_escom", ".sw-left");
  // ---- town
  await act(`${W}.querySelector('.sv input[value="town"]').click()`);
  check("town: one town chosen, district units cleared", (await sw("S.state.params['plan.town']")) === "MYSURU" && (await sw("S.state.params['plan.area'].length")) === 0);
  check("town: every planned site lies inside Mysuru (ULB tag from the bundle)", await sw("o.planner.sites.length > 0 && o.planner.sites.every((s) => S.M.cands[S.M.candIndex.get(s.id)].ulb === 'MYSURU')"));
  check("town: the note says demand stays at the district unit", /registrations are held by town|Demand stays at the district unit/.test(await text("[data-town-note]")), await text("[data-town-note]"));
  await act(change(q('[data-simple="town"]'), "MANGALURU")); check("town: switching town replans", await sw("S.state.params['plan.town'] === 'MANGALURU' && o.planner.sites.every((s) => S.M.cands[S.M.candIndex.get(s.id)].ulb === 'MANGALURU')"));
  await shot("11_simple_town", ".sw-left");
  await b.evaluate("document.querySelector('#scenario-workspace').__sw.setMode('analyst')"); await b.sleep(200); await click('[data-phase="5"]'); await b.sleep(200);
  check("Analyst view shows the same town", (await b.evaluate(`${q('[data-param="plan.town"] select')}.value`)) === "MANGALURU");
  await act(`${W}.__sw.setParam('plan.town', null)`); check("clearing the town returns to the statewide plan", (await sw("o.planner.town")) === null);

  // ---- an entered value for a select that takes one
  await click('[data-phase="3"]'); await b.sleep(200);
  await b.evaluate(change(q('[data-param="norm.spacing"] select'), "custom")); await b.sleep(200);
  check("'Other value' reveals a number field and changes nothing yet", (await b.evaluate(`!${q('[data-custom="norm.spacing"]')}.hidden`)) && (await sw("S.state.params['norm.spacing']")) === 20);
  const c0 = await count(); await b.evaluate(change(q('[data-custom="norm.spacing"]'), 32.5)); await b.sleep(400);
  check("an off-step value is refused with the rule", (await count()) === c0 && /steps of 1/.test(await text('[data-param="norm.spacing"] .po-warn')));
  await act(change(q('[data-custom="norm.spacing"]'), 30));
  check("an entered spacing reaches the engine and is labelled as entered", (await sw("S.state.params['norm.spacing']")) === 30 && /30 km \(entered\)/.test(await text('[data-param="norm.spacing"] select')));
  await act(`${W}.__sw.setParam('norm.spacing', 20)`);
  // ---- Compare mode
  const p0 = await plan(), n0 = await count();
  await click('[data-action="compare-mode"]'); await b.sleep(1500);
  check("Compare mode opens with two views beside the page", (await b.evaluate(`${q("[data-compare-mode]")}.hidden === false && ${W}.querySelectorAll('.cm-col').length`)) === 2);
  const col2 = `${W}.querySelectorAll('.cm-col')[1]`;
  await b.evaluate(change(`${col2}.querySelector('[data-simple="budget"]')`, 25)); await b.sleep(1200);
  check("editing a view leaves the workspace plan alone and runs nothing there", (await plan()) === p0 && (await count()) === n0);
  const v2 = JSON.parse(await b.evaluate(`JSON.stringify(${W}.__sw.compareMode.views[1].params['plan.budget'])`));
  check("the view's own engine took the new budget (₹25 crore = 2,500 lakh)", v2 === 2500);
  const sum = await text("[data-cm-summary]");
  check("summary shows both views and the change in public money", /Public money/.test(sum) && /−/.test(sum), sum.slice(0, 300));
  check("site overlap and district gains and losses are listed", /sites are in both/.test(await text("[data-cm-overlap]")) && (await b.evaluate(`${q("[data-cm-districts]")}.tBodies[0].rows.length`)) > 0);
  const same = await sw(`JSON.stringify(S.engine.run({ ...S.state.params, 'plan.budget': 2500 }).out.planner.sites.map((s) => s.id)) === JSON.stringify(S.compareMode.views[1].out.planner.sites.map((s) => s.id))`); await sw("S.engine.run(S.state.params) && 1");
  check("a view's plan equals the same settings run on the workspace engine, site for site", same);
  await b.evaluate(change(`${col2}.querySelector('.cm-col-head input')`, "Smaller budget")); await b.sleep(300);
  await click('[data-action="cm-add"]'); await b.sleep(1500); check("a third view can be added, then no more", (await b.evaluate(`${W}.querySelectorAll('.cm-col').length`)) === 3 && (await b.evaluate(`${q('[data-action="cm-add"]')}.disabled`)));
  await b.evaluate(`${W}.querySelectorAll('.cm-col')[0].focus()`); await b.evaluate(`${q("[data-compare-mode]")}.dispatchEvent(new KeyboardEvent('keydown', { key: ']', bubbles: true }))`);
  check("] moves to the next view", await b.evaluate(`document.activeElement === ${W}.querySelectorAll('.cm-col')[1]`));
  await shot("12_compare_mode", "[data-compare-mode]");
  await b.evaluate(`${W}.querySelectorAll('[data-action="cm-remove"]')[2].click()`); await b.sleep(300);
  const nPlans = await sw("S.state.scenarios.length"); await click('[data-action="cm-save"]'); await b.sleep(200);
  check("views are saved to Saved plans", (await sw("S.state.scenarios.length")) === nPlans + 2 && (await sw("S.state.scenarios.at(-1).name")) === "Compare: Smaller budget");
  await act(`${W}.querySelectorAll('[data-action="cm-adopt"]')[1].click()`);
  check("adopting a view copies its settings to the workspace, closes, and is logged", (await sw("S.state.params['plan.budget']")) === 2500 && (await b.evaluate(`${q("[data-compare-mode]")}.hidden`)) && /Adopted from Compare mode: Smaller budget/.test(await sw("JSON.stringify(S.state.history.at(-1))")));
  await b.goto("http://127.0.0.1:8798/index.html"); await b.waitFor(`${W}.dataset.ready === 'true'`, 90000); await b.sleep(500);
  await click('[data-action="compare-mode"]'); await b.sleep(1500); check("views survive a reload", (await b.evaluate(`[...${W}.querySelectorAll('.cm-col-head input')].map((i) => i.value).join()`)).includes("Smaller budget"));
  await b.evaluate(`${q("[data-compare-mode]")}.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true }))`); check("Esc closes Compare mode", await b.evaluate(`${q("[data-compare-mode]")}.hidden`));
  await b.send("Emulation.setDeviceMetricsOverride", { width: 390, height: 844, deviceScaleFactor: 1, mobile: true }); await click('[data-action="compare-mode"]'); await b.sleep(800);
  check("on a phone the views stack in one column", await b.evaluate(`(() => { const c = ${W}.querySelectorAll('.cm-col'); return c.length > 1 && c[1].getBoundingClientRect().top > c[0].getBoundingClientRect().bottom - 1; })()`));
  await shot("13_compare_mode_390", "[data-compare-mode]"); await click('[data-action="cm-close"]');
  await b.send("Emulation.setDeviceMetricsOverride", { width: 1440, height: 1000, deviceScaleFactor: 1, mobile: false });

  // ---- shared assistant record (server simulated in the page)
  await click('[data-action="panel-assistant"]'); await b.sleep(400); await b.waitFor(`!${q('[data-action="assistant-record"]')}.hidden`, 8000);
  await b.evaluate(`${W}.__sw.assistant.ask("Plan ₹20 crore in the BESCOM area")`); await b.sleep(800); await b.waitFor(`!!${q('[data-action="assistant-apply"]')}`, 8000);
  await act(`[...${W}.querySelectorAll('[data-action="assistant-apply"]')].at(-1).click()`); await b.sleep(600);
  const log = JSON.parse(await b.evaluate("JSON.stringify(__log)"));
  check("each exchange is sent to the shared record, then its run", log.length >= 2 && log[0].request === "Plan ₹20 crore in the BESCOM area" && log.some((e) => e.id === log[0].id && e.run), log.map((e) => Object.keys(e)));
  await click('[data-action="assistant-record"]'); await b.sleep(500);
  check("the shared record lists the request, the confirmation and the run", /Plan ₹20 crore in the BESCOM area/.test(await text("[data-shared-record]")) && /yes/.test(await text("[data-shared-record]")));
  await shot("14_shared_record", ".as-panel");
  const errs = b.errors.filter((e) => !/favicon\.ico|basemap_config\.js|stadiamaps|status of 503/.test(e)); check("no console errors", errs.length === 0, errs.slice(0, 4));
} catch (e) { check("script completed", false, String(e.stack || e).slice(0, 700)); console.log(b.errors.slice(0, 4)); } finally { await b.close(); srv.kill(); }
report.passed = report.checks.filter((c) => c.ok).length; report.total = report.checks.length; writeFileSync(join(OUT, "qa_portion4_completion.json"), JSON.stringify(report, null, 2)); console.log(`${report.passed}/${report.total}`); process.exit(report.passed === report.total ? 0 : 1);
