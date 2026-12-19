#!/usr/bin/env python3
"""Build illustrative charger scenario defaults and transparent calculations.

The project contains no verified local charger cost, tariff, lease, or
utilisation data. Every numeric default below is explicitly illustrative,
editable, and unsuitable as a bankable estimate.

Run from project root: python3 src/financial_model/build_financial_model.py
"""

from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]

ILLUSTRATIVE_SOURCE = "Not sourced in this project; editable placeholder for calculator demonstration only."
KERC_EV_TARIFF_SOURCE = ("KERC Tariff Order 2025 (ESCOMs, 27-03-2025), Tariff Schedule LT-6(c)/HT: Electric Vehicle Charging Stations / "
                         "Battery Swapping Stations, FY2025-26 to FY2027-28: energy 450 paise/kWh; LT fixed Rs 70/kW/month of sanctioned load; "
                         "HT demand Rs 200/kVA/month of billing demand (data/raw/S47_kerc_tariff_order_2025_escoms_2025-03-27.pdf).")
# Previous illustrative purchase tariffs (unsourced), kept for comparison.
PREVIOUS_PURCHASE_TARIFF_INR_PER_KWH = {"conservative": 10.0, "base": 9.0, "optimistic": 8.0}

CONFIGURATIONS = {
    "ac_2port": {
        "id": "ac_2port",
        "name": "AC · 2 × 7.4 kW ports",
        "charger_ports": [{"type": "AC", "count": 2, "rated_kw_each": 7.4}],
        "rated_power_kw": 14.8,
        "hardware_cost_inr": 350_000,
        "civil_installation_cost_inr": 200_000,
        "connection_upgrade_cost_inr": 250_000,
        "assumption_class": "illustrative_user_editable",
        "source": ILLUSTRATIVE_SOURCE,
    },
    "dc_1port": {
        "id": "dc_1port",
        "name": "DC · 1 × 60 kW port",
        "charger_ports": [{"type": "DC", "count": 1, "rated_kw_each": 60.0}],
        "rated_power_kw": 60.0,
        "hardware_cost_inr": 2_500_000,
        "civil_installation_cost_inr": 500_000,
        "connection_upgrade_cost_inr": 1_500_000,
        "assumption_class": "illustrative_user_editable",
        "source": ILLUSTRATIVE_SOURCE,
    },
    "mixed_ac_dc": {
        "id": "mixed_ac_dc",
        "name": "Mixed · 2 × 7.4 kW AC + 1 × 60 kW DC",
        "charger_ports": [
            {"type": "AC", "count": 2, "rated_kw_each": 7.4},
            {"type": "DC", "count": 1, "rated_kw_each": 60.0},
        ],
        "rated_power_kw": 74.8,
        "hardware_cost_inr": 2_850_000,
        "civil_installation_cost_inr": 700_000,
        "connection_upgrade_cost_inr": 1_750_000,
        "assumption_class": "illustrative_user_editable",
        "source": ILLUSTRATIVE_SOURCE,
    },
}

COMMON_DEFAULTS = {
    "operating_days_per_year": 330,
    "annual_land_lease_inr": 300_000,
    "annual_software_cost_inr": 60_000,
    "annual_maintenance_rate_of_hardware": 0.05,
    "fixed_charge_inr_per_kw_month": 70.0,
    "fixed_charge_basis": "officially_reported: KERC LT-6(c) fixed charge per kW of sanctioned load per month, applied to the configuration's rated kW as sanctioned load (LT supply). HT sites pay Rs 200/kVA/month of billing demand instead (not modelled).",
    "assumption_class": "illustrative_user_editable",
    "source": ILLUSTRATIVE_SOURCE,
}

