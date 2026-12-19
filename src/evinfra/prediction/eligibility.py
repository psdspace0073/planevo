"""Can the public get to this premise? Eligibility of candidate charging sites.

Every candidate gets one of three answers, with a code and a reason:
  eligible     public access is usual for this kind of premise, or recorded in the source
  unconfirmed  nothing in the sources shows that the public may enter: left out of automatic selection until confirmed
  excluded     prison, defence land, police or security compound, restricted campus, or access recorded as private

Evidence, strongest first: officer override > mapped restricted land (S71) > access tag > premise type > words in the name.
Names are weak evidence, so a name can only make a premise less eligible, never more. Transport hubs and fuel stations serve
the public by nature, so campus words in their names (a metro station called "ISRO") are ignored.
An override needs both a public-access and a permission record; anything less is an error.
"""

from __future__ import annotations

import re
from typing import Any

from evinfra.prediction import common as C

STATUSES = ("eligible", "unconfirmed", "excluded")
OPEN_BY_NATURE = {"fuel", "bus_station", "stu_bus_terminal", "railway_station", "metro_station", "truck_terminal"}
# Portion 8 (S72): the public enters malls, markets, retail complexes and wayside stops by nature; hotel and office-park
# parking is for guests and staff unless shown otherwise. Either way a private host agreement is still needed (hosting status).
COMMERCIAL_OPEN = {"mall", "market", "retail_centre", "wayside"}
COMMERCIAL_GATED = {"hotel", "office_park"}


def _words(tokens: list[str]) -> re.Pattern:
    return re.compile(r"(?<![a-z])(?:" + "|".join(tokens) + r")(?![a-z])")


def compile_rules(rules: dict) -> dict[str, Any]:
    for o in rules["overrides"]:
        if not all(str(o.get(k) or "").strip() for k in ("premise_id", "public_access_evidence", "permission_evidence", "recorded_by", "date")):
            raise C.EngineError(f"eligibility override {o.get('premise_id')!r} needs public_access_evidence, permission_evidence, recorded_by and date")
    if rules["policy"]["value"] not in rules["policy"]["options"]:
        raise C.EngineError(f"unknown eligibility policy {rules['policy']['value']!r}")
    return {"overrides": {o["premise_id"]: o for o in rules["overrides"]}, "words": {k: _words(v) for k, v in rules["name_words"].items()}}


def classify(kind: str, props: dict, zone: str | None, rx: dict[str, Any]) -> tuple[str, str, str]:
    """(status, code, reason) of one premise. zone = 'prison' / 'defence' when it lies on mapped restricted land."""
    name = " ".join(str(props.get(k) or "") for k in ("name", "name:en", "official_name")).lower()
    operator = " ".join(str(props.get(k) or "") for k in ("operator", "operator:type")).lower()
    access = str(props.get("access") or "").strip().lower()
    has = {k: bool(r.search(name) or (k != "public" and r.search(operator))) for k, r in rx["words"].items()}
    if props.get("@id") in rx["overrides"]:
        o = rx["overrides"][props["@id"]]
        return "eligible", "override", f"public access and permission recorded by {o['recorded_by']} on {o['date']}"
    if zone == "prison" or has["prison"]:
        return "excluded", "prison", "prison premises" if has["prison"] else "inside mapped prison land"
    if zone == "defence":
        return "excluded", "defence", "inside mapped military land"
    if access in ("private", "no", "permit", "customers", "residents", "employees"):
        return "excluded", "private", f"access recorded as '{access}'"
    if kind == "police":
        return "excluded", "police", "police or security compound: no public access recorded"
    if kind in OPEN_BY_NATURE:
        return "eligible", "open_by_nature", "serves the public (access to the plot still to be checked)"
    if kind in COMMERCIAL_OPEN:
        return "eligible", "open_commercial", "the public enters by nature; private host: an agreement with the owner is still needed"
    if kind in COMMERCIAL_GATED:
        return "unconfirmed", "private_host_access", "hotel or office-park parking: public access and a host agreement not recorded"
    if has["defence"]:
        return "excluded", "defence", "name or operator indicates defence premises"
    if has["police"]:
        return "excluded", "police", "name or operator indicates a police or security compound"
    if kind == "fire_station":
        return "unconfirmed", "emergency_compound", "emergency service compound: public entry not recorded"
    if kind in ("stu_depot", "stu_vacant_land"):
        return "unconfirmed", "operational_land", "transport undertaking depot or vacant land: public entry not recorded"
    if kind == "parking":
        if has["staff"]:
            return "excluded", "private", "name indicates staff, student or private parking"
        if access in ("yes", "permissive", "public", "designated"):
            return "eligible", "access_recorded", f"parking with access recorded as '{access}'"
        if has["campus"]:
            return "excluded", "campus", "name or operator indicates a restricted campus"
        if has["public"] or rx["words"]["municipal"].search(operator):
            return "eligible", "public_parking", "name or operator indicates public parking"
        return "unconfirmed", "access_not_recorded", "parking with no public access recorded"
    if has["campus"] and kind != "post_office":
        return "excluded", "campus", "name or operator indicates a restricted campus"
    if kind == "post_office" and has["courier"]:
        return "unconfirmed", "private_business", "private courier shop tagged as a post office"
    if kind in ("public_building", "townhall") and has["private_body"]:
        return "unconfirmed", "private_business", "name indicates a private or member body, not a government office"
    return "eligible", "government_office", "government office (visitor access and space still to be checked)"


def apply_policy(status: str, policy: str) -> bool:
    """May automatic selection use this premise? 'off' reproduces the engine before December 2026."""
    return policy == "off" or status == "eligible" or (status == "unconfirmed" and policy == "allow_unconfirmed")
