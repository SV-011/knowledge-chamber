import tempfile
import unittest
from pathlib import Path

from tools import assemble_chamber as sdk


class AssemblyTests(unittest.TestCase):
    def test_carrier(self):
        files = sdk.carrier(sdk.ROOT)
        self.assertEqual(len(files), 32)
        self.assertFalse(set(files) & {"stegverse/" + n for n in sdk.INPUTS})

    def test_wrong_and_missing_input(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            output = root / "new.zip"
            for contents in (None, b"wrong bytes"):
                if contents:
                    (root / "projection.py").write_bytes(contents)
                with self.assertRaises(ValueError):
                    sdk.build(root, output)
                self.assertFalse(output.exists())

    def test_indirect_input(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / "source").write_bytes(b"test")
            (root / "alias").symlink_to("source")
            with self.assertRaises(ValueError):
                sdk.checked(root, "alias", sdk.digest(b"test"))

    def test_standing_patch_is_unique(self):
        line = b'STANDING = "standing.json"'
        self.assertEqual(sdk.isolate_standing(line),
                         b'STANDING = "capability_standing.json"')
        for bad in (line + line, b""):
            with self.assertRaises(ValueError):
                sdk.isolate_standing(bad)

    def test_duplicate_manifest_rejected(self):
        with self.assertRaises(ValueError):
            sdk.inventory(b"hash  ./a\nhash  ./a\n")
