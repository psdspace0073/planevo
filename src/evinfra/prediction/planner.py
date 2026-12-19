"""Stage 6: budgeted maximal-coverage site planner with baselines and sensitivity.

Candidates are real OSM premises (S23): fuel stations, public parking, bus stations and
government premises, each tagged with a modelled PM E-DRIVE category. Candidates within 100 m
of an existing listed site are excluded. Premises without established public access (prisons, defence, police,
restricted campuses, private or unconfirmed access) are left out by evinfra.prediction.eligibility.

Demand units (three families, each normalised to a total of 1 so no family dominates by scale):
  corridor   G1 DC-car gap samples (S20); weight = sample km / S
  urban      G2 uncovered urban-proxy cells; weight = min(amenities, 20) / 20 (>= 0.25 with a town node)
  settlement settlements with no car-capable site within the access radius;
             equity mode: the settlement weight; efficiency mode: the unit's next-12-month BEV
             registrations (P50) spread over its settlements in proportion to the settlement weight.
             The weight is access.settlement_weighting: S37 WorldPop 2025 population (default) or the
             place-type assumption (previous baseline). Unit totals stay VAHAN-based either way.
Objective = sum over families of family_weight x share of the family's weight newly covered.

Algorithm: lazy greedy on marginal gain per rupee of public cost, then the better of that set
and the best single affordable candidate (Khuller-Moss-Naor: >= 1/2 (1 - 1/e) of the optimum
for budgeted maximum coverage). The Category A cap (S34 FAQ Q1) is an extra side constraint;
the guarantee covers the budget constraint only. Ties break on candidate id: deterministic.
"""

from __future__ import annotations

import heapq
import random
from collections import Counter, defaultdict
from typing import Any

from evinfra.prediction import common as C
from evinfra.prediction import costing as COST
from evinfra.prediction import eligibility as EL
from evinfra.prediction import gaps as GAPS
from evinfra.prediction import geo
from evinfra.prediction import supply as SUP

FAMILIES = ("corridor", "urban", "settlement")


# ---------------------------------------------------------------------- candidates
def _norm(v: Any) -> str:
    return str(v or "").strip().lower()


UNTAGGED_FUEL_C = "no brand/operator tag: default C (could be B if a PSU outlet; verify)"
UNTAGGED_FUEL_B = "no brand/operator tag: modelled B by the planner setting for untagged fuel stations (assumed PSU outlet; verify)"


def untagged_fuel_category(cfg: dict) -> str:
    """P49: category the planner assumes for fuel stations without a brand or operator tag (config switch, default C)."""
    v = cfg["planner"].get("untagged_fuel_category", {}).get("value", "C")
    if v not in ("B", "C"):
        raise C.EngineError(f"untagged fuel category must be B or C, not {v!r}")
    return v


def categorise(kind: str, props: dict, rules: dict) -> tuple[str, str]:
    """Modelled PM E-DRIVE category and the evidence used."""
    if kind == "fuel":
        brand, operator = _norm(props.get("brand")), _norm(props.get("operator"))
        if brand:
            return ("B", "brand tag is a PSU OMC") if brand in rules["psu_omc_brands"] else ("C", "brand tag is not a PSU OMC")
        if operator:
            return ("B", "operator tag is a PSU OMC") if operator in rules["psu_omc_brands"] else ("C", "operator tag is not a PSU OMC")
        return "C", UNTAGGED_FUEL_C
    if kind == "parking":
        op = _norm(props.get("operator")) + " " + _norm(props.get("operator:type"))
        if any(t in op for t in rules["municipal_operator_tokens"]):
            return "B", "operator tag indicates municipal/government parking"
        return "C", "no municipal operator tag: default C"
    if kind == "bus_station":
        op = _norm(props.get("operator")) + " " + _norm(props.get("network"))
        if any(t in op for t in rules["stu_operators"]):
            return "B", "operator tag is a state transport undertaking"
        if any(t in _norm(props.get("name")) for t in rules["stu_operators"]):
            return "B", "name names a state transport undertaking (no operator tag; verify)"
        return "C", "no STU operator tag: default C (B if STU-operated; verify)"
    if kind in rules["govt_amenities_category_a"]:
        return "A", f"government premise (amenity={kind}); requires unrestricted free public access"
    return "C", "default"


def premise_type_of(cfg: dict) -> dict[str, str]:
    """kind -> premise type key (planner.premise_types; the browser's plan.kinds uses the same table)."""
    return {k: t for t, spec in cfg["planner"]["premise_types"]["types"].items() for k in spec["kinds"]}


def selected_types(cfg: dict) -> set[str]:
    pt = cfg["planner"]["premise_types"]
    sel = set(pt["value"])
    for old, new in pt.get("legacy_keys", {}).items():
        if old in sel:
            sel |= set(new)
    if cfg["planner"]["candidate_sources"]["value"] == "osm_and_kgis_public":  # previous switch: every K-GIS premise
        sel |= {t for t, spec in pt["types"].items() if spec["note"] == "S69"}
    return sel


def commercial_premises(inp: Any) -> list[dict]:
    """S72 OSM commercial premises (evinfra.analysis.build_commercial_premises), read once per Inputs."""
    if getattr(inp, "s72", None) is None:
        inp.s72 = C.read_geojson_features(inp._path("S72_commercial_premises"))
    return inp.s72