SCENARIOS = [
    {
        "id": "conservative",
        "label": "Conservative",
        "utilisation_rate": 0.08,
        "capital_cost_multiplier": 1.25,
        "electricity_purchase_tariff_inr_per_kwh": 4.5,
        "electricity_purchase_tariff_source": KERC_EV_TARIFF_SOURCE,
        "charging_tariff_inr_per_kwh": 15.0,
        "assumption_class": "illustrative_scenario",
        "source": ILLUSTRATIVE_SOURCE,
    },
    {
        "id": "base",
        "label": "Base",
        "utilisation_rate": 0.16,
        "capital_cost_multiplier": 1.0,
        "electricity_purchase_tariff_inr_per_kwh": 4.5,
        "electricity_purchase_tariff_source": KERC_EV_TARIFF_SOURCE,
        "charging_tariff_inr_per_kwh": 17.0,
        "assumption_class": "illustrative_scenario",
        "source": ILLUSTRATIVE_SOURCE,
    },
    {
        "id": "optimistic",
        "label": "Optimistic",
        "utilisation_rate": 0.24,
        "capital_cost_multiplier": 0.9,
        "electricity_purchase_tariff_inr_per_kwh": 4.5,
        "electricity_purchase_tariff_source": KERC_EV_TARIFF_SOURCE,
        "charging_tariff_inr_per_kwh": 19.0,
        "assumption_class": "illustrative_scenario",
        "source": ILLUSTRATIVE_SOURCE,
    },
]

SENSITIVITY = {
    "utilisation_rates": [0.05, 0.10, 0.15, 0.20, 0.25, 0.30],
    "capital_cost_multipliers": [0.8, 0.9, 1.0, 1.1, 1.2],
    "electricity_purchase_tariff_multipliers": [0.8, 0.9, 1.0, 1.1, 1.2],
    "charging_tariff_multipliers": [0.8, 0.9, 1.0, 1.1, 1.2],
}

FORMULAS = {
    "hardware_capex": "Configuration hardware cost × scenario capital cost multiplier.",
    "initial_capex": "(Hardware + civil/installation + connection/upgrade cost) × scenario capital cost multiplier.",
    "annual_energy_kwh": "Total assumed rated kW × 24 hours/day × operating days/year × utilisation rate.",
    "annual_revenue_inr": "Annual energy delivered × charging tariff per kWh.",
    "annual_electricity_cost_inr": "Annual energy delivered × electricity purchase tariff per kWh.",
    "annual_maintenance_inr": "Scenario-adjusted hardware CAPEX × annual maintenance rate.",
    "annual_electricity_fixed_charge_inr": "Fixed charge per kW per month × rated kW (as sanctioned load) × 12 (KERC LT-6(c)).",
    "annual_opex_inr": "Electricity energy cost + electricity fixed charge + maintenance + software + annual land lease.",
    "annual_operating_margin_inr": "Gross charging revenue − annual OPEX.",
    "simple_payback_years": "Initial CAPEX / annual operating margin, only when annual operating margin is positive.",
    "break_even_utilisation_rate": "(Annual lease + software + maintenance + fixed charge) / (rated kW × 24 × operating days × (charging tariff − purchase tariff)); null if tariff spread is nonpositive.",
}

EXCLUSIONS = [
    "Taxes, GST treatment and tax credits.",
    "Financing, interest, depreciation, working capital and discount rate.",
    "HT demand charges (Rs 200/kVA/month), depot time-of-day rates, payment fees, downtime, queues and billing losses.",
    "Grid feasibility, connection quotations, upstream upgrades beyond the editable placeholder, and permitting delays.",
    "Land acquisition; the illustrative annual lease placeholder is not a local quote.",
    "Charger replacement, residual value, project lifecycle degradation and maintenance contract quotations.",
    "Any Karnataka-specific validation of charger configuration, cost, tariff, utilisation or revenue assumptions.",
]


