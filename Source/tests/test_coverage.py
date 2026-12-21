"""The scanner's coverage guarantee.

Every construction-menu addition in a scanned library must be attributed to a
region or a session, or carry an `EXCLUDED_CAUSES` entry with a written reason.
A miss the scanner cannot explain is a scanner gap, and it must fail here
rather than reach a player as an item that leaks into a session's build menu.

Run directly:
  python3 -B -I tests/test_coverage.py -v

The fixture half is hermetic: it reads only tests/fixtures. The live half runs
a full Mod-Library scan and compares it against the checked-in whitelist, so a
new unattributable item fails loudly. It is opt-in because a full scan takes
about 30 seconds:

  SBR_LIVE_COVERAGE=1 python3 -B -I tests/test_coverage.py -v
"""

import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

import scan  # noqa: E402
import generate  # noqa: E402
from test_scan import REGISTRY, cache_for  # noqa: E402

FIXTURES = ROOT / "tests" / "fixtures"
COVERAGE_MODS = FIXTURES / "coverage_mods"
ASSETS = FIXTURES / "vanilla" / "assets.xml"
WHITELIST = FIXTURES / "unattributed_live.json"

# The roots the committed scanner output was written from. The workspace
# Mod-Library sits relative to this checkout; the game folders come from the
# user's home and the optional SBR_ANNO_MODS override, so no path names a
# specific machine. The live test skips with a printed reason when a root or
# the extracted vanilla assets.xml is missing.
WORKSPACE = ROOT.parents[2]
LIVE_ROOTS = [
    WORKSPACE / "Mod-Library",
    Path.home() / "Games/anno-1800/drive_c/users/Public/mod.io/4169/mods",
    Path.home() / "Games/anno-1800/drive_c/users/steamuser/"
                 "Documents/Anno 1800/mods",
]
_env_mods = os.environ.get("SBR_ANNO_MODS")
if _env_mods:
    LIVE_ROOTS.append(Path(_env_mods))
LIVE_ASSETS = (
    WORKSPACE / "Extracted" / "vanilla" / "data" / "config" / "export"
    / "main" / "asset" / "assets.xml"
)

# The causes the fixture set is expected to exercise. Every one must be in
# scan.EXCLUDED_CAUSES, i.e. documented, not an unexplained gap.
EXPECTED_FIXTURE_CAUSES = {
    "dead_anchor",
    "category_outside_menu",
    "unreferenced_category",
}


def scan_fixture(roots=None):
    return scan.scan(
        REGISTRY,
        ASSETS,
        roots or [COVERAGE_MODS],
        cache=cache_for(REGISTRY),
    )


def fingerprint(result):
    """A stable per-item identity for the live whitelist."""
    return sorted(
        [record["mod_id"], record["guid"], record["cause"]]
        for record in result.get("unattributed", [])
    )