def build_candidates(inp: Any, cfg: dict, sites: list[dict]) -> tuple[list[dict], dict]:
    """(candidates automatic selection may use, counts of premises left out). Premises left out for public-access reasons
    are kept, with their reason, in inp.ineligible_candidates so the browser can show and, with evidence, override them."""
    erules = EL.compile_rules(cfg["planner"]["eligibility"])
    policy = cfg["planner"]["eligibility"]["policy"]["value"]

    def access_of(kind, props, lat, lon):
        z = inp.restricted_zones.locate(lat, lon)
        status, code, reason = EL.classify(kind, props, z["zone"] if z else None, erules)
        return {"eligibility": status, "eligibility_code": code, "eligibility_reason": reason}

    rules = cfg["planner"]["category_rules"]
    crules = cfg["planner"]["candidate_rules"]
    fuel_cat = untagged_fuel_category(cfg)
    raw = []
    for f in inp.fuel:
        raw.append(("fuel", f))
    for f in inp.parking:
        if _norm(f["properties"].get("access")) in ("private", "customers", "no", "permit"):
            continue
        raw.append(("parking", f))
    for f in inp.amenities:
        a = f["properties"].get("amenity")
        if a in crules["amenities"]:
            raw.append((a, f))
    public = [s for s in sites if s["access"] != "restricted"]
    site_idx = geo.SpatialIndex([(s["lat"], s["lon"]) for s in public])
    car_idx_sites = SUP.supply_filter(sites, "car_capable")
    car_idx = geo.SpatialIndex([(s["lat"], s["lon"]) for s in car_idx_sites])
    subs = [f for f in inp.power_points if f["properties"].get("power") == "substation"
            and not f["properties"].get("@outside_admin_boundary")]
    sub_idx = geo.SpatialIndex([(f["geometry"]["coordinates"][1], f["geometry"]["coordinates"][0]) for f in subs])
    excl_km = crules["exclude_within_m_of_existing_site"] / 1000
    ctx = s68_context(inp, cfg) if getattr(inp, "s68", None) else None
    ctx69 = s69_context(inp) if getattr(inp, "s69", None) else None
    out = []
    excluded = Counter()
    seen = set()
    for kind, f in raw:
        p = f["properties"]
        if p.get("@outside_admin_boundary"):
            excluded["outside_admin_boundary"] += 1
            continue
        oid = p.get("@id")
        if oid in seen:
            excluded["duplicate_osm_id"] += 1
            continue
        seen.add(oid)
        lon, lat = f["geometry"]["coordinates"][:2]
        near = site_idx.nearest(lat, lon, max_km=excl_km)
        if near is not None:
            excluded["within_100m_of_existing_site"] += 1
            continue
        cat, basis = categorise(kind, p, rules)
        if basis == UNTAGGED_FUEL_C and fuel_cat == "B":  # model-assigned, labelled as such; tagged stations keep their own evidence
            cat, basis = "B", UNTAGGED_FUEL_B
        nc = car_idx.nearest(lat, lon)
        ns = sub_idx.nearest(lat, lon, max_km=100)
        out.append({
            "candidate_id": f"KA-CAND-{oid.replace('/', '-')}",
            "osm_id": oid, "kind": kind, "name": p.get("name"), "brand": p.get("brand") or p.get("operator"),
            "lat": lat, "lon": lon, "geometry_note": "OSM node" if not p.get("@geometry") else "centroid of the OSM way/area",
            "category": cat, "category_basis": basis, **access_of(kind, p, lat, lon),
            "nearest_car_site_km": C.rnd(nc[1], 3) if nc else None,
            "nearest_car_site_grade": car_idx_sites[nc[0]]["grade"] if nc else None,
            "nearest_substation_km": C.rnd(ns[1], 3) if ns else None,
            **(ctx(lat, lon) if ctx else {}),
            **(ctx69(lat, lon) if ctx69 else {}),
        })
    ptypes, sel = cfg["planner"]["premise_types"]["types"], selected_types(cfg)
    if getattr(inp, "s69", None) and any(ptypes[t]["note"] == "S69" for t in sel):
        osm_idx = geo.SpatialIndex([(c["lat"], c["lon"]) for c in out])
        dup_km = cfg["planner"]["candidate_sources"]["exclude_within_m_of_osm_candidate"] / 1000
        for r in inp.s69["public"]:
            lat, lon = r["lat"], r["lon"]
            if site_idx.nearest(lat, lon, max_km=excl_km) is not None:
                excluded["kgis_within_100m_of_existing_site"] += 1
                continue
            if osm_idx.nearest(lat, lon, max_km=dup_km) is not None:
                excluded["kgis_same_premise_as_osm_candidate"] += 1
                continue
            nc = car_idx.nearest(lat, lon)
            ns = sub_idx.nearest(lat, lon, max_km=100)
            out.append({
                "candidate_id": r["candidate_id"], "osm_id": f"kgis:{r['source_layer']}/{r['source_objectid']}", "kind": r["kind"],
                "name": r["name"] or None, "brand": r["operator"] or None, "lat": lat, "lon": lon,
                "geometry_note": "centroid of the K-GIS KSRTC land parcel" if r["kind"] == "stu_vacant_land" else "K-GIS point",
                "category": r["category"], "category_basis": r["category_basis"],
                **access_of(r["kind"], {"name": r["name"], "operator": r["operator"], "@id": r["candidate_id"]}, lat, lon),
                "nearest_car_site_km": C.rnd(nc[1], 3) if nc else None,
                "nearest_car_site_grade": car_idx_sites[nc[0]]["grade"] if nc else None,
                "nearest_substation_km": C.rnd(ns[1], 3) if ns else None,
                **(ctx(lat, lon) if ctx else {}),
                **(ctx69(lat, lon) if ctx69 else {}),
            })
    # S72 commercial and private hosts (Portion 8): only when a commercial premise type is selected, so the default pool is unchanged
    if any(ptypes[t]["group"] == "commercial" for t in sel):
        near_idx = geo.SpatialIndex([(c["lat"], c["lon"]) for c in out])
        same_km = cfg["planner"]["candidate_sources"]["exclude_within_m_of_osm_candidate"] / 1000
        cat = cfg["planner"]["premise_types"]["commercial_category"]
        for f in commercial_premises(inp):
            p = f["properties"]
            lon, lat = f["geometry"]["coordinates"][:2]
            if site_idx.nearest(lat, lon, max_km=excl_km) is not None:
                excluded["commercial_within_100m_of_existing_site"] += 1
                continue
            same = near_idx.nearest(lat, lon, max_km=same_km)
            nc = car_idx.nearest(lat, lon)
            ns = sub_idx.nearest(lat, lon, max_km=100)
            kind = p["premise_type"]
            out.append({
                "candidate_id": p["premise_id"], "osm_id": p["osm_id"], "kind": kind, "name": p.get("name"), "brand": p.get("brand") or p.get("operator"),
                "lat": lat, "lon": lon, "geometry_note": p["geometry_note"],
                "category": cat["value"], "category_basis": "private commercial host: S52 Category C (malls, markets, city and highway locations with public access); CPO secures the land by lease with the owner",
                **access_of(kind, {k: p.get(k) for k in ("name", "operator", "access")} | {"@id": p["premise_id"]}, lat, lon),
                "nearest_car_site_km": C.rnd(nc[1], 3) if nc else None,
                "nearest_car_site_grade": car_idx_sites[nc[0]]["grade"] if nc else None,
                "nearest_substation_km": C.rnd(ns[1], 3) if ns else None,
                **(ctx(lat, lon) if ctx else {}),
                **(ctx69(lat, lon) if ctx69 else {}),
                "premise_type": kind, "ownership": p["ownership"], "footprint_m2": p.get("footprint_m2"),
                "hosting_status": "operator_known" if p.get("operator") or p.get("brand") else "potential_host",
                "same_premise_as": out[same[0]]["candidate_id"] if same else None,
            })
    # premise types not selected and officer exclusions (plan.locks) leave the pool; the reason is kept for locked ids
    kt, officer_out = premise_type_of(cfg), set(cfg["planner"].get("locks", {}).get("excluded", []))
    inp.candidate_drops = {}
    kept = []
    for c in out:
        t = kt.get(c["kind"])
        if t not in sel:
            excluded["premise_type_not_selected"] += 1
            inp.candidate_drops[c["candidate_id"]] = f"premise type {t or c['kind']} not selected"
        elif c["candidate_id"] in officer_out:
            excluded["excluded_by_officer"] += 1
            inp.candidate_drops[c["candidate_id"]] = "excluded by officer"
        else:
            kept.append(c)
    out = kept
    out.sort(key=lambda c: c["candidate_id"])
    districts = inp.districts.locate_many([(c["lat"], c["lon"]) for c in out])
    c2u = inp.census_to_unit()
    for c, d in zip(out, districts):
        c["census_code"] = d
        c["unit_key"] = c2u.get(d) if d else None
    keep = [c for c in out if EL.apply_policy(c["eligibility"], policy)]
    inp.ineligible_candidates = [c for c in out if not EL.apply_policy(c["eligibility"], policy)]
    for c in inp.ineligible_candidates:
        excluded[f"public_access_{c['eligibility']}_{c['eligibility_code']}"] += 1
        inp.candidate_drops[c["candidate_id"]] = f"public access {c['eligibility']}: {c['eligibility_reason']}"
    return keep, dict(excluded)


# ---------------------------------------------------------------------- demand units
def spatial_priors(inp: Any, pin: dict, cfg: dict) -> None:
    """Per-settlement activity (amenities) and road (NH/SH km) priors within a radius, cached in pin.

    Used only to spread registering-office demand within a unit (Design doc 3.2: population, activity
    and road priors, each a labelled estimate). The default prior is the settlement weight (S37 population).
    """
    if "prior_activity" in pin:
        return
    r = cfg["demand_evidence"]["spatial_prior_radius_km"]
    am = [(f["geometry"]["coordinates"][1], f["geometry"]["coordinates"][0]) for f in inp.amenities
          if not f["properties"].get("@outside_admin_boundary")]
    a_idx = geo.SpatialIndex(am)
    s_idx = geo.SpatialIndex([(x["lat"], x["lon"]) for x in pin["samples"]])
    pts = pin["settlements"]
    pin["prior_activity"] = [1.0 + len(a_idx.within(p["lat"], p["lon"], r)) for p in pts]
    pin["prior_road"] = [0.1 + sum(pin["samples"][j]["len_km"] for j, _ in s_idx.within(p["lat"], p["lon"], r)) for p in pts]


