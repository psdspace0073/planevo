"""scripts/publish_data.py: which files a register row names, and the download index built from them."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
import publish_data as P  # noqa: E402

CFG = {"repo": "owner/repo", "tag": "data-test", "sources": {"T1": True}}


def row(sid, files):
    return {"dataset_id": sid, "dataset_name": f"name {sid}", "publisher": "p", "license_or_terms": "l", "source_url": "https://example.org", "local_filename": files}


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

    def test_refuses_duplicate_names_and_unknown_or_empty_sources(self):
        with self.assertRaises(SystemExit):
            P.build_index([row("T1", "configs/source_register.csv"), row("T1", "configs/source_register.csv")], CFG)
        with self.assertRaises(SystemExit):
            P.build_index([row("T2", "configs/source_register.csv")], CFG)
        with self.assertRaises(SystemExit):
            P.build_index([row("T1", "configs/not_there.csv")], CFG)


if __name__ == "__main__":
    unittest.main()
