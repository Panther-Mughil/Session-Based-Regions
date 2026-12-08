"""Offline tests for the Session Based Regions policy generator.

Run directly:
  python3 -B -I tests/test_policy.py -v

The four required cases are the first four tests. The rest pin the shipped
registry and the validation rules that protect the ownership invariant.
"""

import json
import sys
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import generate  # noqa: E402

# The curated per-region presets the importer reads. They live in the
# Anno_Session_Regions repository under Projects/Public and are read only,
# never written by this suite.
PRESETS = Path(
    "/mnt/F/Anno-Modding/Projects/Public/Anno_Session_Regions/presets/items")
PRESET_COUNTS = {
    "Moderate": 150,
    "Colony01": 123,
    "Arctic": 36,
    "Africa": 65,
}
REGIONS_DIR = ROOT / "configs" / "regions"
MODS_DIR = ROOT / "configs" / "mods"
# The real fragment folder is what the modder submits. The placeholder fixtures
# live outside it, so only tests that exercise two sessions merge them.
SESSIONS = ROOT / "configs" / "sessions"
FIXTURE_SESSIONS = ROOT / "tests" / "fixtures" / "sessions"
ALL_SESSIONS = [SESSIONS, FIXTURE_SESSIONS]
# Land of Harvests owns Marudia's construction tabs. Its Uzhavar category
# (2001202150) is the source of truth for which buildings sit in that tab, so
# the ownership assertion reads the category's BuildingList from the mod.
LOH_ASSETS = (
    ROOT.parent.parent / "Anno-Forge" / "LandofHarvests"
    / "data" / "panther" / "construction_menus" / "assets.include.xml"
)
# The menus the pre-refactor three-list registry produced, kept as the
# migration target: the merged list must reproduce each total exactly.
MENU_TOTALS = {
    "Colony01": 1418,
    "Moderate": 2446,
    "Arctic": 470,
    "Africa": 790,
    "Mod2": 542,
    "Mod3": 273,
}


def shipped():
    """The shipped policy plus the merged data its files produce.

    The real registry, its region files and scanner output, its one real
    fragment, plus the two placeholder fixtures that the two-session tests
    need. Fixtures are never part of a real build; they are merged here only
    because these tests assert the offline two-session policy rules.
    """
    policy = generate.load_registry(
        ROOT / "configs" / "registry.json", sessions_dir=ALL_SESSIONS)
    data = generate.load_registry_data(
        ROOT / "configs" / "registry.json", sessions_dir=ALL_SESSIONS)
    return policy, data


def region_file(key):
    return json.loads((REGIONS_DIR / f"{key}.json").read_text(encoding="utf-8"))


def region_files():
    return {
        json.loads(path.read_text(encoding="utf-8"))["menu_key"]: json.loads(
            path.read_text(encoding="utf-8"))
        for path in sorted(REGIONS_DIR.glob("*.json"))
    }


def mod_files():
    """The scanner output, keyed by ModID."""
    return {
        data["mod_id"]: data
        for data in (
            json.loads(path.read_text(encoding="utf-8"))
            for path in sorted(MODS_DIR.glob("*.json"))
        )
    }


def mod_union(region_key):
    """Every GUID the scanner files attribute to one region."""
    values: set[str] = set()
    for entry in mod_files().values():
        values |= {str(g) for g in entry["regions"].get(region_key, [])}
    return values

REGIONS = {
    "Colony01": {
        "display_name": "New World",
        "menu_items": ["100", "101"],
        "menu_items_complete": True,
    },
    "Moderate": {
        "display_name": "Old World",
        "menu_items": ["200", "201"],
        "menu_items_complete": True,
    },
    # Required by the registry rule: the four vanilla keys must always exist.
    "Arctic": {
        "display_name": "Arctic",
        "menu_items": [],
        "menu_items_complete": True,
    },
    "Africa": {
        "display_name": "Enbesa",
        "menu_items": [],
        "menu_items_complete": True,
    },
}


def with_mod2(regions=None):
    """The synthetic regions plus a declared modded Mod2 region."""
    result = dict(regions or REGIONS)
    result["Mod2"] = {
        "menu_key": "Mod2",
        "kind": "modded",
        "region_asset": "133700001",
        "source_mod": "NewHorizons",
        "display_name": "Asia",
        "menu_items": ["300", "301", "310"],
        "menu_items_complete": True,
    }
    return result


def session(
    guid,
    name,
    region,
    categories,
    items,
    keep=None,
    prefix=None,
    placeholder=False,
):
    return {
        "mod_id": "test_" + guid,
        "mod_name": name,
        "session_guid": guid,
        "session_name": name,
        "region": region,
        "script_prefix": prefix or ("p" + guid),
        "categories": list(categories),
        "items": list(items),
        "keep_unlocked": list(keep or []),
        "placeholder": placeholder,
    }


def registry(sessions, regions=None, global_keep=None):
    selected = regions or REGIONS
    return {
        "schema_version": 1,
        "library": {"mod_id": "test_lib", "version": "0.1.0"},
        "menu_asset": {
            "guid": "25000035",
            "name": "ConstructionMenu",
            "region_keys": list(selected),
        },
        "global_keep_unlocked": list(global_keep or []),
        "regions": selected,
        "sessions": sessions,
    }


def by_guid(policy):
    return {entry.session_guid: entry for entry in policy.sessions}


class SameRegionTest(unittest.TestCase):
    def test_two_sessions_in_one_region_hide_each_other_not_themselves(self):
        data = registry(
            [
                session("10", "Alpha", "Colony01", ["110"], ["111", "112"]),
                session("20", "Beta", "Colony01", ["120"], ["121", "122"]),
            ]
        )
        policy = generate.build_policy(data)
        sessions = by_guid(policy)

        alpha_hide = policy.hide_set(sessions["10"])
        beta_hide = policy.hide_set(sessions["20"])

        # Base items plus the *other* session's tab and buildings.
        self.assertEqual(alpha_hide, frozenset({"100", "101", "120", "121", "122"}))
        self.assertEqual(beta_hide, frozenset({"100", "101", "110", "111", "112"}))

        # Neither session hides its own tab or its own buildings.
        self.assertFalse({"110", "111", "112"} & alpha_hide)
        self.assertFalse({"120", "121", "122"} & beta_hide)


