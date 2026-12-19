"""Stage 8: thin all-India state indicator table (Design doc Table 12: national map with state indicators).

Inputs are kept unfiltered (S16 all-India BEE rows; S24 all-India VAHAN fuel x RTO x month).
State names are matched through an explicit alias table; anything unmatched is reported, not
guessed. Ratios are listed BEE charger entries per 1,000 BEV registrations (2022-01 to the last
month in S24) - entries per registrations, not stations per fleet.

S24 anomaly rule: an office whose BEV total exceeds half its state's total and whose name looks
like a dealer ("M/S ...") is flagged; ratios are shown as published and excluding flagged offices.
"""

from __future__ import annotations

import csv
import re
from collections import Counter, defaultdict
from typing import Any

from evinfra.prediction import common as C

ALIASES = {
    "andamanandnicobar": "Andaman and Nicobar Islands", "andamanandnicobarisland": "Andaman and Nicobar Islands",
    "jammuandkashmir": "Jammu and Kashmir", "uttrakhand": "Uttarakhand", "uttarakhand": "Uttarakhand",
    "utofdandnhanddandd": "Dadra and Nagar Haveli and Daman and Diu", "utofdnhanddd": "Dadra and Nagar Haveli and Daman and Diu",
}
BEV = ("Electric(BOV)", "Pure EV")


def canonical(name: str) -> str:
    key = re.sub(r"[^a-z]", "", name.lower().replace("&", "and"))
    if key in ALIASES:
        return ALIASES[key]
    return " ".join(w.capitalize() if w not in ("and", "of") else w for w in name.lower().split())


def run(inp: Any) -> dict[str, Any]:
    cfg = inp.cfg
    s16 = C.input_path(cfg, "S16", inp.root)
    s24 = C.input_path(cfg, "S24", inp.root)
    inp.paths["S16"], inp.paths["S24"] = s16, s24
    bee = Counter()
    bee_variants = defaultdict(set)
    rows16 = 0
    with open(s16, encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            rows16 += 1
            st = canonical(r["state"])
            bee[st] += 1
            bee_variants[st].add(r["state"])
    bev = Counter()
    office = Counter()
    office_name = {}
    months = set()
    rows24 = 0
    with open(s24, encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            rows24 += 1
            months.add(r["date"][:7])
            if r["registration_type"] not in BEV or not r["registrations"]:
                continue
            st = canonical(r["state_name"])
            n = int(r["registrations"])
            bev[st] += n
            office[(st, r["rto_code"])] += n
            office_name[(st, r["rto_code"])] = r["rto"]
    flagged = []
    for (st, code), n in office.items():
        if n > 0.5 * bev[st] and office_name[(st, code)].strip().upper().startswith("M/S"):
            flagged.append({"state": st, "rto_code": code, "office_name": office_name[(st, code)], "bev_registrations": n,
                            "share_of_state": C.rnd(n / bev[st], 4)})
    flag_by_state = Counter()
    for f in flagged:
        flag_by_state[f["state"]] += f["bev_registrations"]
    states = sorted(set(bee) | set(bev))
    table = []
    for st in states:
        b, v = bee.get(st, 0), bev.get(st, 0)
        v_ex = v - flag_by_state.get(st, 0)
        table.append({
            "state": st,
            "bee_rows": b,
            "bee_state_spellings": sorted(bee_variants.get(st, [])),
            "bev_registrations_as_published": v,
            "bev_registrations_excluding_flagged_offices": v_ex,
            "bee_rows_per_1000_bev_as_published": C.rnd(1000 * b / v, 3) if v else None,
            "bee_rows_per_1000_bev_excluding_flagged": C.rnd(1000 * b / v_ex, 3) if v_ex else None,
            "in_bee": st in bee, "in_s24": st in bev,
        })
    table.sort(key=lambda r: (-r["bee_rows"], r["state"]))
    ka = next(r for r in table if r["state"] == "Karnataka")
    return {
        "stage": "8_national",
        "title": "All-India state indicators (thin national layer)",
        "inputs": {"S16_rows": rows16, "S24_rows": rows24, "S24_months": [min(months), max(months)]},
        "totals": {"bee_rows": sum(bee.values()), "bev_registrations_as_published": sum(bev.values()),
                   "bev_registrations_excluding_flagged": sum(bev.values()) - sum(flag_by_state.values())},
        "reconciles_to_s16_rows": sum(bee.values()) == rows16,
        "flagged_offices": flagged,
        "unmatched": {"in_bee_only": [r["state"] for r in table if not r["in_s24"]],
                      "in_s24_only": [r["state"] for r in table if not r["in_bee"]]},
        "karnataka": {"bee_rows": ka["bee_rows"], "bee_rank": 1 + sum(1 for r in table if r["bee_rows"] > ka["bee_rows"]),
                      "bev_registrations_s24": ka["bev_registrations_as_published"]},
        "states": table,
        "labels": [
            "BEE rows are charger entries, not stations; listed is not operational.",
            "Registrations are new registrations (2022-01 onward), not fleet; S24 omits some office-months (e.g. 33 Karnataka RTO-months).",
            "Ratios compare listings with registrations; they are not adequacy measures.",
        ],
        "status": C.DERIVED,
    }
