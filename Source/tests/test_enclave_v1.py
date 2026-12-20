"""Tests for the SBR-31 new Enclave file and add-on loader (steps 1-3).

Run directly:
  python3 -B -I tests/test_enclave_v1.py -v
"""

import contextlib
import copy
import importlib.util
import io
import json
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import emit  # noqa: E402
import generate  # noqa: E402
import scan  # noqa: E402

REGISTRY = ROOT / "configs" / "registry.json"
REGIONS = ROOT / "configs" / "regions"
ENCLAVES = ROOT / "configs" / "enclaves"
ENCLAVES_V1 = ENCLAVES
ARCHIVED_V0 = (
    ROOT.parents[2] / "Archives" / "sbr_enclave_files_v0_2026_12_20"
)
MODS = ROOT / "configs" / "mods"
ADDON_FIXTURE = (
    ROOT / "tests" / "fixtures" / "addons" / "land_of_harvests"
    / "fake_marudia_s_tier.json"
)


def load_converter():
    path = ROOT / "tools" / "convert_enclave_v0_to_v1.py"
    spec = importlib.util.spec_from_file_location("convert_enclave_v0_to_v1", path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


CONVERTER = load_converter()


def emission(configs_dir):
    reg = Path(configs_dir) / "registry.json"
    registry = generate.load_registry_data(reg)
    policy = generate.build_policy(registry, source=str(reg))
    return emit.plan_emission(
        registry, policy,
        vanilla_guids=emit.load_vanilla_guids(emit.DEFAULT_VANILLA_INDEX),
    ).outputs


class ConverterTest(unittest.TestCase):
    def test_converter_runs_on_the_three_real_files(self):
        with tempfile.TemporaryDirectory() as raw:
            out = Path(raw) / "enclaves_v1"
            with contextlib.redirect_stdout(io.StringIO()):
                code = CONVERTER.main(["--out", str(out), str(ARCHIVED_V0)])
            self.assertEqual(code, 0)
            self.assertEqual(
                sorted(p.name for p in out.glob("*.json")),
                ["iximil.json", "land_of_harvests.json",
                 "natoncy_paradise_in_chains.json"],
            )
            for path in out.glob("*.json"):
                doc = json.loads(path.read_text(encoding="utf-8"))
                self.assertEqual(doc["format_version"], 1)
                self.assertEqual(doc["mod_id"], path.stem)

    def test_converter_refuses_progression_threshold_mismatch(self):
        old = json.loads((ARCHIVED_V0 / "land_of_harvests.json").read_text())
        broken = copy.deepcopy(old)
        broken["progression_thresholds"] = broken["progression_thresholds"][:-1]
        with self.assertRaises(CONVERTER.FormatError):
            CONVERTER.convert_old(broken, {}, set())

    def test_converted_files_compile_back_to_every_old_list(self):
        global_keep = {
            str(guid)
            for guid in json.loads(
                REGISTRY.read_text(encoding="utf-8")
            )["global_keep_unlocked"]
        }
        for old_path in sorted(ARCHIVED_V0.glob("*.json")):
            old = json.loads(old_path.read_text(encoding="utf-8"))
            new_path = ENCLAVES_V1 / old_path.name
            new = json.loads(new_path.read_text(encoding="utf-8"))
            compiled, _origins = generate.compile_enclave(new, new_path)
            for field in ("categories", "items", "content_items",
                          "progression_items", "always_on_entry",
                          "tier_goods"):
                self.assertEqual(
                    sorted(compiled[field], key=int),
                    sorted(old.get(field, []), key=int),
                    f"{old_path.name}: {field}",
                )
            expected_keep = sorted(
                (str(guid) for guid in old.get("keep_unlocked", [])
                 if str(guid) not in global_keep),
                key=int,
            )
            self.assertEqual(
                sorted(compiled["keep_unlocked"], key=int),
                expected_keep,
                f"{old_path.name}: keep_unlocked",
            )
            got_thresholds = {
                row["item"]: (row["level"], row["count"])
                for row in compiled["progression_thresholds"]
            }
            want_thresholds = {
                row["item"]: (row["level"], row["count"])
                for row in old["progression_thresholds"]
            }
            self.assertEqual(got_thresholds, want_thresholds, old_path.name)


class IdentityTest(unittest.TestCase):
    HASH = re.compile(r'^(LOG_STATE\.rhash = |local REGISTRY_HASH = )"[0-9a-f]{8}"$')

    def _strip_hash(self, text):
        lines = text.splitlines()
        hits = [i for i, line in enumerate(lines) if self.HASH.match(line)]
        return (
            "\n".join("<hash>" if i in hits else line
                      for i, line in enumerate(lines)),
            len(hits),
        )

    def test_new_format_emits_all_15_files_identical_apart_from_hash(self):
        # "Before" is the archived v0 files converted on the fly; "after" is
        # the shipped format-1 files in configs/enclaves.
        before = emission(ROOT / "configs")
        global_keep = {
            str(guid)
            for guid in json.loads(
                REGISTRY.read_text(encoding="utf-8")
            )["global_keep_unlocked"]
        }
        with tempfile.TemporaryDirectory(prefix="sbr31_identity_") as raw:
            temp = Path(raw)
            (temp / "configs").mkdir()
            shutil.copyfile(REGISTRY, temp / "configs" / "registry.json")
            shutil.copytree(REGIONS, temp / "configs" / "regions")
            shutil.copytree(MODS, temp / "configs" / "mods")
            (temp / "configs" / "enclaves").mkdir()
            for path in sorted(ARCHIVED_V0.glob("*.json")):
                old = json.loads(path.read_text(encoding="utf-8"))
                new = CONVERTER.convert_old(old, {}, global_keep)
                (temp / "configs" / "enclaves" / path.name).write_text(
                    CONVERTER.dumps(new), encoding="utf-8"
                )
            after = emission(temp / "configs")
        self.assertEqual(sorted(before), sorted(after))
        self.assertEqual(len(after), 15)
        hash_only = {}
        different = []
        for rel in sorted(before):
            if before[rel] == after[rel]:
                continue
            left, nl = self._strip_hash(before[rel])
            right, nr = self._strip_hash(after[rel])
            if left == right:
                hash_only[rel] = (nl, nr)
            else:
                different.append(rel)
        self.assertEqual(different, [])
        # The two compiled records are equal, so even the hash matches; if a
        # label differs it may only be the two registry-hash lines.
        self.assertIn(list(hash_only), ([], ["data/script/sbr.lua"]))
        if hash_only:
            self.assertEqual(hash_only["data/script/sbr.lua"], (2, 2))


class AddonTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name)
        self.base_path = ENCLAVES_V1 / "land_of_harvests.json"
        self.base = json.loads(self.base_path.read_text(encoding="utf-8"))
        self.addon_path = (
            self.dir / "addons" / "land_of_harvests"
            / "fake_marudia_s_tier.json"
        )
        self.addon_path.parent.mkdir(parents=True)
        shutil.copyfile(ADDON_FIXTURE, self.addon_path)
        self.addon = json.loads(self.addon_path.read_text(encoding="utf-8"))
        self.regions = generate.load_region_files(REGIONS)

    def compile(self, addons=None):
        return generate.compile_enclave(
            self.base, self.base_path,
            addons if addons is not None else [(self.addon_path, self.addon)],
            regions=self.regions,
        )

    def write_addon(self, mod_id, doc):
        path = self.dir / "addons" / "land_of_harvests" / f"{mod_id}.json"
        path.write_text(json.dumps(doc, indent=2) + "\n", encoding="utf-8")
        return path

    def test_t1_fake_s_tier_merges(self):
        old, origins = self.compile()
        self.assertEqual(len(old["content_items"]), 144)
        self.assertEqual(len(old["progression_items"]), 43)
        self.assertEqual(len(old["always_on_entry"]), 12)
        self.assertEqual(len(old["tier_goods"]), 32)
        self.assertEqual(len(old["categories"]), 8)
        self.assertEqual(len(old["items"]), 42)
        self.assertEqual(
            len(self.base.get("tiers", {})) + len(self.addon["tiers"]), 3
        )
        self.assertIn("1999000002", old["categories"])
        self.assertIn("1999000010", old["items"])
        self.assertIn("1999000030", old["tier_goods"])
        self.assertEqual(origins["1999000002"], str(self.addon_path))

    def test_t3_addon_tier_and_tab_used_by_a_row(self):
        old, _origins = self.compile()
        rows = {row["item"]: row for row in old["progression_thresholds"]}
        self.assertEqual(rows["1999000002"]["level"], "1999000001")
        self.assertEqual(rows["1999000013"]["level"], "2001202021")
        self.assertEqual(rows["1999000013"]["count"], 150)

    def test_t4_reused_base_guid_is_refused_naming_both_files(self):
        bad = copy.deepcopy(self.addon)
        bad["menu"].append({
            "guid": 2001202102, "name": "clash with Sandhai (Marketplace)",
            "unlock": "entry",
        })
        path = self.write_addon("fake_marudia_s_tier", bad)
        with self.assertRaises(generate.PolicyError) as caught:
            self.compile([(path, bad)])
        message = str(caught.exception)
        self.assertIn(str(self.addon_path), message)
        self.assertIn(str(self.base_path), message)

    def test_t5_two_addons_claiming_one_guid_are_refused(self):
        second = copy.deepcopy(self.addon)
        second["mod_id"] = "fake_second_addon"
        second["tiers"] = {"t_tier": 1999000501}
        second["menu"] = [
            {"guid": 1999000011, "unlock": {"tier": "t_tier", "count": 5}}
        ]
        second["tabs"] = []
        second["other"] = []
        second_path = self.write_addon("fake_second_addon", second)
        with self.assertRaises(generate.PolicyError) as caught:
            self.compile([
                (self.addon_path, self.addon),
                (second_path, second),
            ])
        message = str(caught.exception)
        self.assertIn(str(self.addon_path), message)
        self.assertIn(str(second_path), message)

    def test_t6_addon_may_only_add(self):
        bad = copy.deepcopy(self.addon)
        bad["keep_visible"] = [101308]
        bad["session"] = 1999000099
        path = self.write_addon("fake_marudia_s_tier", bad)
        with self.assertRaises(generate.PolicyError) as caught:
            self.compile([(path, bad)])
        message = str(caught.exception)
        self.assertIn("an add-on may only add", message)
        self.assertIn("keep_visible", message)
        self.assertIn("session", message)

    def test_t7_addon_cannot_redefine_base_tier(self):
        bad = copy.deepcopy(self.addon)
        bad["tiers"]["uzhavar"] = 1999000777
        path = self.write_addon("fake_marudia_s_tier", bad)
        with self.assertRaises(generate.PolicyError) as caught:
            self.compile([(path, bad)])
        message = str(caught.exception)
        self.assertIn("uzhavar", message)
        self.assertIn("may not redefine a tier", message)

    def test_t8_undefined_tier_is_refused_with_known_tiers(self):
        bad = copy.deepcopy(self.addon)
        bad["menu"][0]["unlock"] = {"tier": "no_such_tier", "count": 5}
        path = self.write_addon("fake_marudia_s_tier", bad)
        with self.assertRaises(generate.PolicyError) as caught:
            self.compile([(path, bad)])
        message = str(caught.exception)
        self.assertIn("no_such_tier", message)
        self.assertIn("uzhavar", message)
        self.assertIn("s_tier", message)

    def test_t9_orphan_addon_folder_is_refused(self):
        enclaves = self.dir / "enclaves"
        enclaves.mkdir()
        shutil.copyfile(self.base_path, enclaves / "land_of_harvests.json")
        orphan = self.dir / "addons" / "unknown_enclave"
        orphan.mkdir(parents=True)
        doc = copy.deepcopy(self.addon)
        doc["adds_to"] = "unknown_enclave"
        (orphan / "orphan_addon.json").write_text(
            json.dumps(doc, indent=2) + "\n", encoding="utf-8"
        )
        with self.assertRaises(generate.PolicyError) as caught:
            generate.load_enclaves(
                enclaves, regions=self.regions,
                addons_dir=[self.dir / "addons"],
            )
        self.assertIn("ADDON_ORPHAN", str(caught.exception))
        self.assertIn("unknown_enclave", str(caught.exception))

    def test_t10_adds_to_and_file_name_must_match(self):
        bad = copy.deepcopy(self.addon)
        bad["adds_to"] = "other_enclave"
        path = self.write_addon("fake_marudia_s_tier", bad)
        with self.assertRaises(generate.PolicyError) as caught:
            self.compile([(path, bad)])
        self.assertIn("adds_to", str(caught.exception))
        self.assertIn("land_of_harvests", str(caught.exception))
        bad2 = copy.deepcopy(self.addon)
        bad2["mod_id"] = "different_mod_id"
        path2 = self.write_addon("fake_marudia_s_tier", bad2)
        with self.assertRaises(generate.PolicyError) as caught:
            self.compile([(path2, bad2)])
        self.assertIn("must equal the file name", str(caught.exception))

    def test_t11_bad_unlock_rows_are_named(self):
        cases = []
        missing = copy.deepcopy(self.base)
        del missing["menu"][0]["unlock"]
        cases.append(("missing", missing, "unlock: is required"))
        unknown = copy.deepcopy(self.base)
        unknown["menu"][0]["unlock"] = "later"
        cases.append(("unknown", unknown, "unknown unlock word"))
        zero = copy.deepcopy(self.base)
        zero["menu"][0]["unlock"] = {"tier": "uzhavar", "count": 0}
        cases.append(("zero", zero, "positive whole number"))
        for label, doc, expected in cases:
            with self.subTest(label=label):
                with self.assertRaises(generate.PolicyError) as caught:
                    generate.compile_enclave(doc, self.base_path, [], self.regions)
                message = str(caught.exception)
                self.assertIn(str(self.base_path), message)
                self.assertIn("menu[0]", message)
                self.assertIn(expected, message)

    def test_t12_sbr_guid_block_is_refused(self):
        bad = copy.deepcopy(self.base)
        bad["other"].append({"guid": 2001229965, "unlock": "entry"})
        with self.assertRaises(generate.PolicyError) as caught:
            generate.compile_enclave(bad, self.base_path, [], self.regions)
        self.assertIn("2001229960-2001229999", str(caught.exception))

    def test_t13_v0_file_is_refused_naming_the_converter(self):
        mixed = self.dir / "mixed"
        mixed.mkdir()
        shutil.copyfile(ARCHIVED_V0 / "land_of_harvests.json",
                        mixed / "land_of_harvests.json")
        with self.assertRaises(generate.PolicyError) as caught:
            generate.load_enclaves(mixed, regions=self.regions, addons_dir=[])
        message = str(caught.exception)
        self.assertEqual(len(message.splitlines()), 1)
        self.assertIn("tools/convert_enclave_v0_to_v1.py", message)
        self.assertIn("land_of_harvests.json", message)

    def test_t2_addon_ownership_reaches_hide_sets_and_host_menu(self):
        with tempfile.TemporaryDirectory() as raw:
            temp = Path(raw) / "configs"
            temp.mkdir()
            shutil.copyfile(REGISTRY, temp / "registry.json")
            shutil.copytree(REGIONS, temp / "regions")
            shutil.copytree(MODS, temp / "mods")
            (temp / "enclaves").mkdir()
            for path in ENCLAVES_V1.glob("*.json"):
                shutil.copyfile(path, temp / "enclaves" / path.name)
            addons = temp / "addons" / "land_of_harvests"
            addons.mkdir(parents=True)
            shutil.copyfile(ADDON_FIXTURE, addons / ADDON_FIXTURE.name)
            registry = generate.load_registry_data(temp / "registry.json")
            policy = generate.build_policy(registry, source=str(temp))
        by = {session.mod_id: session for session in policy.sessions}
        new_guids = {
            "1999000002", "1999000010", "1999000011", "1999000012",
            "1999000013", "1999000020", "1999000021", "1999000030",
        }
        marudia = by["land_of_harvests"]
        iximil = by["iximil"]
        self.assertTrue(new_guids <= set(marudia.owned))
        self.assertTrue(new_guids <= set(policy.hide_set(iximil)))
        self.assertFalse(new_guids & set(policy.hide_set(marudia)))
        self.assertFalse(new_guids & set(policy.regions["Colony01"].menu_items))
        self.assertEqual(len(marudia.content_items), 144)
        self.assertEqual(len(marudia.progression_items), 43)
        self.assertEqual(len(marudia.progression_thresholds), 43)