def demand_units(cfg: dict, sites: list[dict], pin: dict, unit_demand: dict[str, float],
                 mode: str, detour: float | None = None, radius_km: float | None = None,
                 prior: str = "settlement_weight") -> dict[str, Any]:
    """Weights per family for one supply state. pin = gaps planner_inputs (supply-independent geometry)."""
    norms, acc = cfg["norms"], cfg["access"]
    f = detour if detour is not None else acc["detour_factor"]["value"]
    tau = radius_km if radius_km is not None else cfg["planner"]["coverage"]["settlement_radius_km"]
    S = norms["highway_spacing_km"]["value"]
    samples = pin["samples"]
    dc = SUP.supply_filter(sites, "dc_car")
    g1 = GAPS.corridor_gaps(samples, dc, S, norms["corridor_buffer_km"]["value"])["gap"]
    corridor = {i: samples[i]["len_km"] / S for i, g in enumerate(g1) if g}
    k = norms["urban_proxy_amenity_min"]["value"]
    r = norms["urban_anchor_radius_km"]["value"]
    ub = norms["urban_basis"]["value"]
    g2 = GAPS.urban_gap(pin["cells"], SUP.supply_filter(sites, "all_public"), k, norms["urban_cell_km"]["value"], r, ub)
    urban = {}
    for c in g2["gap_cells"]:
        v = pin["cells"][c]
        w = min(v["amenities"], 20) / 20
        if v["city_town"] or (ub == "kgis_ulb" and v.get("ulb")) or (ub == "ghsl_smod" and v.get("smod")):  # weighs at least as a city/town cell
            w = max(w, 0.25)
        urban[c] = w
    pts = pin["settlements"]
    car = SUP.supply_filter(sites, "car_capable")
    dist = GAPS.nearest_distances(pts, car)
    under = [i for i, d in enumerate(dist) if d is None or d * f > tau]
    settlement = {}
    if mode == "equity":
        for i in under:
            settlement[i] = pts[i]["weight"]
    elif mode == "efficiency":
        if prior == "settlement_weight":  # the active access.settlement_weighting
            pw = [p["weight"] for p in pts]
        elif prior == "place_type":
            pw = [p["place_weight"] for p in pts]
        elif prior in ("population", "population_raw"):
            if any(p[prior] is None for p in pts):
                raise C.EngineError(f"spatial prior {prior!r} needs S37")
            pw = [p[prior] for p in pts]
        elif prior in ("activity", "road"):
            pw = pin[f"prior_{prior}"]
        else:
            raise C.EngineError(f"Unknown spatial prior {prior}")
        unit_w = defaultdict(float)
        for p, w in zip(pts, pw):
            unit_w[p["unit_key"]] += w
        alloc = {i: (unit_demand.get(p["unit_key"], 0.0) * pw[i] / unit_w[p["unit_key"]] if unit_w[p["unit_key"]] > 0 else 0.0)
                 for i, p in enumerate(pts) if p["unit_key"]}
        for i in under:
            if pts[i]["unit_key"] and unit_w[pts[i]["unit_key"]] > 0:
                settlement[i] = alloc[i]
    else:
        raise C.EngineError(f"Unknown planner mode {mode}")
    out = {"corridor": corridor, "urban": urban, "settlement": settlement, "detour": f, "tau": tau}
    if mode == "efficiency" and cfg["planner"]["coverage"]["settlement_objective"]["value"] == "access_gain":
        # every settlement with demand, at its current road-equivalent distance capped at the access standard tau
        out["access"] = {"w": alloc, "cur": {i: min(tau, d * f) if d is not None else tau for i, d in enumerate(dist) if i in alloc}}
        out["equity_priority"] = cfg["planner"]["coverage"]["equity_priority"]["value"]
    return out


def coverage_sets(cands: list[dict], cfg: dict, pin: dict, du: dict) -> list[dict[str, list]]:
    """For each candidate, the demand units of each family it would cover."""
    norms = cfg["norms"]
    S = norms["highway_spacing_km"]["value"]
    buf = norms["corridor_buffer_km"]["value"]
    samples = pin["samples"]
    gap_ids = sorted(du["corridor"])
    all_idx = geo.SpatialIndex([(s["lat"], s["lon"]) for s in samples])
    gap_idx = geo.SpatialIndex([(samples[i]["lat"], samples[i]["lon"]) for i in gap_ids])
    pts = pin["settlements"]
    und = sorted(du["settlement"])
    set_idx = geo.SpatialIndex([(pts[i]["lat"], pts[i]["lon"]) for i in und])
    cell_km = norms["urban_cell_km"]["value"]
    acc_ids = sorted(du["access"]["w"]) if "access" in du else None
    # unfiltered (settlement, road km) neighbours per candidate depend only on geometry, tau and detour: cached in pin
    nb_cache = pin.setdefault("_access_neighbours", {}).setdefault((du["tau"], du["detour"], len(acc_ids or [])), {}) if acc_ids else None
    acc_idx = None
    out = []
    for c in cands:
        on = {samples[j]["corridor"] for j, _ in all_idx.within(c["lat"], c["lon"], buf)}
        cor = sorted(gap_ids[j] for j, _ in gap_idx.within(c["lat"], c["lon"], S / 2)
                     if samples[gap_ids[j]]["corridor"] in on)
        cell = geo.grid_cell(c["lat"], c["lon"], cell_km)
        urb = [cell] if cell in du["urban"] else []
        st = sorted(und[j] for j, _ in set_idx.within(c["lat"], c["lon"], du["tau"] / du["detour"]))
        row = {"corridor": cor, "urban": urb, "settlement": st}
        if acc_ids:
            nb = nb_cache.get(c["candidate_id"])
            if nb is None:
                if acc_idx is None:
                    acc_idx = geo.SpatialIndex([(pts[i]["lat"], pts[i]["lon"]) for i in acc_ids])
                nb = nb_cache[c["candidate_id"]] = sorted((acc_ids[j], d * du["detour"]) for j, d in acc_idx.within(c["lat"], c["lon"], du["tau"] / du["detour"]))
            cur = du["access"]["cur"]
            row["access"] = [(u, d) for u, d in nb if d < cur[u]]
        out.append(row)
    return out


# ---------------------------------------------------------------------- optimiser
class Problem:
    def __init__(self, cands: list[dict], cover: list[dict], du: dict, family_weights: dict, costs: list[float],
                 subsidy: list[float], cap: float | None):
        self.cands, self.cover, self.costs, self.subsidy, self.cap = cands, cover, costs, subsidy, cap
        self.unit_w = {f: du[f] for f in FAMILIES}
        tot = {f: sum(du[f].values()) for f in FAMILIES}
        self.scale = {f: (family_weights[f] / tot[f] if tot[f] > 0 else 0.0) for f in FAMILIES}
        # access_gain (efficiency): the settlement family scores demand-weighted km of access gained up to tau
        # (p-median style), replacing binary coverage of settlements beyond tau; the binary sets stay for measures.
        self.access = du.get("access")
        if self.access:
            # equity priority b (planner.coverage.equity_priority, 0-1): share of the settlement weight moved from access
            # gained to reaching under-served settlements (binary coverage beyond tau). 0 = access gain only (default).
            b = du.get("equity_priority", 0.0)
            tot_a = sum(self.access["w"][i] * c for i, c in self.access["cur"].items())
            self.scale_access = family_weights["settlement"] / tot_a * (1 - b) if tot_a > 0 else 0.0
            self.scale["settlement"] = self.scale["settlement"] * b

    def start(self) -> dict:
        state: dict = {f: set() for f in FAMILIES}
        if self.access:
            state["_cur"] = dict(self.access["cur"])
        return state

    def take(self, i: int, covered: dict) -> None:
        for f in FAMILIES:
            covered[f].update(self.cover[i][f])
        if self.access:
            cur = covered["_cur"]
            for u, d in self.cover[i]["access"]:
                if d < cur[u]:
                    cur[u] = d

    def gain(self, i: int, covered: dict[str, set]) -> float:
        g = 0.0
        for f in FAMILIES:
            if self.scale[f] == 0:
                continue
            w = self.unit_w[f]
            g += self.scale[f] * sum(w[u] for u in self.cover[i][f] if u not in covered[f])
        if self.access and self.scale_access:
            cur, w = covered["_cur"], self.access["w"]
            g += self.scale_access * sum(w[u] * (cur[u] - d) for u, d in self.cover[i]["access"] if d < cur[u])
        return g

    def objective(self, chosen: list[int]) -> float:
        covered = {f: set() for f in FAMILIES}
        best: dict[int, float] = {}  # only settlements the chosen sites bring closer (others add exact zeros)
        c0 = self.access["cur"] if self.access else None
        for i in chosen:
            for f in FAMILIES:
                covered[f].update(self.cover[i][f])
            if c0 is not None:
                for u, d in self.cover[i]["access"]:
                    if d < best.get(u, c0[u]):
                        best[u] = d
        o = sum(self.scale[f] * sum(self.unit_w[f][u] for u in covered[f]) for f in FAMILIES)
        if self.access and self.scale_access:
            w = self.access["w"]
            o += self.scale_access * sum(w[u] * (c0[u] - best[u]) for u in sorted(best))
        return o

    def feasible_cap(self, i: int, a_sub: float, tot_sub: float) -> bool:
        if self.cap is None or self.cands[i]["category"] != "A":
            return True
        return a_sub + self.subsidy[i] <= self.cap * (tot_sub + self.subsidy[i]) + 1e-9


