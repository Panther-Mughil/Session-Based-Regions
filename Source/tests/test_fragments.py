"""Offline tests for per-session fragments, validation and allocation safety.

Run directly:
  python3 -B -I tests/test_fragments.py -v

Nothing here reads the game install, writes the committed registry or launches
the game. Every temporary registry and fragment lives in a temp directory.
"""

import argparse
import contextlib
import io
import json
import shutil
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import emit  # noqa: E402
import generate  # noqa: E402
import scan  # noqa: E402

REGISTRY = ROOT / "configs" / "registry.json"
SESSIONS = ROOT / "configs" / "enclaves"
FIXTURE_SESSIONS = ROOT / "tests" / "fixtures" / "sessions"
CANARY = ROOT / "tests" / "fixtures" / "canary"
CANARY_BROKEN = ROOT / "tests" / "fixtures" / "canary_broken"
REAL_FRAGMENT = SESSIONS / "land_of_harvests.json"


def merged(dirs):
    """Load the registry merged with the given fragment folders."""
    return generate.load_registry_data(REGISTRY, sessions_dir=dirs)


def plan(dirs, include_placeholders=False):
    data = merged(dirs)
    policy = generate.build_policy(data, source=str(REGISTRY))
    return data, policy, emit.plan_emission(
        data, policy,
        include_placeholders=include_placeholders,
        vanilla_guids=set(),
    )


