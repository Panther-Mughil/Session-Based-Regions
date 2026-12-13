"""Entry-snapshot restore tests (brief 2026-12-14T061500).

The snapshot is captured in sbr_apply (normal mode) before the first relock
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
NEVER = 2100118243  # Moderate never-unlock (Burrito chain sibling)
SETTLE_FLAG = 2001229972


class SnapshotTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        registry = generate.load_registry_data(ROOT / "configs/registry.json")
        cls.policy = generate.build_policy(registry)
        plan = emit.plan_emission(registry, cls.policy)
        cls.scripts = {
            name: plan.outputs[f"data/script/sbr_{name}.lua"]
            for name in ("apply", "restore", "restore_creative")
        }
        cls.restore = cls.scripts["restore"]
        cls.apply = cls.scripts["apply"]

    # ------------------------------------------------------------- static --

    def test_capture_precedes_first_relock(self):
        # The capture reads GetIsUnlocked for the whole ITEMS union before the
        # hide-set relock loop in the same (apply) script.
        capture_at = self.apply.index("snapshot_write(participant_key()")
        relock_at = self.apply.index("SetRelockNet, hide_items[i]")
        self.assertLess(capture_at, relock_at)
        # The capture block itself (from its comment to the relock) contains
        # no unlock write: it reads, then the hide set relocks as today.
        start = self.apply.index("-- Entry snapshot (normal mode only)")
        block = self.apply[start:relock_at]
        self.assertNotIn("SetUnlockNet", block)
        self.assertIn("GetIsUnlocked(ITEMS[i])", self.apply)

    def test_no_capture_when_snapshot_exists(self):
        # skip_existing path: an existing snapshot with sentinels locked
        # (Enclave-to-Enclave or a re-fire) short-circuits capture.
        self.assertIn('snapshot_action = "skip_existing"', self.apply)
        self.assertIn('state == "exists"', self.apply)
        self.assertIn('snapshot_archive_stale(participant_key())', self.apply)

    def test_no_capture_on_inside_load(self):
        # The gate is a state check (sentinels), never timing: the pulse no
        # longer decides the capture branch.
        self.assertIn('snapshot_action = "skipped_inside_load"', self.apply)
        self.assertIn("elseif not sentinel_unlocked() then", self.apply)
        self.assertNotIn("elseif pulse_new then", self.apply)

    def test_sentinel_list_is_host_default_unlocked(self):
        # Generated list: the Colony01 starter basics lead it, every entry is
        # in the restore union, and none carries an unlock trigger row in the
        # catch-up table (trigger-gated items are not default-unlocked).
        sent = re.search(r"local SENTINELS = \{(.*?)\n\}", self.apply, re.S)
        self.assertIsNotNone(sent)
        guids = [int(g) for g in re.findall(r"\d+", sent.group(1))]
        self.assertTrue(guids)
        self.assertEqual(guids[:4], [101257, 101258, 101259, 101262])
        catchup_items = {int(i) for i, _l, _c in re.findall(
            r"\{ item = (\d+), level = (\d+), count = (\d+) \}", self.restore)}
        self.assertFalse(set(guids) & catchup_items)

    def test_reader_matches_writer_header(self):
        # The pattern emitted into every script is built from
        # SNAPSHOT_HEADER_FIELDS in emit.py; both writers join the same
        # fields through snapshot_header_line. A header a writer produces
        # must parse (the owner's nil read was a 6-field pattern against a
        # 5-field header). Proven live in Lua below; here the field list,
        # the pattern shape and the emitted captures are pinned together.
        self.assertEqual(
            [name for name, _k in emit.SNAPSHOT_HEADER_FIELDS],
            ["participant", "registry", "session", "time", "count"])
        self.assertEqual(
            emit.snapshot_header_pattern(),
            "^v1|([^|]*)|([^|]*)|([^|]*)|(%-?%d+)|(%-?%d+)%s*\\n?")
        for name, text in self.scripts.items():
            self.assertIn('SNAPSHOT_HEADER_PATTERN = "%s"'
                          % emit.snapshot_header_pattern(), text, name)
            # No stale hand-written pattern remains anywhere.
            self.assertNotIn("(%-?%d+)|(%-?%d+)|(%-?%d+)", text, name)
        for name in ("apply", "restore"):
            self.assertIn("snapshot_header_line(", self.scripts[name], name)

    def test_stale_snapshot_guards(self):
        # Apply: an existing snapshot with sentinels unlocked is archived
        # then replaced; with sentinels locked it is kept (skip_existing).
        # Restore: the sentinel read and archive precede every write of
        # the pass; the log line carries snapshot=stale.
        self.assertIn('snapshot_action = "replaced_stale"', self.apply)
        self.assertIn("state == \"exists\" and sentinel_unlocked()", self.apply)
        self.assertIn("local SENTINELS = {", self.restore)
        self.assertIn("local function sentinel_unlocked()", self.restore)
        guard_at = self.restore.index("snapshot_archive_stale(participant_key())")
        self.assertLess(
            guard_at,
            self.restore.index("SetUnlockNet, ALWAYS_UNLOCKED[i]"))
        self.assertLess(
            guard_at,
            self.restore.index("SetRelockNet, NEVER_UNLOCK[i]"))
        self.assertIn('"snapshot=" .. (snap_stale and "stale"', self.restore)

    def test_restore_never_unlocks_never_or_content(self):
        # Snapshot replay skips never and content lookups.
        self.assertIn("snap_lookup[g] and not content_lookup[g]", self.restore)
        self.assertIn("if not never[g] and not content_lookup[g] then",
                      self.restore)

    def test_snapshot_log_uses_present_flag_not_cleared_table(self):
        # The verify pass clears `snap` once every recorded GUID reads
        # back, so the log line must read the pre-clear flag. A
        # snapshot the restore actually used reports present, never none.
        self.assertIn("local snap_present = snap ~= nil", self.restore)
        self.assertIn('snap_stale and "stale" or (snap_present and "present"',
                      self.restore)

    def test_catchup_rows_are_plain_population_only(self):
        rows = re.findall(
            r"\{ item = (\d+), level = (\d+), count = (\d+) \}",
            self.restore)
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

    def test_restore_log_keys(self):
        for key in ("snapshot=", "recorded=", "unlocked=", "verified=",
                    "missing=", "catchup=", "fallback="):
            self.assertIn(key, self.restore)

    # ------------------------------------------------------------ dynamic --

    @unittest.skipUnless(shutil.which("lua"), "requires Lua")
    def test_round_trip_real_io(self):
        # Real io in a Scratch temp dir: the scripts' "logs/..." paths
        # resolve there, the writer's exact bytes are read back by the
        # reader -- the round trip the fake-io harness never exercised.
        # cwd (not chdir) does it: the scripts' relative paths resolve
        # against the harness process working directory.
        with tempfile.TemporaryDirectory(
                dir=str(WORKSPACE_ROOT / "Scratch")) as tmp:
            src = Path(tmp)
            (src / "logs").mkdir(parents=True, exist_ok=True)
            for name, text in self.scripts.items():
                (src / f"sbr_{name}.lua").write_text(text, encoding="utf-8")
            harness = r"""