def greedy(pb: Problem, budget: float, preselected: list[int] | None = None) -> dict[str, Any]:
    covered = pb.start()
    chosen, spent, a_sub, tot_sub = [], 0.0, 0.0, 0.0
    gains, warnings = {}, []
    for i in preselected or []:
        if spent + pb.costs[i] > budget + 1e-9:  # as the browser: skipped and said, never a silent overrun
            warnings.append(f"{pb.cands[i]['candidate_id']} could not be preselected: budget exhausted")
            continue
        gains[i] = pb.gain(i, covered)
        chosen.append(i)
        spent += pb.costs[i]
        tot_sub += pb.subsidy[i]
        if pb.cands[i]["category"] == "A":
            a_sub += pb.subsidy[i]
        pb.take(i, covered)
    pre = set(chosen)
    heap = []
    for i in range(len(pb.cands)):
        if i not in pre and spent + pb.costs[i] <= budget:
            g = pb.gain(i, covered)
            if g > 0:
                heap.append((-g / pb.costs[i], pb.cands[i]["candidate_id"], i, g))
    heapq.heapify(heap)
    deferred = []
    while heap:
        neg_ratio, cid, i, g_old = heapq.heappop(heap)
        if spent + pb.costs[i] > budget + 1e-9:
            continue
        g = pb.gain(i, covered)
        if g <= 0:
            continue
        if g < g_old - 1e-12:
            heapq.heappush(heap, (-g / pb.costs[i], cid, i, g))
            continue
        if not pb.feasible_cap(i, a_sub, tot_sub):
            deferred.append((neg_ratio, cid, i, g))
            continue
        chosen.append(i)
        gains[i] = g
        spent += pb.costs[i]
        tot_sub += pb.subsidy[i]
        if pb.cands[i]["category"] == "A":
            a_sub += pb.subsidy[i]
        pb.take(i, covered)
        # cap-deferred items may become feasible once more subsidy is committed
        for item in deferred:
            heapq.heappush(heap, item)
        deferred = []
    greedy_obj = pb.objective(chosen)
    # best single affordable, cap-feasible candidate
    best_single = None
    for i in ([] if preselected else range(len(pb.cands))):
        if pb.costs[i] <= budget and pb.feasible_cap(i, 0.0, 0.0):
            v = pb.objective([i])
            if best_single is None or (v, -i) > (best_single[0], -best_single[1]):
                best_single = (v, i)
    used = "greedy"
    if best_single is not None and best_single[0] > greedy_obj:
        chosen, gains, used = [best_single[1]], {best_single[1]: best_single[0]}, "best_single"
        spent = pb.costs[best_single[1]]
    return {"chosen": chosen, "gains": gains, "spent": spent, "objective": pb.objective(chosen),
            "greedy_objective": greedy_obj, "best_single_objective": best_single[0] if best_single else None,
            "used": used, "warnings": warnings}


def unit_floor(cfg: dict) -> int:
    """P62: minimum new sites per district unit (config switch, default 0)."""
    v = cfg["planner"].get("unit_floor", {}).get("value", 0)
    if not isinstance(v, int) or isinstance(v, bool) or not 0 <= v <= 10:
        raise C.EngineError(f"unit floor must be a whole number from 0 to 10, not {v!r}")
    return v


def floor_picks(pb: Problem, pre: list[int], floor: int, unit_order: list[str]) -> list[int]:
    """Best value-for-money eligible candidates per district unit, up to the floor, counting sites already preselected
    there (back-ups, locks). Same rule and order as the browser planner; ties broken by candidate id."""
    if floor <= 0:
        return []
    empty, taken, out = pb.start(), set(pre), []
    by_unit: dict[str, list[int]] = defaultdict(list)
    for i, c in enumerate(pb.cands):
        if c["unit_key"]:
            by_unit[c["unit_key"]].append(i)
    for u in unit_order:
        have = sum(1 for i in pre if pb.cands[i]["unit_key"] == u)
        opts = sorted(((i, pb.gain(i, empty) / pb.costs[i]) for i in by_unit[u] if i not in taken),
                      key=lambda t: (-t[1], pb.cands[t[0]]["candidate_id"]))
        out += [i for i, _ in opts[:max(0, floor - have)]]
    return out


def floor_report(pb: Problem, chosen: list[int], floor: int, unit_order: list[str], unit_names: dict | None = None) -> dict | None:
    """Requested against achieved per unit. A unit short of the floor says why; it is never shown as met."""
    if floor <= 0:
        return None
    eligible, got = Counter(c["unit_key"] for c in pb.cands), Counter(pb.cands[i]["unit_key"] for i in chosen)
    rows = []
    for u in unit_order:
        a = got[u]
        reason = None if a >= floor else (f"only {eligible[u]} eligible premises" if eligible[u] < floor else "the budget ran out before the floor was reached")
        rows.append({"unit": (unit_names or {}).get(u, u), "key": u, "requested": floor, "achieved": a, "met": a >= floor, "reason": reason})
    return {"requested": floor, "units": rows, "units_short": sum(1 for r in rows if not r["met"])}


def fill_in_order(pb: Problem, order: list[int], budget: float) -> list[int]:
    chosen, spent, a_sub, tot_sub = [], 0.0, 0.0, 0.0
    for i in order:
        if spent + pb.costs[i] > budget + 1e-9 or not pb.feasible_cap(i, a_sub, tot_sub):
            continue
        chosen.append(i)
        spent += pb.costs[i]
        tot_sub += pb.subsidy[i]
        if pb.cands[i]["category"] == "A":
            a_sub += pb.subsidy[i]
    return chosen


def baselines(pb: Problem, budget: float, cfg: dict, cells: dict, unit_demand: dict, seed: int) -> dict[str, Any]:
    n = len(pb.cands)
    ids = sorted(range(n), key=lambda i: pb.cands[i]["candidate_id"])
    rng = random.Random(seed)
    rand_objs, rand_sets = [], []
    for _ in range(cfg["planner"]["random_baseline_draws"]):
        order = ids[:]
        rng.shuffle(order)
        ch = fill_in_order(pb, order, budget)
        rand_objs.append(pb.objective(ch))
        rand_sets.append(ch)
    cell_km = cfg["norms"]["urban_cell_km"]["value"]

    def amen(i: int) -> int:
        c = geo.grid_cell(pb.cands[i]["lat"], pb.cands[i]["lon"], cell_km)
        return cells.get(c, {}).get("amenities", 0)

    amenity = fill_in_order(pb, sorted(ids, key=lambda i: (-amen(i), pb.cands[i]["candidate_id"])), budget)
    farthest = fill_in_order(pb, sorted(ids, key=lambda i: (-(pb.cands[i]["nearest_car_site_km"] or 0), pb.cands[i]["candidate_id"])), budget)
    substation = fill_in_order(pb, sorted(ids, key=lambda i: ((pb.cands[i]["nearest_substation_km"] if pb.cands[i]["nearest_substation_km"] is not None else 1e9), pb.cands[i]["candidate_id"])), budget)
    # proportional to registrations (Design doc method 1): budget shares by unit, farthest-first inside
    tot = sum(unit_demand.values()) or 1
    prop = []
    leftover = 0.0
    by_unit = defaultdict(list)
    for i in ids:
        by_unit[pb.cands[i]["unit_key"]].append(i)
    for u in sorted(unit_demand):
        b_u = budget * unit_demand[u] / tot + leftover
        order = sorted(by_unit.get(u, []), key=lambda i: (-(pb.cands[i]["nearest_car_site_km"] or 0), pb.cands[i]["candidate_id"]))
        spent = 0.0
        for i in order:
            if spent + pb.costs[i] <= b_u + 1e-9:
                prop.append(i)
                spent += pb.costs[i]
        leftover = b_u - spent
    return {
        "random": {"draws": len(rand_objs), "objective_mean": sum(rand_objs) / len(rand_objs),
                   "objective_p05": C.quantile(rand_objs, 0.05), "objective_p95": C.quantile(rand_objs, 0.95),
                   "_sets": rand_sets},
        "amenity_density": {"chosen": amenity, "objective": pb.objective(amenity)},
        "farthest_from_listed_car_charger": {"chosen": farthest, "objective": pb.objective(farthest),
                                             "note": "generalises the Design doc exploratory Mysuru rule (largest coverage gap first)"},
        "nearest_substation": {"chosen": substation, "objective": pb.objective(substation)},
        "proportional_to_registrations": {"chosen": prop, "objective": pb.objective(prop),
                                          "note": "Design doc section 5 method 1: budget shared by unit in proportion to last-12-month BEV registrations"},
    }