class FragmentShapeTest(unittest.TestCase):
    def test_the_real_fragment_is_one_descriptor_with_no_runtime_state(self):
        entry = json.loads(REAL_FRAGMENT.read_text(encoding="utf-8"))
        self.assertEqual(set(entry), set(generate.SESSION_FIELDS))
        for banned in ("guid_library", "lua", "trigger", "items_to_hide"):
            self.assertNotIn(banned, entry)
        self.assertEqual(entry["session_guid"], "2001202000")
        self.assertEqual(entry["script_prefix"], "loh")
        self.assertEqual(entry["guid_range"],
                         {"start": "2001202006", "end": "2001202019"})

    def test_modder_folder_carries_the_real_fragments_only(self):
        json_files = sorted(p.name for p in SESSIONS.glob("*.json"))
        self.assertEqual(json_files, [
            "iximil.json",
            "land_of_harvests.json",
            "natoncy_paradise_in_chains.json",
        ])
        for path in SESSIONS.glob("*.json"):
            text = path.read_text(encoding="utf-8")
            self.assertNotIn("9990000", text)

    def test_old_world_enclave_fixture_hide_set_and_scripts(self):
        # SBR-12: a fake Enclave hosted in the Old World (Moderate).
        # Its hide set is the Moderate menu list minus its own content,
        # and the emitted scripts parse. The fixture lives only under
        # tests/fixtures/; the live build (without it) is separate.
        _data, policy, emission = plan(
            [SESSIONS, ROOT / "tests/fixtures/old_world_enclave"])
        fixture = next(
            s for s in policy.sessions
            if s.session_guid == "2001209000")
        self.assertEqual(fixture.region, "Moderate")
        moderate = policy.regions["Moderate"]
        # Policy rule: host menu + every OTHER same-region session's
        # owned items, minus own keep-unlocked and the global keep set.
        expected = set(moderate.menu_items)
        for other in policy.sessions:
            if (other.session_guid != fixture.session_guid
                    and other.region == "Moderate"):
                expected |= set(other.owned)
        expected -= set(fixture.keep_unlocked)
        expected -= set(policy.global_keep_unlocked)
        self.assertEqual(policy.hide_set(fixture), frozenset(expected))
        # Its own content is never in its own hide set.
        self.assertFalse(policy.hide_set(fixture) & fixture.owned)
        # The Moderate master agrees with the region menu plus the
        # never-unlock row the policy adds (the one extra GUID is the
        # Streets tab curated in -- ruling: Streets stays visible).
        master = json.loads(
            (ROOT / "menu_scanner_out/master/Moderate.json")
            .read_text(encoding="utf-8"))
        menu = set(moderate.menu_items)
        extra = menu - (set(master["hide_set"]) | set(moderate.never_unlock))
        missing = (set(master["hide_set"]) | set(moderate.never_unlock)) - menu
        self.assertEqual(missing, set())
        self.assertLessEqual(len(extra), 1)
        # The emitted live script exists for the fixture session and parses;
        # the retired restore/creative/entered scripts are not emitted.
        text = emission.outputs["data/script/sbr.lua"]
        self.assertIn("2001209000", text)
        for dead in ("sbr_restore.lua", "sbr_restore_creative.lua",
                     "sbr_entered.lua"):
            self.assertNotIn(f"data/script/{dead}", emission.outputs)
        # The fixture's own guid_range no longer allocates a trigger: SBR
        # emits its single reserved timer trigger instead.
        xml = emission.outputs["data/config/export/main/asset/assets.xml"]
        self.assertNotIn("2001209006", xml)
        self.assertIn(emission.allocation["timer"], xml)

    def test_default_build_is_two_sessions_with_the_expected_tables(self):
        _data, policy, emission = plan([SESSIONS])
        self.assertEqual(len(policy.sessions), 3)
        marudia = next(
            s for s in policy.sessions if s.session_guid == "2001202000")
        iximil = next(
            s for s in policy.sessions if s.session_guid == "2001204000")
        manuhiva = next(
            s for s in policy.sessions if s.session_guid == "1405000000")
        self.assertEqual(len(emission.outputs), 15)
        xml = emission.outputs["data/config/export/main/asset/assets.xml"]
        root = ET.fromstring(xml)
        guids = {
            (node.findtext("GUID") or "").strip()
            for node in root.iter("Standard")
        }
        # 17 save-ID flags (Part A) + one SBR-owned timer trigger; the
        # per-Enclave apply triggers, hide/entry triggers and their GUIDs are
        # retired.
        self.assertEqual(len(guids), 17 + 1)
        self.assertIn(emission.allocation["timer"], guids)
        for guid in ("2001202006", "2001204900", "1405003575",
                     "2001202007", "2001202008",
                     "2001204901", "2001204902",
                     "1405003576", "1405003577"):
            self.assertNotIn(guid, guids)
        # Manuhiva (Paradise in Chains): Old World (Moderate) session.
        self.assertEqual(manuhiva.region, "Moderate")
        self.assertEqual(len(policy.hide_set(manuhiva)), 1634)
        self.assertEqual(len(manuhiva.content_items), 50)
        self.assertEqual(len(manuhiva.progression_items), 37)
        self.assertEqual(len(manuhiva.always_on_entry), 4)
        self.assertEqual(len(manuhiva.forced_content), 9)
        self.assertFalse(policy.hide_set(manuhiva) & manuhiva.owned)
        # Real build (no fixtures): each session hides the region menu plus the
        # other session's content, minus the two streets.
        self.assertEqual(len(policy.hide_set(marudia)), 972)
        self.assertEqual(len(policy.hide_set(iximil)), 969)
        self.assertEqual(len(marudia.content_items), 136)
        self.assertEqual(len(marudia.progression_items), 38)
        self.assertEqual(len(marudia.always_on_entry), 12)
        self.assertEqual(len(marudia.forced_content), 55)
        self.assertEqual(len(iximil.content_items), 139)
        self.assertEqual(len(iximil.progression_items), 36)
        self.assertEqual(len(iximil.always_on_entry), 14)
        self.assertEqual(len(iximil.forced_content), 89)
        # The menus list production as chain GUIDs and public buildings
        # directly. items are the 56 BuildingList entries; content_items still
        # carries every building, chain and field module as backend content.
        self.assertEqual(len(iximil.items), 56)
        for guid in ("2001204020", "2001204100", "2001204109",
                     "2001204131", "2001204132", "2001204140",
                     "2001204150", "2001204174", "2001204176",
                     "2001204178", "2001204117", "2001204605"):
            self.assertIn(guid, iximil.items)
        for guid in ("2001204120", "2001204121", "2001204165",
                     "2001204166", "2001204600"):
            self.assertNotIn(guid, iximil.items)
        for guid in ("2001204061", "2001204062", "2001204063",
                     "2001204068", "2001204116", "2001204117",
                     "2001204133", "2001204134", "2001204135",
                     "2001204137", "2001204140", "2001204146",
                     "2001204150", "2001204151", "2001204152",
                     "2001204153", "2001204155", "2001204165",
                     "2001204166", "2001204167", "2001204168",
                     "2001204171", "2001204174", "2001204177",
                     "2001204600", "2001204605", "2001204606"):
            self.assertIn(guid, iximil.content_items)
        for guid in ("2001204136", "2001204138", "2001204139",
                     "2001204163", "2001204164", "2001204154",
                     "2001204156", "2001204157", "2001204158",
                     "2001204159"):
            self.assertNotIn(guid, iximil.content_items)
        # progression_items are the tier-2/3 chains, public buildings and tabs.
        for guid in ("2001204181", "2001204189", "2001204182",
                     "2001204110", "2001204111", "2001204101",
                     "2001204102", "2001204103", "2001204112",
                     "2001204143", "2001204149", "2001204155",
                     "2001204176", "2001204177", "2001204116",
                     "2001204117", "2001204118", "2001204150",
                     "2001204178", "2001204021", "2001204022"):
            self.assertIn(guid, iximil.progression_items)
        for guid in ("2001204140", "2001204142", "2001204144",
                     "2001204120", "2001204122", "2001204137",
                     "2001204130", "2001204151", "2001204152",
                     "2001204153"):
            self.assertNotIn(guid, iximil.progression_items)
        # always_on_entry is the 14 Milpero-tab entries.
        for guid in ("2001204020", "2001204100", "2001204104",
                     "2001204105", "2001204133", "2001204134",
                     "2001204135", "2001204142", "2001204144",
                     "2001204145", "2001204147", "2001204148",
                     "2001204167", "2001204188"):
            self.assertIn(guid, iximil.always_on_entry)
        for guid in ("2001204110", "2001204120", "2001204140",
                     "2001204189"):
            self.assertNotIn(guid, iximil.always_on_entry)
        # No progression item leaks into the entry baseline.
        self.assertFalse(
            set(iximil.progression_items) & set(iximil.always_on_entry))

    def test_two_default_emissions_are_byte_identical(self):
        first = plan([SESSIONS])[2].outputs
        second = plan([SESSIONS])[2].outputs
        self.assertEqual(sorted(first), sorted(second))
        for rel in first:
            self.assertEqual(first[rel], second[rel], rel)

    def test_real_fragment_declares_a_threshold_for_every_progression_item(self):
        entry = json.loads(REAL_FRAGMENT.read_text(encoding="utf-8"))
        rows = entry["progression_thresholds"]
        self.assertEqual(len(rows), 38)
        self.assertEqual({row["item"] for row in rows},
                         set(entry["progression_items"]))
        expected = {
            "2001202160": ("2001202021", 50),
            "2001202161": ("2001202021", 50),
            "2001202163": ("2001202021", 100),
            "2001202149": ("2001202021", 100),
            "2001202157": ("2001202021", 100),
            "2001202158": ("2001202021", 100),
            "2001202175": ("2001202021", 100),
            "2001202159": ("2001202021", 100),
            "2001202162": ("2001202021", 150),
            "2001202182": ("2001202021", 150),
            "2001202135": ("2001202021", 200),
            "2001202142": ("2001202021", 200),
            "2001202183": ("2001202021", 200),
            "2001202180": ("2001202021", 200),
            "2001202169": ("2001202021", 250),
            "2001202143": ("2001202021", 250),
            "2001202144": ("2001202021", 300),
            "2001202151": ("2001202031", 1),
            "2001202172": ("2001202031", 1),
            "2001202145": ("2001202031", 1),
            "2001202146": ("2001202031", 1),
            "2001202164": ("2001202031", 1),
            "2001202184": ("2001202031", 1),
            "2001202148": ("2001202031", 1),
            "2001202166": ("2001202031", 300),
            "2001202174": ("2001202031", 300),
            "2001202176": ("2001202031", 300),
            "2001202173": ("2001202031", 300),
            "2001202494": ("2001202031", 300),
            "2001202495": ("2001202031", 300),
            "2001202496": ("2001202031", 1000),
            "2001202185": ("2001202031", 300),
            "2001202147": ("2001202031", 600),
            "2001202170": ("2001202031", 600),
            "2001202168": ("2001202031", 600),
            "2001202167": ("2001202031", 1000),
            "2001202186": ("2001202031", 1000),
            "2001202187": ("2001202031", 1500),
        }
        got = {row["item"]: (row["level"], row["count"]) for row in rows}
        self.assertEqual(got, expected)

    def test_the_policy_carries_the_threshold_rows(self):
        _data, policy, _emission = plan([SESSIONS])
        marudia = next(
            s for s in policy.sessions if s.session_guid == "2001202000")
        iximil = next(
            s for s in policy.sessions if s.session_guid == "2001204000")
        rows = marudia.progression_thresholds
        self.assertEqual(len(rows), 38)
        got = {row.item: (row.level, row.count) for row in rows}
        self.assertEqual(got["2001202160"], ("2001202021", 50))
        self.assertEqual(got["2001202170"], ("2001202031", 600))
        self.assertNotIn("2001202106", got)
        # Iximil declares a row for every progression item; Big Harbour
        # (2001204189) is the tier-2 row that used to be force-unlocked.
        irows = iximil.progression_thresholds
        self.assertEqual(len(irows), 36)
        self.assertEqual(
            {row.item for row in irows}, set(iximil.progression_items))
        igot = {row.item: (row.level, row.count) for row in irows}
        self.assertEqual(igot["2001204189"], ("2001204010", 200))
        self.assertEqual(igot["2001204113"], ("2001204010", 200))
        self.assertEqual(igot["2001204114"], ("2001204010", 200))
        self.assertEqual(igot["2001204115"], ("2001204010", 200))
        self.assertEqual(igot["2001204116"], ("2001204011", 1000))
        for guid in ("2001204101", "2001204102", "2001204103",
                     "2001204143", "2001204149", "2001204155",
                     "2001204176", "2001204177"):
            self.assertEqual(igot[guid], ("2001204010", 200))
        for guid in ("2001204117", "2001204118", "2001204150",
                     "2001204178", "2001204022"):
            self.assertEqual(igot[guid], ("2001204011", 1000))
        self.assertNotIn("2001204189", iximil.always_on_entry)


class MergeValidationTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name)

    def write(self, name, entry):
        path = self.dir / name
        path.write_text(json.dumps(entry, indent=2) + "\n", encoding="utf-8")
        return path

    def canary_entry(self):
        return json.loads(
            (CANARY / "canary_second_session.json").read_text(encoding="utf-8"))

    def test_duplicate_session_guid_names_both_files(self):
        first = self.canary_entry()
        second = self.canary_entry()
        second["script_prefix"] = "canary_other"
        self.write("a_good.json", first)
        self.write("b_duplicate.json", second)
        with self.assertRaises(generate.PolicyError) as caught:
            merged([SESSIONS, self.dir])
        message = str(caught.exception)
        self.assertIn("duplicate session_guid 2001229000", message)
        self.assertIn("a_good.json", message)
        self.assertIn("b_duplicate.json", message)

    def test_duplicate_script_prefix_names_both_files(self):
        first = self.canary_entry()
        second = self.canary_entry()
        second["session_guid"] = "2001229004"
        second["guid_range"] = {"start": "2001229005", "end": "2001229009"}
        second["categories"] = ["2001229040"]
        second["items"] = []
        second["content_items"] = ["2001229041"]
        second["progression_items"] = []
        self.write("a_good.json", first)
        self.write("b_duplicate.json", second)
        with self.assertRaises(generate.PolicyError) as caught:
            merged([SESSIONS, self.dir])
        message = str(caught.exception)
        self.assertIn("duplicate script_prefix 'canary'", message)
        self.assertIn("a_good.json", message)
        self.assertIn("b_duplicate.json", message)

    def test_unknown_field_is_rejected_with_file_and_field(self):
        entry = self.canary_entry()
        entry["itemz"] = ["2001229099"]
        path = self.write("typo.json", entry)
        with self.assertRaises(generate.PolicyError) as caught:
            merged([SESSIONS, self.dir])
        message = str(caught.exception)
        self.assertIn(str(path), message)
        self.assertIn("itemz", message)

    def test_every_error_is_reported_not_only_the_first(self):
        entry = self.canary_entry()
        entry["itemz"] = ["2001229099"]
        entry["content_items"] = ["2001229020"]
        entry["progression_items"] = ["2001229098"]
        path = self.write("many_errors.json", entry)
        with self.assertRaises(generate.PolicyError) as caught:
            merged([SESSIONS, self.dir])
        message = str(caught.exception)
        self.assertIn(str(path), message)
        self.assertIn("itemz", message)
        self.assertIn("progression_items", message)

    def test_a_fragment_is_validated_against_the_registry_regions(self):
        entry = self.canary_entry()
        entry["region"] = "Nowhere"
        path = self.write("bad_region.json", entry)
        with self.assertRaises(generate.PolicyError) as caught:
            merged([SESSIONS, self.dir])
        message = str(caught.exception)
        self.assertIn(str(path), message)
        self.assertIn("bad_region.json", message)
        self.assertIn("Nowhere", message)

    def test_bad_json_names_the_file(self):
        path = self.dir / "not_json.json"
        path.write_text("{ this is not json", encoding="utf-8")
        with self.assertRaises(generate.PolicyError) as caught:
            merged([SESSIONS, self.dir])
        self.assertIn(str(path), str(caught.exception))
        self.assertIn("not valid JSON", str(caught.exception))

    def test_a_threshold_row_outside_progression_items_fails_only_its_fragment(self):
        good = plan([SESSIONS, CANARY])[2].outputs
        entry = self.canary_entry()
        # 2001229021 is in content_items but NOT in progression_items.
        entry["progression_thresholds"] = [
            {"item": "2001229021", "level": "2001229022", "count": 1}
        ]
        path = self.write("bad_threshold.json", entry)
        with self.assertRaises(generate.PolicyError) as caught:
            merged([SESSIONS, CANARY, self.dir])
        message = str(caught.exception)
        self.assertIn(str(path), message)
        self.assertIn("progression_thresholds", message)
        self.assertIn("not in progression_items", message)
        self.assertNotIn("land_of_harvests.json", message)
        self.assertNotIn("canary_second_session.json", message)
        # The good build is unchanged after the failure.
        again = plan([SESSIONS, CANARY])[2].outputs
        self.assertEqual(good, again)

    def test_a_threshold_row_with_a_bad_count_is_named(self):
        entry = self.canary_entry()
        entry["progression_thresholds"] = [
            {"item": "2001229020", "level": "2001229022", "count": 0}
        ]
        path = self.write("bad_count.json", entry)
        with self.assertRaises(generate.PolicyError) as caught:
            merged([SESSIONS, self.dir])
        message = str(caught.exception)
        self.assertIn(str(path), message)
        self.assertIn("count", message)
        self.assertIn("positive integer", message)

    def test_a_threshold_row_unknown_field_is_named(self):
        entry = self.canary_entry()
        entry["progression_thresholds"] = [
            {"item": "2001229020", "level": "2001229022", "counter": 1}
        ]
        path = self.write("bad_threshold_field.json", entry)
        with self.assertRaises(generate.PolicyError) as caught:
            merged([SESSIONS, self.dir])
        message = str(caught.exception)
        self.assertIn(str(path), message)
        self.assertIn("counter", message)
        self.assertIn("unknown field", message)

    def test_a_duplicate_threshold_item_is_named(self):
        entry = self.canary_entry()
        entry["progression_thresholds"] = [
            {"item": "2001229020", "level": "2001229022", "count": 1},
            {"item": "2001229020", "level": "2001229022", "count": 2},
        ]
        path = self.write("dup_threshold.json", entry)
        with self.assertRaises(generate.PolicyError) as caught:
            merged([SESSIONS, self.dir])
        message = str(caught.exception)
        self.assertIn(str(path), message)
        self.assertIn("lists item 2001229020 twice", message)