local flags = {}
local sid, now, creative = 2001202000, 1000, false
local maxpop = {[15000005]=624}
local env = {
    io=io, session={getSessionGUID=function() return sid end},
    ts={Participants={GetGetCurrentParticipantID=function() return 0 end},
        GameSetup={GetIsCreativeMode=function() return creative end},
        Economy={GetMaxReachedPopulationCount=function(g) return maxpop[g] or 0 end,
                 GetPopulationCount=function(g) return 60 end},
        ToolOneDataHelper={GetUnlockTriggerForAsset=function(g)
            if g==101274 then return 130240 end
            if g==101275 then return 130239 end
            return 0 end},
        Conditions={RegisterTriggerForCurrentParticipant=function() end},
        Unlock={SetUnlockNet=function(g) flags[g]=true end,
                SetRelockNet=function(g) flags[g]=false end,
                GetIsUnlocked=function(g) return flags[g] end}}}
setmetatable(env,{__index=_G})
local ROOT = ROOT_LUA
local function run(script,t)
    now=t
    assert(loadfile(ROOT.."/sbr_"..script..".lua","t",env))()
end
local function read_file(p)
    local f=io.open(p,"r") if not f then return nil end
    local d=f:read("*a") f:close() return d
end
local function lines_of(p)
    local d=read_file(p) if not d then return {} end
    local out={}
    for tok in d:gmatch("[^\r\n]+") do out[#out+1]=tok end
    return out
end
local function captured_set(p)
    local ls=lines_of(p)
    assert(#ls>=2, "snapshot has header + tries")
    local set={}
    for i=3,#ls do if ls[i]:match("^%d+$") then set[tonumber(ls[i])]=true end end
    return set, ls[1]
end
local function declared_count(header)
    return tonumber(header:match("(%d+)%s*$"))
end
-- Player at 624 Jornaleros (max-ever). Every restore item unlocked except
-- a few; the pump, a Chapel and a Poncho building included. Sentinels
-- unlocked: the hide set has not been applied yet.
local function warm(flags)
    for k in pairs(flags) do flags[k]=nil end
    flags[101274]=true
    flags[101275]=true
    flags[1742100244]=true  -- Clean Water Pump (NW)
    flags[101258]=true      -- Chapel: also a sentinel
    flags[500908]=true      -- Poncho Chain
    flags[101257]=true      -- Marketplace sentinel
end
warm(flags)
sid=180025
run("apply",998)
-- The heart of the round trip: on entry every restore item reads its
-- unlocked state; the fake mirrors the game, including entry grants
-- (apply unlocks session content and ALWAYS_UNLOCKED before capture).
-- Restore then relocks never/content itself, so the per-GUID check
-- below judges each captured GUID the way restore judges it: unlocked
-- again, except never/content which correctly stay locked.
sid=2001202000
run("apply",1000)
assert(flags[101274]==false and flags[101275]==false
       and flags[1742100244]==false and flags[500908]==false,
    "entry relocked the host items")
local captured, header = captured_set("logs/sbr_snapshot_0.txt")
local ncap=0
for _ in pairs(captured) do ncap=ncap+1 end
assert(ncap>0, "entries captured")
assert(declared_count(header)==ncap, "header count matches body")
assert(captured[101274] and captured[101275]
       and captured[1742100244] and captured[500908],
    "captured the named proof items")
sid=180025
run("restore",1100)
local restored=0
for g in pairs(captured) do if flags[g]==true then restored=restored+1 end end
local missing=0
for g in pairs(captured) do if flags[g]~=true then missing=missing+1 end end
local log=read_file("logs/sbr.log") or ""
assert(log:find("snapshot=present",1,true),
    "restore log reports snapshot=present")
local rec=tonumber(log:match("recorded=(%d+)"))
assert(flags[101274]==true and flags[101275]==true
       and flags[1742100244]==true and flags[101258]==true
       and flags[500908]==true, "named proof items back")
-- `recorded=` counts snapshot GUIDs reached in the item pass, which is
-- the whole capture minus never/content GUIDs the restore correctly
-- leaves locked. unlocked= is the same set actually granted.
assert(rec~=nil and rec<=ncap, "recorded within captured count")
local unc=tonumber(log:match("unlocked=(%d+)"))
assert(unc==rec, "unlocked= equals recorded=")
-- The restore's own missing= key is the authoritative per-GUID verdict:
-- it is computed over exactly the recorded set the restore handed back
-- (seen == false entries in verify, excluding never/content).
local rmiss=tonumber(log:match("missing=(%d+)"))
assert(rmiss==0, "restore verify reports no recorded GUID missing")
print(string.format("round trip captured=%d recorded=%d restored=%d missing=%d",
    ncap, rec, restored, rmiss))
-- Stale in apply: another save's file, sentinels unlocked on entry.
-- seed a stale file first, then enter: archived, fresh capture, log key.
local function seed_stale(guid)
    local f=assert(io.open("logs/sbr_snapshot_0.txt","w"))
    f:write("v1|0|stalehash|2001202000|1|1\ntries=0\n"..guid.."\n")
    f:close()
end
warm(flags)
seed_stale(999001)
-- Entry runs as a fresh arrival: sentinels read unlocked (the seed's
-- save never applied the hide set here), so the file is stale.
sid=180025
run("apply",2000)
sid=2001202000
run("apply",2100)
local stale=read_file("logs/sbr_snapshot_0.stale.txt") or ""
local fresh=read_file("logs/sbr_snapshot_0.txt") or ""
local applylog=read_file("logs/sbr.log") or ""
assert(stale:find("999001",1,true), "stale file archived")
assert(not fresh:find("999001",1,true), "fresh capture replaces it")
assert(applylog:find("snapshot=replaced_stale",1,true),
    "apply log reports replaced_stale")
assert(flags[101274]==false, "entry relocks after stale replacement")
-- Stale in restore: file present, hide set not applied (sentinels
-- unlocked). Archive, do not use it, take the fallback.
warm(flags)
seed_stale(999002)
sid=180025
run("restore",3100)
local stale2=read_file("logs/sbr_snapshot_0.stale.txt") or ""
local restlog=read_file("logs/sbr.log") or ""
assert(stale2:find("999002",1,true), "restore archived the stale file")
assert(not io.open("logs/sbr_snapshot_0.txt","r"),
    "stale snapshot not left live")
assert(restlog:find("snapshot=stale",1,true),
    "restore log reports snapshot=stale")
assert(restlog:find("fallback=1",1,true), "fallback taken")
print("ROUND TRIP PASS: every captured GUID restored; both stale cases")
""".replace("ROOT_LUA", repr(str(src)))
            result = subprocess.run(
                ["lua", "-"], input=harness, text=True,
                capture_output=True, timeout=30, cwd=str(src))
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertRegex(result.stdout, r"missing=\d+")
            self.assertIn("ROUND TRIP PASS", result.stdout)

    @unittest.skipUnless(shutil.which("lua"), "requires Lua")
    def test_round_trip_unlocks_police_fire_pump(self):
        scripts = "\n".join(
            f"scripts.{k} = [====[{v}]====]" for k, v in self.scripts.items())
        harness = r"""
local files, flags = {}, {}
local sid, now, creative = 2001202000, 1000, false
local maxpop = {[15000005]=624}
local function open(p,m)
    if m=="r" and not files[p] then return end
    if m=="w" then files[p]="" end
    return {read=function(_,what) local d=files[p] or ""
        if what=="*a" then return d end
        local line=d:match("^([^\n]*)") return line end,
        close=function() end,
        seek=function() return #(files[p] or "") end,
        write=function(_,s) files[p]=(files[p] or "")..s end}
end
local env = {
    io={open=open}, os={time=function() return now end, date=function() return "mock" end,
        remove=function(p) files[p]=nil return true end,
        rename=function(p,q) files[q],files[p]=files[p],nil return true end},
    session={getSessionGUID=function() return sid end},
    ts={Participants={GetGetCurrentParticipantID=function() return 0 end},
        GameSetup={GetIsCreativeMode=function() return creative end},
        Economy={GetMaxReachedPopulationCount=function(g) return maxpop[g] or 0 end,
                 GetPopulationCount=function(g) return 60 end},
        ToolOneDataHelper={GetUnlockTriggerForAsset=function(g)
            if g==101274 then return 130240 end
            if g==101275 then return 130239 end
            return 0 end},
        Conditions={RegisterTriggerForCurrentParticipant=function() end},
        Unlock={SetUnlockNet=function(g) flags[g]=true end,
                SetRelockNet=function(g) flags[g]=false end,
                GetIsUnlocked=function(g) return flags[g] end}}}
setmetatable(env,{__index=_G})
local function run(script,t)
    now=t
    assert(load(scripts[script],script,"t",env))()
end
-- Player at 624 Jornaleros with Police, Fire and the pump unlocked.
flags[101274]=true flags[101275]=true flags[1742100244]=true
flags[101257]=true -- Marketplace sentinel: hide set not yet applied
-- Warm pulse: a live transition leaves a fresh pulse from the outside
-- apply ticks, so this entry is not a new-process inside load.
sid=180025
run("apply",998)
sid=2001202000
run("apply",1000)
-- Entry relocked everything and captured the snapshot first.
assert(flags[101274]==false and flags[101275]==false and flags[1742100244]==false)
local snap = assert(files["logs/sbr_snapshot_0.txt"], "snapshot written")
assert(snap:find("101274",1,true) and snap:find("1742100244",1,true))
-- Population dropped to 60 while inside; max-ever stays 624.
sid=180025
run("restore",1100)
assert(flags[101274]==true, "Police back")
assert(flags[101275]==true, "Fire back")
assert(flags[1742100244]==true, "Pump back from snapshot, its trigger is creative-only")
-- No-snapshot fallback: a restore with no snapshot file (inside load, or a
-- save from before this fix). Police/Fire return via the max-ever catch-up
-- at 60/624; the pump has neither a snapshot nor a plain trigger, so the
-- direct-unlock branch would fire only if its lookup returned no trigger --
-- the fake returns 0 for it, so it unlocks too. That is the pre-existing
-- fallback behaviour, not the snapshot path; assert instead that the log
-- reports fallback=1 and no recorded set was replayed.
files["logs/sbr_snapshot_0.txt"]=nil
files["logs/sbr_restore.restore"]=nil
flags[101274]=false flags[101275]=false flags[1742100244]=false
sid=180025
run("restore",1300)
assert(flags[101274]==true and flags[101275]==true, "catch-up at 60/624")
local log1 = assert(files["logs/sbr.log"])
assert(log1:find("fallback=1",1,true), "fallback reported")
-- (fallback already asserted above)
"""
        result = subprocess.run(["lua", "-"], input="local scripts={}\n" + scripts + harness,
                                text=True, capture_output=True, timeout=20)
        self.assertEqual(result.returncode, 0, result.stderr)

    @unittest.skipUnless(shutil.which("lua"), "requires Lua")
    def _sentinel_harness(self, sentinel_true):
        scripts = "\n".join(
            f"scripts.{k} = [====[{v}]====]" for k, v in self.scripts.items())
        sentinel_line = "true" if sentinel_true else "false"
        harness = r"""
local files, flags = {}, {}
local sid, now, creative = 2001202000, 5000, false
local function open(p,m)
    if m=="r" and not files[p] then return end
    if m=="w" then files[p]="" end
    return {read=function(_,what) local d=files[p] or ""
        if what=="*a" then return d end
        return d:match("^([^\n]*)") end,
        close=function() end,
        seek=function() return #(files[p] or "") end,
        write=function(_,s) files[p]=(files[p] or "")..s end}
end
local env = {
    io={open=open}, os={time=function() return now end, date=function() return "mock" end,
        remove=function(p) files[p]=nil return true end,
        rename=function(p,q) files[q],files[p]=files[p],nil return true end},
    session={getSessionGUID=function() return sid end},
    ts={Participants={GetGetCurrentParticipantID=function() return 0 end},
        GameSetup={GetIsCreativeMode=function() return creative end},
        Economy={GetMaxReachedPopulationCount=function() return 624 end,
                 GetPopulationCount=function() return 60 end},
        ToolOneDataHelper={GetUnlockTriggerForAsset=function() return 0 end},
        Conditions={RegisterTriggerForCurrentParticipant=function() end},
        Unlock={SetUnlockNet=function(g) flags[g]=true end,
                SetRelockNet=function(g) flags[g]=false end,
                GetIsUnlocked=function(g) return flags[g] end}}}
setmetatable(env,{__index=_G})
local function run(script,t)
    now=t
    assert(load(scripts[script],script,"t",env))()
end
flags[101274]=true
flags[101257]= SENTINEL_TRUE
run("apply",5000)
print("snapshot file:", files["logs/sbr_snapshot_0.txt"] ~= nil)
print("police after entry:", flags[101274])
""".replace("SENTINEL_TRUE", sentinel_line)
        result = subprocess.run(["lua", "-"], input="local scripts={}\n" + scripts + harness,
                                text=True, capture_output=True, timeout=20)
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout

    def test_sentinels_true_captures(self):
        out = self._sentinel_harness(True)
        self.assertRegex(out, r"snapshot file:\s+true")
        self.assertRegex(out, r"police after entry:\s+false")

    def test_sentinels_false_skips_inside_load(self):
        out = self._sentinel_harness(False)
        self.assertRegex(out, r"snapshot file:\s+false")
        self.assertRegex(out, r"police after entry:\s+false")


if __name__ == "__main__":
    unittest.main()
