// Phase 4 group "Operator economics (illustrative)". Integrates the former stand-alone Preliminary Financial Scenarios
// calculator into the Scenario Workspace: CAPEX, subsidy and operator contribution come from the engine's PM E-DRIVE
// costs node and the live portfolio; tariffs, presets and the arithmetic come from outputs/financial_model/scenario_model.json.
// Outputs are illustrative operating arithmetic, not forecasts, profitability findings or bankable estimates.
import { dbFetch } from "../data-store.js";
export const MODEL_URL = "/outputs/financial_model/scenario_model.json";

// Unchanged arithmetic of the former calculator (src/modules/financial-model.js, calculate): verified equal in tests.
export function calculate(config, common, scenario) {
  const entries = { ...config, ...common, ...scenario };
  const requiredKeys = ["rated_power_kw", "hardware_cost_inr", "civil_installation_cost_inr", "connection_upgrade_cost_inr", "operating_days_per_year", "annual_land_lease_inr", "annual_software_cost_inr", "annual_maintenance_rate_of_hardware", "utilisation_rate", "capital_cost_multiplier", "electricity_purchase_tariff_inr_per_kwh", "charging_tariff_inr_per_kwh"];
  const missing = requiredKeys.filter((key) => entries[key] === null || entries[key] === undefined || !Number.isFinite(entries[key]));
  if (missing.length) return { status: "incomplete", missing };
  const { rated_power_kw: power, hardware_cost_inr: hardwareBase, civil_installation_cost_inr: civilBase, connection_upgrade_cost_inr: connectionBase,
    operating_days_per_year: days, annual_land_lease_inr: lease, annual_software_cost_inr: software,
    annual_maintenance_rate_of_hardware: maintenanceRate, utilisation_rate: utilisation, capital_cost_multiplier: multiplier,
    electricity_purchase_tariff_inr_per_kwh: purchase, charging_tariff_inr_per_kwh: sale } = entries;
  if (power <= 0 || days < 0 || days > 366 || utilisation < 0 || utilisation > 1 || [hardwareBase, civilBase, connectionBase, lease, software, maintenanceRate, multiplier, purchase, sale].some((value) => value < 0)) return { status: "invalid", missing: [] };
  const hardware = hardwareBase * multiplier;
  const civil = civilBase * multiplier;
  const connection = connectionBase * multiplier;
  const capex = hardware + civil + connection;
  const energy = power * 24 * days * utilisation;
  const revenue = energy * sale;
  const electricity = energy * purchase;
  const maintenance = hardware * maintenanceRate;
  const fixedCharge = (Number.isFinite(entries.fixed_charge_inr_per_kw_month) ? entries.fixed_charge_inr_per_kw_month : 0) * power * 12;
  const opex = electricity + fixedCharge + maintenance + lease + software;
  const margin = revenue - opex;
  const spread = sale - purchase;
  const maxEnergy = power * 24 * days;
  const breakEven = spread > 0 && maxEnergy > 0 ? (maintenance + lease + software + fixedCharge) / (maxEnergy * spread) : null;
  return { status: "ok", metrics: { capex, hardware, civil, connection, energy, revenue, electricity, fixedCharge, maintenance, lease, software, opex, margin, payback: margin > 0 ? capex / margin : null, breakEven } };
}

export const ECON_DEFAULT = { preset: "base", utilBasis: "preset", utilManual: 0.05, tariff: null, purchase: null, days: null, lease: null, software: null, maint: null, civil: 0 };
let modelPromise = null;
export function loadModel() { if (!modelPromise) modelPromise = dbFetch(MODEL_URL).then((r) => (r.ok ? r.json() : null)).catch(() => null); return modelPromise; }

