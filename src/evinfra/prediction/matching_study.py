"""Duplicate-matching validation (Dec 2026 repair, issue H).

    PYTHONPATH=src python -m evinfra.prediction.matching_study            # write; refuse to replace a differing file
    PYTHONPATH=src python -m evinfra.prediction.matching_study --check

Scores supply.match_rule variants on labels that do not share the matcher's evidence:
  * 125 assistant desk labels (S48_match_labels_assistant_2026-12-10.csv): a random sample of the
    S48 candidate pairs within 500 m, stratified by distance band (25 per band), excluding the owner's
    desk-labelled pairs; metrics are weighted by stratum size (inverse sampling fraction);
  * the 47 owner desk labels (build_supply_evidence.DESK_LABELS): a purposive set, unweighted.
The automatic labels of S48_match_pairs.csv come from the same operator rule as attribute_aware and
are never used to score it. Writes outputs/supply/matching_validation_study.json.
"""

from __future__ import annotations

import argparse
import csv
import json
import random
import sys
from collections import defaultdict
from typing import Any

from evinfra.analysis import build_supply_evidence as BSE
from evinfra.prediction import common as C
from evinfra.prediction import ingest, supply

OUT = "outputs/supply/matching_validation_study.json"
LABELS = "data/processed/S48_match_labels_assistant_2026-12-10.csv"
VARIANTS = {
    "distance_only_100m": {"value": "distance_only"},
    "attribute_aware_same_300m": {"value": "attribute_aware", "same_operator_radius_m": 300},
    "attribute_aware_same_100m": {"value": "attribute_aware", "same_operator_radius_m": 100},
    "attribute_aware_same_200m": {"value": "attribute_aware", "same_operator_radius_m": 200},
    "attribute_aware_same_500m": {"value": "attribute_aware", "same_operator_radius_m": 500},
}


def linked_pairs(inp: Any, cfg: dict) -> set[tuple[str, str]]:
    inp.cfg = cfg
    sites, _ = supply.build_sites(inp)
    out = set()
    for s in sites:
        for b in s["lineage"]["BEE"]:
            for r in s["lineage"]["OCM"] + s["lineage"]["OSM"]:
                out.add((str(r), b))
    return out


def metrics(rows: list[dict], links: set, weighted: bool) -> dict[str, Any]:
    tp = fp = fn = 0.0
    for r in rows:
        if r["label"] not in ("same", "different"):
            continue
        w = (float(r["stratum_pairs"]) / r["_n_stratum"]) if weighted else 1.0
        linked = (r["record"], r["bee_site"]) in links
        tp += w * (linked and r["label"] == "same")
        fp += w * (linked and r["label"] == "different")
        fn += w * (not linked and r["label"] == "same")
    p = tp / (tp + fp) if tp + fp else None
    rc = tp / (tp + fn) if tp + fn else None
    f1 = 2 * p * rc / (p + rc) if p and rc else None
    return {"precision": C.rnd(p, 4) if p is not None else None, "recall": C.rnd(rc, 4) if rc is not None else None,
            "f1": C.rnd(f1, 4) if f1 is not None else None}


def bootstrap(rows: list[dict], links: set, b: int = 2000, seed: int = 20261210) -> dict[str, list]:
    rng = random.Random(seed)
    strata = defaultdict(list)
    for r in rows:
        strata[r["stratum_m"]].append(r)
    vals = defaultdict(list)
    for _ in range(b):
        res = [x for k in sorted(strata) for x in (rng.choice(strata[k]) for _ in strata[k])]
        m = metrics(res, links, True)
        for k, v in m.items():
            if v is not None:
                vals[k].append(v)
    return {k: [C.rnd(sorted(v)[int(0.025 * len(v))], 4), C.rnd(sorted(v)[int(0.975 * len(v))], 4)] for k, v in vals.items()}


def build() -> dict[str, Any]:
    cfg = C.load_config()
    inp = ingest.Inputs(cfg, C.ROOT)
    with open(C.ROOT / LABELS, encoding="utf-8") as f:
        assistant = list(csv.DictReader(f))
    n_by = defaultdict(int)
    for r in assistant:
        n_by[r["stratum_m"]] += 1
    for r in assistant:
        r["_n_stratum"] = n_by[r["stratum_m"]]
    owner = [{"record": k.split("|")[0], "bee_site": k.split("|")[1], "label": v} for k, v in BSE.DESK_LABELS.items()]
    out = {}
    for name, rule in VARIANTS.items():
        v_cfg = json.loads(json.dumps(cfg))
        v_cfg["supply"]["match_rule"] = {**v_cfg["supply"]["match_rule"], **rule}
        links = linked_pairs(inp, v_cfg)
        out[name] = {"links_total": len(links),
                     "assistant_labels_weighted": metrics(assistant, links, True) | {"ci95_stratified_bootstrap": bootstrap(assistant, links)},
                     "owner_desk_labels_unweighted": metrics(owner, links, False)}
    inp.cfg = cfg
    lab = defaultdict(int)
    for r in assistant:
        lab[r["label"]] += 1
    return {
        "title": "Duplicate matching validation on independent desk labels (issue H)",
        "built_by": "PYTHONPATH=src python -m evinfra.prediction.matching_study",
        "engine_rule": cfg["supply"]["match_rule"]["value"],
        "labels": {"assistant_sample": {"file": LABELS, "pairs": len(assistant), "by_label": dict(sorted(lab.items())),
                                        "design": "25 random pairs per distance band (0-25, 25-50, 50-100, 100-200, 200-500 m) from the S48 candidate pairs, seed 20261210, owner-labelled pairs excluded",
                                        "labeller": "assistant desk review of names, operators and addresses; auto labels and matcher decisions hidden; not owner-reviewed or field-verified"},
                   "owner_desk_labels": {"pairs": len(owner), "design": "purposive (chosen by the owner), not a random sample"},
                   "automatic_labels": "not used: they apply the same operator rule as attribute_aware"},
        "variants": out,
        "definition": "pair-level: a labelled pair counts as linked when the engine merges that OCM/OSM record into that BEE site. "
                      "Precision = linked pairs labelled same / linked pairs labelled same or different; recall = linked same / all same. Unclear pairs are excluded.",
        "previous_reported_baseline": {"precision": 0.729, "recall": 0.765, "f1": 0.746,
                                       "basis": "S48_summary.json: OCM at 100 m on 348 decisive labels, 301 of them automatic (record-level recall)",
                                       "comparable": False},
        "limitations": [
            "The assistant labels are a desk judgement by the same assistant that designed the rule (blind to rule outputs, not to the rule); the owner should review them before they are treated as validated.",
            "26 same and 40 different decisive pairs: confidence intervals are wide.",
            "No field verification: 'same' means the records describe one installation by their text, not that it was visited.",
        ],
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args(argv)
    data = C.serialize({**build(), "engine_stamp": C.engine_stamp()})
    path = C.ROOT / OUT
    if args.check:
        same = path.exists() and path.read_bytes() == data
        print("unchanged" if same else "DIFFERS")
        return 0 if same else 1
    if path.exists() and path.read_bytes() != data and not args.force:
        print(f"{OUT} exists with different content; use --force to replace it")
        return 1
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    print(f"wrote {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
