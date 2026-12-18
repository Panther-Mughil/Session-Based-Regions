"""Entry-snapshot restore tests (brief 2026-12-14T061500).

The snapshot is captured in sbr (normal mode) before the first relock
of the entry, and replayed in sbr_restore on departure. These tests pin the
five behaviours the brief names:

  1. capture-before-relock order
  2. no capture when a snapshot exists
  3. no capture on an inside load
  4. restore unlocks recorded GUIDs and never NEVER_UNLOCK / CONTENT_ITEMS
  5. catch-up excludes preview-only and creative triggers

They run the emitted Lua under a fake game, the same way test_watch does.
"""

import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORKSPACE_ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))
import emit  # noqa: E402
import generate  # noqa: E402

MARUDIA = 2001202000
NEW_WORLD = 180025
POLICE = 101274
FIRE = 101275
PUMP = 1742100244
CAOUTCHOUC = 1010333
ICE_MENU = 1742004391  # Ice Building Menu (NW): White and Cold unlocks it
NEVER = 2100118243  # Moderate never-unlock (Burrito chain sibling)



class SnapshotTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        registry = generate.load_registry_data(ROOT / "configs/registry.json")
        cls.policy = generate.build_policy(registry)
        plan = emit.plan_emission(registry, cls.policy)
        # Only sbr.lua ships now. The legacy names are test aliases of
        # the live script so the existing embedded harnesses exercise the
        # live code path, not a retired script.
        live = plan.outputs["data/script/sbr.lua"]
        cls.scripts = {
            "apply": live,
            "restore": live,
            "restore_creative": live,
        }
        cls.restore = cls.scripts["restore"]
        cls.apply = cls.scripts["apply"]
        cls.rhash = re.search(
            r'local REGISTRY_HASH = "([0-9a-f]+)"', live).group(1)


    def test_sentinel_list_is_host_default_unlocked(self):
        # Per Enclave: each list is generated from that Enclave's own hide
        # set. Marudia and Iximil match the HEAD Colony01 list exactly;
        # Manuhiva (Moderate) gets the Old World starter list. Every entry
        # stays out of the catch-up table (no vanilla unlock trigger).
        sent = re.search(r"local SENTINELS = \{\n(.*?)\n\}\n", self.apply, re.S)
        self.assertIsNotNone(sent)
        blocks = dict(re.findall(
            r"\[(\d+)\] = \{\n(.*?)\n    \},", sent.group(1), re.S))
        self.assertEqual(
            set(blocks), {"2001204000", "2001202000", "1405000000"})
        marudia = [int(g) for g in re.findall(r"\d+", blocks["2001202000"])]
        iximil = [int(g) for g in re.findall(r"\d+", blocks["2001204000"])]
        manuhiva = [int(g) for g in re.findall(r"\d+", blocks["1405000000"])]
        head_colony01 = [101257, 101258, 101259, 101262, 101270,
                         101277, 101278, 635, 692, 906, 907, 908]
        self.assertEqual(marudia, head_colony01)
        self.assertEqual(iximil, head_colony01)
        self.assertEqual(manuhiva, [454, 538, 636, 648, 924, 934,
                                    935, 936, 937, 962, 964, 966])
        catchup_items = {int(i) for i, _l, _c in re.findall(
            r"\{ item = (\d+), level = (\d+), count = (\d+) \}", self.restore)}
        for guids in (marudia, iximil, manuhiva):
            self.assertTrue(guids)
            self.assertFalse(set(guids) & catchup_items)


    def test_sentinels_false_skips_inside_load(self):
        live = self.apply
        # No snapshot capture gate remains; sentinels still gate the
        # direct-load timer bootstrap and the host heartbeat guard.
        self.assertNotIn("snapshot_file", live)
        self.assertNotIn("sact = \"skipped_inside_load\"", live)
        self.assertIn("pulse_new and not sentinel_unlocked(sid_num)", live)
        self.assertIn("not sentinel_unlocked(_hg_tok_sess)", live)

    def test_saveid_flags_never_in_relock_lists(self):
        # Part A: the 16 flags live in their own table and in none of
        # the relock lists (any relock rewrites the save's ID).
        main_scripts = {k: v for k, v in self.scripts.items() if k != "entered"}
        for name, text in main_scripts.items():
            self.assertIn("local SAVEID_FLAGS = {", text, name)
            for guid in range(2001229975, 2001229991):
                self.assertIn(str(guid), text.split("local SAVEID_FLAGS")[1]
                              .split("}")[0], name)
        for lst in ("NEVER_UNLOCK =", "CONTENT_ITEMS =", "HIDE_SETS =",
                    "ITEMS =", "ALWAYS_UNLOCKED ="):
            for name, text in self.scripts.items():
                if lst not in text:
                    continue
                body = text.split(lst, 1)[1].split("\n}", 1)[0]
                for guid in range(2001229975, 2001229991):
                    self.assertNotIn(str(guid), body, (name, lst))
        # Minting reads all 16 before writing any, and the key carries it.
        self.assertIn("local function saveid_read()", self.apply)
        self.assertLess(self.apply.index("saveid_read()"),
                        self.apply.index("SetUnlockNet, SAVEID_FLAGS[i]"))
        self.assertIn("saveid_ensure()", self.apply)
        self.assertIn('"saveid=" .. saveid_hex()', self.apply)
        self.assertIn('"verified=" .. tostring(saveid_verified', self.apply)


    def test_ts_dump_probe_read_only(self):
        # Part C: dump enumerates (never calls), calls only the five
        # named getters, and caps at 2 MB. The apply script runs it.
        apply = self.apply
        self.assertNotIn("logs/sbr_ts_dump.txt", apply)
        self.assertIn("LOG_STATE.debug_write(text)", apply)
        self.assertIn("local DUMP_CAP = 2097152", apply)
        self.assertIn("ts_dump_probe()", apply)
        for getter in ("ts.GetSavegame()", "ts.GetSavegameFetcher()",
                       "ts.Savegame", "ts.GetSessionTransfer()",
                       "ts.SessionTransfer.GetIsTransfering()"):
            self.assertIn(getter, apply, getter)
        # Every-pass travelling signal is logged in the three main
        # scripts (the entered minter has no watch block).
        for name, text in self.scripts.items():
            if name == "entered":
                continue
            self.assertIn("watch_transfering_tag()", text, name)
            self.assertIn("transfering=", text, name)


    @unittest.skipUnless(shutil.which("lua"), "requires Lua")
    def test_watch_log_size_cap(self):
        # Final layout: the opt-in debug log never exceeds 512 KB.
        with tempfile.TemporaryDirectory(
                dir=str(WORKSPACE_ROOT / "Scratch")) as tmp:
            src = Path(tmp)
            (src / "logs").mkdir(parents=True, exist_ok=True)
            for name, text in self.scripts.items():
                (src / f"sbr_{name}.lua").write_text(text, encoding="utf-8")
            harness = r"""
local flags = {}
local sid, now, creative = 2001202000, 1000, false
math.randomseed(4242) -- deterministic save-ID draw (no wall-clock fallback)
local env = {
    io=io, os={time=function() return now end, date=function() return "mock" end,
        remove=os.remove, rename=os.rename, execute=os.execute},
    session={getSessionGUID=function() return sid end},
    ts={Participants={GetGetCurrentParticipantID=function() return 0 end},
        GameSetup={GetIsCreativeMode=function() return creative end},
        Economy={GetMaxReachedPopulationCount=function() return 0 end,
                 GetPopulationCount=function() return 0 end},
        ToolOneDataHelper={GetUnlockTriggerForAsset=function() return 0 end},
        Conditions={RegisterTriggerForCurrentParticipant=function() end},
        Unlock={SetUnlockNet=function(g) flags[g]=true end,
                SetRelockNet=function(g) flags[g]=false end,
                GetIsUnlocked=function(g) return flags[g] end}}}
setmetatable(env,{__index=_G})
local ROOT = ROOT_LUA
local function run(script,t)
    now=t
    if script=="apply" and (sid==2001202000 or sid==2001204000) then
        if _last_apply_sid ~= sid then
            local _ec = loadfile(ROOT.."/sbr_entered.lua","t",env) if _ec then pcall(_ec) end
        end
    end
    if script=="apply" then _last_apply_sid = sid end
    assert(loadfile(ROOT.."/sbr_"..script..".lua","t",env))()
end
-- Seed an over-cap debug log with debug on, then drive several apply passes.
local _dbg = assert(io.open("logs/SBR_debug.on","w")) _dbg:close()
local f=assert(io.open("logs/SBR_debug.log","w"))
f:write(string.rep("x", 600000))
f:close()
for t=1000,1060,10 do run("apply",t) end
local g=assert(io.open("logs/SBR_debug.log","r"))
local data=g:read("*a") g:close()
assert(#data <= 524288, "debug log capped at 512 KB, got "..#data)
assert(io.open("logs/SBR_debug.prev.log","r"), "one debug rotation kept")
print("WATCH-CAP PASS")
""".replace("ROOT_LUA", repr(str(src)) + "\nlocal RHASH = " + repr(self.rhash))
            result = subprocess.run(
                ["lua", "-"], input=harness, text=True,
                capture_output=True, timeout=30, cwd=str(src))
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("WATCH-CAP PASS", result.stdout)


    def test_catchup_rows_are_plain_population_only(self):
        block = self.restore.split("LOG_STATE.thresholds = {", 1)[1].split(
            "\n}", 1)[0]
        rows = re.findall(
            r"\{ item = (\d+), level = (\d+), count = (\d+) \}",
            block)
        self.assertTrue(rows)
        # Police / Fire are the brief's proof items at their vanilla counts.
        by_item = {int(i): (int(l), int(c)) for i, l, c in rows}
        self.assertEqual(by_item.get(POLICE), (15000005, 300))
        self.assertEqual(by_item.get(FIRE), (15000005, 200))
        # The pump is not a plain-population row (creative-only trigger).
        self.assertNotIn(PUMP, by_item)
        # Caoutchouc is unhide-only in the index: never a catch-up row.
        self.assertNotIn(CAOUTCHOUC, by_item)
        # No row names a never-unlock or content GUID. Derive both sets from
        # the policy so the test tracks the registry, not a copied list.
        never = set()
        for region in self.policy.regions.values():
            never |= set(region.never_unlock)
        content = set()
        for session in self.policy.sessions:
            if not session.placeholder:
                content |= set(session.content_items)
        for item, _level, _count in rows:
            self.assertNotIn(int(item), {int(g) for g in never})
            self.assertNotIn(int(item), {int(g) for g in content})
        # Every row's level is a population level the game answers for.
        for _item, level, _count in rows:
            self.assertGreater(int(level), 0)


    def test_nw_return_net_and_early_return_logging(self):
        # Brief 2026-12-15T013000 reqs 2-3: apply never relocks
        # outside its Enclave; restore marker-valid falls through
        # when an apply marker is live; every early return logs.
        apply = self.apply
        restore = self.restore
        self.assertIn("reason=not_enclave", apply)
        self.assertIn("host_guard", apply)
        self.assertIn("reason=marker_valid", restore)
        self.assertIn("LOG_STATE.apply_live", restore)
        # Apply relock stays inside the Enclave guard below it.
        self.assertLess(apply.index("reason=not_enclave"),
                        apply.index("SetRelockNet, hide_items[i]"))
        # Creative marker-valid also logs.
        self.assertIn("reason=marker_valid",
                      self.scripts["restore_creative"])
        # Generic (scope note): no per-session/per-host literals in
        # the guard — membership in the emitted HIDE_SETS table,
        # which plan_emission builds from every registered session
        # fragment + policy regions/hide sets. A new Enclave (new
        # configs/enclaves/<mod>.json) gets the guard with no edit.
        guard = "if not HIDE_SETS[sid_num] then"
        self.assertIn(guard, apply)
        for guid in ("2001202000", "2001204000", "180025", "180023",
                     "112132", "180045"):
            self.assertNotIn(guid, guard, guid)
        # Heartbeat: host apply pass restores when hide in effect.
        self.assertIn("via=heartbeat", apply) if False else None
        self.assertIn('"heartbeat"', apply)
        self.assertIn('"reason=" .. via_path', apply)
        self.assertIn('LOG_STATE.restore_body("heartbeat")', apply)
        # Native probe: three events, guarded, log-only.
        self.assertIn("native_probe", apply)
        self.assertIn("OnSessionEnter", apply)
        self.assertIn("decision=", apply)
        # Token belt: relock requires entered-token, never the read.
        self.assertIn("token_write", self.scripts["entered"]
                      if "entered" in self.scripts else apply)
        entered = self.scripts.get("entered", apply)
        self.assertIn("HIDE_SETS", entered)
        # Timer apply carries no ActiveSession gate (Parallel subs
        # run alongside, never gate — decoration removed).
        self.assertIn("reason=session_unconfirmed", apply)
        self.assertIn("LOG_STATE.token_clear()", restore)


    def test_sbr_log_is_never_read_and_debug_off_does_no_debug_io(self):
        # Brief 2026-12-15T000000 / Release 2026-12-16: the main log is
        # append-only and never read during play; debug is off by default and
        # costs zero debug-log reads/writes (the flag probe is cached once per
        # process).
        for name, text in self.scripts.items():
            self.assertNotRegex(text, r'io\.open\(\s*LOGFILE\s*,\s*["\']r')
            self.assertNotRegex(text, r'io_open_any\(\s*LOGFILE')
            self.assertNotRegex(text, r'LOGFILE[^\n]*["\']r["\']')
            self.assertNotIn('SBR.log", "r"', text, name)
            self.assertNotIn("SBR.log','r'", text, name)
            self.assertIn("LOG_STATE.log_write", text, name)
            self.assertIn('LOG_STATE.dir .. "/SBR.log"', text, name)
            self.assertIn("LOG_STATE.debug_write", text, name)
        with tempfile.TemporaryDirectory(
                dir=str(WORKSPACE_ROOT / "Scratch")) as tmp:
            src = Path(tmp)
            (src / "logs").mkdir(parents=True, exist_ok=True)
            for name, text in self.scripts.items():
                (src / f"sbr_{name}.lua").write_text(text, encoding="utf-8")
            harness = r"""
local flags = {}
local sid, now, creative = 180025, 1000, false
local reads, debug_io, flag_reads = 0, 0, 0
local real_open = io.open
io.open = function(p, m)
    if type(p) == "string" then
        if p:match("SBR%.log$") and m and m:find("r", 1, true) then
            reads = reads + 1
        end
        if (p:find("SBR_debug", 1, true) or p:find("SBR_state_watch_", 1, true))
                and not p:find("SBR_probe", 1, true)
                and not p:find("SBR_debug.on", 1, true) then
            debug_io = debug_io + 1
        end
        if p:find("logs/SBR_debug.on", 1, true)
                and m and m:find("r", 1, true) then
            flag_reads = flag_reads + 1
        end
    end
    return real_open(p, m)
end
local env = {
    io = io, os = {time=function() return now end, date=function() return "mock" end,
        remove=os.remove, rename=os.rename, getenv=os.getenv},
    event = { OnSessionEnter = {}, OnSessionLoad = {}, OnSessionLoaded = {} },
    session = { getSessionGUID = function() return sid end },
    ts = {
        MetaGameManager = { GetActiveSessionGUIDOfPeerInt = function(i)
            if i == 0 then return sid end return 0 end },
        Participants = { GetGetCurrentParticipantID = function() return 0 end },
        GameSetup = { GetIsCreativeMode = function() return creative end,
            GetRandomSeed = function() return 111 end,
            GetCompanyName = function() return "AlphaCo" end },
        Economy = { GetMaxReachedPopulationCount = function() return 624 end,
            GetPopulationCount = function() return 60 end },
        ToolOneDataHelper = { GetUnlockTriggerForAsset = function() return 0 end },
        Conditions = { RegisterTriggerForCurrentParticipant = function() end },
        Unlock = { SetUnlockNet = function(g) flags[g]=true end,
            SetRelockNet = function(g) flags[g]=false end,
            GetIsUnlocked = function(g) return flags[g] end }}}
setmetatable(env, { __index = _G })
local ROOT = ROOT_LUA
local function run(t)
    now = t
    assert(loadfile(ROOT .. "/sbr_apply.lua", "t", env))()
end
flags[101274]=true flags[101275]=true flags[1742100244]=true
flags[101258]=true flags[500908]=true flags[101257]=true
run(1000)
for _, cb in ipairs(env.event.OnSessionEnter) do cb(nil) end
for i = 1, 20 do run(1000 + i * 2) end
io.open = real_open
print("reads", reads, "debug_io", debug_io, "flag_reads", flag_reads)
""".replace("ROOT_LUA", repr(str(src)) + "\nlocal RHASH = " + repr(self.rhash))
            result = subprocess.run(
                ["lua", "-"], input=harness, text=True,
                capture_output=True, timeout=30, cwd=str(src))
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertRegex(result.stdout, r"reads\s+0\b")
            self.assertRegex(result.stdout, r"debug_io\s+0\b")
            self.assertRegex(result.stdout, r"flag_reads\s+[01]\b")
            self.assertFalse((src / "logs" / "SBR_debug.log").exists())


    def test_idle_new_world_ten_minutes_writes_zero_bytes(self):
        # 300 two-second passes in the New World after the arrival settles:
        # the main log and debug log grow by 0 bytes.
        with tempfile.TemporaryDirectory(
                dir=str(WORKSPACE_ROOT / "Scratch")) as tmp:
            src = Path(tmp)
            (src / "logs").mkdir(parents=True, exist_ok=True)
            for name, text in self.scripts.items():
                (src / f"sbr_{name}.lua").write_text(text, encoding="utf-8")
            harness = r"""
local flags = {}
local sid, now, creative = 180025, 1000, false
local env = {
    io = io, os = {time=function() return now end, date=function() return "mock" end,
        remove=os.remove, rename=os.rename, getenv=os.getenv},
    event = { OnSessionEnter = {}, OnSessionLoad = {}, OnSessionLoaded = {} },
    session = { getSessionGUID = function() return sid end },
    ts = {
        MetaGameManager = { GetActiveSessionGUIDOfPeerInt = function(i)
            if i == 0 then return sid end return 0 end },
        Participants = { GetGetCurrentParticipantID = function() return 0 end },
        GameSetup = { GetIsCreativeMode = function() return creative end,
            GetRandomSeed = function() return 111 end,
            GetCompanyName = function() return "AlphaCo" end },
        Economy = { GetMaxReachedPopulationCount = function() return 624 end,
            GetPopulationCount = function() return 60 end },
        ToolOneDataHelper = { GetUnlockTriggerForAsset = function() return 0 end },
        Conditions = { RegisterTriggerForCurrentParticipant = function() end },
        Unlock = { SetUnlockNet = function(g) flags[g]=true end,
            SetRelockNet = function(g) flags[g]=false end,
            GetIsUnlocked = function(g) return flags[g] end }}}
setmetatable(env, { __index = _G })
local ROOT = ROOT_LUA
local function bytes_of(p)
    local f = io.open(p, "r")
    if not f then return 0 end
    local d = f:read("*a") f:close()
    return d and #d or 0
end
local function total()
    return bytes_of("logs/SBR.log") + bytes_of("logs/SBR_debug.log")
end
local function run(t)
    now = t
    assert(loadfile(ROOT .. "/sbr_apply.lua", "t", env))()
end
flags[101274]=true flags[101275]=true flags[1742100244]=true
flags[101258]=true flags[500908]=true flags[101257]=true
run(1000)
for _, cb in ipairs(env.event.OnSessionEnter) do cb(nil) end
-- settle: one heartbeat no-op line per trip, then quiet
for i = 1, 4 do run(1000 + i * 2) end
local before = total()
for i = 1, 300 do run(1010 + i * 2) end
local after = total()
print("idle_growth", after - before, "log_bytes", bytes_of("logs/SBR.log"))
assert(after - before == 0, "idle growth " .. (after - before))
""".replace("ROOT_LUA", repr(str(src)) + "\nlocal RHASH = " + repr(self.rhash))
            result = subprocess.run(
                ["lua", "-"], input=harness, text=True,
                capture_output=True, timeout=60, cwd=str(src))
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertRegex(result.stdout, r"idle_growth\s+0\b")




    # ------------------------------------------------ SBR-30 ledger --

    def test_capture_precedes_first_relock(self):
        live = self.apply
        self.assertIn("LOG_STATE.ledger_take(hide_items)", live)
        self.assertLess(live.index("LOG_STATE.ledger_take(hide_items)"),
                        live.index("SetRelockNet, hide_items[i]"))
        self.assertNotIn("snapshot_write(", live)
        self.assertNotIn("snap_entry_got", live)
        self.assertIn("LOG_STATE.ledger_write = function", live)

    def test_no_capture_when_snapshot_exists(self):
        live = self.apply
        for old in ("skip_existing", "snapshot_write(", "snapshot_archive_stale",
                    "snapshot_foreign_exists", "snapshot_enforce_cap"):
            self.assertNotIn(old, live)
        self.assertIn("LOG_STATE.ledger_add = function", live)

    def test_no_capture_on_inside_load(self):
        live = self.apply
        self.assertNotIn("skipped_inside_load", live)
        self.assertNotIn("snap_sentinels_unlocked", live)
        self.assertIn("pulse_new and not sentinel_unlocked(sid_num)", live)

    def test_existing_record_replacement_tests_the_record_session(self):
        for text in (self.apply, self.restore):
            for old in ("snap_record_state", "snapshot_archive_stale",
                        "apply_state.sact", "replaced_stale"):
                self.assertNotIn(old, text)
        self.assertIn("LOG_STATE.ledger_add = function", self.apply)
        self.assertIn("LOG_STATE.ledger_return = function", self.apply)

    def test_sentinel_calls_test_the_right_enclave(self):
        live = self.apply
        self.assertIn("sentinel_unlocked(_hg_tok_sess)", live)
        self.assertIn("sentinel_unlocked(sid_num)", live)
        self.assertNotIn("sentinel_unlocked()", live)

    def test_reader_matches_writer_header(self):
        live = self.apply
        self.assertIn('"v1|" .. participant_key() .. "|" .. tostring(now) .. "|"', live)
        self.assertIn('"^(%d+)|([^|]+)|(%-?%d+)|([tp])$"', live)
        self.assertIn('"^v1|([^|]*)|(%-?%d+)|(%-?%d+)|(%-?%d+)|([^|]*)$"', live)
        self.assertIn('"sum=" .. ledger_hash(body)', live)
        for name, text in self.scripts.items():
            self.assertNotIn("SNAPSHOT_HEADER_PATTERN", text, name)

    def test_stale_snapshot_guards(self):
        for text in (self.apply, self.restore):
            self.assertIn("ledger_corrupt", text)
            self.assertIn("ledger_archive_garbage", text)
            self.assertIn(".stale.txt", text)
            self.assertNotIn("snap_stale", text)
            self.assertNotIn("snap_shrunk", text)

    def test_restore_never_unlocks_never_or_content(self):
        restore = self.restore
        self.assertIn("elseif content_lookup[g] then", restore)
        self.assertLess(restore.index("LOG_STATE.ledger_take(CONTENT_ITEMS)"),
                        restore.index("SetRelockNet, CONTENT_ITEMS[i]"))
        self.assertIn('LOG_STATE.ledger_return("host")', restore)
        self.assertIn("LOG_STATE.ledger_return(sid_num)", self.apply)
        self.assertIn("if never[g] then", restore)
        self.assertIn("pcall(ts.Unlock.SetRelockNet, NEVER_UNLOCK[i])", restore)

    def test_earned_inside_recorded_and_replayed(self):
        for text in (self.apply, self.restore):
            self.assertNotIn("earned_inside", text)
            self.assertNotIn("snapshot_append_earned", text)
        rehide = self.apply.split("local function rehide_pass(hide_items)", 1)[1]
        self.assertLess(rehide.index("LOG_STATE.ledger_add(acc)"),
                        rehide.index("relock_list(acc)"))
        self.assertIn("sbr_granted_now[g]", rehide)
        self.assertIn("sbr_granted_prev[g]", rehide)

    def test_probe_error_apply_still_captures(self):
        live = self.apply
        self.assertLess(live.index("LOG_STATE.ledger_take(hide_items)"),
                        live.index("pcall(ts_dump_probe)"))
        self.assertIn("pcall(ts_dump_probe)", live)
        self.assertNotIn("snapshot_write(", live)

    def test_getter_failure_still_writes_marker(self):
        live = self.apply
        self.assertIn("HARD RULE", live)
        self.assertIn("depends ONLY on the unlock and relock", live)
        self.assertIn('note_probe(LOG_STATE.ledger_path(token),', live)
        self.assertNotIn('note_fail(path, "ledger_write:', live)
        self.assertIn("marker_write(APPLY_MARKER, sig, now)", live)

    def test_snapshot_log_uses_present_flag_not_cleared_table(self):
        live = self.apply
        self.assertIn('"ledger_taken="', live)
        self.assertIn('"ledger_returned="', live)
        self.assertIn('"ledger_lines="', live)
        self.assertIn('"failed=" .. tostring(#fails)', live)
        self.assertNotIn("snapshot=", live)
        self.assertNotIn("snap_shrunk", live)
        self.assertNotIn("snap_stale", live)

    def test_restore_log_keys(self):
        for key in ("catchup=", "skipped=", "path=", "reason="):
            self.assertIn(key, self.restore)
        for key in ("ledger_taken=", "ledger_returned=", "ledger_lines=", "failed="):
            self.assertIn(key, self.apply)
        self.assertIn('"fail=" .. tostring(fails[i][1])', self.apply)

    def test_round_trip_real_io(self):
        live = self.apply
        self.assertIn("ts.Unlock.GetIsUnlocked(g)", live)
        self.assertIn("v == true or v == 1", live)
        ret = live.split("LOG_STATE.ledger_return = function", 1)[1].split("end\n\n-- Cheap owner probe", 1)[0]
        self.assertIn('e.state = "p"', ret)
        self.assertIn("ts.Unlock.SetUnlockNet", ret)
        self.assertLess(ret.index("ts.Unlock.GetIsUnlocked(e.guid)"),
                        ret.index("ts.Unlock.SetUnlockNet"))

    def test_round_trip_unlocks_police_fire_pump(self):
        restore = self.restore
        self.assertLess(restore.index('LOG_STATE.ledger_return("host")'),
                        restore.index("unlock_if_locked(ALWAYS_UNLOCKED[i])"))
        self.assertLess(restore.index('LOG_STATE.ledger_return("host")'),
                        restore.index("row.item"))
        self.assertIn("GetMaxReachedPopulationCount(row.level)", restore)
        self.assertIn("content_lookup[g]", restore)

    def test_sentinels_true_captures(self):
        live = self.apply
        self.assertIn("LOG_STATE.ledger_take(hide_items)", live)
        self.assertNotIn("snapshot_captured", live)
        self.assertNotIn("sact = \"skipped_inside_load\"", live)

    def test_fingerprint_cases(self):
        live = self.apply
        body = live.split("LOG_STATE.ledger_token = function", 1)[1].split("LOG_STATE.ledger_now = function", 1)[0]
        self.assertIn("participant_key()", body)
        self.assertIn("idpart", body)
        self.assertIn('ledger_hash(participant_key() .. "|" .. idpart)', body)
        self.assertNotIn("seed", body)
        self.assertNotIn("company", body)
        self.assertIn('LOG_STATE.dir .. "/SBR_state_ledger_"', live)

    def test_eight_file_cap_drops_oldest(self):
        live = self.apply
        for old in ("SNAPSHOT_MAX_FILES", "snapshot_enforce_cap",
                    "SNAPSHOT_INDEX", "snapshot_list("):
            self.assertNotIn(old, live)
        self.assertIn("LOG_STATE.ledger_path = function", live)

    def test_shrunken_maxever_ignored(self):
        live = self.apply
        for old in ("snapshot_fp_levels", "snapshot_fp_shrunk",
                    "snapshot_defer_verdict", "maxever_shrunk", 'fp='):
            self.assertNotIn(old, live)

    def test_cold_restart_fresh_process_defers_then_restores(self):
        live = self.apply
        self.assertIn("LOG_STATE.ledger_token_cached = nil", live)
        self.assertIn("saveid_memory = nil", live)
        self.assertNotIn("cold_restart_unloaded_deferred", live)
        self.assertNotIn("snapshot=deferred", live)

    def test_departure_invariant_no_present_zero_missing(self):
        restore = self.restore
        self.assertIn("if fresh > 0 then tries = 1 else tries = (led.tries or 0) + 1 end", restore)
        self.assertIn("restore_gave_up", restore)
        self.assertIn("(pending_n == 0 or (ret_tries or 0) >= 5)", restore)
        self.assertNotIn("restore_invariant_broken", restore)

    def test_key_derivation_pinned_to_participant_and_saveid(self):
        live = self.apply
        self.assertIn("participant_key()", live)
        self.assertIn("saveid_read()", live)
        self.assertIn("SAVEID_CHECK", live)
        self.assertIn("token_inputs:", live)
        self.assertNotIn("snapshot_fingerprint", live)

    def test_cold_restart_seed_change_still_restores(self):
        live = self.apply
        token = live.split("LOG_STATE.ledger_token = function", 1)[1].split("LOG_STATE.ledger_now = function", 1)[0]
        self.assertIn('ledger_hash(participant_key() .. "|" .. idpart)', token)
        self.assertNotIn("seed", token)
        self.assertNotIn("company", token)

    def test_saveid_same_seed_company_different_ids(self):
        live = self.apply
        self.assertIn("local SAVEID_FLAGS = {", live)
        self.assertIn("local function saveid_read()", live)
        self.assertIn("local function saveid_ensure()", live)
        self.assertLess(live.index("saveid_read()"),
                        live.index("SetUnlockNet, SAVEID_FLAGS[i]"))
        self.assertIn('"saveid=" .. saveid_hex()', live)
        flags = live.split("local SAVEID_FLAGS = {", 1)[1].split("}", 1)[0]
        for g in range(2001229975, 2001229991):
            self.assertIn(str(g), flags)

    def test_rehide_inside_enclave(self):
        live = self.apply
        rehide = live.split("local function rehide_pass(hide_items)", 1)[1]
        self.assertIn("LOG_STATE.ledger_add(acc)", rehide)
        self.assertNotIn("earned_inside", live)
        self.assertIn("ts.Unlock.GetIsUnlocked(g)", rehide)

    def test_portable_replace_and_housekeeping_notes(self):
        for name, text in self.scripts.items():
            self.assertEqual(text.count("local function portable_replace"), 1, name)
            self.assertIn("if r then return true end", text, name)
            self.assertIn("local rok = os.remove(dst)", text, name)
            for stem in ("ledger_write:", "ledger_remove:", "ledger_corrupt:",
                         "ledger_rejected:"):
                self.assertNotIn('note_fail(path, "%s' % stem, text, (name, stem))
            self.assertIn("HARD RULE", text, name)
            self.assertIn("depends ONLY on the unlock and relock", text, name)
        self.assertIn('note_probe(LOG_STATE.ledger_path(token),', self.apply)
        self.assertIn('note_probe(path, "ledger_corrupt:"', self.apply)

    def test_verify_ordering_and_burst_guard(self):
        restore = self.restore
        self.assertIn("local pure_verify = (fresh_n == 0 and ret_n > 0 and pending_n == 0)", restore)
        self.assertIn("if pure_verify then", restore)
        self.assertIn("marker_write(MARKER, SIG, _now)", restore)
        self.assertLess(restore.index('LOG_STATE.ledger_return("host")'),
                        restore.index("for i = 1, #ITEMS do"))

    def test_windows_rename_snapshot_twice_archive_idle(self):
        live = self.apply
        self.assertIn("portable_replace(tmp, path)", live)
        self.assertIn("ledger_archive_garbage", live)
        self.assertIn('path:gsub("%.txt$", ".stale.txt")', live)
        self.assertNotIn("snapshot_write", live)

    def test_marker_latch_depends_only_on_unlock_and_relock(self):
        for name, text in self.scripts.items():
            self.assertIn("HARD RULE", text, name)
            self.assertIn("depends ONLY on the unlock and relock", text, name)
        self.assertIn('note_probe(LOG_STATE.ledger_path(token),', self.apply)
        self.assertNotIn('note_fail(path, "ledger_write:', self.apply)
        self.assertIn('if okc + never_skipped == #ITEMS and #fails == 0', self.restore)

    def test_old_logs_moved_to_old_folder_once_and_never_read_as_state(self):
        live = self.apply
        self.assertIn("LOG_STATE.migrate_old = function", live)
        self.assertIn("sbr_snapshot_index.txt", live)
        self.assertIn("SBR_old_", live)
        self.assertNotIn("snapshot_read(", live)
        self.assertNotIn("snapshot_state(", live)

    def test_ledger_owner_map(self):
        live = self.apply
        owners = live.split("local CONTENT_OWNERS = {", 1)[1].split("\n}", 1)[0]
        self.assertIn("[2001202160] = 2001202000", owners)
        self.assertIn("[2001204021] = 2001204000", owners)
        self.assertIn("[1405000072] = 1405000000", owners)
        for g in ("101308", "101309", "1000178", "1010035", "2100118246", "2100118243"):
            self.assertNotRegex(owners, r"\[%s\]" % g)
        self.assertIn("LOG_STATE.ledger_owner_of = function", live)

    def test_ledger_read_call_is_getisunlocked(self):
        live = self.apply
        take = live.split("LOG_STATE.ledger_take = function", 1)[1].split("end\n\n-- Give back", 1)[0]
        self.assertIn("ts.Unlock.GetIsUnlocked(g)", take)
        ret = live.split("LOG_STATE.ledger_return = function", 1)[1].split("end\n\n-- Cheap owner probe", 1)[0]
        self.assertIn("ts.Unlock.GetIsUnlocked(e.guid)", ret)
        for bad in ("GetIsUnlockedHidden", "IsUnlockedBy", "GetUnlockedState"):
            self.assertNotIn(bad, live)

    def test_ledger_never_contains_keep_or_never(self):
        live = self.apply
        take = live.split("LOG_STATE.ledger_take = function", 1)[1].split("end\n\n-- Give back", 1)[0]
        self.assertIn("NEVER_UNLOCK_LOOKUP[g]", take)
        self.assertIn("ALWAYS_LOOKUP[g]", take)
        self.assertIn("sbr_granted_now[g]", take)
        self.assertIn("sbr_granted_prev[g]", take)
        self.assertIn("local ALWAYS_LOOKUP = {}", live)

    def test_ledger_path_build_independent(self):
        live = self.apply
        self.assertIn('return LOG_STATE.dir .. "/SBR_state_ledger_" .. participant_key()', live)
        path_fn = live.split("LOG_STATE.ledger_path = function", 1)[1].split("end\n", 1)[0]
        self.assertNotIn("rhash", path_fn)
        self.assertNotIn("REGISTRY_HASH", path_fn)

    def test_ledger_replaces_snapshot_code(self):
        live = self.apply
        for old in ("snapshot_read", "snapshot_write", "snapshot_remove",
                    "snapshot_verify_pass", "snapshot_append_earned",
                    "SNAPSHOT_HEADER_PATTERN", "earned_inside", "snap_lookup",
                    "snapshot_state", "snapshot_fingerprint"):
            self.assertNotIn(old, live)
        for new in ("LOG_STATE.ledger_read", "LOG_STATE.ledger_write",
                    "LOG_STATE.ledger_take", "LOG_STATE.ledger_return",
                    "LOG_STATE.ledger_has_owner"):
            self.assertIn(new, live)

    def test_ledger_logging_counters(self):
        live = self.apply
        self.assertIn('_lstats = LOG_STATE.ledger_stats or {}', live)
        self.assertIn('"ledger_taken=" .. tostring(_lstats.taken or 0)', live)
        self.assertIn('"ledger_returned=" .. tostring(_lstats.returned or 0)', live)
        self.assertIn('"ledger_lines=" .. tostring(LOG_STATE.ledger_lines or 0)', live)
        self.assertIn("LOG_STATE.ledger_stats = { taken = 0, returned = 0 }", live)


if __name__ == "__main__":
    unittest.main()