const LAKH = 1e5;
// Inputs resolved from the officer's choices; every value carries its nature for display.
export function resolveInputs(model, econ, out, cfg) {
  const sc = model.scenarios.find((s) => s.id === econ.preset) || model.scenarios.find((s) => s.id === "base");
  const cd = model.common_defaults;
  const cm = cfg.energy.capacity_model.observed_utilisation_24h;
  const carM = out.statewide.horizon.car.measures;
  const util = { preset: [sc.utilisation_rate, `${sc.label} preset (illustrative, unsourced)`],
    bescom: [cm.base, "BESCOM FY24 metered EV-tariff energy ÷ listed rated kW × 24 h (measured diagnostic, one ESCOM, one year)"],
    demand: [carM ? carM.uNameplate : null, "Engine car demand ÷ 24-h nameplate of listed car chargers at the horizon, statewide (modelled)"],
    unit: [null, "Engine car demand ÷ 24-h nameplate of listed car chargers in each site's district unit (modelled)"],
    manual: [econ.utilManual, "Entered by the officer (assumption)"] }[econ.utilBasis] || [sc.utilisation_rate, "preset"];
  const pick = (v, d) => (v === null || v === undefined || v === "" ? d : +v);
  return {
    scenario: sc, util: util[0], utilNote: util[1],
    common: { operating_days_per_year: pick(econ.days, cd.operating_days_per_year), annual_land_lease_inr: pick(econ.lease, cd.annual_land_lease_inr), annual_software_cost_inr: pick(econ.software, cd.annual_software_cost_inr),
      annual_maintenance_rate_of_hardware: pick(econ.maint, cd.annual_maintenance_rate_of_hardware), fixed_charge_inr_per_kw_month: cd.fixed_charge_inr_per_kw_month },
    tariff: pick(econ.tariff, sc.charging_tariff_inr_per_kwh), purchase: pick(econ.purchase, sc.electricity_purchase_tariff_inr_per_kwh), multiplier: sc.capital_cost_multiplier,
  };
}
// One engine site (BESCOM configuration: CCS-II + LEV guns; out.costs.connected kW) of a PM E-DRIVE category.
export function siteEconomics(inp, costs, cat, util, civilLakh = 0) {
  const per = costs.per[cat];
  const config = { rated_power_kw: costs.connected, hardware_cost_inr: per.evseIncl * LAKH, civil_installation_cost_inr: civilLakh * LAKH, connection_upgrade_cost_inr: per.upstream * LAKH };
  const r = calculate(config, inp.common, { utilisation_rate: util, capital_cost_multiplier: inp.multiplier, electricity_purchase_tariff_inr_per_kwh: inp.purchase, charging_tariff_inr_per_kwh: inp.tariff });
  if (r.status !== "ok") return r;
  const publicInr = per.public * LAKH, operatorCapex = Math.max(0, r.metrics.capex - publicInr); // cost overruns (multiplier > 1) fall on the operator
  return { ...r, publicInr, operatorCapex, operatorPayback: r.metrics.margin > 0 ? operatorCapex / r.metrics.margin : null };
}
// Portfolio summary by category; under the "unit" basis each site uses its district unit's demand-implied utilisation.
export function portfolioEconomics(inp, out, econ, civilLakh = 0) {
  const rows = out.shortage.rows, res = { A: [], B: [], C: [] };
  const sites = out.planner.sites.filter((s) => s.intervention !== "upgrade"); // the calculator costs a new site, not an upgrade
  let viable = 0, assessed = 0;
  for (const s of sites) {
    let u = inp.util;
    if (econ.utilBasis === "unit") { const r = s.unit >= 0 ? rows[s.unit] : null; u = r && r.measures ? r.measures.car.uNameplate : null; }
    if (u === null || u === undefined || !Number.isFinite(u)) continue;
    const e = siteEconomics(inp, out.costs, s.category, Math.min(1, u), civilLakh); if (e.status !== "ok") continue;
    assessed++; if (e.metrics.margin > 0) viable++;
    res[s.category].push(e);
  }
  return { byCat: res, viable, assessed, total: sites.length };
}
