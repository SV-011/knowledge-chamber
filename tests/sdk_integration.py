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


    def test_eos_card_uses_packaged_projection_without_writes(self):
        from stegverse.kv_assistant.eos_app import EOSApp
        from unittest.mock import patch
        import types
        app = EOSApp(str(self.root / "app"), None,
                     [(self.kv.kv_id, str(self.root), "owner")])
        before = (self.root / "kv_assistant_chain.jsonl").read_bytes()
        with patch.dict(sys.modules, {"projection": types.ModuleType("unrelated")}):
            card = app.projection_card(self.kv.kv_id)
        self.assertEqual("FRESH", card["standing"])
        self.assertEqual(self.kv.kv_id, card["kv_id"])
        self.assertEqual(before, (self.root / "kv_assistant_chain.jsonl").read_bytes())

    def test_installer_cli_closes_readers(self):
        from contextlib import redirect_stdout
        import gc
        import io
        import warnings
        with warnings.catch_warnings(record=True) as captured, redirect_stdout(io.StringIO()):
            warnings.simplefilter("always", ResourceWarning)
            inputs = self.root / "test_inputs"
            inputs.mkdir()
            (inputs / "member.txt").write_text("test")
            target = str(self.root / "sandbox")
            self.assertEqual(0, ci.main(["install", "--root", target,
                                        "--capability", "test", "--apparatus", str(inputs)]))
            self.assertEqual(0, ci.main(["prove", "--root", target]))
            gc.collect()
        self.assertFalse([r for r in captured if r.category is ResourceWarning])

    def priced(self, price=7):
        return projection.derive(self.kv, {"scope": "compensable",
                                          "price_microusd": price}, issue=False)

    def payments(self):
        return [r for r in self.kv.chain.entries if r.get("act_kind") == "projection_payment"]

    def test_price_must_be_positive_integer(self):
        for price in (None, 0, -1, 1.5, True, "7"):
            with self.subTest(price=price), self.assertRaises(ValueError):
                self.priced(price)

    def test_rejected_amount_never_records_payment(self):
        p = self.priced()
        for i, value in enumerate((None, 0, -1, 1.5, True, "7", 6)):
            result = projection.access(p, self.kv, "test", f"deny-{i}",
                                       {"act_id": f"pay-{i}", "amount": value})
            self.assertFalse(result["released"])
            self.assertEqual("underpayment" if value == 6 else "invalid_payment",
                             result["reason"])
            self.assertEqual(0, result["price_microusd"])
        self.assertEqual([], self.payments())
        refusals = [r for r in self.kv.chain.entries
                    if r.get("act_kind") == "projection_access_refused"]
        self.assertEqual(14, len(refusals))
        self.assertEqual("MATCH", self.kv.chain.replay()["verdict"])

    def test_valid_amount_replays_once(self):
        p = self.priced()
        result = projection.access(p, self.kv, "test", "read",
                                   {"act_id": "payment", "amount": 7})
        self.assertTrue(result["released"])
        self.assertEqual(["assistant", "member"], [r["side"] for r in self.payments()])
        self.assertEqual(self.payments()[0]["hash"], result["payment_hash"])
        reopened = KVAssistantResident(str(self.root))
        self.assertEqual(result, projection.access(p, reopened, "test", "read-again"))
        self.assertEqual("MATCH", reopened.chain.replay()["verdict"])

    def test_changed_price_is_refused(self):
        p = self.priced()
        p["price_microusd"] = 1
        result = projection.access(p, self.kv, "test", "read",
                                   {"act_id": "payment", "amount": 1})
        self.assertEqual("invalid_payment_rule", result["reason"])
        self.assertFalse(self.payments())


    def test_interrupted_pair_does_not_release(self):
        p = self.priced()
        self.kv.chain.append({"kind": "receipt", "side": "assistant",
                              "act_kind": "projection_payment", "act_id": "unfinished",
                              "amount": 7, "refs": {"rule_hash": p["rule_hash"]}})
        result = projection.access(p, self.kv, "test", "read")
        self.assertFalse(result["released"])
        self.assertEqual("no_payment_pair", result["reason"])
        self.assertEqual("MATCH", self.kv.chain.replay()["verdict"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