class CanaryTest(unittest.TestCase):
    def test_a_good_canary_emits_alongside_the_real_session(self):
        _data, policy, emission = plan([SESSIONS, CANARY])
        self.assertEqual(
            sorted(s.session_guid for s in policy.sessions),
            ["1405000000", "2001202000", "2001204000", "2001229000"],
        )
        xml = emission.outputs["data/config/export/main/asset/assets.xml"]
        root = ET.fromstring(xml)
        # 17 save-ID flags (Part A), plus one SBR-owned timer trigger; the
        # per-Enclave apply and hide/entry triggers are retired.
        self.assertEqual(len(root.findall("ModOp")), 17 + 1)
        guids = {
            (node.findtext("GUID") or "").strip()
            for node in root.iter("Standard")
        }
        self.assertEqual(len(guids), 17 + 1)
        self.assertEqual(sorted(emission.allocation), ["timer"])
        self.assertIn(emission.allocation["timer"], guids)
        for key in ("hide:2001229000", "entry_apply:2001229000",
                    "apply:2001229000"):
            self.assertNotIn(key, emission.allocation)

    def test_a_bad_canary_fails_only_itself(self):
        # The good build is unchanged. Adding the deliberately broken fixture
        # fails the whole build with the broken file named, and never names the
        # good fragment.
        good = plan([SESSIONS, CANARY])[2].outputs
        with self.assertRaises(generate.PolicyError) as caught:
            merged([SESSIONS, CANARY, CANARY_BROKEN])
        message = str(caught.exception)
        self.assertIn("canary_broken_session.json", message)
        self.assertNotIn("land_of_harvests.json", message)
        self.assertNotIn("canary_second_session.json", message)
        # Recomputing the good build after the failure is byte-identical.
        again = plan([SESSIONS, CANARY])[2].outputs
        self.assertEqual(good, again)


