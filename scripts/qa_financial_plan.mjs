// Browser QA, workspace navigation (above the map) and the Financial plan.
//   node scripts/qa_financial_plan.mjs  -> outputs/financial_plan/qa/ (qa_financial_plan.json + screenshots)
// Checks: five views above the map and two below the workspace, the old below-map views inside Portfolio / Geographic distribution, Compare plans,
// Saved plans and Lookup open their existing views; Financial plan figures equal the engine's totals; a Phase 4 setting and a
// Phase 5 setting flow through; district rows add up; the Decision file note carries the financial summary; no NaN or undefined.
// Audit regressions (financial-plan dynamicity audit): headline, infrastructure vs verification, operator economics refresh the
// open Financial plan, Phase 4 counts new sites only, glance tooltips follow the engine, funding gap, map metric, and a saved
// comparison plan summarised with its own settings.
import { mkdirSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { launch, startServer } from "./cdp.mjs";
const ROOT = new URL("..", import.meta.url).pathname.replace(/^\/([A-Za-z]:)/, "$1"); process.chdir(ROOT);
const OUT = join(ROOT, "outputs", "financial_plan", "qa"); mkdirSync(OUT, { recursive: true });
const report = { started: new Date().toISOString(), checks: [] }, check = (name, ok, detail) => { report.checks.push({ name, ok: !!ok, detail }); console.log(`${ok ? "PASS" : "FAIL"} ${name}${!ok && detail !== undefined ? ` :: ${JSON.stringify(detail).slice(0, 600)}` : ""}`); };
const srv = await startServer(8814), b = await launch({ port: 9390, width: 1500, height: 1000 }), W = "document.querySelector('#scenario-workspace')", S = `${W}.__sw`;
const ev = (e) => b.evaluate(e), click = (s) => ev(`${W}.querySelector(${JSON.stringify(s)}).click()`);
const settle = async (n0) => { await b.waitFor(`+(${W}.dataset.recalcCount || 0) > ${n0}`, 60000); await b.sleep(500); };
const shot = async (name, sel) => { await b.sleep(500); const clip = sel ? await ev(`(() => { const r = ${W}.querySelector(${JSON.stringify(sel)}).getBoundingClientRect(); return { x: r.left, y: r.top + scrollY, width: r.width, height: Math.min(1400, r.height), scale: 1 }; })()`) : undefined;
  writeFileSync(join(OUT, `${name}.png`), Buffer.from((await b.send("Page.captureScreenshot", { format: "png", ...(clip ? { clip, captureBeyondViewport: true } : {}) })).data, "base64")); };
const lakh = (t) => { const m = /₹([\d,.]+) (crore|lakh)/.exec(t); return m ? +m[1].replace(/,/g, "") * (m[2] === "crore" ? 100 : 1) : NaN; };
const near = (a, b, tol = 0.011) => Number.isFinite(a) && Number.isFinite(b) && Math.abs(a - b) <= tol * Math.max(1, Math.abs(b) / 100);
const setP = async (id, v) => { if (await ev(`JSON.stringify(${S}.state.params[${JSON.stringify(id)}]) === ${JSON.stringify(JSON.stringify(v))}`)) return; // no change, no rerun
  const n0 = +(await ev(`${W}.dataset.recalcCount || 0`)); await ev(`${S}.setParam(${JSON.stringify(id)}, ${JSON.stringify(v)})`); await settle(n0); };
const COL = `(t, h) => [...t.tHead.rows[0].cells].findIndex((c) => c.textContent === h)`; // a table column by its header
const fpText = (sel) => ev(`(${W}.querySelector(${JSON.stringify(sel)}) || { textContent: "" }).textContent`);
const tipOf = async (key) => ev(`(() => { const c = ${W}.querySelector('[data-kpi="${key}"]'); if (!c) return null; c.dispatchEvent(new FocusEvent("focus")); const t = [...${W}.querySelectorAll('.it-tip')].find((x) => !x.hidden); const s = t ? t.textContent : null; c.dispatchEvent(new FocusEvent("blur")); return s; })()`);
try {
  await b.goto("http://127.0.0.1:8814/index.html#scenario-workspace"); await b.waitFor(`!!${W} && ${W}.dataset.ready === 'true'`, 120000); await b.sleep(800);
  // ---- navigation
  const nav = await ev(`[...${W}.querySelectorAll('.sw-nav > button')].map((x) => x.textContent.trim())`), below = await ev(`[...${W}.querySelectorAll('.sw-bottom-nav > button')].map((x) => x.textContent.trim())`);
  check("five views above the map, Saved plans and Decision file below the workspace", nav.join("|") === "Portfolio|Geographic distribution|Financial plan|Compare plans|Intelligence lookup" && below.join("|") === "Saved plans|Decision file", [nav, below]);
  check("navigation sits above the map", await ev(`${W}.querySelector('.sw-nav').getBoundingClientRect().bottom <= ${W}.querySelector('.sw-map').getBoundingClientRect().top`));
  check("no other tab bar below the map except the active view's sub-sections", await ev(`[...${W}.querySelectorAll('.sw-tabs')].every((t) => t.classList.contains('sw-nav') || t.classList.contains('sw-subtabs'))`));
  const subs = {};
  for (const g of ["portfolio", "geography"]) { await click(`[data-sw-nav="${g}"]`); await b.sleep(250); subs[g] = await ev(`[...${W}.querySelectorAll('.sw-subtabs [data-tab]')].map((x) => x.dataset.tab)`); }
  check("Portfolio holds Planned sites and Upgrade or build", subs.portfolio.join() === "sites,interventions", subs.portfolio);
  check("Geographic distribution holds District units, District budget, Highways, ESCOM and town", subs.geography.join() === "units,budget,highways,escom", subs.geography);
  for (const [g, t, sel] of [["portfolio", "sites", "[data-site-count]"], ["portfolio", "interventions", "[data-interventions]"], ["geography", "units", "[data-unit-count]"], ["geography", "budget", "td input[data-unit-cap]"], ["geography", "highways", "[data-plan-corridor]"], ["geography", "escom", "[data-escom-town] table"]]) {
    await click(`[data-sw-nav="${g}"]`); await click(`[data-tab="${t}"]`); await b.sleep(250); check(`${g} → ${t} renders its view`, await ev(`!!${W}.querySelector('.sw-tab-body ${sel}')`)); }
  await click('[data-sw-nav="portfolio"]'); await b.sleep(250); check("Portfolio overview: charger configurations and highway portfolio", /New site configuration.*Upgrade configuration.*Highway portfolio/s.test(await ev(`${W}.querySelector('[data-portfolio-overview]').textContent`)));
  await shot("01_portfolio", ".sw-tab-body");
  await click('[data-action="compare-mode"]'); await b.sleep(800); check("Compare plans opens the existing Compare mode", await ev(`!${S}.compareMode.root.hidden`)); await ev(`${S}.compareMode.close()`);
  await click('[data-action="panel-plans"]'); await b.sleep(200); check("Saved plans opens the existing panel", await ev(`!${W}.querySelector('#sw-panel-plans').hidden`)); await click('[data-action="panel-plans"]');
  await click('[data-action="lookup"]'); await b.waitFor(`!${S}.lookup.root.hidden`, 30000); check("Intelligence lookup opens the existing view", true); await ev(`${S}.lookup.close()`);
  // ---- Financial plan
  await click('[data-sw-nav="finance"]'); await b.sleep(400);
  const secs = await ev(`[...${W}.querySelectorAll('[data-fp]')].map((d) => d.dataset.fp)`);
  check("eight sibling sections", secs.join() === "overview,costs,funding,geography,assumptions,comparison,opex,summary", secs);
  await ev(`${W}.querySelectorAll('[data-fp]').forEach((d) => { d.open = true; })`); await b.sleep(1500);
  const txt = await ev(`${W}.querySelector('[data-financial-plan]').textContent`);
  check("no NaN, undefined or Infinity", !/NaN|undefined|Infinity/.test(txt), (txt.match(/.{40}(NaN|undefined|Infinity).{40}/) || [])[0]);
  const eng = JSON.parse(await ev(`JSON.stringify((() => { const pl = ${S}.state.out.planner; return { pub: pl.totalPublic, total: pl.measures.totalProjectCost + pl.verification.cost }; })())`));
  const kpi = async (t) => lakh(await ev(`${W}.querySelector('[data-fp-kpi="${t}"] .gl-kpi-v').textContent`));
  check("project cost KPI equals the engine's total", Math.abs((await kpi("Total estimated project cost")) - eng.total) <= 0.01 * Math.max(1, eng.total / 100), [await kpi("Total estimated project cost"), eng.total]);
  check("public funding KPI equals the engine's total", Math.abs((await kpi("Required public funding")) - eng.pub) <= 0.01 * Math.max(1, eng.pub / 100), [await kpi("Required public funding"), eng.pub]);
  const head = await fpText("[data-fp-headline]"), hp = /Public money needed: (₹[\d,.]+ (?:crore|lakh))/.exec(head);
  check("overview headline states the public money the engine needs", !!hp && near(lakh(hp[1]), eng.pub), head.slice(0, 300));
  const infra = JSON.parse(await ev(`JSON.stringify((() => { const pl = ${S}.state.out.planner; return { infra: pl.measures.totalProjectCost, verify: pl.verification.cost, chargers: pl.sites.length * 3 }; })())`));
  const totSub = await fpText('[data-fp-kpi="Total estimated project cost"] .gl-kpi-s'), im = /Infrastructure (₹[\d,.]+ (?:crore|lakh)) \+ field verification (₹[\d,.]+ (?:crore|lakh))/.exec(totSub);
  check("project cost KPI splits infrastructure and field verification", !!im && near(lakh(im[1]), infra.infra) && near(lakh(im[2]), infra.verify, 0.02), [totSub, infra]);
  const unitTxt = await fpText('[data-fp="costs"]'), pp = /Per charging point(₹[\d,.]+ lakh)/.exec(unitTxt);
  check("cost per charging point is infrastructure only (verification excluded)", /field verification excluded/.test(unitTxt) && !!pp && near(lakh(pp[1]), infra.infra / infra.chargers, 0.02), [pp && pp[1], infra.infra / infra.chargers]);
  check("uniform per-site costing is stated with the engine's own per-site cost", await ev(`(() => { const t = ${W}.querySelector('[data-fp-uniform]').textContent, c = ${S}.state.out.costs.per.C.total; return t.includes('Every new site') && t.includes(c.toFixed(2)); })()`));
  await click('[data-action="fp-sites"]'); await b.sleep(300);
  check("cost breakdown links to the full planned-site list", (await ev(`${S}.state.tab`)) === "sites" && await ev(`!!${W}.querySelector('.sw-tab-body [data-site-count]')`));
  await click('[data-sw-nav="finance"]'); await b.sleep(300); await ev(`${W}.querySelectorAll('[data-fp]').forEach((d) => { d.open = true; })`); await b.sleep(300);
  check("comparison with identical settings says so instead of showing zero differences", (await ev(`${W}.querySelector('[data-fp-compare]').dataset.fpCompare`)) === "none");
  const dist = JSON.parse(await ev(`JSON.stringify((() => { const t = ${W}.querySelector('[data-fp="geography"] table'), c = (${COL})(t, "Infrastructure ₹ lakh"); return [...t.tBodies[0].rows].map((r) => +r.cells[c].textContent.replace(/,/g, '')); })())`));
  check("district rows add up to the All Karnataka row", Math.abs(dist.slice(0, -1).reduce((t, v) => t + v, 0) - dist.at(-1)) < 0.05 * dist.length, [dist.slice(0, -1).reduce((t, v) => t + v, 0), dist.at(-1)]);
  // geography is a budget allocation: ordered by public money (sites + field verification), as the decision summary names the largest
  const geo = JSON.parse(await ev(`JSON.stringify((() => { const t = ${W}.querySelector('[data-fp="geography"] table'), heads = [...t.tHead.rows[0].cells].map((c) => c.textContent), ps = heads.indexOf("Public: sites ₹ lakh"), pv = heads.indexOf("Field verification ₹ lakh");
    const rows = [...t.tBodies[0].rows].slice(0, -1).filter((r) => ${S}.M.units.some((u) => u.name === r.cells[0].textContent)).map((r) => [r.cells[0].textContent, +r.cells[ps].textContent.replace(/,/g, '') + +r.cells[pv].textContent.replace(/,/g, '')]);
    const top = /Largest district allocations of public money: ([^₹]+) ₹/.exec(${W}.querySelector('[data-fp-summary]').textContent); return { heads, rows, top: top && top[1].trim() }; })())`));
  check("district table ordered by public money, first row = the decision summary's largest allocation", geo.rows.every((r, i, a) => !i || a[i - 1][1] >= r[1] - 1e-9) && geo.rows[0][0] === geo.top, [geo.rows.slice(0, 3), geo.top]);
  check("new sites only: no all-zero upgrade column or upgrade table, a statement instead", !geo.heads.includes("of which upgrades") && await ev(`!!${W}.querySelector('[data-fp-new-only]')`), geo.heads);
  const grp = await ev(`[...${W}.querySelectorAll('[data-fp-controls] .fp-cgroup > h5')].map((h) => h.textContent)`);
  check("financial assumption controls are grouped by the question they answer, budget-entered switch included", grp.join("|") === "What a site costs|Who pays|Budget and how it is spent" && await ev(`!!${W}.querySelector('[data-fp-controls] [data-param="plan.budgetEntered"]')`), grp);
  const upPh = await ev(`(${W}.querySelector('[data-fp-controls] [data-param="cost.upstream"] input') || {}).placeholder || ""`);
  check("blank grid-cost control names the estimate in use (not 'not reported')", /ESCOM SR 2025-26 estimate/.test(upPh), upPh);
  check("operating costs are shown apart from capital costs", /Total recurring OPEX/.test(txt) && /not included in any total above/.test(txt));
  check("controls are genuine engine controls with unique ids", await ev(`${W}.querySelectorAll('[data-fp-controls] [data-param]').length >= 8 && new Set([...document.querySelectorAll('[id]')].map((n) => n.id)).size === document.querySelectorAll('[id]').length`));
  await shot("02_financial_plan", "[data-financial-plan]");
  // Phase 4 setting through the Financial plan's own control: the engine reruns and the totals move
  let n0 = +(await ev(`${W}.dataset.recalcCount || 0`)); await ev(`${S}.setParam("cost.gst", 0.18)`); await settle(n0);
  const gstTxt = await ev(`${W}.querySelector('[data-fp="costs"] table').textContent`);
  check("Phase 4 GST setting flows into the cost breakdown", /18(\.0)?% \(Phase 4\)/.test(gstTxt), gstTxt.slice(0, 300));
  n0 = +(await ev(`${W}.dataset.recalcCount || 0`)); await ev(`${S}.setParam("cost.gst", 0.05)`); await settle(n0);
  // operator economics (Phase 4, no engine rerun) must refresh the open Financial plan
  const u0 = await fpText("[data-fp-util]"), alt0 = await ev(`!!${W}.querySelector('[data-fp-opex-alt]')`);
  await ev(`${S}.setEcon({ utilBasis: "bescom" })`); await b.sleep(400);
  const u1 = await fpText("[data-fp-util]"), alt1 = await ev(`!!${W}.querySelector('[data-fp-opex-alt]')`);
  check("operator economics change refreshes the open Financial plan (utilisation 2.0%)", u0 !== u1 && /2\.0%/.test(u1) && alt0 && !alt1, [u0.slice(0, 80), u1.slice(0, 80)]);
  await ev(`${S}.setEcon({ utilBasis: "preset" })`); await b.sleep(400);
  check("operating costs show the measured BESCOM alternative when the preset is used", await ev(`!!${W}.querySelector('[data-fp-opex-alt]')`));
  await ev(`${S}.setEcon({ preset: "conservative" })`); await b.sleep(400);
  check("conservative preset: the open Financial plan states its ×1.25 multiplier is outside the capital totals", /× 1\.25\) feed only its illustrative payback/.test(await fpText("[data-fp-opex-capex]")), await fpText("[data-fp-opex-capex]"));
  await ev(`${S}.setEcon({ preset: "base" })`); await b.sleep(400);
  check("base preset: no multiplier sentence", !/multiplier/.test(await fpText("[data-fp-opex-capex]")));
  // charger power reaches the uniform-cost statement, the cost per kW and the glance tooltips
  await setP("tech.carKw", 120);
  const c120 = await ev(`${S}.state.out.costs.per.C.total`);
  check("120 kW: uniform per-site cost follows the engine", (await fpText("[data-fp-uniform]")).includes(c120.toFixed(2)), c120);
  const sitesTip = await tipOf("sites");
  const remTip = await tipOf("remaining");
  check("glance 'gap left' tooltip names the selected car charger power (no fixed 60 kW)", !!remTip && /one new 120 kW car charger/.test(remTip) && !/60 kW/.test(remTip), remTip);
  check("glance 'sites' tooltip names the selected car charger (no fixed 60 kW)", !!sitesTip && /CCS-II 120 kW/.test(sitesTip) && !/60 kW CCS2/.test(sitesTip), sitesTip);
  await setP("plan.budget", 6000);
  const invTip = await tipOf("investment"), im2 = invTip && /every new site costs (₹[\d,.]+ (?:crore|lakh))/.exec(invTip);
  check("glance 'investment' tooltip carries the engine's per-site cost (no fixed ₹6.6 + ₹8.265 lakh)", !!im2 && Math.abs(lakh(im2[1]) - c120) < 0.06 && !/8\.265/.test(invTip), invTip);
  const pubTip = await tipOf("public"), sh = await ev(`JSON.stringify(${S}.M.cfg.costing.subsidy_shares.B)`), shB = JSON.parse(sh);
  check("glance 'public' tooltip reads the subsidy shares from the config", !!pubTip && pubTip.includes(`B ${Math.round(100 * shB.upstream)}% / ${Math.round(100 * shB.evse)}%`), pubTip);
  check("glance names the total 'Total estimated project cost', as the Financial plan does", /Total estimated project cost/.test(await ev(`${W}.querySelector('[data-kpi="investment"]').textContent`)));
  check("glance 'public' card reads the budget the planner used", /Budget entered: ₹60(\.0)? crore/.test(await ev(`${W}.querySelector('[data-kpi="public"] .gl-kpi-s').textContent`)));
  await setP("tech.carKw", 60); await setP("plan.budget", 5000); await setP("plan.budgetEntered", false);
  // funding gap: a site target with a small entered budget
  await setP("plan.siteTarget", 900); await setP("plan.budget", 2000);
  const gapEng = await ev(`(() => { const pl = ${S}.state.out.planner; return pl.totalPublic - pl.budget.value; })()`);
  check("funding gap KPI equals public requirement − entered budget", gapEng > 0 && near(await kpi("Funding gap"), gapEng), [await kpi("Funding gap"), gapEng]);
  await setP("plan.siteTarget", null); await setP("plan.budget", 5000); await setP("plan.budgetEntered", false);
  check("reference budget restored: KPI says reference amount", /Reference amount/.test(await fpText('[data-fp-kpi="Available budget"]')));
  // the map button shows the same figure as the 'Public: sites' column
  await ev(`${W}.querySelector('[data-fp="geography"]').open = true`); await click('[data-action="fp-map"]'); await b.sleep(400);
  check("map button selects the public site spend metric", (await ev(`${S}.state.metric`)) === "spend");
  const unitPub = JSON.parse(await ev(`JSON.stringify((() => { const t = ${W}.querySelector('[data-fp="geography"] table'), c = (${COL})(t, "Public: sites ₹ lakh"), pu = ${S}.state.out.planner.perUnit, names = ${S}.M.units.map((u) => u.name); return [...t.tBodies[0].rows].slice(0, -1).filter((r) => names.includes(r.cells[0].textContent)).map((r) => [+r.cells[c].textContent.replace(/,/g, ''), pu[names.indexOf(r.cells[0].textContent)].cost]); })())`));
  check("district 'Public: sites' column equals the planner's per-unit public spend (map, District budget, caps)", unitPub.length > 0 && unitPub.every(([a, z]) => Math.abs(a - z) < 0.01), unitPub.slice(0, 3));
  // Phase 5: interventions mixed -> upgrades appear in new-vs-upgrade expenditure
  n0 = +(await ev(`${W}.dataset.recalcCount || 0`)); await ev(`${S}.setParam("plan.interventions", "mixed")`); await settle(n0);
  const up = await ev(`${S}.state.out.planner.measures.upgrades`), upTxt = await ev(`${W}.querySelector('[data-fp="geography"]').textContent`);
  check("Phase 5 interventions flow into new-build and upgrade expenditure", up > 0 && new RegExp(`Upgrades of listed sites${up}`).test(upTxt.replace(/,/g, "")), up);
  await click('[data-action="fp-phase4"]'); await b.sleep(800);
  const p4 = JSON.parse(await ev(`JSON.stringify((() => { const t = ${W}.querySelector('.sw-econ table'); const rows = t ? [...t.tBodies[0].rows].map((r) => [r.cells[0].textContent, +r.cells[1].textContent.replace(/,/g, '')]) : []; const want = {}; for (const s of ${S}.state.out.planner.sites) if (s.intervention !== 'upgrade') want['Category ' + s.category] = (want['Category ' + s.category] || 0) + 1; return { rows, want, note: (${W}.querySelector('[data-econ-capex-note]') || {}).textContent || '' }; })())`));
  const besc = JSON.parse(await ev(`JSON.stringify({ label: ([...${W}.querySelectorAll('.sw-econ select option')].find((o) => o.value === "bescom") || {}).textContent, v: ${S}.M.cfg.energy.capacity_model.observed_utilisation_24h.base })`));
  check("Phase 4 BESCOM utilisation option shows the configured measured value", besc.label === `BESCOM metered (${(100 * besc.v).toFixed(1)}%)`, besc);
  check("Phase 4 counts new sites per category (upgrades apart, as in the Financial plan)", p4.rows.length === 3 && p4.rows.every(([c, n]) => n === (p4.want[c] || 0)) && new RegExp(`${up} upgrades`).test(p4.note.replace(/,/g, "")), p4);
  await click('[data-sw-nav="finance"]'); await b.sleep(300);
  n0 = +(await ev(`${W}.dataset.recalcCount || 0`)); await ev(`${S}.setParam("plan.interventions", "new")`); await settle(n0);
  // ---- Decision file receives the financial summary
  await click('[data-sw-nav="decision"]'); await b.sleep(400);
  check("Decision file note carries the financial summary", /Financial summary.*Total estimated project cost/s.test(await ev(`${W}.querySelector('[data-file-note]').textContent`)));
  // ---- comparison plan summarised with its own settings (a saved plan: mixed, 60 kW; this plan: mixed, 120 kW)
  // a saved plan chosen in "Compare with" (the workspace's own select and onchange path)
  await ev(`(() => { ${S}.state.scenarios.push({ id: "sc-qa-fp", name: "QA comparison (mixed, 60 kW)", at: new Date().toISOString(), vintage: "qa", params: { "plan.interventions": "mixed", "tech.carKw": 60 }, econ: {}, kpis: {} });
    const sel = ${W}.querySelector('select[aria-label="Compare with"]'); sel.append(new Option("QA comparison (mixed, 60 kW)", "sc-qa-fp")); sel.value = "sc-qa-fp"; sel.dispatchEvent(new Event("change")); })()`);
  await b.waitFor(`${S}.state.compare === "sc-qa-fp" && !${W}.classList.contains("is-stale")`, 60000); await b.sleep(500);
  await setP("plan.interventions", "mixed"); await setP("tech.carKw", 120);
  await click('[data-sw-nav="finance"]'); await b.sleep(300); await ev(`${W}.querySelector('[data-fp="comparison"]').open = true`); await b.sleep(300);
  const cmpRes = JSON.parse(await ev(`JSON.stringify((() => { const c = ${S}.state.cmpOut, mm = c.planner.measures, box = ${W}.querySelector('[data-fp="comparison"]'), t = box.querySelector('table'); const row = (l) => [...t.tBodies[0].rows].find((r) => r.cells[0].textContent === l); const kw = row('Connected kW');
    return { mode: box.querySelector('[data-fp-compare]').dataset.fpCompare, cmpKw: c.costs.carKw, want: (mm.sites - mm.upgrades) * c.costs.connected + mm.upgrades * c.costs.carKw, upgrades: mm.upgrades, shown: kw ? +kw.cells[2].textContent.replace(/,/g, '') : null, differs: box.textContent.includes('Financial assumptions that differ') && /New Car Charger Technology/i.test(box.textContent), title: (box.querySelector('h5') || {}).textContent }; })())`));
  check("comparison plan kW uses the comparison plan's own 60 kW charger", cmpRes.mode === "plan" && cmpRes.cmpKw === 60 && cmpRes.upgrades > 0 && cmpRes.shown === cmpRes.want, cmpRes);
  check("comparison lists the financial assumptions that differ and names the plan", cmpRes.differs && /QA comparison/.test(cmpRes.title || ""), cmpRes);
  await shot("03_financial_comparison", '[data-fp="comparison"]');
  await ev(`(() => { const sel = ${W}.querySelector('select[aria-label="Compare with"]'); sel.value = "baseline"; sel.dispatchEvent(new Event("change")); ${S}.state.scenarios = ${S}.state.scenarios.filter((x) => x.id !== "sc-qa-fp"); })()`); await b.sleep(500);
  const errs = b.errors.filter((e) => !/favicon\.ico|basemap_config\.js|stadiamaps|status of 503/.test(e)); check("No JavaScript errors", !errs.length, errs.slice(0, 4));
} catch (err) { check("run completed", false, String(err && err.stack || err)); }
finally { await b.close(); srv.kill(); }
report.finished = new Date().toISOString(); report.passed = report.checks.filter((c) => c.ok).length; report.total = report.checks.length; writeFileSync(join(OUT, "qa_financial_plan.json"), JSON.stringify(report, null, 2)); console.log(`${report.passed}/${report.total} passed`); process.exit(report.passed === report.total ? 0 : 1);
