"""Hermetic tests for the installed-mod scanner and its attribution.

Run directly:
  python3 -B -I tests/test_scan.py -v

The fixtures under tests/fixtures are synthetic. Nothing here reads the real
game install or the real mod folders.
"""

import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import generate  # noqa: E402
import scan  # noqa: E402

FIXTURES = ROOT / "tests" / "fixtures"
ASSETS = FIXTURES / "vanilla" / "assets.xml"
SYNTHETIC_MODS = FIXTURES / "synthetic_mods"

# The synthetic registry declares two Colony01 sessions so the cross-session
# hide rule can be proved. Uzhavar (2001202150) is Alpha's tab.
REGISTRY = {
    "schema_version": 1,
    "library": {"mod_id": "test_lib", "version": "0.1.0"},
    "menu_asset": {
        "guid": "25000035",
        "name": "ConstructionMenu",
        "region_keys": ["Moderate", "Colony01", "Arctic", "Africa", "Mod2"],
    },
    "global_keep_unlocked": [],
    "regions": {
        "Moderate": {
            "display_name": "Old World",
            "menu_items": ["25000189"],
            "menu_items_complete": True,
        },
        "Colony01": {
            "display_name": "New World",
            "menu_items": ["25000193", "25000194", "5466", "101254"],
            "menu_items_complete": True,
        },
        "Arctic": {
            "display_name": "Arctic",
            "menu_items": ["112790"],
            "menu_items_complete": True,
        },
        "Africa": {
            "display_name": "Enbesa",
            "menu_items": ["114553"],
            "menu_items_complete": True,
        },
        "Mod2": {
            "menu_key": "Mod2",
            "kind": "modded",
            "region_asset": "133700001",
            "source_mod": "synth_defining",
            "display_name": "Asia",
            "menu_items": [],
            "menu_items_complete": False,
        },
    },
    "sessions": [
        {
            "mod_id": "test_alpha",
            "mod_name": "Alpha",
            "session_guid": "10",
            "session_name": "Alpha",
            "region": "Colony01",
            "script_prefix": "alpha",
            "categories": ["2001202150"],
            "items": [],
            "keep_unlocked": [],
            "placeholder": False,
        },
        {
            "mod_id": "test_beta",
            "mod_name": "Beta",
            "session_guid": "20",
            "session_name": "Beta",
            "region": "Colony01",
            "script_prefix": "beta",
            "categories": ["2001202151"],
            "items": [],
            "keep_unlocked": [],
            "placeholder": False,
        },
    ],
}


def run_scan(registry=None, cache=None, roots=None):
    return scan.scan(
        registry or REGISTRY,
        ASSETS,
        roots or [SYNTHETIC_MODS],
        include_disabled=False,
        cache=cache,
    )


def cache_for(registry=None, extra=None):
    """A provenance cache seeded from a registry's current menus."""
    reg = registry or REGISTRY
    cache = {"schema_version": 1, "regions": {}}
    for key, entry in reg["regions"].items():
        cache["regions"][key] = {
            "from_preset": list(entry.get("menu_items", [])),
            "from_scan": [],
            "curated": [],
        }
    for key, data in (extra or {}).items():
        cache["regions"].setdefault(
            key, {"from_preset": [], "from_scan": [], "curated": []}
        )
        cache["regions"][key].update(data)
    return cache


def region_entries_for(registry=None, cache=None):
    """Turn a synthetic registry + preset view into region-file entries."""
    reg = registry or REGISTRY
    cache = cache or cache_for(reg)
    entries = {}
    for key, entry in reg["regions"].items():
        preset = cache["regions"].get(key, {})
        entries[key] = {
            "menu_key": entry.get("menu_key", key),
            "kind": entry.get("kind", "vanilla"),
            "region_asset": (
                entry.get("region_asset")
                or generate.VANILLA_REGION_ASSETS.get(key, "")
            ),
            "source_mod": entry.get("source_mod"),
            "display_name": entry.get("display_name", key),
            "base_items": [str(g) for g in preset.get("from_preset", [])],
            "curated": [str(g) for g in preset.get("curated", [])],
            "never_unlock": [str(g) for g in entry.get("never_unlock", [])],
            "menu_items_complete": entry.get("menu_items_complete", True),
            "note": entry.get("note", ""),
            "vanilla_sessions": [],
            "_source": f"<{key}>",
        }
    return entries


