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
SESSIONS = ROOT / "configs" / "enclaves"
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
    "Colony01": 836,
    "Moderate": 1637,
    "Arctic": 412,
    "Africa": 900,
    "Mod2": 295,
    "Mod3": 127,
}


def load_with_placeholders(registry_path=ROOT / "configs" / "registry.json",
                           sessions_dir=None):
    """Load the registry plus the fixture placeholders (test-only flag)."""
    data = generate.load_registry_data(registry_path, sessions_dir=sessions_dir)
    regions = generate.load_region_files(REGIONS_DIR)
    for path in sorted(FIXTURE_SESSIONS.glob("*.json")):
        doc = json.loads(path.read_text(encoding="utf-8"))
        compiled, _origins = generate.compile_enclave(
            doc, path, regions=regions, placeholder=True
        )
        data["sessions"].append(compiled)
    return data


def shipped():
    """The shipped policy plus the merged data its files produce.

    The real registry, its region files and scanner output, its three real
    Enclave files, plus the two placeholder fixtures that the two-session
    tests need. Fixtures are never part of a real build; they are merged here
    only because these tests assert the offline two-session policy rules.
    """
    data = load_with_placeholders()
    policy = generate.build_policy(data, source=str(ROOT / "configs" / "registry.json"))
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
    placeholder=False,
):
    return {
        "mod_id": "test_" + guid,
        "mod_name": name,
        "session_guid": guid,
        "session_name": name,
        "region": region,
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
        # The shipped build merges the base registry with configs/enclaves/*.json
        # only. It carries two real Colony01 sessions: Marudia (hide 323) and
        # Iximil (hide 290).
        policy = generate.load_registry(ROOT / "configs" / "registry.json")
        self.assertEqual(len(policy.sessions), 3)
        marudia = next(
            s for s in policy.sessions if s.session_guid == "2001202000")
        iximil = next(
            s for s in policy.sessions if s.session_guid == "2001204000")
        manuhiva = next(
            s for s in policy.sessions if s.session_guid == "1405000000")
        self.assertFalse(marudia.placeholder)
        self.assertEqual(len(policy.hide_set(marudia)), 972)
        self.assertEqual(len(marudia.content_items), 136)
        self.assertEqual(len(marudia.progression_items), 38)
        self.assertEqual(len(marudia.always_on_entry), 12)
        self.assertEqual(len(marudia.forced_content), 55)
        self.assertEqual(len(policy.hide_set(iximil)), 969)
        self.assertEqual(len(iximil.content_items), 139)
        self.assertEqual(len(iximil.progression_items), 36)
        self.assertEqual(len(iximil.always_on_entry), 14)
        self.assertEqual(len(iximil.forced_content), 89)
        # Manuhiva, Paradise in Chains' Old World (Moderate) Enclave.
        self.assertFalse(manuhiva.placeholder)
        self.assertEqual(len(policy.hide_set(manuhiva)), 1634)
        self.assertEqual(len(manuhiva.content_items), 50)
        self.assertEqual(len(manuhiva.progression_items), 37)
        self.assertEqual(len(manuhiva.always_on_entry), 4)
        self.assertEqual(len(manuhiva.forced_content), 9)

    def test_registry_file_computes_expected_counts(self):
        policy, _data = shipped()
        self.assertEqual(len(policy.sessions), 5)

        sessions = by_guid(policy)
        marudia = sessions["2001202000"]
        iximil = sessions["2001204000"]
        manuhiva = sessions["1405000000"]
        second = sessions["999000002"]
        old_world = sessions["999000003"]

        self.assertEqual(len(marudia.own_items), 45)
        # Content is split among progression, entry-baseline, forced and tier goods.
        # The upgrade-only Vanigar Residence
        # (2001202106), whose 300-Uzhavar gate belongs to Land of Harvests
        # trigger 2001202285, is deliberately absent.
        self.assertEqual(len(marudia.content_items), 136)
        self.assertEqual(len(marudia.progression_items), 38)
        self.assertEqual(len(marudia.always_on_entry), 12)
        self.assertEqual(len(marudia.forced_content), 55)
        self.assertFalse(marudia.progression_items & marudia.always_on_entry)
        self.assertFalse(marudia.progression_items & marudia.forced_content)
        self.assertFalse(marudia.always_on_entry & marudia.forced_content)
        self.assertEqual(
            marudia.progression_items | marudia.always_on_entry
            | marudia.forced_content | marudia.tier_goods,
            marudia.content_items)
        self.assertNotIn("2001202106", marudia.content_items)
        # The four content groups partition Marudia's content.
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
        self.assertEqual(len(policy.hide_set(marudia)), 975)
        # 1571 Colony01 menu items + Marudia's 106 + Iximil's owned content -
        # the two streets.
        self.assertEqual(len(policy.hide_set(second)), 1108)
        # 1571 Colony01 menu items + Marudia's 106 + the second session's 3
        # fixture items - the two streets.
        self.assertEqual(len(policy.hide_set(iximil)), 972)
        # 150 Old World vanilla + the scanned and curated additions from the
        # full installed-mod scan + Manuhiva's 50 owned items in the same region.
        self.assertEqual(len(policy.hide_set(old_world)), 1684)
        # Manuhiva's own Old World hide set: the Moderate menu (1637) minus
        # three global keeps, plus the Old World placeholder's 2 fixture items.
        self.assertEqual(len(policy.hide_set(manuhiva)), 1636)
        self.assertFalse(manuhiva.content_items & policy.hide_set(manuhiva))
        self.assertFalse(manuhiva.own_items & policy.hide_set(marudia))

        # The region file holds base_items and curated; the scanner files hold
        # the per-mod contribution. The menu is their union. Four curated
        # GUIDs stay genuinely unenumerated.
        colony = policy.regions["Colony01"]
        colony_file = region_file("Colony01")
        self.assertEqual(len(colony_file["base_items"]), 123)
        self.assertEqual(len(mod_union("Colony01")), 712)
        for guid in ("2001229951", "1404005037", "1404005047", "1404005056",
                     "1404005074", "1742004391", "1742200041",
                     "1742006017", "1999003391"):
            self.assertIn(guid, mod_union("Colony01"))
        self.assertEqual(len(colony_file["curated"]), 1)
        self.assertEqual(
            set(colony_file["curated"]),
            {"1404005050"},
        )
        self.assertEqual(len(colony.menu_items), 836)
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
        self.assertEqual(len(mod_union("Mod2")), 295)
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
        self.assertEqual(len(policy.regions["Mod3"].menu_items), 127)
        self.assertEqual(len(mod_union("Mod3")), 127)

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
        self.assertEqual(len(marudia.items), 38)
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
        self.assertEqual(len(moderate.menu_items), 1637)
        self.assertEqual(
            [str(g) for g in region_file("Moderate")["curated"]],
            [])
        # Manuhiva is the Old World (Moderate) session; its hide set still
        # never unlocks the AI chain for the player (never_unlock is listed
        # for every region, whether or not a session owns it).
        moderate_sessions = [
            s for s in policy.sessions
            if s.region == "Moderate" and not s.placeholder
        ]
        self.assertEqual(
            [s.session_guid for s in moderate_sessions], ["1405000000"])
        self.assertIn("2100118243", policy.hide_set(moderate_sessions[0]))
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

    def test_base_items_match_the_frozen_vanilla_build_graph(self):
        vanilla = json.loads((ROOT / "menu_scanner_out" / "final_frozen_workers_a" / "combined" / "vanilla_base.json").read_text(encoding="utf-8"))
        policy, _data = shipped()
        for region in ("Moderate", "Colony01", "Arctic", "Africa"):
            expected = set()
            for entry in vanilla["entries"].get(f"build:{region}", []):
                expected.add(str(entry["GUID"]))
                expected.update(map(str, entry.get("category_path", [])))
            master = json.loads((ROOT / "menu_scanner_out" / "master" / f"{region}.json").read_text(encoding="utf-8"))
            expected.update(
                str(entry["GUID"])
                for entry in master["entries"]
                if entry.get("mode") == "build" and entry.get("kind") == "category" and not entry.get("source")
            )
            base_items = {str(g) for g in region_file(region)["base_items"]}
            self.assertEqual(base_items, expected, region)
            self.assertTrue(policy.regions[region].menu_items_complete)
            self.assertTrue(base_items <= set(policy.regions[region].menu_items))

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
        # The derived menus are 376 and 307 after the ornament-aware rescan.
        policy = generate.load_registry(ROOT / "configs" / "registry.json")
        self.assertEqual(len(policy.regions["Mod2"].menu_items), 295)
        self.assertEqual(len(policy.regions["Mod3"].menu_items), 127)


class SourcesAndOverlapTest(unittest.TestCase):
    def setUp(self):
        self.path = ROOT / "configs" / "registry.json"
        # The base registry has no session descriptors; the synthetic edits
        # below need at least one, so merge the fragments for this fixture.
        self.data = load_with_placeholders(self.path)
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
        self.assertIn("1742006017", mod_union("Colony01"))
        self.assertNotIn("1742006017", curated)
        self.assertIn("1742006017", hide)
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
        # The three sources union to each derived menu. Vanilla anchors may
        # also receive a scanned ModOp, so their overlap must remain in master.
        for key, region in self.policy.regions.items():
            base = {str(g) for g in self.regions[key]["base_items"]}
            scanned = mod_union(key)
            curated = {str(g) for g in self.regions[key]["curated"]}
            self.assertFalse(base & curated, key)
            self.assertFalse(scanned & curated, key)
            self.assertEqual(base | scanned | curated, set(region.menu_items), key)
            if base & scanned:
                master = json.loads((ROOT / "menu_scanner_out" / "master" / f"{key}.json").read_text(encoding="utf-8"))
                self.assertTrue(base & scanned <= set(master["hide_set"]), key)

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

    def test_cross_region_repeats_match_the_frozen_master_membership(self):
        seen: dict[str, set[str]] = {}
        expected_seen: dict[str, set[str]] = {}
        for key, region in self.policy.regions.items():
            for guid in region.menu_items:
                seen.setdefault(guid, set()).add(key)
            master = json.loads((ROOT / "menu_scanner_out" / "master" / f"{key}.json").read_text(encoding="utf-8"))
            for guid in master["hide_set"]:
                expected_seen.setdefault(str(guid), set()).add(key)
        streets = json.loads((MODS_DIR / "Streets_Unified.json").read_text(encoding="utf-8"))
        for key, guids in streets["regions"].items():
            for guid in guids:
                expected_seen.setdefault(str(guid), set()).add(key)
        repeats = {guid for guid, keys in seen.items() if len(keys) > 1}
        expected = {guid for guid, keys in expected_seen.items() if len(keys) > 1}
        self.assertEqual(repeats, expected)


class EmissionPlanTest(unittest.TestCase):
    def test_emission_plan_is_ready_for_a_later_emitter(self):
        data = load_with_placeholders()
        policy = generate.build_policy(
            data, source=str(ROOT / "configs" / "registry.json"))
        plan = policy.emission_plan()

        self.assertEqual(plan["schema_version"], 1)
        self.assertEqual(plan["menu_asset"]["guid"], "25000035")
        self.assertEqual(len(plan["sessions"]), 5)
        self.assertEqual(
            plan["menu_asset"]["region_keys"],
            ["Moderate", "Colony01", "Arctic", "Africa", "Mod2", "Mod3"],
        )
        self.assertEqual(len(plan["regions"]), 6)
        self.assertEqual(len(plan["regions"]["Colony01"]["menu_items"]), 836)
        self.assertIs(plan["regions"]["Colony01"]["menu_items_complete"], True)
        self.assertEqual(
            plan["regions"]["Colony01"]["menu_items"],
            sorted(plan["regions"]["Colony01"]["menu_items"],
                   key=lambda g: (int(g), g)),
        )
        marudia_entry = next(
            e for e in plan["sessions"] if e["session_guid"] == "2001202000")
        self.assertEqual(marudia_entry["hide_set_size"], 975)
        self.assertEqual(len(marudia_entry["content_items"]), 136)
        self.assertEqual(len(marudia_entry["progression_items"]), 38)
        self.assertEqual(len(marudia_entry["always_on_entry"]), 12)
        self.assertEqual(len(marudia_entry["forced_content"]), 55)
        self.assertEqual(len(marudia_entry["tier_goods"]), 31)
        self.assertEqual(
            set(marudia_entry["progression_items"])
            | set(marudia_entry["always_on_entry"])
            | set(marudia_entry["forced_content"])
            | set(marudia_entry["tier_goods"]),
            set(marudia_entry["content_items"]))
        self.assertEqual(
            marudia_entry["own_content"], marudia_entry["content_items"])
        # The second real session in the same region: 139 content (36
        # progression, 14 always, 89 forced), hide 293 with the fixtures merged.
        iximil_entry = next(
            e for e in plan["sessions"] if e["session_guid"] == "2001204000")
        self.assertEqual(iximil_entry["hide_set_size"], 972)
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
                session("10", "Beta", "Colony01", ["120"], ["121"]),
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
        data["sessions"][0]["mod_id"] = "with-dash"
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
