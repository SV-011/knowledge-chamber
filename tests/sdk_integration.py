"""Run only from the assembled review ZIP, with python3 -I -S -B."""
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from stegverse import capability_install as ci, projection
from stegverse.kv_assistant import KVAssistantResident, capabilities, social


class Integration(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.kv = KVAssistantResident.install(str(self.root), kv_id="KV-SYNTHETIC")
        self.before = (self.root / "standing.json").read_bytes()

    def install(self, name):
        result = capabilities.ask_install(self.root, name, "yes", self.kv)
        self.assertTrue(result["installed"])
        self.assertEqual("RECONSTRUCTED", result["ledger_verdict"])
        self.assertEqual("NONE", result["standing"]["authority_effect"])
        self.assertEqual(self.before, (self.root / "standing.json").read_bytes())
        self.assertEqual("MATCH", self.kv.chain.replay()["verdict"])

    def test_exact_modules(self):
        for module in (ci, projection, capabilities, social):
            self.assertTrue(Path(module.__file__).resolve().is_relative_to(ROOT))
        self.assertIs(social._projection, projection)
        self.assertIs(capabilities._installer(), ci)

    def test_four_installs_and_restart(self):
        for name in ("projection", "messaging", "chamber", "tending"):
            self.install(name)
        proof = ci.prove_reconstruction(self.root)
        self.assertEqual(4, len(proof["projection"]))
        self.assertEqual(8, proof["ledger"]["entries"])
        self.assertEqual(4, sum(r["installed"] for r in
                                capabilities.list_capabilities(self.root)["capabilities"]))
        latest = json.loads((self.root / "capability_standing.json").read_text())
        self.assertEqual("stegverse:capability:tending:v1", latest["capability"])
        reopened = KVAssistantResident(str(self.root))
        self.assertEqual("MATCH", reopened.chain.replay()["verdict"])
        self.assertEqual(14, len(reopened.chain.entries))
        self.assertTrue(capabilities.ask_install(self.root, "projection", True, reopened)["already"])
        self.assertEqual(8, ci.prove_reconstruction(self.root)["ledger"]["entries"])

    def test_no_install_without_consent(self):
        r = capabilities.ask_install(self.root, "projection", "no", self.kv)
        self.assertFalse(r["installed"])
        self.assertFalse((self.root / ci.LEDGER).exists())
        self.assertEqual(2, len(self.kv.chain.entries))

    def test_projection_and_self(self):
        self.install("projection")
        self.install("messaging")
        self.kv.submit_act({"act_id": "q", "kind": "projection_interaction",
                            "summary": "Synthetic question", "refs": {"text": "Example"}})
        proj = projection.derive(self.kv, {"scope": "public"}, issue=False)
        self.assertEqual("FRESH", projection.verify(proj, self.kv)["state"])
        self.kv.submit_act({"act_id": "a", "kind": "projection_answer",
                            "refs": {"question_act_id": "q", "text": "Reply"}})
        self.assertEqual("STALE", projection.verify(proj, self.kv)["state"])
        messages = social.crossing_messages(self.kv, self.kv.kv_id, "local")
        self.assertEqual(["q", "a"], [m["act_id"] for m in messages])
        self.assertEqual(("SELF", "a", "SELF"),
                         (messages[0]["to"], messages[0]["answered_by"], messages[1]["from"]))

    def test_remedy_keeps_resident_standing(self):
        self.install("projection")
        (self.root / "apparatus/projection.py").write_bytes(b"synthetic change")
        self.assertEqual("DIVERGED", ci.prove_reconstruction(self.root)["verdict"])
        self.assertTrue(capabilities.remedy_capability(self.root, "projection", self.kv)["remedied"])
        self.assertEqual("RECONSTRUCTED", ci.prove_reconstruction(self.root)["verdict"])
        self.assertEqual(self.before, (self.root / "standing.json").read_bytes())
        self.assertEqual("MATCH", self.kv.chain.replay()["verdict"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