# ---------------------------------------------------------------------- measures and output
def measures(pb: Problem, chosen: list[int], du: dict, pin: dict, sites: list[dict]) -> dict[str, Any]:
    covered = pb.start()
    for i in chosen:
        pb.take(i, covered)
    S = 1.0
    pts = pin["settlements"]
    grade_a = [s for s in sites if s["grade"] == "A" and s["access"] != "restricted"]
    ga_idx = geo.SpatialIndex([(s["lat"], s["lon"]) for s in grade_a])
    dup = sum(1 for i in chosen if ga_idx.nearest(pb.cands[i]["lat"], pb.cands[i]["lon"], max_km=1.0))
    cats = Counter(pb.cands[i]["category"] for i in chosen)
    sub_by_cat = Counter()
    for i in chosen:
        sub_by_cat[pb.cands[i]["category"]] += pb.subsidy[i]
    reached = covered["settlement"]
    public = sum(pb.costs[i] for i in chosen)
    return {
        "sites": len(chosen),
        "public_cost_inr_lakh": C.rnd(public, 3),
        "objective": C.rnd(pb.objective(chosen), 6),
        "corridor_gap_km_closed": C.rnd(sum(pin["samples"][u]["len_km"] for u in covered["corridor"]) * S, 1),
        "corridor_gap_share_closed": C.rnd(sum(du["corridor"][u] for u in covered["corridor"]) / max(1e-9, sum(du["corridor"].values())), 4),
        "urban_gap_cells_covered": len(covered["urban"]),
        "urban_gap_share_covered": C.rnd(sum(du["urban"][u] for u in covered["urban"]) / max(1e-9, sum(du["urban"].values())), 4),
        "underserved_settlements_reached": len(reached),
        "underserved_towns_cities_reached": sum(1 for u in reached if pts[u]["place"] in ("city", "town")),
        "settlement_weight_share_reached": C.rnd(sum(du["settlement"][u] for u in reached) / max(1e-9, sum(du["settlement"].values())), 4),
        "public_cost_per_settlement_reached": C.rnd(public / len(reached), 3) if reached else None,
        "sites_within_1km_of_grade_A_listing": dup,
        "categories": dict(sorted(cats.items())),
        "category_cap": COST.category_cap_check(dict(sub_by_cat), pb.cap if pb.cap is not None else 1.0),
        **({"access_demand_weighted_km_before": C.rnd(sum(pb.access["w"][u] * c for u, c in pb.access["cur"].items()) / max(1e-9, sum(pb.access["w"].values())), 4),
            "access_demand_weighted_km_after": C.rnd(sum(pb.access["w"][u] * covered["_cur"][u] for u in pb.access["cur"]) / max(1e-9, sum(pb.access["w"].values())), 4)}
           if pb.access else {}),
    }


def reason(c: dict, cov: dict, pin: dict) -> str:
    parts = []
    if cov["corridor"]:
        corr = Counter(pin["samples"][u]["corridor"] for u in cov["corridor"]).most_common(1)[0][0]
        km = sum(pin["samples"][u]["len_km"] for u in cov["corridor"])
        parts.append(f"closes {km:.0f} km of {corr} DC-charging gap (20 km norm)")
    if cov["urban"]:
        parts.append("fills an uncovered 1 km urban-proxy cell")
    if cov["settlement"]:
        towns = [pin["settlements"][u]["name"] for u in cov["settlement"] if pin["settlements"][u]["place"] in ("city", "town")]
        txt = f"reaches {len(cov['settlement'])} under-served settlements"
        if towns:
            txt += f" incl. {', '.join(sorted(t for t in towns if t)[:3])}"
        parts.append(txt)
    return "; ".join(parts) if parts else "no new coverage"


def run_planner(inp: Any, cfg: dict, sites: list[dict], pin: dict, unit_demand: dict, mode: str, budget: float,
                cands: list[dict] | None = None, family_weights: dict | None = None, detour: float | None = None,
                radius_km: float | None = None, cost_factor: float = 1.0, count_budget: bool = False,
                prior: str = "settlement_weight", preselected_ids: list[str] | None = None, floor: int | None = None) -> dict[str, Any]:
    if cands is None:
        cands, _ = build_candidates(inp, cfg, sites)
    du = demand_units(cfg, sites, pin, unit_demand, mode, detour, radius_km, prior)
    cover = coverage_sets(cands, cfg, pin, du)
    per_cat = {c: COST.site_cost(cfg, c) for c in ("A", "B", "C")}
    if count_budget:
        costs = [1.0] * len(cands)
        subsidy = [per_cat[c["category"]]["eligible_subsidy_modelled"] for c in cands]
        cap = None
    else:
        costs = [per_cat[c["category"]]["public_cost"] * cost_factor for c in cands]
        subsidy = [per_cat[c["category"]]["eligible_subsidy_modelled"] * cost_factor for c in cands]
        cap = cfg["planner"]["category_a_share_cap"]["value"]
    fw = family_weights or {f: cfg["planner"]["family_weights"][f] for f in FAMILIES}
    pb = Problem(cands, cover, du, fw, costs, subsidy, cap)
    pos = {c["candidate_id"]: i for i, c in enumerate(cands)}
    locked = cfg["planner"].get("locks", {}).get("locked", [])
    ids = [*(preselected_ids or []), *[x for x in locked if x not in (preselected_ids or [])]]
    drops = getattr(inp, "candidate_drops", {})
    lock_warnings = [f"{x} is locked but not planned: {drops.get(x, 'not a candidate premise')}" for x in locked if x not in pos]
    pre = [pos[c] for c in ids if c in pos]
    floor = unit_floor(cfg) if floor is None else floor
    order = list(unit_demand)  # the forecast's district-unit order, as the browser's M.units
    pre += floor_picks(pb, pre, floor, order)
    res = greedy(pb, budget, pre)
    res["warnings"] = [*lock_warnings, *res["warnings"]]
    res["floor"] = floor_report(pb, res["chosen"], floor, order)
    return {"problem": pb, "result": res, "du": du, "cands": cands, "per_cat": per_cat}


EVIDENCE_DATES = {
    "premise": "OSM extract S21/S23, 2026-10-23",
    "charger_supply": "BEE list S15 (data to 2025-10-26); Open Charge Map S13 (2026-11-29); OSM S10 (2026-10-25)",
    "registrations": "VAHAN dashboard exports S29, retrieved 2026-10-26 (through 2026-09)",
    "costs_and_categories": "S34 operational guidelines (26 Sep 2025) and FAQ (last modified 23 Dec 2025)",
    "norms": "S33 MoP guidelines (17 Sep 2024)",
}


def stability_class(freq: float | None) -> str | None:
    if freq is None:
        return None
    return "stable" if freq >= 0.8 else ("moderately stable" if freq >= 0.5 else "sensitive")


GRID_KM = {"osm": "nearest_substation_km", "kptcl_existing": "kptcl_km", "kptcl_with_proposed": "kptcl_any_km"}
GRID_LABEL = {"osm": "OSM substation", "kptcl_existing": "KPTCL substation (existing)", "kptcl_with_proposed": "KPTCL substation (existing or proposed)"}


def s68_context(inp: Any, cfg: dict):
    """Per-location S68 attributes (K-GIS): nearest KPTCL station by status, nearest BESCOM DT and nearest DT rated at
    least decision.dt_screen.rating_min (unit not stated), ESCOM section, ULB and KIADB estate. Distances are straight line."""
    s68, dts = inp.s68, cfg["decision"]["dt_screen"]
    key = (dts["rating_min"], dts["search_km"])
    if getattr(inp, "_s68_ctx", (None,))[0] == key:  # build_candidates runs in loops (stability, backtest)
        return inp._s68_ctx[1]
    ex = [r for r in s68["kptcl"] if r["status"] == "existing"]
    pr = [r for r in s68["kptcl"] if r["status"] == "proposed"]
    ex_idx = geo.SpatialIndex([(r["lat"], r["lon"]) for r in ex])
    pr_idx = geo.SpatialIndex([(r["lat"], r["lon"]) for r in pr])
    dt_idx = geo.SpatialIndex([(d[0], d[1]) for d in s68["dt"]])
    big = [d for d in s68["dt"] if d[2] is not None and d[2] >= dts["rating_min"]]
    big_idx = geo.SpatialIndex([(d[0], d[1]) for d in big])

    def at(lat: float, lon: float) -> dict:
        e, p = ex_idx.nearest(lat, lon, max_km=100), pr_idx.nearest(lat, lon, max_km=100)
        d, b = dt_idx.nearest(lat, lon, max_km=dts["search_km"]), big_idx.nearest(lat, lon, max_km=dts["search_km"])
        sec, ulb, kia = s68["escom"].locate(lat, lon), s68["ulb"].locate(lat, lon), s68["kiadb"].locate(lat, lon)
        any_km = min([x[1] for x in (e, p) if x] or [None]) if (e or p) else None
        return {"kptcl_km": C.rnd(e[1], 3) if e else None, "kptcl_kv": ex[e[0]]["voltage_kv"] if e else None,
                "kptcl_name": ex[e[0]]["name"] if e else None,
                "kptcl_proposed_km": C.rnd(p[1], 3) if p else None, "kptcl_proposed_kv": pr[p[0]]["voltage_kv"] if p else None,
                "kptcl_any_km": C.rnd(any_km, 3) if any_km is not None else None,
                "dt_m": round(d[1] * 1000) if d else None, "dt_rating": s68["dt"][d[0]][2] if d else None,
                "dt_feeder": s68["dt"][d[0]][3] if d else None, "dt_substation": s68["dt"][d[0]][4] if d else None,
                "dt_rated_m": round(b[1] * 1000) if b else None,
                "escom": sec["escom"] if sec else None, "escom_section": sec["section"] if sec else None,
                "dt_section_dts": sec["bescom_dt_count"] if sec else None,
                "ulb": ulb["name"] if ulb else None, "ulb_type": (ulb["town_type"] or "").strip() or None if ulb else None,
                "kiadb_estate": kia["name"] if kia else None}
    memo: dict = {}

    def cached(lat: float, lon: float) -> dict:
        if (lat, lon) not in memo:
            memo[(lat, lon)] = at(lat, lon)
        return memo[(lat, lon)]
    inp._s68_ctx = (key, cached)
    return cached


