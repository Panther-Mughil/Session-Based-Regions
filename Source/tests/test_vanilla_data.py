"""Tests for SBR's shipped base-game data (SBR-31 step 6).

Run directly:
  python3 -B -I tests/test_vanilla_data.py -v
"""

import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import emit  # noqa: E402

DATA_DIR = ROOT / "data" / "vanilla"


class VanillaDataTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="sbr31_vanilla_")
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name) / "vanilla"
        shutil.copytree(DATA_DIR, self.dir)

    def manifest(self):
        return json.loads(
            (self.dir / "MANIFEST.json").read_text(encoding="utf-8")
        )

    def write_manifest(self, doc):
        (self.dir / "MANIFEST.json").write_text(
            json.dumps(doc, indent=2) + "\n", encoding="utf-8"
        )

    def test_shipped_data_loads_with_the_manifest_counts(self):
        loaded = emit.load_vanilla_data(self.dir)
        self.assertEqual(len(loaded["unlock_triggers"]), 488)
        self.assertEqual(len(loaded["default_locked"]), 3947)
        self.assertEqual(len(loaded["default_unlocked_guids"]), 628)

    def test_t14_missing_file_raises_emit_error_naming_file_and_command(self):
        (self.dir / "unlock_triggers.json").unlink()
        with self.assertRaises(emit.EmitError) as caught:
            emit.load_vanilla_data(self.dir)
        message = str(caught.exception)
        self.assertIn("unlock_triggers.json", message)
        self.assertIn("tools/build_vanilla_data.py", message)

    def test_missing_manifest_raises_emit_error(self):
        (self.dir / "MANIFEST.json").unlink()
        with self.assertRaises(emit.EmitError) as caught:
            emit.load_vanilla_data(self.dir)
        message = str(caught.exception)
        self.assertIn("MANIFEST.json", message)
        self.assertIn("tools/build_vanilla_data.py", message)

    def test_t15_empty_file_raises_emit_error(self):
        (self.dir / "unlock_triggers.json").write_bytes(b"")
        with self.assertRaises(emit.EmitError) as caught:
            emit.load_vanilla_data(self.dir)
        message = str(caught.exception)
        self.assertIn("unlock_triggers.json", message)
        self.assertIn("empty", message)
        self.assertIn("tools/build_vanilla_data.py", message)

    def test_invalid_json_raises_emit_error(self):
        (self.dir / "default_locked.json").write_text(
            "{not valid json", encoding="utf-8"
        )
        with self.assertRaises(emit.EmitError) as caught:
            emit.load_vanilla_data(self.dir)
        message = str(caught.exception)
        self.assertIn("default_locked.json", message)
        self.assertIn("not valid JSON", message)

    def test_count_mismatch_raises_emit_error(self):
        manifest = self.manifest()
        manifest["files"]["unlock_triggers.json"]["count"] = 487
        self.write_manifest(manifest)
        with self.assertRaises(emit.EmitError) as caught:
            emit.load_vanilla_data(self.dir)
        message = str(caught.exception)
        self.assertIn("unlock_triggers.json", message)
        self.assertIn("487", message)

    def test_sha256_mismatch_raises_emit_error(self):
        manifest = self.manifest()
        manifest["files"]["default_locked.json"]["sha256"] = "0" * 64
        self.write_manifest(manifest)
        with self.assertRaises(emit.EmitError) as caught:
            emit.load_vanilla_data(self.dir)
        message = str(caught.exception)
        self.assertIn("default_locked.json", message)
        self.assertIn("SHA-256", message)

    def test_malformed_census_shape_raises_emit_error(self):
        (self.dir / "default_unlocked_census.json").write_text(
            json.dumps({"rows": []}) + "\n", encoding="utf-8"
        )
        with self.assertRaises(emit.EmitError) as caught:
            emit.load_vanilla_data(self.dir)
        self.assertIn("default_unlocked_census.json", str(caught.exception))


if __name__ == "__main__":
    unittest.main(verbosity=2)
