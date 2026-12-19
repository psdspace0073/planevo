"""Intelligence Lookup layers: the packed file equals a fresh build and keeps its sources' counts.

    PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src python -m unittest tests.unit.test_lookup_layers -v
"""

import json
import unittest

from evinfra.analysis import build_lookup_layers as B


class LookupLayers(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.built = B.build()
        cls.held = json.loads(B.OUT.read_text(encoding="utf8"))
        cls.bundle = json.loads(B.IN["bundle"].read_text(encoding="utf8"))

    def test_file_is_current(self):
        self.assertEqual(self.held, json.loads(json.dumps(self.built, ensure_ascii=False)), "rerun build_lookup_layers --force")

    def test_bee_sites_join_bundle_ids(self):
        ids = {r[0] for r in self.bundle["sites"]["rows"]}
        self.assertTrue(set(self.held["bee_sites"]["sites"]) <= ids)
        self.assertLess(self.held["bee_sites"]["rows_not_joined"], 50)

    def test_counts_conserved(self):
        dt = self.held["dt"]
        self.assertEqual(sum(sum(v) for v in dt["by_census_code"].values()) + dt["outside_districts"], dt["total"])
        self.assertEqual(len(self.held["census"]["by_census_code"]), 30)  # Census 2011 districts, Vijayanagar inside Ballari
        self.assertEqual(len(self.held["commercial"]["rows"]), 855)  # S72


if __name__ == "__main__":
    unittest.main()