S69_FIELDS = {  # candidate key -> (point_context column, type)
    "govt_land_pct": ("govt_land_pct_of_parcel", float), "govt_parcel": ("govt_parcel_village_survey", str),
    "ug11kv_m": ("bescom_ug11kv_m", int), "ug11kv_feeder": ("bescom_ug11kv_feeder", str),
    "ipds_dt_m": ("ipds_dt_m", int), "govt_building_m": ("govt_building_m", int),
    "hub_m": ("transport_hub_m", int), "hub_kind": ("transport_hub_kind", str),
    "nres_2020": ("ghsl_nres_m2_within_500m_2020", int), "nres_2010": ("ghsl_nres_m2_within_500m_2010", int),
    "smod": ("ghsl_smod_2020", int),
}


def s69_context(inp: Any):
    """S69 evidence at a candidate location, joined on the exact coordinates read from the source files (7 decimals).
    A location missing from S69 gets None for every field (it was not in the builder's point set)."""
    table = inp.s69["context"]

    def at(lat: float, lon: float) -> dict:
        r = table.get(f"{lat:.7f},{lon:.7f}")
        out = {}
        for k, (col, typ) in S69_FIELDS.items():
            v = r.get(col) if r else None
            out[k] = None if v in (None, "") else (int(float(v)) if typ is int else typ(v))
        return out
    return at


def land_screen(c: dict, cfg: dict) -> str:
    """Public premise or government land (S69): 'public premise', 'government land (n% of parcel)', 'not public' (in a
    parcel with a smaller government share) or 'no government parcel recorded' (the K-GIS layer lists only parcels with
    some government extent; 64,674 of them have no geometry). Ownership only: not legal availability, access or consent."""
    ls = cfg["decision"]["land_screen"]
    if c["kind"] in ls["public_kinds"] or (c["kind"] == "parking" and c["category"] == "B"):
        return "public premise"
    pct = c.get("govt_land_pct")
    if pct is None:
        return "no government parcel recorded"
    return f"government land ({pct:g}% of parcel)" if pct >= ls["govt_land_pct_min"] else "not public"


def land_screen_pass(c: dict, cfg: dict) -> bool:
    return land_screen(c, cfg).startswith(("public premise", "government land"))


def land_context(c: dict, cfg: dict) -> dict:
    """S69 land, network and activity context for a proposal (evidence leads, never availability or capacity)."""
    gr = None
    if c.get("nres_2020") is not None and c.get("nres_2010"):
        gr = C.rnd(c["nres_2020"] / c["nres_2010"], 3)
    return {"land_screen": land_screen(c, cfg), "govt_land_pct_of_parcel": c.get("govt_land_pct"),
            "govt_parcel_village_survey": c.get("govt_parcel"),
            "nearest_bescom_ug11kv_cable_m": c.get("ug11kv_m"), "ug11kv_feeder": c.get("ug11kv_feeder"),
            "nearest_ipds_dt_m": c.get("ipds_dt_m"), "nearest_govt_building_m": c.get("govt_building_m"),
            "nearest_transport_hub": {"m": c.get("hub_m"), "kind": c.get("hub_kind")},
            "ghsl_nres_m2_within_500m": {"2020": c.get("nres_2020"), "2010": c.get("nres_2010"), "ratio_2020_2010": gr},
            "ghsl_smod_2020": c.get("smod"),
            "source": "S69: K-GIS Govt Land Extent, BESCOM 11 kV UG cables, IPDS transformers, govt buildings, transport premises (retrieved 2026-12-10/11); GHSL R2023A NRES and SMOD (CC BY 4.0). Straight-line distances; ownership is not availability; proximity is not capacity."}


def grid_km(c: dict, cfg: dict) -> float | None:
    return c.get(GRID_KM[cfg["decision"]["grid_basis"]["value"]])


def dt_screen(c: dict, cfg: dict) -> str:
    """BESCOM DT screen (S68): pass / fail / no data (outside BESCOM, or a BESCOM section the DT layer does not cover)."""
    if c.get("escom") != "BESCOM":
        return "no DT data (outside BESCOM)"
    if not c.get("dt_section_dts"):
        return "no DT data (section not in the DT layer)"
    m, r = c.get("dt_rated_m"), cfg["decision"]["dt_screen"]
    return "pass" if m is not None and m <= r["radius_m"] else "fail"


def grid_context(c: dict, cfg: dict) -> dict:
    """S68 K-GIS context for a proposal (estimates and screens, never capacity)."""
    return {"nearest_kptcl_existing": {"km": c["kptcl_km"], "voltage_kv": c["kptcl_kv"], "name": c["kptcl_name"]},
            "nearest_kptcl_proposed": {"km": c["kptcl_proposed_km"], "voltage_kv": c["kptcl_proposed_kv"],
                                       "note": "proposed in K-GIS; no sanction year, status or date"},
            "nearest_bescom_dt": {"m": c["dt_m"], "rating_unit_not_stated": c["dt_rating"], "feeder": c["dt_feeder"],
                                  "substation": c["dt_substation"]} if c["dt_m"] is not None else None,
            "dt_screen": dt_screen(c, cfg), "escom": c["escom"], "escom_section": c["escom_section"],
            "ulb": c["ulb"], "ulb_type": c["ulb_type"], "kiadb_estate": c["kiadb_estate"],
            "source": "S68 K-GIS layers (KPTCL, BESCOM, ESCOM sections, ULB towns, KIADB), retrieved 2026-12-10; straight-line distances"}


def grid_risk(km: float | None, cfg: dict) -> str:
    b = cfg["decision"]["grid_risk_bands_km"]
    if km is None:
        return f"unknown (no {GRID_LABEL[cfg['decision']['grid_basis']['value']]} within 100 km)"
    return "low" if km <= b["low"] else ("medium" if km <= b["medium"] else "high")


