"""scripts/publish_data.py: which files a register row names, and the download index built from them."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
import publish_data as P  # noqa: E402

CFG = {"repo": "owner/repo", "tag": "data-test", "sources": {"T1": True}}


def row(sid, files):
    return {"dataset_id": sid, "dataset_name": f"name {sid}", "publisher": "p", "license_or_terms": "l", "source_url": "https://example.org", "local_filename": files,
            "format": "", "geography": "", "period": "", "retrieved_at": "", "status": "", "limitations": ""}


class PublishDataTests(unittest.TestCase):
    def test_prose_is_skipped_and_globs_expand(self):
        self.assertEqual(P.register_files("configs/source_register.csv; manifest: same name + .manifest.json"), ["configs/source_register.csv"])
        self.assertIn("configs/data_release.json", P.register_files("configs/*.json"))

    def test_index_lists_chosen_files_and_links_the_rest(self):
        index, uploads = P.build_index([row("T1", "configs/source_register.csv"), row("T2", "configs/data_release.json")], CFG)
        t1, t2 = index["sources"]
        self.assertEqual([f["name"] for f in t1["files"]], ["source_register.csv"])
        self.assertEqual(t1["files"][0]["url"], "https://github.com/owner/repo/releases/download/data-test/source_register.csv")
        self.assertEqual(len(t1["files"][0]["sha256"]), 64)
        self.assertEqual((t2["files"], uploads[0].name), ([], "source_register.csv"))
        self.assertIsNotNone(t2["note"])
        self.assertTrue(t1["terms_confirmed"])
        unclear = {**CFG, "unconfirmed_terms": ["T1"], "withheld": {"T2": "copyright"}}
        t1, t2 = P.build_index([row("T1", "configs/source_register.csv"), row("T2", "configs/data_release.json")], unclear)[0]["sources"]
        self.assertEqual((t1["terms_confirmed"], t2["note"]), (False, "copyright"))

    def test_preview_shows_first_rows_or_fields(self):
        csv_preview = P.preview(P.ROOT / "configs/source_register.csv")
        self.assertEqual(csv_preview["columns"][0], "dataset_id")
        self.assertEqual(len(csv_preview["rows"]), P.PREVIEW_ROWS)
        self.assertLessEqual(len(csv_preview["columns"]), P.PREVIEW_COLS)
        self.assertTrue(all(len(c) <= P.CELL for r in csv_preview["rows"] for c in r))
        self.assertEqual(P.preview(P.ROOT / "configs/data_release.json")["columns"], ["field", "value"])
        self.assertIsNone(P.preview(P.ROOT / "public/images/ev-charging-hero.jpg"))

    def test_refuses_duplicate_names_and_unknown_or_empty_sources(self):
        with self.assertRaises(SystemExit):
            P.build_index([row("T1", "configs/source_register.csv"), row("T1", "configs/source_register.csv")], CFG)
        with self.assertRaises(SystemExit):
            P.build_index([row("T2", "configs/source_register.csv")], CFG)
        with self.assertRaises(SystemExit):
            P.build_index([row("T1", "configs/not_there.csv")], CFG)
        with self.assertRaises(SystemExit):  # a withheld source cannot also be published
            P.build_index([row("T1", "configs/source_register.csv")], {**CFG, "withheld": {"T1": "copyright"}})


if __name__ == "__main__":
    unittest.main()
