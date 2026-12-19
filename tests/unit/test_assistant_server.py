"""Assistant providers and endpoint: no network, no key in any output, untrusted replies reduced to known fields."""

from __future__ import annotations

import io
import json
import os
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from unittest import mock

from evinfra.assistant import providers as P

ROOT = Path(__file__).resolve().parents[2]
ENV = {"GEMINI_API_KEY": "secret-gem", "EVINFRA_GEMINI_MODEL": "g-model", "GROQ_API_KEY": "secret-groq", "EVINFRA_GROQ_MODEL": "q-model"}
BODY = {"request": "Plan ₹50 crore", "settings": [{"id": "plan.budget"}], "units": [], "highways": []}
REPLY = json.dumps({"intent": "plan", "changes": {"plan.budget": 5000}, "cost": 1, "sites": ["invented"]})
WRAP = {"gemini": {"candidates": [{"content": {"parts": [{"text": REPLY}]}}]}, "groq": {"choices": [{"message": {"content": f"```json\n{REPLY}\n```"}}]}}


class ProviderTests(unittest.TestCase):
    def test_both_providers_give_the_same_clean_proposal_and_hide_the_key(self):
        for name, wrapped in WRAP.items():
            seen = []

            def opener(req, timeout, w=wrapped, s=seen):
                s.append(req)
                return io.BytesIO(json.dumps(w).encode())

            out = P.handle({**BODY, "provider": name}, ENV, opener=opener)
            self.assertEqual(out["proposal"], {"intent": "plan", "changes": {"plan.budget": 5000}})
            self.assertNotIn("secret", json.dumps(out) + seen[0].full_url + seen[0].data.decode())
            self.assertIn("secret", json.dumps(dict(seen[0].header_items())))

    def test_not_configured_and_bad_input_are_refused(self):
        self.assertEqual([p["configured"] for p in P.status({})], [False, False])
        self.assertNotIn("secret", json.dumps(P.status(ENV)))
        for body in ({**BODY, "provider": "gemini"}, {**BODY, "provider": "other"}, {**BODY, "provider": "groq", "request": ""}, {**BODY, "provider": "groq", "request": "x" * 1001}, [], {"provider": "groq", "request": "x"}):
            with self.assertRaises(P.ProviderError):
                P.handle(body, {})

    def test_retries_busy_services_but_not_refusals_and_never_leaks_the_reply(self):
        for code, calls in ((503, P.RETRIES + 1), (401, 1)):
            n = []

            def opener(req, timeout, c=code, k=n):
                k.append(1)
                raise urllib.error.HTTPError(req.full_url, c, "secret-groq bad key", {}, io.BytesIO(b"secret-groq"))

            with self.assertRaises(P.ProviderError) as e:
                P.handle({**BODY, "provider": "groq"}, ENV, opener=opener, sleep=lambda s: None)
            self.assertEqual(len(n), calls)
            self.assertNotIn("secret", str(e.exception))
        with self.assertRaises(P.ProviderError):
            P.parse_reply("Here is your plan: 600 sites")


class PromptTests(unittest.TestCase):
    def test_prompt_carries_the_presets_and_highway_towns(self):
        text = P.system_prompt([], [], [["NH275", ["Bengaluru", "Mysuru"]]], [["priority: Highways", {"plan.wCorridor": 3}]])
        self.assertIn('["NH275", ["Bengaluru", "Mysuru"]]', text)
        self.assertIn('["priority: Highways", {"plan.wCorridor": 3}]', text)


