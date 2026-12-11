"""Offline tests for the Session Based Regions emitter.

Run directly:
  python3 -B -I tests/test_emit.py -v

Nothing here reads the game install, writes the committed registry or launches
the game. Every emission goes to a temporary directory.
"""

import json
import re
import shutil
import subprocess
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
        # Two real sessions: Marudia and Iximil.
        self.assertEqual(len(self.real), 2)
        # modinfo, assets.xml, the three shared scripts and the eleven texts.
        self.assertEqual(len(emission.outputs), 16)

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
        self.assertIn("999000002", emission.outputs["data/script/sbr_restore.lua"])
        # The session label may name a placeholder, but the fixture's own GUIDs
        # never reach a hide set or ITEMS list, even in this inspection build.
        for name in ("sbr_restore.lua", "sbr_restore_creative.lua",
                     "sbr_apply.lua"):
            text = emission.outputs[f"data/script/{name}"]
            tokens = set(re.findall(r"\d+", text))
            for guid in ("999000010", "999000011", "999000012",
                         "999000020", "999000021"):
                self.assertNotIn(guid, tokens, f"{name} carries {guid}")

    def test_assets_xml_is_well_formed(self):
        emission = self.plan()
        root = ET.fromstring(emission.outputs["data/config/export/main/asset/assets.xml"])
        self.assertEqual(root.tag, "ModOps")
        # 15 common triggers, plus one apply, one hide and one entry apply
        # trigger for each real session.
        self.assertEqual(len(root.findall("ModOp")), 15 + 3 * len(self.real))

    def test_every_emitted_guid_is_allocated_once(self):
        emission = self.plan()
        xml = emission.outputs["data/config/export/main/asset/assets.xml"]
        root = ET.fromstring(xml)
        guids = []
        for standard in root.iter("Standard"):
            guid = (standard.findtext("GUID") or "").strip()
            if guid:
                guids.append(guid)
        self.assertEqual(len(guids), 15 + 3 * len(self.real))
        self.assertEqual(len(set(guids)), 15 + 3 * len(self.real))
        # 15 machinery triggers are contiguous in SBR's block; each real
        # session's apply, hide and entry apply triggers come from that
        # session's own band.
        session_guids = {
            MARUDIA_APPLY_GUID, MARUDIA_HIDE_GUID, MARUDIA_ENTRY_APPLY_GUID,
            IXIMIL_APPLY_GUID, IXIMIL_HIDE_GUID, IXIMIL_ENTRY_APPLY_GUID}
        self.assertEqual(
            sorted(int(g) for g in guids if int(g) not in session_guids),
            list(range(BLOCK_START, BLOCK_START + 15)),
        )
        for guid in (MARUDIA_APPLY_GUID, MARUDIA_HIDE_GUID,
                     MARUDIA_ENTRY_APPLY_GUID, IXIMIL_APPLY_GUID,
                     IXIMIL_HIDE_GUID, IXIMIL_ENTRY_APPLY_GUID):
            self.assertIn(guid, {int(g) for g in guids})
        # The obsolete consumer-owned Marudia hide trigger is not emitted.
        self.assertNotIn(str(MARUDIA_HIDE_TRIGGER), guids)

    def test_library_allocations_are_machinery_plus_session_triggers(self):
        registry, policy = fresh_policy()
        emit.plan_emission(registry, policy, vanilla_guids=set())
        allocations = registry["guid_library"]["allocations"]
        # One apply, one hide and one entry apply trigger per real session, all
        # from that session's own band.
        self.assertEqual(
            sorted(key for key in allocations if key.startswith("hide:")),
            ["hide:2001202000", "hide:2001204000"])
        self.assertEqual(
            sorted(key for key in allocations if key.startswith("entry_apply:")),
            ["entry_apply:2001202000", "entry_apply:2001204000"])
        self.assertEqual(len(allocations), 15 + 3 * len(self.real))
        session_keys = {
            "apply:2001202000", "hide:2001202000", "entry_apply:2001202000",
            "apply:2001204000", "hide:2001204000", "entry_apply:2001204000"}
        self.assertEqual(
            sorted(
                int(value) for key, value in allocations.items()
                if key not in session_keys
            ),
            list(range(BLOCK_START, BLOCK_START + 15)),
        )
        self.assertEqual(
            allocations["apply:2001202000"], str(MARUDIA_APPLY_GUID))
        self.assertEqual(
            allocations["hide:2001202000"], str(MARUDIA_HIDE_GUID))
        self.assertEqual(
            allocations["entry_apply:2001202000"],
            str(MARUDIA_ENTRY_APPLY_GUID))
        self.assertEqual(
            allocations["apply:2001204000"], str(IXIMIL_APPLY_GUID))
        self.assertEqual(
            allocations["hide:2001204000"], str(IXIMIL_HIDE_GUID))
        self.assertEqual(
            allocations["entry_apply:2001204000"],
            str(IXIMIL_ENTRY_APPLY_GUID))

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
        self.assertTrue(found)
        for guid in found:
            self.assertIn(guid, known)

    def test_every_emitted_lua_is_referenced(self):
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
        self.assertEqual(len(emitted), 3)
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
        restore = emission.outputs["data/script/sbr_restore.lua"]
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
        apply = self.plan().outputs["data/script/sbr_apply.lua"]
        self.assertIn('local MARKER = "logs/sbr_restore.restore"', apply)
        self.assertIn(
            'local MARKER_CREATIVE = "logs/sbr_restore_creative.restore"',
            apply)
        self.assertIn("marker_remove(MARKER)", apply)
        self.assertIn("marker_remove(MARKER_CREATIVE)", apply)
        # Both removals run before this session's content is applied.
        self.assertLess(
            apply.index("marker_remove(MARKER)"),
            apply.index("local okc = 0"))
        self.assertLess(
            apply.index("marker_remove(MARKER_CREATIVE)"),
            apply.index("local okc = 0"))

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
        # Marudia's own extra_hide joins its hide set (only its own), and a
        # keep always wins over it.
        expected |= set(marudia.extra_hide)
        expected -= set(marudia.keep_unlocked)
        expected -= set(self.policy.global_keep_unlocked)
        restore = emission.outputs["data/script/sbr_restore.lua"]
        block = restore.split("local HIDE_SETS = {", 1)[1].split(
            "\nlocal ITEMS", 1)[0]
        marudia_block = block.split("[2001202000] = {", 1)[1].split("},", 1)[0]
        carried = {int(tok) for tok in re.findall(r"\b\d+\b", marudia_block)}
        self.assertEqual(carried, {int(g) for g in expected})
        self.assertEqual(len(carried), 972)

    def test_restore_items_are_the_union_of_the_emitted_hide_sets(self):
        emission = self.plan()
        restore = emission.outputs["data/script/sbr_restore.lua"]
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

    # -- extra_hide: per-session relocks with no unlock trigger ---------------
    #
    # Marudia relocks the vanilla Sugar Cane Plantation (1010329) and Sugar
    # Cane Crop (1010334) inside Marudia only. Both carry a bare <Locked />
    # and no unlock trigger (asset_unlocks), so the restore cannot replay a
    # trigger for them: the apply records their pre-entry lock state and the
    # restore scripts return them to it. The tests below pin that the GUIDs
    # land in Marudia's hide set only, that Iximil and the vanilla New World
    # (180025) are untouched, and that a previously unlocked 1010329 is
    # re-unlocked on departure.

    LUA = shutil.which("lua5.1") or shutil.which("lua")

    def _snapshot_helpers(self, text):
        match = re.search(
            r"local function extra_hide_snapshot_read\(\)(.*?)"
            r"local function log_stamp\(\)",
            text, re.DOTALL)
        self.assertIsNotNone(match)
        helpers = match.group(0)
        helpers = helpers.replace(
            "local function log_stamp()", "", 1)
        # Strip the trailing comment lines the regex keeps between the last
        # helper and log_stamp if any remain.
        return helpers

    def _run_snapshot_harness(self, harness):
        if self.LUA is None:
            self.skipTest("no Lua interpreter on PATH")
        with tempfile.TemporaryDirectory() as tmp:
            script = Path(tmp) / "harness.lua"
            script.write_text(harness, encoding="utf-8")
            result = subprocess.run(
                [self.LUA, str(script)], cwd=tmp,
                capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return result.stdout

    def _snapshot_harness(self, body):
        apply = self.plan().outputs["data/script/sbr_apply.lua"]
        helpers = self._snapshot_helpers(apply)
        helpers = helpers.replace('"__EXTRA_HIDE_SNAPSHOT__"',
                                  '"snapshot.txt"')
        helpers = helpers.replace(
            '"logs/sbr_extra_hide.snapshot"', '"snapshot.txt"')
        # The emitted helpers refer to the placeholder only before emission;
        # the planned output already carries the real path, rewritten above.
        stub = (
            "ts = { Unlock = { _locked = {} } }\n"
            "function ts.Unlock.GetIsUnlocked(g)\n"
            "    return not ts.Unlock._locked[g]\n"
            "end\n"
            "local __fails = {}\n"
            "local function note_fail(guid, err)\n"
            "    __fails[#__fails + 1] = { guid, err }\n"
            "end\n"
            "local function read_file(path)\n"
            "    local f = io.open(path, 'r')\n"
            "    if not f then return '' end\n"
            "    local d = f:read('*a')\n"
            "    f:close()\n"
            "    return d or ''\n"
            "end\n")
        # The helpers define note_fail themselves via a local; drop the stub's
        # note_fail and keep ours by renaming the helper's fails sink.
        return stub + helpers + body

    def test_snapshot_first_entry_wins_two_apply_passes(self):
        # (a) Two apply passes in one visit keep the first pass's "unlocked":
        # the first pass records state 1, relocks, and a second write must
        # leave the file byte-identical even though GetIsUnlocked now
        # reports locked.
        body = (
            "local f = io.open('snapshot.txt', 'w')\n"
            "f:write('sbr_extra_hide_snapshot v1\\n')\n"
            "f:close()\n"
            "extra_hide_snapshot_write(2001202000, {1010329, 1010334})\n"
            "local first = read_file('snapshot.txt')\n"
            "ts.Unlock._locked[1010329] = true\n"
            "ts.Unlock._locked[1010334] = true\n"
            "extra_hide_snapshot_write(2001202000, {1010329, 1010334})\n"
            "local second = read_file('snapshot.txt')\n"
            "if first ~= second then\n"
            "    print('FAIL second pass rewrote: ' .. second)\n"
            "    os.exit(3)\n"
            "end\n"
            "if not second:find('2001202000 1010329 1', 1, true) then\n"
            "    print('FAIL first state lost: ' .. second)\n"
            "    os.exit(4)\n"
            "end\n"
            "print('FIRST_ENTRY_WINS_OK')\n")
        out = self._run_snapshot_harness(self._snapshot_harness(body))
        self.assertIn("FIRST_ENTRY_WINS_OK", out)

    def test_snapshot_second_session_rows_survive(self):
        # (c) A second session's rows survive a first write for another
        # session, and the restore clear removes only its own rows.
        body = (
            "local f = io.open('snapshot.txt', 'w')\n"
            "f:write('sbr_extra_hide_snapshot v1\\n"
            "2001204000 1010500 1\\n')\n"
            "f:close()\n"
            "extra_hide_snapshot_write(2001202000, {1010329, 1010334})\n"
            "local data = read_file('snapshot.txt')\n"
            "if not data:find('2001204000 1010500 1', 1, true) then\n"
            "    print('FAIL other session lost: ' .. data)\n"
            "    os.exit(5)\n"
            "end\n"
            "if not data:find('2001202000 1010329 1', 1, true) then\n"
            "    print('FAIL own row missing: ' .. data)\n"
            "    os.exit(6)\n"
            "end\n"
            "extra_hide_snapshot_clear(2001202000)\n"
            "data = read_file('snapshot.txt')\n"
            "if data:find('2001202000 1010329', 1, true) then\n"
            "    print('FAIL cleared rows remain: ' .. data)\n"
            "    os.exit(7)\n"
            "end\n"
            "if not data:find('2001204000 1010500 1', 1, true) then\n"
            "    print('FAIL other session cleared: ' .. data)\n"
            "    os.exit(8)\n"
            "end\n"
            "print('SECOND_SESSION_OK')\n")
        out = self._run_snapshot_harness(self._snapshot_harness(body))
        self.assertIn("SECOND_SESSION_OK", out)

    def test_restore_reads_snapshot_once_outside_loop_and_unlocks(self):
        # (b) restore then unlocks: the restore reads the snapshot once,
        # outside the EXTRA_HIDE loop, and a state "1" row drives
        # SetUnlockNet. The creative restore likewise reads once before its
        # loop and still clears each session inside it.
        emission = self.plan()
        restore = emission.outputs["data/script/sbr_restore.lua"]
        loop = "for session_guid, items in pairs(EXTRA_HIDE) do"
        self.assertEqual(restore.count("local snap = extra_hide_snapshot_read()"), 1)
        self.assertLess(restore.index("local snap = extra_hide_snapshot_read()"),
                        restore.index(loop))
        loop_block = restore[restore.index(loop):]
        self.assertNotIn("local snap = extra_hide_snapshot_read()", loop_block)
        creative = emission.outputs["data/script/sbr_restore_creative.lua"]
        self.assertEqual(creative.count("local snap = extra_hide_snapshot_read()"), 1)
        self.assertLess(creative.index("local snap = extra_hide_snapshot_read()"),
                        creative.index(loop))
        # Behaviour: a recorded "1" row unlocks via the restore pass, proven
        # by executing the emitted snapshot helpers plus the restore loop
        # shape against a stubbed ts.Unlock.
        apply = emission.outputs["data/script/sbr_apply.lua"]
        helpers = self._snapshot_helpers(apply).replace(
            '"logs/sbr_extra_hide.snapshot"', '"snapshot.txt"')
        body = (
            "local EXTRA_HIDE = { [2001202000] = {1010329, 1010334} }\n"
            "local unlocked = {}\n"
            "local relocked = {}\n"
            "ts.Unlock.SetUnlockNet = function(g) unlocked[g] = true end\n"
            "ts.Unlock.SetRelockNet = function(g) relocked[g] = true end\n"
            "local f = io.open('snapshot.txt', 'w')\n"
            "f:write('sbr_extra_hide_snapshot v1\\n"
            "2001202000 1010329 1\\n2001202000 1010334 0\\n"
            "2001204000 1010500 1\\n')\n"
            "f:close()\n"
            "local snap = extra_hide_snapshot_read()\n"
            "for session_guid, items in pairs(EXTRA_HIDE) do\n"
            "    for i = 1, #items do\n"
            "        local g = items[i]\n"
            "        local state = snap[tostring(session_guid) .. ' ' .. tostring(g)]\n"
            "        if state == '1' then ts.Unlock.SetUnlockNet(g)\n"
            "        elseif state == '0' then ts.Unlock.SetRelockNet(g) end\n"
            "    end\n"
            "    extra_hide_snapshot_clear(session_guid)\n"
            "end\n"
            "if not unlocked[1010329] then print('FAIL not unlocked') os.exit(9) end\n"
            "if not relocked[1010334] then print('FAIL not relocked') os.exit(10) end\n"
            "local data = read_file('snapshot.txt')\n"
            "if data:find('2001202000', 1, true) then\n"
            "    print('FAIL rows not cleared: ' .. data) os.exit(11) end\n"
            "if not data:find('2001204000 1010500 1', 1, true) then\n"
            "    print('FAIL other session lost: ' .. data) os.exit(12) end\n"
            "print('RESTORE_UNLOCKS_OK')\n")
        stub = (
            "ts = { Unlock = { _locked = {}, "
            "SetUnlockNet = function() end, SetRelockNet = function() end } }\n"
            "function ts.Unlock.GetIsUnlocked(g) return not ts.Unlock._locked[g] end\n"
            "local function note_fail(guid, err) end\n"
            "local function read_file(path)\n"
            "    local f = io.open(path, 'r')\n"
            "    if not f then return '' end\n"
            "    local d = f:read('*a') f:close() return d or ''\n"
            "end\n")
        out = self._run_snapshot_harness(stub + helpers + body)
        self.assertIn("RESTORE_UNLOCKS_OK", out)

    def _lua_table_guids(self, text, table_name, session_guid):
        block = text.split(f"local {table_name} = {{", 1)[1].split(
            "\nlocal ", 1)[0]
        session_block = block.split(f"[{session_guid}] = {{", 1)[1].split(
            "},", 1)[0]
        return {int(tok) for tok in re.findall(r"\b\d+\b", session_block)}

    def test_extra_hide_lands_only_in_marudias_hide_set(self):
        emission = self.plan()
        for name in ("sbr_apply.lua", "sbr_restore.lua",
                     "sbr_restore_creative.lua"):
            text = emission.outputs[f"data/script/{name}"]
            marudia_hide = self._lua_table_guids(text, "HIDE_SETS", "2001202000")
            iximil_hide = self._lua_table_guids(text, "HIDE_SETS", "2001204000")
            for guid in (1010329, 1010334):
                self.assertIn(guid, marudia_hide, f"{name} Marudia hide set")
                self.assertNotIn(guid, iximil_hide, f"{name} Iximil hide set")
            # The separate EXTRA_HIDE table carries them for Marudia only.
            marudia_extra = self._lua_table_guids(text, "EXTRA_HIDE", "2001202000")
            iximil_extra = self._lua_table_guids(text, "EXTRA_HIDE", "2001204000")
            self.assertEqual(marudia_extra, {1010329, 1010334}, name)
            self.assertEqual(iximil_extra, set(), name)

    def test_extra_hide_never_enters_a_region_menu_or_another_session(self):
        # Policy level: Iximil's hide set and the Colony01 menu are unchanged
        # by Marudia's extra_hide, and the vanilla New World session (180025)
        # is not a hide-set owner at all -- it appears only as a named vanilla
        # session whose region menu still excludes both GUIDs.
        marudia = next(s for s in self.policy.sessions
                       if s.session_guid == "2001202000")
        iximil = next(s for s in self.policy.sessions
                      if s.session_guid == "2001204000")
        colony = self.policy.regions["Colony01"]
        self.assertNotIn("1010329", colony.menu_items)
        self.assertNotIn("1010334", colony.menu_items)
        self.assertNotIn("1010329", self.policy.hide_set(iximil))
        self.assertNotIn("1010334", self.policy.hide_set(iximil))
        self.assertIn("1010329", self.policy.hide_set(marudia))
        self.assertIn("1010334", self.policy.hide_set(marudia))
        self.assertIn("180025",
                      {str(v["guid"]) for v in self.policy.vanilla_sessions})

    def test_extra_hide_is_in_the_restore_union_but_not_in_content(self):
        # The restore ITEMS union is every session's hide set, so the two
        # GUIDs are restored; they are not Marudia content, so the content
        # relock never touches them elsewhere.
        emission = self.plan()
        restore = emission.outputs["data/script/sbr_restore.lua"]
        items = {int(tok) for tok in re.findall(
            r"\b\d+\b", restore.split("local ITEMS = {", 1)[1].split("}", 1)[0])}
        content = {int(tok) for tok in re.findall(
            r"\b\d+\b",
            restore.split("local CONTENT_ITEMS = {", 1)[1].split("}", 1)[0])}
        for guid in (1010329, 1010334):
            self.assertIn(guid, items)
            self.assertNotIn(guid, content)

    def test_restore_reunlocks_a_previously_unlocked_extra_hide_guid(self):
        # The normal restore replays the recorded pre-entry state: a GUID
        # recorded unlocked (state "1") is SetUnlockNet'd, one recorded
        # locked ("0") is SetRelockNet'd, and an unknown state stays locked
        # with a logged failure rather than guessing an unlock.
        emission = self.plan()
        restore = emission.outputs["data/script/sbr_restore.lua"]
        self.assertIn('"extra_hide_unlock:"', restore)
        self.assertIn('"extra_hide_relock:"', restore)
        self.assertIn('"extra_hide_no_snapshot"', restore)
        self.assertIn(
            'if state == "1" then\n'
            "            local ok, err = pcall(ts.Unlock.SetUnlockNet, g)",
            restore)
        self.assertIn(
            'elseif state == "0" then\n'
            "            local ok, err = pcall(ts.Unlock.SetRelockNet, g)",
            restore)
        self.assertIn("extra_hide_snapshot_clear(session_guid)", restore)
        # The pass runs after the content relock and before the marker write,
        # so a failed replay retries instead of latching.
        self.assertLess(
            restore.index('"content_relock:"'),
            restore.index('"extra_hide_unlock:"'))
        self.assertLess(
            restore.index('"extra_hide_unlock:"'),
            restore.index("marker_write(MARKER, SIG, now)"))

    def test_creative_restore_reunlocks_extra_hide_guids(self):
        # Creative has no progression: every GUID was unlocked before entry,
        # so the creative restore unlocks each extra_hide GUID directly.
        emission = self.plan()
        creative = emission.outputs["data/script/sbr_restore_creative.lua"]
        self.assertIn('"extra_hide_unlock:"', creative)
        self.assertIn(
            "local ok, err = pcall(ts.Unlock.SetUnlockNet, g)", creative)
        self.assertIn("extra_hide_snapshot_clear(session_guid)", creative)

    def test_apply_records_extra_hide_state_before_relocking(self):
        emission = self.plan()
        apply = emission.outputs["data/script/sbr_apply.lua"]
        self.assertIn(
            "extra_hide_snapshot_write(sid_num, extra_items)", apply)
        self.assertIn(
            "ts.Unlock.GetIsUnlocked, g", apply)
        write_at = apply.index("extra_hide_snapshot_write(sid_num, extra_items)")
        relock_at = apply.index("-- Relock the hide set last, as today.")
        self.assertLess(write_at, relock_at)

    def test_only_the_three_generic_scripts_are_emitted(self):
        emission = self.plan()
        scripts = sorted(
            path.rsplit("/", 1)[-1]
            for path in emission.outputs if path.startswith("data/script/")
        )
        self.assertEqual(
            scripts,
            ["sbr_apply.lua", "sbr_restore.lua", "sbr_restore_creative.lua"])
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
        # The shared scripts are still emitted and still referenced.
        self.assertEqual(
            scripts, {"data/script/sbr_apply.lua",
                      "data/script/sbr_restore.lua",
                      "data/script/sbr_restore_creative.lua"})

    def test_one_session_hide_trigger_and_one_apply_trigger(self):
        emission = self.plan()
        xml = emission.outputs["data/config/export/main/asset/assets.xml"]
        root = ET.fromstring(xml)
        by_name = {
            op.findtext(".//Standard/Name"): op
            for op in root.findall("ModOp")
        }
        # Exactly one hide trigger per real session, in the archived proven
        # MenuGate shape: plain ConditionActiveSession, no SessionBlacklist,
        # running the shared restore script, with a 2 s auto-registered reset.
        hide_ops = [
            op for name, op in by_name.items()
            if (name or "").startswith("Hide Session Based Regions menus in ")
        ]
        self.assertEqual(len(hide_ops), len(self.real))
        for session in self.real:
            op = by_name[
                f"Hide Session Based Regions menus in {session.session_name}"]
            self.assertEqual(
                op.findtext(".//TriggerCondition/Template"),
                "ConditionActiveSession")
            self.assertEqual(
                op.findtext(".//ConditionActiveSession/ActiveSession"),
                str(session.session_guid))
            self.assertIsNone(op.find(".//SessionBlacklist"))
            # The shared apply script, deliberately (LoH-54/SBR-11): in a
            # creative save the hide trigger executes on the arrival frame while
            # the entry-apply trigger does not (sbr.log: hide at T, first
            # sbr_apply 3-4 s later, two whole apply passes inside that second).
            # sbr_apply unlocks the session's own content and then relocks the
            # hide set, so running it here puts the unlock on the arrival frame.
            self.assertEqual(
                op.findtext(".//ActionExecuteScript/ScriptFileName"),
                "data/script/sbr_apply.lua")
            self.assertEqual(
                op.findtext(".//ResetTrigger/Values/Trigger/TriggerCondition/"
                            "Values/ConditionTimer/TimeLimit"),
                "2000")
            self.assertEqual(
                op.findtext(".//TriggerSetup/AutoRegisterTrigger"), "1")
            # No creative SubTriggers gate: sbr_apply serves both modes, so one
            # plain trigger covers normal and creative alike.
            self.assertIsNone(op.find(".//SubTriggers"))
        # Exactly one apply trigger per real session.
        self.assertEqual(
            sum(1 for key in emission.allocation if key.startswith("apply:")),
            len(self.real))
        self.assertEqual(
            sum(1 for key in emission.allocation if key.startswith("hide:")),
            len(self.real))
        self.assertEqual(
            sum(
                1 for key in emission.allocation
                if key.startswith("entry_apply:")
            ),
            len(self.real))
        self.assertEqual(len(emission.allocation), 15 + 3 * len(self.real))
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
            self.assertEqual(
                op.findtext(".//ActionExecuteScript/ScriptFileName"),
                "data/script/sbr_apply.lua")
            # The primary condition is a 2 s timer, so a direct load gets an
            # elapsed-time callback without a session transition. The script
            # gates the work on the active session.
            self.assertEqual(
                op.findtext(".//TriggerCondition/Template"),
                "ConditionTimer")
            self.assertIsNone(op.find(".//ConditionAlwaysTrue"))
            self.assertIsNone(op.find(".//ConditionActiveSession"))
            self.assertEqual(op.findtext(".//TriggerSetup/AutoRegisterTrigger"), "1")
            # The primary timer and the reset timer both run every 2 s.
            limits = [node.text for node in op.iter("TimeLimit")]
            self.assertEqual(limits, ["2000", "2000"])

    def test_entry_apply_trigger_fires_on_the_session_condition(self):
        emission = self.plan()
        xml = emission.outputs["data/config/export/main/asset/assets.xml"]
        root = ET.fromstring(xml)
        entry_ops = [
            op for op in root.findall("ModOp")
            if " on entry " in op.findtext(".//Standard/Name", "")
        ]
        self.assertEqual(len(entry_ops), len(self.real))
        for session in self.real:
            op = next(
                op for op in entry_ops
                if op.findtext(".//Standard/Name") == (
                    "Apply Session Based Regions content on entry in "
                    f"{session.session_name}"))
            # Plain ConditionActiveSession on the session GUID, no blacklist,
            # so it fires the moment the session becomes active.
            self.assertEqual(
                op.findtext(".//TriggerCondition/Template"),
                "ConditionActiveSession")
            self.assertEqual(
                op.findtext(".//ConditionActiveSession/ActiveSession"),
                str(session.session_guid))
            self.assertIsNone(op.find(".//SessionBlacklist"))
            self.assertEqual(
                op.findtext(".//ActionExecuteScript/ScriptFileName"),
                "data/script/sbr_apply.lua")
            self.assertEqual(
                op.findtext(".//ResetTrigger/Values/Trigger/TriggerCondition/"
                            "Values/ConditionTimer/TimeLimit"),
                "2000")
            self.assertEqual(
                op.findtext(".//TriggerSetup/AutoRegisterTrigger"), "1")
            # Both modes: no creative gate. The entry apply must fire in
            # creative mode too, so the content that a departure relock left
            # un-unlocked (the Timber ProductionChain) appears on the first
            # frame instead of on the next 2 s timer tick.
            self.assertIsNone(op.find(".//SubTriggers"))

    def test_apply_lua_splits_content_into_progression_always_and_forced(self):
        emission = self.plan()
        apply = emission.outputs["data/script/sbr_apply.lua"]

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
        self.assertEqual(progression, {int(g) for g in marudia.progression_items})
        self.assertEqual(always, {int(g) for g in marudia.always_on_entry})
        self.assertEqual(forced, {int(g) for g in marudia.forced_content})
        self.assertEqual(len(progression), 22)
        self.assertEqual(len(always), 19)
        self.assertEqual(len(forced), 65)
        # The nineteen entry-baseline GUIDs are emitted verbatim.
        self.assertEqual(always, {
            2001202102, 2001202104, 2001202136, 2001202140,
            2001202141, 2001202142, 2001202143, 2001202144,
            2001202145, 2001202146, 2001202149, 2001202150,
            2001202152, 2001202153, 2001202154, 2001202155,
            2001202156, 2001202171, 2001202172})
        # The split is exact: pairwise disjoint, union is content_items.
        self.assertFalse(progression & always)
        self.assertFalse(progression & forced)
        self.assertFalse(always & forced)
        self.assertEqual(
            progression | always | forced,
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
        apply = self.plan().outputs["data/script/sbr_apply.lua"]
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
        self.assertEqual(total, 58)
        # Iximil's Big Harbour (2001204189) is a tier-2 row at 200 Milpero.
        self.assertIn((2001204189, 2001204010, 200), got)
        # The Vanigar Residence is not SBR progression; it must not be caught up.
        self.assertNotIn("{ item = 2001202106,", block)

    def test_apply_contains_the_catchup_pass(self):
        apply = self.plan().outputs["data/script/sbr_apply.lua"]
        self.assertIn("Catch-up.", apply)
        self.assertIn("local function population_count(level)", apply)
        self.assertIn("catchup=", apply)
        self.assertIn("catchup_src=", apply)
        self.assertIn("ts.Unlock.SetUnlockNet, row.item", apply)
        # Every candidate getter is pcall-wrapped and the order is explicit.
        for candidate in ('"area"', '"areapop"', '"areamanager"',
                          '"globalarea"', '"economy"', '"selection"'):
            self.assertIn(candidate, apply)
        # The trigger uses the global participant counter, so the session-total
        # getter is tried before the per-island fallbacks.
        self.assertLess(apply.index('"economy"'), apply.index('"area"'))
        # The catch-up must sit inside the normal branch, never the creative one.
        normal = apply.split('if mode == "normal" then', 1)[1].split(
            "\nelse\n", 1)[0]
        self.assertIn("catchup_src", normal)
        self.assertIn("SetUnlockNet, row.item", normal)
        creative = apply.split('if mode == "normal" then', 1)[1].split(
            "\nelse\n", 1)[1]
        self.assertNotIn("catchup_src = cached.source", creative)

    def test_apply_clears_a_stale_marker_on_a_new_process(self):
        apply = self.plan().outputs["data/script/sbr_apply.lua"]
        self.assertIn('local PULSE = "logs/sbr_apply.pulse"', apply)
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
        apply = self.plan().outputs["data/script/sbr_apply.lua"]
        # Declared as its own table and self-checked.
        self.assertIn("local ALWAYS_ON_ENTRY = {", apply)
        self.assertIn("local always_items = ALWAYS_ON_ENTRY[sid_num]", apply)
        self.assertIn("local always_count = always_items and #always_items or 0", apply)
        self.assertIn(
            "or (expected_always and always_count < expected_always) then",
            apply)
        # Normal mode unlocks it directly, the same path as forced content.
        normal = apply.split('if mode == "normal" then', 1)[1].split(
            "\nelse\n", 1)[0]
        self.assertIn("pcall(ts.Unlock.SetUnlockNet, always_items[i])", normal)
        # The apply log reports the three counts separately.
        self.assertIn('"always=" .. tostring(always_count)', apply)
        self.assertIn('"forced=" .. tostring(forced_count)', apply)

    def test_restore_scripts_relock_the_content_union(self):
        emission = self.plan()
        expected = set()
        for session in self.policy.sessions:
            expected |= set(session.content_items)
        for name in ("sbr_restore.lua", "sbr_restore_creative.lua"):
            text = emission.outputs[f"data/script/{name}"]
            block = text.split("local CONTENT_ITEMS = {", 1)[1].split("}", 1)[0]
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

    def test_machinery_allocation_outside_the_block_is_still_refused(self):
        registry, policy = fresh_policy()
        # A machinery key pinned inside Marudia's session band is still a block
        # violation: the two pools never cross.
        registry["guid_library"]["allocations"]["generic_restore"] = str(
            MARUDIA_APPLY_GUID)
        with self.assertRaises(emit.EmitError):
            emit.plan_emission(registry, policy, vanilla_guids=set())

    def test_two_emissions_are_byte_identical(self):
        first = self.plan().outputs
        second = self.plan().outputs
        self.assertEqual(sorted(first), sorted(second))
        for rel in first:
            self.assertEqual(first[rel], second[rel], rel)

    def test_out_of_block_allocation_is_refused(self):
        registry, policy = fresh_policy()
        library = registry["guid_library"]
        # 2001229950 is Streets Unified's first GUID: inside the shared pool
        # but below SBR's share, so the block check refuses it.
        library["allocations"]["settle_restore_creative"] = "2001229950"
        with self.assertRaises(emit.EmitError):
            emit.plan_emission(registry, policy, vanilla_guids=set())

    def test_allocation_at_or_below_streets_reserve_is_refused(self):
        registry, policy = fresh_policy()
        library = registry["guid_library"]
        # 2001229959 is the last GUID reserved for Streets Unified. SBR must
        # never allocate it, and the block now starts at 2001229960.
        library["allocations"]["settle_restore_creative"] = "2001229959"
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
        apply = self.plan().outputs["data/script/sbr_apply.lua"]
        self.assertIn('local APPLY_MARKER = "logs/sbr_apply.restore"', apply)
        check = ('if mode == "normal" and marker_valid('
                 "APPLY_MARKER, sig, MARKER_AGE) then return end")
        self.assertIn(check, apply)
        # The hit returns before the ALWAYS_UNLOCKED loop and before any work.
        self.assertLess(
            apply.index(check), apply.index("for i = 1, #ALWAYS_UNLOCKED do"))
        # A hit is silent: no log call between the check and the loop.
        self.assertNotIn(
            "gate_log",
            apply[apply.index(check):apply.index(
                "for i = 1, #ALWAYS_UNLOCKED do")])
        # Exactly one apply log line, and the marker only after every item is
        # resolved (unlocked or deliberately left locked with no trigger).
        self.assertEqual(apply.count('gate_log(sid, "apply"'), 1)
        self.assertIn(
            'if mode == "normal" and catchup_missing == 0\n'
            "        and okc + no_trigger == total and #fails == no_trigger then",
            apply)
        self.assertIn("marker_write(APPLY_MARKER, sig, now)", apply)

    def test_apply_marker_is_guarded_by_normal_mode(self):
        apply = self.plan().outputs["data/script/sbr_apply.lua"]
        # The early return and the marker write both require normal mode.
        self.assertIn(
            'if mode == "normal" and marker_valid(APPLY_MARKER, sig, MARKER_AGE) then return end',
            apply)
        self.assertIn(
            'if mode == "normal" and catchup_missing == 0\n'
            "        and okc + no_trigger == total and #fails == no_trigger then",
            apply)
        # There is no unguarded early return: creative re-applies on every 2 s
        # re-fire, and an unknown mode defers without latching.
        self.assertNotIn(
            "if marker_valid(APPLY_MARKER, sig, MARKER_AGE) then return end",
            apply)
        # The creative branch still force-unlocks every session item and the
        # hide-set relock still runs last, so a creative re-fire re-applies.
        self.assertIn("pcall(ts.Unlock.SetUnlockNet, items[i])", apply)
        self.assertIn("-- Relock the hide set last, as today.", apply)

    def test_apply_marker_signature_covers_session_count_and_mode(self):
        apply = self.plan().outputs["data/script/sbr_apply.lua"]
        self.assertIn(
            'local sig = tostring(sid_num) .. "|" .. tostring(total) .. "|" .. mode',
            apply)
        # A marker left by another participant must not suppress this entry.
        self.assertIn('.. "|" .. participant_key()', apply)
        self.assertIn('"participant=" .. participant_label()', apply)

    def test_participant_accessor_tries_both_bindings_and_logs_the_source(self):
        apply = self.plan().outputs["data/script/sbr_apply.lua"]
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
        for name in ("sbr_restore.lua", "sbr_restore_creative.lua"):
            text = emission.outputs[f"data/script/{name}"]
            self.assertIn("local SIG = marker_sig_of(#ITEMS)", text, name)
            self.assertIn(
                'return IDENT .. "|" .. tostring(count) .. "|" .. participant_key()',
                text, name)

    def test_catchup_prefers_max_reached_and_retries_a_failed_read(self):
        apply = self.plan().outputs["data/script/sbr_apply.lua"]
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
        self.assertIn("catchup_missing = missing_levels", apply)
        self.assertIn('"catchup_missing=" .. tostring(catchup_missing)', apply)

    def test_unknown_mode_defers_grants_and_does_not_latch(self):
        apply = self.plan().outputs["data/script/sbr_apply.lua"]
        unknown = apply.split('elseif mode == "creative" then', 1)[1].split(
            "\nelse\n", 1)[1].split("-- Relock the hide set last", 1)[0]
        self.assertIn('deferred = "creative_unknown"', unknown)
        self.assertNotIn("SetUnlockNet", unknown)
        self.assertNotIn("ALWAYS_UNLOCKED", unknown)
        self.assertIn('"deferred=" .. tostring(deferred or "none")', apply)
        # No marker is written outside normal mode, so the next tick retries.
        self.assertIn('if mode == "normal" and catchup_missing == 0', apply)

    def test_restore_scripts_clear_the_apply_marker_only_on_departure(self):
        emission = self.plan()
        for name in ("sbr_restore.lua", "sbr_restore_creative.lua"):
            text = emission.outputs[f"data/script/{name}"]
            self.assertIn(
                'local APPLY_MARKER = "logs/sbr_apply.restore"', text, name)
            # Exactly one clear, below the hide branch: the 2 s hide re-fire
            # inside the session must not invalidate the apply marker, or the
            # apply script redoes its full pass every tick.
            self.assertEqual(
                text.count("marker_remove(APPLY_MARKER)"), 1, name)
            remove_at = text.index("marker_remove(APPLY_MARKER)")
            hide_at = text.index("if hide_items then")
            marker_check_at = text.index(
                "if marker_valid(MARKER, SIG, MARKER_AGE) then")
            self.assertGreater(remove_at, hide_at, name)
            self.assertLess(remove_at, marker_check_at, name)
            # The hide branch itself takes no apply-marker action.
            hide_branch = text[hide_at:remove_at]
            self.assertNotIn("marker_remove(APPLY_MARKER)", hide_branch, name)

    # -- settled/no-work re-fire is silent ------------------------------------

    def test_settled_no_work_path_is_silent(self):
        # When a valid restore marker exists the script returns early: the
        # re-fire takes no action. It must not log (it used to emit a
        # branch=settle line once per 60 s dedupe window while the player sat in
        # a steady session). The pass that actually does work must still log.
        emission = self.plan()
        work_log = {
            "sbr_restore.lua": 'gate_log(sid, "restore", via_for(sid_num)',
            "sbr_restore_creative.lua": 'gate_log(sid, "creative", via_for(sid_num)',
        }
        marker = "if marker_valid(MARKER, SIG, MARKER_AGE) then"
        for name, expected in work_log.items():
            text = emission.outputs[f"data/script/{name}"]
            self.assertNotIn('gate_log(sid, "settle"', text, name)
            self.assertIn(marker, text, name)
            block = text.split(marker, 1)[1].split("return", 1)[0]
            self.assertNotIn("gate_log", block, name)
            # The work path still logs, so only the no-op line was removed.
            self.assertIn(expected, text, name)

    # -- 3.6: replay progression, force only forced content -------------------

    def test_apply_registers_each_progression_trigger_once(self):
        apply = self.plan().outputs["data/script/sbr_apply.lua"]
        self.assertIn(
            "pcall(ts.ToolOneDataHelper.GetUnlockTriggerForAsset, g)", apply)
        self.assertIn("local triggers = {}", apply)
        self.assertIn("triggers[tt] = true", apply)
        self.assertIn("for t in pairs(triggers) do", apply)
        # The registration call appears exactly once, inside the dedupe loop.
        self.assertEqual(
            apply.count("RegisterTriggerForCurrentParticipant"), 1)
        self.assertIn(
            "pcall(ts.Conditions.RegisterTriggerForCurrentParticipant, t)",
            apply)

    def test_apply_does_not_force_unlock_a_progression_item_without_a_trigger(self):
        apply = self.plan().outputs["data/script/sbr_apply.lua"]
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
        apply = self.plan().outputs["data/script/sbr_apply.lua"]
        self.assertIn("GetIsCreativeMode", apply)
        self.assertIn('mode = creative and "creative" or "normal"', apply)
        self.assertIn('mode = "unknown"', apply)
        creative = apply.split("\nelse\n", 1)[1].split(
            "-- Relock the hide set last", 1)[0]
        self.assertIn("items[#items + 1] = progression_items[i]", creative)
        self.assertIn("items[#items + 1] = always_items[i]", creative)
        self.assertIn("items[#items + 1] = forced_items[i]", creative)
        self.assertIn("pcall(ts.Unlock.SetUnlockNet, items[i])", creative)
        # The log reports true/false/unknown, not the internal mode word.
        self.assertIn('"creative=" .. creative_log', apply)
        self.assertIn("creative_log = tostring(creative)", apply)
        self.assertIn('creative_log = "unknown"', apply)

    # -- 1.5: runtime self-check ---------------------------------------------

    def test_apply_self_check_refuses_a_short_fragment(self):
        apply = self.plan().outputs["data/script/sbr_apply.lua"]
        self.assertIn("local EXPECTED_HIDE_MIN = {", apply)
        self.assertIn("local EXPECTED_PROGRESSION = {", apply)
        self.assertIn("local EXPECTED_ALWAYS = {", apply)
        self.assertIn("[2001202000] = 972,", apply)
        self.assertIn("[2001202000] = 22,", apply)
        self.assertIn("[2001202000] = 19,", apply)
        self.assertIn("[2001204000] = 937,", apply)
        self.assertIn("[2001204000] = 36,", apply)
        self.assertIn("[2001204000] = 14,", apply)
        self.assertIn('gate_log(sid, "BAD-FRAGMENT", "selfcheck"', apply)
        # The check runs before the marker check and before any unlock call.
        bad = apply.index('gate_log(sid, "BAD-FRAGMENT"')
        self.assertLess(bad, apply.index(
            'if mode == "normal" and marker_valid('
            "APPLY_MARKER, sig, MARKER_AGE) then return end"))
        self.assertLess(bad, apply.index("for i = 1, #ALWAYS_UNLOCKED do"))
        # ... and returns without falling through to locking or unlocking.
        self.assertIn("    return\nend", apply[bad:bad + 400])

    # -- 1.6: startup line ----------------------------------------------------

    def test_every_script_logs_one_startup_line(self):
        emission = self.plan()
        for name in ("sbr_apply.lua", "sbr_restore.lua",
                     "sbr_restore_creative.lua"):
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
        for name in ("sbr_apply.lua", "sbr_restore.lua",
                     "sbr_restore_creative.lua"):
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
        for name in ("sbr_restore.lua", "sbr_restore_creative.lua"):
            text = emission.outputs[f"data/script/{name}"]
            self.assertIn('"skipped=" .. tostring(never_skipped)', text, name)

    # -- never_unlock: AI-only New Horizons chains ----------------------------
    # Canned Food Chain AI (2100118243, Old World Moderate) and Burrito Chain
    # AI (2100118246, New World Colony01) exist for the AI participants only.
    # The relock is participant-scoped, so it never touches an AI company.

    def never_block(self, text):
        block = text.split("local NEVER_UNLOCK = {", 1)[1].split("}", 1)[0]
        return {int(tok) for tok in re.findall(r"\b\d+\b", block)}

    def test_both_ai_chains_are_in_the_emitted_never_unlock_list(self):
        emission = self.plan()
        for name in ("sbr_restore.lua", "sbr_restore_creative.lua"):
            text = emission.outputs[f"data/script/{name}"]
            self.assertIn("local NEVER_UNLOCK = {", text, name)
            self.assertEqual(
                self.never_block(text), {2100118243, 2100118246}, name)

    def test_a_region_without_an_emitted_session_still_reaches_never_unlock(self):
        # Only Marudia (Colony01) is emitted; the Old World Moderate tier has
        # no real session. Its never-unlock item must still reach both restore
        # scripts, because the restore runs in the Old World too.
        emission = self.plan()
        self.assertEqual({s.region for s in self.real}, {"Colony01"})
        for name in ("sbr_restore.lua", "sbr_restore_creative.lua"):
            text = emission.outputs[f"data/script/{name}"]
            self.assertIn(2100118243, self.never_block(text), name)

    def test_burrito_chain_is_still_in_items_and_the_hide_set(self):
        emission = self.plan()
        for name in ("sbr_restore.lua", "sbr_restore_creative.lua",
                     "sbr_apply.lua"):
            text = emission.outputs[f"data/script/{name}"]
            hide = text.split("local HIDE_SETS = {", 1)[1].split(
                "\nlocal ", 1)[0]
            marudia = hide.split("[2001202000] = {", 1)[1].split("},", 1)[0]
            carried = {int(tok) for tok in re.findall(r"\b\d+\b", marudia)}
            self.assertIn(2100118246, carried, name)
        restore = emission.outputs["data/script/sbr_restore.lua"]
        items = restore.split("local ITEMS = {", 1)[1].split("}", 1)[0]
        self.assertIn(
            2100118246, {int(tok) for tok in re.findall(r"\b\d+\b", items)})

    def test_restore_skips_the_burrito_trigger_and_relocks_it(self):
        restore = self.plan().outputs["data/script/sbr_restore.lua"]
        # Trigger collection is guarded, so the chain's own trigger is never
        # collected or registered for the player.
        self.assertIn("if not never[ITEMS[i]] then", restore)
        self.assertIn(
            "        local ok, t = pcall("
            "ts.ToolOneDataHelper.GetUnlockTriggerForAsset, ITEMS[i])", restore)
        # The action pass skips the item entirely rather than force-unlocking
        # it when it has no trigger.
        self.assertIn("    if never[g] then", restore)
        self.assertIn("        never_skipped = never_skipped + 1", restore)
        # After the item pass it is relocked for the current participant.
        self.assertIn(
            "pcall(ts.Unlock.SetRelockNet, NEVER_UNLOCK[i])", restore)
        self.assertLess(
            restore.index("for i = 1, #ITEMS do\n    local g = ITEMS[i]"),
            restore.index(
                "for i = 1, #NEVER_UNLOCK do\n"
                "    local ok, err = pcall(ts.Unlock.SetRelockNet"))
        # The marker still lets a fully successful restore settle; skipped
        # never-unlock entries are not counted as failures.
        self.assertIn(
            "if okc + never_skipped == #ITEMS and #fails == 0 then", restore)

    def test_creative_restore_does_not_unlock_the_burrito_chain(self):
        creative = self.plan().outputs["data/script/sbr_restore_creative.lua"]
        self.assertIn("    if never[g] then", creative)
        self.assertIn("        never_skipped = never_skipped + 1", creative)
        # The direct-unlock call takes the per-item local, so it sits in the
        # else branch behind the never-unlock guard.
        loop = creative.split("local okc = 0", 1)[1].split(
            "-- Never-unlock items stay locked", 1)[0]
        self.assertIn(
            "        if ok then okc = okc + 1 else note_fail(g, err) end", loop)
        self.assertIn("pcall(ts.Unlock.SetUnlockNet, g)", loop)
        self.assertNotIn("pcall(ts.Unlock.SetUnlockNet, ITEMS[i])", loop)
        self.assertIn(
            "pcall(ts.Unlock.SetRelockNet, NEVER_UNLOCK[i])", creative)
        self.assertIn(
            "if okc + never_skipped == #ITEMS and #fails == 0 then", creative)

    def test_apply_still_relocks_the_burrito_chain_without_a_second_path(self):
        apply = self.plan().outputs["data/script/sbr_apply.lua"]
        # The item is relocked through the ordinary hide set, exactly once.
        hide = apply.split("local HIDE_SETS = {", 1)[1].split(
            "\nlocal ", 1)[0]
        marudia = hide.split("[2001202000] = {", 1)[1].split("},", 1)[0]
        self.assertIn(
            2100118246, {int(tok) for tok in re.findall(r"\b\d+\b", marudia)})
        self.assertIn("pcall(ts.Unlock.SetRelockNet, hide_items[i])", apply)
        # No never_unlock machinery is added to the apply path.
        self.assertNotIn("NEVER_UNLOCK", apply)
        self.assertNotIn("never_skipped", apply)


if __name__ == "__main__":
    unittest.main()