def merged_from_scan(registry=None, cache=None, roots=None):
    """Scan, group by source mod, and merge back into a policy-ready registry."""
    reg = registry or REGISTRY
    cache = cache or cache_for(reg)
    result = run_scan(reg, cache, roots)
    mod_files = [
        {
            "mod_id": entry["mod_id"],
            "version": entry["version"],
            "regions": entry["regions"],
            "provenance": entry["provenance"],
            "_source": f"<{entry['mod_id']}>",
        }
        for entry in scan.build_mod_files(result).values()
    ]
    data = json.loads(json.dumps(reg))
    # In a real build scan.write_scan_outputs() writes each session's scanned
    # additions back to its fragment; mirror that here so build_policy sees
    # the same session ownership.
    for entry in data.get("sessions", []):
        guid = str(entry.get("session_guid", ""))
        scanned = result.get("sessions", {}).get(guid, {})
        entry["session_additions"] = list(scanned.get("session_additions", []))
    merged = generate.merge_region_sources(
        data, region_entries_for(reg, cache), mod_files, source="<scan>"
    )
    return merged, result


class ScannerAttributionTest(unittest.TestCase):
    def setUp(self):
        self.result = run_scan()

    def test_a_building_in_a_region_tier_tab_is_scanned_into_the_region(self):
        colony = self.result["regions"]["Colony01"]
        self.assertIn("7770002", colony["from_scan"])
        # It is not attributed to either session.
        for session in self.result["sessions"].values():
            self.assertNotIn("7770002", session["session_additions"])

    def test_b_building_in_uzhavar_is_a_marudia_style_session_addition(self):
        alpha = self.result["sessions"]["10"]
        self.assertIn("7770012", alpha["session_additions"])
        self.assertEqual(alpha["by_mod"].get("synth_session_uzhavar"), ["7770012"])
        self.assertNotIn("7770012", self.result["regions"]["Colony01"]["from_scan"])

    def test_c_new_region_tab_and_its_leaves_are_scanned(self):
        colony = self.result["regions"]["Colony01"]
        for guid in ("7770010", "7770011", "7770013"):
            self.assertIn(guid, colony["from_scan"])
        names = {record["guid"]: record["name"] for record in colony["from_scan_detail"]}
        self.assertEqual(names["7770010"], "Synthetic Tab")

    def test_e_declared_session_item_wins_over_a_region_tab_leaf(self):
        registry = {
            **REGISTRY,
            "sessions": [
                *REGISTRY["sessions"],
                {
                    "mod_id": "test_gamma",
                    "mod_name": "Gamma",
                    "session_guid": "30",
                    "session_name": "Gamma",
                    "region": "Colony01",
                    "script_prefix": "gamma",
                    "categories": ["2001202152"],
                    "items": ["7770011"],
                    "keep_unlocked": [],
                    "placeholder": False,
                },
            ],
        }
        result = run_scan(registry)
        # The declared item is attributed to Gamma (as already declared), not
        # to the region tab it happens to sit inside.
        self.assertIn("7770011", result["sessions"]["30"]["already_declared"])
        self.assertNotIn("7770011", result["regions"]["Colony01"]["from_scan"])
        # The sibling leaf stays with the region contribution.
        self.assertIn("7770013", result["regions"]["Colony01"]["from_scan"])


class ModdedRegionScanTest(unittest.TestCase):
    def setUp(self):
        self.result = run_scan()
        self.mod2 = self.result["regions"]["Mod2"]

    def test_f_defining_mod_fills_the_modded_region(self):
        # The defining mod adds the tab, a building and a nested subcategory.
        for guid in ("7780001", "7780002", "7780003", "7780004"):
            self.assertIn(guid, self.mod2["from_scan"])
        self.assertEqual(self.mod2["kind"], "modded")
        self.assertEqual(self.mod2["source_mod"], "synth_defining")
        self.assertTrue(self.mod2["menu_items_complete"])

    def test_g_another_mods_mod2_addition_is_scanned_into_the_region(self):
        self.assertIn("7780005", self.mod2["from_scan"])
        self.assertEqual(
            self.mod2["by_mod"].get("synth_other_mod2"), ["7780005"]
        )
        self.assertNotIn("7780005", self.mod2["from_preset"])

    def test_h_a_building_added_to_moderate_is_scanned(self):
        moderate = self.result["regions"]["Moderate"]
        self.assertIn("7780006", moderate["from_scan"])
        self.assertEqual(moderate["kind"], "vanilla")

    def test_i_session_on_mod2_hides_base_and_other_session(self):
        registry = {
            **REGISTRY,
            "sessions": [
                {
                    "mod_id": "test_asia_one",
                    "mod_name": "Asia One",
                    "session_guid": "40",
                    "session_name": "Asia One",
                    "region": "Mod2",
                    "script_prefix": "asia_one",
                    "categories": ["7790001"],
                    "items": ["7790002"],
                    "keep_unlocked": [],
                    "placeholder": False,
                },
                {
                    "mod_id": "test_asia_two",
                    "mod_name": "Asia Two",
                    "session_guid": "41",
                    "session_name": "Asia Two",
                    "region": "Mod2",
                    "script_prefix": "asia_two",
                    "categories": ["7790003"],
                    "items": ["7790004"],
                    "keep_unlocked": [],
                    "placeholder": False,
                },
            ],
        }
        written, _result = merged_from_scan(registry)
        self.assertEqual(
            written["regions"]["Mod2"]["menu_items"],
            ["7780001", "7780002", "7780003", "7780004", "7780005"],
        )
        policy = generate.build_policy(written, source="<scan>")
        sessions = {entry.session_guid: entry for entry in policy.sessions}
        hide = policy.hide_set(sessions["40"])
        # The Mod2 menu plus the other session's tab and building.
        for guid in ("7780001", "7780002", "7780003", "7780004", "7780005"):
            self.assertIn(guid, hide)
        self.assertIn("7790003", hide)
        self.assertIn("7790004", hide)
        self.assertFalse({"7790001", "7790002"} & hide)