class EnvFileTests(unittest.TestCase):
    def setUp(self):
        sys.path.insert(0, str(ROOT / "scripts"))
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name)
        (self.dir / ".env").write_text('# note\nGEMINI_API_KEY="from-file"\nEVINFRA_GEMINI_MODEL = m1\nPATH=evil\nGROQ_API_KEY=\n', encoding="utf-8")

    def test_reads_only_the_assistant_names_and_a_set_variable_wins(self):
        import serve_local
        with mock.patch.dict(os.environ, {"EVINFRA_GEMINI_MODEL": "already", "PATH": "p"}, clear=True):
            self.assertEqual(serve_local.load_env(self.dir / ".env"), ["GEMINI_API_KEY"])
            self.assertEqual(dict(os.environ), {"EVINFRA_GEMINI_MODEL": "already", "PATH": "p", "GEMINI_API_KEY": "from-file"})
        self.assertEqual(serve_local.load_env(self.dir / "absent"), [])

    def test_hidden_files_are_never_served(self):
        import serve_local
        (self.dir / "ok.txt").write_text("fine", encoding="utf-8")
        (self.dir / ".git").mkdir()
        (self.dir / ".git" / "config").write_text("x", encoding="utf-8")
        srv = serve_local.make_server(0, root=self.dir)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)
        base = f"http://127.0.0.1:{srv.server_address[1]}"
        with urllib.request.urlopen(f"{base}/ok.txt") as r:
            self.assertEqual(r.read(), b"fine")
        for path in ("/.env", "/%2eenv", "/.ENV", "/x/../.env", "//.env", "/.env?a=1", "/.env::$DATA", "/ENV~1", "/.git/config", "/.git/"):
            for method in ("GET", "HEAD"):
                with self.assertRaises(urllib.error.HTTPError, msg=path) as e:
                    urllib.request.urlopen(urllib.request.Request(base + path, method=method))
                self.assertEqual(e.exception.code, 404, path)
                e.exception.close()


class EndpointTests(unittest.TestCase):
    def test_endpoint(self):
        sys.path.insert(0, str(ROOT / "scripts"))
        import serve_local
        srv = serve_local.make_server(0)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)
        url = f"http://127.0.0.1:{srv.server_address[1]}/api/assistant"
        with urllib.request.urlopen(url) as r:
            self.assertEqual({p["id"] for p in json.load(r)["providers"]}, {"gemini", "groq"})
        for data, ctype, code in ((b"{", "application/json", 400), (b"{}", "text/plain", 400), (json.dumps({**BODY, "provider": "nope"}).encode(), "application/json", 503)):
            with self.assertRaises(urllib.error.HTTPError) as e:
                urllib.request.urlopen(urllib.request.Request(url, data, {"Content-Type": ctype}))
            self.assertEqual(e.exception.code, code)
            e.exception.close()


class AuditLogTests(unittest.TestCase):
    """The shared record: append-only, known fields only, merged by id; off with --no-assistant."""

    def setUp(self):
        sys.path.insert(0, str(ROOT / "scripts"))
        import serve_local
        self.sl = serve_local
        self.dir = Path(tempfile.mkdtemp())
        self.addCleanup(lambda: [f.unlink() for f in self.dir.rglob("*") if f.is_file()])
        patcher = mock.patch.dict(serve_local.AUDIT, {"path": self.dir / "log" / "audit.jsonl", "on": True})
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_append_merge_and_endpoint(self):
        sl = self.sl
        sl.audit_append({"id": "a1", "request": "Plan 5 crore", "provider": "built-in", "secret_field": "x"})
        sl.audit_append({"id": "a1", "confirmed": True, "run": "r-1"})
        sl.audit_append({"id": "b2", "request": "why?"})
        lines = (self.dir / "log" / "audit.jsonl").read_text(encoding="utf-8").splitlines()
        self.assertEqual(len(lines), 3)  # nothing rewritten
        rows = sl.audit_read()
        self.assertEqual([r["id"] for r in rows], ["a1", "b2"])
        self.assertEqual((rows[0]["request"], rows[0]["confirmed"], rows[0]["run"]), ("Plan 5 crore", True, "r-1"))
        self.assertNotIn("secret_field", rows[0])
        for bad in ({}, {"id": ""}, {"id": "x" * 65}, {"id": "c", "request": 5}, []):
            with self.assertRaises(ValueError):
                sl.audit_append(bad)
        srv = sl.make_server(0)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)
        url = f"http://127.0.0.1:{srv.server_address[1]}/api/assistant/log"
        with urllib.request.urlopen(urllib.request.Request(url, json.dumps({"id": "c3", "request": "hi"}).encode(), {"Content-Type": "application/json"})) as r:
            self.assertTrue(json.load(r)["ok"])
        with urllib.request.urlopen(url) as r:
            self.assertEqual([e["id"] for e in json.load(r)["entries"]], ["a1", "b2", "c3"])
        sl.AUDIT["on"] = False
        with self.assertRaises(urllib.error.HTTPError) as e:
            urllib.request.urlopen(urllib.request.Request(url, json.dumps({"id": "d4"}).encode(), {"Content-Type": "application/json"}))
        self.assertEqual(e.exception.code, 403)
        e.exception.close()


if __name__ == "__main__":
    unittest.main()