class ContentItemsTest(unittest.TestCase):
    def test_content_hides_in_the_other_session_but_not_its_own(self):
        data = registry(
            [
                session("10", "Alpha", "Colony01", ["110"], ["111"]),
                session("20", "Beta", "Colony01", ["120"], ["121"]),
            ]
        )
        data["sessions"][0]["content_items"] = ["500", "501"]
        policy = generate.build_policy(data)
        sessions = by_guid(policy)

        # Alpha's products are unlocked inside Alpha and hidden inside Beta.
        self.assertFalse({"500", "501"} & policy.hide_set(sessions["10"]))
        self.assertTrue({"500", "501"} <= policy.hide_set(sessions["20"]))
        self.assertEqual(
            sessions["10"].own_content, frozenset({"500", "501"}))
        # content_items never inflate the menu ownership count.
        self.assertEqual(sessions["10"].own_items, frozenset({"110", "111"}))

    def test_two_sessions_cannot_own_the_same_content(self):
        data = registry(
            [
                session("10", "Alpha", "Colony01", ["110"], ["111"]),
                session("20", "Beta", "Colony01", ["120"], ["121"]),
            ]
        )
        data["sessions"][0]["content_items"] = ["500"]
        data["sessions"][1]["content_items"] = ["500"]
        with self.assertRaises(generate.PolicyError):
            generate.build_policy(data)


class DifferentRegionTest(unittest.TestCase):
    def test_sessions_in_different_regions_do_not_affect_each_other(self):
        data = registry(
            [
                session("10", "Alpha", "Colony01", ["110"], ["111"]),
                session("30", "Gamma", "Moderate", ["210"], ["211"]),
            ]
        )
        policy = generate.build_policy(data)
        sessions = by_guid(policy)

        colony_hide = policy.hide_set(sessions["10"])
        moderate_hide = policy.hide_set(sessions["30"])

        self.assertEqual(colony_hide, frozenset({"100", "101"}))
        self.assertEqual(moderate_hide, frozenset({"200", "201"}))
        self.assertFalse({"210", "211"} & colony_hide)
        self.assertFalse({"110", "111"} & moderate_hide)


class KeepUnlockedTest(unittest.TestCase):
    def test_keep_unlocked_is_never_locked(self):
        data = registry(
            [
                session(
                    "10",
                    "Alpha",
                    "Colony01",
                    ["110"],
                    ["111"],
                    keep=["100", "111", "120"],
                ),
                session("20", "Beta", "Colony01", ["120"], ["121"]),
            ],
            global_keep=["101"],
        )
        policy = generate.build_policy(data)
        sessions = by_guid(policy)

        alpha_hide = policy.hide_set(sessions["10"])
        # 100 and 120 are removed by the session list, 101 by the global list,
        # and 111 was the session's own item. Only Beta's 121 remains.
        self.assertEqual(alpha_hide, frozenset({"121"}))
        for kept in ("100", "101", "111", "120"):
            self.assertNotIn(kept, alpha_hide)

        # The global keep list applies to every session.
        beta_hide = policy.hide_set(sessions["20"])
        self.assertNotIn("101", beta_hide)
        self.assertEqual(beta_hide, frozenset({"100", "110", "111"}))


class MaintenanceTest(unittest.TestCase):
    def test_adding_a_third_session_changes_the_other_two_sets(self):
        first_two = registry(
            [
                session("10", "Alpha", "Colony01", ["110"], ["111"]),
                session("20", "Beta", "Colony01", ["120"], ["121"]),
            ]
        )
        before = generate.build_policy(first_two)
        before_sessions = by_guid(before)
        alpha_before = before.hide_set(before_sessions["10"])
        beta_before = before.hide_set(before_sessions["20"])
        self.assertEqual(alpha_before, frozenset({"100", "101", "120", "121"}))
        self.assertEqual(beta_before, frozenset({"100", "101", "110", "111"}))

        third = session("30", "Gamma", "Colony01", ["130"], ["131"])
        after = generate.build_policy(
            registry(
                [
                    session("10", "Alpha", "Colony01", ["110"], ["111"]),
                    session("20", "Beta", "Colony01", ["120"], ["121"]),
                    third,
                ]
            )
        )
        after_sessions = by_guid(after)
        alpha_after = after.hide_set(after_sessions["10"])
        beta_after = after.hide_set(after_sessions["20"])

        # The third session's tab and building join both existing sets.
        self.assertEqual(alpha_after, alpha_before | frozenset({"130", "131"}))
        self.assertEqual(beta_after, beta_before | frozenset({"130", "131"}))
        self.assertNotEqual(alpha_before, alpha_after)
        self.assertNotEqual(beta_before, beta_after)


class ModdedRegionTest(unittest.TestCase):
    def test_a_declared_modded_region_is_accepted(self):
        data = registry(
            [session("40", "Asia One", "Mod2", ["400"], ["401"])],
            regions=with_mod2(),
        )
        policy = generate.build_policy(data)
        region = policy.regions["Mod2"]
        self.assertEqual(region.kind, "modded")
        self.assertEqual(region.region_asset, "133700001")
        self.assertEqual(region.source_mod, "NewHorizons")
        # The region menu is its own base plus other mods' scanned additions.
        self.assertEqual(region.menu_items, frozenset({"300", "301", "310"}))
        self.assertEqual(
            policy.hide_set(by_guid(policy)["40"]),
            frozenset({"300", "301", "310"}),
        )

    def test_a_modded_region_without_source_mod_is_rejected(self):
        regions = with_mod2()
        regions["Mod2"]["source_mod"] = None
        data = registry(
            [session("40", "Asia One", "Mod2", ["400"], ["401"])],
            regions=regions,
        )
        with self.assertRaises(generate.PolicyError):
            generate.build_policy(data)

    def test_an_undeclared_region_key_is_rejected(self):
        data = registry(
            [session("40", "Asia One", "Mod2", ["400"], ["401"])],
            regions=with_mod2(),
        )
        data["menu_asset"]["region_keys"].remove("Mod2")
        with self.assertRaises(generate.PolicyError):
            generate.build_policy(data)

    def test_a_duplicate_menu_key_is_rejected(self):
        data = registry(
            [session("10", "Alpha", "Colony01", ["110"], ["111"])],
        )
        data["menu_asset"]["region_keys"].append("Colony01")
        with self.assertRaises(generate.PolicyError):
            generate.build_policy(data)

    def test_the_four_vanilla_keys_are_required(self):
        regions = with_mod2()
        del regions["Arctic"]
        data = registry(
            [session("40", "Asia One", "Mod2", ["400"], ["401"])],
            regions=regions,
        )
        with self.assertRaises(generate.PolicyError):
            generate.build_policy(data)


