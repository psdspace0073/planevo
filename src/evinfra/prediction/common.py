"""Shared helpers: paths, configuration, hashing, readers and guarded deterministic writers."""

from __future__ import annotations

import csv
import hashlib
import json
import logging
import math
from collections.abc import Iterable
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[3]
CONFIG_PATH = ROOT / "configs" / "prediction_engine.json"
OUT_DIR = ROOT / "outputs" / "prediction"

# Status vocabulary carried by every value the engine publishes.
OBSERVED = "observed"
DERIVED = "derived"
MODELLED = "modelled"
ASSUMPTION = "assumption"
SCENARIO = "scenario_unvalidated"
LONG_HORIZON_LABEL = ("Private-car and e-auto forecasts beyond 12 months, and every result derived from them, are provisional: "
                      "independent validation is pending.")
STATUSES = (OBSERVED, DERIVED, MODELLED, ASSUMPTION, SCENARIO)

# Field names that must never appear in any engine output (no source supports them).
FORBIDDEN_FIELDS = ("operational_status_confirmed", "uptime", "utilisation_observed", "is_operational")

log = logging.getLogger("evinfra.prediction")


class EngineError(RuntimeError):
    """A clear, user-facing failure of one pipeline stage."""


def setup_logging(level: int = logging.INFO) -> None:
    if not log.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s", "%H:%M:%S"))
        log.addHandler(handler)
    log.setLevel(level)


def load_config(path: Path = CONFIG_PATH) -> dict[str, Any]:
    if not path.exists():
        raise EngineError(f"Configuration file not found: {path}")
    with open(path, encoding="utf-8") as f:
        return apply_parameter_set(json.load(f))


DEMAND_FACTORS = ("km_per_day", "kwh_per_km", "public_share")


def apply_parameter_set(cfg: dict[str, Any]) -> dict[str, Any]:
    """energy.parameter_set = assumption swaps the S46 evidence values for the previous assumptions (comparison runs)."""
    e = cfg["energy"]
    choice = e["parameter_set"]["value"]
    if choice not in e["parameter_set"]["options"]:
        raise EngineError(f"energy.parameter_set {choice!r} not in {e['parameter_set']['options']}")
    if choice == "assumption":
        prev = e["previous_assumptions"]
        for k in DEMAND_FACTORS:
            e[k] = prev[k]
        hb = next(v for v in cfg["scenario_variables"] if v["id"] == "home_charging_blocked")
        hb["p_without_home"] = prev["p_without_home"]
    sset = e["supply_parameter_set"]["value"]
    if sset not in e["supply_parameter_set"]["options"]:
        raise EngineError(f"energy.supply_parameter_set {sset!r} not in {e['supply_parameter_set']['options']}")
    if sset == "assumption":  # supply values before S48: class kW and the previous availability range
        e["availability"] = e["previous_supply_assumptions"]["availability"]
        e["charger_kw_basis"] = {**e["charger_kw_basis"], "value": e["previous_supply_assumptions"]["charger_kw_basis"]}
    return cfg


def segment_items(cfg: dict) -> list[tuple[str, dict]]:
    """Configured vehicle segments (entries of cfg['segments'] that carry VAHAN classes)."""
    return [(k, v) for k, v in cfg["segments"].items() if isinstance(v, dict) and "classes" in v]


def resolve(rel: str, root: Path = ROOT) -> Path:
    return root / rel


def input_path(cfg: dict, key: str, root: Path = ROOT) -> Path:
    """Resolve an input; S20 falls back to the raw copy when data/reference is absent."""
    rel = cfg["inputs"].get(key)
    if rel is None:
        raise EngineError(f"Input key {key!r} is not configured")
    path = root / rel
    if not path.exists() and key == "S20":
        alt = root / cfg["inputs"]["S20_fallback"]
        if alt.exists():
            return alt
    if not path.exists():
        raise EngineError(
            f"Required input {key} is missing: {rel}. Rebuild it with the builder named in "
            "configs/source_register.csv or restore the source file; nothing is substituted."
        )
    return path


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def read_csv(path: Path) -> list[dict[str, str]]:
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def read_geojson_features(path: Path) -> list[dict]:
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    if data.get("type") != "FeatureCollection":
        raise EngineError(f"{path.name} is not a GeoJSON FeatureCollection")
    return data["features"]


def require_columns(rows: list[dict[str, str]], columns: Iterable[str], name: str) -> None:
    if not rows:
        raise EngineError(f"{name} has no rows")
    missing = [c for c in columns if c not in rows[0]]
    if missing:
        raise EngineError(f"{name} is missing required columns: {', '.join(missing)}")


def rnd(x: float | None, n: int = 4) -> float | None:
    """Round for stable JSON; keeps None and rejects NaN/inf."""
    if x is None:
        return None
    if isinstance(x, float) and (math.isnan(x) or math.isinf(x)):
        raise EngineError("NaN or infinite value reached an output")
    return round(float(x), n)