class ScanFragmentWriteTest(unittest.TestCase):
    def test_scan_writes_session_additions_into_the_fragment(self):
        with tempfile.TemporaryDirectory() as raw:
            folder = Path(raw)
            fragment = folder / REAL_FRAGMENT.name
            shutil.copyfile(REAL_FRAGMENT, fragment)
            result = {
                "sessions": {
                    "2001202000": {"session_additions": ["2001229070"]}
                }
            }
            changed = scan.apply_to_fragments(folder, result)
            self.assertEqual(list(changed), [fragment])
            self.assertIn("2001229070", changed[fragment])
            self.assertNotIn("2001229070",
                             fragment.read_text(encoding="utf-8"))
            fragment.write_text(changed[fragment], encoding="utf-8")
            written = json.loads(fragment.read_text(encoding="utf-8"))
            self.assertEqual(written["session_additions"], ["2001229070"])
            # Re-serialising the fragment keeps the consumer-owned thresholds.
            self.assertEqual(len(written["progression_thresholds"]), 38)
            self.assertNotIn("guid_library", written)

    def test_scan_leaves_an_unchanged_fragment_alone(self):
        with tempfile.TemporaryDirectory() as raw:
            folder = Path(raw)
            fragment = folder / REAL_FRAGMENT.name
            shutil.copyfile(REAL_FRAGMENT, fragment)
            changed = scan.apply_to_fragments(
                folder, {"sessions": {"2001202000": {"session_additions": []}}})
            self.assertEqual(changed, {})