def site_records(pr: dict, pin: dict, freq: dict[str, float] | None = None, drops: dict[str, list] | None = None,
                 cfg: dict | None = None, unit_fc: dict | None = None) -> list[dict]:
    pb, res = pr["problem"], pr["result"]
    out = []
    pts = pin["settlements"]
    unit_w = defaultdict(float)
    for p in pts:
        unit_w[p["unit_key"]] += p["weight"]
    e = cfg["energy"] if cfg else None
    for rank, i in enumerate(res["chosen"], 1):
        c = pb.cands[i]
        cov = pb.cover[i]
        cost = pr["per_cat"][c["category"]]
        out.append({
            "rank": rank,
            "proposal_id": f"KA-PROP-{rank:04d}",
            "candidate_id": c["candidate_id"], "osm_id": c["osm_id"], "premise_kind": c["kind"],
            "name": c["name"], "brand_or_operator": c["brand"],
            "lat": C.rnd(c["lat"], 6), "lon": C.rnd(c["lon"], 6), "geometry_note": c["geometry_note"],
            "census_code": c["census_code"], "unit_key": c["unit_key"],
            "reason": reason(c, cov, pin),
            "intervention": "build new public charging site",
            "configuration": "1 x CCS-II 60 kW + 1 x LEV 12 kW (planned; S34 Table 1 connector types)",
            "marginal_gain": C.rnd(res["gains"].get(i, 0.0), 6),
            "covers": {"corridor_gap_km": C.rnd(sum(pin["samples"][u]["len_km"] for u in cov["corridor"]), 2),
                       "urban_gap_cells": len(cov["urban"]), "underserved_settlements": len(cov["settlement"]),
                       **({"underserved_population": C.rnd(sum(pts[u]["population"] for u in cov["settlement"]), 0)}
                          if pts and pts[0].get("population") is not None else {})},
            "pm_edrive_category_modelled": c["category"], "category_basis": c["category_basis"],
            "cost_inr_lakh": {k: cost[k] for k in ("total_project_cost", "eligible_subsidy_modelled", "other_public_funding", "public_cost", "operator_contribution")},
            "nearest_listed_car_site_km": c["nearest_car_site_km"], "nearest_listed_car_site_grade": c["nearest_car_site_grade"],
            "nearest_osm_substation_km": c["nearest_substation_km"],
            **({"grid_and_location_context": grid_context(c, cfg)} if cfg and "kptcl_km" in c else {}),
            **({"land_and_activity_context": land_context(c, cfg)} if cfg and "govt_land_pct" in c else {}),
            "confidence_rubric": {
                "host_premise": f"OSM-mapped {c['kind']} ({c['geometry_note']}); land availability not checked",
                "category_evidence": "default (verify)" if c["category_basis"].startswith(("no ", "default")) else "OSM tag",
                "nearby_supply_evidence": f"nearest listed car-capable site is grade {c['nearest_car_site_grade']}" if c["nearest_car_site_grade"] else "no listed car-capable site",
                "demand_basis": "registering-office estimate (efficiency) or place-type proxy (equity); no located demand",
                "grid": f"nearest {GRID_LABEL[cfg['decision']['grid_basis']['value']] if cfg else 'OSM substation'} distance only; capacity unknown",
            },
            "stability_selection_frequency": C.rnd(freq.get(c["candidate_id"], 0.0), 3) if freq else None,
            "drops_out_under": drops.get(c["candidate_id"], []) if drops else None,
            "stability_class": stability_class(freq.get(c["candidate_id"], 0.0)) if freq else None,
            **(proposal_detail(c, cov, pin, cfg, unit_fc, unit_w, e) if cfg else {}),
            "tier": "model-selected candidate",
            "checks_before_building": [
                "land or host consent", "DISCOM demand note and connection timeline", "nodal-agency category decision",
                "24-hour unrestricted public access", "maintenance owner and uptime clause", "field visit",
            ],
        })
    return out


_NEW_SITE: dict[int, tuple[dict, dict]] = {}  # id -> (cfg kept alive so the id is not reused, result)


def new_site_practical(cfg: dict) -> dict[str, float]:
    """Practical kWh/day of the planned site (one CCS-II gun + one LEV gun) per level; same for every site, so cached."""
    import copy

    from evinfra.prediction import requirements as R

    hit = _NEW_SITE.get(id(cfg))
    if hit is None or hit[0] is not cfg:
        out = {}
        for lvl in ("low", "base", "high"):
            c2 = copy.deepcopy(cfg)
            c2["energy"]["capacity_model"]["levels"] = {**c2["energy"]["capacity_model"]["levels"], "service": lvl, "power": lvl}
            a = cfg["energy"]["availability"][lvl]
            out[lvl] = C.rnd(sum(R.new_charger_practical(fam, float(t["type"].split()[-2]), key, {}, c2, a) * t["count"]
                                 for t in cfg["planner"]["site_configuration"]["evse"]
                                 for fam, key in [("lev", "lev") if t["type"].startswith("LEV") else ("car", "dc_car")]), 1)
        _NEW_SITE[id(cfg)] = (cfg, out)
    return _NEW_SITE[id(cfg)][1]


def proposal_detail(c: dict, cov: dict, pin: dict, cfg: dict, unit_fc: dict | None, unit_w: dict, e: dict) -> dict[str, Any]:
    """Design doc site-card fields that need configuration: segments, gaps, ranges, access, grid, evidence."""
    S = cfg["norms"]["highway_spacing_km"]["value"]
    corr_km = sum(pin["samples"][u]["len_km"] for u in cov["corridor"])
    towns = [pin["settlements"][u]["name"] for u in cov["settlement"] if pin["settlements"][u]["place"] in ("city", "town")]
    gaps = []
    if cov["corridor"]:
        gaps.append({"gap": "policy (corridor spacing, S33 11(1)(b))", "km": C.rnd(corr_km, 1),
                     "severity": "high" if corr_km >= S else "medium"})
    if cov["urban"]:
        gaps.append({"gap": "policy (1 km urban grid, S33 11(1)(a))", "cells": len(cov["urban"]), "severity": "medium"})
    if cov["settlement"]:
        gaps.append({"gap": "access (no car-capable site within 10 km road-equivalent)", "settlements": len(cov["settlement"]),
                     "towns_cities": len(towns), "severity": "high" if towns or len(cov["settlement"]) >= 20 else "medium"})
    reach = {}
    if unit_fc:
        for q in ("p10", "p50", "p90"):
            tot = 0.0
            for u in cov["settlement"]:
                uk = pin["settlements"][u]["unit_key"]
                if uk in unit_fc and unit_w[uk] > 0:
                    tot += float(unit_fc[uk][f"next_12_months_{q}"]) * pin["settlements"][u]["weight"] / unit_w[uk]
            reach[q] = C.rnd(tot, 0)
    evse = cfg["planner"]["site_configuration"]["evse"]
    kw = sum(int(t["type"].split()[-2]) * t["count"] for t in evse)
    if e["capacity_model"]["value"] == "layered":
        cap = new_site_practical(cfg)
        cap_note = "practical kWh/day of the new guns (layered model: availability x 24 h x vehicle power x busy-hour occupancy) at low/base/high service standard and vehicle power"
    else:
        cap = {lvl: C.rnd(kw * e["hours_per_day"]["base"] * e["utilisation"][lvl] * e["availability"][lvl], 1)
               for lvl in ("low", "base", "high")}
        cap_note = "connected kW x hours x utilisation x availability at low/base/high"
    return {
        "segments_served": {"car_private, car_cab": "CCS-II 60 kW gun", "two_wheeler, two_wheeler_hire, e_auto": "LEV 12 kW gun",
                            "evidence_level": "registering-office estimate (S35 by crosswalk unit); no located demand"},
        "gaps_addressed": gaps,
        "chargers": [{"class": t["type"], "count": t["count"]} for t in cfg["planner"]["site_configuration"]["evse"]],
        "connected_kw": kw,
        "demand_range_new_bev_registrations_next_12m_in_reach": {**reach, "status": C.MODELLED,
                                                                 "note": "unit registrations spread over covered under-served settlements by place type (estimate)"},
        "capacity_range_kwh_day": {**cap, "status": C.ASSUMPTION, "note": cap_note},
        "access_hours": {"current": "unknown (new site)",
                         "required": "24 hours" if cov["corridor"] else "published access hours; 24 hours where it serves a night-time gap"},
        "grid_connection_risk": {"band": grid_risk(grid_km(c, cfg), cfg), "basis": cfg["decision"]["grid_basis"]["value"],
                                 "distance_km": grid_km(c, cfg), "nearest_osm_substation_km": c["nearest_substation_km"],
                                 "note": "distance band only; substation capacity and feeder loading are unknown"},
        "source_evidence_dates": EVIDENCE_DATES,
        "proposal_conditions": cfg["decision"]["proposal_conditions"],
    }