class ScannedPolicyTest(unittest.TestCase):
    def test_d_own_addition_is_absent_from_own_hide_set_and_present_in_the_other(self):
        registry, result = merged_from_scan()
        policy = generate.build_policy(registry, source="<scan>")
        sessions = {entry.session_guid: entry for entry in policy.sessions}

        alpha_hide = policy.hide_set(sessions["10"])
        beta_hide = policy.hide_set(sessions["20"])

        self.assertIn("7770012", sessions["10"].session_additions)
        self.assertNotIn("7770012", alpha_hide)
        self.assertIn("7770012", beta_hide)

        # The scanned region contribution still reaches both sessions.
        self.assertIn("7770002", alpha_hide)
        self.assertIn("7770002", beta_hide)

    def test_scanner_output_keeps_the_preset_separate(self):
        cache = cache_for()
        registry, result = merged_from_scan(cache=cache)
        colony = registry["regions"]["Colony01"]
        # The region's preset is the registry's old menu; it is not repeated
        # in any scanner file.
        preset = {str(g) for g in cache["regions"]["Colony01"]["from_preset"]}
        scanned = {str(g) for g in result["regions"]["Colony01"]["from_scan"]}
        self.assertFalse(preset & scanned)
        self.assertIn("7770002", scanned)
        # The scanner's per-item attribution is grouped by source mod.
        files = scan.build_mod_files(result)
        self.assertIn("7770002", files["synth_base_tier"]["regions"]["Colony01"])
        # The merged menu is the preset union the scanner contribution.
        self.assertEqual(
            set(colony["menu_items"]),
            preset | scanned | set(cache["regions"]["Colony01"]["curated"]),
        )
        self.assertEqual(
            [entry["session_additions"] for entry in result["sessions"].values()
             if entry["session_additions"]],
            [["7770012"]],
        )
        # build_policy accepts the merged registry.
        generate.build_policy(registry, source="<scan>")


class CuratedStaysTest(unittest.TestCase):
    def test_a_curated_guid_stays_in_the_menu(self):
        # 7770009 is in no preset and no synthetic mod, so it can only be the
        # curated list. The scanner leaves it untouched and the merge keeps it.
        cache = cache_for(extra={"Colony01": {"curated": ["7770009"]}})
        merged, result = merged_from_scan(cache=cache)
        policy = generate.build_policy(merged, source="<scan>")
        self.assertIn("7770009", policy.regions["Colony01"].menu_items)
        self.assertNotIn("7770009", result["regions"]["Colony01"]["from_scan"])
        self.assertEqual(
            cache["regions"]["Colony01"]["curated"], ["7770009"]
        )

    def test_the_scanner_does_not_prune_a_scanned_curated_guid(self):
        # 7770002 sits in a Colony01 tier tab, so the scan enumerates it.
        # Curated is hand-maintained now, so the scanner does not prune it.
        cache = cache_for(extra={
            "Colony01": {"curated": ["7770002", "7770009"]}
        })
        merged, result = merged_from_scan(cache=cache)
        self.assertIn("7770002", result["regions"]["Colony01"]["from_scan"])
        self.assertEqual(
            cache["regions"]["Colony01"]["curated"], ["7770002", "7770009"]
        )
        policy = generate.build_policy(merged, source="<scan>")
        # The union deduplicates, so the GUID is a single menu member.
        self.assertIn("7770002", policy.regions["Colony01"].menu_items)
        self.assertEqual(
            len(policy.regions["Colony01"].menu_items),
            len(set(policy.regions["Colony01"].menu_items)),
        )

    def test_a_curated_guid_enumerated_only_elsewhere_stays(self):
        # 7770300 is enumerated in Arctic only. A Colony01 curated entry stays
        # in Colony01: a GUID may belong to every region whose tab holds it.
        cache = cache_for(extra={
            "Arctic": {"from_scan": ["7770300"]},
            "Colony01": {"curated": ["7770300"]},
        })
        merged, _result = merged_from_scan(cache=cache)
        policy = generate.build_policy(merged, source="<scan>")
        self.assertIn("7770300", policy.regions["Colony01"].menu_items)