class ShippedRegistryTest(unittest.TestCase):
    def test_the_real_fragment_build_is_two_sessions_and_hides_278(self):
        # The shipped build merges the base registry with configs/sessions/*.json
        # only. It carries two real Colony01 sessions: Marudia (hide 323) and
        # Iximil (hide 290).
        policy = generate.load_registry(ROOT / "configs" / "registry.json")
        self.assertEqual(len(policy.sessions), 2)
        marudia = next(
            s for s in policy.sessions if s.session_guid == "2001202000")
        iximil = next(
            s for s in policy.sessions if s.session_guid == "2001204000")
        self.assertFalse(marudia.placeholder)
        self.assertEqual(len(policy.hide_set(marudia)), 1555)
        self.assertEqual(len(marudia.content_items), 106)
        self.assertEqual(len(marudia.progression_items), 22)
        self.assertEqual(len(marudia.always_on_entry), 19)
        self.assertEqual(len(marudia.forced_content), 65)
        self.assertEqual(marudia.guid_range, (2001202006, 2001202019))
        self.assertEqual(len(policy.hide_set(iximil)), 1522)
        self.assertEqual(len(iximil.content_items), 139)
        self.assertEqual(len(iximil.progression_items), 36)
        self.assertEqual(len(iximil.always_on_entry), 14)
        self.assertEqual(len(iximil.forced_content), 89)
        self.assertEqual(iximil.guid_range, (2001204900, 2001204929))

    def test_registry_file_computes_expected_counts(self):
        policy, _data = shipped()
        self.assertEqual(len(policy.sessions), 4)

        sessions = by_guid(policy)
        marudia = sessions["2001202000"]
        iximil = sessions["2001204000"]
        second = sessions["999000002"]
        old_world = sessions["999000003"]

        self.assertEqual(len(marudia.own_items), 37)  # 7 tabs + 30 buildings
        # 106 owned content items. The 22 progression items are threshold-gated,
        # the 19 entry-baseline items are always unlocked on entry, and the
        # remaining 65 are forced. The upgrade-only Vanigar Residence
        # (2001202106), whose 300-Uzhavar gate belongs to Land of Harvests
        # trigger 2001202285, is deliberately absent.
        self.assertEqual(len(marudia.content_items), 106)
        self.assertEqual(len(marudia.progression_items), 22)
        self.assertEqual(len(marudia.always_on_entry), 19)
        self.assertEqual(len(marudia.forced_content), 65)
        self.assertFalse(marudia.progression_items & marudia.always_on_entry)
        self.assertFalse(marudia.progression_items & marudia.forced_content)
        self.assertFalse(marudia.always_on_entry & marudia.forced_content)
        self.assertEqual(
            marudia.progression_items | marudia.always_on_entry
            | marudia.forced_content,
            marudia.content_items)
        self.assertNotIn("2001202106", marudia.content_items)
        # 22 progression + 19 always + 65 forced is a subset of the 106 content.
        self.assertEqual(marudia.owned, marudia.content_items)
        # Marudia's own content is never in its own hide set.
        self.assertFalse(marudia.content_items & policy.hide_set(marudia))
        # Another session in the same region hides Marudia's content.
        self.assertIn("2001202060", policy.hide_set(second))
        self.assertTrue(marudia.content_items <= policy.hide_set(second))
        self.assertNotIn("2001202106", policy.hide_set(second))
        # Iximil hides Marudia's content and vice versa in the same region.
        self.assertTrue(marudia.content_items <= policy.hide_set(iximil))
        self.assertTrue(iximil.content_items <= policy.hide_set(marudia))
        self.assertFalse(iximil.content_items & policy.hide_set(iximil))
        # 186 Colony01 menu items + Iximil's owned content + the second
        # session's 3 fixture items - the two streets.
        self.assertEqual(len(policy.hide_set(marudia)), 1558)
        # 186 Colony01 menu items + Marudia's 106 + Iximil's owned content -
        # the two streets.
        self.assertEqual(len(policy.hide_set(second)), 1661)
        # 186 Colony01 menu items + Marudia's 106 + the second session's 3
        # fixture items - the two streets.
        self.assertEqual(len(policy.hide_set(iximil)), 1525)
        # 150 Old World vanilla + 232 scanned + 1 curated (Canned Food Chain AI
        # 2100118243, which the scan missed) from the full installed-mod scan;
        # no other session shares the region.
        self.assertEqual(len(policy.hide_set(old_world)), 2446)

        # The region file holds base_items and curated; the scanner files hold
        # the per-mod contribution. The menu is their union. Four curated
        # GUIDs stay genuinely unenumerated.
        colony = policy.regions["Colony01"]
        colony_file = region_file("Colony01")
        self.assertEqual(len(colony_file["base_items"]), 123)
        self.assertEqual(len(mod_union("Colony01")), 1294)
        for guid in ("2001229951", "1404005037", "1404005047", "1404005056",
                     "1404005074", "1742004391", "1742200041",
                     "1800000984", "1999003391"):
            self.assertIn(guid, mod_union("Colony01"))
        self.assertEqual(len(colony_file["curated"]), 1)
        self.assertEqual(
            set(colony_file["curated"]),
            {"1404005050"},
        )
        self.assertEqual(len(colony.menu_items), 1418)
        # The two Return to the Orient chains and the White and Cold ice menu
        # are inserted into Colony01's Obrero/Artistas tabs, so the per-region
        # attribution carries them into Marudia's hide set.
        for guid in ("1404005037", "1404005047", "1404005050", "1742004391",
                     "1742004372", "1742004378", "1742004388",
                     "1742004597"):
            self.assertIn(guid, policy.hide_set(marudia))

        # The six regions, with the two modded ones filled by the scan.
        self.assertEqual(len(policy.regions), 6)
        self.assertEqual(policy.regions["Mod2"].kind, "modded")
        self.assertEqual(policy.regions["Mod2"].source_mod, "NewHorizons")
        self.assertEqual(len(mod_union("Mod2")), 542)
        self.assertEqual(region_file("Mod2")["base_items"], [])
        # The Asia ice menu is inserted into a Mod2 tab as well as the Arctic
        # and New World ones, so its category and four buildings are in every
        # region whose tab receives it.
        self.assertTrue(
            {"1404005052", "1742004644", "1742004645",
             "1742004646", "1742004647", "1742004648"}
            <= policy.regions["Mod2"].menu_items
        )
        self.assertEqual(policy.regions["Mod3"].kind, "modded")
        self.assertEqual(
            policy.regions["Mod3"].source_mod, "natoncy_return_to_the_orient"
        )
        self.assertEqual(len(policy.regions["Mod3"].menu_items), 273)
        self.assertEqual(len(mod_union("Mod3")), 273)

        # A session never hides its own content.
        self.assertFalse(marudia.own_items & policy.hide_set(marudia))
        self.assertFalse(second.own_items & policy.hide_set(second))

        # Different regions stay independent.
        self.assertFalse(marudia.own_items & policy.hide_set(old_world))

        # The two streets survive every set.
        for entry in policy.sessions:
            hide_set = policy.hide_set(entry)
            self.assertNotIn("101308", hide_set)
            self.assertNotIn("101309", hide_set)

    def test_the_timber_chain_is_an_item_in_the_uzhavar_category(self):
        policy, _ = shipped()
        marudia = by_guid(policy)["2001202000"]
        # The Marudia Timber Chain (2001202171) is a construction-menu item.
        # Land of Harvests adds it to the Uzhavar tab (2001202150), so
        # ownership by tab makes it Marudia's menu item as well as entry-
        # baseline content.
        self.assertIn("2001202171", marudia.items)
        self.assertEqual(len(marudia.items), 30)
        self.assertIn("2001202150", marudia.categories)
        self.assertTrue(
            LOH_ASSETS.is_file(), f"Land of Harvests assets missing: {LOH_ASSETS}"
        )
        tree = ET.parse(LOH_ASSETS)
        uzhavar = next(
            asset for asset in tree.iter("Asset")
            if asset.findtext("./Values/Standard/GUID") == "2001202150"
        )
        buildings = {
            node.text.strip()
            for node in uzhavar.findall(
                "./Values/ConstructionCategory/BuildingList/Item/Building"
            )
        }
        self.assertIn("2001202171", buildings)
        # It stays entry-baseline content, never progression-gated.
        self.assertIn("2001202171", marudia.always_on_entry)
        self.assertIn("2001202171", marudia.content_items)
        self.assertNotIn("2001202171", marudia.progression_items)

    def test_colony01_carries_the_burrito_chain_as_never_unlock(self):
        policy, _ = shipped()
        colony = policy.regions["Colony01"]
        # Burrito Chain AI exists for the New Horizons AI participant; the
        # player must never unlock it, but it stays a normal menu and hide-set
        # member so the runtime relock has a path to it.
        self.assertEqual(colony.never_unlock, frozenset({"2100118246"}))
        self.assertIn("2100118246", colony.menu_items)
        self.assertEqual(len(colony.never_unlock), 1)
        marudia = by_guid(policy)["2001202000"]
        self.assertIn("2100118246", policy.hide_set(marudia))
        for key, region in policy.regions.items():
            if key not in ("Colony01", "Moderate"):
                self.assertEqual(region.never_unlock, frozenset(), key)

        plan = policy.emission_plan()
        self.assertEqual(
            plan["regions"]["Colony01"]["never_unlock"], ["2100118246"])

    def test_moderate_carries_the_canned_food_chain_as_never_unlock(self):
        policy, _data = shipped()
        moderate = policy.regions["Moderate"]
        # Canned Food Chain AI (2100118243) is the Old World sibling of the
        # Burrito chain. The scan missed the mod's multi-GUID insertion, so it
        # is curated, but it is still a real menu item the restore would
        # otherwise unlock for the player.
        self.assertEqual(moderate.never_unlock, frozenset({"2100118243"}))
        self.assertIn("2100118243", moderate.menu_items)
        self.assertEqual(len(moderate.menu_items), 2446)
        self.assertEqual(
            [str(g) for g in region_file("Moderate")["curated"]],
            [])
        # No emitted session lives in the Old World, yet the plan still lists
        # it: an emitted hide set is not what makes it never-unlock.
        self.assertFalse(
            any(s.region == "Moderate" and not s.placeholder
                for s in policy.sessions))
        plan = policy.emission_plan()
        self.assertEqual(
            plan["regions"]["Moderate"]["never_unlock"], ["2100118243"])

    def test_migration_union_reproduces_the_pre_refactor_totals(self):
        # The refactor split one menu into three sources. The migration must
        # be lossless: every region's menu count is exactly what the old
        # preset + scan + curated union produced.
        policy, _data = shipped()
        self.assertEqual(
            {key: len(region.menu_items) for key, region in policy.regions.items()},
            MENU_TOTALS,
        )
        # And base_items + curated + the scanner files reproduce each menu.
        for key, region in policy.regions.items():
            source = region_file(key)
            union = (
                {str(g) for g in source["base_items"]}
                | {str(g) for g in source["curated"]}
                | mod_union(key)
            )
            self.assertEqual(union, set(region.menu_items), key)

    def test_preset_contribution_equals_its_preset_union(self):
        self.assertTrue(
            PRESETS.is_dir(), f"preset directory missing: {PRESETS}"
        )
        presets = generate.load_presets(PRESETS)
        self.assertEqual(set(presets), set(PRESET_COUNTS))

        policy, _data = shipped()
        for region, count in PRESET_COUNTS.items():
            preset = presets[region]
            self.assertEqual(len(preset.base_items), count)
            base_items = {str(g) for g in region_file(region)["base_items"]}
            self.assertEqual(base_items, set(preset.base_items))
            self.assertTrue(policy.regions[region].menu_items_complete)
            # The derived menu carries the preset contribution.
            self.assertTrue(base_items <= set(policy.regions[region].menu_items))

        # The streets are part of the New World base list and must not be
        # pre-stripped: the engine removes them via global_keep_unlocked.
        self.assertIn("101308", presets["Colony01"].base_items)
        self.assertIn("101309", presets["Colony01"].base_items)

    def test_import_presets_preserves_the_modded_regions(self):
        rendered, _presets = generate.import_registry(
            ROOT / "configs" / "registry.json", PRESETS
        )
        by_key = {
            json.loads(text)["menu_key"]: json.loads(text)
            for text in rendered.values()
        }
        self.assertEqual(by_key["Mod2"]["source_mod"], "NewHorizons")
        self.assertEqual(by_key["Mod2"]["kind"], "modded")
        self.assertEqual(by_key["Mod2"]["base_items"], [])
        self.assertEqual(by_key["Mod3"]["kind"], "modded")
        self.assertEqual(len(by_key["Colony01"]["curated"]), 1)
        # The derived menus are unchanged: 339 and 273.
        policy = generate.load_registry(ROOT / "configs" / "registry.json")
        self.assertEqual(len(policy.regions["Mod2"].menu_items), 542)
        self.assertEqual(len(policy.regions["Mod3"].menu_items), 273)