class AllocationSafetyTest(unittest.TestCase):
    def base(self, dirs=(SESSIONS,)):
        data = merged(list(dirs))
        return data, generate.build_policy(data, source=str(REGISTRY))

    def test_guid_range_is_ignored_by_emission_and_optional(self):
        # Two sessions may declare the same legacy guid_range (and one may
        # omit it): emission allocates only SBR's single timer trigger.
        data, policy = self.base()
        entry = json.loads(
            (CANARY / "canary_second_session.json").read_text(encoding="utf-8"))
        entry["session_guid"] = "2001229010"
        entry["script_prefix"] = "range_collision"
        entry["guid_range"] = {"start": "2001202006", "end": "2001202006"}
        entry["categories"] = ["2001229040"]
        entry["items"] = []
        entry["content_items"] = ["2001229041"]
        entry["progression_items"] = []
        entry["always_on_entry"] = []
        data["sessions"].append(entry)
        policy = generate.build_policy(data, source=str(REGISTRY))
        emission = emit.plan_emission(data, policy, vanilla_guids=set())
        self.assertEqual(sorted(emission.allocation), ["timer"])
        # A real fragment without guid_range passes validation.
        entry_without = {
            "mod_id": "no_range_mod",
            "mod_name": "No Range",
            "session_guid": "2001229060",
            "session_name": "No Range",
            "region": "Colony01",
            "script_prefix": "no_range",
            "categories": ["2001229061"],
            "items": [],
            "keep_unlocked": [],
            "placeholder": False,
            "session_additions": [],
            "content_items": ["2001229062"],
            "progression_items": [],
            "always_on_entry": [],
        }
        self.assertEqual(
            generate._fragment_errors(entry_without, "no_range.json"), [])

    def test_the_timer_trigger_emits_with_zero_enclaves(self):
        import dataclasses
        data = merged([SESSIONS])
        policy = generate.build_policy(data, source=str(REGISTRY))
        policy = dataclasses.replace(policy, sessions=())
        emission = emit.plan_emission(
            data, policy, vanilla_guids=set())
        self.assertEqual(policy.sessions, ())
        root = ET.fromstring(
            emission.outputs["data/config/export/main/asset/assets.xml"])
        self.assertEqual(len(root.findall("ModOp")), 17 + 1)
        self.assertEqual(sorted(emission.allocation), ["timer"])
        self.assertIn(emission.allocation["timer"],
                      emission.outputs[
                          "data/config/export/main/asset/assets.xml"])

    def test_a_retired_key_is_not_reallocated(self):
        data, policy = self.base()
        library = data["guid_library"]
        # Free the live timer slot, then retire the GUID it used to hold. The
        # freed timer first-fits past the retired 2001229992.
        library["allocations"].pop("timer", None)
        library.setdefault("retired", {})["timer:old"] = "2001229992"
        emission = emit.plan_emission(data, policy, vanilla_guids=set())
        chosen = int(emission.allocation["timer"])
        self.assertNotEqual(chosen, 2001229992)
        self.assertEqual(chosen, 2001229993)
        retired = data["guid_library"]["retired"]
        self.assertEqual(retired["timer:old"], "2001229992")

    def test_a_stale_live_allocation_is_automatically_retired(self):
        data, policy = self.base()
        data["guid_library"]["allocations"]["obsolete:hide"] = "2001229975"
        emission = emit.plan_emission(data, policy, vanilla_guids=set())
        retired = data["guid_library"]["retired"]
        self.assertEqual(retired["obsolete:hide"], "2001229975")
        self.assertNotIn("obsolete:hide", data["guid_library"]["allocations"])
        emitted_guids = {
            value for value in emission.allocation.values()
        }
        self.assertNotIn("2001229975", emitted_guids)

    def test_the_generic_anchor_is_independent_of_merge_order(self):
        data, policy = self.base([SESSIONS, CANARY])
        first = emit.anchor_session(policy.sessions)
        reversed_sessions = list(reversed(policy.sessions))
        self.assertEqual(first, emit.anchor_session(reversed_sessions))
        self.assertEqual(first, "1405000000")

    def test_the_ledger_is_written_to_the_base_registry_not_the_fragment(self):
        with tempfile.TemporaryDirectory() as raw:
            temp = Path(raw)
            registry_copy = temp / "registry.json"
            shutil.copyfile(REGISTRY, registry_copy)
            # The base registry carries no regions; the data files sit beside
            # it, so copy them next to the temporary registry too.
            shutil.copytree(ROOT / "configs" / "regions", temp / "regions")
            shutil.copytree(ROOT / "configs" / "mods", temp / "mods")
            sessions_copy = temp / "enclaves"
            sessions_copy.mkdir()
            fragment_copy = sessions_copy / REAL_FRAGMENT.name
            shutil.copyfile(REAL_FRAGMENT, fragment_copy)
            fragment_before = fragment_copy.read_text(encoding="utf-8")
            registry_before = registry_copy.read_text(encoding="utf-8")
            out = temp / "out"

            args = argparse.Namespace(
                registry=str(registry_copy),
                out=str(out),
                include_placeholders=False,
                dry_run=False,
                no_write_registry=True,
                vanilla_index=str(temp / "missing-vanilla-index.json"),
            )
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(emit.run(args), 0)
            self.assertEqual(registry_copy.read_text(encoding="utf-8"),
                             registry_before)
            self.assertEqual(fragment_copy.read_text(encoding="utf-8"),
                             fragment_before)

            args.no_write_registry = False
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(emit.run(args), 0)
            written = json.loads(registry_copy.read_text(encoding="utf-8"))
            self.assertIn(
                "timer", written["guid_library"]["allocations"])
            self.assertEqual(fragment_copy.read_text(encoding="utf-8"),
                             fragment_before)
            fragment = json.loads(fragment_copy.read_text(encoding="utf-8"))
            self.assertNotIn("guid_library", fragment)


class LegacyFolderTest(unittest.TestCase):
    def test_the_retired_sessions_folder_fails_generation(self):
        with tempfile.TemporaryDirectory() as raw:
            temp = Path(raw)
            registry_copy = temp / "registry.json"
            shutil.copyfile(REGISTRY, registry_copy)
            (temp / "sessions").mkdir()
            with self.assertRaises(generate.PolicyError) as caught:
                generate.load_registry_data(registry_copy)
            message = str(caught.exception)
            self.assertIn("still exists", message)
            self.assertIn("configs/enclaves", message)


if __name__ == "__main__":
    unittest.main(verbosity=2)
