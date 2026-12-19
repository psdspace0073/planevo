// Browser QA for the scenario workspace: drives the real UI in headless Chrome (CDP), runs 24
// parameter configurations, audits the map against the model outputs, tests phase navigation,
// persistence, scenarios, tooltips and every control, and writes screenshots plus a JSON report.
//   node scripts/qa_scenario_workspace.mjs      -> outputs/dynamic/qa/qa_report.json + *.png
import { mkdirSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { launch, startServer } from "./cdp.mjs";
import { REGISTER } from "../src/engine/register-coverage.js";

const ROOT = new URL("..", import.meta.url).pathname.replace(/^\/([A-Za-z]:)/, "$1");
process.chdir(ROOT);
const OUT = process.env.QA_OUT || join(ROOT, "outputs", "dynamic", "qa"); // QA_OUT: write to a new folder instead of replacing existing screenshots
mkdirSync(OUT, { recursive: true });
const PORT = 8765, URL0 = `http://127.0.0.1:${PORT}/#scenario-workspace`;
const KNOWN_PREEXISTING = [/favicon\.ico/, /basemap_config\.js/]; // 404s from the existing landing page / map iframes
const report = { started: new Date().toISOString(), configs: [], phaseTests: [], uiAudit: {}, responsive: [], errors: [], paramsExercised: {} };

const srv = await startServer(PORT);
const b = await launch({ port: 9339, width: 1600, height: 1000 });
const W = "document.querySelector('#scenario-workspace')";
const sw = (expr) => b.evaluate(`(() => { const r = ${W}; const S = r.__sw; return (${expr}); })()`);
async function settle() {
  await b.sleep(60);
  let last = -1;
  for (let i = 0; i < 200; i++) {
    const s = await b.evaluate(`(() => { const r = ${W}; return [r.querySelector('.sw-busy').hidden, r.dataset.recalcCount || '0']; })()`);
    if (s[0] && s[1] === last) return; last = s[1]; await b.sleep(120);
  }
}
async function shot(name) {
  // scroll first: with captureBeyondViewport a clip above the viewport would render fixed elements (the off-screen skip link) at a shifted position
  await b.evaluate(`window.scrollTo(0, ${W}.getBoundingClientRect().top + scrollY)`); await b.sleep(120);
  const rect = await b.evaluate(`(() => { const r = ${W}.getBoundingClientRect(); return { x: Math.max(0, r.left), y: r.top + scrollY, width: Math.min(innerWidth, r.width), height: Math.min(r.height, 1500) }; })()`);
  writeFileSync(join(OUT, `${name}.png`), await b.screenshot(rect));
  return `${name}.png`;
}
async function gotoPhase(n) { await b.evaluate(`${W}.querySelector('[data-phase="${n}"]').click()`); await b.sleep(50); }
// set a parameter through its real control in the phase panel
async function setParam(id, value) {
  const phase = await sw(`S.PD[${JSON.stringify(id)}].phase`);
  await gotoPhase(phase);
  const ok = await b.evaluate(`(() => {
    const r = ${W}, S = r.__sw, d = S.PD[${JSON.stringify(id)}], v = ${JSON.stringify(value)};
    if (d.contextual && !r.querySelector('[data-param="' + d.id + '"]')) { const o = r.querySelector('[data-action="open-minreg"]'); if (o) o.click(); } // shown behind its evidence prompt (Portion 6)
    const box = r.querySelector('[data-param="' + d.id + '"]'); if (!box) return 'no control';
    const fire = (e, t) => e.dispatchEvent(new Event(t, { bubbles: true }));
    if (d.type === 'select') { const i = d.options.findIndex((o) => JSON.stringify(o[0]) === JSON.stringify(v)); if (i < 0) return 'no option'; if (d.ui === 'stops') { const s = box.querySelector('input[type=range]'); s.value = String(i); fire(s, 'input'); } else { const s = box.querySelector('select'); s.value = String(i); fire(s, 'change'); } }
    else if (d.type === 'range') { const s = box.querySelector('input[type=range]'); s.value = String(v); fire(s, 'input'); }
    else if (d.type === 'number') { const s = box.querySelector('input[type=number]'); s.value = v === null ? '' : String(v); fire(s, 'change'); }
    else if (d.type === 'toggle') { const s = box.querySelector('input[type=checkbox]'); if (s.checked !== v) s.click(); }
    else if (d.type === 'multi' || d.type === 'units') {
      const want = new Set(v), labels = [...box.querySelectorAll('label')];
      const keys = d.type === 'multi' ? d.options.map((o) => o[0]) : S.M.units.map((u) => u.key);
      for (let k = 0; k < keys.length; k++) { const cb = r.querySelector('[data-param="' + d.id + '"]').querySelectorAll('input[type=checkbox]')[k]; if (cb.checked !== want.has(keys[k])) cb.click(); }
    } else return 'unsupported type ' + d.type;
    return true; })()`);
  if (ok !== true) throw new Error(`setParam ${id}: ${ok}`);
  report.paramsExercised[id] = (report.paramsExercised[id] || 0) + 1;
  await settle();
}
async function addFleet(unitKey, segment, vehicles, month) {
  await gotoPhase(2);
  await b.evaluate(`(() => { const box = ${W}.querySelector('[data-param="demand.fleetAdditions"]'); const s = box.querySelectorAll('.sw-fleet-form select'); const n = box.querySelector('.sw-fleet-form input');
    s[0].value = ${JSON.stringify(unitKey)}; s[1].value = ${JSON.stringify(segment)}; n.value = ${vehicles}; s[2].value = ${JSON.stringify(month)}; box.querySelector('[data-action="add-fleet"]').click(); })()`);
  report.paramsExercised["demand.fleetAdditions"] = (report.paramsExercised["demand.fleetAdditions"] || 0) + 1;
  await settle();
}
// click a point on the canvas with real mouse events, then press a detail-panel action
async function mapClick(lat, lon) {
  await b.evaluate(`${W}.querySelector('.sw-map').scrollIntoView({ block: 'center' })`); await b.sleep(80);
  const p = await b.evaluate(`(() => { const r = ${W}, S = r.__sw, v = S.map.view(), c = r.querySelector('.sw-map canvas').getBoundingClientRect();
    const R = 6371.0088, D = Math.PI / 180, x = ${lon} * D * R * Math.cos(15 * D), y = ${lat} * D * R;
    return [c.left + (x - v.cx) * v.s + c.width / 2, c.top + c.height / 2 - (y - v.cy) * v.s]; })()`);
  await b.click(p[0], p[1]); await b.sleep(120);
  return p;
}
// committing or ruling out a site asks for a reason (Portion 4)
const reason = async (name) => { await b.evaluate(`document.querySelector("#scenario-workspace [data-reason]").value = "QA reason"`); await action(`confirm-${name}`); };
async function action(name) {
  const ok = await b.evaluate(`(() => { const a = ${W}.querySelector('.sw-detail [data-action="${name}"]'); if (!a) return false; a.click(); return true; })()`);
  if (!ok) throw new Error(`action ${name} not available`);
  await settle();
}
async function setView(metric, layers) {
  await b.evaluate(`(() => { const r = ${W}; const s = r.querySelector('.sw-map-menus select[aria-label="Map colour"]'); s.value = ${JSON.stringify(metric)}; s.dispatchEvent(new Event('change', { bubbles: true }));
    r.querySelectorAll('.sw-layers input').forEach((i) => { const want = ${JSON.stringify(layers)}.includes(i.dataset.layer); if (i.checked !== want) i.click(); }); })()`);
  await b.sleep(80);
}
const canvasHash = () => b.evaluate(`(() => { const c = ${W}.querySelector('.sw-map canvas'), x = c.getContext('2d').getImageData(0, 0, c.width, c.height).data; let h = 0; for (let i = 0; i < x.length; i += 97) h = (h * 31 + x[i]) >>> 0; return h; })()`);
async function kpiDomCheck() {
  return b.evaluate(`(() => { const r = ${W}, k = r.__sw.kpis(), bad = [];
    r.querySelectorAll('[data-kpi]').forEach((card) => { const key = card.dataset.kpi, txt = card.querySelector('b').textContent.replace(/[^0-9.\\-]/g, '');
      const pct = ['corridorCompliance', 'accessShare', 'corridorShareClosed'].includes(key), want = pct ? 100 * k[key] : k[key];
      const dec = (txt.split('.')[1] || '').length; // tolerance = half of the last displayed digit
      if (Math.abs(parseFloat(txt) - want) > 0.5 * 10 ** -dec + 1e-9) bad.push({ key, shown: txt, want }); });
    return bad; })()`);
}
async function resetBaseline() {
  await b.evaluate(`(() => { const x = ${W}.querySelector('[data-action="reset"]'); x.click(); x.click(); })()`); await settle(); // two-click confirmation
  await sw(`(S.state.history.length = 0, true)`);
}

// ----------------------------------------------------------- configurations
const BLR = "525", MYS = "545";
const CONFIGS = [
  { id: "C01", name: "Baseline (engine defaults)", metric: "stateCar", layers: ["portfolio"], steps: [], expect: { requirement: "same", sitesPlanned: "same" } },
  { id: "C02", name: "EV adoption ×1.4", metric: "shortageCar", layers: ["portfolio"], steps: [["set", "demand.adoption", 1.4]], expect: { horizonFleet: "up", energyCar: "up" } }, // the corridor + urban norm binds at 2027-12 under the layered capacity model
  { id: "C03", name: "Low adoption ×0.6, P10 path, previous (empirical) intervals", metric: "decisionCar", layers: ["portfolio", "diff"], steps: [["set", "demand.adoption", 0.6], ["set", "demand.quantile", "p10"], ["set", "demand.interval", "empirical"]], expect: { horizonFleet: "down", energyCar: "down" } },
  { id: "C04", name: "Horizon 2030-12, states assessed at horizon", metric: "stateCar", layers: [], steps: [["set", "demand.horizon", "2030-12"], ["set", "demand.assessAt", "horizon"]], expect: { horizonFleet: "up", energyCar: "up" } },
  { id: "C05", name: "Two-wheeler and e-auto excluded; high km, kWh/km and public share", metric: "demand", layers: [], steps: [["set", "demand.segments", ["two_wheeler_hire", "car_private", "car_cab"]], ["set", "demand.km", "high"], ["set", "demand.kwh", "high"], ["set", "demand.public", "high"]], expect: { demandLevKwh: "down", demandCarKwh: "up" } },
  { id: "C06", name: "Home charging blocked +0.3; 5% annual retirement", metric: "ratioCar", layers: [], steps: [["set", "demand.homeBlocked", 0.3], ["set", "demand.retirement", 0.05]], expect: { demandCarKwh: "up", horizonFleet: "down" } },
  { id: "C07", name: "Agency-reported fleet: +5,000 cabs in Bengaluru Urban from 2027-03", metric: "demand", layers: [], steps: [["fleet", BLR, "car_cab", 5000, "2027-03"]], expect: { demandCarKwh: "up", energyCar: "up" }, focus: BLR },
  { id: "C08", name: "Crowd-map listings and private listings only (BEE-only listings dropped)", metric: "capGapCar", layers: ["chargers", "corridorGaps"], steps: [["set", "supply.include", ["crowd", "private"]]], expect: { sitesSupply: "down", corridorCompliance: "down", capacityCarKwh: "down" } },
  { id: "C09", name: "Class kW at the high level (previous supply set); low supply confidence (vehicles cap the draw, so faster guns add no energy)", metric: "ratioCar", layers: ["chargers"], steps: [["set", "supply.paramSet", "assumption"], ["set", "supply.kwLevel", "high"], ["set", "cap.scenario", "low"]], expect: { capacityCarKwh: "down", demandCarKwh: "same" } },
  { id: "C10", name: "Map edits: remove 2 sites, modify 1, add 1 site (Mysuru)", metric: "capGapCar", layers: ["chargers", "portfolio"], steps: [["edits", MYS]], expect: {}, focus: MYS },
  { id: "C11", name: "LOW supply confidence, queue limit 20%, 12 h, high compatibility (technical override)", metric: "addlCar", layers: [], steps: [["set", "cap.scenario", "low"], ["set", "cap.service", 0.2], ["set", "cap.hours", 12], ["set", "cap.compat", "high"]], expect: { energyCar: "up", capacityCarKwh: "down" } },
  { id: "C12", name: "New car chargers at 240 kW (cars draw 25-50 kW, so no extra energy per gun)", metric: "spend", layers: ["portfolio", "diff"], steps: [["set", "tech.carKw", 240]], expect: { energyCar: "same", sitesPlanned: "down" } },
  { id: "C13", name: "15 km spacing both sides; urban threshold 3 amenities, 5 km anchor", metric: "corridorGap", layers: ["roads", "corridorGaps", "urbanGaps"], steps: [["set", "norm.spacing", 15], ["set", "norm.bothSides", true], ["set", "norm.urbanK", 3], ["set", "norm.anchorR", 5]], expect: { normSites: "up", urbanGapCells: "up", corridorCompliance: "down" } },
  { id: "C14", name: "Access threshold 20 km, detour 1.51 (S56 P75)", metric: "access", layers: ["underserved"], steps: [["set", "access.threshold", 20], ["set", "access.detour", 1.51]], expect: { accessShare: "down" } },
  { id: "C15", name: "Region-state thresholds: quantile 0.75, short ratio 2, rising 1.2 (minimum registrations is hidden while no unit is below it: Portion 6)", metric: "stateCar", layers: [], steps: [["set", "states.pressureQ", 0.75], ["set", "states.capRatio", 2], ["set", "states.risingRatio", 1.2]], expect: { criticalUnits: "down" } },
  { id: "C16", name: "GST 18%, ESCOM upstream ₹30 lakh, other funding ₹2 lakh, untagged fuel = cat. B", metric: "spend", layers: ["portfolio", "diff"], steps: [["set", "cost.gst", 0.18], ["set", "cost.upstream", 30], ["set", "cost.otherFunding", 2], ["set", "cost.fuelCategory", "B"]], expect: { sitesPlanned: "down" } },
  { id: "C17", name: "Substation within 5 km; Bengaluru Urban and Mysuru grid-constrained", metric: "sites", layers: ["portfolio", "diff"], steps: [["set", "grid.maxSubKm", 5], ["set", "grid.constrained", [BLR, MYS]]], expect: {}, focus: MYS },
  { id: "C18a", name: "Budget at minimum (₹0)", metric: "sites", layers: ["portfolio"], steps: [["set", "plan.budget", 0]], expect: { sitesPlanned: "down", publicCost: "down" } },
  { id: "C18b", name: "Budget at maximum (₹15,000 lakh)", metric: "sites", layers: ["portfolio", "diff"], steps: [["set", "plan.budget", 15000]], expect: { sitesPlanned: "up", publicCost: "up" } },
  { id: "C19", name: "Equity objective, corridor ×3, urban ×0, settlements ×2, floor 2 per unit", metric: "deltaSites", layers: ["portfolio", "diff"], steps: [["set", "plan.mode", "equity"], ["set", "plan.wCorridor", 3], ["set", "plan.wUrban", 0], ["set", "plan.wSettlement", 2], ["set", "plan.floor", 2]], expect: { corridorShareClosed: "up" } },
  { id: "C20", name: "Cat. A cap 5%; fuel and government only; 2 locked, 2 excluded", metric: "sites", layers: ["portfolio", "diff"], steps: [["set", "plan.catACap", 0.05], ["set", "plan.kinds", ["fuel", "government"]], ["locks"]], expect: {} },
  // both pools are exhausted at the defaults (176 of 176 verifiable sites, 20 of 20 back-up candidates), so shares are cut
  { id: "C21", name: "Verification share 1% at ₹1.00 lakh/site; redundancy share 2%", metric: "sites", layers: ["portfolio", "critical"], steps: [["set", "plan.verifyShare", 0.01], ["set", "plan.verifyCost", 1], ["set", "plan.redundancyShare", 0.02]], expect: { redundancySites: "down", verifySites: "down" } }, // total sites can rise: freed budget buys new sites
  { id: "C22", name: "Lead time 24 months + 6-month ESCOM grid delay", metric: "decisionCar", layers: [], steps: [["set", "delivery.lead", 24], ["set", "delivery.gridDelay", 6]], expect: { requirement: "same", sitesPlanned: "same" } },
  { id: "C23", name: "Combined stress: adoption 1.3, strict service standard, 25 km spacing, ₹10,000 lakh, equity", metric: "stateCar", layers: ["portfolio", "diff"], steps: [["set", "demand.adoption", 1.3], ["set", "cap.service", 0.2], ["set", "norm.spacing", 25], ["set", "plan.budget", 10000], ["set", "plan.mode", "equity"]], expect: { energyCar: "up", sitesPlanned: "up" } },
  // settlement weighting (register C3, S37 WorldPop): locations and priorities move, VAHAN-based totals must not
  { id: "C24", name: "Population weighting: WorldPop 2025 as published (raw)", metric: "population", layers: ["population", "underserved", "portfolio", "diff"], steps: [["set", "demand.weighting", "population_raw"]], expect: { requirement: "same", energyCar: "same", horizonFleet: "same", accessShare: "same" } },
  { id: "C25", name: "Previous baseline: place-type settlement weights", metric: "peopleBeyond", layers: ["underserved", "portfolio", "diff"], steps: [["set", "demand.weighting", "place_type"]], expect: { requirement: "same", demandCarKwh: "same", accessShare: "same", peopleBeyond: "same" } },
  { id: "C26", name: "Census-scaled population weighting, equity mode, registrations per 1,000 people", metric: "regsPerK", layers: ["population", "underserved", "portfolio"], steps: [["set", "plan.mode", "equity"]], expect: { requirement: "same", accessShare: "same" } },
  // demand evidence (S46): factor set and fleet basis switch back to the previous engine; registrations never move
  { id: "C27", name: "Previous demand factor set (assumption baseline)", metric: "demand", layers: ["diff"], steps: [["set", "demand.paramSet", "assumption"]], expect: { horizonFleet: "same", demandCarKwh: "up", demandLevKwh: "down", energyLev: "down" } },
  { id: "C28", name: "Fleet since Jan 2022 (previous proxy) instead of registered stock", metric: "demand", layers: ["diff"], steps: [["set", "demand.fleetBasis", "since_2022"]], expect: { horizonFleet: "down", demandCarKwh: "down", demandLevKwh: "down" } },
  // supply evidence (S48): previous supply set = class kW and availability 0.55/0.75/0.95; demand must not move
  { id: "C30", name: "Previous supply set (class kW, previous availability)", metric: "ratioCar", layers: ["diff"], steps: [["set", "supply.paramSet", "assumption"]], expect: { demandCarKwh: "same", horizonFleet: "same", capacityCarKwh: "down", energyCar: "up" } },
  { id: "C31", name: "10% annual retirement, queue limit 25%, new car chargers 120 kW (Portion 6)", metric: "capGapCar", layers: ["portfolio", "diff"], steps: [["set", "demand.retirement", 0.1], ["set", "cap.service", 0.25], ["set", "tech.carKw", 120]], expect: { horizonFleet: "down", demandCarKwh: "down", sitesPlanned: "down" } },
  { id: "C32", name: "Tolerant service standard, vehicles never limit power (optimistic practical capacity)", metric: "bandLev", layers: [], steps: [["set", "cap.service", 0.5], ["set", "cap.power", "high"]], expect: { demandCarKwh: "same", capacityCarKwh: "up", energyLev: "down" } },
  { id: "C33", name: "Equity priority 50% (balanced)", metric: "sites", layers: ["portfolio", "underserved", "diff"], steps: [["set", "plan.equity", 50]], expect: { settlementsReached: "up" } },
  { id: "C34", name: "Equity priority 100% (under-served coverage only)", metric: "sites", layers: ["portfolio", "underserved", "diff"], steps: [["set", "plan.equity", 100]], expect: { settlementsReached: "up" } },
  // Phase 1 S68 K-GIS layers: grid screens move sites and labels only; urban basis moves the urban norm
  { id: "C35", name: "Grid layer = KPTCL existing substations (K-GIS), within 5 km", metric: "sites", layers: ["portfolio", "kptcl", "diff"], steps: [["set", "grid.basis", "kptcl_existing"], ["set", "grid.maxSubKm", 5]], expect: { requirement: "same", urbanGapCells: "same", sitesPlanned: "down" } },
  { id: "C36", name: "BESCOM transformer screen: DT rated >= 100 within 250 m", metric: "sites", layers: ["portfolio", "kptcl", "diff"], steps: [["set", "grid.dtScreen", 250]], expect: { requirement: "same", urbanGapCells: "same" }, focus: BLR },
  { id: "C37", name: "Urban areas = K-GIS ULB boundaries (319 towns)", metric: "stateCar", layers: ["urbanGaps", "ulb", "portfolio", "diff"], steps: [["set", "norm.urbanBasis", "kgis_ulb"]], expect: { urbanGapCells: "up", normSites: "up", demandCarKwh: "same" } },
  { id: "C38", name: "K-GIS display layers only (KPTCL, ULB, KIADB)", metric: "stateCar", layers: ["kptcl", "ulb", "kiadb", "portfolio"], steps: [], expect: { requirement: "same", sitesPlanned: "same" }, focus: BLR },
  { id: "C39", name: "Add K-GIS public transport premises as candidates (S69)", metric: "sites", layers: ["portfolio", "publicPremises", "diff"], steps: [["set", "plan.kinds", ["fuel", "parking", "bus_station", "government", "kgis_bus", "rail_metro", "depot"]]], expect: { requirement: "same", urbanGapCells: "same", settlementsReached: "up" } },
  { id: "C40", name: "Public land screen: public premise or government land (S69)", metric: "sites", layers: ["portfolio", "diff"], steps: [["set", "land.screen", "public"]], expect: { requirement: "same", urbanGapCells: "same", settlementsReached: "down" } },
  { id: "C41", name: "Urban areas = GHSL built-up urban classes 2020 (S69)", metric: "stateCar", layers: ["urbanGaps", "nres", "portfolio", "diff"], steps: [["set", "norm.urbanBasis", "ghsl_smod"]], expect: { urbanGapCells: "up", normSites: "up", demandCarKwh: "same" } },
  { id: "C42", name: "District economy context + GHSL and K-GIS premise layers", metric: "gddpShare", layers: ["nres", "publicPremises", "portfolio"], steps: [], expect: { requirement: "same", sitesPlanned: "same" }, focus: BLR },
  { id: "C29", name: "Registered stock with 5% annual retirement (pre-2022 cohorts age first)", metric: "addlCar", layers: [], steps: [["set", "demand.retirement", 0.05]], expect: { horizonFleet: "down", demandLevKwh: "down" } },
];

async function runStep(st) {
  if (st[0] === "set") return setParam(st[1], st[2]);
  if (st[0] === "fleet") return addFleet(st[1], st[2], st[3], st[4]);
  if (st[0] === "edits") {
    // Infrastructure Edit Mode: ticking the switch opens it; − REMOVE two listed DC sites, ✎ MODIFY a third, + ADD a site at a candidate's location, each saved by mode
    const pick = await sw(`(() => { const u = S.M.unitIndex.get(${JSON.stringify(st[1])}); const dc = S.state.out.supply.all.filter((s) => s.unit === u && s.dc && !s.user).slice(0, 3);
      const cand = S.M.cands.find((c) => c.unit === u && !S.state.out.planner.chosenIds.has(c.id) && c.kind === 'fuel' && c.accessStatus === 'eligible'); return { sites: dc.map((s) => [s.id, s.lat, s.lon]), cand: [cand.id, cand.lat, cand.lon], u }; })()`);
    await setParam("supply.editsOn", true);
    await b.evaluate(`${W}.querySelector('[data-action="enter-edit-mode"]:not([disabled])')?.click()`); await b.sleep(300);
    const rows = (sel) => b.evaluate(`${W}.querySelectorAll(${JSON.stringify(sel)}).length`);
    for (const [k, [id, lat, lon]] of pick.sites.entries()) {
      await b.evaluate(`${W}.querySelector('[data-edit-mode="${k < 2 ? "remove" : "modify"}"]').click()`); await b.sleep(150);
      await sw(`S.map.fitPoint(${lat}, ${lon}, 3)`); await b.sleep(450);
      await mapClick(lat, lon);
      if (process.env.QA_FOCUS) console.log("   focus after map click", await b.evaluate("(document.activeElement.className || document.activeElement.tagName) + ''"));
      if ((await rows(k < 2 ? "[data-edit-list] li" : "[data-modify-row]")) !== (k < 2 ? k + 1 : 1)) throw new Error(`map click did not ${k < 2 ? "remove" : "list"} listed site ${id}`);
      if (k >= 1) { await b.evaluate(`${W}.querySelector('[data-action="edit-save"]').click()`); await settle(); }
    }
    await b.evaluate(`${W}.querySelector('[data-edit-mode="add"]').click()`); await b.sleep(150);
    await sw(`S.map.fitPoint(${pick.cand[1]}, ${pick.cand[2]}, 3)`); await b.sleep(450);
    await mapClick(pick.cand[1], pick.cand[2]);
    if ((await rows("[data-edit-list] li")) !== 1) throw new Error("map click in + ADD did not add a site");
    await b.evaluate(`${W}.querySelector('[data-action="edit-save"]').click()`); await settle();
    await b.evaluate(`${W}.querySelector('[data-action="edit-done"]').click()`); await b.sleep(150);
    report.paramsExercised["supply.edits"] = (report.paramsExercised["supply.edits"] || 0) + 1;
    return;
  }
  if (st[0] === "locks") {
    const ids = await sw(`(() => { const p = S.state.out.planner.sites.filter((s) => s.role === 'planner'); const notSel = S.M.cands.filter((c) => !S.state.out.planner.chosenIds.has(c.id) && S.state.out.planner.ineligible[c.idx] === null).slice(0, 2);
      return { excl: p.slice(0, 2).map((s) => [s.id, s.lat, s.lon]), lock: notSel.map((c) => [c.id, c.lat, c.lon]) }; })()`);
    await setView("sites", ["portfolio", "candidates"]);
    // Portion 8 (P65): Modify Candidate Sites mode on the map; each change needs a reason; one recalculation on Save
    const edit = async (name) => { await b.evaluate(`(() => { const r = ${W}; r.querySelector("[data-edit-card] [data-reason]").value = "QA reason"; r.querySelector('[data-edit-action="${name}"]').click(); })()`); await b.sleep(120); };
    let first = true;
    for (const [list, name] of [[ids.excl, "exclude"], [ids.lock, "lock"]]) for (const [, lat, lon] of list) {
      await sw(`S.map.fitPoint(${lat}, ${lon}, 2)`); await b.sleep(450); await mapClick(lat, lon);
      if (first) { await b.evaluate(`${W}.querySelector('.sw-detail [data-action="lock-or-exclude-on-the-map"]').click()`); await b.sleep(200); first = false; }
      await edit(name); }
    await b.evaluate(`${W}.querySelector('[data-action="edit-save"]').click()`); await settle();
    report.paramsExercised["plan.locks"] = (report.paramsExercised["plan.locks"] || 0) + 1;
    const locks = await sw(`S.state.params['plan.locks']`);
    if (locks.locked.length !== 2 || locks.excluded.length !== 2) throw new Error(`locks not applied: ${JSON.stringify(locks)}`);
    const chosen = await sw(`[...S.state.out.planner.chosenIds]`);
    if (!ids.lock.every(([id]) => chosen.includes(id)) || ids.excl.some(([id]) => chosen.includes(id))) throw new Error("locked/excluded candidates not reflected in the portfolio");
  }
}

try {
  await b.goto(URL0);
  await b.evaluate("localStorage.clear()"); await b.goto(URL0);
  await b.waitFor(`${W}?.dataset.ready === 'true'`, 90000);
  await b.evaluate(`${W}.scrollIntoView()`); await b.sleep(500);
  report.loadStatus = await b.evaluate(`${W}.querySelector('.sw-status').textContent`);
  writeFileSync(join(OUT, "00_full_page.png"), await b.screenshot({ x: 0, y: 0, width: 1600, height: await b.evaluate("document.documentElement.scrollHeight") }));
  const base = await sw("S.baseline()");
  let prevHash = null;
  const ONLY = process.env.QA_ONLY ? new Set(process.env.QA_ONLY.split(",")) : null; // e.g. QA_ONLY=C10,C13 for a quick rerun
  for (const cfg of CONFIGS.filter((c) => !ONLY || ONLY.has(c.id))) {
    const t0 = Date.now(), errBefore = b.errors.length;
    const res = { id: cfg.id, name: cfg.name, steps: cfg.steps.map((s) => s.join(" ")), checks: [] };
    try {
      await resetBaseline();
      const rc0 = +(await b.evaluate(`${W}.dataset.recalcCount || 0`));
      for (const st of cfg.steps) { await runStep(st); if (process.env.QA_FOCUS) console.log("   focus after", st[0], await b.evaluate("(document.activeElement.className || document.activeElement.tagName) + ''")); }
      const rc1 = +(await b.evaluate(`${W}.dataset.recalcCount || 0`));
      res.checks.push({ check: "recalculated after every step", ok: cfg.steps.length === 0 || rc1 > rc0, detail: `${rc1 - rc0} recalculations` });
      const k = await sw("S.kpis()");
      res.kpis = Object.fromEntries(["horizonFleet", "demandCarKwh", "demandLevKwh", "capacityCarKwh", "energyCar", "normSites", "requirement", "corridorCompliance", "urbanGapCells", "accessShare", "criticalUnits", "shortNowCar", "sitesPlanned", "publicCost", "redundancySites"].map((x) => [x, typeof k[x] === "number" ? Math.round(k[x] * 1000) / 1000 : k[x]]));
      for (const [key, dir] of Object.entries(cfg.expect)) {
        const d = k[key] - base[key], ok = dir === "up" ? d > 0 : dir === "down" ? d < 0 : Math.abs(d) < 1e-9;
        res.checks.push({ check: `${key} ${dir} vs baseline`, ok, detail: `${base[key]} → ${k[key]}` });
      }
      const last = await sw("S.state.history.at(-1)");
      if (last) res.lastChange = { param: last.label, recomputed: last.recomputed, reused: last.reused, ms: last.ms, moved: last.moved.length, unitsChanged: last.unitCount, sites: `+${last.sitesAdded}/-${last.sitesDropped}` };
      res.checks.push({ check: "KPI panel equals engine outputs", ok: (await kpiDomCheck()).length === 0, detail: JSON.stringify(await kpiDomCheck()).slice(0, 300) });
      // map audit with point layers off: every district's fill = the model colour for its unit
      await setView(cfg.metric, []);
      if (cfg.focus) { await sw(`S.selectUnit(S.M.unitIndex.get(${JSON.stringify(cfg.focus)}), true)`); await b.sleep(600); } else { await sw("S.map.fitAll()"); await b.sleep(500); }
      if (cfg.focus) { await sw("S.map.fitAll()"); await b.sleep(500); }
      const audit = await sw("S.map.audit()");
      const bad = audit.districts.filter((d) => d.ok === false), unk = audit.districts.filter((d) => d.ok === null);
      res.checks.push({ check: `map colours = model (${audit.label})`, ok: bad.length === 0 && audit.legend, detail: `${audit.districts.length - bad.length - unk.length} match, ${bad.length} mismatch, ${unk.length} not sampled; legend ${audit.legend}` });
      res.mapAuditSample = audit.districts.slice(0, 4);
      await setView(cfg.metric, cfg.layers);
      if (cfg.focus) { await sw(`S.selectUnit(S.M.unitIndex.get(${JSON.stringify(cfg.focus)}), true)`); await b.sleep(600); }
      const stats = await sw("S.map.stats()"), sites = await sw("S.state.out.planner.sites.length");
      if (cfg.layers.includes("portfolio") && !cfg.focus) res.checks.push({ check: "planned-site markers drawn = portfolio size", ok: (stats.planned || 0) === sites, detail: `${stats.planned || 0} markers, ${sites} sites` });
      const h = await canvasHash();
      res.checks.push({ check: "map redrawn (differs from previous configuration)", ok: prevHash === null || h !== prevHash, detail: String(h) }); prevHash = h;
      const errs = b.errors.slice(errBefore).filter((e) => !KNOWN_PREEXISTING.some((r) => r.test(e)));
      res.checks.push({ check: "no console errors", ok: errs.length === 0, detail: errs.join(" | ").slice(0, 300) });
      res.screenshot = await shot(`${cfg.id}`);
    } catch (err) { res.checks.push({ check: "configuration ran", ok: false, detail: String(err.message || err).slice(0, 400) }); res.screenshot = await shot(`${cfg.id}_error`).catch(() => null); }
    res.passed = res.checks.every((c) => c.ok); res.seconds = Math.round((Date.now() - t0) / 100) / 10;
    report.configs.push(res);
    console.log(`${res.passed ? "PASS" : "FAIL"} ${cfg.id} ${cfg.name}${res.passed ? "" : `\n   ${res.checks.filter((c) => !c.ok).map((c) => `${c.check}: ${c.detail}`).join("\n   ")}`}`);
  }

  // ----------------------------------------------------------- phase navigation and persistence
  const pt = (name, ok, detail) => { report.phaseTests.push({ test: name, ok, detail }); console.log(`${ok ? "PASS" : "FAIL"} phase: ${name}${ok ? "" : ` (${detail})`}`); };
  await resetBaseline();
  { // equity priority slider: the portfolio is recomputed; the static holdout ratio is no longer in the live Impact panel (Advanced validation)
    await b.sleep(300);
    const k0 = await sw("S.kpis().settlementsReached");
    await setParam("plan.equity", 75); await b.sleep(300);
    const k75 = await sw("S.kpis().settlementsReached"), note = await b.evaluate(`!!${W}.querySelector('.sw-right [data-holdout]')`);
    await resetBaseline(); await b.sleep(200);
    pt("equity slider recomputes the portfolio; no static holdout note in the live Impact panel", k75 > k0 && !note, `settlements ${k0} -> ${k75}; holdout note in Impact: ${note}`);
  }
  await sw("(S.state.snapshots = {1:[],2:[],3:[],4:[],5:[]}, true)");
  for (let n = 1; n <= 4; n++) { await gotoPhase(n); await b.evaluate(`${W}.querySelector('[data-action="next"]').click()`); await b.sleep(60); }
  pt("moving forward through all phases with Next", (await sw("S.state.phase")) === 5, `phase ${await sw("S.state.phase")}`);
  await setParam("plan.budget", 8000); await setParam("cost.gst", 0.18); await setParam("delivery.lead", 18);
  await gotoPhase(5); await b.evaluate(`${W}.querySelector('[data-action="next"]').click()`); await b.sleep(80);
  const before = await sw("({ out: S.kpis(), budget: S.state.params['plan.budget'] })");
  await b.evaluate(`${W}.querySelector('[data-action="back"]').click()`); await b.sleep(50);
  pt("Back button returns to previous phase", (await sw("S.state.phase")) === 4, "");
  await gotoPhase(1);
  const hist0 = await sw("S.state.history.length");
  await setParam("supply.include", ["bee"]);
  const after = await sw("({ out: S.kpis(), p: S.state.params, last: S.state.history.at(-1) })");
  pt("later-phase selections retained after editing phase 1", after.p["plan.budget"] === 8000 && after.p["cost.gst"] === 0.18 && after.p["delivery.lead"] === 18, JSON.stringify({ b: after.p["plan.budget"], g: after.p["cost.gst"], l: after.p["delivery.lead"] }));
  pt("phase-1 change recalculated downstream stages", ["supply", "corridorGap", "statewide", "units", "planner"].every((n) => after.last.recomputed.includes(n)) && (await sw("S.state.history.length")) > hist0, after.last.recomputed.join(","));
  pt("downstream outputs actually moved", after.out.sitesSupply !== before.out.sitesSupply && after.out.publicCost <= 8000 + 1e-6, `${before.out.sitesSupply} → ${after.out.sitesSupply} sites in supply; portfolio ${before.out.sitesPlanned} → ${after.out.sitesPlanned}`);
  await gotoPhase(5);
  const dom5 = await b.evaluate(`${W}.querySelector('[data-param="plan.budget"] input').value`);
  pt("phase-5 control still shows the retained value", dom5 === "8000", dom5);
  await gotoPhase(1); await setParam("supply.include", ["bee", "crowd"]); await settle(); // the snapshot note and its Restore button were removed from the UI
  pt("phase-1 value set back", (await sw("S.state.params['supply.include'].join()")) === "bee,crowd" && (await sw("S.state.params['plan.budget']")) === 8000, await sw("S.state.params['supply.include'].join()"));
  // scenarios
  const savePlan = (name) => b.evaluate(`(() => { const r = ${W}; if (r.querySelector('#sw-panel-plans').hidden) r.querySelector('[data-action="panel-plans"]').click(); r.querySelector('#sw-panel-plans input[type=text]').value = ${JSON.stringify(name)}; r.querySelector('#sw-panel-plans [data-action="save"]').click(); })()`);
  await savePlan("QA budget 8000"); await settle();
  await setParam("plan.budget", 3000);
  await savePlan("QA budget 3000"); await settle();
  const scs = await sw("S.state.scenarios.map((s) => [s.id, s.name])");
  pt("saving two scenarios", scs.length === 2, JSON.stringify(scs));
  await b.evaluate(`(() => { const s = ${W}.querySelector('.sw-topbar select'); s.value = ${JSON.stringify(scs[0][0])}; s.dispatchEvent(new Event('change', { bubbles: true })); })()`); await settle();
  // Portion 2: deltas against the comparison are shown in Impact tile T1 (the KPI cards were replaced by six tiles)
  const cmpK = await sw("({ shown: (document.querySelector('#scenario-workspace [data-change-vs-comparison]') || { textContent: '' }).textContent })");
  pt("comparison against a saved scenario shows deltas", /Planned sites/.test(cmpK.shown) && /sites kept/.test(cmpK.shown), cmpK.shown);
  await setView("deltaSites", ["portfolio", "diff"]); await sw("S.map.fitAll()"); await b.sleep(400);
  const dstats = await sw("S.map.stats()");
  pt("map shows sites dropped vs the comparison", (dstats.dropped || 0) > 0, JSON.stringify(dstats));
  report.phaseTests.push({ test: "compare screenshot", ok: true, detail: await shot("P1_compare_saved_scenarios") });
  await b.evaluate(`(() => { const r = ${W}; if (r.querySelector('#sw-panel-plans').hidden) r.querySelector('[data-action="panel-plans"]').click(); })()`); await b.sleep(80);
  await b.evaluate(`[...${W}.querySelectorAll('#sw-panel-plans [data-action="load"]')][0].click()`); await settle();
  pt("loading a saved scenario restores its parameters", (await sw("S.state.params['plan.budget']")) === 8000, await sw("S.state.params['plan.budget']"));
  await setParam("demand.adoption", 1.25); await gotoPhase(3);
  await b.goto(URL0); await b.waitFor(`${W}?.dataset.ready === 'true'`, 90000); await b.sleep(400);
  const reloaded = await sw("({ a: S.state.params['demand.adoption'], b: S.state.params['plan.budget'], ph: S.state.phase, sc: S.state.scenarios.length, hist: S.state.history.length })");
  pt("selections, phase, scenarios and history persist across reload", reloaded.a === 1.25 && reloaded.b === 8000 && reloaded.ph === 3 && reloaded.sc === 2 && reloaded.hist > 0, JSON.stringify(reloaded));

  // ----------------------------------------------------------- UI audit
  const ui = report.uiAudit;
  await b.evaluate(`${W}.querySelector('.sw-map').scrollIntoView({ block: 'center' })`); await b.sleep(200);
  await setView("stateCar", ["portfolio"]); await sw("S.map.fitAll()"); await b.sleep(400);
  const site = await sw("S.state.out.planner.sites[0]");
  const pxy = await b.evaluate(`(() => { const r = ${W}, S = r.__sw, v = S.map.view(), c = r.querySelector('.sw-map canvas').getBoundingClientRect(); const R = 6371.0088, D = Math.PI / 180;
    return [c.left + (${site.lon} * D * R * Math.cos(15 * D) - v.cx) * v.s + c.width / 2, c.top + c.height / 2 - (${site.lat} * D * R - v.cy) * v.s]; })()`);
  await b.mouse("mouseMoved", pxy[0], pxy[1]); await b.sleep(150);
  ui.tooltip = await b.evaluate(`(() => { const t = ${W}.querySelector('.sw-tip'); return { visible: !t.hidden, text: t.textContent }; })()`);
  // viewport capture (no clip): a beyond-viewport clip re-lays out the page and drops the hover state
  writeFileSync(join(OUT, "U1_tooltip.png"), Buffer.from((await b.send("Page.captureScreenshot", { format: "png" })).data, "base64"));
  await b.click(pxy[0], pxy[1]); await b.sleep(150);
  ui.siteDetail = await b.evaluate(`${W}.querySelector('.sw-detail').textContent.slice(0, 300)`);
  await b.mouse("mouseMoved", pxy[0] + 40, pxy[1] + 40);
  const z0 = await sw("S.map.view().s");
  await b.evaluate(`${W}.querySelector('[data-zoom-in]').click()`); const z1 = await sw("S.map.view().s");
  await b.evaluate(`${W}.querySelector('[data-zoom-out]').click()`); await b.evaluate(`${W}.querySelector('[data-zoom-all]').click()`); await b.sleep(400);
  await b.send("Input.dispatchMouseEvent", { type: "mouseWheel", x: pxy[0], y: pxy[1], deltaX: 0, deltaY: -400 }); await b.sleep(100);
  const z2 = await sw("S.map.view().s");
  ui.zoom = { buttonZoomIn: z1 > z0, wheelZoom: z2 > z0 };
  ui.tabs = {};
  for (const t of ["sites", "units"]) {
    await b.evaluate(`${W}.querySelector('[data-sw-nav="${t === "sites" ? "portfolio" : "geography"}"]').click(); ${W}.querySelector('[data-tab="${t}"]').click()`); await b.sleep(400);
    ui.tabs[t] = await b.evaluate(`(() => { const body = ${W}.querySelector('.sw-tab-body'); return { rows: body.querySelectorAll('tbody tr').length, text: body.textContent.slice(0, 160) }; })()`);
    writeFileSync(join(OUT, `T_${t}.png`), await b.screenshot(await b.evaluate(`(() => { const r = ${W}.querySelector('.sw-tab-body').getBoundingClientRect(); return { x: r.left, y: r.top + scrollY, width: r.width, height: 640 }; })()`)));
  }
  for (const p of ["history", "plans"]) { // former tabs, now top-bar panels
    await b.evaluate(`(() => { const r = ${W}; if (r.querySelector('#sw-panel-${p}').hidden) r.querySelector('[data-action="panel-${p}"]').click(); })()`); await b.sleep(150);
    ui.tabs[p] = await b.evaluate(`(() => { const body = ${W}.querySelector('#sw-panel-${p}'); return { rows: body.querySelectorAll('tbody tr').length, text: body.textContent.slice(0, 160) }; })()`);
  }
  await b.evaluate(`(() => { const r = ${W}; for (const p of ['history', 'plans']) if (!r.querySelector('#sw-panel-' + p).hidden) r.querySelector('[data-action="panel-' + p + '"]').click(); })()`);
  { // S46 demand evidence: parameter table (16 rows) now in Evidence & Data; the four factor-set x fleet-basis runs are on demand in Advanced validation
    const params = await b.evaluate(`(() => { const t = [...document.querySelectorAll('[data-quality-host] table')].at(-1); return t ? t.querySelectorAll('tbody tr').length : 0; })()`);
    await b.evaluate(`(() => { const d = ${W}.querySelector('[data-advanced]'); if (!d.open) d.querySelector('summary').click(); })()`); await b.waitFor(`${W}.querySelector('.sw-adv-run')`, 15000);
    await b.evaluate(`${W}.querySelector('[data-action="compare-demand-factor-sets-and-fleet-bases"]').click()`); await b.waitFor(`${W}.querySelector('[data-action="compare-demand-factor-sets-and-fleet-bases"]').parentElement.querySelector('table')`, 30000);
    const combos = await b.evaluate(`${W}.querySelector('[data-action="compare-demand-factor-sets-and-fleet-bases"]').parentElement.querySelectorAll('tbody tr').length`);
    report.uiAudit.demandEvidence = { found: params > 0, params, combos };
    const ok = params === 16 && combos === 4;
    report.phaseTests.push({ test: "S46 demand evidence in Evidence & Data and the four factor-set x fleet-basis runs on demand", ok, detail: JSON.stringify(report.uiAudit.demandEvidence) });
    console.log(`${ok ? "PASS" : "FAIL"} phase: S46 demand evidence section ${JSON.stringify(report.uiAudit.demandEvidence)}`);
  }
  { // capacity model: five measures (2 families) live, both models on demand (2), study formulations (10, static), LEV warning
    await b.evaluate(`${W}.querySelector('[data-action="compare-capacity-models"]').click()`); await b.waitFor(`${W}.querySelector('[data-action="compare-capacity-models"]').parentElement.querySelector('table')`, 30000);
    await b.waitFor(`[...${W}.querySelectorAll('[data-advanced] h5')].some((x) => x.textContent.startsWith('Capacity formulations tested'))`, 15000);
    const cm = await b.evaluate(`(() => { const h = [...${W}.querySelectorAll('[data-advanced] h5')]; const a = h.find((x) => x.textContent.startsWith('Capacity model: five measures')), s = h.find((x) => x.textContent.startsWith('Capacity formulations tested'));
      const rows = (el) => { let n = el; while (n && n.tagName !== 'TABLE' && !n.querySelector?.('table')) n = n.nextElementSibling; const t = n && (n.tagName === 'TABLE' ? n : n.querySelector('table')); return t ? t.querySelectorAll('tbody tr').length : 0; };
      const warn = [...${W}.querySelectorAll('.sw-capacity .sw-warn')].map((x) => x.textContent).join('');
      return { found: !!a && !!s, measures: a ? rows(a) : 0, models: ${W}.querySelector('[data-action="compare-capacity-models"]').parentElement.querySelectorAll('tbody tr').length, formulations: s ? rows(s) : 0, levWarning: warn.startsWith('Light EV: demand exceeds') }; })()`);
    report.uiAudit.capacityModel = cm;
    const ok = cm.found && cm.measures === 2 && cm.models === 2 && cm.formulations === 10 && cm.levWarning;
    report.phaseTests.push({ test: "advanced validation shows the capacity model measures, both models (on demand), the tested formulations and the LEV infeasibility warning", ok, detail: JSON.stringify(cm) });
    console.log(`${ok ? "PASS" : "FAIL"} phase: capacity model section ${JSON.stringify(cm)}`);
  }
  await b.evaluate(`${W}.querySelector('[data-action="run-one-at-a-time-sensitivity"]').click()`); await b.waitFor(`${W}.querySelector('[data-action="run-one-at-a-time-sensitivity"]').parentElement.querySelector('table')`, 60000);
  ui.sensitivityRows = await b.evaluate(`${W}.querySelector('[data-action="run-one-at-a-time-sensitivity"]').parentElement.querySelectorAll('tbody tr').length`);
  await b.evaluate(`${W}.querySelector('[data-advanced] summary').click()`);
  ui.geojson = await sw("(() => { const g = S.scenarioGeoJSON(); return { features: g.features.length, sites: g.features.filter((f) => f.properties.layer === 'planned_site').length, units: g.features.filter((f) => f.properties.layer === 'district_unit').length, portfolio: S.state.out.planner.sites.length }; })()");
  ui.registerTab = { shownToOfficers: await b.evaluate(`!!${W}.querySelector('[data-tab="register"]')`), internalEntries: REGISTER.length }; // internal documentation since Portion 1
  // every phase: each control has an accessible name; no horizontal overflow in the side panels
  ui.controls = [];
  for (let n = 1; n <= 5; n++) {
    await gotoPhase(n);
    ui.controls.push(await b.evaluate(`(() => { const r = ${W}; const ctl = [...r.querySelectorAll('.sw-phase-panel input, .sw-phase-panel select, .sw-phase-panel button')];
      const unnamed = ctl.filter((e) => !(e.labels && e.labels.length) && !e.getAttribute('aria-label') && !e.textContent.trim() && !e.closest('label')).map((e) => e.outerHTML.slice(0, 80));
      const over = [...r.querySelectorAll('.sw-left *, .sw-right *')].filter((e) => e.scrollWidth > e.clientWidth + 2 && getComputedStyle(e).overflowX === 'visible' && e.clientWidth > 0).map((e) => e.className || e.tagName).slice(0, 5);
      return { phase: ${n}, controls: ctl.length, unnamed, overflow: over }; })()`));
    writeFileSync(join(OUT, `F${n}_phase_panel.png`), await b.screenshot(await b.evaluate(`(() => { const r = ${W}.querySelector('.sw-left').getBoundingClientRect(); return { x: r.left, y: r.top + scrollY, width: r.width, height: r.height }; })()`)));
  }
  await b.evaluate(`(() => { const x = ${W}.querySelector('[data-action="reset"]'); x.click(); x.click(); })()`); await settle();
  ui.resetSingleClickIsSafe = await (async () => { await setParam("plan.budget", 6000); await b.evaluate(`${W}.querySelector('[data-action="reset"]').click()`); await b.sleep(200);
    const kept = (await sw("S.state.params['plan.budget']")) === 6000; await b.evaluate(`${W}.querySelector('[data-action="reset"]').click()`); await settle(); return kept && (await sw("S.state.params['plan.budget']")) === 5000; })();
  // responsive layouts
  for (const [w, h] of [[1280, 900], [1024, 900], [800, 1000], [390, 844]]) {
    await b.send("Emulation.setDeviceMetricsOverride", { width: w, height: h, deviceScaleFactor: 1, mobile: w < 500 }); await b.sleep(500);
    const r = await b.evaluate(`({ pageOverflow: document.documentElement.scrollWidth - innerWidth, mapHeight: ${W}.querySelector('.sw-map').getBoundingClientRect().height, gridCols: getComputedStyle(${W}.querySelector('.sw-grid')).gridTemplateColumns })`);
    await b.evaluate(`${W}.scrollIntoView()`); await b.sleep(200);
    const file = `R_${w}.png`;
    writeFileSync(join(OUT, file), await b.screenshot({ x: 0, y: await b.evaluate(`${W}.getBoundingClientRect().top + scrollY`), width: w, height: Math.min(2200, await b.evaluate(`${W}.getBoundingClientRect().height`)) }));
    report.responsive.push({ width: w, ...r, screenshot: file, ok: r.pageOverflow <= 0 && r.mapHeight > 300 });
  }
  report.errors = b.errors.filter((e) => !KNOWN_PREEXISTING.some((r) => r.test(e)));
  report.preexistingErrors = [...new Set(b.errors.filter((e) => KNOWN_PREEXISTING.some((r) => r.test(e))))];
} finally {
  await b.close(); srv.kill();
}
// register coverage: every control parameter exercised; outputs/readonly/blocked accounted for
report.registerCoverage = REGISTER.map(([id, name, kind, where]) => ({ id, name, kind, where, exercised: kind === "control" ? !!report.paramsExercised[where] : kind === "blocked" ? "shown as unavailable" : "displayed" }));
report.summary = {
  configurations: report.configs.length, configurationsPassed: report.configs.filter((c) => c.passed).length,
  checks: report.configs.reduce((t, c) => t + c.checks.length, 0), checksPassed: report.configs.reduce((t, c) => t + c.checks.filter((x) => x.ok).length, 0),
  phaseTests: report.phaseTests.length, phaseTestsPassed: report.phaseTests.filter((t) => t.ok).length,
  controlParamsExercised: Object.keys(report.paramsExercised).length,
  registerControlsNotExercised: report.registerCoverage.filter((r) => r.kind === "control" && !r.exercised).map((r) => r.id),
  responsiveOk: report.responsive.every((r) => r.ok), consoleErrors: report.errors.length,
};
report.finished = new Date().toISOString();
writeFileSync(join(OUT, "qa_report.json"), JSON.stringify(report, null, 1));
console.log(JSON.stringify(report.summary, null, 1));
console.log("ui audit", JSON.stringify(report.uiAudit).slice(0, 1500));
console.log("responsive", JSON.stringify(report.responsive));