class CrossRegionAttributionTest(unittest.TestCase):
    """A GUID may belong to every region whose tab explicitly receives it."""

    def setUp(self):
        self.result = run_scan()

    def test_a_building_in_one_regions_tab_is_scanned_there(self):
        colony = self.result["regions"]["Colony01"]
        self.assertIn("7770101", colony["from_scan"])
        self.assertEqual(
            colony["by_mod"].get("synth_cross_a"), ["7770101"])
        # It is not a session addition.
        for session in self.result["sessions"].values():
            self.assertNotIn("7770101", session["session_additions"])

    def test_the_same_building_in_two_regions_tabs_is_in_both(self):
        colony = self.result["regions"]["Colony01"]
        moderate = self.result["regions"]["Moderate"]
        # 7770101 is inserted into the Colony01 Obrero tab (25000194) by one
        # mod and into the Moderate tab (25000189) by another. Both menus list
        # it, so both regions must record it.
        self.assertIn("7770101", colony["from_scan"])
        self.assertIn("7770101", moderate["from_scan"])
        self.assertEqual(
            colony["by_mod"].get("synth_cross_a"), ["7770101"])
        self.assertEqual(
            moderate["by_mod"].get("synth_cross_b"), ["7770101"])

    def test_a_category_anchored_in_one_region_expands_into_the_tab_region(self):
        # 7770200 is anchored in Arctic (112790) but inserted into the
        # Colony01 Obrero tab (25000194). Both regions list the category, and
        # the Colony01 copy also expands its BuildingList leaf (7770201).
        arctic = self.result["regions"]["Arctic"]
        colony = self.result["regions"]["Colony01"]
        for guid in ("7770200", "7770201"):
            self.assertIn(guid, arctic["from_scan"])
            self.assertIn(guid, colony["from_scan"])

    def test_an_ornament_category_does_not_expand_into_the_building_menu(self):
        # 7770300 is anchored in Moderate but only referenced by Colony01's
        # ornament menu. An ornament list is not a building tab, so neither the
        # category nor its BuildingList leaf (7770301) may enter any region's
        # construction-menu contribution (the owner's ornament ruling).
        moderate = self.result["regions"]["Moderate"]
        colony = self.result["regions"]["Colony01"]
        for region in (moderate, colony):
            self.assertNotIn("7770300", region["from_scan"])
            self.assertNotIn("7770301", region["from_scan"])


class RemovedProviderTest(unittest.TestCase):
    def merged_with(self, mod_files, cache=None):
        cache = cache or cache_for()
        data = json.loads(json.dumps(REGISTRY))
        return generate.merge_region_sources(
            data, region_entries_for(REGISTRY, cache), mod_files,
            source="<scan>",
        )

    def test_removing_a_provider_mod_drops_its_contribution(self):
        # A first scan sees synth_other_mod2's 7780005 in Mod2 and writes one
        # file per source mod.
        cache = cache_for()
        with tempfile.TemporaryDirectory() as raw:
            mods_dir = Path(raw) / "mods"
            full = run_scan(cache=cache)
            scan.write_mod_files(mods_dir, full)
            full_files = generate.load_mod_files(mods_dir)
            self.assertIn(
                "7780005",
                {g for mod in full_files
                 for g in mod["regions"].get("Mod2", [])},
            )
            policy = generate.build_policy(
                self.merged_with(full_files, cache), source="<scan>")
            self.assertIn("7780005", policy.regions["Mod2"].menu_items)

            # A second scan of a copy without that provider removes the stale
            # scanner file and drops the item; base_items is preserved.
            copy_root = Path(raw) / "synthetic_mods"
            shutil.copytree(
                SYNTHETIC_MODS, copy_root,
                ignore=shutil.ignore_patterns("mod_other_into_mod2"),
            )
            shrunk = run_scan(cache=cache, roots=[copy_root])
            scan.write_mod_files(mods_dir, shrunk)
            self.assertFalse((mods_dir / "synth_other_mod2.json").exists())
            shrunk_files = generate.load_mod_files(mods_dir)
            self.assertNotIn(
                "7780005",
                {g for mod in shrunk_files
                 for g in mod["regions"].get("Mod2", [])},
            )
            policy = generate.build_policy(
                self.merged_with(shrunk_files, cache), source="<scan>")
            self.assertNotIn("7780005", policy.regions["Mod2"].menu_items)
            # The preset is untouched by the disappearance.
            self.assertEqual(
                region_entries_for(REGISTRY, cache)["Mod2"]["base_items"], []
            )


if __name__ == "__main__":
    unittest.main(verbosity=2)