class SourcesAndOverlapTest(unittest.TestCase):
    def setUp(self):
        self.path = ROOT / "configs" / "registry.json"
        # The base registry has no session descriptors; the synthetic edits
        # below need at least one, so merge the fragments for this fixture.
        self.data = generate.load_registry_data(
            self.path, sessions_dir=ALL_SESSIONS)
        self.policy = generate.build_policy(self.data, source=str(self.path))
        self.regions = region_files()

    def test_a_known_curated_guid_is_in_marudia_hide_set(self):
        marudia = by_guid(self.policy)["2001202000"]
        hide = self.policy.hide_set(marudia)
        curated = {str(g) for g in self.regions["Colony01"]["curated"]}
        # Three GUIDs the full scan still cannot enumerate remain curated.
        self.assertIn("1999003393", hide)
        self.assertIn("2100118246", hide)
        # A GUID the scan now enumerates belongs to the scanner files, not
        # curated, and still reaches Marudia's hide set exactly once.
        self.assertIn("1800000984", mod_union("Colony01"))
        self.assertNotIn("1800000984", curated)
        self.assertIn("1800000984", hide)
        # The four originally overlapping curated GUIDs were never re-listed.
        for skipped in ("1404005037", "1404005047",
                        "1404005056", "1404005074"):
            self.assertNotIn(skipped, curated)
        self.assertEqual(len(curated), 1)
        # The Oud / P. parasiticum chain is curated here because the scan
        # missed it; it reaches the hide set like any other menu entry.
        self.assertIn("1404005050", curated)
        self.assertIn("1404005050", hide)

    def test_sources_are_disjoint_and_union_to_menu_items(self):
        # The three sources of one region never overlap, and their union is
        # that region's derived menu.
        for key, region in self.policy.regions.items():
            base = {str(g) for g in self.regions[key]["base_items"]}
            scanned = mod_union(key)
            curated = {str(g) for g in self.regions[key]["curated"]}
            self.assertFalse(base & scanned, key)
            self.assertFalse(base & curated, key)
            self.assertFalse(scanned & curated, key)
            self.assertEqual(
                base | scanned | curated, set(region.menu_items), key)

    def test_each_curated_guid_is_enumerated_once_in_its_own_region(self):
        # A GUID may legitimately appear in several regions, but it may not be
        # enumerated twice inside the region it is curated for.
        for key in self.policy.regions:
            own = {str(g) for g in self.regions[key]["base_items"]}
            own |= mod_union(key)
            for guid in self.regions[key]["curated"]:
                self.assertNotIn(str(guid), own, key)
        curated: set[str] = set()
        for source in self.regions.values():
            curated |= {str(g) for g in source["curated"]}
        self.assertEqual(
            curated,
            {"1404005050"})

    def test_import_presets_preserves_curated_byte_for_byte(self):
        rendered, _presets = generate.import_registry(self.path, PRESETS)
        by_key = {
            json.loads(text)["menu_key"]: json.loads(text)
            for text in rendered.values()
        }
        self.assertEqual(
            by_key["Colony01"]["curated"],
            self.regions["Colony01"]["curated"],
        )

    def test_the_known_cross_region_items_are_the_only_repeats(self):
        # A GUID may legitimately sit in two regions' menus when a mod inserts
        # it into both regions' tabs. The four long-standing vanilla repeats
        # are the chewing gum chain (137604) and celluloid chain (137606) in
        # Old and New World, plus Quay System Colony01 (101339) and
        # AF | Fast Street (119029) in Mod3. The per-region attribution adds
        # the chains and the ice menus that are inserted into several tabs.
        # 500005 and 500145 are the beams and weapon chains, which sit in both
        # the Moderate and Colony01 menus. Pin the exact set so a new
        # duplicate cannot slip in unnoticed.
        seen: dict[str, list[str]] = {}
        for key, region in self.policy.regions.items():
            for guid in region.menu_items:
                seen.setdefault(guid, []).append(key)
        repeats = {guid for guid, keys in seen.items() if len(keys) > 1}
        self.assertEqual(repeats, {
            "3700", "25871", "25888", "25895", "25896", "25898", "25899", "25902", "25903",
            "25904", "25905", "25907", "25908", "25909", "25910", "101339", "101642",
            "102083", "102099", "102159", "102284", "114889", "117729", "119029", "133496",
            "135085", "135088", "137604", "137606", "137607", "137608", "137609", "500005",
            "500145", "500912", "531004", "902246", "902247", "902248", "902249", "902250",
            "902251", "902252", "902253", "902254", "902255", "902256", "902257", "902258",
            "902259", "902263", "930075", "930078", "992001", "992010", "992011", "992014",
            "992015", "992016", "992021", "992022", "992023", "992024", "992031", "992032",
            "992033", "992034", "992035", "992036", "992037", "992038", "992071", "992074",
            "1010136", "1010524", "1310006", "1310007", "1310008", "102037222",
            "600038110", "601126110", "1337472516", "1337472607", "1337472608",
            "1337472609", "1337472610", "1337500001", "1337500002", "1337500011",
            "1337500012", "1337500018", "1337500019", "1337500770", "1337500778", "1337500780",
            "1337504897", "1337504913", "1338473001", "1338473002", "1338473003",
            "1338473005", "1338473006", "1338473007", "1338473009", "1338473013",
            "1339473001", "1339473002", "1339473003", "1339473004", "1339473005",
            "1339473006", "1339473007", "1339473009", "1339473010", "1339473011",
            "1339473012", "1339473013", "1339473014", "1339473015", "1339473016",
            "1339473017", "1339473018", "1339473019", "1339473020", "1339473021",
            "1339473023", "1339473024", "1339473025", "1339473026", "1339473027",
            "1339473028", "1339473029", "1339473030", "1339473031", "1339473032",
            "1400000061", "1404005021", "1404005024", "1404005037", "1404005047",
            "1404005050", "1404005085", "1404005105", "1404005122", "1404005136",
            "1404422060", "1404422061", "1404422062", "1404422063", "1404422070",
            "1404422077", "1404422078", "1404422079", "1404422090", "1404422092",
            "1404422093", "1404422094", "1404422095", "1404422096", "1404422098",
            "1404422099", "1404424000", "1440134300", "1440134301", "1440134340",
            "1440134341", "1440134342", "1440134380", "1440134430", "1440134446", "1440134606",
            "1440134607", "1440134608", "1440137034", "1453239050", "1500001192",
            "1500006071", "1500010529", "1500030000", "1500030002", "1500030004",
            "1500030006", "1500030008", "1500030010", "1500030012", "1500030014",
            "1500030016", "1500030018", "1500030020", "1500030022", "1500030023",
            "1500030025", "1500030027", "1500030029", "1500030031", "1500030034",
            "1500030036", "1500030038", "1500030040", "1500030042", "1500030044",
            "1500030046", "1500030048", "1500030050", "1500030052", "1500030054",
            "1500030056", "1500030058", "1500030060", "1500030062", "1500030064",
            "1500030066", "1500030068", "1500030070", "1500030071", "1500030073",
            "1500030075", "1500030077", "1500030079", "1500030081", "1500030083",
            "1500030085", "1500030087", "1500030089", "1500030091", "1500030093",
            "1500113074", "1500113076", "1500113077", "1500113078", "1500113079",
            "1500113080", "1500113081", "1500113082", "1500113083", "1500113084",
            "1500113085", "1500113086", "1500113087", "1500113088", "1500113089",
            "1500113501", "1500113504", "1500113505", "1500113506", "1500113507",
            "1500113508", "1500113509", "1500113510", "1500113511", "1500113512",
            "1500113513", "1500113514", "1500113515", "1500113528", "1500113530",
            "1500113531", "1500113532", "1500300059", "1500300071", "1500300072",
            "1500300838", "1500301323", "1500302511", "1500303022", "1500303023",
            "1500303024", "1500303025", "1500303026", "1500303027", "1500303028",
            "1500303029", "1500303043", "1500303044", "1500303045", "1500303046",
            "1500303047", "1500303048", "1500303049", "1500303059", "1500303290",
            "1500303291", "1500303292", "1500303293", "1500303294", "1500303295",
            "1500303296", "1500303298", "1500303299", "1555000077", "1555000099",
            "1555000128", "1555000137", "1555000153", "1555000220", "1555000247",
            "1555000253", "1555000258", "1555000380", "1555000646", "1555000740",
            "1555000742", "1555000745", "1555001058", "1555001120", "1555001161",
            "1555001170", "1651000350", "1651000352", "1651000355", "1651000358",
            "1651000371", "1651000460", "1651000461", "1651000463", "1651000465",
            "1651000467", "1651000469", "1651000471", "1651000505", "1651000507",
            "1651000509", "1651000510", "1651000512", "1651000520", "1651000521",
            "1651000522", "1651001000", "1651001005", "1651001010", "1651001015",
            "1651001035", "1651001038", "1651001041", "1651001044", "1651001053",
            "1651001065", "1651001102", "1651002001", "1651002002", "1651002004",
            "1651002006", "1651002008", "1651002010", "1651002012", "1742004370",
            "1742004372", "1742004376", "1742004378", "1742004379", "1742004382",
            "1742004386", "1742004388", "1742004390", "1742004391", "1742004596",
            "1742004597", "1742004598", "1742004599", "1742004644", "1742004645",
            "1742004646", "1742004647", "1742004648", "1742100017", "1742100244",
            "1742100274", "1742100276", "1742100282", "1742100307", "1742100310",
            "1742100321", "1742100323", "1742100333", "1742100335", "1742100337",
            "1742100341", "1742100353", "1742100354", "1742100355", "1742100356",
            "1742100357", "1742100358", "1742100359", "1742100360", "1742100361",
            "1742100362", "1742100363", "1742100364", "1742100365", "1742100366",
            "1742100367", "1742100368", "1742100369", "1742100370", "1742100371",
            "1742100372", "1742100373", "1742100423", "1742100424", "1742100425",
            "1742100448", "1742100449", "1742100450", "1742100524", "1742100525",
            "1742100549", "1742100550", "1742100551", "1742100606", "1742100607",
            "1742100617", "1742100620", "1742100695", "1742100696", "1742100697",
            "1742101016", "1742101026", "1742101027", "1742101028", "1742101029",
            "1742101030", "1742101031", "1742101032", "1742101033", "1742101034",
            "1742101057", "1742101058", "1742101059", "1742101060", "1742102000",
            "1742102002", "1742102037", "1742102039", "1742102047", "1742102052", "1742102056",
            "1742102060", "1742102064", "1742102080", "1742102082", "1742102084",
            "1742102086", "1742102088", "1742102090", "1742102101", "1742102103", "1742102105",
            "1742102107", "1742102116", "1742102118", "1742102120", "1742102122",
            "1742102126", "1888999390", "1888999396", "1888999427", "1888999434",
            "1888999440", "1888999442", "1888999496", "1888999499", "1888999504",
            "1888999523", "1888999538", "1888999545", "1888999558", "1888999648",
            "1888999726", "1888999822", "1888999824", "1888999830", "1900100046",
            "1957001165", "1957005200", "1957005204", "1957005205", "1957008402",
            "1957008403", "1957008404", "1957008405", "1957008412", "1957008413",
            "1957008414", "1957008421", "1957008432", "1957008433", "1957008434",
            "1957008443", "1957008452", "1957008461", "1999000103", "1999002340",
            "1999002342", "1999002344", "1999002346", "1999002348", "1999002350",
            "1999002352", "1999002354", "1999002356", "1999002358", "1999002360",
            "1999002370", "1999005385", "1999010332", "2000999013", "2000999101",
            "2000999102", "2031330000", "2031330001", "2031330002", "2031330003",
            "2031330004", "2031330005", "2031330006", "2031330007", "2031330008",
            "2031330009", "2031330010", "2031330011", "2031330012", "2031330013",
            "2031330014", "2031330015", "2031330016", "2031330017", "2031330020",
            "2031330021", "2031330022", "2031330023", "2031330024", "2031330025",
            "2031330026", "2031330027", "2031330028", "2031330029", "2031330031",
            "2031330033", "2031330035", "2031330036", "2031330040", "2031330041",
            "2031330042", "2031330043", "2031330044", "2031330045", "2031330046",
            "2031330047", "2031330048", "2031330050", "2031330051", "2031330052",
            "2031330053", "2031330054", "2031330055", "2031330056", "2031330057",
            "2031330058", "2031330059", "2031330060", "2031330061", "2031330062",
            "2031330064", "2031330065", "2031330066", "2031330067", "2031330068",
            "2031330069", "2031330070", "2031330071", "2031330072", "2031330073",
            "2031330074", "2031330075", "2031330076", "2031330077", "2031330078",
            "2031330079", "2031330080", "2031330081", "2031330082", "2031330083",
            "2031330084", "2031330085", "2031330086", "2031330087", "2031330088",
            "2031330089", "2031330090", "2031330091", "2031330092", "2031330093",
            "2031330094", "2031330095", "2031330096", "2031330097", "2031330099",
            "2031330100", "2031330101", "2031330102", "2031330103", "2031330104",
            "2031330105", "2031330106", "2031330107", "2031330108", "2031330109",
            "2031330111", "2031330112", "2031330113", "2031330114", "2031330115",
            "2031330116", "2031330117", "2031330118", "2031330119", "2031330120",
            "2031330121", "2031330123", "2031330124", "2031330125", "2031330126",
            "2031330127", "2031330128", "2031330129", "2031330130", "2031330131",
            "2031330134", "2031330135", "2031330136", "2031330137", "2031330138",
            "2031330139", "2031330140", "2031330141", "2031330142", "2031330143",
            "2031330144", "2031330145", "2031330146", "2031330147", "2031330148",
            "2031330149", "2031330150", "2031330151", "2031330152", "2031330153",
            "2031330154", "2031330155", "2100115500", "2100115501", "2100115502",
            "2100115508", "2100115509", "2100115510", "2100115511", "2100115512",
            "2100115513", "2100115514", "2100115515", "2100119500", "2100119501",
            "2100119502", "2100119503", "2100119504", "2100119505", "2100119506",
            "2100119507", "2100119700", "2100119701", "2100119702", "2100119703",
            "2100119704", "2100119705", "2100119706", "2100119707", "2100119708",
            "2100119709", "2100119710", "2100119713", "2100119714", "2130020075",
            "2130020148", "2130020150", "2130020152", "2130020154", "2142000009",
        })

    def test_a_guid_in_two_regions_is_accepted(self):
        # 101339 is in Colony01 and Mod3. Appending it to Moderate's menu is a
        # legitimate cross-region repeat, not an error.
        data = json.loads(json.dumps(self.data))
        data["regions"]["Moderate"]["menu_items"].append("101339")
        policy = generate.build_policy(data)
        self.assertIn("101339", policy.regions["Moderate"].menu_items)

    def test_a_duplicate_guid_inside_one_region_is_rejected(self):
        data = json.loads(json.dumps(self.data))
        duplicate = data["regions"]["Colony01"]["menu_items"][0]
        data["regions"]["Colony01"]["menu_items"].append(duplicate)
        with self.assertRaises(generate.PolicyError):
            generate.build_policy(data)