def run(inp: Any, sites: list[dict], pin: dict, fc: dict, cfg: dict | None = None) -> dict[str, Any]:
    cfg = cfg or inp.cfg
    pcfg = cfg["planner"]
    unit_demand = {u: float(v["next_12_months_p50"]) for u, v in fc["district_units"]["units"].items()}
    cands, excluded = build_candidates(inp, cfg, sites)
    budget = pcfg["budgets_inr_lakh"]["value"]
    portfolios = {}
    base_runs = {}
    for mode in pcfg["modes"]:
        pr = run_planner(inp, cfg, sites, pin, unit_demand, mode, budget, cands=cands)
        base_runs[mode] = pr
        pb, res = pr["problem"], pr["result"]
        bl = baselines(pb, budget, cfg, pin["cells"], unit_demand, pcfg["random_seed"])
        bl_out = {}
        for k, v in bl.items():
            if k == "random":
                bl_out[k] = {kk: (C.rnd(vv, 6) if isinstance(vv, float) else vv) for kk, vv in v.items() if not kk.startswith("_")}
            else:
                bl_out[k] = {"objective": C.rnd(v["objective"], 6), **measures(pb, v["chosen"], pr["du"], pin, sites),
                             **({"note": v["note"]} if "note" in v else {})}
        portfolios[mode] = {
            "mode": mode,
            "budget_inr_lakh": budget,
            "algorithm": {"used": res["used"], "greedy_objective": C.rnd(res["greedy_objective"], 6),
                          "best_single_objective": C.rnd(res["best_single_objective"], 6),
                          "guarantee": ">= 1/2 (1 - 1/e) ~ 0.316 of the optimum for the budget constraint (Khuller, Moss and Naor 1999); the Category A cap is an additional side constraint"},
            "measures": measures(pb, res["chosen"], pr["du"], pin, sites),
            "baselines": bl_out,
            "beats_all_baselines": all(res["objective"] > (v["objective_p95"] if k == "random" else v["objective"]) for k, v in bl_out.items()),
            "demand_unit_totals": {f: {"units": len(pr["du"][f]), "weight": C.rnd(sum(pr["du"][f].values()), 3)} for f in FAMILIES},
        }
    # budget curve (efficiency and equity)
    curve = []
    for b in pcfg["budgets_inr_lakh"]["curve"]:
        row = {"budget_inr_lakh": b}
        for mode in pcfg["modes"]:
            pb = base_runs[mode]["problem"]
            res = greedy(pb, b)
            bl = baselines(pb, b, cfg, pin["cells"], unit_demand, pcfg["random_seed"])
            row[mode] = {"sites": len(res["chosen"]), "objective": C.rnd(res["objective"], 6),
                         "random_mean": C.rnd(bl["random"]["objective_mean"], 6),
                         "random_p95": C.rnd(bl["random"]["objective_p95"], 6),
                         "best_other_baseline": C.rnd(max(v["objective"] for k, v in bl.items() if k != "random"), 6),
                         "beats_random_p95": res["objective"] > bl["random"]["objective_p95"]}
        curve.append(row)
    # sensitivity (efficiency mode): Jaccard of the selected set across a parameter grid
    base_set = {base_runs["efficiency"]["problem"].cands[i]["candidate_id"] for i in base_runs["efficiency"]["result"]["chosen"]}
    variants = []
    for f in cfg["access"]["detour_factor"]["sensitivity"]:
        if f != cfg["access"]["detour_factor"]["value"]:
            variants.append((f"detour {f}", {"detour": f}))
    for r in (5, 20):
        variants.append((f"settlement radius {r} km", {"radius_km": r}))
    for name, fw in (("corridor weight x2", {"corridor": 2, "urban": 1, "settlement": 1}),
                     ("urban weight x2", {"corridor": 1, "urban": 2, "settlement": 1}),
                     ("settlement weight x2", {"corridor": 1, "urban": 1, "settlement": 2})):
        variants.append((name, {"family_weights": fw}))
    for cf in (0.7, 1.3):
        variants.append((f"public cost x{cf}", {"cost_factor": cf}))
    for bf in (0.8, 1.2):
        variants.append((f"budget x{bf}", {"budget": budget * bf}))
    spatial_priors(inp, pin, cfg)
    active = cfg["access"]["settlement_weighting"]["value"]
    for pr_name in cfg["demand_evidence"]["spatial_priors"]:
        if pr_name not in ("settlement_weight", active):  # the active weighting is the base run itself
            variants.append((f"spatial prior: {pr_name}", {"prior": pr_name}))
    sens = []
    freq = Counter()
    drops = defaultdict(list)
    for name, kw in variants:
        b = kw.pop("budget", budget)
        pr = run_planner(inp, cfg, sites, pin, unit_demand, "efficiency", b, cands=cands, **kw)
        chosen = {pr["problem"].cands[i]["candidate_id"] for i in pr["result"]["chosen"]}
        for cid in chosen:
            freq[cid] += 1
        for cid in base_set - chosen:
            drops[cid].append(name)
        sens.append({"variant": name, "sites": len(chosen), "jaccard_with_base": C.rnd(C.jaccard(base_set, chosen), 4),
                     "objective": C.rnd(pr["result"]["objective"], 6)})
    nvar = len(variants)
    freq_share = {cid: freq[cid] / nvar for cid in freq}
    # Design doc Table 10 test D (data stress): drop 20% of listed sites, duplicate 10%, shift
    # registrations by a factor in [0.8, 1.2] per unit; report how much of the portfolio holds.
    rng = random.Random(pcfg["random_seed"] + 7)
    public_ids = sorted(s["site_id"] for s in sites if s["access"] != "restricted")
    drop = set(rng.sample(public_ids, round(0.2 * len(public_ids))))
    by_id = {s["site_id"]: s for s in sites}
    dups = [{**by_id[i], "site_id": f"{i}-DUP", "lat": by_id[i]["lat"] + 0.0001}
            for i in rng.sample(public_ids, round(0.1 * len(public_ids)))]
    shifted = {u: v * rng.uniform(0.8, 1.2) for u, v in sorted(unit_demand.items())}
    stress = []
    for name, s_sites, ud in (("drop 20% of listed sites", [s for s in sites if s["site_id"] not in drop], unit_demand),
                              ("duplicate 10% of listed sites", sites + dups, unit_demand),
                              ("registrations x U(0.8, 1.2) per unit", sites, shifted)):
        c2, _ = build_candidates(inp, cfg, s_sites)
        pr = run_planner(inp, cfg, s_sites, pin, ud, "efficiency", budget, cands=c2)
        chosen = {pr["problem"].cands[i]["candidate_id"] for i in pr["result"]["chosen"]}
        stress.append({"variant": name, "sites": len(chosen), "jaccard_with_base": C.rnd(C.jaccard(base_set, chosen), 4),
                       "base_sites_kept": len(base_set & chosen)})
    unit_fc = fc["district_units"]["units"]
    sites_eff = site_records(base_runs["efficiency"], pin, freq_share, drops, cfg, unit_fc)
    sites_eq = site_records(base_runs["equity"], pin, None, None, cfg, unit_fc)
    overlap = C.jaccard({s["candidate_id"] for s in sites_eff}, {s["candidate_id"] for s in sites_eq})
    return {
        "stage": "6_planner",
        "schema_version": "2.0.0",
        "title": "Budgeted site portfolio (model-selected candidates)",
        "candidates": {"count": len(cands), "by_kind": dict(Counter(c["kind"] for c in cands)),
                       "by_category": dict(Counter(c["category"] for c in cands)), "excluded": excluded},
        "objective_definition": __doc__.split("Demand units")[1].split("Algorithm")[0].strip(),
        "portfolios": portfolios,
        "budget_curve": curve,
        "sensitivity_efficiency": {"variants": sens,
                                   "median_jaccard": C.rnd(C.quantile([v["jaccard_with_base"] for v in sens], 0.5), 4),
                                   "sites_selected_in_every_variant": sum(1 for s in sites_eff if s["stability_selection_frequency"] == 1.0),
                                   "stability_classes": dict(Counter(s["stability_class"] for s in sites_eff)),
                                   "selection_frequency": {cid: C.rnd(v, 3) for cid, v in sorted(freq_share.items())},
                                   "rule": "stable >= 0.8 of variants; moderately stable >= 0.5; sensitive < 0.5"},
        "efficiency_vs_equity_jaccard": C.rnd(overlap, 4),
        "stress_test_d": {"test": "Design doc Table 10 test D: drop 20% of chargers, duplicate 10%, shift registrations by +-20%; recommendations should mostly hold",
                          "pass_rule": "none was fixed in Design doc; Jaccard similarity and sites kept are reported",
                          "variants": stress},
        "sites": {"efficiency": sites_eff, "equity": sites_eq},
        "labels": [
            "Every site is a model-selected candidate: land, grid connection, ownership, category and access are not verified.",
            "Budgets are illustrative planner inputs, not proposed or sanctioned amounts.",
            "Efficiency-mode demand is spread from registering-office totals by settlement place type: an estimate, not located demand.",
        ],
        "status": C.MODELLED,
    }


def geojson(plan: dict, mode: str = "efficiency") -> dict:
    feats = []
    for s in plan["sites"][mode]:
        props = {k: v for k, v in s.items() if k not in ("lat", "lon", "checks_before_building", "confidence_rubric")}
        props["cost_public_inr_lakh"] = s["cost_inr_lakh"]["public_cost"]
        props.pop("cost_inr_lakh")
        props.pop("covers")
        props["covers_corridor_gap_km"] = s["covers"]["corridor_gap_km"]
        props["covers_underserved_settlements"] = s["covers"]["underserved_settlements"]
        if "underserved_population" in s["covers"]:
            props["covers_underserved_population_est"] = s["covers"]["underserved_population"]
        props["drops_out_under"] = "; ".join(s["drops_out_under"] or [])
        feats.append({"type": "Feature", "geometry": {"type": "Point", "coordinates": [s["lon"], s["lat"]]}, "properties": props})
    return {"type": "FeatureCollection", "name": f"karnataka_portfolio_{mode}",
            "crs_note": "WGS84 (EPSG:4326) longitude, latitude", "features": feats}
