"""Regression tests for the read-only watch1 probes in the three SBR scripts."""

import re
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import emit  # noqa: E402
import generate  # noqa: E402


class WatchTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        registry = generate.load_registry_data(ROOT / "configs/registry.json")
        plan = emit.plan_emission(registry, generate.build_policy(registry))
        live = plan.outputs["data/script/sbr.lua"]
        cls.scripts = {
            "apply": live,
            "restore": live,
            "restore_creative": live,
        }

    def test_watch_has_no_game_write_api(self):
        # Reject even a function reference passed to pcall or stored in a local.
        probes = emit.WATCH_LUA + emit.WATCH_APPLY_LUA + emit.WATCH_RESTORE_LUA
        self.assertNotRegex(probes, r"\b(?:Set|Register|Unregister|Execute)\w+")
        for method in re.findall(r"\bts\.\w+[.:](\w+)", probes):
            self.assertTrue(method.startswith("Get"), method)

    def test_original_game_writes_in_order(self):
        # Include arguments to catch a change of target as well as a new call.
        keep = "unlock_if_locked, ALWAYS_UNLOCKED[i]"
        hide = "SetRelockNet, hide_items[i]"
        register = "RegisterTriggerForCurrentParticipant, t"
        finish = ["unlock_if_locked, g", "SetRelockNet, NEVER_UNLOCK[i]",
                  "SetRelockNet, CONTENT_ITEMS[i]"]
        # Restore gained the entry-snapshot unlock, the max-ever catch-up, the
        # deferred verify retry and the settle-flag relock, all before the
        # never/content relocks (finish[0] is that first direct unlock, now
        # the snapshot path). Apply gained the SBR-21 rehide relock (one
        # SetRelockNet, g) BEFORE the marker return and the keep grant,
        # and the Part A save-ID mint (SetUnlockNet, SAVEID_FLAGS[i])
        # before the keep grant; capture reads sit before the hide relock.
        expected = {
            # Apply carries the shared restore body: the creative branch and
            # the normal branch each end with the NEVER/CONTENT relock pair,
            # and the main-flow hide relock closes the sequence.
            "apply": ["SetUnlockNet, SAVEID_FLAGS[i]", "SetRelockNet, g", keep,
                      register, "unlock_if_locked, row.item",
                      "SetRelockNet, NEVER_UNLOCK[i]",
                      "SetRelockNet, CONTENT_ITEMS[i]",
                      "SetRelockNet, NEVER_UNLOCK[i]",
                      "SetRelockNet, CONTENT_ITEMS[i]",
                      "unlock_if_locked, always_items[i]", "unlock_if_locked, forced_items[i]",
                      "unlock_if_locked, items[i]", hide],
            "restore": ["SetUnlockNet, SAVEID_FLAGS[i]", keep, hide, register,
                        "unlock_if_locked, g", "unlock_if_locked, g",
                        "unlock_if_locked, row.item", "unlock_if_locked, g",
                        *finish[1:], *finish[1:]],
            "restore_creative": ["SetUnlockNet, SAVEID_FLAGS[i]", keep, hide,
                                 *finish, *finish],
        }
        # Live apply is the one shipped script; its retired-name aliases
        # exercise the same text.
        expected["restore"] = expected["apply"]
        expected["restore_creative"] = expected["apply"]
        # Entered minter excluded: it has no game writes by construction.
        _main = {k: v for k, v in self.scripts.items() if k != "entered"}
        for name, text in _main.items():
            # Hotfix pin (honest form): direct SetUnlockNet writes live
            # only in the helpers (unlock_if_locked's g, the save-ID
            # mint's SAVEID_FLAGS[i] + SAVEID_CHECK) and restore's fix #11
            # fallback (a second g, write-only after locked_now already
            # read it locked this pass); every other grant goes through
            # unlock_if_locked (read-before-write).
            direct = re.findall(
                r"ts\.Unlock\.SetUnlockNet,\s*([^\n)]+)", text)
            wanted = ["g", "SAVEID_FLAGS[i]", "SAVEID_CHECK", "e.guid"]
            # Restore body (shared with apply heartbeat): fix #11 second g.
            if name in ("restore", "apply", "restore_creative"):
                wanted = wanted + ["g"]
            self.assertEqual(direct, wanted, name)
            seq = []
            for m in re.finditer(
                    r"unlock_if_locked\(([^)]*)\)|ts\.\w+[.:]"
                    r"((?:Set|Register|Unregister|Execute)[^\n)]*)", text):
                if m.group(1) is not None:
                    seq.append("unlock_if_locked, " + m.group(1))
                else:
                    seq.append(m.group(2))
            # Drop the helper's own internal token (its definition
            # contains the shape); the mint write follows it.
            seq = [s for s in seq if s != "unlock_if_locked, g"]
            self.assertEqual(seq[:1], ["SetUnlockNet, g"], name)
            self.assertIn("SetUnlockNet, SAVEID_FLAGS[i]", expected[name], name)
            self.assertEqual(
                [s for s in seq if s.startswith(("SetRelockNet, hide",
                                                  "SetRelockNet, NEVER",
                                                  "SetRelockNet, CONTENT"))],
                [s for s in expected[name]
                 if s.startswith(("SetRelockNet, hide",
                                  "SetRelockNet, NEVER",
                                  "SetRelockNet, CONTENT"))], name)

    def test_named_items_and_levels_in_every_script(self):
        watches = {
            101275: "Fire Department", 101274: "Police", 5405: "Artista Residence",
            5806: "Ballsports Chain", 5807: "AssetPool Ballsports", 5466: "Artista",
            133496: "Orchard: Jam", 1742004391: "Ice Building Menu",
            1742004388: "Ice Depot", 1742004372: "Coastal Ice Storage",
            1742004378: "Ice Storage", 1742004597: "Ice-distribution Service",
            1742100244: "Clean Water Pump (NW)",
            269602: "Palace Ministry", 1010333: "Caoutchouc Farm",
            500908: "Poncho Chain", 15000005: "Jornaleros", 15000006: "Obreros",
            5403: "Artistas", 601379: "Tourists", 15000000: "Farmers",
            15000001: "Workers", 112643: "Technicians",
        }
        for name, text in self.scripts.items():
            if name == "entered":
                continue
            self.assertIn("SBR_debug.log", text)
            self.assertIn("watch1", text)
            for guid, label in watches.items():
                self.assertRegex(text, rf"(?im)^(?=.*\b{guid}\b).*{re.escape(label)}", name)
            for getter in ("GetIsUnlocked", "GetUnlockTriggerForAsset",
                           "GetMaxReachedPopulationCount", "GetPopulationCount"):
                self.assertIn(getter, text, name)

    def test_pre_hooks_precede_early_returns_and_game_writes(self):
        apply = self.scripts["apply"]
        self.assertLess(apply.index("pcall(watch_apply, sid_num, mode)"),
                        apply.index("marker_valid(APPLY_MARKER, sig, MARKER_AGE)"))
        for name in ("restore", "restore_creative"):
            text = self.scripts[name]
            wr = text.index("pcall(watch_restore,")
            self.assertLess(wr, text.index("unlock_if_locked(ALWAYS_UNLOCKED[i])", wr), name)

    @unittest.skipUnless(shutil.which("lua"), "requires Lua")
    def test_watch_events(self):
        # New script environment per call, shared in-memory log and game state.
        # Feed the planned scripts to Lua directly. No installed game or writable files.
        scripts = "\n".join(f"scripts.{k} = [====[{v}]====]" for k, v in self.scripts.items())
        harness = r"""
local files, flags = {["logs/SBR_debug.on"]=""}, {}
local sid, now, creative = 2001202000, 100, false
local log = "logs/SBR_debug.log"
local function open(p,m)
    if m=="r" and not files[p] then return end
    if m=="w" then files[p]="" end
    return {read=function() return files[p] end, close=function() end,
        seek=function() return #(files[p] or "") end,
        write=function(_,s) files[p]=(files[p] or "")..s end}
end
local env = {
    io={open=open, popen=function(cmd) return nil end}, os={time=function() return now end, date=function() return "mock" end,
        remove=function(p) files[p]=nil return true end,
        rename=function(p,q) files[q],files[p]=files[p],nil return true end},
    session={getSessionGUID=function() return sid end},
    ts={Participants={GetGetCurrentParticipantID=function() return 0 end},
        GameSetup={GetIsCreativeMode=function() return creative end,
                   GetRandomSeed=function() return 111 end,
                   GetCompanyName=function() return "WatchCo" end},
        Economy={GetMaxReachedPopulationCount=function() return 0 end,
                 GetPopulationCount=function() return 0 end},
        ToolOneDataHelper={GetUnlockTriggerForAsset=function(g)
            if g==101274 then return 130240 end
            return 0
        end},
        Conditions={RegisterTriggerForCurrentParticipant=function() end},
        Unlock={SetUnlockNet=function(g) flags[g]=true end,
                SetRelockNet=function(g) flags[g]=false end,
                GetIsUnlocked=function(g) return flags[g] end}}}
setmetatable(env,{__index=_G})
local function run(script,t)
    now=t
    if script=="apply" and scripts.entered then
        local _tk = nil
        for k,v in pairs(files) do if k:find("SBR_entered_",1,true) then _tk=v end end
        local _live = _tk ~= nil and _tk:find("^entered|",1,false) ~= nil
        if not _live then pcall(load(scripts.entered,"entered","t",env)) end
    end
    assert(load(scripts[script],script,"t",env))()
end
local function count(phase,n)
    local _,actual=files[log]:gsub(phase.." | at=","")
    assert(actual==n,phase.." got "..actual.." expected "..n)
end
flags[101274]=true
run("apply",100)
assert(files[log]:find("apply:pre | item=Police (101274) | unlocked=boolean:true",1,true))
assert(files[log]:find("apply:post | item=Police (101274) | unlocked=boolean:false",1,true))
assert(files[log]:match("apply:post | item=Clean Water Pump %(NW%) %(1742100244%)[^\n]*in_hide_set=true"))
for t=102,112,2 do run("apply",t) end
-- Hotfix: the first due inside pass writes once (probe rows ride it);
-- unchanged repeats stay suppressed until a state change.
count("inside",1)
flags[1742004391]=true
run("apply",114)
count("inside",1)
flags[1742004391]=false
for t=116,122,2 do run("apply",t) end
count("inside",1)
run("apply",124)
count("inside",1)
count("apply:pre",1)
count("apply:post",1)
sid=180025
run("restore",125)
assert(files[log]:find("branch=register-trigger",1,true))
assert(files[log]:match("restore:pre | item=Clean Water Pump %(NW%) %(1742100244%)[^\n]*in_hide_set=false"))
assert(files[log]:find("first=number:130240 | second=number:130240",1,true))
run("restore",128)
count("restore:pre",1)
count("restore:post",1)
-- A fresh departure clears the restore marker so the live heartbeat runs
-- restore again and writes its watch pre/post blocks (F4).
for k in pairs(files) do if k:find("SBR_state_restore_marker_0_",1,true) then files[k]=nil end end
run("restore",135)
count("restore:pre",2)
sid=2001202000
run("apply",136)
count("apply:pre",2)
count("apply:post",2)
sid=180025
creative=true
run("restore_creative",137)
-- Creative hosts share the live shared routine, so its watch post also
-- increments restore:post.
count("restore:post",3)
assert(files[log]:find("first=skipped | second=skipped",1,true))
files[log]=string.rep("x",600000).."\n"
_G.__sbr_debug_size=nil
-- Fresh creative arrival: clear the marker so the live host guard runs
-- the shared restore routine and its debug log rotation.
for k in pairs(files) do if k:find("SBR_state_creative_marker_0_",1,true) then files[k]=nil end end
sid=180023
run("restore_creative",140)
assert(files["logs/SBR_debug.prev.log"] and #files[log]<524288)
"""
        result = subprocess.run(["lua", "-"], input="local scripts={}\n" + scripts + harness,
                                text=True, capture_output=True, timeout=10)
        self.assertEqual(result.returncode, 0, result.stderr)