class EmissionPlanTest(unittest.TestCase):
    def test_emission_plan_is_ready_for_a_later_emitter(self):
        policy = generate.load_registry(
            ROOT / "configs" / "registry.json", sessions_dir=ALL_SESSIONS)
        plan = policy.emission_plan()

        self.assertEqual(plan["schema_version"], 1)
        self.assertEqual(plan["menu_asset"]["guid"], "25000035")
        self.assertEqual(len(plan["sessions"]), 4)
        self.assertEqual(
            plan["menu_asset"]["region_keys"],
            ["Moderate", "Colony01", "Arctic", "Africa", "Mod2", "Mod3"],
        )
        self.assertEqual(len(plan["regions"]), 6)
        self.assertEqual(len(plan["regions"]["Colony01"]["menu_items"]), 1418)
        self.assertIs(plan["regions"]["Colony01"]["menu_items_complete"], True)
        self.assertEqual(
            plan["regions"]["Colony01"]["menu_items"],
            sorted(plan["regions"]["Colony01"]["menu_items"],
                   key=lambda g: (int(g), g)),
        )
        marudia_entry = next(
            e for e in plan["sessions"] if e["session_guid"] == "2001202000")
        self.assertEqual(marudia_entry["hide_set_size"], 1558)
        self.assertEqual(len(marudia_entry["content_items"]), 106)
        self.assertEqual(len(marudia_entry["progression_items"]), 22)
        self.assertEqual(len(marudia_entry["always_on_entry"]), 19)
        self.assertEqual(len(marudia_entry["forced_content"]), 65)
        self.assertEqual(
            set(marudia_entry["progression_items"])
            | set(marudia_entry["always_on_entry"])
            | set(marudia_entry["forced_content"]),
            set(marudia_entry["content_items"]))
        self.assertEqual(
            marudia_entry["own_content"], marudia_entry["content_items"])
        # The second real session in the same region: 139 content (36
        # progression, 14 always, 89 forced), hide 293 with the fixtures merged.
        iximil_entry = next(
            e for e in plan["sessions"] if e["session_guid"] == "2001204000")
        self.assertEqual(iximil_entry["hide_set_size"], 1525)
        self.assertEqual(len(iximil_entry["content_items"]), 139)
        self.assertEqual(len(iximil_entry["progression_items"]), 36)
        self.assertEqual(len(iximil_entry["always_on_entry"]), 14)
        self.assertEqual(len(iximil_entry["forced_content"]), 89)
        self.assertEqual(
            set(iximil_entry["progression_items"])
            | set(iximil_entry["always_on_entry"])
            | set(iximil_entry["forced_content"]),
            set(iximil_entry["content_items"]))
        self.assertEqual(
            iximil_entry["own_content"], iximil_entry["content_items"])
        self.assertEqual(len(iximil_entry["progression_thresholds"]), 36)
        self.assertEqual(
            {row["item"] for row in iximil_entry["progression_thresholds"]},
            set(iximil_entry["progression_items"]))
        self.assertNotIn(
            "2001204189", set(iximil_entry["always_on_entry"]))
        self.assertIn(
            "2001204189", set(iximil_entry["progression_items"]))
        self.assertEqual(plan["regions"]["Mod2"]["kind"], "modded")
        self.assertEqual(
            plan["regions"]["Mod3"]["source_mod"],
            "natoncy_return_to_the_orient",
        )
        for entry in plan["sessions"]:
            self.assertIn("script_prefix", entry)
            self.assertIn("region", entry)
            self.assertEqual(entry["hide_set_size"], len(entry["hide_set"]))
            self.assertEqual(entry["hide_set"], sorted(entry["hide_set"], key=lambda g: (int(g), g)))

        self.assertIs(plan["restore"]["implemented"], False)
        self.assertEqual(len(plan["restore"]["vanilla_sessions"]), 5)


