"""Synthetic-only regression for F01 source import identity and landed isolation."""
import pathlib
import sys
import tempfile
import types
import unittest

from stegverse.kv_assistant import (
    artkv, chain, chamber, eos_app, hive, labels, local_lane, resident, seam_attach,
)


class ImportConventionTests(unittest.TestCase):
    def test_core_class_identity(self):
        self.assertIs(chamber.KVAssistantResident, resident.KVAssistantResident)
        self.assertIs(resident.Chain, chain.Chain)
        self.assertIs(seam_attach.Chamber, chamber.Chamber)
        self.assertIs(hive.Chamber, chamber.Chamber)
        self.assertIs(hive.KVAssistantResident, resident.KVAssistantResident)

    def test_bundle_consumers_use_same_resident(self):
        for module in (artkv, labels, local_lane, eos_app):
            self.assertIs(module.KVAssistantResident, resident.KVAssistantResident)
        self.assertIs(eos_app.Chamber, chamber.Chamber)

    def test_landed_imports_ignore_flat_module_cache(self):
        # Deliberately poison unrelated flat aliases, then restore exactly.
        saved = {k: sys.modules.get(k) for k in ("resident", "chain")}
        sentinel = types.ModuleType("unrelated_flat_module")
        try:
            sys.modules["resident"] = sentinel
            sys.modules["chain"] = sentinel
            with tempfile.TemporaryDirectory() as tmp:
                site = pathlib.Path(tmp) / "landed"
                root = pathlib.Path(tmp) / "synthetic-root"
                chamber.land_chamber(site)
                self.assertEqual(chamber.prove_chamber(site)["verdict"], "MATCH")
                c = chamber.instantiate_chamber(site, root)
                self.assertEqual(pathlib.Path(type(c).__init__.__code__.co_filename).parent, site)
                self.assertEqual(pathlib.Path(type(c.resident).__init__.__code__.co_filename).parent, site)
                self.assertEqual(pathlib.Path(type(c.resident.chain).__init__.__code__.co_filename).parent, site)
                self.assertIsNot(type(c.resident), resident.KVAssistantResident)
                self.assertIsNot(type(c.resident.chain), chain.Chain)
                c.open_matter("test-open", "TEST-IMPORT", "Synthetic?", "test", "fixture")
                self.assertEqual(c.replay()[1]["verdict"], "MATCH")
                self.assertIs(sys.modules["resident"], sentinel)
                self.assertIs(sys.modules["chain"], sentinel)
                self.assertFalse(any(k.startswith("_chamber_landed_") for k in sys.modules))
        finally:
            for key, value in saved.items():
                if value is None:
                    sys.modules.pop(key, None)
                else:
                    sys.modules[key] = value


if __name__ == "__main__":
    unittest.main()
