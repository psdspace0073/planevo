"""Public-access eligibility of candidate premises (evinfra.prediction.eligibility)."""

from __future__ import annotations

import copy
import json
import unittest

from evinfra.prediction import common as C
from evinfra.prediction import eligibility as EL

CFG = C.load_config()
RULES = CFG["planner"]["eligibility"]
BUNDLE = C.ROOT / "outputs/dynamic/engine_bundle.json"


def status(kind, name=None, zone=None, rules=RULES, **tags):
    return EL.classify(kind, {"@id": "way/1", "name": name, **tags}, zone, EL.compile_rules(rules))[:2]


class ClassifyTests(unittest.TestCase):
    def test_default_exclusions(self):
        for got, want in (
            (status("police", "Ramanagara Prison"), ("excluded", "prison")), (status("public_building", "District Jail Office"), ("excluded", "prison")),
            (status("fuel", "HP", zone="defence"), ("excluded", "defence")), (status("post_office", "Post Office", zone="defence"), ("excluded", "defence")),
            (status("parking", "CAIR Parking"), ("excluded", "defence")), (status("police", None), ("excluded", "police")), (status("public_building", "SP Office"), ("excluded", "police")),
            (status("parking", "Infosys Parking Lot"), ("excluded", "campus")), (status("parking", "Staff Car Parking", access="yes"), ("excluded", "private")), (status("fuel", "Indian Oil", access="private"), ("excluded", "private")),
        ):
            self.assertEqual(got, want)

    def test_places_open_to_the_public_stay_eligible(self):
        for kind, name, tags in (("public_building", "Taluk Office, Udupi", {}), ("public_building", "Income Tax Department", {}), ("townhall", "Sulya Town Hall", {}), ("courthouse", "Mayo Hall", {}),
                                 ("parking", "Victoria Hospital - Parking", {}), ("parking", None, {"access": "permissive"}), ("parking", "Pay and Park", {"operator": "BBMP"}), ("bus_station", None, {}), ("fuel", None, {}),
                                 ("metro_station", "ISRO (Phase-2A)", {}), ("post_office", "ISRO Layout Post Office", {}), ("bus_station", "Mundargi bus stop", {})):
            self.assertEqual(status(kind, name, **tags)[0], "eligible", name)

    def test_uncertain_premises_wait_for_confirmation(self):
        for kind, name in (("parking", None), ("parking", "Taluk Office Car Parking"), ("fire_station", "Hassan Fire Station"), ("stu_depot", "Haveri"), ("post_office", "DTDC Courier"), ("townhall", "Daivagna Kalyana Mantapa")):
            self.assertEqual(status(kind, name)[0], "unconfirmed", name)
        self.assertEqual([EL.apply_policy("unconfirmed", p) for p in ("confirmed_only", "allow_unconfirmed", "off")], [False, True, True])
        self.assertEqual([EL.apply_policy("excluded", p) for p in ("confirmed_only", "allow_unconfirmed", "off")], [False, False, True])

    def test_override_needs_access_and_permission_records(self):
        r = copy.deepcopy(RULES)
        full = {"premise_id": "way/1", "public_access_evidence": "gate open to the public, site visit", "permission_evidence": "letter 12/2026", "recorded_by": "nodal officer", "date": "2026-12-13"}
        r["overrides"] = [full]
        self.assertEqual(status("police", "Town Police Station", rules=r), ("eligible", "override"))
        for k in ("public_access_evidence", "permission_evidence", "recorded_by", "date"):
            r["overrides"] = [{**full, k: " "}]
            with self.assertRaises(C.EngineError):
                EL.compile_rules(r)


@unittest.skipUnless(BUNDLE.exists(), "bundle not built")
class SavedOutputTests(unittest.TestCase):
    def test_every_premise_has_a_reason_and_the_plan_uses_only_eligible_ones(self):
        b = json.loads(BUNDLE.read_text(encoding="utf-8"))["candidates"]
        rows = {r[0]: dict(zip(b["columns"], r)) for r in b["rows"]}
        self.assertEqual(len(rows), len(b["rows"]))
        self.assertTrue(all(r["access_status"] in EL.STATUSES and r["access_reason"] for r in rows.values()))
        pf = json.loads((C.OUT_DIR / "portfolio.json").read_text(encoding="utf-8"))
        chosen = [s["candidate_id"] for mode in pf["sites"].values() for s in mode]
        self.assertGreater(len(chosen), 100)
        self.assertEqual({rows[c]["access_status"] for c in chosen}, {"eligible"})


if __name__ == "__main__":
    unittest.main()