class ValidationTest(unittest.TestCase):
    def test_duplicate_session_guid_is_rejected(self):
        data = registry(
            [
                session("10", "Alpha", "Colony01", ["110"], ["111"]),
                session("10", "Beta", "Colony01", ["120"], ["121"], prefix="other"),
            ]
        )
        with self.assertRaises(generate.PolicyError):
            generate.build_policy(data)

    def test_overlapping_ownership_in_one_region_is_rejected(self):
        data = registry(
            [
                session("10", "Alpha", "Colony01", ["110"], ["111"]),
                session("20", "Beta", "Colony01", ["120"], ["111"]),
            ]
        )
        with self.assertRaises(generate.PolicyError):
            generate.build_policy(data)

    def test_validation_rejects_a_session_owning_menu_items(self):
        data = registry([session("10", "Alpha", "Colony01", ["110"], ["100"])])
        with self.assertRaises(generate.PolicyError):
            generate.build_policy(data)

    def test_validation_rejects_dashes_in_identifiers(self):
        data = registry([session("10", "Alpha", "Colony01", ["110"], ["111"])])
        data["sessions"][0]["script_prefix"] = "with-dash"
        with self.assertRaises(generate.PolicyError):
            generate.build_policy(data)

    def test_progression_items_must_be_a_subset_of_content_items(self):
        data = registry([session("10", "Alpha", "Colony01", ["110"], ["111"])])
        data["sessions"][0]["content_items"] = ["500", "501"]
        data["sessions"][0]["progression_items"] = ["500", "599"]
        with self.assertRaises(generate.PolicyError):
            generate.build_policy(data)

    def test_progression_and_forced_content_split(self):
        data = registry([session("10", "Alpha", "Colony01", ["110"], ["111"])])
        data["sessions"][0]["content_items"] = ["500", "501", "502"]
        data["sessions"][0]["progression_items"] = ["500", "502"]
        policy = generate.build_policy(data)
        alpha = by_guid(policy)["10"]
        self.assertEqual(alpha.progression_items, frozenset({"500", "502"}))
        self.assertEqual(alpha.forced_content, frozenset({"501"}))
        self.assertFalse(alpha.progression_items & alpha.forced_content)
        self.assertEqual(
            alpha.progression_items | alpha.forced_content,
            alpha.content_items)

    def test_a_session_without_progression_forces_all_content(self):
        data = registry([session("10", "Alpha", "Colony01", ["110"], ["111"])])
        data["sessions"][0]["content_items"] = ["500"]
        policy = generate.build_policy(data)
        alpha = by_guid(policy)["10"]
        self.assertEqual(alpha.progression_items, frozenset())
        self.assertEqual(alpha.always_on_entry, frozenset())
        self.assertEqual(alpha.forced_content, frozenset({"500"}))

    def test_always_on_entry_is_parsed_and_split_out(self):
        data = registry([session("10", "Alpha", "Colony01", ["110"], ["111"])])
        data["sessions"][0]["content_items"] = ["500", "501", "502"]
        data["sessions"][0]["always_on_entry"] = ["500"]
        policy = generate.build_policy(data)
        alpha = by_guid(policy)["10"]
        self.assertEqual(alpha.always_on_entry, frozenset({"500"}))
        self.assertEqual(alpha.progression_items, frozenset())
        self.assertEqual(alpha.forced_content, frozenset({"501", "502"}))
        self.assertFalse(alpha.always_on_entry & alpha.forced_content)
        self.assertEqual(
            alpha.always_on_entry | alpha.forced_content,
            alpha.content_items)

    def test_always_on_entry_must_be_a_subset_of_content_items(self):
        data = registry([session("10", "Alpha", "Colony01", ["110"], ["111"])])
        data["sessions"][0]["content_items"] = ["500"]
        data["sessions"][0]["always_on_entry"] = ["500", "599"]
        with self.assertRaises(generate.PolicyError):
            generate.build_policy(data)

    def test_always_on_entry_must_be_disjoint_from_progression_items(self):
        data = registry([session("10", "Alpha", "Colony01", ["110"], ["111"])])
        data["sessions"][0]["content_items"] = ["500", "501"]
        data["sessions"][0]["progression_items"] = ["500"]
        data["sessions"][0]["always_on_entry"] = ["500"]
        with self.assertRaises(generate.PolicyError):
            generate.build_policy(data)

    def test_always_on_entry_rejects_duplicates(self):
        data = registry([session("10", "Alpha", "Colony01", ["110"], ["111"])])
        data["sessions"][0]["content_items"] = ["500"]
        data["sessions"][0]["always_on_entry"] = ["500", "500"]
        with self.assertRaises(generate.PolicyError):
            generate.build_policy(data)

    def test_never_unlock_must_be_a_menu_item(self):
        # A never-unlock entry outside the region's menu could never be hit by
        # the restore's item pass, so it is a registry mistake.
        data = registry([session("10", "Alpha", "Colony01", ["110"], ["111"])])
        regions = json.loads(json.dumps(data["regions"]))
        regions["Colony01"]["never_unlock"] = ["999"]
        data["regions"] = regions
        with self.assertRaises(generate.PolicyError):
            generate.build_policy(data)

    def test_never_unlock_accepts_a_menu_item(self):
        data = registry([session("10", "Alpha", "Colony01", ["110"], ["111"])])
        regions = json.loads(json.dumps(data["regions"]))
        regions["Colony01"]["never_unlock"] = ["100"]
        data["regions"] = regions
        policy = generate.build_policy(data)
        self.assertEqual(
            policy.regions["Colony01"].never_unlock, frozenset({"100"}))


if __name__ == "__main__":
    unittest.main(verbosity=2)