def lead_time(cfg: dict) -> dict[str, Any]:
    """Selected lead-time set (region_states.lead_time_months.basis_selected): low/base/high months plus its basis."""
    lt = cfg["region_states"]["lead_time_months"]
    return {"selected": lt["basis_selected"], **lt[lt["basis_selected"]]}


def tagged(value: Any, status: str, **extra: Any) -> dict[str, Any]:
    if status not in STATUSES:
        raise EngineError(f"Unknown status {status!r}")
    out = {"value": value, "status": status}
    out.update(extra)
    return out


def serialize(payload: Any) -> bytes:
    return (json.dumps(payload, ensure_ascii=False, indent=1, allow_nan=False) + "\n").encode("utf-8")


def write_output(path: Path, payload: Any, force: bool = False) -> str:
    """Write deterministic JSON. Refuse to replace a different existing file unless forced.

    Returns "written", "unchanged" or "replaced".
    """
    data = serialize(payload) if not isinstance(payload, bytes) else payload
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        if path.read_bytes() == data:
            return "unchanged"
        if not force:
            raise EngineError(
                f"{path.relative_to(ROOT) if path.is_relative_to(ROOT) else path} exists with "
                "different content; rerun with --force to replace engine outputs"
            )
        path.write_bytes(data)
        return "replaced"
    path.write_bytes(data)
    return "written"


def month_key(date_str: str) -> str:
    """'2024-09-30' -> '2024-09'."""
    return date_str[:7]


def month_add(ym: str, k: int) -> str:
    y, m = int(ym[:4]), int(ym[5:7])
    idx = y * 12 + (m - 1) + k
    return f"{idx // 12:04d}-{idx % 12 + 1:02d}"


def month_diff(a: str, b: str) -> int:
    """Months from a to b."""
    return (int(b[:4]) * 12 + int(b[5:7])) - (int(a[:4]) * 12 + int(a[5:7]))


def month_range(start: str, end: str) -> list[str]:
    return [month_add(start, i) for i in range(month_diff(start, end) + 1)]


def quantile(values: list[float], q: float) -> float:
    """Linear-interpolation quantile (type 7), matching common statistical software."""
    if not values:
        raise EngineError("quantile of empty list")
    s = sorted(values)
    pos = (len(s) - 1) * q
    lo = math.floor(pos)
    hi = math.ceil(pos)
    if lo == hi:
        return s[lo]
    return s[lo] + (s[hi] - s[lo]) * (pos - lo)


def spearman(a: list[float], b: list[float]) -> float | None:
    """Spearman rank correlation with average ranks for ties."""
    if len(a) != len(b) or len(a) < 3:
        return None

    def ranks(v: list[float]) -> list[float]:
        order = sorted(range(len(v)), key=lambda i: v[i])
        r = [0.0] * len(v)
        i = 0
        while i < len(order):
            j = i
            while j + 1 < len(order) and v[order[j + 1]] == v[order[i]]:
                j += 1
            avg = (i + j) / 2 + 1
            for k in range(i, j + 1):
                r[order[k]] = avg
            i = j + 1
        return r

    ra, rb = ranks(a), ranks(b)
    ma, mb = sum(ra) / len(ra), sum(rb) / len(rb)
    cov = sum((x - ma) * (y - mb) for x, y in zip(ra, rb))
    va = math.sqrt(sum((x - ma) ** 2 for x in ra))
    vb = math.sqrt(sum((y - mb) ** 2 for y in rb))
    if va == 0 or vb == 0:
        return None
    return cov / (va * vb)


def jaccard(a: set, b: set) -> float:
    if not a and not b:
        return 1.0
    return len(a & b) / len(a | b)


ENGINE_MODULES = ("common", "geo", "eligibility", "network", "ingest", "supply", "forecast", "gaps", "requirements", "costing",
                  "planner", "backtest", "national", "decision", "pipeline")


def engine_stamp(cfg_path: Path = CONFIG_PATH) -> dict[str, str]:
    """Config and engine-source hashes (line endings normalised) recorded by every study, so a study built
    from an older engine is detectable without rerunning it (tests/unit/test_study_freshness.py)."""
    src = Path(__file__).parent
    code = hashlib.sha256()
    for m in ENGINE_MODULES:
        code.update(m.encode() + b"\0" + (src / f"{m}.py").read_bytes().replace(b"\r\n", b"\n"))
    return {"config_sha256": hashlib.sha256(cfg_path.read_bytes().replace(b"\r\n", b"\n")).hexdigest(),
            "engine_code_sha256": code.hexdigest()}


def provenance(cfg_path: Path, inputs: dict[str, Path], root: Path = ROOT) -> dict[str, Any]:
    def rel(p: Path) -> str:
        try:
            return p.relative_to(root).as_posix()
        except ValueError:
            return p.as_posix()

    return {
        "config": rel(cfg_path),
        "config_sha256": sha256_file(cfg_path),
        "inputs_sha256": {rel(p): sha256_file(p) for _, p in sorted(inputs.items())},
    }
