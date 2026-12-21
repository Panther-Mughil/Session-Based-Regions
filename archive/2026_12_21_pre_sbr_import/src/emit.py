"""Session Based Regions - offline emitter.

Reads configs/registry.json, computes the hide/restore policy with generate.py,
and writes one self-contained mod folder directly into `Mod/`:

    Mod/
      modinfo.json
      data/config/export/main/asset/assets.xml
      data/script/sbr_apply.lua
      data/script/sbr_restore.lua
      data/script/sbr_restore_creative.lua
      data/config/gui/texts_{11 languages}.xml

The trigger shape, runtime log block, hide/restore/creative scripts, and
settle machinery follow the tested public templates. Nothing here invents a
trigger, property block, or ts.* call.

GUIDs come from two places. The shared machinery - the restore, creative,
generic and settle triggers - is allocated from a reserved library block
(default 2001229960-2001229999, SBR's 40-GUID share of the tail of Panther's
2001200000-2001229999 band). One apply trigger, one hide trigger and one entry
apply trigger per real session are allocated from that session's own
`guid_range`, the slice of the session mod's own GUID band it declares in its
fragment; SBR's block is machinery only. Every allocation is recorded in the
registry's `guid_library.allocations` map. The emitted apply trigger runs the
generic `data/script/sbr_apply.lua` on a 2 s timer, which unlocks the session's
content and relocks its hide set at runtime. The emitted entry apply trigger
runs the same script from a plain ConditionActiveSession, so a live session
transition unlocks immediately instead of up to 2 s later. The emitted hide
trigger runs the same `data/script/sbr_apply.lua` from a plain
ConditionActiveSession, because that trigger is the one that executes on the
arrival frame in a creative save; sbr_apply unlocks the session's content
before relocking its hide set, so the arrival frame both unlocks the content and
hides the host menu. A second run is byte-identical.

Dependency direction: SBR is a shared library and depends on no consumer mod.
A consumer (for example Land of Harvests) declares `session_based_regions` in
its own `ModDependencies` and `LoadAfterIds`; SBR never names a consumer.

Placeholder sessions are refused unless --include-placeholders is passed. The
placeholder fixtures live under tests/fixtures/, never in configs/sessions/, so
that switch is test-only: it changes nothing in a real build. The build report
marks every included placeholder explicitly.

Usage:
  python3 -I emit.py --dry-run
  python3 -I emit.py
  python3 -I emit.py --include-placeholders --out /tmp/sbr-preview

Exit codes: 0 success, 2 a registry, argument or GUID-range error (stderr).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from xml.sax.saxutils import escape as _xml_escape

# -I keeps the script directory off sys.path, so add our own sibling module
# explicitly. This is project code, not untrusted input.
HERE = Path(__file__).resolve().parent
DATA_ROOT = Path(getattr(sys, "_MEIPASS", HERE.parent))
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import generate

LANGS = [
    "Chinese", "English", "French", "German", "Italian",
    "Japanese", "Korean", "Polish", "Russian", "Spanish", "Taiwanese",
]

DEFAULT_REGISTRY = DATA_ROOT / "configs" / "registry.json"
# The emitted mod lives beside Source/, at the project root: Source/../Mod.
DEFAULT_OUT = DATA_ROOT / "Mod"
DEFAULT_VANILLA_INDEX = DATA_ROOT / "configs" / "vanilla-index.json"

BLOCK_START = 2001229960
BLOCK_END = 2001229999
# The last 50 GUIDs (2001229950-2001229999) are a shared pool. The Streets
# Unified component owns the first ten: 2001229950-2001229954 are in use and
# 2001229955-2001229959 are reserved for it. SBR gets 2001229960-2001229999. A
# session must never be allocated a Streets GUID.
STREETS_START = 2001229950
STREETS_END = 2001229959
MOD_ID = "session_based_regions"
MOD_NAME = "Session Based Regions"
MOD_DESCRIPTION = (
    "Shared session-based region menu gate. Locks each registered "
    "session's construction menu while the player is inside another "
    "session, and restores progression everywhere else."
)
MOD_VERSION = "0.1.0"
CREATOR = "Panther"

# Session GUID -> display name. This is the single source of truth for the
# runtime log's `session=` field and for the README table. The two registered
# consumer sessions (Marudia 2001202000 and Iximil 2001204000) are not listed
# here: they are read from their configs/sessions/*.json fragments at emit time
# and merged into the emitted table, so a new consumer never goes stale.
KNOWN_SESSION_NAMES: dict[str, str] = {
    "180023": "Old World",
    "180025": "New World",
    "112132": "Enbesa",
    "180045": "Arctic",
    "110934": "Cape Trelawney",
    "180039": "World map",
    "133700000": "Horai",
    "1404000000": "Orient",
    "1999003005": "Mayabeque",
    "2121100": "Kingsgrove",
    "2030000000": "Beaufort Bay",
}
# Text LineIDs for the mod name and description, in SBR's 2001229960-2001229999
# share. These are TextExport GUIDs, a namespace separate from the trigger
# asset GUIDs the allocator hands out (9960-9974), so they never collide. The
# remaining SBR GUIDs are reserved; naming them here keeps them out of the
# asset allocation pool.
TEXT_NAME_LINE = "2001229998"
TEXT_DESC_LINE = "2001229999"
# SBR is a shared library: consumer mods depend on it and load after it. It
# depends on no consumer mod, so this list stays empty.
DEPENDENCIES: list[str] = []

SCRIPT_STEM = "sbr"
LOG_FILE = f"logs/{SCRIPT_STEM}.log"
LOG_BACKUP = f"logs/{SCRIPT_STEM}.prev.log"
LOG_CURSOR = f"logs/{SCRIPT_STEM}.cursor"
LOG_LIMIT = 262144
LOG_WINDOW = 60
MARKER_AGE = 21600
DEBUG_OFF = f"logs/{SCRIPT_STEM}_debug.off"
RESTORE_MARKER = f"logs/{SCRIPT_STEM}_restore.restore"
CREATIVE_MARKER = f"logs/{SCRIPT_STEM}_restore_creative.restore"
APPLY_MARKER = f"logs/{SCRIPT_STEM}_apply.restore"

# Entry-snapshot header fields, in wire order after the literal "v1". One
# definition drives both sides: snapshot_header_pattern() builds the reader's
# match pattern from this list and the Lua writers join the same fields, so a
# change here changes writer and reader together and they cannot drift again
# (the owner-reported nil read, 2026-12-14: writer wrote 5 fields, reader
# wanted 6). Types: "s" free text (participant, registry), "g" another free
# text (session GUID), "n" signed integer (time, count). The 6th field is the
# save fingerprint token (brief 2026-12-14T091500 / §5 amendment): the file
# name carries it too, and a reader only matches its own save's file.
SNAPSHOT_HEADER_FIELDS: tuple[tuple[str, str], ...] = (
    ("participant", "s"),
    ("registry", "s"),
    ("session", "g"),
    ("time", "n"),
    ("count", "n"),
    ("fingerprint", "s"),
)
# Host population levels whose max-ever counts ride in the fingerprint line
# (line 4, "fp=<level>=<count>,..."), generated into apply and restore from
# the same list so a writer and reader can never disagree on the set. The
# levels are the vanilla tier levels of the host region; the emitter fills
# this from the restore thresholds' distinct levels (plan_emission), with
# the Colony01 starter levels as the offline fallback when the vanilla
# index is absent. Never hand-edited in the emitted Lua.
SNAPSHOT_FP_LEVELS_FALLBACK: tuple[int, ...] = (
    15000000, 15000001, 15000005, 15000006, 5403, 601379, 112643,
)
# At most this many snapshot files per participant (one per fingerprint).
# The oldest by header time is dropped on a fresh capture; a file whose
# fingerprint does not match is never deleted or overwritten for cap reasons
# beyond this oldest-first rule.
SNAPSHOT_MAX_FILES = 8
# Per-save ID flag GUIDs (Part A, forge's block): 16 invisible
# FeatureUnlock assets in SBR's reserved band, verbatim copies of the
# settle flag. Registered as saveid_flag:01..16 in the registry.
# Bit convention: flag 01 = bit 0 (1) ... flag 16 = bit 15 (32768).
SAVEID_FLAG_GUIDS: tuple[int, ...] = tuple(range(2001229975, 2001229991))
SAVEID_FLAG_ANCHOR = "133179"  # Player has 10 000 Asset (133179)


def snapshot_header_pattern() -> str:
    """Lua match pattern for the snapshot header, built from the field list.

    The literal prefix is the same "v1|" the writers emit; each field becomes
    one capture: free text as ([^|]*) and a signed integer as (%-?%d+).
    """
    parts = []
    for _name, kind in SNAPSHOT_HEADER_FIELDS:
        # Free text excludes CR/LF too: the LAST field (fingerprint) is
        # followed by newline+body, and [^|]* would swallow the whole
        # file, so the token never equals the fresh fingerprint and
        # every read returned nil (caught by the real-I/O round trip).
        parts.append("(%-?%d+)" if kind == "n" else "([^|\\r\\n]*)")
    # Ends at the header's newline. The pattern is spliced into a Lua
    # string literal in the emitted script: "\\n" in this Python string
    # is the two characters \n in Lua, which Lua reads as a newline.
    # (A literal newline here broke the emitted string -- luac caught it
    # in the previous fix; keep the escape.)
    return "^v1|" + "|".join(parts) + "%s*\\n?"


# ---------------------------------------------------------------------------
# Entry snapshot: one file per save fingerprint, at most SNAPSHOT_MAX_FILES
# per participant. The fingerprint is participant + world seed + company
# name, hashed deterministically to hex (identical across processes;
# never Lua's table tostring). A missing getter writes "na" for that part
# and logs it; capture and restore never abort over it. The header line 4
# ("fp=<level>=<count>,...") stores the max-ever population per host level
# at capture: on restore, a current count lower than a recorded one means
# the file belongs to a different save -- it is ignored (fallback taken)
# and never used, deleted or overwritten.
# ---------------------------------------------------------------------------
SNAPSHOT_LUA_HELPERS = r'''-- Save fingerprint: participant + seed + company name, hashed to a short
-- stable hex token. Deterministic across processes (own byte mix, no
-- table tostring, no runtime seed). Getters are pcall-guarded: a part
-- that fails writes "na" and logs, never aborting capture or restore.
-- note_fail/participant_key live here (the log block's copies were moved
-- up): snapshot_read runs before the log block, and Lua locals must be
-- declared before use in the chunk. The log block no longer defines them.
local fails = {}
local notes = {}

local function note_fail(guid, err)
    fails[#fails + 1] = { guid, err }
end

-- Optional-probe findings (hotfix 153000): fingerprint parts, the
-- travelling signal, the API dump. Logged as note=, NEVER fail=, and
-- they never block the run-once restore marker.
local function note_probe(guid, err)
    notes[#notes + 1] = { guid, err }
end

-- Read-before-write unlock (hotfix §3.2): never SetUnlockNet an item
-- that already reads unlocked -- that is what fires the duplicate
-- "new building unlocked" notifications and the lag. Returns true when
-- the item is unlocked at return (already was, or was just granted);
-- false only on a failed read/write, which the caller fails as before.
local function unlock_if_locked(g)
    local ok, v = pcall(function() return ts.Unlock.GetIsUnlocked(g) end)
    if ok and (v == true or v == 1) then return true end
    if not ok then return false, v end
    local wok, werr = pcall(ts.Unlock.SetUnlockNet, g)
    if wok then return true end
    return false, werr
end

-- Participant identity: the game company this client belongs to. A marker
-- keyed to it is never honoured by another participant sharing the same
-- installation log folder. Two accessors exist and either may answer: the
-- function alias is the double-Get name (A6 §2.10.1), and Participants also
-- exposes a GetCurrentParticipantID int property. A missing API leaves the
-- key at "?", the old shared behaviour.
local function participant_id()
    local ok, id = pcall(function()
        if ts.Participants and ts.Participants.GetGetCurrentParticipantID then
            return ts.Participants.GetGetCurrentParticipantID()
        end
        return nil
    end)
    if ok and type(id) == "number" then return id, "get" end
    ok, id = pcall(function()
        if ts.Participants and ts.Participants.GetCurrentParticipantID then
            return ts.Participants.GetCurrentParticipantID
        end
        return nil
    end)
    if ok and type(id) == "number" then return id, "property" end
    return nil, "unavailable"
end

local function participant_key()
    local id = participant_id()
    if id then return tostring(id) end
    return "?"
end

local function marker_exists(path)
    local ok, f = pcall(function() return io.open(path, "r") end)
    if ok and f then
        pcall(function() f:close() end)
        return true
    end
    return false
end

local SNAPSHOT_MAX_FILES = __SNAPSHOT_MAX__
local SNAPSHOT_FP_LEVELS = { __SNAPSHOT_LEVELS__ }

local function snapshot_hash(text)
    -- FNV-1a style byte mix over the concatenated key string, rendered as
    -- eight hex digits. Identical input, identical token, every process.
    local h = 2166136261
    for i = 1, #text do
        h = (h ~ text:byte(i)) * 16777619 % 4294967296
    end
    return string.format("%08x", h)
end

local function snapshot_seed_part()
    local ok, v = pcall(function() return ts.GameSetup.GetRandomSeed() end)
    if ok and v ~= nil then return tostring(v) end
    return "na"
end

local function snapshot_company_part()
    local ok, v = pcall(function() return ts.GameSetup.GetCompanyName() end)
    if ok and v ~= nil and tostring(v) ~= "" then return tostring(v) end
    return "na"
end

-- Per-save ID flags (Part A): 16 invisible FeatureUnlock assets in SBR's
-- reserved band, one bit each, stored in the save's own unlock state.
-- They are in NO hide set, NEVER_UNLOCK, CONTENT_ITEMS or ALWAYS set:
-- any relock of any bit rewrites this save's ID. Read before written.
local SAVEID_FLAGS = { __SAVEID_FLAGS__ }
local saveid_memory = nil -- ID drawn this pass; Net writes land late.
local saveid_verified = nil

local function saveid_read()
    -- All 16 flags read first, then the value. Returns (value, complete):
    -- value 0 means no ID minted yet (all locked) or unreadable flags.
    local value = 0
    local complete = true
    for i = 1, #SAVEID_FLAGS do
        local ok, v = pcall(function() return ts.Unlock.GetIsUnlocked(SAVEID_FLAGS[i]) end)
        if not ok then complete = false
        elseif v == true or v == 1 then value = value + (1 << (i - 1)) end
    end
    return value, complete
end

local function saveid_ensure()
    -- Mint on first capture in this save: all locked -> draw 1..65535
    -- (never 0), SetUnlockNet the 1-bits, keep the in-memory value for
    -- this pass and verify on a later pass. Creative never calls this
    -- (Part A decision: creative does not key snapshots).
    local read_back, complete = saveid_read()
    if read_back ~= 0 then
        saveid_memory = read_back
        saveid_verified = complete and 1 or 0
        return read_back
    end
    if saveid_memory then
        -- Drawn earlier this process; Net writes may not have landed.
        local again, complete2 = saveid_read()
        saveid_verified = (again == saveid_memory and complete2) and 1 or 0
        return saveid_memory
    end
    local drawn = 0
    local tries = 0
    while drawn == 0 and tries < 8 do
        tries = tries + 1
        local ok, r = pcall(function() return math.random(1, 65535) end)
        if ok and type(r) == "number" then drawn = math.floor(r) end
        if drawn == 0 then
            local ok2, t = pcall(function() return os.time() end)
            if ok2 and type(t) == "number" then drawn = (t % 65535) + 1 end
        end
    end
    if drawn == 0 then drawn = 1 end
    saveid_memory = drawn
    saveid_verified = 0
    for i = 1, #SAVEID_FLAGS do
        if drawn & (1 << (i - 1)) ~= 0 then
            local ok, err = pcall(ts.Unlock.SetUnlockNet, SAVEID_FLAGS[i])
            if not ok then note_fail(SAVEID_FLAGS[i], "saveid_write:" .. tostring(err)) end
        end
    end
    return drawn
end

local function saveid_hex()
    local v = saveid_memory or 0
    return string.format("%04x", v)
end

local function snapshot_fingerprint()
    -- Key: participant | saveID | seed | company, hashed. "na" parts
    -- still hash deterministically; a save whose getters all fail
    -- collides with itself only, which is the safe direction. The
    -- saveID is read (never written) here so restore also keys right;
    -- only apply's capture mints (saveid_ensure before capture).
    local seed, company = snapshot_seed_part(), snapshot_company_part()
    if seed == "na" then
        note_probe("snapshot", "fingerprint_seed:unavailable")
    end
    if company == "na" then
        note_probe("snapshot", "fingerprint_company:unavailable")
    end
    local id = saveid_memory
    if id == nil then
        local read_back = saveid_read()
        if read_back ~= 0 then id = read_back end
    end
    local idpart = id and string.format("%04x", id) or "none"
    return snapshot_hash(participant_key() .. "|" .. idpart .. "|" .. seed .. "|" .. company)
end

local function snapshot_fp_levels()
    -- Max-ever population per host level right now, read-only. A level
    -- the game will not answer for is omitted (never invented as 0).
    local out = {}
    for i = 1, #SNAPSHOT_FP_LEVELS do
        local lvl = SNAPSHOT_FP_LEVELS[i]
        local ok, v = pcall(function()
            return ts.Economy.GetMaxReachedPopulationCount(lvl) end)
        if ok and type(v) == "number" then out[lvl] = v end
    end
    return out
end

local function snapshot_fp_line(levels)
    -- "fp=<level>=<count>,..." in emitted level order, deterministic.
    local parts = {}
    for i = 1, #SNAPSHOT_FP_LEVELS do
        local lvl = SNAPSHOT_FP_LEVELS[i]
        local v = levels[lvl]
        if v ~= nil then parts[#parts + 1] = tostring(lvl) .. "=" .. tostring(v) end
    end
    return "fp=" .. table.concat(parts, ",")
end

local function snapshot_fp_parse(line)
    -- Inverse of snapshot_fp_line. Unknown or malformed entries drop out.
    local out = {}
    if type(line) ~= "string" then return out end
    local body = line:match("^fp=(.*)$")
    if not body then return out end
    for pair in body:gmatch("[^,]+") do
        local lvl, cnt = pair:match("^(%d+)=(%-?%d+)$")
        if lvl then out[tonumber(lvl)] = tonumber(cnt) end
    end
    return out
end

local function snapshot_fp_shrunk(recorded, current)
    -- True when any current max-ever count is lower than recorded: the
    -- file belongs to a different save (max-ever only grows within one).
    for lvl, cnt in pairs(recorded) do
        local now = current[lvl]
        if now ~= nil and now < cnt then return true end
    end
    return false
end

local function snapshot_file_for(key, token)
    return "logs/sbr_snapshot_" .. tostring(key) .. "_" .. tostring(token) .. ".txt"
end

local SNAPSHOT_INDEX = "logs/sbr_snapshot_index.txt"

local function snapshot_list(key)
    -- (defined early; reads the index file -- see SNAPSHOT_LUA_HELPERS_LATE
    -- spliced after the log block for the cap and re-hide passes)
    -- Every snapshot file for this participant (any fingerprint), with
    -- its header time, for the oldest-first cap. Anno Lua has no
    -- directory listing and io.popen is nil in game, so the writer
    -- keeps an index file (one fingerprint token per line, newest last)
    -- and this reads that. Lines whose files vanished drop out.
    local out = {}
    local ikey = tostring(key)
    local f = io.open(SNAPSHOT_INDEX, "r")
    if not f then return out end
    local data = f:read("*a") f:close()
    if type(data) ~= "string" then return out end
    for line in data:gmatch("[^\r\n]+") do
        local k, token = line:match("^(.-)|([^|]*)$")
        if k == ikey and token and token ~= "" then
            local path = snapshot_file_for(ikey, token)
            if marker_exists(path) then
                local at = 0
                local ff = io.open(path, "r")
                if ff then
                    local head = ff:read("*l") ff:close()
                    if head then at = tonumber(head:match("|(%-?%d+)|")) or 0 end
                end
                out[#out + 1] = { path = path, at = at, token = token }
            end
        end
    end
    table.sort(out, function(a, b) return a.at < b.at end)
    return out
end

local function snapshot_index_add(key, token)
    -- Append this capture's token to the index (newest last). The index
    -- is rewritten deduped so a recapture of the same save refreshes
    -- its position instead of duplicating the line.
    local ikey = tostring(key)
    local kept = {}
    local seen = {}
    local f = io.open(SNAPSHOT_INDEX, "r")
    if f then
        local data = f:read("*a") f:close()
        if type(data) == "string" then
            for line in data:gmatch("[^\r\n]+") do
                local k, tk = line:match("^(.-)|([^|]*)$")
                local id = (k or "") .. "|" .. (tk or "")
                if k == ikey and tk ~= token and not seen[id] then
                    seen[id] = true
                    kept[#kept + 1] = line
                end
            end
        end
    end
    kept[#kept + 1] = ikey .. "|" .. token
    pcall(function()
        local out = io.open(SNAPSHOT_INDEX, "w")
        if out then
            out:write(table.concat(kept, "\n") .. "\n")
            out:close()
        end
    end)
end

-- (SNAPSHOT_LUA_HELPERS_LATE follows: cap, spliced after LOG_LUA so
-- marker_now/note_fail/marker_exists are already declared. The re-hide
-- pass lives in the late helpers too, but only apply defines REHIDE_WATCH
-- non-empty; restore/creative emit an empty list. See render_log.)
local function snapshot_enforce_cap(key)
    -- Drop oldest-by-header-time files past the cap. Never touches the
    -- live file for the current fingerprint (the caller just wrote it
    -- newest, so it sorts last; a same-second tie keeps it by keeping
    -- the newest-written name, which snapshot_write returns).
    local files = snapshot_list(key)
    while #files > SNAPSHOT_MAX_FILES do
        local oldest = table.remove(files, 1)
        local ok, err = pcall(function()
            local rok, rerr = os.remove(oldest.path)
            if not rok then error(tostring(rerr or "remove failed")) end
        end)
        if not ok then
            note_fail(oldest.path, "snapshot_cap:" .. tostring(err))
            break
        end
    end
end

-- Watch list for SBR-21 re-hide (see APPLY_LUA): hide-set GUIDs a third
-- party trigger can unlock, generated offline in plan_emission. Read
-- first, right after a write never. Empty means no re-hide pass.
local REHIDE_WATCH = { __REHIDE_WATCH__ }
local REHIDE_INTERVAL = 10
local REHIDE_FULL_INTERVAL = 60

local function rehide_stamp()
    return math.floor((marker_now() or 0) / REHIDE_INTERVAL) * REHIDE_INTERVAL
end

local function rehide_due(path, interval)
    -- Elapsed check via the stamp file at `path` (last run's wall
    -- clock): due when no stamp exists or at least `interval` seconds
    -- passed since it. Anchored to the last run, not a wall bucket, so
    -- a pass entering at any second still runs once promptly and then
    -- at most every `interval`. No clock: due.
    local now = marker_now()
    if not now then return true end
    local ok, f = pcall(function() return io.open(path, "r") end)
    if ok and f then
        local rok, data = pcall(function() return f:read("*a") end)
        pcall(function() f:close() end)
        if rok and type(data) == "string" then
            local last = tonumber(data:match("^%s*(%-?%d+)"))
            if last and now - last >= 0 and now - last < interval then
                return false
            end
        end
    end
    pcall(function()
        local out = io.open(path, "w")
        if out then out:write(tostring(now) .. "\n") out:close() end
    end)
    return true
end

-- SBR's own unlock grants this pass, for the earned-inside guard (Part B):
-- an item SBR itself unlocked in the same pass, or the pass before, must
-- never be recorded as earned. Net writes land late, so a grant from the
-- previous pass can still read unlocked now. Set by apply before grants;
-- rotated each pass.
local sbr_granted_now = {}
local sbr_granted_prev = {}

local function rehide_pass(hide_items)
    -- SBR-21 + Part B: relock watch-list items a third-party trigger
    -- unlocked while the player sits inside the Enclave. Full hide-set
    -- relock at most every 60 s; watch items every 10 s. Read BEFORE
    -- write in each pass. Every hide-set item found unlocked is a
    -- genuine earn (a game trigger fired during the stay): append it
    -- to this save's snapshot as earned_inside, then relock it so it
    -- stays hidden inside. Restore replays recorded + earned_inside.
    -- Guard: never record an item SBR itself granted this pass or the
    -- pass before (late Net writes), and never NEVER_UNLOCK/CONTENT.
    if not hide_items then return 0 end
    local n = 0
    local earned = {}
    local function relock_if_unlocked(g)
        local ok, v = pcall(function() return ts.Unlock.GetIsUnlocked(g) end)
        if ok and (v == true or v == 1) then
            if not sbr_granted_now[g] and not sbr_granted_prev[g]
                    and not NEVER_UNLOCK_LOOKUP[g]
                    and not CONTENT_LOOKUP[g] then
                earned[#earned + 1] = g
            end
            local wok, werr = pcall(ts.Unlock.SetRelockNet, g)
            if wok then n = n + 1 else note_fail(g, "rehide:" .. tostring(werr)) end
        end
    end
    local full = rehide_due("logs/sbr_rehide_full.stamp", REHIDE_FULL_INTERVAL)
    if full then
        for i = 1, #hide_items do relock_if_unlocked(hide_items[i]) end
    elseif rehide_due("logs/sbr_rehide_watch.stamp", REHIDE_INTERVAL) then
        for i = 1, #REHIDE_WATCH do relock_if_unlocked(REHIDE_WATCH[i]) end
    end
    if #earned > 0 then
        snapshot_append_earned(participant_key(), earned)
    end
    return n
end

'''
# Split point: everything above `snapshot_enforce_cap` stays in the early
# helpers (before LOG_LUA); cap + re-hide move to the late helpers.
_EARLY_SPLIT = "local function snapshot_enforce_cap(key)"

# ---------------------------------------------------------------------------
# Runtime log and file helpers. Copied from the proven MenuGate output. Only the
# header constants and the debug-off path are parameterised; every function
# body is byte-identical to the proven block.
# ---------------------------------------------------------------------------
LOG_LUA = r'''-- ---------------------------------------------------------------------------
-- Runtime log and file helpers. Writes logs/sbr.log next to the game's other
-- logs. One line per state change; an identical script+session+branch+marker+
-- failed repeat inside 60 s is skipped, so the 2 s re-fire does not spam.
-- Rotates to logs/sbr.prev.log at 256 KB and keeps one backup. Every file call
-- runs inside pcall(function() ... end), so a missing io or os table cannot
-- break the gate. Create logs/sbr_debug.off to silence it.
--
-- Restore markers are stamped "v2|<signature>|<os.time>". A marker only counts
-- when the signature (script ident + item count) matches and it is younger
-- than MARKER_AGE seconds. Empty, garbled, foreign and stale markers are
-- treated as absent, so a marker that survives a failed removal expires
-- instead of latching a restore off forever.
-- ---------------------------------------------------------------------------
local IDENT = "__IDENT__"
local LOGFILE = "__LOGFILE__"
local LOGBACKUP = "__LOGBACKUP__"
local LOGCURSOR = "__LOGCURSOR__"
local LOGLIMIT = __LIMIT__
local LOGWINDOW = __WINDOW__
local MARKER_AGE = __MARKERAGE__
local NAMED_SESSIONS = { __NAMED__ }
local KNOWN_SESSIONS = {
__KNOWN__
}

-- Startup line identity. BUILD and REGISTRY_HASH come from the registry at
-- emit time; SESSION_COUNT is the number of real sessions in the build.
local BUILD = "__BUILD__"
local SESSION_COUNT = __SESSIONS__
local REGISTRY_HASH = "__REGISTRY__"

-- fails/note_fail and marker_exists moved up into the snapshot helpers
-- (before LOG_LUA); see SNAPSHOT_LUA_HELPERS. Do not redeclare them here.

local function log_stamp()
    local ok, s = pcall(function() return os.date("!%Y-%m-%d %H:%M:%S") end)
    if ok and type(s) == "string" and s ~= "" then return s end
    return "0000-00-00 00:00:00"
end

local function log_now()
    local ok, t = pcall(function() return os.time() end)
    if ok and type(t) == "number" then return t end
    return nil
end

local function log_disabled()
    local ok, f = pcall(function() return io.open("__DEBUGOFF__", "r") end)
    if ok and f then
        pcall(function() f:close() end)
        return true
    end
    return false
end

-- ---------------------------------------------------------------- markers --
-- marker_exists moved up into the snapshot helpers (before LOG_LUA).

-- participant_id/participant_key moved up into the snapshot helpers
-- (before LOG_LUA); see SNAPSHOT_LUA_HELPERS.

-- The log form names the accessor that answered, so a broken binding is
-- visible in sbr.log instead of silently sharing a marker.
local function participant_label()
    local id, source = participant_id()
    if id then return tostring(id) .. "(" .. source .. ")" end
    return "?(" .. source .. ")"
end

local function marker_sig_of(count)
    return IDENT .. "|" .. tostring(count) .. "|" .. participant_key()
end

local function marker_now()
    local ok, t = pcall(function() return os.time() end)
    if ok and type(t) == "number" then return t end
    return nil
end

local function marker_valid(path, sig, limit)
    local ok, f = pcall(function() return io.open(path, "r") end)
    if not (ok and f) then return false end
    local rok, data = pcall(function() return f:read("*a") end)
    pcall(function() f:close() end)
    if not (rok and type(data) == "string") then return false end
    local msig, at = data:match("^v2|(.*)|(%-?%d+)%s*$")
    if not msig or msig ~= sig then return false end
    local n = tonumber(at)
    if not n or n <= 0 then return false end
    local now = marker_now()
    if not now then return false end
    local age = now - n
    if age < 0 or age > limit then return false end
    return true
end

local function marker_write(path, sig, at)
    local ok, err = pcall(function()
        local out = io.open(path, "w")
        if not out then error("cannot open for write") end
        out:write("v2|" .. tostring(sig) .. "|" .. tostring(at) .. "\n")
        out:close()
    end)
    if not ok then note_fail(path, "marker_write:" .. tostring(err)) end
end

-- Removing a marker must never latch a restore off. If the file cannot be
-- deleted, overwrite it with an invalid stamp so the next restore still runs.
-- A failed write here is logged and the age limit bounds the damage.
local function marker_remove(path)
    if not marker_exists(path) then return end
    local ok, err = pcall(function()
        local rok, rerr = os.remove(path)
        if not rok then error(tostring(rerr or "remove failed")) end
    end)
    if ok then return end
    note_fail(path, "marker_remove:" .. tostring(err))
    marker_write(path, "invalidated", 0)
end

-- -------------------------------------------------------------------- log --
local function log_rotate(path, backup)
    local LOGFILE, LOGBACKUP = path or LOGFILE, backup or LOGBACKUP
    local ok, f = pcall(function() return io.open(LOGFILE, "r") end)
    if not (ok and f) then return end
    local sok, size = pcall(function() return f:seek("end") end)
    pcall(function() f:close() end)
    if not (sok and type(size) == "number" and size >= LOGLIMIT) then return end
    -- Rename first. A successful rename is what replaces the old backup, so a
    -- failed rename can never leave the log path missing.
    local rok = pcall(function()
        local r, e = os.rename(LOGFILE, LOGBACKUP)
        if not r then error(tostring(e or "rename failed")) end
    end)
    if rok then return end
    -- A filesystem that refuses to overwrite the backup: drop it and retry.
    local dropped = pcall(function()
        local r, e = os.remove(LOGBACKUP)
        if not r then error(tostring(e or "remove failed")) end
    end)
    if dropped then
        pcall(function()
            local r, e = os.rename(LOGFILE, LOGBACKUP)
            if not r then error(tostring(e or "rename failed")) end
        end)
    end
end

-- Cursor: one "epoch|ident|session|branch|marker|failed=N" line per distinct
-- key, so two modules alternating every 2 s do not overwrite each other's
-- dedup state. It is rewritten through a temp file and renamed into place, so
-- an interrupted write cannot truncate the history.
local function log_state_read(key)
    local ok, f = pcall(function() return io.open(LOGCURSOR, "r") end)
    if not (ok and f) then return nil end
    local rok, data = pcall(function() return f:read("*a") end)
    pcall(function() f:close() end)
    if not (rok and type(data) == "string") then return nil end
    for line in data:gmatch("[^\r\n]+") do
        local at, k = line:match("^(%-?%d+)|(.*)$")
        if k == key then return tonumber(at) end
    end
    return nil
end

local function log_state_write(at, key)
    pcall(function()
        local kept = {}
        local f = io.open(LOGCURSOR, "r")
        if f then
            local data = f:read("*a")
            f:close()
            if type(data) == "string" then
                for line in data:gmatch("[^\r\n]+") do
                    local k = line:match("^%-?%d+|(.*)$")
                    if k ~= key then kept[#kept + 1] = line end
                end
            end
        end
        kept[#kept + 1] = tostring(at or 0) .. "|" .. key
        while #kept > 48 do table.remove(kept, 1) end
        local tmp = LOGCURSOR .. ".tmp"
        local out = io.open(tmp, "w")
        if out then
            out:write(table.concat(kept, "\n") .. "\n")
            out:close()
            local rok = os.rename(tmp, LOGCURSOR)
            if not rok then
                os.remove(LOGCURSOR)
                local r2 = os.rename(tmp, LOGCURSOR)
                if not r2 then os.remove(tmp) end
            end
        end
    end)
end

local function log_clean(value)
    local s = tostring(value or "")
    s = s:gsub("[%c]", " ")
    s = s:gsub("|", "/")
    if #s > 120 then s = s:sub(1, 120) end
    return s
end

-- Display label for a session GUID. KNOWN_SESSIONS is emitted from emit.py's
-- single KNOWN_SESSION_NAMES dict plus the registered session fragments; this
-- affects LOG TEXT ONLY. It never changes branch, via, marker, item actions,
-- dedupe or rotation, and a GUID not in the table still restores exactly as
-- before and logs as `unregistered`.
local function session_name(num)
    local n = tonumber(num)
    if not n then return tostring(num) end
    local name = KNOWN_SESSIONS[n]
    if name then return tostring(num) .. "(" .. name .. ")" end
    return tostring(num) .. "(unregistered)"
end

local function gate_log(sid, branch, via, marker, items, okc, extra)
    if log_disabled() then return end
    -- The failed count is part of the key: a successful hide must never mask a
    -- failed one with the same key. With no clock, dedupe is skipped entirely.
    local extra_key = ""
    if extra then extra_key = "|" .. table.concat(extra, "|") end
    local key = IDENT .. "|" .. tostring(sid) .. "|" .. tostring(branch)
        .. "|" .. tostring(marker) .. "|failed=" .. tostring(#fails) .. extra_key
    local now = log_now()
    if now then
        local at = log_state_read(key)
        if at and (now - at) < LOGWINDOW then return end
    end
    local parts = {
        log_stamp(),
        IDENT,
        "session=" .. session_name(sid),
        "branch=" .. tostring(branch),
        "via=" .. tostring(via),
        "marker=" .. tostring(marker),
        "items=" .. tostring(items),
        "ok=" .. tostring(okc),
        "failed=" .. tostring(#fails),
    }
    if extra then
        for i = 1, #extra do
            parts[#parts + 1] = extra[i]
        end
    end
    for i = 1, #fails do
        if i > 5 then
            parts[#parts + 1] = "..."
            break
        end
        parts[#parts + 1] = "fail=" .. tostring(fails[i][1]) .. ":" .. log_clean(fails[i][2])
    end
    -- Optional-probe findings ride as note= (hotfix): visible, never
    -- counted in failed=, never blocking the marker.
    for i = 1, #notes do
        if i > 5 then
            parts[#parts + 1] = "..."
            break
        end
        parts[#parts + 1] = "note=" .. tostring(notes[i][1]) .. ":" .. log_clean(notes[i][2])
    end
    local line = table.concat(parts, " | ")
    log_rotate()
    local wrote = false
    pcall(function()
        local f = io.open(LOGFILE, "a")
        if f then
            f:write(line .. "\n")
            f:close()
            wrote = true
        end
    end)
    -- Only remember the line once it was actually appended, so a failed append
    -- cannot suppress the next report.
    if wrote and now then log_state_write(now, key) end
end

-- ---------------------------------------------------------------------------
-- Entry snapshot. Written by sbr_apply (normal mode only) before this entry's
-- first relock, read by sbr_restore on departure. It records every restore
-- ITEMS GUID that read unlocked on entry, so departure can hand back exactly
-- what the player had instead of re-registering completed one-shot triggers
-- (which never refire). File: logs/sbr_snapshot_<participant>_<fingerprint>.txt
-- (one per save, at most SNAPSHOT_MAX_FILES; §5) --
-- header "v1|participant|registry|session|time|count|fingerprint", then
-- "tries=", then "fp=<level>=<count>,..." (max-ever per host level at
-- capture), then GUIDs the same way.
-- The header pattern and both header writers are generated in emit.py from
-- one field list (SNAPSHOT_HEADER_FIELDS), so reader and writer cannot drift.
-- A stale copy is archived next to it as .stale.txt (one copy kept); a
-- fingerprint mismatch is never archived, deleted or overwritten.
-- ---------------------------------------------------------------------------
local function snapshot_dir()
    return "logs"
end

local function snapshot_file(key)
    -- Pre-fingerprint name, kept only so the stale archive of an old
    -- build's file still renames. Live snapshots use snapshot_file_for.
    return "logs/sbr_snapshot_" .. tostring(key) .. ".txt"
end

-- The pattern is emitted from SNAPSHOT_HEADER_FIELDS in emit.py: it matches
-- exactly the header both writers below produce.
local SNAPSHOT_HEADER_PATTERN = "__SNAPSHOT_PATTERN__"
local SNAPSHOT_STALE_SUFFIX = ".stale"

local function snapshot_read(key, token)
    -- `token` selects this save's file. With no token (legacy callers and
    -- the tries rewrite of an already-located file) the bare name is
    -- tried; a fingerprinted file is found through its header field.
    local path = token and snapshot_file_for(key, token) or snapshot_file(key)
    if not marker_exists(path) and token then
        -- Fall back to scanning this participant's files for the header
        -- fingerprint, so a renamed or retimestamped file still matches.
        for _, entry in ipairs(snapshot_list(key)) do
            local f = io.open(entry.path, "r")
            if f then
                local head = f:read("*l") f:close()
                local tk = head and head:match("|([^|]*)\n?$")
                -- head has no newline with *l; take the last field.
                local last = head and head:match(".*|([^|]*)$")
                if last == tostring(token) then path = entry.path break end
            end
        end
    end
    if not marker_exists(path) then return nil end
    local ok, f = pcall(function() return io.open(path, "r") end)
    if not (ok and f) then return nil end
    local rok, data = pcall(function() return f:read("*a") end)
    pcall(function() f:close() end)
    if not (rok and type(data) == "string") then return nil end
    local part, reg, sess, at, count, token = data:match(SNAPSHOT_HEADER_PATTERN)
    if not part or part ~= tostring(key) then return nil end
    if token and token ~= "" and tostring(token) ~= snapshot_fingerprint() then
        -- Another save's file that happens to share this path: never
        -- use it, never delete it. (Path and token normally agree.)
        return nil
    end
    local lines = {}
    for line in data:gmatch("[^\r\n]+") do lines[#lines + 1] = line end
    local guids = {}
    local seen = {}
    -- Line 1 header, line 2 tries=, line 3 fp= (when present), then GUIDs.
    local body_at = 3
    local fp_line = nil
    if lines[3] and lines[3]:find("^fp=", 1, false) then
        fp_line = lines[3]
        body_at = 4
    end
    for i = body_at, #lines do
        local tok = lines[i]
        if tok:match("^%d+$") and not seen[tok] then
            seen[tok] = true
            guids[#guids + 1] = tonumber(tok)
        end
    end
    local tries = tonumber(data:match("\ntries=(%d+)")) or 0
    -- Earned-inside GUIDs ride as one trailing line (brief 100000 Part B):
    -- "earned_inside=<g>,<g>,..." after the recorded GUIDs. Absent = none.
    local earned = {}
    local eline = data:match("\nearned_inside=([^\r\n]*)")
    if eline then
        for tok in eline:gmatch("%d+") do earned[#earned + 1] = tonumber(tok) end
    end
    local declared = tonumber(count)
    if declared and #guids ~= declared then
        -- Truncated or hand-edited file: trust the GUIDs that parsed, the
        -- count only guards against a half-written capture.
        note_fail(path, "snapshot_count:" .. tostring(declared) .. "~" .. tostring(#guids))
    end
    return { file = path, registry = reg, session = sess, at = tonumber(at) or 0,
        fingerprint = token, fp = snapshot_fp_parse(fp_line),
        guids = guids, earned = earned, tries = tries }
end

-- Move the live snapshot to its stale archive: logs/sbr_snapshot_<p>.stale.txt
-- (or the fingerprinted twin), replacing the one previous stale copy. Used
-- only when the sentinel state proves the hide set is not applied, so the
-- recorded unlocks belong to a different context (another save or an
-- aborted trip). Never called on a snapshot the current entry still owns,
-- and never on a fingerprint-mismatching file (restore guards that).
local function snapshot_archive_stale(key, token)
    local path = token and snapshot_file_for(key, token) or snapshot_file(key)
    if not marker_exists(path) then return end
    local ok, err = pcall(function()
        local stale = path:gsub("%.txt$", SNAPSHOT_STALE_SUFFIX .. ".txt")
        if stale == path then error("stale path unchanged") end
        local rok, rerr = os.rename(path, stale)
        if not rok then error(tostring(rerr or "rename failed")) end
    end)
    if not ok then note_fail(path, "snapshot_archive:" .. tostring(err)) end
end

local function snapshot_header_line(key, reg, sess, at, count, token)
    -- One writer for every header: the fields are exactly the ones
    -- SNAPSHOT_HEADER_FIELDS names in emit.py, joined the same way.
    return "v1|" .. tostring(key) .. "|" .. tostring(reg) .. "|"
        .. tostring(sess) .. "|" .. tostring(at) .. "|" .. tostring(count)
        .. "|" .. tostring(token or "") .. "\n"
end

local function snapshot_write(key, sess, guids)
    local token = snapshot_fingerprint()
    local path = snapshot_file_for(key, token)
    local ok, err = pcall(function()
        local out = io.open(path, "w")
        if not out then error("cannot open for write") end
        local now = marker_now() or 0
        out:write(snapshot_header_line(key, REGISTRY_HASH, sess, now, #guids, token))
        out:write("tries=0\n")
        out:write(snapshot_fp_line(snapshot_fp_levels()) .. "\n")
        for i = 1, #guids do out:write(tostring(guids[i]) .. "\n") end
        out:close()
    end)
    if not ok then note_fail(path, "snapshot_write:" .. tostring(err)) end
    if ok then
        snapshot_index_add(key, token)
        -- snapshot_enforce_cap is defined in the late helpers (after
        -- LOG_LUA), so the caller (apply body) runs it. See APPLY_LUA.
    end
    return ok
end

local function snapshot_remove(key, token)
    local path = token and snapshot_file_for(key, token) or snapshot_file(key)
    if not marker_exists(path) then return end
    local ok, err = pcall(function()
        local rok, rerr = os.remove(path)
        if not rok then error(tostring(rerr or "remove failed")) end
    end)
    if ok then return end
    note_fail(path, "snapshot_remove:" .. tostring(err))
    -- Invalidate in place so a stale file never replays twice.
    pcall(function()
        local out = io.open(path, "w")
        if out then out:write("v0|invalidated|0\n") out:close() end
    end)
end

local function snapshot_write_tries(key, tries)
    -- Rewrite the header's tries counter in place, GUIDs untouched, so the
    -- verify budget survives a reload. A missing file is a no-op. The
    -- fingerprint line rides along untouched in its recorded form.
    local path = snapshot_file_for(key, snapshot_fingerprint())
    local snap = snapshot_read(key, snapshot_fingerprint())
    if not snap then return end
    path = snap.file or path
    local ok, err = pcall(function()
        local out = io.open(path, "w")
        if not out then error("cannot open for write") end
        local now = marker_now() or snap.at or 0
        out:write(snapshot_header_line(key, snap.registry, snap.session, now,
            #snap.guids, snap.fingerprint))
        out:write("tries=" .. tostring(tries) .. "\n")
        out:write(snapshot_fp_line(snap.fp or {}) .. "\n")
        for i = 1, #snap.guids do out:write(tostring(snap.guids[i]) .. "\n") end
        if snap.earned and #snap.earned > 0 then
            out:write("earned_inside=" .. table.concat(snap.earned, ",") .. "\n")
        end
        out:close()
    end)
    if not ok then note_fail(path, "snapshot_tries:" .. tostring(err)) end
end

local function snapshot_append_earned(key, guids)
    -- Append earned_inside GUIDs (unlocked by game triggers during the
    -- stay, found by the re-hide/full-relock passes) to this save's
    -- snapshot, deduped against the recorded set. Rewrite-in-place like
    -- snapshot_write_tries: header fields and fp line ride along in
    -- recorded form. No snapshot yet: nothing to append to (the entry
    -- capture owns creation); a missing file is a no-op.
    if not guids or #guids == 0 then return end
    local snap = snapshot_read(key, snapshot_fingerprint())
    if not snap then return end
    local seen = {}
    for i = 1, #snap.guids do seen[snap.guids[i]] = true end
    local merged = { (table.unpack or unpack)(snap.earned or {}) }
    for i = 1, #merged do seen[merged[i]] = true end
    local added = 0
    for i = 1, #guids do
        if not seen[guids[i]] then
            seen[guids[i]] = true
            merged[#merged + 1] = guids[i]
            added = added + 1
        end
    end
    if added == 0 then return end
    local path = snap.file or snapshot_file_for(key, snapshot_fingerprint())
    local ok, err = pcall(function()
        local out = io.open(path, "w")
        if not out then error("cannot open for write") end
        local now = marker_now() or snap.at or 0
        out:write(snapshot_header_line(key, snap.registry, snap.session, now,
            #snap.guids, snap.fingerprint))
        out:write("tries=" .. tostring(snap.tries or 0) .. "\n")
        out:write(snapshot_fp_line(snap.fp or {}) .. "\n")
        for i = 1, #snap.guids do out:write(tostring(snap.guids[i]) .. "\n") end
        out:write("earned_inside=" .. table.concat(merged, ",") .. "\n")
        out:close()
    end)
    if not ok then note_fail(path, "snapshot_earned:" .. tostring(err)) end
end

local function snapshot_guids(items)
    local got = {}
    for i = 1, #items do
        local ok, v = pcall(function() return ts.Unlock.GetIsUnlocked(items[i]) end)
        if ok and (v == true or v == 1) then got[#got + 1] = items[i] end
    end
    return got
end

local function snapshot_state()
    -- "none" with no usable snapshot for THIS save's fingerprint,
    -- "exists" with a parseable one. Never reads lock state: this is the
    -- cheap probe that decides capture vs skip. Another save's file is
    -- invisible here (different name, different token) and untouched.
    local key = participant_key()
    local token = snapshot_fingerprint()
    local snap = snapshot_read(key, token)
    if snap then return "exists", snap end
    return "none", nil
end

local function snapshot_foreign_exists(key)
    -- True when a snapshot file for this participant exists that is NOT
    -- this save's: another save quit inside an Enclave and its file was
    -- kept. Used only to decide archive-vs-keep in apply; never deletes.
    local mine = snapshot_file_for(key, snapshot_fingerprint())
    for _, entry in ipairs(snapshot_list(key)) do
        if entry.path ~= mine then return true end
    end
    return false
end

local function session_guid()
    local active = nil
    pcall(function() active = session.getSessionGUID() end)
    local n = tonumber(active)
    if n then return tostring(n), n end
    return "unknown", nil
end

local function via_for(sid_num)
    for i = 1, #NAMED_SESSIONS do
        if sid_num == NAMED_SESSIONS[i] then return "named" end
    end
    return "generic"
end

-- One load line per build. A missing or stale library is then diagnosable
-- from sbr.log alone. The cursor collapses the 2 s re-fire to at most one
-- line per MARKER_AGE, so a game session logs it once at load.
local function startup_log()
    if log_disabled() then return end
    local key = IDENT .. "|startup|" .. BUILD .. "|" .. REGISTRY_HASH
    local now = log_now()
    if now then
        local at = log_state_read(key)
        if at and (now - at) < MARKER_AGE then return end
    end
    local line = table.concat({
        log_stamp(),
        "sbr",
        "script=" .. IDENT,
        "build=" .. BUILD,
        "sessions=" .. tostring(SESSION_COUNT),
        "registry=" .. REGISTRY_HASH,
    }, " | ")
    log_rotate()
    local wrote = false
    pcall(function()
        local f = io.open(LOGFILE, "a")
        if f then
            f:write(line .. "\n")
            f:close()
            wrote = true
        end
    end)
    if wrote and now then log_state_write(now, key) end
end

startup_log()
'''

# The fingerprint/rehide helpers must be defined BEFORE snapshot_read (in
# LOG_LUA) uses them, so render_log splices them right after startup_log()
# -- wait, LOG_LUA ends with it; instead the helpers are PREPENDED to the
# log block in render_log. See render_log.

# Watch history lives in the append-only diagnostic log, never a game marker
# or a Lua global. Separate script invocations need not share a Lua state.
WATCH_LUA = r'''-- watch1 begin
local watch_file = "logs/sbr_watch.log"
local watch_backup = "logs/sbr_watch.prev.log"
local watch_items = {
    {101275, "Fire Department"}, {101274, "Police"},
    {5405, "Artista Residence"}, {5806, "Ballsports Chain"},
    {5807, "AssetPool Ballsports"}, {5466, "Artista tier"},
    {133496, "Orchard: Jam"}, {1742004391, "Ice Building Menu (NW)"},
    {1742004388, "Ice Depot (NW)"}, {1742004372, "Coastal Ice Storage (NW)"},
    {1742004378, "Ice Storage (NW)"}, {1742004597, "Ice-distribution Service (NW)"},
    {269602, "Palace Ministry"}, {1742100244, "Clean Water Pump (NW)"},
    {1010333, "Caoutchouc Farm"}, {500908, "Poncho Chain"},
}
local watch_levels = {
    {15000005, "Jornaleros"}, {15000006, "Obreros"}, {5403, "Artistas"},
    {601379, "Tourists"}, {15000000, "Farmers"}, {15000001, "Workers"},
    {112643, "Technicians"},
}
-- SBR-3 probe (read-only): do ornament tabs show inside an Enclave?
-- Five plain ornament leaves from the Colony01 master scan, plus their
-- category. Logged unlocked= on entry (apply:pre) and after the relock
-- pass (apply:post/inside) inside Marudia; no write ever.
local watch_ornaments = {
    {7085, "Beach Ornament Shop 01"}, {7178, "Beach Ornament Shop 02"},
    {7179, "Beach Ornament Dressing Room"}, {7180, "Beach Ornament Baywatch"},
    {7181, "Beach Ornament Picknick Blanket 01"},
    {500151, "SA Ornament Menu DLCs (category)"},
}
-- SBR-4 probe (read-only): does the pool relock fan out to members?
-- The Ballsports pool that sits in the hide set, plus three members.
-- The apply pass relocks the pool itself; these rows only READ state
-- on entry and after that pass, so tomorrow's log answers it.
local watch_pool = {
    {5807, "AssetPool Ballsports (pool)"},
    {5806, "Ballsports Chain (member)"},
    {101276, "Obreros Residence (member)"},
    {101284, "Ballsports Stadium (member)"},
}

local function watch_value(ok, value)
    if not ok then return "error:" .. log_clean(value) end
    return type(value) .. ":" .. log_clean(tostring(value))
end

local function watch_unlock(g)
    return ts.Unlock.GetIsUnlocked(g)
end

local function watch_trigger(g)
    return ts.ToolOneDataHelper.GetUnlockTriggerForAsset(g)
end

local function watch_peak(g)
    return ts.Economy.GetMaxReachedPopulationCount(g)
end

local function watch_current(g)
    return ts.Economy.GetPopulationCount(g)
end

local function watch_label(row)
    return row[2] .. " (" .. tostring(row[1]) .. ")"
end

-- The most recent blocks also supply the visit boundary and cooldowns.
-- Read the previous generation only across a recent rotation.
local function watch_read(path)
    local f = io.open(path, "r")
    if not f then return "" end
    local ok, data = pcall(function() return f:read("*a") end)
    f:close()
    if not ok or type(data) ~= "string" then return "" end
    return (data:gsub("\r\n", "\n"))
end

local function watch_context(sid, mode)
    if log_disabled() then return end
    local now = log_now()
    if not now then return end
    local who = participant_label()
    local key = "session=" .. session_name(sid) .. " | mode=" .. mode
        .. " | participant=" .. who .. " | registry=" .. REGISTRY_HASH .. " | build=watch1"
    local ctx = {now=now, key=key, mode=mode, seen={}, sid=tonumber(sid), settle_seen=false}
    local data = watch_read(watch_file)
    local first = tonumber(data:match(" | at=(%d+) | "))
    if not first or now - first < 10 then data = watch_read(watch_backup) .. data end
    data = "\n" .. data
    local start = 1
    while start <= #data do
        local i, j, phase, at, label = data:find("\n([%a:]+) | at=(%d+) | ([^\n]- | build=watch1)[^\n]*\n", start)
        if not i then break end
        start = j + 1
        if label:find(" | participant=" .. who .. " | ", 1, true) then
            if phase == "apply:pre" or phase == "apply:post" or phase == "inside" then
                ctx.last = label
            elseif not HIDE_SETS[tonumber(label:match("^session=(%d+)"))] then
                ctx.last = label
            end
            if label == key then
                ctx.seen[phase] = tonumber(at)
                if phase == "inside" or phase == "apply:post" then
                    ctx.sample = j + 1
                    ctx.prefix = phase
                end
                if phase == "apply:pre" then ctx.sample = nil end
                if phase == "restore:post" then ctx.pending = true end
                if phase == "restore:settle" then ctx.pending = false ctx.settle_seen = true end
            end
        end
    end
    ctx.data = data
    return ctx
end

local function watch_due(ctx, phase)
    local at = ctx.seen[phase]
    return not at or ctx.now < at or ctx.now - at >= 10
end

local function watch_write(ctx, phase, extra, plan, lookups)
    if type(ctx) ~= "table" then return end
    local hidden = {}
    for _, g in ipairs(HIDE_SETS[ctx.sid] or {}) do hidden[g] = true end
    local rows = {}
    for _, row in ipairs(watch_items) do
        local g = row[1]
        local u = watch_value(pcall(watch_unlock, g))
        local ok, t = pcall(watch_trigger, g)
        local line = "item=" .. watch_label(row) .. " | unlocked=" .. u
            .. " | trigger=" .. watch_value(ok, t)
            .. " | in_hide_set=" .. (ctx.sid and tostring(hidden[g] or false) or "unknown")
        if plan then
            line = line .. plan(g, ok, t)
        elseif lookups then
            local pair = lookups[g]
            line = line .. " | first=" .. (pair[1] or "skipped")
                .. " | second=" .. (pair[2] or "skipped")
        end
        rows[#rows+1] = line
    end
    for _, row in ipairs(watch_levels) do
        rows[#rows+1] = "level=" .. watch_label(row)
            .. " | max=" .. watch_value(pcall(watch_peak, row[1]))
            .. " | current=" .. watch_value(pcall(watch_current, row[1]))
    end
    -- SBR-3/SBR-4 probes: reads only (GetIsUnlocked), at most once per
    -- arrival (hotfix §3.4): only the first block of this visit carries
    -- them; later blocks in the same visit skip the rows entirely.
    if not ctx.probed then
        ctx.probed = true
        for _, row in ipairs(watch_ornaments) do
            local u = watch_value(pcall(watch_unlock, row[1]))
            rows[#rows+1] = "ornament=" .. watch_label(row) .. " | unlocked=" .. u
        end
        for _, row in ipairs(watch_pool) do
            local u = watch_value(pcall(watch_unlock, row[1]))
            rows[#rows+1] = "pool=" .. watch_label(row) .. " | unlocked=" .. u
        end
    end
    local function body(prefix)
        return prefix .. " | " .. table.concat(rows, "\n" .. prefix .. " | ") .. "\n"
    end
    if phase == "inside" and ctx.sample then
        local previous = body(ctx.prefix)
        if ctx.data:sub(ctx.sample, ctx.sample + #previous - 1) == previous then return end
    end
    local header = phase .. " | at=" .. tostring(log_now() or ctx.now) .. " | " .. ctx.key
        .. " | utc=" .. log_stamp() .. (extra or "") .. "\n"
    local block = header .. body(phase)
    -- Watch rotation that really caps (hotfix §3.4): the old check
    -- read seek("end") on a file opened "r" -- when that returned nil
    -- the rename never ran and the log grew to 8.6 MB. Now: size by
    -- reading, rotate BEFORE append when size+block would pass 2 MB,
    -- and if the rename refuses (backup exists), drop the backup and
    -- retry; if still refused, truncate the live file instead of
    -- growing past the cap.
    do
        local size = 0
        local ok, f = pcall(function() return io.open(watch_file, "r") end)
        if ok and f then
            local rok, data = pcall(function() return f:read("*a") end)
            pcall(function() f:close() end)
            if rok and type(data) == "string" then size = #data end
        end
        if size + #block > 2097152 then
            local rotated = false
            local rok = pcall(function()
                local r, e = os.rename(watch_file, watch_backup)
                if not r then error(tostring(e or "rename failed")) end
                rotated = true
            end)
            if not rok or not rotated then
                pcall(function() os.remove(watch_backup) end)
                local rok2 = pcall(function()
                    local r, e = os.rename(watch_file, watch_backup)
                    if not r then error(tostring(e or "rename failed")) end
                    rotated = true
                end)
                if not rok2 or not rotated then
                    -- Last resort: truncate so the cap holds.
                    pcall(function()
                        local out = io.open(watch_file, "w")
                        if out then out:close() end
                    end)
                end
            end
        end
    end
    local out = io.open(watch_file, "a")
    if out then
        pcall(function() out:write(block) end)
        out:close()
    end
end

-- Part C runtime API dump (read-only probe, once per process).
-- Enumerates keys under the global ts table and the other globals to
-- depth 4, recording name + Lua type per key. Also calls the five
-- named getters from the Part C addendum (exact paths from the Lua
-- API index) and logs each return's type/tostring plus its keys to
-- depth 2 when it is a table/userdata. Calls nothing else, ever.
local DUMP_FILE = "logs/sbr_ts_dump.txt"
local DUMP_CAP = 2097152
local dump_done = false

local function dump_value_type(v)
    local ok, t = pcall(function() return type(v) end)
    if ok and type(t) == "string" then return t end
    return "unknown"
end

local function dump_keys(obj, prefix, depth, lines, budget)
    if budget.n <= 0 then return end
    local ok, iter = pcall(function() return pairs(obj) end)
    if not ok or type(iter) ~= "function" then return end
    local keys = {}
    local cok = pcall(function()
        for k in pairs(obj) do keys[#keys + 1] = k end
    end)
    if not cok then return end
    table.sort(keys, function(a, b) return tostring(a) < tostring(b) end)
    for i = 1, #keys do
        if budget.n <= 0 then return end
        local k = keys[i]
        local kok, v = pcall(function() return obj[k] end)
        local name = prefix .. "." .. tostring(k)
        if not kok then
            lines[#lines + 1] = name .. " | error:" .. log_clean(tostring(v))
            budget.n = budget.n - #name - 30
        else
            local t = dump_value_type(v)
            lines[#lines + 1] = name .. " | " .. t
            budget.n = budget.n - #name - 30
            if depth < 4 and (t == "table" or t == "userdata") then
                dump_keys(v, name, depth + 1, lines, budget)
            end
        end
    end
end

local function dump_getter(label, fn)
    local ok, ret = pcall(fn)
    if not ok then return label .. " | error:" .. log_clean(tostring(ret)) end
    local t = dump_value_type(ret)
    local line = label .. " | " .. t .. " | " .. log_clean(tostring(ret))
    if t == "table" or t == "userdata" then
        local keys = {}
        local kok = pcall(function()
            for k in pairs(ret) do keys[#keys + 1] = tostring(k) end
        end)
        if kok then
            table.sort(keys)
            line = line .. " | keys=" .. table.concat(keys, ",", 1, math.min(#keys, 64))
        end
    end
    return line
end

local function ts_dump_probe()
    -- Once per process: first apply pass only (apply script calls this).
    if dump_done then return end
    dump_done = true
    local lines = {}
    local budget = { n = DUMP_CAP }
    local function root_line(name, obj)
        if type(obj) == "nil" then
            lines[#lines + 1] = name .. " | nil (absent)"
            return
        end
        lines[#lines + 1] = name .. " | " .. dump_value_type(obj)
        budget.n = budget.n - #name - 40
        if dump_value_type(obj) == "table" or dump_value_type(obj) == "userdata" then
            dump_keys(obj, name, 1, lines, budget)
        end
    end
    root_line("ts", ts)
    root_line("session", session)
    root_line("game", game)
    -- The five named getters (addendum): exact paths from the index.
    -- GetSavegame / GetSavegameFetcher / GetSessionTransfer are ts.*
    -- functions; Savegame is a ts property; GetIsTransfering hangs off
    -- the SessionTransfer manager. Each call pcall-wrapped; nothing
    -- else is ever called by the probe.
    lines[#lines + 1] = dump_getter("call ts.GetSavegame()",
        function() return ts.GetSavegame() end)
    lines[#lines + 1] = dump_getter("call ts.GetSavegameFetcher()",
        function() return ts.GetSavegameFetcher() end)
    lines[#lines + 1] = dump_getter("call ts.Savegame",
        function() return ts.Savegame end)
    lines[#lines + 1] = dump_getter("call ts.GetSessionTransfer()",
        function() return ts.GetSessionTransfer() end)
    lines[#lines + 1] = dump_getter("call ts.SessionTransfer.GetIsTransfering()",
        function() return ts.SessionTransfer.GetIsTransfering() end)
    local text = table.concat(lines, "\n") .. "\n"
    if #text > DUMP_CAP then text = text:sub(1, DUMP_CAP) end
    pcall(function()
        local out = io.open(DUMP_FILE, "w")
        if out then out:write(text) out:close() end
    end)
end

-- Per-pass travelling signal (addendum): read on every apply/restore
-- pass so tomorrow's log shows whether a session transfer was live.
local function watch_transfering_tag()
    local ok, v = pcall(function() return ts.SessionTransfer.GetIsTransfering() end)
    if ok then return "transfering=" .. log_clean(tostring(v)) end
    return "transfering=unavailable"
end

'''

WATCH_APPLY_LUA = r'''local function watch_apply(sid, mode)
    -- Diagnostics only: every call inside pcall (addendum §7.2). A
    -- probe error can never break apply; the core never waits on it.
    local ctx = watch_context(sid, mode)
    if not ctx then return end
    if ctx.last ~= ctx.key or (not ctx.seen["apply:pre"] and not ctx.sample) then
        pcall(watch_write, ctx, "apply:pre")
        ctx.probed = true
        return ctx
    end
    if watch_due(ctx, "inside") and watch_due(ctx, "apply:post") then
        -- inside/post only on change: watch_write already suppresses an
        -- identical inside sample; the probe rows ride the first block.
        pcall(watch_write, ctx, "inside")
    end
end

'''

WATCH_RESTORE_LUA = r'''local watch_pairs = {}
for _, row in ipairs(watch_items) do watch_pairs[row[1]] = {} end

local function watch_route(plan, mode, g, ok, t)
    local branch = "direct"
    if plan.never[g] then branch = "never"
    elseif not plan.items[g] then branch = "outside"
    elseif mode ~= "creative" then
        if not ok then branch = "lookup-error"
        elseif tonumber(t) and tonumber(t) ~= 0 then branch = "register-trigger" end
    end
    return " | ITEMS=" .. tostring(plan.items[g] or false)
        .. " | NEVER_UNLOCK=" .. tostring(plan.never[g] or false)
        .. " | CONTENT_ITEMS=" .. tostring(plan.content[g] or false)
        .. " | branch=" .. branch
end

local function watch_restore(mode, items, never, content)
    local sid = session_guid()
    local ctx = watch_context(sid, mode)
    if not ctx then return end
    local ok, flag = pcall(watch_unlock, __WATCH_FLAG__)
    local extra = " | settle_flag=" .. watch_value(ok, flag)
    if watch_due(ctx, "restore:pre") then
        local plan = {items={}, never=never, content={}}
        for _, g in ipairs(items) do plan.items[g] = true end
        for _, g in ipairs(content) do plan.content[g] = true end
        pcall(watch_write, ctx, "restore:pre", extra, function(g, good, trigger)
            return watch_route(plan, mode, g, good, trigger)
        end)
    end
    -- Arrival settle fires once: at most one watch block per arrival, written
    -- only when the flag state changed since the last block this visit. The
    -- live settle flood came from the generic restore re-unlocking the flag
    -- on every 2 s reset; the watch copy mirrors that one observation.
    if ok and (flag == true or flag == 1) then
        if ctx.settle_seen ~= true then
            ctx.settle_seen = true -- set before the call (addendum §7.2)
            pcall(watch_write, ctx, "restore:settle", extra .. " | source=flag")
        end
        ctx.pending = false
    end
    return ctx
end

local function watch_repeat(ctx)
    -- Same one-per-arrival rule as the flag path above: the pending repeat
    -- logs once, then the arrival is settled. The 10 s gate is belt and the
    -- settle_seen flag is braces.
    if ctx and ctx.pending and ctx.settle_seen ~= true and watch_due(ctx, "restore:settle") then
        ctx.settle_seen = true -- set before the call (addendum §7.2)
        pcall(watch_write, ctx, "restore:settle", " | source=first-marker-repeat")
    end
    if ctx then ctx.pending = false end
end
'''

# ---------------------------------------------------------------------------
# Script bodies. The restore body is the proven MenuGate SHOW_LUA with
# HIDE_SESSION replaced by a HIDE_SETS table, so N real sessions keep N hide
# sets while the trigger shape stays unchanged. There is deliberately no
# per-session hide script: the session hide trigger runs this shared restore
# script, and its HIDE_SETS branch relocks the active session.
# ---------------------------------------------------------------------------
RESTORE_LUA = r'''-- Generated by Session Based Regions emit.py. Do not hand edit.
-- Runs on every session entry. Reads the active session GUID and decides:
--   inside any session-based-region session -> relock that session's hide set;
--   any other session                       -> restore progression.
-- Restoring re-registers the game's own unlock triggers so progression decides
-- what is available. Assets without a trigger are unlocked directly.
-- Writes one runtime log line per state change (log block below).

local HIDE_SETS = {
__HIDE_SETS__
}

local ITEMS = {
__ITEMS__
}

-- Items that must never be unlocked for the player: the restore does not
-- register their trigger and does not unlock them, and relocks them for the
-- current participant after the item pass.
local NEVER_UNLOCK = {
__NEVER__
}

local CONTENT_ITEMS = {
__CONTENT__
}

-- Earned-inside exclusions (Part B): a GUID in either set is never
-- recorded as earned and never replayed from earned_inside.
local NEVER_UNLOCK_LOOKUP = {}
for i = 1, #NEVER_UNLOCK do NEVER_UNLOCK_LOOKUP[NEVER_UNLOCK[i]] = true end
local CONTENT_LOOKUP = {}
for i = 1, #CONTENT_ITEMS do CONTENT_LOOKUP[CONTENT_ITEMS[i]] = true end

local ALWAYS_UNLOCKED = {
__ALWAYS__
}

-- Max-ever catch-up rows for host items whose vanilla unlock is a plain
-- PopulationByLevel threshold, sibling-filtered at build time (no creative,
-- DLC or extra conditions; preview-only items are absent). { item, level,
-- count }: unlock when the level's max-ever count reaches count.
local RESTORE_THRESHOLDS = {
__THRESHOLDS__
}

local MARKER = "__MARKER__"
local MARKER_CREATIVE = "__MARKER_CREATIVE__"

local APPLY_MARKER = "__APPLY_MARKER__"
local SETTLE_FLAG = __SETTLE_FLAG__

-- Entry sentinels: host hide-set items unlocked by default at game start
-- (no unlock trigger, never DefaultLockedState 1). Generated at emit time
-- from the vanilla trigger index and the region membership (see
-- plan_emission); never hand-picked. Shared by apply (which decides
-- capture vs skip) and restore (which decides whether a snapshot is
-- still valid) so both scripts judge staleness by the same lock state.
local SENTINELS = {
__SENTINELS__
}

local function sentinel_unlocked()
    -- True when any default-unlocked sentinel still reads unlocked: the
    -- hide set has not been applied, so an entry here is a fresh arrival
    -- from outside, not a continuation inside the Enclave.
    for i = 1, #SENTINELS do
        local ok, v = pcall(function() return ts.Unlock.GetIsUnlocked(SENTINELS[i]) end)
        if ok and (v == true or v == 1) then return true end
    end
    return false
end

__LOG__

local SIG = marker_sig_of(#ITEMS)

-- Lookup so an ITEMS entry in NEVER_UNLOCK is skipped without a second table.
local never = {}
for i = 1, #NEVER_UNLOCK do never[NEVER_UNLOCK[i]] = true end
local _, watch_ctx = pcall(watch_restore, "normal", ITEMS, never, CONTENT_ITEMS)
local transfering_tag = "transfering=deferred" -- read after the core pass

-- Stale-snapshot guard, before ANY write in this pass: if THIS save's
-- snapshot file sits here while any sentinel reads unlocked, the hide
-- set is not applied, so the file belongs to an aborted trip of this
-- save. Archive it now and take the fallback below; the write order
-- test in tests/test_watch.py pins this guard ahead of every game
-- write. A FOREIGN fingerprint file is never archived or read (§5):
-- another save quit inside an Enclave keeps its own snapshot.
local snap_stale = false
local snap_token = snapshot_fingerprint()
if marker_exists(snapshot_file_for(participant_key(), snap_token))
        and sentinel_unlocked() then
    snapshot_archive_stale(participant_key(), snap_token)
    snap_stale = true
end

for i = 1, #ALWAYS_UNLOCKED do
    local ok, err = unlock_if_locked(ALWAYS_UNLOCKED[i])
    if not ok then note_fail(ALWAYS_UNLOCKED[i], "keep_unlocked:" .. tostring(err)) end
end

-- The client that runs ActionExecuteScript answers for its own session. If the
-- API is unavailable this stays nil and the script takes the restore path; the
-- hide trigger still re-locks the session every 2 s.
local sid, sid_num = session_guid()
local hide_items = sid_num and HIDE_SETS[sid_num]

if hide_items then
    local okc = 0
    for i = 1, #hide_items do
        local ok, err = pcall(ts.Unlock.SetRelockNet, hide_items[i])
        if ok then okc = okc + 1 else note_fail(hide_items[i], err) end
    end
    local marker_before = marker_exists(MARKER)
    marker_remove(MARKER)
    marker_remove(MARKER_CREATIVE)
    gate_log(sid, "hide", "hide", marker_before and "present" or "absent", #hide_items, okc)
    return
end

-- Only a run that leaves the session invalidates the apply marker. The hide
-- branch above returns first, so the 2 s hide re-fire inside the session can
-- never clear it; otherwise the apply trigger redoes its full pass every tick
-- instead of once per entry. This sits below the hide branch and above the
-- restore-marker early return, so a departure always clears it even when the
-- restore marker is still valid.
marker_remove(APPLY_MARKER)

if marker_valid(MARKER, SIG, MARKER_AGE) then
    pcall(watch_repeat, watch_ctx)
    -- A repeat after a successful restore: the settle/arrival re-run or a
    -- trigger re-arm. This path takes no item action, so it returns silently.
    -- The arrival settle pass that must do work (the lag case) is the one that
    -- finds no marker and falls through to the restore below; that path still
    -- logs branch=restore. Logging here once per dedupe window on every re-fire
    -- while the player sits in a steady session was pure noise.
    return
end

-- Entry snapshot, when present, is the authority: unlock exactly the
-- recorded GUIDs (minus never/content). Trigger re-registration below is
-- kept for items the snapshot does not cover and for triggers that have
-- not fired yet. With no snapshot, the old behaviour plus the max-ever
-- catch-up below applies. Success counters feed the new log keys; the
-- flat ok= count is kept only for the marker latch test.
-- The stale guard above already archived this save's aborted file
-- before any write; snap_stale forces the fallback path here. The
-- max-ever shrink check (§5 step 3) runs next: a current count lower
-- than recorded means this file belongs to a different save -- ignore
-- it, take the fallback, and never use, delete or overwrite it.
local snap_state, snap = snapshot_state()
if snap_stale then snap_state, snap = "none", nil end
local snap_shrunk = false
if snap and snap.fp and snapshot_fp_shrunk(snap.fp, snapshot_fp_levels()) then
    snap_shrunk = true
    snap_state, snap = "none", nil
end
-- A foreign fingerprint held by this save's own token happens only on a
-- header/path collision; snapshot_read already refused it. Nothing more
-- to do here: foreign files are kept, never used, never deleted.
local recorded_n = 0
local unlocked_n = 0
local catchup_n = 0
local fallback = (snap_state ~= "exists") and "1" or "0"
local content_lookup = {}
for i = 1, #CONTENT_ITEMS do content_lookup[CONTENT_ITEMS[i]] = true end
local snap_lookup = {}
if snap then
    for i = 1, #snap.guids do snap_lookup[snap.guids[i]] = true end
    -- Earned inside (Part B): unlocked by game triggers during the
    -- stay, replayed exactly like recorded items (never/content out).
    for i = 1, #(snap.earned or {}) do snap_lookup[snap.earned[i]] = true end
end

-- Hotfix §3.3: re-register triggers only for items that read LOCKED,
-- read in this pass before any write below. Already-unlocked items
-- need nothing; registering ~1100 triggers per repeat is the lag.
local locked_now = {}
local unlocked_now = {}
for i = 1, #ITEMS do
    local ok, v = pcall(function() return ts.Unlock.GetIsUnlocked(ITEMS[i]) end)
    if ok and (v == true or v == 1) then unlocked_now[ITEMS[i]] = true
    elseif ok then locked_now[ITEMS[i]] = true end
end

local triggers = {}
for i = 1, #ITEMS do
    if not never[ITEMS[i]] and locked_now[ITEMS[i]] then
        local ok, t = pcall(ts.ToolOneDataHelper.GetUnlockTriggerForAsset, ITEMS[i])
        if watch_pairs[ITEMS[i]] then
            pcall(function() watch_pairs[ITEMS[i]][1] = watch_value(ok, t) end)
        end
        if ok and t and tonumber(t) and tonumber(t) ~= 0 then
            triggers[tonumber(t)] = true
        end
    end
end

local reg_ok, reg_err = {}, {}
for t in pairs(triggers) do
    local ok, err = pcall(ts.Conditions.RegisterTriggerForCurrentParticipant, t)
    reg_ok[t] = ok
    if not ok then reg_err[t] = err end
end

local okc = 0
local never_skipped = 0
for i = 1, #ITEMS do
    local g = ITEMS[i]
    if never[g] then
        -- Never unlocked for the player: skip the trigger lookup and the
        -- direct-unlock fallback. It is relocked after the pass.
        never_skipped = never_skipped + 1
    else
        local qok, t = pcall(ts.ToolOneDataHelper.GetUnlockTriggerForAsset, g)
        if watch_pairs[g] then
            pcall(function() watch_pairs[g][2] = watch_value(qok, t) end)
        end
        if not qok then
            -- An exception is NOT "no progression trigger". Never fall through
            -- to a direct unlock after a failed lookup: that grants an unearned
            -- item.
            note_fail(g, "lookup:" .. tostring(t))
        elseif snap_lookup[g] and not content_lookup[g] then
            -- Recorded on entry: hand it back directly. A re-registered
            -- one-shot trigger never refires, and some items (the pump)
            -- only expose a creative trigger that can never fire here.
            recorded_n = recorded_n + 1
            local ok, err = unlock_if_locked(g)
            if ok then unlocked_n = unlocked_n + 1 okc = okc + 1 else note_fail(g, err) end
        elseif unlocked_now[g] then
            -- Already reads unlocked (read before any write): nothing
            -- to register, nothing to grant. Success without a write.
            okc = okc + 1
        elseif t and tonumber(t) and tonumber(t) ~= 0 then
            local tt = tonumber(t)
            -- Success is counted only for a trigger this run actually
            -- registered. A trigger first seen on this second lookup was never
            -- registered.
            if reg_ok[tt] == true then
                okc = okc + 1
            else
                note_fail(g, reg_err[tt] or "trigger not registered")
            end
        else
            local ok, err = unlock_if_locked(g)
            if ok then okc = okc + 1 else note_fail(g, err) end
        end
    end
end

-- Max-ever catch-up for plain PopulationByLevel host items. Covers items
-- earned while inside, and the no-snapshot fallback. GetMaxReachedPopulationCount
-- survives a later population fall, unlike the live counter, so an earned
-- item is handed back even at 60/624. Rows are pre-filtered at build time:
-- no creative, DLC or extra conditions, never a preview-only item.
do
    local level_counts = {}
    for i = 1, #RESTORE_THRESHOLDS do
        local row = RESTORE_THRESHOLDS[i]
        if not never[row.item] and not content_lookup[row.item] then
            local cached = level_counts[row.level]
            if not cached then
                local ok, v = pcall(function() return ts.Economy.GetMaxReachedPopulationCount(row.level) end)
                if ok and type(v) == "number" then cached = v else cached = -1 end
                level_counts[row.level] = cached
            end
            if cached >= row.count then
                local ok, err = unlock_if_locked(row.item)
                if ok then catchup_n = catchup_n + 1 else note_fail(row.item, "catchup_unlock:" .. tostring(err)) end
            end
        end
    end
end

-- Deferred verification. A Net write takes effect later, so this pass never
-- reads in the same pass it wrote: it runs on the NEXT restore invocation
-- (settle / re-fire), reads the recorded set back, retries missing GUIDs up
-- to three passes, then keeps the copy and logs the names still missing.
-- The pass counter lives in the snapshot file header line 2 so a save /
-- reload cannot reset it.
local verified_n = 0
local missing_n = 0
local missing_names = {}
-- Whether the snapshot was used this pass, for the log line. The verify
-- pass below clears `snap` once every recorded GUID reads back unlocked,
-- so the log must read this, not the (possibly nil) table.
local snap_present = snap ~= nil
if snap then
    local tries = snap.tries or 0
    if tries < 3 then
        local still = {}
        local replay = {}
        for i = 1, #snap.guids do replay[#replay + 1] = snap.guids[i] end
        for i = 1, #(snap.earned or {}) do replay[#replay + 1] = snap.earned[i] end
        for i = 1, #replay do
            local g = replay[i]
            if not never[g] and not content_lookup[g] then
                local ok, v = pcall(function() return ts.Unlock.GetIsUnlocked(g) end)
                if ok and (v == true or v == 1) then
                    verified_n = verified_n + 1
                else
                    still[#still + 1] = g
                end
            end
        end
        if #still == 0 then
            missing_n = 0
            snapshot_remove(participant_key(), snap_token)
            snap = nil
        else
            missing_n = #still
            for i = 1, #still do
                local g = still[i]
                missing_names[#missing_names + 1] = "missing=" .. tostring(g)
                local ok, err = unlock_if_locked(g)
                if not ok then note_fail(g, "verify_retry:" .. tostring(err)) end
            end
            snapshot_write_tries(participant_key(), tries + 1)
        end
    else
        -- Three passes spent and the copy is still incomplete: keep the
        -- file, log the recorded set once per dedupe window.
        for i = 1, #snap.guids do
            missing_names[#missing_names + 1] = "missing=" .. tostring(snap.guids[i])
        end
        for i = 1, #(snap.earned or {}) do
            missing_names[#missing_names + 1] = "missing=" .. tostring(snap.earned[i])
        end
        missing_n = #snap.guids + #(snap.earned or {})
    end
end

-- Settle single-fire: the settle trigger relocks the flag itself when it
-- completes, but its ActionLockAsset only runs on the completion path; a
-- re-registration without completion leaves the flag set, and the generic
-- restore re-unlocks it every 2 s. Lock it here too, so one arrival settles
-- once. The generic trigger still sets it for the next arrival.
do
    local sok, flagged = pcall(function() return ts.Unlock.GetIsUnlocked(SETTLE_FLAG) end)
    if sok and (flagged == true or flagged == 1) then
        local ok, err = pcall(ts.Unlock.SetRelockNet, SETTLE_FLAG)
        if not ok then note_fail(SETTLE_FLAG, "settle_relock:" .. tostring(err)) end
    end
end

-- Never-unlock items are held locked for the current participant. Locked is
-- participant-scoped, so an AI participant keeps its own unlocked state.
for i = 1, #NEVER_UNLOCK do
    local ok, err = pcall(ts.Unlock.SetRelockNet, NEVER_UNLOCK[i])
    if not ok then note_fail(NEVER_UNLOCK[i], "never_unlock:" .. tostring(err)) end
end

-- Custom-session content never appears in a vanilla or unknown session.
-- Inside another registered session the hide-set branch above already
-- relocked it, because HIDE_SETS includes every other session's content.
for i = 1, #CONTENT_ITEMS do
    local ok, err = pcall(ts.Unlock.SetRelockNet, CONTENT_ITEMS[i])
    if not ok then note_fail(CONTENT_ITEMS[i], "content_relock:" .. tostring(err)) end
end

pcall(watch_write, watch_ctx, "restore:post", nil, nil, watch_pairs)

-- The marker is written only when every item succeeded: a failure is retried
-- on the next visit instead of being latched. It carries the signature and
-- os.time so a survivor of a failed removal expires (MARKER_AGE) and a change
-- in the item list invalidates it.
if okc + never_skipped == #ITEMS and #fails == 0 then
    local now = marker_now()
    if now then marker_write(MARKER, SIG, now) end
end

-- Diagnostics last (addendum §7.3): travelling read after the core pass.
transfering_tag = watch_transfering_tag()

gate_log(sid, "restore", via_for(sid_num), "absent", #ITEMS, okc, {
    "snapshot=" .. (snap_shrunk and "foreign" or (snap_stale and "stale"
        or (snap_present and "present" or "none"))),
    "recorded=" .. tostring(recorded_n),
    "unlocked=" .. tostring(unlocked_n),
    "verified=" .. tostring(verified_n),
    "missing=" .. tostring(missing_n),
    "catchup=" .. tostring(catchup_n),
    "fallback=" .. tostring(fallback),
    "skipped=" .. tostring(never_skipped),
    transfering_tag,
    (table.unpack or unpack)(missing_names),
})
'''

CREATIVE_LUA = r'''-- Generated by Session Based Regions emit.py. Do not hand edit.
-- Runs on every session entry in creative mode. Reads the active session GUID
-- and decides: inside any session-based-region session -> relock that
-- session's hide set; any other session -> unlock every item directly, because
-- creative has no progression triggers. One-shot per visit: the creative
-- marker stops the 2 s re-arm from re-issuing the unlocks. Writes one log line
-- per state change.
--
-- The session's own content is unlocked by sbr_apply.lua, not here: the
-- per-session hide trigger runs sbr_apply.lua (proven to fire on the arrival
-- frame, unlike the entry-apply trigger), so this script's hide branch only
-- relocks. See the hide-trigger comment in plan_emission.

local HIDE_SETS = {
__HIDE_SETS__
}

local ITEMS = {
__ITEMS__
}

-- Items that must never be unlocked for the player: the restore does not
-- register their trigger and does not unlock them, and relocks them for the
-- current participant after the item pass.
local NEVER_UNLOCK = {
__NEVER__
}

local CONTENT_ITEMS = {
__CONTENT__
}

-- Earned-inside exclusions (Part B): a GUID in either set is never
-- recorded as earned and never replayed from earned_inside.
local NEVER_UNLOCK_LOOKUP = {}
for i = 1, #NEVER_UNLOCK do NEVER_UNLOCK_LOOKUP[NEVER_UNLOCK[i]] = true end
local CONTENT_LOOKUP = {}
for i = 1, #CONTENT_ITEMS do CONTENT_LOOKUP[CONTENT_ITEMS[i]] = true end

local ALWAYS_UNLOCKED = {
__ALWAYS__
}

local MARKER = "__MARKER__"

local APPLY_MARKER = "__APPLY_MARKER__"

__LOG__

local SIG = marker_sig_of(#ITEMS)

-- Lookup so an ITEMS entry in NEVER_UNLOCK is skipped without a second table.
local never = {}
for i = 1, #NEVER_UNLOCK do never[NEVER_UNLOCK[i]] = true end
local _, watch_ctx = pcall(watch_restore, "creative", ITEMS, never, CONTENT_ITEMS)
local transfering_tag = "transfering=deferred" -- read after the core pass

for i = 1, #ALWAYS_UNLOCKED do
    local ok, err = unlock_if_locked(ALWAYS_UNLOCKED[i])
    if not ok then note_fail(ALWAYS_UNLOCKED[i], "keep_unlocked:" .. tostring(err)) end
end

local sid, sid_num = session_guid()
local hide_items = sid_num and HIDE_SETS[sid_num]

if hide_items then
    local okc = 0
    for i = 1, #hide_items do
        local ok, err = pcall(ts.Unlock.SetRelockNet, hide_items[i])
        if ok then okc = okc + 1 else note_fail(hide_items[i], err) end
    end
    gate_log(sid, "hide", "hide", "none", #hide_items, okc)
    return
end

-- Only a run that leaves the session invalidates the apply marker. The hide
-- branch above returns first, so the 2 s hide re-fire inside the session can
-- never clear it; otherwise the apply trigger redoes its full pass every tick
-- instead of once per entry. This sits below the hide branch and above the
-- restore-marker early return, so a departure always clears it even when the
-- restore marker is still valid.
marker_remove(APPLY_MARKER)

-- Creative restore is one-shot per visit too. Without this guard the module's
-- trigger re-arms every 2 s and re-issues every direct unlock forever. A
-- no-work re-fire returns silently; the pass that does work finds no marker and
-- logs branch=creative below.
if marker_valid(MARKER, SIG, MARKER_AGE) then
    pcall(watch_repeat, watch_ctx)
    return
end

local okc = 0
local never_skipped = 0
for i = 1, #ITEMS do
    local g = ITEMS[i]
    if never[g] then
        -- Creative force-unlocks everything else; a never-unlock item is held
        -- locked for the player and relocked after the pass.
        never_skipped = never_skipped + 1
    else
        local ok, err = unlock_if_locked(g)
        if ok then okc = okc + 1 else note_fail(g, err) end
    end
end

-- Never-unlock items stay locked for the current participant even in creative.
-- Locked is participant-scoped, so an AI participant keeps its own state.
for i = 1, #NEVER_UNLOCK do
    local ok, err = pcall(ts.Unlock.SetRelockNet, NEVER_UNLOCK[i])
    if not ok then note_fail(NEVER_UNLOCK[i], "never_unlock:" .. tostring(err)) end
end

-- Custom-session content never appears in creative in a vanilla or unknown
-- session either. Inside another registered session the hide-set branch above
-- already relocked it, because HIDE_SETS includes every other session's content.
for i = 1, #CONTENT_ITEMS do
    local ok, err = pcall(ts.Unlock.SetRelockNet, CONTENT_ITEMS[i])
    if not ok then note_fail(CONTENT_ITEMS[i], "content_relock:" .. tostring(err)) end
end

pcall(watch_write, watch_ctx, "restore:post", nil, nil, watch_pairs)

-- Written only when every item succeeded, so a partial restore is retried.
if okc + never_skipped == #ITEMS and #fails == 0 then
    local now = marker_now()
    if now then marker_write(MARKER, SIG, now) end
end

-- Diagnostics last (addendum §7.3): travelling read after the core pass.
transfering_tag = watch_transfering_tag()

gate_log(sid, "creative", via_for(sid_num), "absent", #ITEMS, okc, {
    "skipped=" .. tostring(never_skipped),
    transfering_tag,
})
'''

APPLY_LUA = r'''-- Generated by Session Based Regions emit.py. Do not hand edit.
-- Runs on every visit to a registered session. Reads the active session GUID
-- and, when this package owns content for it, replays that session's own
-- progression triggers, unlocks content that has no progression, and relocks
-- the session's hide set. A session with no entry returns immediately: the
-- shared restore trigger covers it.
--
-- In normal mode the apply marker makes the work happen once per entry. The
-- trigger still re-fires every 2 s, but a valid marker makes this script return
-- before any unlock call and without a log line. Both restore scripts remove
-- the marker, so leaving the session invalidates it and the next entry applies
-- again. Creative mode re-unlocks its items after SBR relocks them, so the
-- marker is not consulted there: the 2 s re-fire re-applies the full unlock and
-- hide-set relock every time. When the mode cannot be read the apply grants
-- nothing, relocks only the hide set, and retries on the next tick.
-- One runtime log line per real run (log block below).

local PROGRESSION = {
__PROGRESSION__
}

-- Catch-up thresholds, owned by the consumer fragment: item, population level
-- and the count at which the item is earned. Empty for a session that declares
-- none. The apply unlocks an item directly when the counter is already at or
-- above its count, because a completed one-shot trigger does not replay after
-- a session round trip.
local PROGRESSION_THRESHOLDS = {
__PROGRESSION_THRESHOLDS__
}

local FORCED = {
__FORCED__
}

-- Entry-baseline content: available the moment the player enters, with no
-- trigger and no timer. Unlocked directly, like FORCED, but declared
-- explicitly so the split is not an implicit subtraction.
local ALWAYS_ON_ENTRY = {
__ALWAYS_ON_ENTRY__
}

-- Tier goods: products gated by population-tier membership, the way vanilla
-- goods work (a good appears with the tier whose UnlockGoods list names it,
-- never from an entry grant). In normal mode this script leaves them alone:
-- no SetUnlockNet, no trigger replay. Creative mode force-unlocks them like
-- everything else. They stay in the session's content_items, so the restore
-- relocks them outside the session and another session hides them.
local TIER_GOODS = {
__TIER_GOODS__
}

local HIDE_SETS = {
__HIDE_SETS__
}

local EXPECTED_HIDE_MIN = {
__EXPECTED_HIDE_MIN__
}

local EXPECTED_PROGRESSION = {
__EXPECTED_PROGRESSION__
}

local EXPECTED_ALWAYS = {
__EXPECTED_ALWAYS__
}

local ALWAYS_UNLOCKED = {
__ALWAYS__
}

-- Entry sentinels: host hide-set items unlocked by default at game start
-- (no unlock trigger, never DefaultLockedState 1). Generated at emit time
-- from the vanilla trigger index and the region membership (see
-- plan_emission); never hand-picked. On entry, if any sentinel still reads
-- unlocked, the hide set has not been applied yet and the snapshot may be
-- captured; if all read locked, the save loaded directly inside the
-- Enclave and no capture happens (skipped_inside_load).
local SENTINELS = {
__SENTINELS__
}

local function sentinel_unlocked()
    -- True when any default-unlocked sentinel still reads unlocked: the
    -- hide set has not been applied in this entry yet, so capture is safe.
    for i = 1, #SENTINELS do
        local ok, v = pcall(function() return ts.Unlock.GetIsUnlocked(SENTINELS[i]) end)
        if ok and (v == true or v == 1) then return true end
    end
    return false
end

-- Every GUID the restore hands back on departure (the ITEMS union: all
-- Enclaves' hide sets). The entry snapshot reads these before relocking.
local ITEMS = {
__ITEMS__
}

-- The restore's never-unlock set, mirrored here so a capture never records
-- an item the restore must keep locked for the player.
local NEVER_UNLOCK_APPLY = {
__NEVER__
}

-- Earned-inside guard table for the re-hide pass (runs before this
-- script's body): defined here from the same emitted list.
local NEVER_UNLOCK_LOOKUP = {}
for i = 1, #NEVER_UNLOCK_APPLY do NEVER_UNLOCK_LOOKUP[NEVER_UNLOCK_APPLY[i]] = true end
local CONTENT_LOOKUP = {}

local MARKER = "__MARKER__"
local MARKER_CREATIVE = "__MARKER_CREATIVE__"
local APPLY_MARKER = "__APPLY_MARKER__"
-- Pulse file: the wall-clock time of the last sbr_apply execution. A gap
-- larger than PULSE_GAP means the previous run belonged to a different game
-- process, so a marker left behind by quitting while in-session must not
-- suppress the first entry after a restart or a direct save load. A load or a
-- new-save creation cannot finish inside 5 s, so 5 s distinguishes them from
-- the 2 s re-fire of one session; the trade-off is one idempotent re-apply
-- and one log line after any pause longer than 5 s.
local PULSE = "logs/sbr_apply.pulse"
local PULSE_GAP = 5

__LOG__

-- Returns true when this looks like the first execution in a new game process.
-- The pulse is written on every call, so the normal 2 s re-fires keep it fresh.
-- A restart, a quit-while-in-session and a direct save load all leave a gap
-- larger than PULSE_GAP. A missing, empty or unreadable pulse counts as a new
-- process, and a clock that moved backwards counts too. With no clock the check
-- is skipped and the old marker behaviour is preserved.
local function pulse_new_process()
    local now = marker_now()
    if not now then return false end
    local last = nil
    local ok, f = pcall(function() return io.open(PULSE, "r") end)
    if ok and f then
        local rok, data = pcall(function() return f:read("*a") end)
        pcall(function() f:close() end)
        if rok and type(data) == "string" then
            last = tonumber(data:match("^%s*(%-?%d+)%s*$"))
        end
    end
    local fresh = (last == nil) or (now < last) or ((now - last) > PULSE_GAP)
    pcall(function()
        local out = io.open(PULSE, "w")
        if out then
            out:write(tostring(now) .. "\n")
            out:close()
        end
    end)
    return fresh
end

local sid, sid_num = session_guid()
-- Pulse every run, including outside runs that return below: the gap tells
-- the next entry whether this process has been ticking outside (arrived
-- from outside) or is fresh (loaded directly inside).
local pulse_new = pulse_new_process()
if not sid_num then return end

local progression_items = PROGRESSION[sid_num]
local forced_items = FORCED[sid_num]
local always_items = ALWAYS_ON_ENTRY[sid_num]
local tier_items = TIER_GOODS[sid_num]
if not progression_items and not forced_items and not always_items
        and not tier_items then return end

local progression_count = progression_items and #progression_items or 0
local forced_count = forced_items and #forced_items or 0
local always_count = always_items and #always_items or 0
local tier_count = tier_items and #tier_items or 0
-- Content count: every content item, whether gated, forced, entry-baseline
-- or tier-gated. Tier goods count toward the total so the apply marker still
-- latches after a normal-mode pass that deliberately does not unlock them.
local total = progression_count + forced_count + always_count + tier_count

-- Runtime self-check. A fragment that loaded short would lock a session with
-- a partial menu, so refuse the whole session instead of half-applying. Log
-- one BAD-FRAGMENT line (the 60 s dedupe collapses repeats) and take no lock
-- or unlock action.
local hide_items = HIDE_SETS[sid_num]
local hide_count = hide_items and #hide_items or 0
local min_hide = EXPECTED_HIDE_MIN[sid_num]
local expected_prog = EXPECTED_PROGRESSION[sid_num]
local expected_always = EXPECTED_ALWAYS[sid_num]
if (min_hide and hide_count < min_hide)
        or (expected_prog and progression_count < expected_prog)
        or (expected_always and always_count < expected_always) then
    gate_log(sid, "BAD-FRAGMENT", "selfcheck", "none", total, 0, {
        "hide=" .. tostring(hide_count) .. ":" .. tostring(min_hide or "?"),
        "progression=" .. tostring(progression_count) .. ":"
            .. tostring(expected_prog or "?"),
        "always=" .. tostring(always_count) .. ":"
            .. tostring(expected_always or "?"),
    })
    return
end

-- Creative has no progression: everything in the session stays unlocked. An
-- unknown answer is a deferral, not creative: it grants nothing, relocks only
-- the hide set, and retries on the next tick.
local cok, creative = pcall(function()
    return ts.GameSetup.GetIsCreativeMode()
end)
local mode
local creative_log
if cok and type(creative) == "boolean" then
    mode = creative and "creative" or "normal"
    creative_log = tostring(creative)
else
    mode = "unknown"
    creative_log = "unknown"
end

-- Save-ID verify on EVERY normal pass (Part A): re-read the flags; if
-- they match the in-memory ID this process minted/read, verified=1.
-- Creative never mints or verifies (skip capture in creative).
if mode == "normal" then
    local read_back, complete = saveid_read()
    if read_back ~= 0 then
        saveid_memory = read_back
        saveid_verified = complete and 1 or 0
    elseif saveid_memory then
        saveid_verified = 0
    end
end

-- One signature per entry state: session GUID, content count, mode and the
-- current participant. In normal mode a valid marker means this exact state
-- has already been applied by this participant, so return before any unlock
-- call and without logging. Creative and unknown modes always fall through:
-- creative re-unlocks its items after SBR's relock, and an unknown mode defers.
local sig = tostring(sid_num) .. "|" .. tostring(total) .. "|" .. mode
    .. "|" .. participant_key()
-- A marker written in the previous game process survives a quit while in the
-- session; the restore scripts only clear it on departure. On the first
-- execution in a new process, drop it so this entry does its work; the normal
-- 2 s re-fires then re-latch it as usual.
if pulse_new then marker_remove(APPLY_MARKER) end
-- Diagnostics LAST (addendum §7.3): watch pre-block, travelling read
-- and the ts dump all run after snapshot capture and the hide relock
-- below, so a probe error can never block the core. Each is pcall'd
-- and its done-flags are set before the call.
local _, watch_entry = pcall(watch_apply, sid_num, mode)
local transfering_tag = "transfering=deferred"

-- SBR-21 re-hide, BEFORE the marker return: on every apply pass inside
-- the Enclave, relock watch-list items a third-party trigger unlocked
-- during the stay (read first, write after; watch items at most every
-- 10 s, full hide set at most every 60 s). Part B (100000) corrects the
-- old rule: an item found unlocked here was genuinely earned inside,
-- so it is appended to the snapshot as earned_inside (guarded against
-- SBR's own grants, same/previous pass) and replayed on departure.
-- Logged only when non-zero.
-- The sentinel verdict for the snapshot decision below is read FIRST,
-- before this relock: on a fresh entry the full relock would otherwise
-- lock every sentinel and the capture would read skipped_inside_load.
local snap_sentinels_unlocked = sentinel_unlocked()
-- Entry read set for the snapshot, taken BEFORE this rehide relock for
-- the same reason: the capture below must record what the player had
-- on arrival, not what survives the relock. Reads only; the write
-- (snapshot_write) stays below the grants, before the hide relock.
local snap_entry_got = nil
if mode == "normal" then
    local _nl = {}
    for i = 1, #NEVER_UNLOCK_APPLY do _nl[NEVER_UNLOCK_APPLY[i]] = true end
    local got = {}
    for i = 1, #ITEMS do
        if not _nl[ITEMS[i]] then
            local ok, v = pcall(function() return ts.Unlock.GetIsUnlocked(ITEMS[i]) end)
            if ok and (v == true or v == 1) then got[#got + 1] = ITEMS[i] end
        end
    end
    snap_entry_got = got
end
local rehide_n = 0
if mode == "normal" and hide_items then
    rehide_n = rehide_pass(hide_items)
    if rehide_n > 0 then
        gate_log(sid, "apply", "rehide", "absent", total, rehide_n, {
            "rehide=" .. tostring(rehide_n),
        })
    end
end

if mode == "normal" and marker_valid(APPLY_MARKER, sig, MARKER_AGE) then return end

-- Rotate the self-grant guard (Part B): last pass's grants become
-- "previous" (their late Net writes may still read unlocked now);
-- this pass starts empty and records its own grants below.
sbr_granted_prev = sbr_granted_now
sbr_granted_now = {}

-- The keep-unlocked grant belongs to a resolved mode. With an unknown mode the
-- apply defers: it must not grant progression, so it leaves the keep-unlocked
-- grants alone.
local never_lookup = NEVER_UNLOCK_LOOKUP

local marker_before = marker_exists(MARKER) or marker_exists(MARKER_CREATIVE)
if mode ~= "unknown" then
    for i = 1, #ALWAYS_UNLOCKED do
        local ok, err = unlock_if_locked(ALWAYS_UNLOCKED[i])
        if ok then sbr_granted_now[ALWAYS_UNLOCKED[i]] = true
        else note_fail(ALWAYS_UNLOCKED[i], "keep_unlocked:" .. tostring(err)) end
    end
end
-- Invalidating the restore markers is not a grant. The hide set is relocked
-- below even when the mode is unknown, so a marker stamped before those locks
-- would otherwise make the next departure take the settle path and never
-- restore the vanilla menu.
marker_remove(MARKER)
marker_remove(MARKER_CREATIVE)

local okc = 0
-- A progression item with no unlock trigger is a resolved outcome, not a hard
-- failure: it stays locked (never force-unlocked) and is logged, but it does
-- not stop the apply marker. Only an exception or a failed registration does.
local no_trigger = 0
-- Catch-up counters, reported in the apply line. They stay zero in creative
-- mode, where the apply force-unlocks everything.
local threshold_rows = PROGRESSION_THRESHOLDS[sid_num]
local threshold_count = threshold_rows and #threshold_rows or 0
local caught_up = 0
local catchup_src = "none"
-- A level no population source answered for. It must not count as success: the
-- marker stays unwritten and the next tick retries. Reported in the apply line.
local catchup_missing = 0
-- Set only when the mode probe failed; names the deferral in the apply line.
local deferred = nil

if mode == "normal" then
    -- Replay each progression item's own unlock trigger instead of unlocking
    -- it directly, so progression decides what becomes available. Distinct
    -- trigger GUIDs are registered once. A lookup that returns 0 or errors is
    -- logged and the item stays locked: never force-unlock an unearned item.
    local triggers = {}
    local trigger_of = {}
    if progression_items then
        for i = 1, #progression_items do
            local g = progression_items[i]
            local qok, t = pcall(ts.ToolOneDataHelper.GetUnlockTriggerForAsset, g)
            if not qok then
                note_fail(g, "lookup:" .. tostring(t))
            elseif t and tonumber(t) and tonumber(t) ~= 0 then
                local tt = tonumber(t)
                trigger_of[g] = tt
                triggers[tt] = true
            else
                note_fail(g, "no progression trigger")
                no_trigger = no_trigger + 1
            end
        end
    end

    local reg_ok, reg_err = {}, {}
    for t in pairs(triggers) do
        local ok, err = pcall(ts.Conditions.RegisterTriggerForCurrentParticipant, t)
        reg_ok[t] = ok
        if not ok then reg_err[t] = err end
    end

    if progression_items then
        for i = 1, #progression_items do
            local g = progression_items[i]
            local t = trigger_of[g]
            if t then
                if reg_ok[t] == true then
                    okc = okc + 1
                else
                    note_fail(g, reg_err[t] or "trigger not registered")
                end
            end
        end
    end

    -- Catch-up. A one-shot counter trigger that has already completed does not
    -- replay its unlock when it is merely re-registered: the counter has to
    -- move again. After a session round trip the restore has relocked every
    -- progression item, so an item the player already earned can stay locked.
    -- Read the population counter for each row's level and unlock the item
    -- directly when the counter is already at or above the row's count. Every
    -- query and unlock is pcall-guarded; a failed query skips that level and is
    -- reported in catchup_src, never a crash.
    if threshold_rows then
        local level_counts = {}
        local missing_levels = 0
        local function population_count(level)
            local function numeric(fn)
                local ok, value = pcall(fn)
                if ok and type(value) == "number" then return value end
                return nil
            end
            local value
            -- Earned stays earned: the maximum the level ever reached survives
            -- a later decline, so an item earned before the drop is still
            -- restored. This source comes first for that reason.
            if ts.Economy and ts.Economy.GetMaxReachedPopulationCount then
                value = numeric(function()
                    return ts.Economy.GetMaxReachedPopulationCount(level)
                end)
                if value then return value, "maxreached" end
            end
            -- Then the current count. The trigger uses the global participant
            -- counter, so the session-total source comes first among these; the
            -- per-island sources are fallbacks.
            if ts.Economy and ts.Economy.GetPopulationCount then
                value = numeric(function()
                    return ts.Economy.GetPopulationCount(level)
                end)
                if value then return value, "economy" end
            end
            local area = ts.AreaManager and ts.AreaManager.AreaPopulation
            if area and area.GetPopulationCount then
                value = numeric(function()
                    return area:GetPopulationCount(level)
                end)
                if value then return value, "area" end
            end
            area = ts.AreaPopulation
            if area and area.GetPopulationCount then
                value = numeric(function()
                    return area:GetPopulationCount(level)
                end)
                if value then return value, "areapop" end
            end
            if ts.AreaManager and ts.AreaManager.GetAreaPopulation then
                value = numeric(function()
                    local a = ts.AreaManager.GetAreaPopulation()
                    if a and a.GetPopulationCount then
                        return a:GetPopulationCount(level)
                    end
                    return nil
                end)
                if value then return value, "areamanager" end
            end
            if ts.GetAreaPopulation then
                value = numeric(function()
                    local a = ts.GetAreaPopulation()
                    if a and a.GetPopulationCount then
                        return a:GetPopulationCount(level)
                    end
                    return nil
                end)
                if value then return value, "globalarea" end
            end
            local sel = ts.Selection and ts.Selection.Object
            local econ = sel and sel.Area and sel.Area.Economy
            if econ and econ.GetPopulationCount then
                value = numeric(function()
                    return econ:GetPopulationCount(level)
                end)
                if value then return value, "selection" end
            end
            return nil, "unavailable"
        end
        for i = 1, #threshold_rows do
            local row = threshold_rows[i]
            local cached = level_counts[row.level]
            if not cached then
                local value, source = population_count(row.level)
                cached = { value = value, source = source }
                level_counts[row.level] = cached
                if type(value) ~= "number" then
                    missing_levels = missing_levels + 1
                end
            end
            if type(cached.value) == "number" then
                if catchup_src == "none" then catchup_src = cached.source end
                if cached.value >= row.count then
                    local ok, err = unlock_if_locked(row.item)
                    if ok then
                        sbr_granted_now[row.item] = true
                        caught_up = caught_up + 1
                    else
                        note_fail(row.item, "catchup_unlock:" .. tostring(err))
                    end
                end
            elseif catchup_src == "none" then
                catchup_src = cached.source
            end
        end
        if catchup_src == "none" then catchup_src = "unavailable" end
        catchup_missing = missing_levels
    end

    -- Entry-baseline content is available immediately; unlock it directly.
    if always_items then
        for i = 1, #always_items do
            local ok, err = unlock_if_locked(always_items[i])
            if ok then sbr_granted_now[always_items[i]] = true okc = okc + 1
            else note_fail(always_items[i], err) end
        end
    end

    -- Forced content has no progression item to replay; unlock it directly.
    if forced_items then
        for i = 1, #forced_items do
            local ok, err = unlock_if_locked(forced_items[i])
            if ok then sbr_granted_now[forced_items[i]] = true okc = okc + 1
            else note_fail(forced_items[i], err) end
        end
    end

    -- Tier goods are deliberately not unlocked here. Their availability
    -- follows the population tier that names them in its goods list, so
    -- granting them on entry would put every good in the dock before it is
    -- earned. Count them as resolved so the marker still latches.
    if tier_items then
        okc = okc + tier_count
    end
elseif mode == "creative" then
    -- Creative has no progression: force-unlock every item in the session.
    local items = {}
    if progression_items then
        for i = 1, #progression_items do
            items[#items + 1] = progression_items[i]
        end
    end
    if always_items then
        for i = 1, #always_items do
            items[#items + 1] = always_items[i]
        end
    end
    if forced_items then
        for i = 1, #forced_items do
            items[#items + 1] = forced_items[i]
        end
    end
    -- Creative has no tiers: tier goods are granted with everything else.
    if tier_items then
        for i = 1, #tier_items do
            items[#items + 1] = tier_items[i]
        end
    end
    for i = 1, #items do
        local ok, err = unlock_if_locked(items[i])
        if ok then okc = okc + 1 else note_fail(items[i], err) end
    end
else
    -- The mode probe failed. A grant here could unlock an unearned item in a
    -- normal game, so defer every grant and retry on the next 2 s tick. Only
    -- the hide-set relock below, inside a registered session, is safe.
    deferred = "creative_unknown"
end

-- Entry snapshot (normal mode only), taken before this entry's first
-- relock. Re-registered one-shot triggers never refire, so departure needs
-- the record of what was unlocked on entry instead. Capture runs only when
-- arriving from outside with no live snapshot: an existing snapshot with
-- sentinels locked means Enclave-to-Enclave or a re-fire (skip_existing);
-- an existing snapshot with sentinels unlocked is stale (from another
-- save or an aborted trip) and is archived to .stale.txt before a fresh
-- capture (replaced_stale). A save that loaded directly inside an
-- Enclave has nothing unlocked to record (skipped_inside_load, decided
-- by the sentinel state check, never by timing). The
-- apply marker latches this pass, so the 2 s re-fire never recaptures; the
-- snapshot file itself also guards a second capture. Reads never follow a
-- write in the same pass.
-- Fingerprint rule (§5): only THIS save's file short-circuits or archives.
-- A foreign fingerprint file is kept untouched -- never archived, deleted
-- or overwritten -- so another save quit inside an Enclave keeps its own
-- snapshot for when it loads again. The sentinel archive below applies
-- only to this save's own file left by an aborted trip.
local snapshot_action = "none"
local snapshot_count = 0
local snapshot_foreign = false
if mode == "normal" then
    local state = snapshot_state()
    if state == "exists" and snap_sentinels_unlocked
            and not snapshot_foreign_exists(participant_key()) then
        snapshot_archive_stale(participant_key(), snapshot_fingerprint())
        state = "none"
        snapshot_action = "replaced_stale"
    end
    if snapshot_foreign_exists(participant_key()) then
        snapshot_foreign = true
    end
    if state == "exists" then
        snapshot_action = "skip_existing"
    elseif not snap_sentinels_unlocked then
        -- All sentinels read locked: the hide set is already applied, so
        -- this save loaded directly inside an Enclave and nothing is worth
        -- recording. A timing signal (the pulse) cannot decide this: a
        -- travel loading screen exceeds any gap. The relock below still
        -- runs as today.
        snapshot_action = "skipped_inside_load"
    else
        -- Recorded set read before the rehide relock (snap_entry_got);
        -- grants above may have added content, which is also recorded
        -- when it read unlocked on arrival via the entry read.
        -- Part A: mint/read the save ID BEFORE the fingerprint keys the
        -- file (all 16 flags read, then written; normal mode only --
        -- this whole block is normal-mode, creative never captures).
        saveid_ensure()
        local got = snap_entry_got or {}
        snapshot_write(participant_key(), sid_num, got)
        snapshot_enforce_cap(participant_key())
        snapshot_count = #got
        if snapshot_action ~= "replaced_stale" then
            snapshot_action = "captured"
        end
    end
end

-- Relock the hide set last, as today.
if hide_items then
    for i = 1, #hide_items do
        local ok, err = pcall(ts.Unlock.SetRelockNet, hide_items[i])
        if not ok then note_fail(hide_items[i], err) end
    end
end

-- Diagnostics, after capture and relock (addendum §7.3): dump, watch
-- post-block, travelling read. Each pcall'd; dump sets its flag first.
pcall(ts_dump_probe)
pcall(watch_write, watch_entry, "apply:post")
transfering_tag = watch_transfering_tag()

-- Write the marker only in normal mode, and only when every item is resolved:
-- unlocked (okc) or deliberately left locked because it has no trigger
-- (no_trigger). Any other failure leaves #fails above no_trigger, and a level
-- no population source answered for leaves catchup_missing above zero; either
-- way a partial apply is retried on the next fire instead of being latched.
-- Creative and unknown modes never write it, because their apply must run
-- again on every re-fire.
if mode == "normal" and catchup_missing == 0
        and okc + no_trigger == total and #fails == no_trigger then
    local now = marker_now()
    if now then marker_write(APPLY_MARKER, sig, now) end
end

gate_log(sid, "apply", "apply", marker_before and "present" or "absent", total, okc, {
    "snapshot=" .. tostring(snapshot_action),
    "snapshot_count=" .. tostring(snapshot_count),
    "saveid=" .. saveid_hex(),
    "verified=" .. tostring(saveid_verified or 0),
    "snapshot_foreign=" .. tostring(snapshot_foreign and "kept" or "none"),
    "progression=" .. tostring(progression_count),
    "forced=" .. tostring(forced_count),
    "always=" .. tostring(always_count),
    "tier=" .. tostring(tier_count),
    "left_locked=" .. tostring(no_trigger),
    "catchup=" .. tostring(caught_up) .. "/" .. tostring(threshold_count),
    "catchup_src=" .. catchup_src,
    "catchup_missing=" .. tostring(catchup_missing),
    "pulse=" .. (pulse_new and "new" or "seen"),
    "participant=" .. participant_label(),
    "creative=" .. creative_log,
    "deferred=" .. tostring(deferred or "none"),
    transfering_tag,
})
'''

# ---------------------------------------------------------------------------
# Trigger templates. Byte-identical to the proven MenuGate shapes.
# ---------------------------------------------------------------------------
# Plain ConditionActiveSession with no SessionBlacklist, a 2 s auto-registered
# reset and a {subs} gate. Used for two jobs: the per-session hide trigger
# (runs sbr_apply.lua, no SubTriggers, so the arrival frame unlocks the session
# content and relocks the hide set) and the per-session entry apply trigger
# (runs sbr_apply.lua, no SubTriggers; both modes need the entry apply).
SESSION_ACTIVE_TRIGGER = '''    <ModOp Type="addNextSibling" GUID="130248">
        <Asset>
            <Template>Trigger</Template>
            <Values>
                <Standard>
                    <GUID>{guid}</GUID>
                    <Name>{name}</Name>
                </Standard>
                <Trigger>
                    <TriggerCondition>
                        <Template>ConditionActiveSession</Template>
                        <Values>
                            <Condition />
                            <ConditionActiveSession>
                                <ActiveSession>{session}</ActiveSession>
                            </ConditionActiveSession>
                        </Values>
                    </TriggerCondition>
                    <TriggerActions>
                        <Item>
                            <TriggerAction>
                                <Template>ActionExecuteScript</Template>
                                <Values>
                                    <Action />
                                    <ActionExecuteScript>
                                        <ScriptFileName>data/script/{script}</ScriptFileName>
                                    </ActionExecuteScript>
                                </Values>
                            </TriggerAction>
                        </Item>
                    </TriggerActions>{subs}
                    <ResetTrigger>
                        <Template>AutoCreateTrigger</Template>
                        <Values>
                            <Trigger>
                                <TriggerCondition>
                                    <Template>ConditionTimer</Template>
                                    <Values>
                                        <Condition />
                                        <ConditionTimer>
                                            <TimeLimit>2000</TimeLimit>
                                        </ConditionTimer>
                                    </Values>
                                </TriggerCondition>
                            </Trigger>
                        </Values>
                    </ResetTrigger>
                </Trigger>
                <TriggerSetup>
                    <AutoRegisterTrigger>1</AutoRegisterTrigger>
                </TriggerSetup>
            </Values>
        </Asset>
    </ModOp>
'''

# The per-session apply trigger repeats on a 2 s primary ConditionTimer, not on
# ConditionActiveSession: a direct save load into a custom session does not
# reliably re-arm the session condition (Docs/SESSION-2026-11-22.md §3), and an
# always-true primary supplies no elapsed-time event of its own. The timer
# provides the first eligible callback after a direct load, measured in
# simulation time, so unpausing produces it; the 2 s reset re-arms it, and
# AutoRegisterTrigger 1 registers it in a fresh save. The script reads the
# active session and returns at once for any session it does not own, so
# running in every session is harmless.
APPLY_TRIGGER = '''    <ModOp Type="addNextSibling" GUID="130248">
        <Asset>
            <Template>Trigger</Template>
            <Values>
                <Standard>
                    <GUID>{guid}</GUID>
                    <Name>{name}</Name>
                </Standard>
                <Trigger>
                    <TriggerCondition>
                        <Template>ConditionTimer</Template>
                        <Values>
                            <Condition />
                            <ConditionTimer>
                                <TimeLimit>2000</TimeLimit>
                            </ConditionTimer>
                        </Values>
                    </TriggerCondition>
                    <TriggerActions>
                        <Item>
                            <TriggerAction>
                                <Template>ActionExecuteScript</Template>
                                <Values>
                                    <Action />
                                    <ActionExecuteScript>
                                        <ScriptFileName>data/script/{script}</ScriptFileName>
                                    </ActionExecuteScript>
                                </Values>
                            </TriggerAction>
                        </Item>
                    </TriggerActions>
                    <ResetTrigger>
                        <Template>AutoCreateTrigger</Template>
                        <Values>
                            <Trigger>
                                <TriggerCondition>
                                    <Template>ConditionTimer</Template>
                                    <Values>
                                        <Condition />
                                        <ConditionTimer>
                                            <TimeLimit>2000</TimeLimit>
                                        </ConditionTimer>
                                    </Values>
                                </TriggerCondition>
                            </Trigger>
                        </Values>
                    </ResetTrigger>
                </Trigger>
                <TriggerSetup>
                    <AutoRegisterTrigger>1</AutoRegisterTrigger>
                </TriggerSetup>
            </Values>
        </Asset>
    </ModOp>
'''

GENERIC_TRIGGER = '''    <ModOp Type="addNextSibling" GUID="130248">
        <Asset>
            <Template>Trigger</Template>
            <Values>
                <Standard>
                    <GUID>{guid}</GUID>
                    <Name>{name}</Name>
                </Standard>
                <Trigger>
                    <TriggerCondition>
                        <Template>ConditionActiveSession</Template>
                        <Values>
                            <Condition />
                            <ConditionActiveSession>
                                <ActiveSession>{hide_session}</ActiveSession>
                                <SessionBlacklist>1</SessionBlacklist>
                            </ConditionActiveSession>
                        </Values>
                    </TriggerCondition>
                    <TriggerActions>
                        <Item>
                            <TriggerAction>
                                <Template>ActionExecuteScript</Template>
                                <Values>
                                    <Action />
                                    <ActionExecuteScript>
                                        <ScriptFileName>data/script/{script}</ScriptFileName>
                                    </ActionExecuteScript>
                                </Values>
                            </TriggerAction>
                        </Item>
                        <Item>
                            <TriggerAction>
                                <Template>ActionDelayedActions</Template>
                                <Values>
                                    <Action />
                                    <ActionDelayedActions>
                                        <ExecutionDelay>{delay}</ExecutionDelay>
                                        <DelayedActions>
                                            <IsBaseAutoCreateAsset>1</IsBaseAutoCreateAsset>
                                            <Values>
                                                <ActionList>
                                                    <Actions>
                                                        <Item>
                                                            <Action>
                                                                <Template>ActionUnlockAsset</Template>
                                                                <Values>
                                                                    <Action />
                                                                    <ActionUnlockAsset>
                                                                        <UnlockAssets>
                                                                            <Item>
                                                                                <Asset>{settle_flag}</Asset>
                                                                            </Item>
                                                                        </UnlockAssets>
                                                                    </ActionUnlockAsset>
                                                                </Values>
                                                            </Action>
                                                        </Item>
                                                    </Actions>
                                                </ActionList>
                                            </Values>
                                        </DelayedActions>
                                    </ActionDelayedActions>
                                </Values>
                            </TriggerAction>
                        </Item>
                    </TriggerActions>{subs}
                    <ResetTrigger>
                        <Template>AutoCreateTrigger</Template>
                        <Values>
                            <Trigger>
                                <TriggerCondition>
                                    <Template>ConditionTimer</Template>
                                    <Values>
                                        <Condition />
                                        <ConditionTimer>
                                            <TimeLimit>2000</TimeLimit>
                                        </ConditionTimer>
                                    </Values>
                                </TriggerCondition>
                            </Trigger>
                        </Values>
                    </ResetTrigger>
                </Trigger>
                <TriggerSetup>
                    <AutoRegisterTrigger>1</AutoRegisterTrigger>
                </TriggerSetup>
            </Values>
        </Asset>
    </ModOp>
'''

# Save-ID flag asset (Part A): identical shape to FLAG_ASSET below (the
# settle flag forge proved byte-identical) -- one ModOp per flag, anchor
# Player has 10 000 Asset (133179), Locked, AutoRegisterTrigger 0.
SAVEID_FLAG_TRIGGER = '''    <ModOp Type="addNextSibling" GUID="133179">
        <Asset>
            <Template>FeatureUnlock</Template>
            <Values>
                <Standard>
                    <GUID>{guid}</GUID>
                    <Name>{name}</Name>
                </Standard>
                <Locked />
                <Trigger>
                    <TriggerCondition>
                        <IsBaseAutoCreateAsset>1</IsBaseAutoCreateAsset>
                        <Values>
                            <Condition />
                            <ConditionAlwaysTrue />
                        </Values>
                    </TriggerCondition>
                    <ResetTrigger>
                        <IsBaseAutoCreateAsset>1</IsBaseAutoCreateAsset>
                        <Values>
                            <EmptyAutoCreateValue />
                        </Values>
                    </ResetTrigger>
                </Trigger>
                <TriggerSetup>
                    <AutoRegisterTrigger>0</AutoRegisterTrigger>
                    <UsedBySecondParties>0</UsedBySecondParties>
                </TriggerSetup>
            </Values>
        </Asset>
    </ModOp>
'''

FLAG_ASSET = '''    <ModOp Type="addNextSibling" GUID="133179">
        <Asset>
            <Template>FeatureUnlock</Template>
            <Values>
                <Standard>
                    <GUID>{guid}</GUID>
                    <Name>{name}</Name>
                </Standard>
                <Locked />
                <Trigger>
                    <TriggerCondition>
                        <IsBaseAutoCreateAsset>1</IsBaseAutoCreateAsset>
                        <Values>
                            <Condition />
                            <ConditionAlwaysTrue />
                        </Values>
                    </TriggerCondition>
                    <ResetTrigger>
                        <IsBaseAutoCreateAsset>1</IsBaseAutoCreateAsset>
                        <Values>
                            <EmptyAutoCreateValue />
                        </Values>
                    </ResetTrigger>
                </Trigger>
                <TriggerSetup>
                    <AutoRegisterTrigger>0</AutoRegisterTrigger>
                    <UsedBySecondParties>0</UsedBySecondParties>
                </TriggerSetup>
            </Values>
        </Asset>
    </ModOp>
'''

SETTLE_TRIGGER = '''    <ModOp Type="addNextSibling" GUID="130248">
        <Asset>
            <Template>Trigger</Template>
            <Values>
                <Standard>
                    <GUID>{guid}</GUID>
                    <Name>{name}</Name>
                </Standard>
                <Trigger>
                    <TriggerCondition>
                        <Template>ConditionUnlocked</Template>
                        <Values>
                            <Condition />
                            <ConditionUnlocked>
                                <UnlockNeeded>{flag}</UnlockNeeded>
                            </ConditionUnlocked>
                        </Values>
                    </TriggerCondition>
                    <TriggerActions>
                        <Item>
                            <TriggerAction>
                                <Template>ActionExecuteScript</Template>
                                <Values>
                                    <Action />
                                    <ActionExecuteScript>
                                        <ScriptFileName>data/script/{script}</ScriptFileName>
                                    </ActionExecuteScript>
                                </Values>
                            </TriggerAction>
                        </Item>
                        <Item>
                            <TriggerAction>
                                <Template>ActionLockAsset</Template>
                                <Values>
                                    <Action />
                                    <ActionLockAsset>
                                        <LockAssets>
                                            <Item>
                                                <Asset>{flag}</Asset>
                                            </Item>
                                        </LockAssets>
                                    </ActionLockAsset>
                                </Values>
                            </TriggerAction>
                        </Item>
                    </TriggerActions>{subs}
                    <ResetTrigger>
                        <Template>AutoCreateTrigger</Template>
                        <Values>
                            <Trigger>
                                <TriggerCondition>
                                    <Template>ConditionTimer</Template>
                                    <Values>
                                        <Condition />
                                        <ConditionTimer>
                                            <TimeLimit>100</TimeLimit>
                                        </ConditionTimer>
                                    </Values>
                                </TriggerCondition>
                            </Trigger>
                        </Values>
                    </ResetTrigger>
                </Trigger>
                <TriggerSetup>
                    <AutoRegisterTrigger>1</AutoRegisterTrigger>
                </TriggerSetup>
            </Values>
        </Asset>
    </ModOp>
'''

SUB_WRAP_OPEN = '''
                    <SubTriggers>'''
SUB_WRAP_CLOSE = '''
                    </SubTriggers>'''

SUB_CREATIVE_ITEM = '''
                        <Item>
                            <SubTrigger>
                                <Template>AutoCreateTrigger</Template>
                                <Values>
                                    <Trigger>
                                        <TriggerCondition>
                                            <Template>ConditionIsCreativeMode</Template>
                                            <Values>
                                                <ConditionPropsNegatable />
                                                <Condition />
                                                <ConditionIsCreativeMode />
                                            </Values>
                                        </TriggerCondition>
                                    </Trigger>
                                </Values>
                            </SubTrigger>
                        </Item>'''

SUB_NOT_CREATIVE_ITEM = '''
                        <Item>
                            <SubTrigger>
                                <Template>AutoCreateTrigger</Template>
                                <Values>
                                    <Trigger>
                                        <TriggerCondition>
                                            <Template>ConditionIsCreativeMode</Template>
                                            <Values>
                                                <ConditionPropsNegatable>
                                                    <NegateCondition>1</NegateCondition>
                                                </ConditionPropsNegatable>
                                                <Condition />
                                                <ConditionIsCreativeMode />
                                            </Values>
                                        </TriggerCondition>
                                    </Trigger>
                                </Values>
                            </SubTrigger>
                        </Item>'''

SUB_NOT_HIDE_SESSION_ITEM = '''
                        <Item>
                            <SubTrigger>
                                <Template>AutoCreateTrigger</Template>
                                <Values>
                                    <Trigger>
                                        <TriggerCondition>
                                            <Template>ConditionActiveSession</Template>
                                            <Values>
                                                <Condition />
                                                <ConditionActiveSession>
                                                    <ActiveSession>__HIDE__</ActiveSession>
                                                    <SessionBlacklist>1</SessionBlacklist>
                                                </ConditionActiveSession>
                                            </Values>
                                        </TriggerCondition>
                                    </Trigger>
                                </Values>
                            </SubTrigger>
                        </Item>'''

SUB_CREATIVE = SUB_WRAP_OPEN + SUB_CREATIVE_ITEM + SUB_WRAP_CLOSE
SUB_NOT_CREATIVE = SUB_WRAP_OPEN + SUB_NOT_CREATIVE_ITEM + SUB_WRAP_CLOSE


class EmitError(Exception):
    """An argument, registry or GUID-range problem the owner can fix."""


@dataclass
class Emission:
    outputs: dict[str, str]
    allocation: dict[str, str]
    report: str


def lua_string(text: object) -> str:
    return str(text).replace("\\", "\\\\").replace('"', '\\"')


def guid_sort(values: object) -> list[str]:
    return sorted((str(v) for v in values), key=lambda g: (int(g), g))


def lua_item_lines(values: object, indent: str = "    ", per_line: int = 12) -> str:
    ordered = guid_sort(values)
    if not ordered:
        return indent + "-- (none)"
    lines: list[str] = []
    for start in range(0, len(ordered), per_line):
        lines.append(indent + ", ".join(ordered[start:start + per_line]))
    return ",\n".join(lines)


def lua_int_map(mapping: dict[str, int], indent: str = "    ") -> str:
    """A deterministic Lua table keyed by numeric GUID with integer values."""
    lines: list[str] = []
    for key in sorted(mapping, key=lambda g: (int(g), g)):
        lines.append("%s[%s] = %d," % (indent, key, mapping[key]))
    if not lines:
        return indent + "-- (none)"
    return "\n".join(lines)


def registry_digest(registry: dict) -> str:
    """First 8 hex of the canonical registry JSON.

    Canonical means sorted keys and no insignificant whitespace, so the same
    registry always hashes the same and two emits stay byte-identical.
    """
    canonical = json.dumps(
        registry, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:8]


def render_known(known_sessions: dict[str, str]) -> str:
    """One Lua table body: numeric session GUID -> display name."""
    lines = []
    for guid in sorted(known_sessions, key=lambda g: (int(g), g)):
        lines.append('    [%s] = "%s",' % (guid, lua_string(known_sessions[guid])))
    return "\n".join(lines)


def render_log(ident: str, named: list, known: list[dict],
               build: str = MOD_VERSION, session_count: int = 0,
               registry_hash: str = "",
               fp_levels: tuple[int, ...] = SNAPSHOT_FP_LEVELS_FALLBACK,
               rehide_watch: list[str] | tuple[str, ...] = ()) -> str:
    named_lua = ", ".join(str(g) for g in named)
    helpers = (
        SNAPSHOT_LUA_HELPERS
        .replace("__SNAPSHOT_MAX__", str(SNAPSHOT_MAX_FILES))
        .replace("__SNAPSHOT_LEVELS__",
                 ", ".join(str(l) for l in fp_levels))
        .replace("__SAVEID_FLAGS__",
                 ", ".join(str(g) for g in SAVEID_FLAG_GUIDS))
        .replace("__REHIDE_WATCH__",
                 ", ".join(str(g) for g in rehide_watch))
    )
    # Early helpers come FIRST: snapshot_read (in LOG_LUA) calls
    # snapshot_fingerprint/snapshot_list. The late helpers (cap + re-hide)
    # call marker_now/note_fail/marker_exists from LOG_LUA, so they are
    # spliced AFTER the log block. Lua locals must precede use.
    early, _sep, late = helpers.partition(_EARLY_SPLIT)
    if not _sep:
        raise EmitError("snapshot helpers split point missing (internal)")
    late = _EARLY_SPLIT + late
    if not rehide_watch:
        # No watch list (restore/creative): drop the re-hide helper so the
        # write-order pin sees only real writes in those scripts.
        rstart = late.find("-- Watch list for SBR-21 re-hide")
        if rstart >= 0:
            late = late[:rstart]
    body = (
        LOG_LUA.replace("__IDENT__", ident)
        .replace("__NAMED__", named_lua)
        .replace("__KNOWN__", render_known(known))
        .replace("__LOGFILE__", LOG_FILE)
        .replace("__LOGBACKUP__", LOG_BACKUP)
        .replace("__LOGCURSOR__", LOG_CURSOR)
        .replace("__LIMIT__", str(LOG_LIMIT))
        .replace("__WINDOW__", str(LOG_WINDOW))
        .replace("__MARKERAGE__", str(MARKER_AGE))
        .replace("__DEBUGOFF__", DEBUG_OFF)
        .replace("__BUILD__", lua_string(build))
        .replace("__SESSIONS__", str(session_count))
        .replace("__REGISTRY__", lua_string(registry_hash))
        .replace("__SNAPSHOT_PATTERN__", snapshot_header_pattern())
    )
    return early + body + late


def settle_subs(creative: bool, hide_session: str) -> str:
    mode = SUB_CREATIVE_ITEM if creative else SUB_NOT_CREATIVE_ITEM
    not_hide = SUB_NOT_HIDE_SESSION_ITEM.replace("__HIDE__", str(hide_session))
    return SUB_WRAP_OPEN + mode + not_hide + SUB_WRAP_CLOSE


def localized(text: str) -> dict[str, str]:
    return {lang: text for lang in LANGS}


def _registry_guids(registry: dict) -> set[str]:
    """Every GUID the registry already uses, so an allocation cannot collide."""
    seen: set[str] = set()

    def add(value: object) -> None:
        text = str(value).strip()
        if text.isdigit():
            seen.add(str(int(text)))

    for raw in registry.get("global_keep_unlocked", []) or []:
        add(raw)
    for region in (registry.get("regions") or {}).values():
        if not isinstance(region, dict):
            continue
        for field in ("region_asset",):
            add(region.get(field))
        for item in region.get("menu_items", []) or []:
            add(item)
    for entry in registry.get("sessions", []):
        if not isinstance(entry, dict):
            continue
        for field in ("session_guid",):
            add(entry.get(field))
        for field in ("categories", "items", "session_additions",
                      "content_items", "progression_items", "always_on_entry",
                      "keep_unlocked"):
            for item in entry.get(field, []) or []:
                add(item)
    for entry in registry.get("vanilla_sessions", []) or []:
        if isinstance(entry, dict):
            add(entry.get("guid"))
    return seen


def _alloc_library(registry: dict) -> dict:
    library = registry.get("guid_library")
    if not isinstance(library, dict):
        library = {}
        registry["guid_library"] = library
    library.setdefault("start", str(BLOCK_START))
    library.setdefault("end", str(BLOCK_END))
    allocations = library.get("allocations")
    if not isinstance(allocations, dict):
        allocations = {}
        library["allocations"] = allocations
    # Retired keys are allocation keys this build no longer emits. Their GUIDs
    # stay reserved forever so a later first-fit can never hand one out again
    # (a retired GUID may already sit in a save or another mod's reference).
    retired = library.get("retired")
    if not isinstance(retired, dict):
        retired = {}
        library["retired"] = retired
    start = int(str(library["start"]))
    end = int(str(library["end"]))
    if start > end:
        raise EmitError(f"guid_library.start {start} is greater than end {end}")
    return library


def _slot_order(vanilla_sessions: list[dict],
                sessions: list) -> list[tuple[str, str]]:
    """(allocation key, trigger name) in emission order.

    The shared machinery comes first and is allocated inside SBR's reserved
    block. One apply trigger, one hide trigger and one entry apply trigger per
    real session come last, each allocated inside that session's own
    `guid_range`, never from the block. The scripts are generic; the session
    name is only in the trigger's display Name. Apply precedes hide, and hide
    precedes entry apply, so every already-recorded GUID keeps its number and a
    new trigger gets the next free one.
    """
    slots: list[tuple[str, str]] = []
    for entry in vanilla_sessions:
        slots.append((
            f"vanilla_restore:{entry['guid']}",
            f"Restore Session Based Regions in {entry['name']}",
        ))
    for entry in vanilla_sessions:
        slots.append((
            f"vanilla_restore_creative:{entry['guid']}",
            f"Restore Session Based Regions in creative ({entry['name']})",
        ))
    slots.extend([
        ("generic_restore", "Restore Session Based Regions in any other session"),
        ("generic_restore_creative", "Restore Session Based Regions in any other session (creative)"),
        ("settle_flag", "Session Based Regions settle flag"),
        ("settle_restore", "Settle Session Based Regions after the arrival delay"),
        ("settle_restore_creative", "Settle Session Based Regions after the arrival delay (creative)"),
    ])
    for session in sessions:
        slots.append((
            f"apply:{session.session_guid}",
            f"Apply Session Based Regions content in {session.session_name}",
        ))
    for session in sessions:
        slots.append((
            f"hide:{session.session_guid}",
            f"Hide Session Based Regions menus in {session.session_name}",
        ))
    for session in sessions:
        slots.append((
            f"entry_apply:{session.session_guid}",
            f"Apply Session Based Regions content on entry in {session.session_name}",
        ))
    return slots


def allocate(registry: dict, vanilla_sessions: list[dict],
             vanilla_guids: set[str], sessions: list | None = None
             ) -> dict[str, str]:
    library = _alloc_library(registry)
    block_start = int(str(library["start"]))
    block_end = int(str(library["end"]))
    allocations = library["allocations"]
    retired = library["retired"]

    # One flat list of slots, so the live allocation keys are known before the
    # reserved set is built.
    ordered = _slot_order(vanilla_sessions, list(sessions or []))
    live_keys = {key for key, _name in ordered}

    both = live_keys & set(retired)
    if both:
        raise EmitError(
            f"guid_library.retired lists live key(s) {sorted(both)}; a key is "
            "either live or retired, never both"
        )
    # An allocation whose slot is gone is retired, not dropped: dropping it
    # would let first-fit hand its GUID out again.
    for key in [k for k in allocations if k not in live_keys]:
        retired.setdefault(key, allocations.pop(key))

    reserved = _registry_guids(registry) | set(vanilla_guids)
    for raw in retired.values():
        text = str(raw).strip()
        if not text.isdigit():
            raise EmitError(
                f"guid_library.retired records a non-numeric GUID {raw!r}")
        reserved.add(str(int(text)))

    # A session's apply trigger comes from that session mod's own GUID band,
    # declared as the session's `guid_range`. SBR's block is machinery only,
    # so a session range must not overlap it.
    session_ranges: dict[str, tuple[int, int]] = {}
    for session in list(sessions or []):
        guid_range = getattr(session, "guid_range", None)
        if guid_range is None:
            raise EmitError(
                f"apply:{session.session_guid} has no guid_range: "
                f"{session.session_name} ({session.session_guid}) must declare "
                "the slice of its own GUID band its apply and hide triggers "
                "may use; SBR's block holds machinery only"
            )
        lo, hi = int(guid_range[0]), int(guid_range[1])
        if lo > hi:
            raise EmitError(
                f"apply:{session.session_guid} guid_range {lo}-{hi} is inverted")
        if lo <= block_end and hi >= block_start:
            raise EmitError(
                f"apply:{session.session_guid} guid_range {lo}-{hi} overlaps "
                f"SBR's reserved machinery block {block_start}-{block_end}; a "
                "session's triggers come from its own band, not SBR's block"
            )
        for prefix in ("apply", "hide", "entry_apply"):
            session_ranges[f"{prefix}:{session.session_guid}"] = (lo, hi)

    result: dict[str, str] = {}

    # The shared machinery, then one apply trigger, one hide trigger and one
    # entry apply trigger per real session. All session triggers come from that
    # session's own guid_range (see session_ranges above).
    #
    # A GUID already pinned to a live key is off-limits to first-fit for any
    # other key, even before that key's turn. Without this, a freed apply slot
    # could first-fit onto a still-pinned hide or entry apply GUID and collide.
    pinned: dict[int, str] = {}
    for key in live_keys:
        if key in allocations:
            text = str(allocations[key]).strip()
            if text.isdigit():
                pinned[int(text)] = key
    used: set[int] = set()
    for key, _name in ordered:
        if key in session_ranges:
            start, end = session_ranges[key]
            where = f"its session guid_range {start}-{end}"
        else:
            start, end = block_start, block_end
            where = f"SBR's reserved machinery block {start}-{end}"
        chosen: int | None = None
        if key in allocations:
            chosen = int(str(allocations[key]).strip())
        if chosen is None:
            for candidate in range(start, end + 1):
                if (candidate not in used
                        and str(candidate) not in reserved
                        and pinned.get(candidate, key) == key):
                    chosen = candidate
                    break
            if chosen is None:
                raise EmitError(
                    f"{key}: {where} is full; widen that range in the "
                    "session fragment"
                )
        if chosen < start or chosen > end:
            raise EmitError(
                f"allocated GUID {chosen} for {key} is outside {where}"
            )
        if str(chosen) in reserved:
            raise EmitError(
                f"allocated GUID {chosen} for {key} is already used by the "
                "registry, a vanilla asset or a retired allocation"
            )
        if chosen in used:
            raise EmitError(
                f"allocated GUID {chosen} for {key} collides with another "
                "allocation in guid_library.allocations"
            )
        used.add(chosen)
        result[key] = str(chosen)

    # The ledger records the machinery block and each session's own apply and
    # hide trigger allocations.
    library["allocations"] = {key: result[key] for key, _ in ordered}
    return result


def _known_sessions(selected: list, vanilla_sessions: list[dict]) -> dict[str, str]:
    """The emitted session GUID -> name table.

    Starts from the single KNOWN_SESSION_NAMES dict, then adds the registered
    sessions from the registry fragments so a consumer's name is never stale.
    A registry name wins over a static one; a vanilla name only fills a slot the
    static dict does not already own.
    """
    known: dict[str, str] = dict(KNOWN_SESSION_NAMES)
    for session in selected:
        known[session.session_guid] = session.session_name
    for entry in vanilla_sessions:
        known.setdefault(entry["guid"], entry["name"])
    return known


def session_label(known: dict[str, str], sid: object) -> str:
    """The runtime log's `session=` label, as Python reference.

    The emitted Lua `session_name` helper is the same rule: a GUID in the table
    prints `GUID(Name)`; anything else prints `GUID(unregistered)`. Keeping this
    here lets a unit test assert both cases without launching the game.
    """
    text = str(sid)
    try:
        key = str(int(text))
    except (TypeError, ValueError):
        return text
    name = known.get(key)
    if name is not None:
        return f"{text}({name})"
    return f"{text}(unregistered)"


def anchor_session(sessions: list) -> str:
    """The generic-restore blacklist anchor, pinned independently of sort order.

    The anchor is the numerically smallest real session GUID, so merging
    fragments in a different filename order (or adding a later fragment) does
    not silently move the generic and settle triggers to another session.
    """
    if not sessions:
        raise EmitError("no real session to anchor the generic restore trigger")
    return min(
        (session.session_guid for session in sessions),
        key=lambda guid: (int(guid), guid),
    )


def plan_emission(registry: dict, policy: "generate.Policy",
                  include_placeholders: bool = False,
                  vanilla_guids: set[str] | None = None) -> Emission:
    """Build every output in memory. Never writes a file."""
    vanilla_guids = set(vanilla_guids or ())
    real = [s for s in policy.sessions if not s.placeholder]
    selected = list(policy.sessions) if include_placeholders else real
    if not selected:
        raise EmitError("the registry has no real (non-placeholder) session to emit")
    if not include_placeholders and any(s.placeholder for s in selected):
        raise EmitError("placeholder sessions leaked into the emission")
    vanilla_sessions = [dict(entry) for entry in policy.vanilla_sessions]
    # One apply trigger per real session; placeholders are never shipped.
    allocation = allocate(registry, vanilla_sessions, vanilla_guids, real)

    # The digest is taken after allocation so it is identical on a re-emit
    # that reads the recorded registry back in.
    digest = registry_digest(registry)
    session_count = len(real)

    known = _known_sessions(selected, vanilla_sessions)
    vanilla_named = [entry["guid"] for entry in vanilla_sessions]
    always = guid_sort(policy.global_keep_unlocked)
    # Placeholder sessions are offline fixtures. Their owned GUIDs must never
    # reach a shipped hide set or restore list, so they are subtracted before
    # anything is rendered. The policy itself still lets the fixtures exercise
    # the two-session hide rule.
    placeholder_owned: set[str] = set()
    for session in policy.sessions:
        if session.placeholder:
            placeholder_owned |= session.owned
    hide_sets = {
        s.session_guid: frozenset(set(policy.hide_set(s)) - placeholder_owned)
        for s in selected
    }
    restore_items: set[str] = set()
    for values in hide_sets.values():
        restore_items |= set(values)
    restore_items = guid_sort(restore_items)
    content_sets = {s.session_guid: s.content_items for s in selected}
    progression_sets = {s.session_guid: s.progression_items for s in selected}
    always_sets = {s.session_guid: s.always_on_entry for s in selected}
    forced_sets = {s.session_guid: s.forced_content for s in selected}
    tier_sets = {s.session_guid: s.tier_goods for s in selected}
    content_union: set[str] = set()
    for values in content_sets.values():
        content_union |= set(values)
    content_union = guid_sort(content_union)
    # Every never-unlock menu item in every region of the registry, not only
    # the emitted sessions' regions. The restore scripts run in each vanilla
    # region, so the Old World Moderate tier must reach NEVER_UNLOCK even when
    # it carries no emitted session. The restore skips each item's trigger and
    # relocks it for the current participant, leaving an AI company's own state
    # untouched.
    never_unlock: set[str] = set()
    for region in policy.regions.values():
        never_unlock |= set(region.never_unlock)
    never_unlock = guid_sort(never_unlock)

    # Restore catch-up rows: host items whose vanilla unlock is a plain
    # PopulationByLevel threshold and nothing else. Built from the indexed
    # unlock triggers; an item must be in the restore union, never in
    # NEVER_UNLOCK or CONTENT, and its trigger must carry no creative, DLC,
    # multiplayer, quest or session condition and no sub-trigger. Preview-only
    # (unhide) items are excluded by construction: only `unlock` lists count.
    never_set = set(never_unlock)
    content_set = set(content_union)
    restore_set = set(restore_items)
    plain_rows: dict[str, tuple[str, int]] = {}
    idx_path = DATA_ROOT / "configs" / "vanilla_unlock_triggers.json"
    try:
        idx = json.loads(idx_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        idx = {}
    for _tg, info in idx.items():
        if not isinstance(info, dict):
            continue
        conds = [str(c) for c in (info.get("conds") or [])]
        top = info.get("cond_top")
        if top != "ConditionPlayerCounter" or conds != ["ConditionPlayerCounter"]:
            continue
        if info.get("sub"):
            continue
        counters = info.get("counters") or []
        if len(counters) != 1:
            continue
        kind, level, count = (list(counters[0]) + [None, None, None])[:3]
        if kind != "PopulationByLevel":
            continue
        try:
            cnt = int(count)
        except (TypeError, ValueError):
            continue
        for item in info.get("unlock") or []:
            item = str(item)
            if item not in restore_set or item in never_set or item in content_set:
                continue
            prev = plain_rows.get(item)
            # Lowest threshold wins on a duplicate: the earliest plain unlock
            # is the one the player earned first.
            if prev is None or cnt < prev[1]:
                plain_rows[item] = (str(level), cnt)
    if plain_rows:
        restore_thresholds_lua = "\n".join(
            "    { item = %s, level = %s, count = %d }," % (item, plain_rows[item][0], plain_rows[item][1])
            for item in sorted(plain_rows, key=lambda g: int(g))
        )
    else:
        restore_thresholds_lua = "    -- (none)"

    # The public build ships this compact list derived from vanilla defaults
    # and trigger data; refresh it when those source indexes change.
    try:
        sentinel_data = json.loads((DATA_ROOT / "configs" / "entry-sentinels.json").read_text(encoding="utf-8"))
        sentinel_guids = [str(g) for g in sentinel_data["guids"]]
    except (OSError, UnicodeDecodeError, json.JSONDecodeError, KeyError, TypeError):
        sentinel_guids = []
    sentinels_lua = (
        "\n".join("    %s," % g for g in sentinel_guids)
        if sentinel_guids else "    -- (none)"
    )

    # Snapshot fingerprint levels: every host population level the restore
    # thresholds name (distinct, sorted), so writer and reader share the
    # exact set. Empty (index absent) falls back to the starter levels.
    fp_level_set = sorted({lvl for _i, lvl, _c in
                           ((i, l, c) for i, l, c in
                            re.findall(r"\{ item = (\d+), level = (\d+), "
                                       r"count = (\d+) \}",
                                       restore_thresholds_lua))})
    fp_levels: tuple[int, ...] = (
        tuple(int(l) for l in fp_level_set)
        if fp_level_set else SNAPSHOT_FP_LEVELS_FALLBACK)

    # SBR-21 watch list: hide-set GUIDs any trigger in vanilla or the
    # library mods can unlock (ActionUnlockAsset or UnhideAssets in the
    # indexed vanilla triggers, plus the White and Cold unlocks the
    # 2026-12-14 evidence names). Generated offline, never hand-picked:
    # apply relocks only these between full relocks, every 10 s at most.
    rehide_watch_set: set[str] = set()
    try:
        _unlocked_by_trigger21: set[str] = set()
        for _info in idx.values():
            if isinstance(_info, dict):
                _unlocked_by_trigger21.update(
                    str(a) for a in (_info.get("unlock") or []))
                _unlocked_by_trigger21.update(
                    str(a) for a in (_info.get("unhide") or []))
        rehide_watch_set = {g for g in _unlocked_by_trigger21
                            if g in restore_set} | {
            "1742004391",  # Ice Building Menu (NW), White and Cold evidence
        } & set(restore_set)
    except Exception:
        rehide_watch_set = set()
    rehide_watch = sorted(rehide_watch_set, key=lambda g: int(g))


    outputs: dict[str, str] = {}

    # ------------------------------------------------------------------ Lua --
    # No per-session hide script. Each session's hide trigger runs the shared
    # apply script, whose HIDE_SETS relock runs after the session's own unlock,
    # so the arrival frame both unlocks the content and relocks the hide set.
    # That keeps the shared package session-name-free while carrying the same
    # policy.
    def table_of(sets: dict[str, object]) -> str:
        lines = []
        for session in selected:
            lines.append(
                "    [%s] = {\n%s\n    }," % (
                    session.session_guid,
                    lua_item_lines(sets[session.session_guid], indent="        "),
                )
            )
        return "\n".join(lines)

    def threshold_table() -> str:
        """Deterministic Lua table of catch-up rows: session -> {item, level,
        count}. Rows are sorted by item GUID so two runs are byte-identical."""
        lines = []
        for session in selected:
            rows = sorted(
                session.progression_thresholds, key=lambda row: int(row.item))
            if rows:
                body = "\n".join(
                    "        { item = %s, level = %s, count = %d },"
                    % (row.item, row.level, row.count)
                    for row in rows
                )
            else:
                body = "        -- (none)"
            lines.append("    [%s] = {\n%s\n    }," % (
                session.session_guid, body))
        return "\n".join(lines) if lines else "    -- (none)"

    hide_sets_lua = table_of(hide_sets)
    progression_sets_lua = table_of(progression_sets)
    always_sets_lua = table_of(always_sets)
    forced_sets_lua = table_of(forced_sets)
    tier_sets_lua = table_of(tier_sets)
    expected_hide = {
        s.session_guid: len(hide_sets[s.session_guid]) for s in selected}
    expected_progression = {
        s.session_guid: len(progression_sets[s.session_guid]) for s in selected}
    expected_always = {
        s.session_guid: len(always_sets[s.session_guid]) for s in selected}

    restore_watch = WATCH_LUA + WATCH_RESTORE_LUA.replace(
        "__WATCH_FLAG__", str(allocation["settle_flag"]))
    restore = RESTORE_LUA
    restore = restore.replace("__HIDE_SETS__", hide_sets_lua)
    restore = restore.replace("__ITEMS__", lua_item_lines(restore_items))
    restore = restore.replace("__NEVER__", lua_item_lines(never_unlock))
    restore = restore.replace("__CONTENT__", lua_item_lines(content_union))
    restore = restore.replace("__ALWAYS__", lua_item_lines(always))
    restore = restore.replace("__THRESHOLDS__", restore_thresholds_lua)
    restore = restore.replace("__SETTLE_FLAG__", str(allocation["settle_flag"]))
    restore = restore.replace("__SENTINELS__", sentinels_lua)
    restore = restore.replace("__MARKER__", RESTORE_MARKER)
    restore = restore.replace("__MARKER_CREATIVE__", CREATIVE_MARKER)
    restore = restore.replace("__APPLY_MARKER__", APPLY_MARKER)
    restore = restore.replace("__LOG__", render_log(
        f"{SCRIPT_STEM}_restore", vanilla_named, known,
        MOD_VERSION, session_count, digest, fp_levels, ())
        + restore_watch)
    outputs[f"data/script/{SCRIPT_STEM}_restore.lua"] = restore

    creative = CREATIVE_LUA
    creative = creative.replace("__HIDE_SETS__", hide_sets_lua)
    creative = creative.replace("__ITEMS__", lua_item_lines(restore_items))
    creative = creative.replace("__NEVER__", lua_item_lines(never_unlock))
    creative = creative.replace("__CONTENT__", lua_item_lines(content_union))
    creative = creative.replace("__ALWAYS__", lua_item_lines(always))
    creative = creative.replace("__MARKER__", CREATIVE_MARKER)
    creative = creative.replace("__APPLY_MARKER__", APPLY_MARKER)
    creative = creative.replace("__LOG__", render_log(
        f"{SCRIPT_STEM}_restore_creative", vanilla_named, known,
        MOD_VERSION, session_count, digest, fp_levels, ())
        + restore_watch)
    outputs[f"data/script/{SCRIPT_STEM}_restore_creative.lua"] = creative

    apply = APPLY_LUA
    apply = apply.replace("__PROGRESSION__", progression_sets_lua)
    apply = apply.replace("__PROGRESSION_THRESHOLDS__", threshold_table())
    apply = apply.replace("__FORCED__", forced_sets_lua)
    apply = apply.replace("__ALWAYS_ON_ENTRY__", always_sets_lua)
    apply = apply.replace("__TIER_GOODS__", tier_sets_lua)
    apply = apply.replace("__HIDE_SETS__", hide_sets_lua)
    apply = apply.replace("__EXPECTED_HIDE_MIN__", lua_int_map(expected_hide))
    apply = apply.replace(
        "__EXPECTED_PROGRESSION__", lua_int_map(expected_progression))
    apply = apply.replace(
        "__EXPECTED_ALWAYS__", lua_int_map(expected_always))
    apply = apply.replace("__ALWAYS__", lua_item_lines(always))
    apply = apply.replace("__ITEMS__", lua_item_lines(restore_items))
    apply = apply.replace("__NEVER__", lua_item_lines(never_unlock))
    apply = apply.replace("__SENTINELS__", sentinels_lua)
    apply = apply.replace("__MARKER__", RESTORE_MARKER)
    apply = apply.replace("__MARKER_CREATIVE__", CREATIVE_MARKER)
    apply = apply.replace("__APPLY_MARKER__", APPLY_MARKER)
    apply = apply.replace("__LOG__", render_log(
        f"{SCRIPT_STEM}_apply", vanilla_named, known,
        MOD_VERSION, session_count, digest, fp_levels, rehide_watch)
        + WATCH_LUA + WATCH_APPLY_LUA)
    outputs[f"data/script/{SCRIPT_STEM}_apply.lua"] = apply

    # ---------------------------------------------------------------- XML --
    # Each real session's apply and hide triggers are emitted here by SBR
    # itself; the apply trigger runs this package's data/script/sbr_apply.lua,
    # the hide trigger runs data/script/sbr_restore.lua.
    trigger_chunks: list[str] = []
    for entry in vanilla_sessions:
        trigger_chunks.append(SESSION_ACTIVE_TRIGGER.format(
            guid=allocation[f"vanilla_restore:{entry['guid']}"],
            name=f"Restore Session Based Regions in {entry['name']}",
            session=entry["guid"],
            script=f"{SCRIPT_STEM}_restore.lua",
            subs=SUB_NOT_CREATIVE,
        ))
    for entry in vanilla_sessions:
        trigger_chunks.append(SESSION_ACTIVE_TRIGGER.format(
            guid=allocation[f"vanilla_restore_creative:{entry['guid']}"],
            name=f"Restore Session Based Regions in creative ({entry['name']})",
            session=entry["guid"],
            script=f"{SCRIPT_STEM}_restore_creative.lua",
            subs=SUB_CREATIVE,
        ))
    trigger_chunks.append(FLAG_ASSET.format(
        guid=allocation["settle_flag"],
        name="Session Based Regions settle flag",
    ))
    # The generic path names one stable real session as the blacklist anchor.
    # The restore script also checks every session, so a second real session is
    # still handled correctly; its own apply trigger covers a direct load. The
    # anchor is pinned by GUID, never by fragment merge order.
    anchor = anchor_session(real)
    trigger_chunks.append(GENERIC_TRIGGER.format(
        guid=allocation["generic_restore"],
        name="Restore Session Based Regions in any other session",
        hide_session=anchor,
        script=f"{SCRIPT_STEM}_restore.lua",
        settle_flag=allocation["settle_flag"],
        delay=500,
        subs=SUB_NOT_CREATIVE,
    ))
    trigger_chunks.append(GENERIC_TRIGGER.format(
        guid=allocation["generic_restore_creative"],
        name="Restore Session Based Regions in any other session (creative)",
        hide_session=anchor,
        script=f"{SCRIPT_STEM}_restore_creative.lua",
        settle_flag=allocation["settle_flag"],
        delay=500,
        subs=SUB_CREATIVE,
    ))
    # Part A save-ID flags (forge's block, Scratch/sbr_saveid_flags/):
    # 16 invisible FeatureUnlock assets, verbatim copies of the settle
    # flag, anchored on Player has 10 000 Asset (133179). Registered as
    # saveid_flag:01..16. In NO hide set, NEVER_UNLOCK, CONTENT_ITEMS
    # or ALWAYS set -- any relock rewrites the save's ID.
    for _i, _fguid in enumerate(SAVEID_FLAG_GUIDS, start=1):
        trigger_chunks.append(SAVEID_FLAG_TRIGGER.format(
            guid=_fguid,
            name=f"Session Based Regions save id flag {_i:02d}",
        ))
    trigger_chunks.append(SETTLE_TRIGGER.format(
        guid=allocation["settle_restore"],
        name="Settle Session Based Regions after the arrival delay",
        flag=allocation["settle_flag"],
        script=f"{SCRIPT_STEM}_restore.lua",
        subs=settle_subs(False, anchor),
    ))
    trigger_chunks.append(SETTLE_TRIGGER.format(
        guid=allocation["settle_restore_creative"],
        name="Settle Session Based Regions after the arrival delay (creative)",
        flag=allocation["settle_flag"],
        script=f"{SCRIPT_STEM}_restore_creative.lua",
        subs=settle_subs(True, anchor),
    ))
    # One apply trigger per real session. The trigger's primary condition is a
    # 2 s ConditionTimer, not ConditionActiveSession: a direct save load into a
    # custom session does not reliably re-arm the session condition
    # (Docs/SESSION-2026-11-22.md §3), and an always-true primary supplies no
    # elapsed-time event of its own. The timer plus the 2 s reset and
    # AutoRegisterTrigger 1 keeps the script running every 2 seconds; the
    # script itself reads the active session and returns at once for any
    # session it does not own.
    for session in real:
        trigger_chunks.append(APPLY_TRIGGER.format(
            guid=allocation[f"apply:{session.session_guid}"],
            name=f"Apply Session Based Regions content in {session.session_name}",
            script=f"{SCRIPT_STEM}_apply.lua",
        ))
    # One hide trigger per real session, in the archived proven MenuGate shape:
    # a plain ConditionActiveSession on the session GUID with no
    # SessionBlacklist, so it fires the moment the session becomes active
    # instead of waiting for the apply trigger's next 2 s tick. No SubTriggers
    # gate is needed. The 2 s reset and AutoRegisterTrigger 1 keep it live.
    #
    # It runs `sbr_apply.lua`, not `sbr_restore.lua` (LoH-54/SBR-11). In a
    # creative save the hide trigger executes on the arrival frame while the
    # entry-apply trigger does not: in sbr.log every New World -> Marudia switch
    # shows the hide script run at T (branch=hide) and the first sbr_apply run
    # 3-4 s later (branch=apply, pulse=new), and two full sbr_apply passes
    # complete inside that one second, so the gap is trigger timing, not script
    # runtime. `sbr_restore.lua`'s hide branch only relocks and returns
    # (sbr_restore.lua:700-711), so while it held this trigger the Marudia
    # Timber ProductionChain (2001202171), unlocked only by sbr_apply's
    # creative branch, waited on the 2 s timer. Pointing the hide trigger at
    # sbr_apply puts the unlock on the arrival frame in both modes: sbr_apply
    # unlocks the session's own content and then relocks the hide set
    # (sbr_apply.lua:1039-1056), and its normal-mode marker keeps a repeat to
    # one pass. The trigger GUID is unchanged (ruling 12); locks stay in Lua
    # (ruling 3); apply/restore/creative stay separate files (ruling 6).
    for session in real:
        trigger_chunks.append(SESSION_ACTIVE_TRIGGER.format(
            guid=allocation[f"hide:{session.session_guid}"],
            name=f"Hide Session Based Regions menus in {session.session_name}",
            session=session.session_guid,
            script=f"{SCRIPT_STEM}_apply.lua",
            subs="",
        ))
    # One entry apply trigger per real session: a plain ConditionActiveSession
    # on the session GUID, the same condition the hide trigger proves fires on
    # a session transition in game. It unlocks the session's content the moment
    # the session becomes active instead of on the next 2 s timer tick. The 2 s
    # reset re-arms it and AutoRegisterTrigger 1 registers it. No mode gate: the
    # entry apply must fire in creative mode too. The old not-creative SubTrigger
    # made creative rely on the 2 s timer, so the content that a relock on
    # departure (the Timber ProductionChain among it) left un-unlocked popped in
    # one to two ticks after arrival, while the creative grant covered the plain
    # buildings. The script is idempotent and creative re-applies every 2 s
    # anyway, so an extra immediate run on entry is harmless.
    for session in real:
        trigger_chunks.append(SESSION_ACTIVE_TRIGGER.format(
            guid=allocation[f"entry_apply:{session.session_guid}"],
            name=f"Apply Session Based Regions content on entry in {session.session_name}",
            session=session.session_guid,
            script=f"{SCRIPT_STEM}_apply.lua",
            subs="",
        ))
    outputs["data/config/export/main/asset/assets.xml"] = (
        "<ModOps>\n"
        "    <!-- Generated by Session Based Regions emit.py. Do not hand edit. -->\n"
        + "".join(trigger_chunks)
        + "</ModOps>\n"
    )

    # ------------------------------------------------------------- modinfo --
    dependencies = list(DEPENDENCIES)
    load_after = list(dependencies)
    modinfo = {
        "Anno": 7,
        "Version": MOD_VERSION,
        "ModID": MOD_ID,
        "IncompatibleIds": [],
        "ModDependencies": dependencies,
        "LoadAfterIds": load_after,
        "Category": localized("Component"),
        "ModName": localized(MOD_NAME),
        "Description": localized(MOD_DESCRIPTION),
        "KnownIssues": [],
        "CreatorName": CREATOR,
        "CreatorContact": CREATOR,
    }
    outputs["modinfo.json"] = json.dumps(modinfo, indent=2) + "\n"

    # ------------------------------------------------- dependency-guids --
    # Gate allow-list (SBR-10): the lint's check 5 resolves <ActiveSession>
    # references only against vanilla, this mod, and GUIDs named in a
    # `dependency-guids.json` beside the mod root (anno_lint.py LOCAL_
    # DEPENDENCIES). The registered Enclave sessions live in their
    # consumer mods, so this file names exactly those session GUIDs --
    # generated from `selected` here, so it tracks the fragments and can
    # never drift or hand-wave an unresolved reference. Conditions stay;
    # only the gate's resolution widens. Placeholder sessions are never
    # emitted, so they are never listed.
    dep_guids = {
        session.session_guid: {"name": session.session_name}
        for session in selected
        if not session.placeholder
    }
    outputs["dependency-guids.json"] = (
        json.dumps({"guids": dep_guids}, indent=2, sort_keys=True)
        + "\n"
    )

    # --------------------------------------------------------------- texts --
    # The mod name and description, in all 11 languages. Only these two strings
    # are localised; the emitted triggers keep their internal <Name>. The
    # non-English files carry the English wording verbatim, matching the
    # project convention. Generated here so a re-emit always keeps them.
    text_entries = (
        (TEXT_NAME_LINE, MOD_NAME),
        (TEXT_DESC_LINE, MOD_DESCRIPTION),
    )
    text_body = "".join(
        "        <Text>\n"
        f"            <GUID>{guid}</GUID>\n"
        f"            <Text>{_xml_escape(value)}</Text>\n"
        "        </Text>\n"
        for guid, value in text_entries
    )
    texts_xml = (
        "<ModOps>\n"
        '    <ModOp Type="add" Path="/TextExport/Texts">\n'
        + text_body
        + "    </ModOp>\n"
        "</ModOps>\n"
    )
    for lang in LANGS:
        outputs[f"data/config/gui/texts_{lang.lower()}.xml"] = texts_xml

    # -------------------------------------------------------------- report --
    report_lines = [f"{MOD_NAME}: {len(selected)} session(s), {len(outputs)} files"]
    for session in selected:
        tag = " [PLACEHOLDER]" if session.placeholder else ""
        report_lines.append(
            f"  {session.session_name} ({session.session_guid}){tag}: "
            f"{len(content_sets[session.session_guid])} content "
            f"({len(progression_sets[session.session_guid])} progression, "
            f"{len(always_sets[session.session_guid])} always, "
            f"{len(tier_sets[session.session_guid])} tier goods, "
            f"{len(forced_sets[session.session_guid])} forced), "
            f"{len(hide_sets[session.session_guid])} hidden via "
            f"{SCRIPT_STEM}_apply.lua")
    report_lines.append(
        f"  apply triggers: {len(real)}; content union: {len(content_union)} GUIDs")
    report_lines.append(f"  restore union: {len(restore_items)} GUIDs")
    report_lines.append(
        f"  never unlock (participant relock only): {len(never_unlock)} GUIDs")
    for warning in policy.warnings:
        report_lines.append(f"  WARNING: {warning}")
    report_lines.append("  GUID allocation:")
    for key, guid in allocation.items():
        report_lines.append(f"    {guid}  {key}")
    return Emission(outputs=outputs, allocation=allocation, report="\n".join(report_lines))


def library_start(policy, registry: dict) -> str:
    return str(registry.get("guid_library", {}).get("start", BLOCK_START))


def library_end(policy, registry: dict) -> str:
    return str(registry.get("guid_library", {}).get("end", BLOCK_END))


def write_outputs(out_dir: str | Path, outputs: dict[str, str]) -> None:
    """Stage every file, then rename them all into place."""
    root = Path(out_dir)
    staged: list[tuple[Path, Path]] = []
    try:
        for rel, text in outputs.items():
            path = root / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            tmp = path.with_name(path.name + ".tmp")
            tmp.write_text(text, encoding="utf-8")
            staged.append((tmp, path))
        for tmp, path in staged:
            tmp.replace(path)
    finally:
        for tmp, _path in staged:
            if tmp.exists():
                try:
                    tmp.unlink()
                except OSError:
                    pass


def load_vanilla_guids(path: str | Path) -> set[str]:
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return set()
    guids = data.get("guids") if isinstance(data, dict) else None
    if not isinstance(guids, dict):
        return set()
    return {str(int(g)) for g in guids if str(g).isdigit()}


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--registry", default=str(DEFAULT_REGISTRY),
                        help=f"registry JSON (default: {DEFAULT_REGISTRY})")
    parser.add_argument("--out", default=str(DEFAULT_OUT),
                        help=f"emitted mod folder (default: {DEFAULT_OUT})")
    parser.add_argument("--include-placeholders", action="store_true",
                        help="emit placeholder sessions too (test-only; placeholders "
                             "live under tests/fixtures, never configs/sessions)")
    parser.add_argument("--dry-run", action="store_true",
                        help="print the plan and write nothing")
    parser.add_argument("--no-write-registry", action="store_true",
                        help="do not record the GUID allocation in the registry")
    parser.add_argument("--vanilla-index", default=str(DEFAULT_VANILLA_INDEX),
                        help=f"vanilla GUID index used for the collision check (default: {DEFAULT_VANILLA_INDEX})")
    return parser.parse_args(argv)


def _record_allocation(registry_path: Path, base: dict,
                       merged: dict) -> bool:
    """Write the allocation ledger back to the base registry only.

    The fragments, the region files and the scanner output never carry
    `guid_library`; this is the single writer, after the merge. The merged
    build is validated before the base registry is written.
    """
    rendered = json.dumps(base, indent=2, ensure_ascii=False) + "\n"
    try:
        previous = registry_path.read_text(encoding="utf-8")
    except OSError:
        previous = None
    if previous == rendered:
        return False
    generate.build_policy(merged, source=str(registry_path))
    registry_path.write_text(rendered, encoding="utf-8")
    return True


def run(args: argparse.Namespace) -> int:
    registry_path = Path(args.registry)
    try:
        base = generate.read_registry_file(registry_path)
    except generate.PolicyError as error:
        raise EmitError(str(error))
    sessions_dirs = generate.default_sessions_dirs(registry_path)

    try:
        # Merge the base registry with its fragments, region files and scanner
        # output before policy validation. The merged object is what the build
        # and the digest see; the base object is what a recorded allocation is
        # written back to.
        registry = generate.load_registry_data(
            registry_path, sessions_dir=sessions_dirs
        )
        policy = generate.build_policy(registry, source=str(registry_path))
    except generate.PolicyError as error:
        raise EmitError(str(error))

    vanilla_guids = load_vanilla_guids(args.vanilla_index)
    emission = plan_emission(
        registry, policy,
        include_placeholders=args.include_placeholders,
        vanilla_guids=vanilla_guids,
    )
    print(emission.report)
    if args.dry_run:
        print("dry run: nothing written")
        return 0

    write_outputs(args.out, emission.outputs)
    print(f"wrote {len(emission.outputs)} files to {args.out}")
    if not args.no_write_registry:
        # The ledger is owned by the merged build; copy it onto the base
        # registry so the modder-facing fragments stay allocation-free. The
        # base registry's `sessions` list stays empty: the fragments are the
        # only source of truth and the gates read them directly.
        base["guid_library"] = registry.get("guid_library", {})
        changed = _record_allocation(registry_path, base, registry)
        print(
            "recorded the GUID allocation in the registry"
            if changed else "registry already records this allocation"
        )
    return 0


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    try:
        return run(args)
    except EmitError as error:
        print(f"error: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
