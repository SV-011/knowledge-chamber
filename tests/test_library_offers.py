"""Exercise the shipped resident on temporary roots and a synthetic catalog."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from stegverse.kv_assistant import KVAssistantResident
from stegverse.kv_assistant import capabilities as api


class LibraryOffers(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "kv"
        self.kv = KVAssistantResident.install(self.root)
        self.chain = self.root / api.CHAIN_FILE
        self.catalog = Path(tmp.name) / "catalog.json"
        self.rows = [{"name": "maps", "title": "Maps", "description": "Read maps"}]
        self.catalog.write_text(json.dumps(self.rows))
        catalog = patch.object(api, "_CATALOG", self.catalog)
        catalog.start()
        self.addCleanup(catalog.stop)

    def offer(self, action=api.describe_capability):
        response = action(self.root, "maps")
        self.assertFalse(response["found"])
        self.assertIn("May I", response["offer_refresh"])
        return response["offer"]

    def test_general_and_exact_lookup(self):
        before = self.chain.read_bytes()
        self.assertIn("list", api.list_capabilities(self.root)["offer_list"])
        self.assertIn("offer_list", api.describe_capability(self.root, "  "))
        self.assertIn("offer_refresh", api.update_capability(self.root, "mess"))
        self.assertTrue(api.describe_capability(self.root, "Messaging")["found"])
        self.assertFalse(api.update_capability(self.root, "messaging")["updated"])
        self.assertEqual(before, self.chain.read_bytes())

    def test_no_implicit_approval(self):
        before = self.chain.read_bytes()
        for action in (api.describe_capability, api.update_capability):
            offer = self.offer(action)
            for answer in (None, False, 1, "no", "maybe", "install", "yes please"):
                result = api.answer_library_offer(self.kv, "maps", offer, answer)
                self.assertFalse(result["approved"])
            self.assertEqual(before, self.chain.read_bytes())

    def test_describe_approval(self):
        self.check_refresh(api.describe_capability)

    def test_update_approval(self):
        self.check_refresh(api.update_capability)

    def check_refresh(self, action):
        offer = self.offer(action)
        other = KVAssistantResident.install(self.root.parent / "other")
        with self.assertRaises(ValueError):
            api.answer_library_offer(other, "maps", offer, True)
        result = api.answer_library_offer(self.kv, "maps", offer, " Yes ")
        self.assertTrue(result["updated"])
        reopened = KVAssistantResident(self.root)
        self.assertEqual("MATCH", reopened.chain.replay()["verdict"])
        a, b = reopened.chain.entries[2:4]
        self.assertEqual([a["hash"], b["hash"]], list(result["pair"].values()))
        self.assertEqual(a["approval"], b["approval"])
        self.assertEqual("yes", a["approval"]["answer"])
        self.assertEqual(offer["release_sha256"], a["approval"]["release_sha256"])
        self.assertTrue(action(self.root, "maps")["discovery_only"])
        self.assertFalse(action(other.root, "maps")["found"])
        self.assertFalse(api.ask_install(self.root, "maps", True)["found"])
        self.assertFalse((self.root / "capability_ledger.jsonl").exists())
        self.assertEqual("maps", api.list_capabilities(self.root)["capabilities"][-1]["name"])
        with self.assertRaises(ValueError):
            api.answer_library_offer(reopened, "maps", offer, True)

    def test_no_new_release(self):
        self.catalog.write_text("[]")
        for action in (api.describe_capability, api.update_capability):
            result = api.answer_library_offer(self.kv, "maps", self.offer(action), True)
            self.assertEqual("no_new_release", result["result"])
            self.assertTrue(result["pair"]["member"])
            self.assertFalse(action(self.root, "maps")["found"])

    def test_request_and_catalog_change(self):
        offer = self.offer()
        before = self.chain.read_bytes()
        with self.assertRaises(ValueError):
            api.answer_library_offer(self.kv, "books", offer, True)
        self.catalog.write_text("[]")
        with self.assertRaises(ValueError):
            api.answer_library_offer(self.kv, "maps", offer, True)
        self.assertEqual(before, self.chain.read_bytes())

    def test_untrusted_fields_and_collisions(self):
        for row in ({"name": "projection"}, {"apparatus": "external"}, {"name": "../x"}):
            self.catalog.write_text(json.dumps([{**self.rows[0], **row}]))
            with self.assertRaises(ValueError):
                self.offer()

    def test_ingress_cannot_approve(self):
        offer = self.offer()
        self.kv.submit_act({"act_id": "fake", "kind": api._REFRESH,
                            "refs": {"approval": {**offer, "answer": "yes"}}})
        self.assertFalse(api.describe_capability(self.root, "maps")["found"])
        with self.assertRaises(ValueError):
            api.answer_library_offer(self.kv, "maps", offer, True)

    def test_missing_member_and_corrupt_chain(self):
        api.answer_library_offer(self.kv, "maps", self.offer(), True)
        lines = self.chain.read_bytes().splitlines(True)
        self.chain.write_bytes(b"".join(lines[:3]))
        self.assertFalse(api.describe_capability(self.root, "maps")["found"])
        self.chain.write_bytes(b"".join(lines).replace(b"Read maps", b"Bad maps"))
        with self.assertRaises(ValueError):
            api.list_capabilities(self.root)

    def test_torn_tail_refuses_approval(self):
        offer = self.offer()
        with self.chain.open("ab") as f:
            f.write(b'{"seq":')
        before = self.chain.read_bytes()
        with self.assertRaises(ValueError):
            api.answer_library_offer(self.kv, "maps", offer, True)
        self.assertEqual(before, self.chain.read_bytes())

    def test_intervening_write_keeps_prior_state_readable(self):
        offer = self.offer()
        append = self.kv._append_pair

        def intervening(kind, payload):
            append("unrelated", {})
            return append(kind, payload)

        with patch.object(self.kv, "_append_pair", intervening):
            with self.assertRaises(ValueError):
                api.answer_library_offer(self.kv, "maps", offer, True)
        self.assertNotEqual(offer, self.offer())

    def test_missing_readback_even_when_no_release(self):
        self.catalog.write_text("[]")
        offer = self.offer()
        with patch.object(self.kv, "_append_pair",
                          return_value=({"hash": "a"}, {"hash": "b"})):
            with self.assertRaises(ValueError):
                api.answer_library_offer(self.kv, "maps", offer, True)
