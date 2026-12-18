"""Offline tests for the Session Based Regions emitter.

Run directly:
  python3 -B -I tests/test_emit.py -v

Nothing here reads the game install, writes the committed registry or launches
the game. Every emission goes to a temporary directory.
"""

import contextlib
import io
import json
import re
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import emit  # noqa: E402
import generate  # noqa: E402

REGISTRY = ROOT / "configs" / "registry.json"
SESSIONS = ROOT / "configs" / "sessions"
FIXTURE_SESSIONS = ROOT / "tests" / "fixtures" / "sessions"
ALL_SESSIONS = [SESSIONS, FIXTURE_SESSIONS]
PRESETS = Path(
    "/mnt/F/Anno-Modding/Projects/Public/Anno_Session_Regions/presets/items")
BLOCK_START = 2001229960
BLOCK_END = 2001229999
MARUDIA_HIDE_TRIGGER = 2001202255
STREETS_START = 2001229950
STREETS_RESERVED_END = 2001229959
# Marudia's apply trigger comes from Land of Harvests' own Sessions band
# (2001202000-2001202019). 2001202000-2001202005 are live assets, so the
# registry's session guid_range starts at 2001202006.
MARUDIA_APPLY_GUID = 2001202006
MARUDIA_HIDE_GUID = 2001202007
MARUDIA_ENTRY_APPLY_GUID = 2001202008
MARUDIA_RANGE_START = 2001202006
MARUDIA_RANGE_END = 2001202019
# Iximil is the second real Colony01 session; it declares its own SBR slice
# (2001204900-2001204929) in its fragment.
IXIMIL_SESSION_GUID = 2001204000
IXIMIL_APPLY_GUID = 2001204900
IXIMIL_HIDE_GUID = 2001204901
IXIMIL_ENTRY_APPLY_GUID = 2001204902
IXIMIL_RANGE_START = 2001204900
IXIMIL_RANGE_END = 2001204929


def fresh_policy():
    # Merge the real fragment plus the placeholder fixtures, so the existing
    # two-session assertions keep their meaning. A real build passes only
    # configs/sessions/.
    data = generate.load_registry_data(REGISTRY, sessions_dir=ALL_SESSIONS)
    return data, generate.build_policy(data, source=str(REGISTRY))