class OwnTriggerTest(unittest.TestCase):
    OWN_MENU = 1999000200
    OWN_OTHER = 1999000201

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name)
        self.base_path = ENCLAVES / "land_of_harvests.json"
        self.base = json.loads(self.base_path.read_text(encoding="utf-8"))
        self.regions = generate.load_region_files(REGIONS)

    def test_own_trigger_in_menu_and_other_never_entry_or_catchup_and_relocked(self):
        base = copy.deepcopy(self.base)
        base["menu"].append({
            "guid": self.OWN_MENU, "name": "Menu Own Trigger",
            "unlock": "own_trigger", "trigger": 2001202285,
        })
        base["other"].append({
            "guid": self.OWN_OTHER, "name": "Other Own Trigger",
            "unlock": "own_trigger",
        })
        compiled, _origins = generate.compile_enclave(
            base, self.base_path, [], regions=self.regions
        )
        self.assertIn(str(self.OWN_MENU), compiled["items"])
        self.assertIn(str(self.OWN_OTHER), compiled["content_items"])
        self.assertIn(str(self.OWN_MENU), compiled["content_items"])
        self.assertIn(str(self.OWN_MENU), compiled["tier_goods"])
        self.assertIn(str(self.OWN_OTHER), compiled["tier_goods"])
        self.assertNotIn(str(self.OWN_MENU), compiled["always_on_entry"])
        self.assertNotIn(str(self.OWN_OTHER), compiled["always_on_entry"])
        self.assertNotIn(str(self.OWN_MENU), compiled["progression_items"])
        self.assertNotIn(str(self.OWN_OTHER), compiled["progression_items"])
        self.assertNotIn(
            str(self.OWN_MENU),
            {row["item"] for row in compiled["progression_thresholds"]},
        )
        # Now build the real policy in a temp configs tree and emit.
        configs = self.dir / "configs"
        configs.mkdir()
        shutil.copyfile(REGISTRY, configs / "registry.json")
        shutil.copytree(REGIONS, configs / "regions")
        shutil.copytree(MODS, configs / "mods")
        (configs / "enclaves").mkdir()
        for path in ENCLAVES.glob("*.json"):
            shutil.copyfile(path, configs / "enclaves" / path.name)
        (configs / "enclaves" / self.base_path.name).write_text(
            json.dumps(base, indent=2) + "\n", encoding="utf-8"
        )
        data = generate.load_registry_data(configs / "registry.json")
        policy = generate.build_policy(data, source=str(configs))
        by = {s.session_guid: s for s in policy.sessions}
        marudia = by["2001202000"]
        iximil = by["2001204000"]
        self.assertNotIn(str(self.OWN_MENU), marudia.always_on_entry)
        self.assertNotIn(str(self.OWN_OTHER), marudia.always_on_entry)
        self.assertNotIn(str(self.OWN_MENU), marudia.forced_content)
        self.assertNotIn(str(self.OWN_OTHER), marudia.forced_content)
        self.assertIn(str(self.OWN_MENU), marudia.content_items)
        self.assertIn(str(self.OWN_OTHER), marudia.content_items)
        # Another Enclave in the same host hides them (relocked outside).
        self.assertIn(str(self.OWN_MENU), policy.hide_set(iximil))
        self.assertIn(str(self.OWN_OTHER), policy.hide_set(iximil))
        emission = emit.plan_emission(data, policy, vanilla_guids=set())
        lua = emission.outputs["data/script/sbr.lua"]
        forced = lua.split("local FORCED = {", 1)[1].split("\n}", 1)[0]
        always = lua.split("local ALWAYS_ON_ENTRY = {", 1)[1].split("\n}", 1)[0]
        tier_goods = lua.split("local TIER_GOODS = {", 1)[1].split("\n}", 1)[0]
        thresholds = lua.split(
            "local PROGRESSION_THRESHOLDS = {", 1)[1].split("\n}", 1)[0]
        content = lua.split("local CONTENT_ITEMS_APPLY = {", 1)[1].split(
            "\n}", 1)[0]
        for guid in (str(self.OWN_MENU), str(self.OWN_OTHER)):
            self.assertNotIn(guid, forced)
            self.assertNotIn(guid, always)
            self.assertNotIn(guid, thresholds)
            self.assertIn(guid, tier_goods)
            self.assertIn(guid, content)

    def test_trigger_is_allowed_only_with_own_trigger(self):
        bad = copy.deepcopy(self.base)
        bad["menu"][0]["trigger"] = 2001202285
        with self.assertRaises(generate.PolicyError) as caught:
            generate.compile_enclave(bad, self.base_path, [], self.regions)
        message = str(caught.exception)
        self.assertIn("trigger", message)
        self.assertIn("own_trigger", message)

    def test_own_trigger_allowed_in_tabs_without_trigger(self):
        base = copy.deepcopy(self.base)
        base["tabs"].append({
            "guid": 1999000202, "unlock": "own_trigger",
            "trigger": 2001202285,
        })
        compiled, _origins = generate.compile_enclave(
            base, self.base_path, [], regions=self.regions
        )
        self.assertIn("1999000202", compiled["categories"])
        self.assertIn("1999000202", compiled["tier_goods"])