def _num(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _round(value: float | None, digits: int = 2) -> float | None:
    return None if value is None else round(float(value), digits)


def calculate_scenario(configuration: dict[str, Any], common: dict[str, Any], scenario: dict[str, Any]) -> dict[str, Any]:
    """Calculate one scenario. Missing inputs yield null outputs, never zero fills."""
    required = {
        "rated_power_kw": configuration.get("rated_power_kw"),
        "hardware_cost_inr": configuration.get("hardware_cost_inr"),
        "civil_installation_cost_inr": configuration.get("civil_installation_cost_inr"),
        "connection_upgrade_cost_inr": configuration.get("connection_upgrade_cost_inr"),
        "operating_days_per_year": common.get("operating_days_per_year"),
        "annual_land_lease_inr": common.get("annual_land_lease_inr"),
        "annual_software_cost_inr": common.get("annual_software_cost_inr"),
        "annual_maintenance_rate_of_hardware": common.get("annual_maintenance_rate_of_hardware"),
        "utilisation_rate": scenario.get("utilisation_rate"),
        "capital_cost_multiplier": scenario.get("capital_cost_multiplier"),
        "electricity_purchase_tariff_inr_per_kwh": scenario.get("electricity_purchase_tariff_inr_per_kwh"),
        "charging_tariff_inr_per_kwh": scenario.get("charging_tariff_inr_per_kwh"),
    }
    missing = [name for name, value in required.items() if not _num(value)]
    if missing:
        return {
            "scenario_id": scenario.get("id"),
            "calculation_status": "incomplete_inputs",
            "missing_inputs": missing,
            "financial_metrics": None,
        }
    if not (0 <= scenario["utilisation_rate"] <= 1):
        return {"scenario_id": scenario.get("id"), "calculation_status": "invalid_utilisation", "missing_inputs": [], "financial_metrics": None}
    if configuration["rated_power_kw"] <= 0 or common["operating_days_per_year"] < 0 or common["operating_days_per_year"] > 366:
        return {"scenario_id": scenario.get("id"), "calculation_status": "invalid_configuration", "missing_inputs": [], "financial_metrics": None}
    if any(value < 0 for name, value in required.items() if name not in {"utilisation_rate"}):
        return {"scenario_id": scenario.get("id"), "calculation_status": "invalid_negative_input", "missing_inputs": [], "financial_metrics": None}

    multiplier = scenario["capital_cost_multiplier"]
    hardware = configuration["hardware_cost_inr"] * multiplier
    civil = configuration["civil_installation_cost_inr"] * multiplier
    connection = configuration["connection_upgrade_cost_inr"] * multiplier
    capex = hardware + civil + connection
    energy_kwh = (
        configuration["rated_power_kw"]
        * 24
        * common["operating_days_per_year"]
        * scenario["utilisation_rate"]
    )
    revenue = energy_kwh * scenario["charging_tariff_inr_per_kwh"]
    electricity = energy_kwh * scenario["electricity_purchase_tariff_inr_per_kwh"]
    maintenance = hardware * common["annual_maintenance_rate_of_hardware"]
    lease = common["annual_land_lease_inr"]
    software = common["annual_software_cost_inr"]
    fixed_charge = common.get("fixed_charge_inr_per_kw_month", 0.0) * configuration["rated_power_kw"] * 12
    opex = electricity + fixed_charge + maintenance + lease + software
    margin = revenue - opex
    spread = scenario["charging_tariff_inr_per_kwh"] - scenario["electricity_purchase_tariff_inr_per_kwh"]
    fixed_opex = maintenance + lease + software + fixed_charge
    max_annual_energy = configuration["rated_power_kw"] * 24 * common["operating_days_per_year"]
    break_even = (fixed_opex / (max_annual_energy * spread)) if spread > 0 and max_annual_energy > 0 else None
    payback = capex / margin if margin > 0 else None
    return {
        "scenario_id": scenario.get("id"),
        "calculation_status": "illustrative_only_not_bankable",
        "missing_inputs": [],
        "financial_metrics": {
            "rated_power_kw_assumed": _round(configuration["rated_power_kw"]),
            "initial_capex_inr": _round(capex),
            "capex_breakdown_inr": {
                "hardware": _round(hardware),
                "civil_installation": _round(civil),
                "connection_upgrade": _round(connection),
            },
            "annual_energy_delivered_kwh": _round(energy_kwh),
            "annual_revenue_inr": _round(revenue),
            "annual_opex_inr": _round(opex),
            "annual_opex_breakdown_inr": {
                "electricity_purchase": _round(electricity),
                "electricity_fixed_charge": _round(fixed_charge),
                "maintenance": _round(maintenance),
                "software": _round(software),
                "land_lease": _round(lease),
            },
            "annual_operating_margin_inr": _round(margin),
            "simple_payback_years": _round(payback),
            "payback_status": "calculated from positive illustrative operating margin" if payback is not None else "not calculated: annual operating margin is not positive",
            "break_even_utilisation_rate_before_capex": _round(break_even, 6),
            "break_even_status": "operating break-even before CAPEX" if break_even is not None else "not calculated: tariff spread or annual energy capacity is nonpositive",
            "utilisation_rate_assumed": scenario["utilisation_rate"],
            "electricity_purchase_tariff_inr_per_kwh_assumed": scenario["electricity_purchase_tariff_inr_per_kwh"],
            "charging_tariff_inr_per_kwh_assumed": scenario["charging_tariff_inr_per_kwh"],
            "capital_cost_multiplier_assumed": multiplier,
        },
        "interpretation": "Illustrative arithmetic under editable assumptions only; not a forecast, profitability finding, commercial-viability claim, or bankable estimate.",
    }


def _sensitivity(configuration: dict[str, Any], common: dict[str, Any], scenario: dict[str, Any]) -> dict[str, Any]:
    def run(**overrides):
        return calculate_scenario(configuration, common, {**scenario, **overrides})["financial_metrics"]

    return {
        "scenario_id": scenario["id"],
        "utilisation": [
            {"utilisation_rate": rate, "annual_operating_margin_inr": run(utilisation_rate=rate)["annual_operating_margin_inr"], "simple_payback_years": run(utilisation_rate=rate)["simple_payback_years"]}
            for rate in SENSITIVITY["utilisation_rates"]
        ],
        "capital_cost_multiplier": [
            {"multiplier": factor, "annual_operating_margin_inr": run(capital_cost_multiplier=scenario["capital_cost_multiplier"] * factor)["annual_operating_margin_inr"], "simple_payback_years": run(capital_cost_multiplier=scenario["capital_cost_multiplier"] * factor)["simple_payback_years"]}
            for factor in SENSITIVITY["capital_cost_multipliers"]
        ],
        "electricity_purchase_tariff": [
            {"multiplier": factor, "annual_operating_margin_inr": run(electricity_purchase_tariff_inr_per_kwh=scenario["electricity_purchase_tariff_inr_per_kwh"] * factor)["annual_operating_margin_inr"], "simple_payback_years": run(electricity_purchase_tariff_inr_per_kwh=scenario["electricity_purchase_tariff_inr_per_kwh"] * factor)["simple_payback_years"]}
            for factor in SENSITIVITY["electricity_purchase_tariff_multipliers"]
        ],
        "charging_tariff": [
            {"multiplier": factor, "annual_operating_margin_inr": run(charging_tariff_inr_per_kwh=scenario["charging_tariff_inr_per_kwh"] * factor)["annual_operating_margin_inr"], "simple_payback_years": run(charging_tariff_inr_per_kwh=scenario["charging_tariff_inr_per_kwh"] * factor)["simple_payback_years"]}
            for factor in SENSITIVITY["charging_tariff_multipliers"]
        ],
    }


def build_model_payload() -> dict[str, Any]:
    results = {}
    sensitivities = {}
    for config_id, configuration in CONFIGURATIONS.items():
        results[config_id] = {
            scenario["id"]: calculate_scenario(configuration, COMMON_DEFAULTS, scenario)
            for scenario in SCENARIOS
        }
        sensitivities[config_id] = {
            scenario["id"]: _sensitivity(configuration, COMMON_DEFAULTS, scenario)
            for scenario in SCENARIOS
        }
    input_register = []
    for config in CONFIGURATIONS.values():
        for key in ("rated_power_kw", "hardware_cost_inr", "civil_installation_cost_inr", "connection_upgrade_cost_inr"):
            input_register.append({"configuration_id": config["id"], "input": key, "value": config[key], "unit": "kW" if key == "rated_power_kw" else "INR", "classification": config["assumption_class"], "source_reference": config["source"], "source_date": None, "geography": None})
    for key, value in COMMON_DEFAULTS.items():
        if key in ("source", "assumption_class", "fixed_charge_basis"):
            continue
        if key == "fixed_charge_inr_per_kw_month":
            input_register.append({"configuration_id": None, "input": key, "value": value, "unit": "INR/kW/month", "classification": "officially_reported", "source_reference": KERC_EV_TARIFF_SOURCE, "source_date": "2025-03-27", "geography": "Karnataka (all ESCOMs)"})
            continue
        input_register.append({"configuration_id": None, "input": key, "value": value, "unit": "days/year" if key == "operating_days_per_year" else "rate" if "rate" in key else "INR/year", "classification": COMMON_DEFAULTS["assumption_class"], "source_reference": COMMON_DEFAULTS["source"], "source_date": None, "geography": None})
    for scenario in SCENARIOS:
        for key in ("utilisation_rate", "capital_cost_multiplier", "electricity_purchase_tariff_inr_per_kwh", "charging_tariff_inr_per_kwh"):
            unit = "fraction" if key == "utilisation_rate" else "multiplier" if key == "capital_cost_multiplier" else "INR/kWh"
            tariff = key == "electricity_purchase_tariff_inr_per_kwh"
            input_register.append({"configuration_id": None, "scenario_id": scenario["id"], "input": key, "value": scenario[key], "unit": unit,
                                   "classification": "officially_reported" if tariff else scenario["assumption_class"],
                                   "source_reference": KERC_EV_TARIFF_SOURCE if tariff else scenario["source"],
                                   "source_date": "2025-03-27" if tariff else None, "geography": "Karnataka (all ESCOMs)" if tariff else None})
    return {
        "schema_version": 1,
        "model_status": "illustrative_only_not_bankable",
        "warning": "Only the electricity tariff (KERC LT-6(c)/HT EV charging schedule) is sourced; no verified local cost, utilisation or site inputs are available in the project. Every numeric default is illustrative and editable. Do not treat results as a forecast, market quote, profitability finding, or bankable estimate.",
        "currency": "INR",
        "default_configuration_id": "mixed_ac_dc",
        "configurations": CONFIGURATIONS,
        "common_defaults": COMMON_DEFAULTS,
        "scenarios": SCENARIOS,
        "tariff_evidence": {"source": KERC_EV_TARIFF_SOURCE, "status": "officially_reported regulated tariff (not a negotiated price)",
                            "previous_purchase_tariff_inr_per_kwh": PREVIOUS_PURCHASE_TARIFF_INR_PER_KWH,
                            "previous_basis": "illustrative, unsourced; no fixed charge"},
        "input_register": input_register,
        "formula_definitions": FORMULAS,
        "exclusions": EXCLUSIONS,
        "scenario_results_by_configuration": results,
        "sensitivity_by_configuration_and_scenario": sensitivities,
        "sensitivity_factor_sets": SENSITIVITY,
        "revenue_definition": "Gross charging revenue before any excluded fees, taxes, financing or loss adjustments.",
        "operating_margin_definition": "Revenue minus modeled OPEX only; not net income or profitability.",
        "break_even_definition": "Operating utilisation at which modeled annual revenue covers electricity purchase, maintenance, software and land lease, before CAPEX/financing/taxes.",
    }


def serialize(payload: dict[str, Any]) -> bytes:
    return (json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode("utf-8")


def write_new(path: Path, data: bytes) -> str:
    if path.exists():
        if path.read_bytes() == data:
            return "unchanged"
        raise FileExistsError(f"Refusing to overwrite different existing output: {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(data)
    return "created"


def build(out_dir: Path | None = None) -> dict[str, Any]:
    out_dir = out_dir or ROOT / "outputs/financial_model"
    payload = serialize(build_model_payload())
    result = {
        "status": write_new(out_dir / "scenario_model.json", payload),
        "bytes": len(payload),
        "sha256": hashlib.sha256(payload).hexdigest(),
    }
    return {"scenario_model.json": result}


if __name__ == "__main__":
    result = build()["scenario_model.json"]
    print(f"{result['status']:9s} outputs/financial_model/scenario_model.json sha256={result['sha256']} bytes={result['bytes']}")
