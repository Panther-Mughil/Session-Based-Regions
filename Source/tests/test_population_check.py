"""Tests for the scanner's population-unlock derivation and check (SBR-31 step 8).

Run directly:
  python3 -B -I tests/test_population_check.py -v
"""

import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import scan  # noqa: E402

FIXTURE_MOD = ROOT / "tests" / "fixtures" / "population_mod"
PROJECTS = ROOT.parents[1]
LOH = PROJECTS / "Anno-Forge" / "LandofHarvests"
IXIMIL = PROJECTS / "Anno-Forge" / "TheGoldenFibre"
REGISTRY = ROOT / "configs" / "registry.json"


def write_enclave(folder, name, doc):
    path = Path(folder) / name
    path.write_text(json.dumps(doc, indent=2), encoding="utf-8")
    return path


def enclave_doc(rows, tiers=None):
    return {
        "format_version": 1,
        "mod_id": "population_fixture",
        "mod_name": "Population fixture",
        "name": "Fixture Enclave",
        "session": 9000900,
        "host": "new_world",
        "tiers": tiers if tiers is not None else {"uzhavar": 2001202021},
        "tabs": [],
        "menu": rows,
        "other": [],
    }


class DerivePopulationRulesTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rules, cls.skipped = scan.derive_population_rules(FIXTURE_MOD)

    def test_plain_trigger_is_derived(self):
        self.assertEqual(
            self.rules.get("9000100"),
            [("2001202021", 50, "9000001")],
        )

    def test_creative_only_trigger_is_ignored(self):
        self.assertNotIn("9000101", self.rules)
        reasons = {
            entry["trigger"]: entry["reason"]
            for entry in self.skipped
            if isinstance(entry, dict)
        }
        self.assertIn("9000002", reasons)
        self.assertIn("creative-only", reasons["9000002"])

    def test_unhide_only_preview_trigger_is_ignored(self):
        self.assertNotIn("9000102", self.rules)

    def test_test_file_trigger_is_ignored(self):
        self.assertNotIn("9000103", self.rules)


class CheckPopulationRowsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rules, cls.skipped = scan.derive_population_rules(FIXTURE_MOD)

    def test_match_is_silent(self):
        with tempfile.TemporaryDirectory() as raw:
            path = write_enclave(
                raw,
                "match.json",
                enclave_doc(
                    [
                        {
                            "guid": 9000100,
                            "name": "Fixture item",
                            "unlock": {"tier": "uzhavar", "count": 50},
                        }
                    ]
                ),
            )
            result = scan.check_population_rows(
                [(path, json.loads(path.read_text(encoding="utf-8")))],
                self.rules,
                self.skipped,
            )
        self.assertEqual(result["rows"], 1)
        self.assertEqual(result["matches"], 1)
        self.assertEqual(result["conflicts"], 0)
        self.assertEqual(result["unconfirmed"], 0)
        self.assertEqual(result["findings"], [])

    def test_wrong_count_reports_file_guid_and_both_counts(self):
        with tempfile.TemporaryDirectory() as raw:
            path = write_enclave(
                raw,
                "wrong_count.json",
                enclave_doc(
                    [
                        {
                            "guid": 9000100,
                            "name": "Fixture item",
                            "unlock": {"tier": "uzhavar", "count": 100},
                        }
                    ]
                ),
            )
            result = scan.check_population_rows(
                [(path, json.loads(path.read_text(encoding="utf-8")))],
                self.rules,
                self.skipped,
            )
        self.assertEqual(result["conflicts"], 1)
        self.assertEqual(result["matches"], 0)
        conflict = next(
            finding
            for finding in result["findings"]
            if finding["kind"] == "CONFLICT"
        )
        message = conflict["message"]
        self.assertIn(str(path), message)
        self.assertIn("9000100", message)
        self.assertIn("100", message)
        self.assertIn("50", message)
        self.assertEqual(conflict["declared_count"], 100)
        self.assertEqual(conflict["xml_count"], 50)

    def test_wrong_level_reports_both_levels(self):
        with tempfile.TemporaryDirectory() as raw:
            path = write_enclave(
                raw,
                "wrong_level.json",
                enclave_doc(
                    [
                        {
                            "guid": 9000100,
                            "name": "Fixture item",
                            "unlock": {"tier": "vanigar", "count": 50},
                        }
                    ],
                    tiers={
                        "uzhavar": 2001202021,
                        "vanigar": 2001202031,
                    },
                ),
            )
            result = scan.check_population_rows(
                [(path, json.loads(path.read_text(encoding="utf-8")))],
                self.rules,
                self.skipped,
            )
        self.assertEqual(result["conflicts"], 1)
        conflict = next(
            finding
            for finding in result["findings"]
            if finding["kind"] == "CONFLICT"
        )
        message = conflict["message"]
        self.assertIn(str(path), message)
        self.assertIn("2001202031", message)
        self.assertIn("2001202021", message)
        self.assertEqual(conflict["declared_level"], "2001202031")
        self.assertEqual(conflict["xml_level"], "2001202021")

    def test_creative_only_item_is_unconfirmed_not_a_conflict(self):
        with tempfile.TemporaryDirectory() as raw:
            path = write_enclave(
                raw,
                "creative.json",
                enclave_doc(
                    [
                        {
                            "guid": 9000101,
                            "name": "Creative item",
                            "unlock": {"tier": "uzhavar", "count": 50},
                        }
                    ]
                ),
            )
            result = scan.check_population_rows(
                [(path, json.loads(path.read_text(encoding="utf-8")))],
                self.rules,
                self.skipped,
            )
        self.assertEqual(result["conflicts"], 0)
        self.assertEqual(result["unconfirmed"], 1)
        finding = result["findings"][0]
        self.assertEqual(finding["kind"], "UNCONFIRMED")
        self.assertIn("creative-only", finding["message"])

    def test_addon_row_is_checked_too(self):
        with tempfile.TemporaryDirectory() as raw:
            base_path = write_enclave(
                raw,
                "base.json",
                enclave_doc([]),
            )
            addon_path = write_enclave(
                raw,
                "addon.json",
                {
                    "format_version": 1,
                    "mod_id": "population_addon",
                    "adds_to": "population_fixture",
                    "menu": [
                        {
                            "guid": 9000100,
                            "unlock": {"tier": "uzhavar", "count": 75},
                        }
                    ],
                },
            )
            base_doc = json.loads(base_path.read_text(encoding="utf-8"))
            addon_doc = json.loads(addon_path.read_text(encoding="utf-8"))
            result = scan.check_population_rows(
                [(base_path, base_doc, [(addon_path, addon_doc)])],
                self.rules,
                self.skipped,
            )
        self.assertEqual(result["rows"], 1)
        self.assertEqual(result["conflicts"], 1)
        self.assertIn(str(addon_path), result["findings"][0]["message"])

    def test_suggest_population_prints_ready_rows(self):
        with tempfile.TemporaryDirectory() as raw:
            enclave_path = write_enclave(
                raw,
                "enclave.json",
                enclave_doc([]),
            )
            stdout = io.StringIO()
            stderr = io.StringIO()
            with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(
                stderr
            ):
                code = scan.main(
                    [
                        "--suggest-population",
                        str(FIXTURE_MOD),
                        str(enclave_path),
                    ]
                )
        self.assertEqual(code, 0)
        rows = [
            json.loads(line.strip())
            for line in stdout.getvalue().splitlines()
            if line.strip()
        ]
        self.assertEqual(
            rows,
            [
                {
                    "guid": 9000100,
                    "unlock": {"tier": "uzhavar", "count": 50},
                }
            ],
        )
        self.assertIn("skipped trigger 9000002", stderr.getvalue())


@unittest.skipUnless(
    LOH.is_dir() and IXIMIL.is_dir(),
    "real Land of Harvests / The Golden Fibre folders are not present",
)
class RealModsPopulationCheckTest(unittest.TestCase):
    def test_marudia_and_iximil_have_zero_mismatches(self):
        entries = scan.load_population_enclaves(REGISTRY)
        mod_folders = {
            "land_of_harvests": LOH,
            "iximil": IXIMIL,
        }
        summary = scan.check_enclave_population(entries, mod_folders)
        by_name = {
            Path(name).name: entry
            for name, entry in summary["enclaves"].items()
        }
        self.assertEqual(by_name["land_of_harvests.json"]["rows"], 38)
        self.assertEqual(by_name["land_of_harvests.json"]["matches"], 38)
        self.assertEqual(by_name["land_of_harvests.json"]["conflicts"], 0)
        self.assertEqual(by_name["land_of_harvests.json"]["unconfirmed"], 0)
        self.assertEqual(by_name["iximil.json"]["rows"], 36)
        self.assertEqual(by_name["iximil.json"]["matches"], 36)
        self.assertEqual(by_name["iximil.json"]["conflicts"], 0)
        self.assertEqual(by_name["iximil.json"]["unconfirmed"], 0)
        self.assertEqual(summary["conflicts"], 0)
        self.assertEqual(summary["unknown_tiers"], 0)
        self.assertTrue(
            all(
                finding["kind"] != "CONFLICT"
                for finding in summary["findings"]
            )
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