class OwnershipAgreementTest(unittest.TestCase):
    def test_t16_scanner_and_generator_raise_the_same_text(self):
        registry = {
            "schema_version": 1,
            "library": {"mod_id": "test_lib", "version": "0.1.0"},
            "menu_asset": {
                "guid": "25000035",
                "region_keys": ["Moderate", "Colony01", "Arctic", "Africa"],
            },
            "global_keep_unlocked": [],
            "regions": {
                key: {
                    "menu_key": key,
                    "kind": "vanilla",
                    "region_asset": generate.VANILLA_REGION_ASSETS[key],
                    "source_mod": None,
                    "display_name": key,
                    "menu_items": [],
                    "never_unlock": [],
                    "menu_items_complete": True,
                }
                for key in generate.VANILLA_REGION_KEYS
            },
            "sessions": [
                {
                    "mod_id": "first_mod",
                    "mod_name": "First",
                    "session_guid": "2001229001",
                    "session_name": "First Session",
                    "region": "Colony01",
                    "script_prefix": "first",
                    "categories": ["2001202150"],
                    "items": [],
                },
                {
                    "mod_id": "second_mod",
                    "mod_name": "Second",
                    "session_guid": "2001229002",
                    "session_name": "Second Session",
                    "region": "Colony01",
                    "script_prefix": "second",
                    "categories": ["2001202150"],
                    "items": [],
                },
            ],
        }
        with self.assertRaises(generate.PolicyError) as generator_error:
            generate.build_policy(registry)
        with self.assertRaises(scan.ScanError) as scanner_error:
            scan.build_context(registry, {})
        self.assertEqual(
            str(generator_error.exception), str(scanner_error.exception)
        )
        self.assertIn("both own", str(generator_error.exception))


if __name__ == "__main__":
    unittest.main(verbosity=2)
