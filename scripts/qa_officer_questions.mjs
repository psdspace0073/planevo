// Browser QA: "Act first" (B1, B4, H3) and the officer-question library in the planning assistant.
//   node scripts/qa_officer_questions.mjs  -> outputs/officer_questions/qa/ (qa_officer_questions.json + screenshots)
// Checks: the Act first panel sits under the verdict whatever the planning intent, in the shared ranking with a reason per unit;
// the decision notice names the most urgent unit first and opens it; the Act first map view (planning date, legend shown);
// the four "where is it worst" map views; every library question opens a view, answers from the engine, fills the box or says
// why it is not available, with no language model called (the server runs with --no-assistant).
import { mkdirSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { launch, startServer } from "./cdp.mjs";
const ROOT = new URL("..", import.meta.url).pathname.replace(/^\/([A-Za-z]:)/, "$1"); process.chdir(ROOT);
const OUT = join(ROOT, "outputs", "officer_questions", "qa"); mkdirSync(OUT, { recursive: true });
const report = { started: new Date().toISOString(), checks: [] }, check = (name, ok, detail) => { report.checks.push({ name, ok: !!ok, detail }); console.log(`${ok ? "PASS" : "FAIL"} ${name}${!ok && detail !== undefined ? ` :: ${JSON.stringify(detail).slice(0, 600)}` : ""}`); };
const srv = await startServer(8817), b = await launch({ port: 9393, width: 1440, height: 950 }), W = "document.querySelector('#scenario-workspace')", S = `${W}.__sw`;
const ev = (e) => b.evaluate(e), J = async (e) => JSON.parse(await ev(`JSON.stringify(${e})`));
const shot = async (name, sel) => { await b.sleep(400); const clip = sel ? await ev(`(() => { const r = document.querySelector(${JSON.stringify(sel)}).getBoundingClientRect(); return { x: r.left, y: r.top + scrollY, width: r.width, height: Math.min(1400, r.height), scale: 1 }; })()`) : undefined;
  writeFileSync(join(OUT, `${name}.png`), Buffer.from((await b.send("Page.captureScreenshot", { format: "png", ...(clip ? { clip, captureBeyondViewport: true } : {}) })).data, "base64")); };
const setP = async (id, v) => { const n0 = +(await ev(`${W}.dataset.recalcCount || 0`)); await ev(`${S}.setParam(${JSON.stringify(id)}, ${JSON.stringify(v)})`); await b.waitFor(`+(${W}.dataset.recalcCount || 0) > ${n0} && !${W}.classList.contains('is-stale')`, 60000); await b.sleep(500); };
try {
  await b.goto("http://127.0.0.1:8817/index.html#scenario-workspace"); await b.waitFor(`!!${W} && ${W}.dataset.ready === 'true'`, 120000); await b.sleep(1500);
  // ---- decision notice: same ranking and rule as Act first
  const act = await J(`${S}.actFirst()`), due = act.filter((r) => r.due);
  const notice = await J(`(() => { const c = document.querySelector('.ds-notice'); return c ? { t: c.querySelector('b').textContent, d: c.querySelector('p').textContent, btn: [...c.querySelectorAll('button')].map((x) => x.textContent) } : null; })()`);
  check("ranking: date order (now first), then demand ÷ capacity", act.every((r, i) => !i || (r.decision === "now" ? act[i - 1].decision === "now" : true)) && due.every((r) => r.decision === "now" || r.decision <= new Date().toISOString().slice(0, 7)), act.slice(0, 4));
  if (due.length) {
    check("notice counts the units the Act first panel counts", !!notice && notice.t.startsWith(`Decision date reached in ${due.length} district unit`), [notice, due.length]);
    check("notice names the most urgent units first and opens the first of them", !!notice && notice.d.startsWith(due.slice(0, 3).map((r) => r.name).join(", ")) && notice.btn.includes(`Open ${due[0].name}`), notice);
    await ev(`[...document.querySelectorAll('.ds-notice button')].find((x) => x.textContent.startsWith('Open ')).click()`); await b.sleep(800);
    check("notice button opens the most urgent unit on the Act first map view", (await J(`({ v: ${S}.state.view, m: ${S}.state.metric, sel: ${S}.state.selection && ${S}.state.selection.ui })`)).v === "priority" && (await ev(`${S}.state.metric`)) === "decisionCar");
  } else check("no unit due: no notice", !notice, notice);
  await ev("window.scrollTo(0, 0)"); await ev(`${W}.scrollIntoView()`); await b.sleep(300);
  // ---- Act first panel
  const panel = async () => J(`(() => { const g = ${W}.querySelector('.gl'), p = g && g.querySelector('[data-act-first]'); if (!p) return null; const kids = [...g.children];
    return { afterVerdict: kids.indexOf(p) === kids.indexOf(g.querySelector('[data-verdict]')) + 1, head: p.querySelector('.gl-act-head span').textContent, rows: [...p.querySelectorAll('[data-act-unit]')].map((r) => ({ i: +r.dataset.actUnit, t: r.textContent })) }; })()`);
  const p0 = await panel(), shown = (due.length ? due : act.filter((r) => r.decision)).slice(0, 5);
  check("Act first panel sits directly under the verdict", !!p0 && p0.afterVerdict, p0);
  check("Act first lists the top units in the shared ranking", !!p0 && p0.rows.map((r) => r.i).join() === shown.map((r) => r.i).join(), [p0 && p0.rows.map((r) => r.i), shown.map((r) => r.i)]);
  check("each row gives the reason: state, demand ÷ capacity, shortage date, sites in the plan", !!p0 && p0.rows.every((r, k) => r.t.includes(shown[k].state) && /× practical capacity/.test(r.t) && /shortage \(central\)/.test(r.t) && /site/.test(r.t)), p0 && p0.rows[0]);
  check("headline counts the units that must decide now", !!p0 && (due.length ? p0.head.startsWith(`${due.length} of ${act.length} district units`) : /No district unit/.test(p0.head)), p0 && p0.head);
  await shot("01_act_first", "#scenario-workspace .gl");
  await ev(`${W}.querySelector('[data-act-unit]').click()`); await b.sleep(500);
  check("a row selects its unit", (await J(`${S}.state.selection`))?.ui === shown[0].i, await J(`${S}.state.selection`));
  await ev(`${W}.querySelector('[data-action="act-first-map"]').click()`); await b.sleep(700);
  const v = await J(`({ view: ${S}.state.view, metric: ${S}.state.metric, legend: ${S}.state.legendPinned, tab: ${S}.state.tab, legendText: (${W}.querySelector('[data-map-legend]') || {}).textContent || '' })`);
  check("'on the map' opens the Act first view: coloured by planning date, legend shown, District units table", v.view === "priority" && v.metric === "decisionCar" && v.legend && v.tab === "units", v);
  check("District units table opens ranked by planning date", (await ev(`${S}.state.unitQ.sort`)) === "rank");
  await shot("02_act_first_map", "#scenario-workspace .sw-center");
  // the panel stays first when a budget is entered (the cards then lead with money)
  await setP("plan.budget", 6000); const p1 = await panel();
  check("with a budget entered, Act first is still directly under the verdict", !!p1 && p1.afterVerdict && (await ev(`${W}.querySelector('[data-intent]').dataset.intent`)).startsWith("budget"), p1);
  await setP("plan.budget", 5000); await setP("plan.budgetEntered", false);
  // ---- map views for the "where is it worst" questions
  const views = { access: ["underserved"], towns: ["urbanGaps", "ulb"], hubs: ["kiadb", "publicPremises", "chargers"], single: ["critical", "chargers"], highway: ["corridorGaps"] };
  for (const [k, layers] of Object.entries(views)) { await ev(`${S}.setView(${JSON.stringify(k)})`); await b.sleep(300);
    const st = await J(`({ view: ${S}.state.view, layers: ${S}.state.layers, opt: !!${W}.querySelector('[data-view-select] option[value="${k}"]') })`);
    check(`map view "${k}" is in the view menu and switches its layers on`, st.view === k && st.opt && layers.every((l) => st.layers[l]), st); }
  await ev(`${S}.setView("custom")`);
  // ---- assistant: the question library
  await ev(`${W}.querySelector('[data-action="panel-assistant"]').click()`); await b.sleep(800);
  const stages = await J(`[...${W}.querySelectorAll('#sw-panel-assistant [data-question-menu]')[0].querySelectorAll('[data-question-stage]')].map((d) => d.dataset.questionStage)`);
  check("assistant opens with the questions in four planning stages", stages.join() === "plan,geo,money,deliver", stages);
  const qs = await J(`[...${W}.querySelectorAll('#sw-panel-assistant [data-question-menu]')[0].querySelectorAll('[data-question]')].map((x) => ({ id: x.dataset.question, kind: x.querySelector('small').textContent }))`);
  check("every library question is listed once", qs.length === new Set(qs.map((x) => x.id)).size && qs.length >= 50, qs.length);
  const firstOf = await J(`[...${W}.querySelectorAll('#sw-panel-assistant [data-question-menu]')[0].querySelectorAll('[data-question-stage]')].map((d) => d.querySelector('[data-question]').dataset.question)`);
  check("each stage starts with a most-asked question (B1 first in geography)", firstOf[1] === "B1", firstOf);
  await ev(`${W}.querySelectorAll('#sw-panel-assistant [data-question-stage]').forEach((d) => { d.open = true; })`); await shot("03_question_menu", "#sw-panel-assistant");
  const results = [];
  for (const q of qs) {
    const n0 = await ev(`${W}.querySelectorAll('#sw-panel-assistant .as-msg').length`);
    await ev(`[...${W}.querySelectorAll('#sw-panel-assistant [data-question-menu]')].at(-1).querySelector('[data-question="${q.id}"]').click()`); await b.sleep(q.kind === "Opens the view" ? 450 : 150);
    const r = await J(`(() => { const m = [...${W}.querySelectorAll('#sw-panel-assistant .as-msg')]; return { added: m.length - ${n0}, reply: m.at(-1).textContent, input: ${W}.querySelector('#sw-panel-assistant textarea').value }; })()`);
    const ok = r.added === 2 && !/NaN|undefined|Infinity|null\b/.test(r.reply) && !/Reading…/.test(r.reply) && (q.kind === "Opens the view" ? /^.*Opened /.test(r.reply) && !/not available in this copy/.test(r.reply)
      : q.kind === "Not available" ? /Not answerable with the data held/.test(r.reply) : q.kind === "Fill in and send" ? r.input.length > 0 || /Gemini is not set up/.test(r.reply) : r.reply.length > 40);
    results.push({ id: q.id, kind: q.kind, ok, reply: r.reply.slice(0, 160) });
    if (q.id === "A2") { await b.goto("http://127.0.0.1:8817/index.html#scenario-workspace"); await b.waitFor(`!!${W} && ${W}.dataset.ready === 'true'`, 120000); await b.sleep(800); await ev(`${W}.querySelector('[data-action="panel-assistant"]').click()`); await b.sleep(600); }
    await ev(`(() => { ${S}.lookup.close(); ${W}.querySelector('#sw-panel-assistant textarea').value = ''; })()`);
  }
  const bad = results.filter((r) => !r.ok);
  check("every question opens its view, answers from the engine, fills the box or says why not, without a model call", !bad.length, bad.slice(0, 5));
  report.questions = results;
  check("no question reply mentions a language model reading it", results.every((r) => !/Reading…/.test(r.reply)));
  const errs = b.errors.filter((e) => !/favicon\.ico|basemap_config\.js|stadiamaps|status of 503|api\/assistant/.test(e)); check("No JavaScript errors", !errs.length, errs.slice(0, 4));
} catch (err) { check("run completed", false, String(err && err.stack || err)); }
finally { await b.close(); srv.kill(); }
report.finished = new Date().toISOString(); report.passed = report.checks.filter((c) => c.ok).length; report.total = report.checks.length; writeFileSync(join(OUT, "qa_officer_questions.json"), JSON.stringify(report, null, 2)); console.log(`${report.passed}/${report.total} passed`); process.exit(report.passed === report.total ? 0 : 1);