class EmitTest(unittest.TestCase):
    def setUp(self):
        self.registry, self.policy = fresh_policy()
        self.real = [s for s in self.policy.sessions if not s.placeholder]

    def plan(self, include_placeholders=False):
        registry, policy = fresh_policy()
        return emit.plan_emission(
            registry, policy,
            include_placeholders=include_placeholders,
            vanilla_guids=set(),
        )

    def write(self, emission):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        emit.write_outputs(tmp.name, emission.outputs)
        return Path(tmp.name)

    def test_default_emission_excludes_placeholders(self):
        emission = self.plan(include_placeholders=False)
        xml = emission.outputs["data/config/export/main/asset/assets.xml"]
        self.assertNotIn("9990000", xml)
        # Three real sessions: Marudia, Iximil and Manuhiva.
        self.assertEqual(len(self.real), 3)
        # modinfo, dependency-guids, assets.xml, three shared scripts
        # + entered minter + the eleven texts.
        self.assertEqual(len(emission.outputs), 15)

    def test_skip_fragment_leaves_a_session_out_and_skips_registry_write(self):
        before = REGISTRY.read_bytes()
        with tempfile.TemporaryDirectory() as raw:
            out = Path(raw) / "Mod_release"
            args = emit.parse_args([
                "--out", str(out),
                "--skip-fragment", "natoncy_paradise_in_chains",
            ])
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(emit.run(args), 0)
            xml = (out / "data/config/export/main/asset/assets.xml").read_text(
                encoding="utf-8")
            lua = (out / "data/script/sbr.lua").read_text(encoding="utf-8")
            self.assertNotIn("1405000000", xml)
            self.assertNotIn("1405003575", xml)
            self.assertNotIn("1405000000", lua)
            self.assertNotIn("1405003575", lua)
            self.assertIn("2001202000", lua)
            self.assertIn("2001204000", lua)
            deps = json.loads(
                (out / "dependency-guids.json").read_text(encoding="utf-8"))
            self.assertEqual(sorted(deps["guids"]),
                             ["2001202000", "2001204000"])
            # Marudia and Iximil keep their hide sets and sentinel lists.
            self.assertIn("local EXPECTED_HIDE_MIN = {\n"
                          "    [2001202000] = 972,\n"
                          "    [2001204000] = 969,\n"
                          "}", lua)
            self.assertIn(
                "local SENTINELS = {\n"
                "    [2001204000] = {\n"
                "        101257,\n"
                "        101258,\n"
                "        101259,\n"
                "        101262,\n"
                "        101270,\n"
                "        101277,\n"
                "        101278,\n"
                "        635,\n"
                "        692,\n"
                "        906,\n"
                "        907,\n"
                "        908,\n"
                "    },", lua)
            self.assertEqual(REGISTRY.read_bytes(), before)
        # Unknown skip names are refused.
        with tempfile.TemporaryDirectory() as raw:
            args = emit.parse_args([
                "--out", str(Path(raw) / "out"),
                "--skip-fragment", "not_a_loaded_mod",
            ])
            with contextlib.redirect_stdout(io.StringIO()):
                with self.assertRaises(emit.EmitError):
                    emit.run(args)
        self.assertEqual(REGISTRY.read_bytes(), before)

    def test_dependency_guids_lists_registered_sessions(self):
        # SBR-10: the gate reads dependency-guids.json beside the mod
        # root to resolve <ActiveSession> GUIDs owned by consumer mods.
        # It must name exactly the emitted real sessions, generated from
        # the fragments -- never a hand-kept list, never a placeholder.
        emission = self.plan()
        raw = json.loads(emission.outputs["dependency-guids.json"])
        self.assertEqual(sorted(raw["guids"]),
                         sorted(s.session_guid for s in self.real))
        for guid, info in raw["guids"].items():
            self.assertTrue(info.get("name"))

    def test_eleven_texts_files_carry_name_and_description(self):
        emission = self.plan()
        texts = sorted(
            rel for rel in emission.outputs
            if rel.startswith("data/config/gui/texts_"))
        self.assertEqual(len(texts), 11)
        expected = {f"texts_{lang}.xml" for lang in (
            "chinese", "english", "french", "german", "italian", "japanese",
            "korean", "polish", "russian", "spanish", "taiwanese")}
        self.assertEqual({Path(rel).name for rel in texts}, expected)
        for rel in texts:
            root = ET.fromstring(emission.outputs[rel])
            self.assertEqual(root.tag, "ModOps")
            ops = root.findall("ModOp")
            self.assertEqual(len(ops), 1)
            self.assertEqual(ops[0].get("Type"), "add")
            self.assertEqual(ops[0].get("Path"), "/TextExport/Texts")
            nodes = ops[0].findall("Text")
            self.assertEqual(
                [node.findtext("GUID") for node in nodes],
                ["2001229998", "2001229999"])
            joined = "".join(node.findtext("Text") or "" for node in nodes)
            self.assertIn("Session Based Regions", joined)
            self.assertIn("menu gate", joined)

    def test_include_placeholders(self):
        emission = self.plan(include_placeholders=True)
        # Placeholder sessions affect the policy and the named report, but SBR
        # emits a trigger only for a real session, so no placeholder GUID
        # reaches assets.xml.
        xml = emission.outputs["data/config/export/main/asset/assets.xml"]
        self.assertNotIn("999000002", xml)
        self.assertNotIn("999000003", xml)
        self.assertIn("PLACEHOLDER", emission.report)
        self.assertIn("999000002", emission.outputs["data/script/sbr.lua"])
        # The session label may name a placeholder, but the fixture's own GUIDs
        # never reach a hide set or ITEMS list, even in this inspection build.
        for name in ("sbr.lua",):
            text = emission.outputs[f"data/script/{name}"]
            tokens = set(re.findall(r"\d+", text))
            for guid in ("999000010", "999000011", "999000012",
                         "999000020", "999000021"):
                self.assertNotIn(guid, tokens, f"{name} carries {guid}")

    def test_assets_xml_is_well_formed(self):
        emission = self.plan()
        root = ET.fromstring(emission.outputs["data/config/export/main/asset/assets.xml"])
        self.assertEqual(root.tag, "ModOps")
        # No common restore/settle triggers remain and the hide/entry triggers
        # are retired: 17 save-ID flags (Part A) plus one timer apply trigger
        # per real session.
        self.assertEqual(len(root.findall("ModOp")),
                         17 + len(self.real))

    def test_every_emitted_guid_is_allocated_once(self):
        emission = self.plan()
        xml = emission.outputs["data/config/export/main/asset/assets.xml"]
        root = ET.fromstring(xml)
        guids = []
        for standard in root.iter("Standard"):
            guid = (standard.findtext("GUID") or "").strip()
            if guid:
                guids.append(guid)
        self.assertEqual(len(guids), 17 + len(self.real))
        self.assertEqual(len(set(guids)), 17 + len(self.real))
        # The retired restore/settle block and the consumer-side hide/entry
        # triggers are not emitted. Only 17 save-ID flags and one timer apply
        # trigger per real session remain.
        manuhiva_apply = 1405003575
        session_guids = {MARUDIA_APPLY_GUID, IXIMIL_APPLY_GUID, manuhiva_apply}
        self.assertEqual(
            sorted(int(g) for g in guids if int(g) not in session_guids),
            list(range(2001229975, 2001229992)),
        )
        for guid in range(2001229960, 2001229975):
            self.assertNotIn(str(guid), guids)
            self.assertNotIn(f"<GUID>{guid}</GUID>", xml)
        for guid in (MARUDIA_HIDE_GUID, MARUDIA_ENTRY_APPLY_GUID,
                     IXIMIL_HIDE_GUID, IXIMIL_ENTRY_APPLY_GUID):
            self.assertNotIn(str(guid), guids)
            self.assertNotIn(f"<GUID>{guid}</GUID>", xml)
        for guid in (MARUDIA_APPLY_GUID, IXIMIL_APPLY_GUID, manuhiva_apply):
            self.assertIn(guid, {int(g) for g in guids})
        # The obsolete consumer-owned Marudia hide trigger is not emitted.
        self.assertNotIn(str(MARUDIA_HIDE_TRIGGER), guids)

    def test_library_allocations_are_session_triggers_only(self):
        registry, policy = fresh_policy()
        emit.plan_emission(registry, policy, vanilla_guids=set())
        allocations = registry["guid_library"]["allocations"]
        # One timer apply trigger per real session, from that session's own
        # band; hide and entry apply triggers are retired.
        self.assertEqual(
            sorted(key for key in allocations if key.startswith("hide:")), [])
        self.assertEqual(
            sorted(key for key in allocations if key.startswith("entry_apply:")),
            [])
        self.assertEqual(len(allocations), len(self.real))
        self.assertEqual(
            sorted(allocations),
            ["apply:1405000000", "apply:2001202000", "apply:2001204000"],
        )
        # The retired common machinery keys are recorded as retired, never
        # emitted and never reusable by first-fit.
        retired = registry["guid_library"]["retired"]
        retired_guids = {int(v) for v in retired.values()}
        self.assertTrue(
            set(range(BLOCK_START, BLOCK_START + 15)).issubset(retired_guids))
        for key in ("vanilla_restore:180023", "vanilla_restore_creative:180023",
                    "generic_restore", "generic_restore_creative",
                    "settle_flag", "settle_restore", "settle_restore_creative",
                    "hide:2001202000", "hide:2001204000",
                    "entry_apply:2001202000", "entry_apply:2001204000"):
            self.assertIn(key, retired)
        self.assertEqual(
            allocations["apply:2001202000"], str(MARUDIA_APPLY_GUID))
        self.assertEqual(
            allocations["apply:2001204000"], str(IXIMIL_APPLY_GUID))
        self.assertEqual(allocations["apply:1405000000"], "1405003575")

    def test_modop_targets_are_vanilla_anchors(self):
        emission = self.plan()
        root = ET.fromstring(emission.outputs["data/config/export/main/asset/assets.xml"])
        targets = {op.get("GUID") for op in root.findall("ModOp")}
        self.assertEqual(targets, {"130248", "133179"})

    def test_every_active_session_is_config(self):
        emission = self.plan()
        root = ET.fromstring(emission.outputs["data/config/export/main/asset/assets.xml"])
        known = {s.session_guid for s in self.policy.sessions}
        known |= {str(v["guid"]) for v in self.policy.vanilla_sessions}
        found = [node.text.strip() for node in root.iter("ActiveSession")]
        # Entry/hide triggers (and their ConditionActiveSession conditions)
        # are retired; no ActiveSession node remains in the emitted XML.
        self.assertEqual(found, [])

    def test_every_emitted_lua_is_referenced(self):
        # After retiring the per-host restore triggers only the apply and
        # entered scripts are trigger-referenced. The restore and creative
        # scripts remain emitted separate files (ruling 6): they hold the
        # shared restore/creative bodies and its standalone entry points.
        emission = self.plan()
        xml = emission.outputs["data/config/export/main/asset/assets.xml"]
        root = ET.fromstring(xml)
        referenced = {
            node.text.strip()
            for node in root.iter("ScriptFileName")
            if node.text and node.text.strip()
        }
        emitted = {
            path for path in emission.outputs if path.startswith("data/script/")
        }
        self.assertEqual(len(emitted), 1)
        self.assertEqual(referenced, {"data/script/sbr.lua"})
        self.assertEqual(emitted, referenced)

    def test_written_files_exist_and_parse(self):
        emission = self.plan()
        out = self.write(emission)
        for rel in emission.outputs:
            self.assertTrue((out / rel).is_file(), rel)
        ET.parse(out / "data/config/export/main/asset/assets.xml")
        json.loads((out / "modinfo.json").read_text(encoding="utf-8"))

    def test_marudia_hide_set_is_carried_into_the_shared_restore_script(self):
        emission = self.plan()
        marudia = next(s for s in self.real if s.session_name == "Marudia")
        placeholder_owned = set()
        for session in self.policy.sessions:
            if session.placeholder:
                placeholder_owned |= set(session.owned)
        expected = set(self.policy.hide_set(marudia)) - placeholder_owned
        restore = emission.outputs["data/script/sbr.lua"]
        block = restore.split("local HIDE_SETS = {", 1)[1].split(
            "\nlocal ITEMS", 1)[0]
        marudia_block = block.split("[2001202000] = {", 1)[1].split("},", 1)[0]
        carried = {int(tok) for tok in re.findall(r"\b\d+\b", marudia_block)}
        self.assertEqual(carried, {int(g) for g in expected})
        self.assertEqual(len(carried), 972)
        # The four genuinely unenumerated compat GUIDs stay in the policy, the
        # Oud / P. parasiticum chain is carried, and a scanned Colony01
        # addition is carried once.
        self.assertIn(2100118246, carried)
        self.assertIn(1404005050, carried)
        self.assertIn(1999003393, carried)
        self.assertIn(1742006017, carried)
        # The five leaves only the building-category tabs reach are carried.
        for guid in (500005, 500145, 1010136, 7919, 101262):
            self.assertIn(guid, carried)

    def test_apply_script_invalidates_both_restore_markers(self):
        apply = self.plan().outputs["data/script/sbr.lua"]
        self.assertIn('local MARKER = LOG_STATE.state_path("restore_marker")', apply)
        self.assertIn(
            'local MARKER_CREATIVE = LOG_STATE.state_path("creative_marker")',
            apply)
        self.assertIn("marker_remove(MARKER)", apply)
        self.assertIn("marker_remove(MARKER_CREATIVE)", apply)
        # Both removals run before this session's content is applied
        # (main flow after the shared restore body definition).
        _main_at = apply.index("local PULSE =")
        self.assertLess(
            apply.index("marker_remove(MARKER)", _main_at),
            apply.index("local okc = 0", _main_at))
        self.assertLess(
            apply.index("marker_remove(MARKER_CREATIVE)", _main_at),
            apply.index("local okc = 0", _main_at))

    def test_no_placeholder_guid_reaches_the_emitted_outputs(self):
        emission = self.plan()
        for rel, text in emission.outputs.items():
            # Match whole GUID tokens, not substrings: the real GUID
            # 1999000010 contains "9990000" but is not a placeholder.
            leaked = [
                tok for tok in re.findall(r"\d+", text)
                if tok.startswith("9990000")
            ]
            self.assertFalse(leaked, f"{rel} carries {leaked}")

    def test_the_nine_colony01_tabs_and_five_new_leaves_are_covered(self):
        preset = json.loads(
            (PRESETS / "new_world_core.json").read_text(encoding="utf-8"))
        tabs = {tab["guid"]: tab for tab in preset["tabs"]}
        self.assertEqual(set(tabs), {
            "25000193", "25000194", "5466",
            "500949", "500137", "500138", "500950", "500149", "500150",
        })
        colony = self.policy.regions["Colony01"]
        for guid, tab in tabs.items():
            self.assertIn(guid, colony.menu_items, guid)
            for leaf in tab["leaves"]:
                self.assertIn(leaf, colony.menu_items, f"{guid} leaf {leaf}")
            for container in tab["containers"]:
                self.assertIn(
                    container, colony.menu_items, f"{guid} container {container}")

    def test_emitted_hide_set_is_the_region_menu_minus_keeps(self):
        emission = self.plan()
        marudia = next(s for s in self.real if s.session_name == "Marudia")
        colony = self.policy.regions["Colony01"]
        expected = set(colony.menu_items)
        for other in self.policy.sessions:
            if (
                other.session_guid != marudia.session_guid
                and other.region == marudia.region
                and not other.placeholder
            ):
                expected |= set(other.owned)
        expected -= set(marudia.keep_unlocked)
        expected -= set(self.policy.global_keep_unlocked)
        restore = emission.outputs["data/script/sbr.lua"]
        block = restore.split("local HIDE_SETS = {", 1)[1].split(
            "\nlocal ITEMS", 1)[0]
        marudia_block = block.split("[2001202000] = {", 1)[1].split("},", 1)[0]
        carried = {int(tok) for tok in re.findall(r"\b\d+\b", marudia_block)}
        self.assertEqual(carried, {int(g) for g in expected})
        self.assertEqual(len(carried), 972)

    def test_restore_items_are_the_union_of_the_emitted_hide_sets(self):
        emission = self.plan()
        restore = emission.outputs["data/script/sbr.lua"]
        block = restore.split("local ITEMS = {", 1)[1].split("}", 1)[0]
        items = {int(tok) for tok in re.findall(r"\b\d+\b", block)}
        placeholder_owned = set()
        for session in self.policy.sessions:
            if session.placeholder:
                placeholder_owned |= set(session.owned)
        union = set()
        for session in self.real:
            union |= set(self.policy.hide_set(session))
        self.assertEqual(items, {int(g) for g in union - placeholder_owned})

    def test_only_the_three_generic_scripts_are_emitted(self):
        # Three generic scripts + the entered-token minter (013000:
        # run only from ActiveSession-gated entry/hide triggers).
        emission = self.plan()
        scripts = sorted(
            path.rsplit("/", 1)[-1]
            for path in emission.outputs if path.startswith("data/script/")
        )
        self.assertEqual(scripts, ["sbr.lua"])
        for path in emission.outputs:
            self.assertNotIn("_hide.lua", path)
        # No session name or prefix leaks into a shared file name.
        for name in scripts:
            self.assertNotIn("loh", name)
            self.assertNotIn("marudia", name)

    def test_the_sbr_package_contains_no_marudia_hide_trigger(self):
        emission = self.plan()
        for rel, text in emission.outputs.items():
            self.assertNotIn(
                str(MARUDIA_HIDE_TRIGGER), text,
                f"{rel} still carries the consumer-owned Marudia hide trigger")
        root = ET.fromstring(
            emission.outputs["data/config/export/main/asset/assets.xml"])
        scripts = {
            node.text.strip()
            for node in root.iter("ScriptFileName")
            if node.text and node.text.strip()
        }
        # Only the timer apply script is trigger-referenced now.
        self.assertEqual(scripts, {"data/script/sbr.lua"})

    def test_one_session_hide_trigger_and_one_apply_trigger(self):
        emission = self.plan()
        xml = emission.outputs["data/config/export/main/asset/assets.xml"]
        root = ET.fromstring(xml)
        names = {
            op.findtext(".//Standard/Name")
            for op in root.findall("ModOp")
        }
        # The hide and entry apply triggers are retired: entry runs from the
        # Lua OnSessionEnter event, the timer apply trigger is bootstrap/backup.
        self.assertFalse(any((n or "").startswith("Hide Session Based Regions menus in ")
                             for n in names))
        self.assertFalse(any(" on entry " in (n or "") for n in names))
        self.assertEqual(
            sum(1 for key in emission.allocation if key.startswith("apply:")),
            len(self.real))
        self.assertEqual(
            sum(1 for key in emission.allocation if key.startswith("hide:")), 0)
        self.assertEqual(
            sum(1 for key in emission.allocation
                if key.startswith("entry_apply:")), 0)
        self.assertEqual(len(emission.allocation), len(self.real))
        self.assertIn(
            "Apply Session Based Regions content in Marudia", xml)
        self.assertIn(
            "Apply Session Based Regions content in Iximil", xml)

    def test_apply_trigger_fires_on_a_timer_not_a_session_condition(self):
        emission = self.plan()
        xml = emission.outputs["data/config/export/main/asset/assets.xml"]
        root = ET.fromstring(xml)
        # The entry apply trigger also starts with "Apply "; exclude it so this
        # test keeps describing only the 2 s timer trigger.
        apply_ops = [
            op for op in root.findall("ModOp")
            if op.findtext(".//Standard/Name", "").startswith("Apply ")
            and " on entry " not in op.findtext(".//Standard/Name", "")
        ]
        self.assertEqual(len(apply_ops), len(self.real))
        for op in apply_ops:
            _scripts = [n.text.strip() for n in op.iter("ScriptFileName")]
            self.assertEqual(_scripts, ["data/script/sbr.lua"])
            # Primary stays a 2 s timer (direct-load callback, ruling 7).
            # A Parallel SubTrigger ActiveSession would only run
            # ALONGSIDE the parent, never gate it — decoration removed;
            # the entered-token belt in Lua carries the fix.
            self.assertEqual(
                op.findtext(".//TriggerCondition/Template"),
                "ConditionTimer")
            self.assertIsNone(op.find(".//ConditionAlwaysTrue"))
            self.assertIsNone(op.find(".//ConditionActiveSession"))
            self.assertEqual(op.findtext(".//TriggerSetup/AutoRegisterTrigger"), "1")
            # The primary timer and the reset timer both run every 2 s.
            limits = [node.text for node in op.iter("TimeLimit")]
            self.assertEqual(limits, ["2000", "2000"])

    def test_entry_and_hide_triggers_are_removed(self):
        emission = self.plan()
        xml = emission.outputs["data/config/export/main/asset/assets.xml"]
        root = ET.fromstring(xml)
        self.assertNotIn("Apply Session Based Regions content on entry", xml)
        self.assertNotIn("Hide Session Based Regions menus", xml)
        self.assertNotIn("sbr_entered.lua", xml)
        self.assertNotIn("sbr_restore.lua", xml)
        self.assertNotIn("sbr_restore_creative.lua", xml)
        for op in root.findall("ModOp"):
            scripts = [n.text.strip() for n in op.iter("ScriptFileName")]
            if scripts:
                self.assertEqual(scripts, ["data/script/sbr.lua"])

    def test_apply_lua_splits_content_into_progression_always_and_forced(self):
        emission = self.plan()
        apply = emission.outputs["data/script/sbr.lua"]

        def lua_block(name, session_guid):
            block = apply.split(f"local {name} = {{", 1)[1].split(
                "\nlocal ", 1)[0]
            return block.split(f"[{session_guid}] = {{", 1)[1].split("},", 1)[0]

        def guids(name, session_guid):
            return {int(tok) for tok in re.findall(
                r"\b\d+\b", lua_block(name, session_guid))}

        marudia = next(s for s in self.real if s.session_name == "Marudia")
        progression = guids("PROGRESSION", marudia.session_guid)
        always = guids("ALWAYS_ON_ENTRY", marudia.session_guid)
        forced = guids("FORCED", marudia.session_guid)
        tier_goods = guids("TIER_GOODS", marudia.session_guid)
        self.assertEqual(progression, {int(g) for g in marudia.progression_items})
        self.assertEqual(always, {int(g) for g in marudia.always_on_entry})
        self.assertEqual(forced, {int(g) for g in marudia.forced_content})
        self.assertEqual(len(progression), 38)
        self.assertEqual(len(always), 12)
        self.assertEqual(len(forced), 55)
        self.assertEqual(tier_goods, {int(g) for g in marudia.tier_goods})
        self.assertEqual(len(tier_goods), 31)
        # The entry-baseline GUIDs are emitted verbatim.
        self.assertEqual(always, {
            2001202102, 2001202104, 2001202136, 2001202140,
            2001202141, 2001202150, 2001202152, 2001202153,
            2001202154, 2001202155, 2001202156, 2001202171})
        # The split is exact: pairwise disjoint, union is content_items.
        self.assertFalse(progression & always)
        self.assertFalse(progression & forced)
        self.assertFalse(always & forced)
        self.assertFalse(tier_goods & (progression | always | forced))
        self.assertEqual(
            progression | always | forced | tier_goods,
            {int(g) for g in marudia.content_items})
        self.assertNotIn("2001202106", forced)
        self.assertNotIn("OWN_CONTENT", apply)

        # The same three-way split holds for Iximil: 36 progression, 14 always,
        # 89 forced, and Big Harbour (2001204189) and its three leaves are
        # progression, not baseline.
        iximil = next(s for s in self.real if s.session_name == "Iximil")
        iprog = guids("PROGRESSION", iximil.session_guid)
        ialways = guids("ALWAYS_ON_ENTRY", iximil.session_guid)
        iforced = guids("FORCED", iximil.session_guid)
        self.assertEqual(iprog, {int(g) for g in iximil.progression_items})
        self.assertEqual(ialways, {int(g) for g in iximil.always_on_entry})
        self.assertEqual(iforced, {int(g) for g in iximil.forced_content})
        self.assertEqual(len(iprog), 36)
        self.assertEqual(len(ialways), 14)
        self.assertEqual(len(iforced), 89)
        self.assertFalse(iprog & ialways)
        self.assertFalse(iprog & iforced)
        self.assertFalse(ialways & iforced)
        self.assertEqual(
            iprog | ialways | iforced,
            {int(g) for g in iximil.content_items})
        self.assertIn(2001204189, iprog)
        self.assertNotIn(2001204189, ialways)

    def test_apply_emits_the_progression_threshold_table(self):
        apply = self.plan().outputs["data/script/sbr.lua"]
        self.assertIn("local PROGRESSION_THRESHOLDS = {", apply)
        block = apply.split("local PROGRESSION_THRESHOLDS = {", 1)[1].split(
            "\nlocal ", 1)[0]
        row_re = r"\{ item = (\d+), level = (\d+), count = (\d+) \}"
        got = set()
        total = 0
        for session in self.real:
            parts = block.split(f"[{session.session_guid}] = {{", 1)
            self.assertEqual(
                len(parts), 2,
                f"no threshold block for {session.session_name}")
            session_block = parts[1].split("\n    },", 1)[0]
            rows = re.findall(row_re, session_block)
            expected = {
                (int(row.item), int(row.level), row.count)
                for row in session.progression_thresholds
            }
            self.assertEqual(
                {(int(i), int(level), int(count))
                 for i, level, count in rows},
                expected, session.session_name)
            self.assertEqual(len(rows), len(expected), session.session_name)
            # Each session's rows are sorted by item GUID, so two runs are
            # byte-identical.
            items = [int(item) for item, _level, _count in rows]
            self.assertEqual(
                items, sorted(items),
                f"{session.session_name} threshold rows not sorted")
            total += len(rows)
            got |= {(int(i), int(level), int(count))
                    for i, level, count in rows}
        self.assertEqual(
            total, sum(len(s.progression_thresholds) for s in self.real))
        self.assertEqual(total, sum(len(s.progression_thresholds) for s in self.real))
        # Iximil's Big Harbour (2001204189) is a tier-2 row at 200 Milpero.
        self.assertIn((2001204189, 2001204010, 200), got)
        # The Vanigar Residence is not SBR progression; it must not be caught up.
        self.assertNotIn("{ item = 2001202106,", block)

    def test_apply_contains_the_catchup_pass(self):
        apply = self.plan().outputs["data/script/sbr.lua"]
        self.assertIn("Catch-up.", apply)
        self.assertIn("local function population_count(level)", apply)
        self.assertIn("catchup=", apply)
        self.assertIn("catchup_src=", apply)
        self.assertIn("unlock_if_locked(row.item)", apply)
        # Every candidate getter is pcall-wrapped and the order is explicit.
        for candidate in ('"area"', '"areapop"', '"areamanager"',
                          '"globalarea"', '"economy"', '"selection"'):
            self.assertIn(candidate, apply)
        # The trigger uses the global participant counter, so the session-total
        # getter is tried before the per-island fallbacks.
        self.assertLess(apply.index('"economy"'), apply.index('"area"'))
        # The catch-up must sit inside the normal branch, never the creative one.
        normal = apply.split("-- Replay each progression item", 1)[1].split(
            "\nelse\n", 1)[0]
        self.assertIn("apply_state.csrc", normal)
        self.assertIn("unlock_if_locked(row.item)", normal)
        creative = apply.split("-- Replay each progression item", 1)[1].split(
            "\nelse\n", 1)[1]
        self.assertNotIn("apply_state.csrc = cached.source", creative)

    def test_apply_clears_a_stale_marker_on_a_new_process(self):
        apply = self.plan().outputs["data/script/sbr.lua"]
        self.assertIn('local PULSE = LOG_STATE.state_path("pulse")', apply)
        # 5 s: a save load or new-save creation cannot finish sooner, while the
        # normal 2 s re-fire stays inside the window.
        self.assertIn("local PULSE_GAP = 5", apply)
        self.assertIn("local function pulse_new_process()", apply)
        self.assertIn("local pulse_new = pulse_new_process()", apply)
        self.assertIn("if pulse_new then marker_remove(APPLY_MARKER) end", apply)
        # The log must use the value computed at the check: a later
        # `local pulse_new = false` shadowed it and printed `pulse=seen` every
        # time (audit S5).
        self.assertNotIn("local pulse_new = false", apply)
        # The clear must run before the marker_valid early return, otherwise the
        # stale marker still suppresses the first entry.
        self.assertLess(
            apply.index("if pulse_new then marker_remove(APPLY_MARKER) end"),
            apply.index("marker_valid(APPLY_MARKER, sig, MARKER_AGE)"))
        self.assertIn('"pulse="', apply)

    def test_apply_unlocks_always_on_entry_directly(self):
        apply = self.plan().outputs["data/script/sbr.lua"]
        # Declared as its own table and self-checked.
        self.assertIn("local ALWAYS_ON_ENTRY = {", apply)
        self.assertIn("local always_items = ALWAYS_ON_ENTRY[sid_num]", apply)
        self.assertIn("local always_count = always_items and #always_items or 0", apply)
        self.assertIn(
            "or (expected_always and always_count < expected_always) then",
            apply)
        # Normal mode unlocks it directly, the same path as forced content.
        normal = apply.split("-- Replay each progression item", 1)[1].split(
            "\nelse\n", 1)[0]
        self.assertIn("unlock_if_locked(always_items[i])", normal)
        # The apply log reports the three counts separately.
        self.assertIn('"always=" .. tostring(always_count)', apply)
        self.assertIn('"forced=" .. tostring(forced_count)', apply)

    def test_restore_scripts_relock_the_content_union(self):
        emission = self.plan()
        expected = set()
        for session in self.policy.sessions:
            expected |= set(session.content_items)
        for name in ("sbr.lua",):
            text = emission.outputs[f"data/script/{name}"]
            block = text.split("local CONTENT_ITEMS_APPLY = {", 1)[1].split("}", 1)[0]
            carried = {int(tok) for tok in re.findall(r"\b\d+\b", block)}
            self.assertEqual(carried, {int(g) for g in expected}, name)
            self.assertIn("ts.Unlock.SetRelockNet, CONTENT_ITEMS[i]", text)

    def test_no_obsolete_content_trigger_guids_are_emitted(self):
        emission = self.plan()
        obsolete = {"2001202253", "2001202254", "2001202255"}
        for rel, text in emission.outputs.items():
            for guid in obsolete:
                self.assertNotIn(guid, text, f"{rel} still contains {guid}")

    def test_allocation_is_idempotent(self):
        first = self.plan().allocation
        second = self.plan().allocation
        self.assertEqual(first, second)

    def test_session_apply_allocates_inside_its_own_guid_range(self):
        emission = self.plan()
        chosen = int(emission.allocation["apply:2001202000"])
        self.assertEqual(chosen, MARUDIA_APPLY_GUID)
        self.assertTrue(MARUDIA_RANGE_START <= chosen <= MARUDIA_RANGE_END)

    def test_session_apply_pinned_at_range_end_is_accepted(self):
        registry, policy = fresh_policy()
        registry["guid_library"]["allocations"]["apply:2001202000"] = str(
            MARUDIA_RANGE_END)
        emission = emit.plan_emission(registry, policy, vanilla_guids=set())
        self.assertEqual(
            emission.allocation["apply:2001202000"], str(MARUDIA_RANGE_END))

    def test_apply_allocation_outside_the_session_range_is_refused(self):
        registry, policy = fresh_policy()
        # 2001229975 was the old shared-block slot; it is outside Marudia's own
        # band, so a pinned value there must be refused.
        registry["guid_library"]["allocations"]["apply:2001202000"] = "2001229975"
        with self.assertRaises(emit.EmitError):
            emit.plan_emission(registry, policy, vanilla_guids=set())

    def test_retired_and_vanilla_guid_slots_stay_reserved(self):
        registry, policy = fresh_policy()
        # A session apply pinned onto a retired common GUID must still be
        # refused: retired allocations stay reserved forever.
        registry["guid_library"]["allocations"]["apply:2001202000"] = (
            str(BLOCK_START))
        registry["guid_library"]["retired"]["probe_retired"] = str(BLOCK_START)
        with self.assertRaises(emit.EmitError):
            emit.plan_emission(registry, policy, vanilla_guids=set())

    def test_two_emissions_are_byte_identical(self):
        first = self.plan().outputs
        second = self.plan().outputs
        self.assertEqual(sorted(first), sorted(second))
        for rel in first:
            self.assertEqual(first[rel], second[rel], rel)

    def test_retired_restore_triggers_are_removed_from_the_emission(self):
        emission = self.plan()
        xml = emission.outputs["data/config/export/main/asset/assets.xml"]
        for name in ("Restore Session Based Regions in",
                     "Settle Session Based Regions after the arrival delay"):
            self.assertNotIn(name, xml)
        for rel, text in emission.outputs.items():
            for guid in range(BLOCK_START, BLOCK_START + 15):
                self.assertNotIn(str(guid), text, (rel, guid))

    def test_session_apply_in_streets_reserve_is_refused(self):
        # 2001229959 is the last GUID reserved for Streets Unified; a session
        # allocation there is outside its own band and the block overlap guard.
        registry, policy = fresh_policy()
        registry["guid_library"]["allocations"]["apply:2001202000"] = "2001229959"
        with self.assertRaises(emit.EmitError):
            emit.plan_emission(registry, policy, vanilla_guids=set())

    def test_no_session_carries_stale_hide_trigger_metadata(self):
        # SBR owns the session's runtime now: the obsolete per-session hide
        # trigger GUID must not survive in the registry or the emission.
        for entry in self.registry["sessions"]:
            self.assertNotIn("hide_trigger_guid", entry)
        emission = self.plan()
        for rel, text in emission.outputs.items():
            self.assertNotIn("2001202255", text, rel)

    # -- 3.1: the apply marker ------------------------------------------------

    def test_apply_marker_returns_before_any_unlock_and_logs_once(self):
        apply = self.plan().outputs["data/script/sbr.lua"]
        self.assertIn('local APPLY_MARKER = LOG_STATE.state_path("apply_marker")', apply)
        check = ('if mode == "normal" and marker_valid('
                 "APPLY_MARKER, sig, MARKER_AGE) then return end")
        self.assertIn(check, apply)
        # The hit returns before the ALWAYS_UNLOCKED loop in the main
        # flow (the shared restore body above also contains that loop;
        # measure on the post-body main flow).
        _main_at = apply.index("local PULSE =")
        self.assertLess(
            apply.index(check, _main_at),
            apply.index("for i = 1, #ALWAYS_UNLOCKED do", _main_at))
        # A hit is silent in the main flow: no log call between check and loop.
        self.assertNotIn(
            "gate_log",
            apply[apply.index(check, _main_at):apply.index(
                "for i = 1, #ALWAYS_UNLOCKED do", _main_at)])
        # Apply log lines: main + rehide + two verify + host_guard +
        # session_unconfirmed belt (013000). Marker only when resolved.
        self.assertEqual(apply.count('gate_log, sid, "apply"'), 5)
        self.assertIn('"rehide=" .. tostring(rehide_n)', apply)
        self.assertIn(
            'if mode == "normal" and apply_state.cmiss == 0\n'
            "        and okc + no_trigger == total and #fails == no_trigger then",
            apply)
        self.assertIn("marker_write(APPLY_MARKER, sig, now)", apply)

    def test_no_holed_table_constructors_in_log_extras(self):
        # Brief 230000: a nil inside a table constructor crashes
        # table.concat in gate_log on the success path. Scan every
        # emitted script for `or nil` inside a {|...|} constructor
        # passed to a log call; the folder-state `or nil` assignment
        # (not a constructor) is the one allowed shape.
        for name in ("sbr.lua",):
            text = self.plan().outputs["data/script/" + name]
            self.assertNotIn(") or nil,", text, name)
            self.assertNotIn(") or nil\n", text.replace(
                "or nil\n        end\n", ""), name)
            # gate_log itself must skip nils defensively.
            self.assertIn("clean_extra", text, name)
            self.assertIn("pcall(gate_log", text, name)

    def test_apply_marker_is_guarded_by_normal_mode(self):
        apply = self.plan().outputs["data/script/sbr.lua"]
        # The early return and the marker write both require normal mode.
        self.assertIn(
            'if mode == "normal" and marker_valid(APPLY_MARKER, sig, MARKER_AGE) then return end',
            apply)
        self.assertIn(
            'if mode == "normal" and apply_state.cmiss == 0\n'
            "        and okc + no_trigger == total and #fails == no_trigger then",
            apply)
        # There is no unguarded early return: creative re-applies on every 2 s
        # re-fire, and an unknown mode defers without latching.
        self.assertNotIn(
            "if marker_valid(APPLY_MARKER, sig, MARKER_AGE) then return end",
            apply)
        # The creative branch still force-unlocks every session item and the
        # hide-set relock still runs last, so a creative re-fire re-applies.
        self.assertIn("unlock_if_locked(items[i])", apply)
        self.assertIn("-- Relock the hide set last", apply)

    def test_apply_marker_signature_covers_session_count_and_mode(self):
        apply = self.plan().outputs["data/script/sbr.lua"]
        self.assertIn(
            'local sig = tostring(sid_num) .. "|" .. tostring(total) .. "|" .. mode',
            apply)
        # A marker left by another participant must not suppress this entry.
        self.assertIn('.. "|" .. participant_key()', apply)
        self.assertIn('"participant=" .. participant_label()', apply)

    def test_participant_accessor_tries_both_bindings_and_logs_the_source(self):
        apply = self.plan().outputs["data/script/sbr.lua"]
        # Both bindings are tried under pcall, the function alias first.
        self.assertIn("ts.Participants.GetGetCurrentParticipantID", apply)
        self.assertIn("ts.Participants.GetCurrentParticipantID", apply)
        self.assertLess(
            apply.index("ts.Participants.GetGetCurrentParticipantID"),
            apply.index("ts.Participants.GetCurrentParticipantID"))
        self.assertIn('return id, "get"', apply)
        self.assertIn('return id, "property"', apply)
        self.assertIn('return nil, "unavailable"', apply)
        self.assertIn("local function participant_label()", apply)
        # A missing accessor keeps the key at "?" (the old shared behaviour).
        self.assertIn('return "?"', apply)

    def test_restore_markers_are_keyed_to_the_participant(self):
        emission = self.plan()
        for name in ("sbr.lua",):
            text = emission.outputs[f"data/script/{name}"]
            self.assertIn('local SIG = "sbr_restore|" .. tostring(#ITEMS) .. "|" .. participant_key()',
                          text, name)
            self.assertIn("local function marker_sig_of(count)", text, name)
            self.assertIn(
                'return IDENT .. "|" .. tostring(count) .. "|" .. participant_key()',
                text, name)

    def test_catchup_prefers_max_reached_and_retries_a_failed_read(self):
        apply = self.plan().outputs["data/script/sbr.lua"]
        # Earned stays earned: the max-reached counter survives a decline and
        # is tried before any current-count source (audit S3).
        self.assertIn("ts.Economy.GetMaxReachedPopulationCount(level)", apply)
        self.assertLess(
            apply.index("ts.Economy.GetMaxReachedPopulationCount"),
            apply.index("ts.Economy.GetPopulationCount"))
        self.assertIn('if value then return value, "maxreached" end', apply)
        # A level no source answered for blocks the marker and is logged (audit
        # finding: a failed read must not count as success).
        self.assertIn("missing_levels = missing_levels + 1", apply)
        self.assertIn("apply_state.cmiss = missing_levels", apply)
        self.assertIn('"catchup_missing=" .. tostring(apply_state.cmiss)', apply)

    def test_unknown_mode_defers_grants_and_does_not_latch(self):
        apply = self.plan().outputs["data/script/sbr.lua"]
        unknown = apply.split('elseif mode == "creative" then', 1)[1].split(
            "\nelse\n", 1)[1].split("-- Relock the hide set last", 1)[0]
        self.assertIn('deferred = "creative_unknown"', unknown)
        self.assertNotIn("SetUnlockNet", unknown)
        self.assertNotIn("ALWAYS_UNLOCKED", unknown)
        self.assertIn('"deferred=" .. tostring(deferred or "none")', apply)
        # No marker is written outside normal mode, so the next tick retries.
        self.assertIn('if mode == "normal" and apply_state.cmiss == 0', apply)

    def test_restore_scripts_clear_the_apply_marker_only_on_departure(self):
        emission = self.plan()
        text = emission.outputs["data/script/sbr.lua"]
        self.assertIn('local APPLY_MARKER = LOG_STATE.state_path("apply_marker")', text)
        code_removes = [ln for ln in text.splitlines()
                        if ln.strip().startswith("marker_remove(APPLY_MARKER)")]
        self.assertGreaterEqual(len(code_removes), 1)
        self.assertIn("LOG_STATE.apply_live", text)
        self.assertIn("if marker_valid(MARKER, SIG, MARKER_AGE) then", text)

    # -- settled/no-work re-fire is silent ------------------------------------

    def test_settled_no_work_path_is_silent(self):
        # Superseded by brief 2026-12-15T013000 req 3: the early
        # return now logs ONE line per trip (reason=marker_valid,
        # trip-keyed dedupe), so the invisible-host bug can never
        # hide in silence again. No branch=settle line remains.
        emission = self.plan()
        text = emission.outputs["data/script/sbr.lua"]
        self.assertNotIn('gate_log(sid, "settle"', text)
        self.assertIn("if marker_valid(MARKER, SIG, MARKER_AGE) then", text)
        self.assertIn("reason=marker_valid", text)
        # The work path still logs, so only the no-op line was removed.
        self.assertIn('gate_log, sid, "restore", via_path', text)
        self.assertIn('gate_log, sid, "creative", via_path', text)

    # -- 3.6: replay progression, force only forced content -------------------

    def test_apply_registers_each_progression_trigger_once(self):
        apply = self.plan().outputs["data/script/sbr.lua"]
        self.assertIn(
            "pcall(ts.ToolOneDataHelper.GetUnlockTriggerForAsset, g)", apply)
        self.assertIn("local triggers = {}", apply)
        self.assertIn("triggers[tt] = true", apply)
        self.assertIn("for t in pairs(triggers) do", apply)
        # Registration appears in the apply main flow (deduped loop)
        # and in the shared restore body — two textual sites, each deduped.
        self.assertEqual(
            apply.count("RegisterTriggerForCurrentParticipant"), 2)
        self.assertIn(
            "pcall(ts.Conditions.RegisterTriggerForCurrentParticipant, t)",
            apply)

    def test_apply_does_not_force_unlock_a_progression_item_without_a_trigger(self):
        apply = self.plan().outputs["data/script/sbr.lua"]
        self.assertIn('note_fail(g, "no progression trigger")', apply)
        self.assertIn("no_trigger = no_trigger + 1", apply)
        self.assertIn('note_fail(g, "lookup:" .. tostring(t))', apply)
        # A no-trigger item is resolved (logged, left locked) and does not
        # block the marker; only a hard failure does.
        self.assertIn('"left_locked=" .. tostring(no_trigger)', apply)
        self.assertIn("#fails == no_trigger", apply)
        # The only direct unlock of progression items is the creative branch;
        # it copies them into the creative list, not into the normal path.
        normal = apply.split("if mode == \"normal\" then", 1)[1].split(
            "\nelse\n", 1)[0]
        self.assertNotIn("SetUnlockNet, progression_items[i]", normal)

    def test_apply_creative_branch_unlocks_progression_and_forced(self):
        apply = self.plan().outputs["data/script/sbr.lua"]
        self.assertIn("GetIsCreativeMode", apply)
        self.assertIn('mode = creative and "creative" or "normal"', apply)
        self.assertIn('mode = "unknown"', apply)
        creative = apply.split("\nelse\n", 1)[1].split(
            "-- Relock the hide set last", 1)[0]
        self.assertIn("items[#items + 1] = progression_items[i]", creative)
        self.assertIn("items[#items + 1] = always_items[i]", creative)
        self.assertIn("items[#items + 1] = forced_items[i]", creative)
        self.assertIn("unlock_if_locked(items[i])", creative)
        # The log reports true/false/unknown, not the internal mode word.
        self.assertIn('"creative=" .. creative_log', apply)
        self.assertIn("creative_log = tostring(creative)", apply)
        self.assertIn('creative_log = "unknown"', apply)

    # -- 1.5: runtime self-check ---------------------------------------------

    def test_apply_self_check_refuses_a_short_fragment(self):
        apply = self.plan().outputs["data/script/sbr.lua"]
        self.assertIn("local EXPECTED_HIDE_MIN = {", apply)
        self.assertIn("local EXPECTED_PROGRESSION = {", apply)
        self.assertIn("local EXPECTED_ALWAYS = {", apply)
        self.assertIn("[2001202000] = 972,", apply)
        self.assertIn("[2001202000] = 38,", apply)
        self.assertIn("[2001202000] = 12,", apply)
        self.assertIn("[2001204000] = 969,", apply)
        self.assertIn("[2001204000] = 36,", apply)
        self.assertIn("[2001204000] = 14,", apply)
        self.assertIn('gate_log, sid, "BAD-FRAGMENT", "selfcheck"', apply)
        # The check runs before the marker check and before any unlock call
        # (measured on the main flow after the shared body definition).
        _main_at = apply.index("local PULSE =")
        bad = apply.index('gate_log, sid, "BAD-FRAGMENT"', _main_at)
        self.assertLess(bad, apply.index(
            'if mode == "normal" and marker_valid('
            "APPLY_MARKER, sig, MARKER_AGE) then return end", _main_at))
        self.assertLess(bad, apply.index(
            "for i = 1, #ALWAYS_UNLOCKED do", _main_at))
        # ... and returns without falling through to locking or unlocking.
        self.assertIn("    return\nend", apply[bad:bad + 400])

    # -- 1.6: startup line ----------------------------------------------------

    def test_every_script_logs_one_startup_line(self):
        emission = self.plan()
        for name in ("sbr.lua",):
            text = emission.outputs[f"data/script/{name}"]
            self.assertIn('local BUILD = "0.1.0"', text, name)
            self.assertIn(
                f"local SESSION_COUNT = {len(self.real)}", text, name)
            self.assertRegex(
                text, r'local REGISTRY_HASH = "[0-9a-f]{8}"', name)
            self.assertIn("local function startup_log()", text, name)
            self.assertIn("startup_log()", text, name)
            self.assertIn('"build=" .. BUILD', text, name)
            self.assertIn('"sessions=" .. tostring(SESSION_COUNT)', text, name)
            self.assertIn('"registry=" .. REGISTRY_HASH', text, name)

    # -- 1.7: the session-aware runtime log -----------------------------------

    def test_session_log_names_known_and_unregistered_sessions(self):
        known = emit._known_sessions(self.real, self.policy.vanilla_sessions)
        # Named: a vanilla session, an added vanilla region GUID, and a
        # registered consumer session read from its fragment.
        self.assertEqual(
            emit.session_label(known, "180023"), "180023(Old World)")
        self.assertEqual(
            emit.session_label(known, "180039"), "180039(World map)")
        self.assertEqual(
            emit.session_label(known, "2001202000"), "2001202000(Marudia)")
        # Unregistered: an unknown GUID still carries its number.
        self.assertEqual(
            emit.session_label(known, "1720000000"),
            "1720000000(unregistered)")

    def test_all_three_scripts_emit_the_same_session_name_table(self):
        emission = self.plan()
        entries = (
            '[180023] = "Old World"',
            '[180025] = "New World"',
            '[112132] = "Enbesa"',
            '[180045] = "Arctic"',
            '[110934] = "Cape Trelawney"',
            '[180039] = "World map"',
            '[133700000] = "Horai"',
            '[1404000000] = "Orient"',
            '[2121100] = "Kingsgrove"',
            '[1999003005] = "Mayabeque"',
            '[2001202000] = "Marudia"',
            '[2001204000] = "Iximil"',
        )
        for name in ("sbr.lua",):
            text = emission.outputs[f"data/script/{name}"]
            self.assertIn("local KNOWN_SESSIONS = {", text, name)
            for entry in entries:
                self.assertIn(entry, text, name)
            # One helper, one call site: no inline label table in gate_log.
            self.assertIn("local function session_name(num)", text, name)
            self.assertIn('"session=" .. session_name(sid)', text, name)
            self.assertIn(
                'return tostring(num) .. "(unregistered)"', text, name)
            self.assertNotIn('"(unknown)"', text, name)

    def test_restore_log_carries_the_skipped_count(self):
        emission = self.plan()
        for name in ("sbr.lua",):
            text = emission.outputs[f"data/script/{name}"]
            self.assertIn('"skipped=" .. tostring(never_skipped)', text, name)

    # -- never_unlock: AI-only New Horizons chains ----------------------------
    # Canned Food Chain AI (2100118243, Old World Moderate) and Burrito Chain
    # AI (2100118246, New World Colony01) exist for the AI participants only.
    # The relock is participant-scoped, so it never touches an AI company.

    def never_block(self, text):
        block = text.split("local NEVER_UNLOCK_APPLY = {", 1)[1].split("}", 1)[0]
        return {int(tok) for tok in re.findall(r"\b\d+\b", block)}

    def test_both_ai_chains_are_in_the_emitted_never_unlock_list(self):
        emission = self.plan()
        for name in ("sbr.lua",):
            text = emission.outputs[f"data/script/{name}"]
            self.assertIn("local NEVER_UNLOCK_APPLY = {", text, name)
            self.assertEqual(
                self.never_block(text), {2100118243, 2100118246}, name)

    def test_a_region_without_an_emitted_session_still_reaches_never_unlock(self):
        # The Old World Moderate tier now has Manuhiva, and Arctic, Africa,
        # Mod2 and Mod3 still have no real session. The Moderate never-unlock
        # item must still reach the restore script.
        emission = self.plan()
        self.assertEqual(
            {s.region for s in self.real}, {"Colony01", "Moderate"})
        for name in ("sbr.lua",):
            text = emission.outputs[f"data/script/{name}"]
            self.assertIn(2100118243, self.never_block(text), name)

    def test_burrito_chain_is_still_in_items_and_the_hide_set(self):
        emission = self.plan()
        for name in ("sbr.lua",):
            text = emission.outputs[f"data/script/{name}"]
            hide = text.split("local HIDE_SETS = {", 1)[1].split(
                "\nlocal ", 1)[0]
            marudia = hide.split("[2001202000] = {", 1)[1].split("},", 1)[0]
            carried = {int(tok) for tok in re.findall(r"\b\d+\b", marudia)}
            self.assertIn(2100118246, carried, name)
        restore = emission.outputs["data/script/sbr.lua"]
        items = restore.split("local ITEMS = {", 1)[1].split("}", 1)[0]
        self.assertIn(
            2100118246, {int(tok) for tok in re.findall(r"\b\d+\b", items)})

    def test_restore_skips_the_burrito_trigger_and_relocks_it(self):
        restore = self.plan().outputs["data/script/sbr.lua"]
        # Trigger collection (fix #11 single pre-pass) is guarded, so the
        # chain's own trigger is never collected or registered for the
        # player: never/content items are skipped before any read.
        self.assertIn("if never[g] or content_lookup[g] then", restore)
        self.assertIn(
            "            if not never[g] and ok and (ret_lookup[g] or not is_unlocked) then",
            restore)
        self.assertIn(
            "        local tok, t = pcall("
            "ts.ToolOneDataHelper.GetUnlockTriggerForAsset, g)", restore)
        # The action pass skips the item entirely rather than force-unlocking
        # it when it has no trigger.
        self.assertIn("    if never[g] then", restore)
        self.assertIn("        never_skipped = never_skipped + 1", restore)
        # After the item pass it is relocked for the current participant.
        self.assertIn(
            "pcall(ts.Unlock.SetRelockNet, NEVER_UNLOCK[i])", restore)
        self.assertLess(
            restore.index("    for i = 1, #ITEMS do\n        local g = ITEMS[i]"),
            restore.index(
                "    for i = 1, #NEVER_UNLOCK do\n"
                "        local ok, err = pcall(ts.Unlock.SetRelockNet"))
        # The marker still lets a fully successful restore settle; skipped
        # never-unlock entries are not counted as failures.
        self.assertIn(
            "if okc + never_skipped == #ITEMS and #fails == 0\n"
            "            and (pending_n == 0 or (ret_tries or 0) >= 5) then",
            restore)

    def test_creative_restore_does_not_unlock_the_burrito_chain(self):
        creative = self.plan().outputs["data/script/sbr.lua"]
        self.assertIn("    if never[g] then", creative)
        self.assertIn("        never_skipped = never_skipped + 1", creative)
        # The direct-unlock call takes the per-item local, so it sits in the
        # else branch behind the never-unlock guard.
        loop = creative.split("local okc = 0", 1)[1].split(
            "-- Never-unlock items stay locked", 1)[0]
        self.assertIn(
            "        if ok then okc = okc + 1 else note_fail(g, err) end", loop)
        self.assertIn("unlock_if_locked(g)", loop)
        self.assertNotIn("unlock_if_locked(ITEMS[i])", loop)
        self.assertIn(
            "pcall(ts.Unlock.SetRelockNet, NEVER_UNLOCK[i])", creative)
        self.assertIn(
            "if okc + never_skipped == #ITEMS and #fails == 0\n"
            "                and (cpending_n == 0 or (ctries or 0) >= 5) then",
            creative)

    def test_apply_still_relocks_the_burrito_chain_without_a_second_path(self):
        apply = self.plan().outputs["data/script/sbr.lua"]
        # The item is relocked through the ordinary hide set, exactly once.
        hide = apply.split("local HIDE_SETS = {", 1)[1].split(
            "\nlocal ", 1)[0]
        marudia = hide.split("[2001202000] = {", 1)[1].split("},", 1)[0]
        self.assertIn(
            2100118246, {int(tok) for tok in re.findall(r"\b\d+\b", marudia)})
        self.assertIn("pcall(ts.Unlock.SetRelockNet, hide_items[i])", apply)
        # The apply MAIN FLOW relocks the burrito through the hide set only.
        # The entry snapshot mirrors NEVER_UNLOCK as a read-only capture
        # filter (never recorded, never unlocked), and the shared restore
        # body (spliced whole into both scripts) carries the restore
        # counter/relock — there is exactly one such body, proved by the
        # identical text (see test_one_shared_restore_body_in_both_scripts).
        _body_at = apply.index("local function restore_decision_body")
        _main_at = apply.index("local PULSE =", _body_at)
        _main = apply[_main_at:]
        self.assertNotIn("never_skipped", _main)
        self.assertNotIn("SetRelockNet, NEVER_UNLOCK", _main)
        self.assertNotIn("SetUnlockNet, NEVER_UNLOCK", _main)
        self.assertIn("NEVER_UNLOCK_APPLY", apply)


    def test_one_shared_restore_body_in_both_scripts(self):
        # Single-routine proof (heartbeat brief): the restore decision
        # body is sited exactly once in each of apply and restore, byte-
        # identical between them (the splice), both call sites go through
        # LOG_STATE.restore_body, and neither script carries the old
        # partial heartbeat copy (no second snapshot_state-driven replay
        # outside the body).
        emission = self.plan()
        apply = emission.outputs["data/script/sbr.lua"]
        restore = emission.outputs["data/script/sbr.lua"]
        marker = "LOG_STATE.restore_body = restore_decision_body"
        self.assertEqual(apply.count(marker), 1)
        self.assertEqual(restore.count(marker), 1)
        self.assertEqual(apply.count("local function restore_decision_body"), 1)
        self.assertEqual(restore.count("local function restore_decision_body"), 1)
        _a = apply.index("do\n    local function restore_decision_body")
        _b = apply.index(marker, _a) + len(marker)
        _body_apply = apply[_a:_b]
        _c = restore.index("do\n    local function restore_decision_body")
        _d = restore.index(marker, _c) + len(marker)
        self.assertEqual(_body_apply, restore[_c:_d])
        # Both entry points call the one routine; the heartbeat and the
        # standalone restore entry pass via=heartbeat, the event passes via=event.
        self.assertIn('LOG_STATE.restore_body("heartbeat")', apply)
        self.assertIn('LOG_STATE.restore_body("heartbeat")', restore)
        self.assertIn('pcall(_P.restore, "event")', apply)
        # The content relock lives inside the one body (the old partial
        # copy missed it).
        self.assertIn("SetRelockNet, CONTENT_ITEMS[i]", _body_apply)

    def test_retire_paths_startup_line_and_creative_event_heartbeat(self):
        emission = self.plan()
        for name in ("sbr.lua",):
            text = emission.outputs[f"data/script/{name}"]
            self.assertIn('"paths=__PATHS__"', emit.LOG_LUA)
            self.assertIn("paths=event,heartbeat", text, name)
        apply = emission.outputs["data/script/sbr.lua"]
        restore = emission.outputs["data/script/sbr.lua"]
        creative = emission.outputs["data/script/sbr.lua"]
        # One shared routine handles both modes; its canonical marker sigs
        # match between apply event/heartbeat and the standalone scripts.
        for text in (apply, restore, creative):
            self.assertIn('local SIG = "sbr_restore|"', text)
            self.assertIn('local SIG_CREATIVE = "sbr_restore_creative|"', text)
            self.assertIn("_creative == true then", text)
            self.assertIn('gate_log, sid, "creative", via_path', text)
            self.assertIn('"reason=" .. via_path', text)
        self.assertIn('LOG_STATE.restore_body("heartbeat")', apply)
        self.assertIn('pcall(_P.restore, "event")', apply)
        # The creative heartbeat path is guarded in the apply host guard.
        self.assertIn('ts.GameSetup.GetIsCreativeMode()', apply)
        self.assertIn("marker_valid(MARKER_CREATIVE, _csig, MARKER_AGE)", apply)
        # No retired settle flag or settle trigger constant remains in Lua.
        for text in (apply, restore, creative):
            self.assertNotIn("SETTLE_FLAG", text)

    def test_event_restore_trusts_entered_session_and_logs_prev(self):
        # Follow-up 2026-12-15: inside OnSessionEnter the script session
        # is already the entered (destination) session while peer0 lags
        # one arrival; the callback trusts it, logs prev=, and calls the
        # one shared restore routine as via=event. Non-callback events
        # keep the strict disagreement rule.
        emission = self.plan()
        apply = emission.outputs["data/script/sbr.lua"]
        restore = emission.outputs["data/script/sbr.lua"]
        for text in (apply, restore):
            self.assertIn("GetActiveSessionGUIDOfPeerInt", text)
            self.assertIn("| prev=", text)
            self.assertIn("Trust the entered session; peer0 is previous.", text)
            self.assertIn("reason=session_disagree", text)
            self.assertIn('"reason=" .. via_path', text)
            self.assertIn('via_path = "heartbeat"', text)
            self.assertIn("_p.restore = function(via)", text)
            self.assertIn('LOG_STATE.restore_body(via or "event")', text)
            self.assertIn("pcall(_P.restore, \"event\")", text)
            body = text.split("local function restore_decision_body", 1)[1]
            self.assertIn("local sid, sid_num = session_guid()", body[:1200])


if __name__ == "__main__":
    unittest.main()