class FixtureCoverageTest(unittest.TestCase):
    def setUp(self):
        self.result = scan_fixture()

    def test_every_fixture_addition_is_attributed_or_explained(self):
        violations = scan.coverage_violations(self.result)
        self.assertEqual(
            violations,
            [],
            msg=(
                "the scanner could not explain these construction-menu "
                f"additions: {violations}"
            ),
        )

    def test_the_new_patterns_are_attributed(self):
        colony = {
            record["guid"]
            for record in self.result["regions"]["Colony01"]["from_scan_detail"]
        }
        # An unanchored `//ConstructionCategory/...Item[Building=...]` path.
        self.assertIn("25000401", colony)
        # A vanilla nested sub-category, reachable only by walking children.
        self.assertIn("25000402", colony)
        # A merge carrying a bare <Category> instead of an <Item> wrapper.
        self.assertIn("25000450", colony)
        self.assertIn("25000451", colony)

    def test_ornament_content_is_recorded_but_never_hidden(self):
        ornament = {
            record["guid"] for record in self.result["details"]
            if record.get("ornament")
        }
        # A vanilla ornament sub-category's new item, and a whole OrnamentsMode
        # subtree added to Arctic.
        self.assertIn("25000405", ornament)
        self.assertIn("25000440", ornament)
        self.assertIn("25000441", ornament)
        hidden = set()
        for region in self.result["regions"].values():
            hidden.update(record["guid"] for record in region["from_scan_detail"])
        self.assertNotIn("25000405", hidden)
        self.assertNotIn("25000440", hidden)

    def test_the_excluded_causes_are_the_documented_ones(self):
        causes = {record["cause"] for record in self.result["unattributed"]}
        self.assertEqual(causes, EXPECTED_FIXTURE_CAUSES)
        for cause in causes:
            self.assertIn(cause, scan.EXCLUDED_CAUSES)
            self.assertTrue(scan.EXCLUDED_CAUSES[cause].strip())

    def test_a_new_unexplained_item_fails_the_guard(self):
        """The guard must fail on a miss, or the guarantee is decorative.

        The seeded op inserts a building into a real asset that is not a
        category. It is a shape the scanner has no rule for, so it must surface
        as `non_category_anchor` and the coverage assertion must reject it.
        """
        work = Path(tempfile.mkdtemp(prefix="sbr-coverage-"))
        seeded = work / "mod_seeded_miss"
        (seeded / "data/config/export/main/asset").mkdir(parents=True)
        (seeded / "modinfo.json").write_text(
            json.dumps({
                "ModName": {"English": "Seeded Miss"},
                "ModID": "synth_seeded_miss",
                "Version": "1.0.0",
                "Anno": 7,
            }),
            encoding="utf-8",
        )
        (seeded / "data/config/export/main/asset/assets.xml").write_text(
            "<ModOps>\n"
            "    <ModOp Type=\"add\" GUID=\"101254\" "
            "Path=\"/Values/ConstructionCategory/BuildingList\">\n"
            "        <Item><Building>25000499</Building></Item>\n"
            "    </ModOp>\n"
            "</ModOps>\n",
            encoding="utf-8",
        )
        roots = work / "mods"
        roots.mkdir()
        shutil.copytree(COVERAGE_MODS, roots / "coverage_mods")
        shutil.copytree(seeded, roots / "mod_seeded_miss")
        try:
            result = scan_fixture(roots=[roots])
            violations = scan.coverage_violations(result)
            self.assertTrue(
                violations,
                msg="a seeded unattributable menu item did not fail the guard",
            )
            self.assertEqual(
                {record["cause"] for record in violations},
                {"non_category_anchor"},
            )
            # The seeded mod is the only new miss: the fixture set's documented
            # causes are still explained.
            self.assertEqual(
                {record["cause"] for record in violations} - {"non_category_anchor"},
                set(),
            )
        finally:
            shutil.rmtree(work, ignore_errors=True)


class LiveLibraryCoverageTest(unittest.TestCase):
    """The full Mod-Library scan must match the checked-in whitelist exactly."""

    def _enabled(self):
        return os.environ.get("SBR_LIVE_COVERAGE") == "1"

    def test_live_library_has_no_new_unexplained_item(self):
        if not self._enabled():
            self.skipTest("set SBR_LIVE_COVERAGE=1 to run the full scan")
        if not all(root.is_dir() for root in LIVE_ROOTS):
            self.skipTest("the live Mod-Library roots are not present")
        if not LIVE_ASSETS.is_file():
            self.skipTest(f"the extracted vanilla assets.xml is not present: {LIVE_ASSETS}")

        result = scan.scan(
            generate.load_registry_data(ROOT / "configs" / "registry.json"),
            LIVE_ASSETS,
            LIVE_ROOTS,
            cache=scan.load_region_presets(
                scan.default_regions_dir(ROOT / "configs" / "registry.json")),
        )
        violations = scan.coverage_violations(result)
        self.assertEqual(
            violations,
            [],
            msg=(
                "the live library has construction-menu additions the scanner "
                f"cannot explain: {violations[:5]}"
            ),
        )

        self.assertTrue(WHITELIST.is_file(), msg=f"missing {WHITELIST}")
        expected = json.loads(WHITELIST.read_text(encoding="utf-8"))
        actual = fingerprint(result)
        expected_rows = expected["records"]
        missing = [row for row in expected_rows if row not in actual]
        added = [row for row in actual if row not in expected_rows]
        self.assertEqual(
            added,
            [],
            msg=(
                "new unattributable construction-menu items appeared; review "
                f"them, then update {WHITELIST}: {added[:10]}"
            ),
        )
        self.assertEqual(
            missing,
            [],
            msg=(
                "whitelisted unattributable items disappeared; the library or "
                f"the scanner changed, so update {WHITELIST}: {missing[:10]}"
            ),
        )


if __name__ == "__main__":
    unittest.main()
