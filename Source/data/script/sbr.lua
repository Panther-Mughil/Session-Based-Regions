-- Session Based Regions: locks and restores build menus. Hand-edited source;
-- the old generator (emit.py) is retired.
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

-- The Enclave tables (PROGRESSION, PROGRESSION_THRESHOLDS, FORCED,
-- ALWAYS_ON_ENTRY, TIER_GOODS, CONTENT_ITEMS_APPLY, CONTENT_OWNERS) are no
-- longer built in. They come from the Enclave files read by scanner.lua and
-- arrive at runtime in SBR_RUNTIME_SCAN.enclaves.

local ALWAYS_UNLOCKED = {
    101308, 112113, 114523, 1000178, 1500005200
}

-- Base-game lock facts. Every GUID here is a base-game asset in one of the
-- four base region menus whose own Locked/DefaultLockedState is 0 (or is
-- inherited as 0), which no base-game trigger unlocks and which names no
-- DLCDependency (a DLC item must never be forced open): it is open from the
-- first minute of a game. Never add a mod GUID: mod items come from the scan,
-- and what they read before SBR hid them is in the ledger.
local VANILLA_DEFAULT_UNLOCKED = {
    2438, 2457, 5466, 7182, 7281, 7291, 7425, 7431, 112790, 112791, 112792, 114553,
    114554, 114555, 116342, 116343, 116344, 116345, 117897, 119011, 119012, 119014, 119015, 119024,
    131777, 131778, 132779, 133887, 133888, 133889, 134879, 134880, 249950, 269083, 269084, 269085,
    269086, 269549, 500092, 500094, 500111, 500116, 500137, 500138, 500149, 500150, 500447, 500943,
    500945, 500949, 500950, 500952, 500953, 500954, 501007, 501008, 502107, 601460, 601461, 601462,
    601463, 25000189, 25000190, 25000191, 25000192, 25000193, 25000194
}

local VANILLA_SENTINEL_CANDIDATES = {
    454, 538, 635, 636, 648, 692, 906, 907, 908, 915, 916, 924,
    934, 935, 936, 937, 962, 963, 964, 966, 967, 1351, 1361, 1418,
    2274, 2276, 2438, 2457, 3356, 3357, 3358, 3360, 3361, 3362, 3363, 3368,
    3661, 3741, 3761, 4258, 4513, 5465, 5466, 5806, 5808, 5811, 5813, 5823,
    5939, 5940, 6117, 6264, 6610, 6623, 7085, 7178, 7179, 7180, 7181, 7182,
    7281, 7291, 7300, 7301, 7303, 7425, 7431, 7879, 7880, 7895, 7919, 9259,
    9261, 9262, 9263, 9264, 9265, 9266, 9267, 9268, 9270, 9271, 9273, 9274,
    9275, 9308, 9334, 10108, 13914, 13915, 13916, 13917, 13919, 13920, 13928, 13930,
    13934, 13935, 13940, 13942, 13943, 13944, 13948, 13957, 13976, 13979, 13990, 13996,
    14175, 14176, 14179, 14202, 14203, 14204, 14205, 14206, 14207, 14208, 14209, 14210,
    14211, 14212, 14213, 14214, 14215, 14216, 14217, 14218, 14219, 14220, 14221, 14222,
    14223, 14224, 14225, 14226, 14235, 14236, 14248, 14268, 14299, 14378, 14405, 14413,
    14415, 14418, 14419, 14445, 14446, 14448, 14452, 14478, 14490, 14525, 14586, 14771,
    14772, 14773, 14774, 14775, 14776, 14777, 14778, 14788, 14789, 14790, 14791, 16233,
    16602, 16603, 16604, 16605, 24589, 24768, 24770, 24775, 24794, 24800, 24805, 25080,
    25089, 25134, 25135, 25224, 25871, 25888, 25895, 25896, 25898, 25899, 25902, 25903,
    25904, 25905, 25907, 25908, 25909, 25910, 30710, 80001, 80002, 80003, 80004, 80005,
    80006, 80007, 80008, 80009, 80010, 80011, 80012, 80013, 80014, 80015, 80017, 80045,
    80046, 80047, 80048, 100429, 100654, 100780, 101257, 101258, 101259, 101262, 101270, 101277,
    101278, 101309, 101323, 101339, 101344, 101497, 101498, 101510, 101513, 101516, 101563, 101570,
    101573, 101642, 102088, 102093, 102098, 102099, 102104, 102105, 102106, 102107, 102108, 102109,
    102229, 102462, 102481, 102482, 102483, 102892, 103112, 103119, 112656, 112666, 112674, 112690,
    112709, 112710, 112711, 112712, 112713, 112714, 112790, 112791, 112792, 112856, 114440, 114553,
    114554, 114555, 114556, 114563, 114565, 114566, 114568, 114570, 114619, 114776, 114777, 116342,
    116343, 116344, 116345, 117075, 117077, 117268, 117514, 117515, 117516, 117527, 117547, 117556,
    117559, 117713, 117714, 117729, 117782, 117860, 117861, 117863, 117864, 117870, 117871, 117897,
    118239, 118241, 118726, 118729, 118737, 118738, 118739, 119011, 119012, 119014, 119015, 119024,
    119030, 119031, 119034, 119035, 122967, 124740, 124741, 124742, 130703, 130708, 130709, 130715,
    130716, 130717, 130718, 130719, 130720, 130721, 130722, 130723, 130724, 130725, 130726, 130727,
    131423, 131777, 131778, 132779, 133003, 133004, 133026, 133027, 133030, 133031, 133496, 133886,
    133887, 133888, 133889, 134614, 134629, 134723, 134724, 134736, 134764, 134879, 134880, 135085,
    135088, 135099, 135100, 137563, 137564, 137596, 137597, 137598, 137599, 137600, 137601, 137602,
    137603, 137604, 137605, 137606, 137775, 137776, 249950, 269083, 269084, 269085, 269086, 269296,
    269298, 269303, 269549, 269756, 269835, 500002, 500003, 500004, 500005, 500006, 500008, 500009,
    500010, 500012, 500014, 500015, 500016, 500017, 500018, 500019, 500020, 500021, 500022, 500023,
    500024, 500029, 500091, 500092, 500094, 500111, 500116, 500137, 500138, 500145, 500149, 500150,
    500434, 500447, 500505, 500506, 500901, 500902, 500904, 500905, 500906, 500907, 500908, 500909,
    500910, 500911, 500912, 500913, 500914, 500916, 500943, 500945, 500949, 500950, 500952, 500953,
    500954, 501007, 501008, 501254, 501429, 501637, 502107, 601443, 601460, 601461, 601462, 601463,
    1010136, 1010263, 1010265, 1010267, 1010278, 1010284, 1010311, 1010333, 1010358, 1010359, 1010360, 1010361,
    1010362, 1010364, 1010365, 1010371, 1010372, 1010519, 1010520, 1010521, 1010558, 1010560, 1010567, 25000189,
    25000190, 25000191, 25000192, 25000193, 25000194, 25000220, 25000244
}


local function sentinel_unlocked(session)
    -- True when any default-unlocked sentinel of this Enclave still reads
    -- unlocked: that Enclave's hide set has not been applied in this entry
    -- yet, so capture is safe. Known Enclaves test only their own list.
    -- When no Enclave is known (no record/token), nothing is guessed: fall
    -- back to the old global verdict, true if any listed Enclave has an
    -- unlocked sentinel.
    local rt = _G.SBR_RT
    local n = session and tonumber(session) or nil
    local sentinels = rt and rt.sentinels(n) or nil
    if not sentinels then return false end
    if n then
        for i = 1, #sentinels do
            local ok, v = pcall(function() return ts.Unlock.GetIsUnlocked(sentinels[i]) end)
            if ok and (v == true or v == 1) then return true end
        end
        return false
    end
    for _, slist in pairs(sentinels) do
        for i = 1, #slist do
            local ok, v = pcall(function() return ts.Unlock.GetIsUnlocked(slist[i]) end)
            if ok and (v == true or v == 1) then return true end
        end
    end
    return false
end

-- Heartbeat restore tables are assigned after the log block.

-- The restore's never-unlock set, mirrored here so a capture never records
-- an item the restore must keep locked for the player.
local NEVER_UNLOCK_APPLY = {
    2100118243, 2100118246
}

-- Earned-inside guard table for the re-hide pass (runs before this
-- script's body): defined here from the same emitted list.
local NEVER_UNLOCK_LOOKUP = {}
for i = 1, #NEVER_UNLOCK_APPLY do NEVER_UNLOCK_LOOKUP[NEVER_UNLOCK_APPLY[i]] = true end
-- CONTENT_ITEMS_APPLY and CONTENT_LOOKUP come from the runtime Enclave tables.
local ALWAYS_LOOKUP = {}
for i = 1, #ALWAYS_UNLOCKED do ALWAYS_LOOKUP[ALWAYS_UNLOCKED[i]] = true end
-- CONTENT_OWNERS comes from the runtime Enclave tables.

-- Pulse file: the wall-clock time of the last sbr execution. A gap
-- larger than PULSE_GAP means the previous run belonged to a different game
-- process, so a marker left behind by quitting while in-session must not
-- suppress the first entry after a restart or a direct save load. A load or a
-- new-save creation cannot finish inside 5 s, so 5 s distinguishes them from
-- the 2 s re-fire of one session; the trade-off is one idempotent re-apply
-- and one log line after any pause longer than 5 s. Path is resolved after
-- the log block below (write_path lives in the helpers spliced there).
-- The pulse file also carries the trip counter (req 8): "now|trip".
-- Restore (a separate chunk) reads it back, so trip=<n> agrees on
-- the entry and departure lines of the same trip and increments
-- per entry, per save, surviving chunk reloads within a process.
local PULSE_GAP = 5

-- ===========================================================================
-- SBR-30 unlock ledger helpers (hand-written template, emitted into sbr.lua).
-- One ledger per player per save: participant + save ID (the 16 save-ID
-- flags 2001229975-2001229990, check flag 2001229991), flat in logs/:
--   logs/SBR_state_ledger_<participant>_<token>.txt
-- Header:  v1|participant|time|count|tries|token
-- Body:    <guid>|<owner>|<taken>|<state>   (state t=taken, p=pending return)
-- Checksum: sum=<hash> over the body (same style as the retired snapshot).
-- Owner is "host" or the Enclave session GUID whose CONTENT_ITEMS hold the
-- GUID. The global keep list and the never_unlock AI chains never enter it.
-- HARD RULE (brief 2026-12-14T234500): the run-once marker latch depends ONLY on the unlock and relock API results (the core failures in `fails`).
-- Ledger, archive, index, cursor, tries, log-rotation, marker-file and
-- fingerprint failures are HOUSEKEEPING: logged as note= via note_probe,
-- NEVER as fail=, and they can never hold the marker back.
local fails = {}
local notes = {}

local function note_fail(guid, err)
    fails[#fails + 1] = { guid, err }
end

local function note_probe(guid, err)
    notes[#notes + 1] = { guid, err }
end

-- Portable replace rename (Windows os.rename refuses to overwrite an
-- existing target): try rename; if it fails and the target exists, remove
-- the target and rename again. One local owns every atomic rename.
local function portable_replace(src, dst)
    local r = os.rename(src, dst)
    if r then return true end
    local exists = false
    pcall(function()
        local f = io.open(dst, "r")
        if f then exists = true pcall(function() f:close() end) end
    end)
    if exists then
        local rok = os.remove(dst)
        if rok then
            local r2 = os.rename(src, dst)
            if r2 then return true end
        end
    end
    return false
end

-- Read-before-write unlock: never SetUnlockNet an item that already reads
-- unlocked (that fires duplicate notifications and lag). The dead-GUID
-- case is a note=, never a fail=; it returns (true, "dead") so callers can
-- drop it from the record without blocking the marker.
local function unlock_if_locked(g)
    local ok, v = pcall(function() return ts.Unlock.GetIsUnlocked(g) end)
    if ok and (v == true or v == 1) then return true end
    if not ok then
        note_probe(g, "dead_guid:" .. tostring(v))
        return true, "dead"
    end
    local wok, werr = pcall(ts.Unlock.SetUnlockNet, g)
    if wok then return true end
    note_probe(g, "dead_guid:" .. tostring(werr))
    return true, "dead"
end

-- Participant identity: the game company this client belongs to.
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

-- Log-folder resolution: the game's existing logs/ folder first, then
-- Documents/Anno 1800/logs from USERPROFILE/HOME (all pcall'd). Both
-- failing latches no_write for the process.
local LOG_STATE = { dir = "logs", alt = nil, no_write = false }
do
    local function try_dir(dir)
        local ok, f = pcall(function() return io.open(dir .. "/SBR_probe.tmp", "a") end)
        if ok and f then
            pcall(function() f:close() end)
            pcall(function() os.remove(dir .. "/SBR_probe.tmp") end)
            return true
        end
        return false
    end
    local home = nil
    local okh, hv = pcall(function() return os.getenv("USERPROFILE") end)
    if okh and type(hv) == "string" and hv ~= "" then home = hv end
    if not home then
        local okh2, hv2 = pcall(function() return os.getenv("HOME") end)
        if okh2 and type(hv2) == "string" and hv2 ~= "" then home = hv2 end
    end
    local alt_root = nil
    if home then alt_root = home .. "/Documents/Anno 1800/logs" end
    if try_dir("logs") then
        LOG_STATE.dir = "logs"
        LOG_STATE.alt = alt_root
    elseif alt_root and try_dir(alt_root) then
        LOG_STATE.dir = alt_root
        LOG_STATE.alt = "logs"
    else
        LOG_STATE.no_write = true
        LOG_STATE.alt = alt_root
    end
    LOG_STATE.sbr_dir = LOG_STATE.dir
    LOG_STATE.state_dir = LOG_STATE.dir
    LOG_STATE.debug_flag = LOG_STATE.dir .. "/SBR_debug.on"
end

LOG_STATE.rhash = "88fdb22c"
LOG_STATE.state_path = function(what)
    return LOG_STATE.dir .. "/SBR_state_" .. tostring(what) .. "_"
        .. participant_key() .. "_" .. LOG_STATE.rhash .. ".txt"
end

local function alt_path(path)
    if type(path) ~= "string" then return nil end
    if LOG_STATE.alt and path:sub(1, 5) == "logs/" then
        return LOG_STATE.alt .. path:sub(5)
    end
    if LOG_STATE.dir ~= "logs"
            and path:sub(1, #LOG_STATE.dir + 1) == LOG_STATE.dir .. "/" then
        return "logs" .. path:sub(#LOG_STATE.dir + 1)
    end
    return nil
end

local function write_path(path)
    if LOG_STATE.dir ~= "logs" and type(path) == "string"
            and path:sub(1, 5) == "logs/" then
        return LOG_STATE.dir .. path:sub(5)
    end
    return path
end

local function io_open_any(path, mode)
    local ok, f = pcall(function() return io.open(path, mode or "r") end)
    if ok and f then return f, path end
    local alt = alt_path(path)
    if alt then
        local ok2, f2 = pcall(function() return io.open(alt, mode or "r") end)
        if ok2 and f2 then return f2, alt end
    end
    return nil, path
end

-- Re-assert the always-unlocked set (vanilla roads plus Streets Unified data
-- only). Used by the host heartbeat, by the SessionEnter callback and by the
-- 1 s guard script (sbr_features.lua, trigger 2001229993), because a
-- third-party SessionEnter lock (AncientShores' Session Lock Controller
-- (Old World) 2001200902 locks Paved Street 1010035) can land after SBR's
-- own event pass.
LOG_STATE.unlock_always = function()
    if not (ts and ts.Unlock) then return end
    for i = 1, #ALWAYS_UNLOCKED do
        unlock_if_locked(ALWAYS_UNLOCKED[i])
    end
end

-- BEGIN SBR_RUNTIME_LOCK_SET
-- Runtime scan result. Scan3 computes the per-region and per-session sets on
-- first entry and caches them in LOG_STATE.dir (SBR_scan3_cache.txt). Nothing
-- scanned from mods is built into this file: until scan3 has finished these
-- accessors return nil and the apply/restore pass locks nothing.
local function sbr_runtime_build(rt)
    if not rt then return nil end
    local sessions = rt.sessions or {}
    local union = {}
    local items = {}
    for sid, list in pairs(sessions) do
        local n = tonumber(sid)
        if n and rt.sessions[n] == nil then rt.sessions[n] = list end
        for i = 1, #list do union[list[i]] = true end
    end
    for g in pairs(union) do items[#items + 1] = g end
    table.sort(items)
    rt.items = items
    rt.item_lookup = {}
    for i = 1, #items do rt.item_lookup[items[i]] = true end
    rt.default_unlocked_lookup = {}
    if VANILLA_DEFAULT_UNLOCKED then
        for i = 1, #VANILLA_DEFAULT_UNLOCKED do
            local g = VANILLA_DEFAULT_UNLOCKED[i]
            if rt.item_lookup[g] then rt.default_unlocked_lookup[g] = true end
        end
    end
    local encl = rt.enclaves or {}
    rt.enclaves = encl
    encl.content_items = encl.content_items or {}
    if not encl.content_lookup then
        encl.content_lookup = {}
        for i = 1, #encl.content_items do encl.content_lookup[encl.content_items[i]] = true end
    end
    local content_lookup = encl.content_lookup
    rt.sentinels = {}
    local sent = {}
    if VANILLA_SENTINEL_CANDIDATES then
        for i = 1, #VANILLA_SENTINEL_CANDIDATES do
            sent[VANILLA_SENTINEL_CANDIDATES[i]] = true
        end
    end
    for sid, list in pairs(sessions) do
        local n = tonumber(sid)
        if n then
            local sl = {}
            for i = 1, #list do
                local g = list[i]
                if sent[g]
                        and not (NEVER_UNLOCK_LOOKUP and NEVER_UNLOCK_LOOKUP[g])
                        and not content_lookup[g] then
                    sl[#sl + 1] = g
                    if #sl >= 12 then break end
                end
            end
            rt.sentinels[n] = sl
        end
    end
    rt.built = true
    rt.ready = true
    return rt
end

local function sbr_runtime_get()
    local rt = _G.SBR_RUNTIME_SCAN
    if rt and rt.ready then
        if next(rt.sessions or {}) == nil then return nil end
        if rt.built then return rt end
        return sbr_runtime_build(rt)
    end
    local token = _G.SBR_SCAN3_TOKEN
    if not token then return nil end
    local dir = (LOG_STATE and LOG_STATE.dir) or os.getenv("SBR_SCAN3_OUT_DIR") or "logs"
    local okf, f = pcall(function() return io.open(dir .. "/SBR_scan3_cache.txt", "r") end)
    if not (okf and f) then return nil end
    local ok, data = pcall(function() return f:read("*a") end)
    pcall(function() f:close() end)
    if not (ok and type(data) == "string") then return nil end
    local first = data:match("^([^\n]*)")
    if first ~= "# token " .. token then return nil end
    local loaded = { sessions = {}, enclaves = {
        progression = {}, thresholds = {}, forced = {}, always = {},
        tier_goods = {}, content = {}, content_items = {}, content_owners = {},
        network = {},
    } }
    local enc = loaded.enclaves
    for line in data:gmatch("[^\n]+") do
        local sid_text, body = line:match("^HIDE (%d+)%s*(.*)$")
        if sid_text then
            local n = tonumber(sid_text)
            local list = {}
            for g in body:gmatch("%d+") do list[#list + 1] = tonumber(g) end
            loaded.sessions[n] = list
        else
            local tag, sid2, rest = line:match("^ENC_([A-Z]+) (%d+)%s*(.*)$")
            if tag == "PROG" or tag == "FORCED" or tag == "ALWAYS"
                    or tag == "TIER" or tag == "CONTENT" then
                local n = tonumber(sid2)
                local list = {}
                for g in rest:gmatch("%d+") do list[#list + 1] = tonumber(g) end
                local key = ({ PROG = "progression", FORCED = "forced",
                    ALWAYS = "always", TIER = "tier_goods", CONTENT = "content" })[tag]
                enc[key][n] = list
            elseif tag == "THRESH" then
                local n = tonumber(sid2)
                local rows = {}
                for item, level, count in rest:gmatch("(%d+):(%d+):(%d+)") do
                    rows[#rows + 1] = { item = tonumber(item), level = tonumber(level),
                        count = tonumber(count) }
                end
                enc.thresholds[n] = rows
            elseif tag == "NET" then
                local rows = {}
                for item, level, count in rest:gmatch("(%d+):(%d+):(%-?%d+)") do
                    rows[#rows + 1] = { item = tonumber(item), level = tonumber(level),
                        count = tonumber(count) }
                end
                enc.network[tonumber(sid2)] = rows
            elseif tag == "OWN" then
                local g = sid2
                local sid3 = rest:match("(%d+)")
                if g and sid3 then enc.content_owners[tonumber(g)] = tonumber(sid3) end
            elseif line:match("^ENC_ITEMS") then
                local gbody = line:match("^ENC_ITEMS%s*(.*)$") or ""
                for g in gbody:gmatch("%d+") do
                    enc.content_items[#enc.content_items + 1] = tonumber(g)
                end
            end
        end
    end
    if next(loaded.sessions) == nil then return nil end
    sbr_runtime_build(loaded)
    _G.SBR_RUNTIME_SCAN = loaded
    return loaded
end

_G.SBR_RT = {
    get = sbr_runtime_get,
    hide = function(sid)
        local rt = sbr_runtime_get()
        local n = tonumber(sid)
        if not (rt and n) then return nil end
        return rt.sessions[n]
    end,
    items = function()
        local rt = sbr_runtime_get()
        return rt and rt.items or nil
    end,
    is_session = function(sid)
        return _G.SBR_RT.hide(sid) ~= nil
    end,
    sentinels = function(sid)
        local rt = sbr_runtime_get()
        local n = tonumber(sid)
        if not (rt and rt.sentinels) then return nil end
        if n then return rt.sentinels[n] end
        return rt.sentinels
    end,
    default_unlocked = function()
        local rt = sbr_runtime_get()
        return rt and rt.default_unlocked_lookup or nil
    end,
}
-- END SBR_RUNTIME_LOCK_SET

local function sbr_enclaves_now()
    local rt = _G.SBR_RT and _G.SBR_RT.get and _G.SBR_RT.get()
    return (rt and rt.enclaves) or {}
end

local function io_read_head(path)
    local f = io_open_any(path, "r")
    if not f then return nil end
    local ok, head = pcall(function() return f:read("*l") end)
    pcall(function() f:close() end)
    if ok and type(head) == "string" then return head end
    return nil
end

local function marker_exists(path)
    local f = io_open_any(path, "r")
    if f then
        pcall(function() f:close() end)
        return true
    end
    return false
end

local function ledger_hash(text)
    local h = 2166136261
    for i = 1, #text do
        h = (h ~ text:byte(i)) * 16777619 % 4294967296
    end
    return string.format("%08x", h)
end

local function ledger_seed_part()
    local ok, v = pcall(function() return ts.GameSetup.GetRandomSeed() end)
    if ok and v ~= nil then return tostring(v) end
    return "na"
end

local function ledger_company_part()
    local ok, v = pcall(function() return ts.GameSetup.GetCompanyName() end)
    if ok and v ~= nil and tostring(v) ~= "" then return tostring(v) end
    return "na"
end

-- Per-save ID flags (Part A): 16 invisible FeatureUnlock assets in SBR's
-- reserved band, one bit each, stored in the save's own unlock state.
-- They are in NO hide set, NEVER_UNLOCK, CONTENT_ITEMS or ALWAYS set.
local SAVEID_FLAGS = { 2001229975, 2001229976, 2001229977, 2001229978, 2001229979, 2001229980, 2001229981, 2001229982, 2001229983, 2001229984, 2001229985, 2001229986, 2001229987, 2001229988, 2001229989, 2001229990 }
local saveid_memory = nil
local saveid_verified = nil
local SAVEID_CHECK = 2001229991

local function saveid_read()
    local value = 0
    local complete = true
    for i = 1, #SAVEID_FLAGS do
        local ok, v = pcall(function() return ts.Unlock.GetIsUnlocked(SAVEID_FLAGS[i]) end)
        if not ok then complete = false
        elseif v == true or v == 1 then value = value + (1 << (i - 1)) end
    end
    local cok, cv = pcall(function() return ts.Unlock.GetIsUnlocked(SAVEID_CHECK) end)
    local confirmed = cok and (cv == true or cv == 1)
    return value, complete, confirmed
end

local function saveid_ensure()
    local read_back, complete, confirmed = saveid_read()
    if read_back ~= 0 and confirmed then
        saveid_memory = read_back
        saveid_verified = complete and 1 or 0
        return read_back
    end
    if saveid_memory then
        local again, complete2, confirmed2 = saveid_read()
        saveid_verified = (again == saveid_memory and complete2 and confirmed2) and 1 or 0
        return saveid_memory
    end
    if read_back ~= 0 and not confirmed then
        note_probe("saveid", "half_written_unconfirmed")
        return nil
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
    do
        local ok, err = pcall(ts.Unlock.SetUnlockNet, SAVEID_CHECK)
        if not ok then note_fail(SAVEID_CHECK, "saveid_check_write:" .. tostring(err)) end
    end
    return drawn
end

local function saveid_hex()
    local v = saveid_memory or 0
    return string.format("%04x", v)
end

-- Token inputs logged short on capture and lookup so a mismatch answers
-- itself from the log. Never the raw values.
do
    LOG_STATE.token_note = function(where)
        local seed = ledger_seed_part()
        local company = ledger_company_part()
        if seed == "na" then note_probe("ledger", "fingerprint_seed:unavailable") end
        if company == "na" then note_probe("ledger", "fingerprint_company:unavailable") end
        note_probe("ledger", "token_inputs:"
            .. tostring(where)
            .. " seed=" .. ledger_hash(seed):sub(1, 8)
            .. " company=" .. ledger_hash(company):sub(1, 8))
    end
end

-- Ledger key: participant | save ID ONLY (never seed or company; both are
-- process-dependent and proved unstable across a cold restart). saveid_ensure
-- runs here before the key is computed, so every mode (normal, creative and
-- unknown) mints or reads this save's ID before any ledger use; two saves
-- never share a key.
LOG_STATE.ledger_token = function()
    if LOG_STATE.ledger_token_cached then return LOG_STATE.ledger_token_cached end
    local id = saveid_memory
    if id == nil then
        id = saveid_ensure()
    end
    local idpart = id and string.format("%04x", id) or "none"
    local token = ledger_hash(participant_key() .. "|" .. idpart)
    LOG_STATE.ledger_token_cached = token
    return token
end

LOG_STATE.ledger_now = function()
    local ok, t = pcall(function() return os.time() end)
    if ok and type(t) == "number" then return t end
    return 0
end

LOG_STATE.ledger_path = function(token)
    return LOG_STATE.dir .. "/SBR_state_ledger_" .. participant_key()
        .. "_" .. tostring(token) .. ".txt"
end

-- Owner of a GUID SBR is about to lock: the Enclave whose CONTENT_ITEMS
-- hold it, otherwise "host". Emitted from the same fragments that build
-- the hide sets (CONTENT_OWNERS). Never hand-picked.
LOG_STATE.ledger_owner_of = function(g)
    local owners = sbr_enclaves_now().content_owners or {}
    local o = owners[g]
    if o then return tostring(o) end
    return "host"
end

LOG_STATE.ledger_remove = function(path)
    if LOG_STATE.no_write then return end
    if not marker_exists(path) then return end
    local ok, err = pcall(function()
        local rok, rerr = os.remove(write_path(path))
        if not rok then error(tostring(rerr or "remove failed")) end
    end)
    if ok then return end
    note_probe(path, "ledger_remove:" .. tostring(err))
    pcall(function()
        local out = io.open(write_path(path), "w")
        if out then out:write("v0|invalidated|0\n") out:close() end
    end)
end

LOG_STATE.ledger_archive_garbage = function(path)
    pcall(function()
        local stale = path:gsub("%.txt$", ".stale.txt")
        if stale == path then return end
        pcall(function() os.remove(stale) end)
        if not portable_replace(path, stale) then
            local out = io.open(write_path(path), "w")
            if out then out:write("v0|invalidated|0\n") out:close() end
        end
    end)
end

-- Read this save's ledger. Returns (ledger, path) where ledger is
-- { file, at, tries, entries = { {guid,owner,at,state}, ... } } or nil when
-- no usable ledger exists. A corrupt file is archived (.stale.txt) and
-- logged note=ledger_corrupt; a token mismatch is never adopted.
LOG_STATE.ledger_read = function(token)
    local path = LOG_STATE.ledger_path(token)
    if not marker_exists(path) then
        LOG_STATE.ledger_lines = 0
        return nil, path
    end
    local f, actual = io_open_any(path, "r")
    if not f then LOG_STATE.ledger_lines = 0 return nil, path end
    path = actual
    local rok, data = pcall(function() return f:read("*a") end)
    pcall(function() f:close() end)
    if not (rok and type(data) == "string") then return nil, path end
    local lines = {}
    for line in data:gmatch("[^\r\n]+") do lines[#lines + 1] = line end
    local head = lines[1] or ""
    local part, at, count, tries, tok = head:match(
        "^v1|([^|]*)|(%-?%d+)|(%-?%d+)|(%-?%d+)|([^|]*)$")
    if not part then
        note_probe(path, "ledger_corrupt:header")
        LOG_STATE.ledger_archive_garbage(path)
        LOG_STATE.ledger_lines = 0
        return nil, path
    end
    if part ~= participant_key() then
        note_probe(path, "ledger_corrupt:participant")
        LOG_STATE.ledger_archive_garbage(path)
        LOG_STATE.ledger_lines = 0
        return nil, path
    end
    if tostring(tok) ~= tostring(token) then
        note_probe(path, "ledger_rejected:token_mismatch file=" .. tostring(tok)
            .. " now=" .. tostring(token))
        LOG_STATE.ledger_lines = 0
        return nil, path
    end
    local entries = {}
    local corrupt = nil
    local sumline = data:match("\nsum=([0-9a-f]+)%s*$")
    for i = 2, #lines do
        local line = lines[i]
        if not line:find("^sum=", 1, false) then
            local g, owner, taken, state = line:match(
                "^(%d+)|([^|]+)|(%-?%d+)|([tp])$")
            if not g then
                corrupt = corrupt or ("body:" .. tostring(i))
            else
                entries[#entries + 1] = {
                    guid = tonumber(g), owner = owner,
                    at = tonumber(taken) or 0, state = state,
                }
            end
        end
    end
    local declared = tonumber(count)
    if declared and #entries ~= declared then
        corrupt = corrupt or ("count:" .. tostring(declared) .. "~" .. tostring(#entries))
    end
    if sumline then
        local body = data:match("^(.*)\nsum=[0-9a-f]+%s*$")
        if body and ledger_hash(body .. "\n") ~= sumline then
            corrupt = corrupt or "checksum"
        end
    end
    if corrupt then
        note_probe(path, "ledger_corrupt:" .. corrupt)
        LOG_STATE.ledger_archive_garbage(path)
        LOG_STATE.ledger_lines = 0
        return nil, path
    end
    LOG_STATE.ledger_lines = #entries
    return { file = path, at = tonumber(at) or 0, tries = tonumber(tries) or 0,
        entries = entries }, path
end

-- Atomic ledger write (temp + portable replace; Windows-safe). An empty
-- entry list removes the file (nothing left to remember). Returns
-- (true) or (false, err); failures are housekeeping note= only.
LOG_STATE.ledger_write = function(token, entries, tries)
    local path = LOG_STATE.ledger_path(token)
    if #entries == 0 then
        LOG_STATE.ledger_remove(path)
        LOG_STATE.ledger_lines = 0
        return true
    end
    if LOG_STATE.no_write then
        LOG_STATE.ledger_lines = #entries
        return false, "no_write_latched"
    end
    local now = LOG_STATE.ledger_now()
    local lines = {
        "v1|" .. participant_key() .. "|" .. tostring(now) .. "|"
            .. tostring(#entries) .. "|" .. tostring(tries or 0) .. "|"
            .. tostring(token),
    }
    for i = 1, #entries do
        local e = entries[i]
        lines[#lines + 1] = tostring(e.guid) .. "|" .. tostring(e.owner)
            .. "|" .. tostring(e.at or 0) .. "|" .. tostring(e.state or "t")
    end
    local body = table.concat(lines, "\n") .. "\n"
    local full = body .. "sum=" .. ledger_hash(body) .. "\n"
    path = write_path(path)
    local tmp = path .. ".tmp"
    local ok, err = pcall(function()
        local out = io.open(tmp, "w")
        if not out then error("cannot open temp for write") end
        out:write(full)
        out:close()
        if portable_replace(tmp, path) then return end
        local direct = io.open(path, "w")
        if not direct then error("cannot open path for write") end
        direct:write(full)
        direct:close()
        pcall(function() os.remove(tmp) end)
    end)
    if not ok then
        pcall(function() os.remove(tmp) end)
        return false, err
    end
    LOG_STATE.ledger_lines = #entries
    return true
end

LOG_STATE.ledger_stats = { taken = 0, returned = 0 }

-- ---------------------------------------------------------------------------
-- Runtime log and file helpers (flat final public layout, Aveline 2026-12-16).
--   logs/SBR.log            main log: append-only, no cap, no rotation, never
--                           read during play; one header per game launch and
--                           one line per event.
--   logs/SBR_debug.log      opt-in debug output (old watch and probe data):
--                           off by default, switched on by logs/SBR_debug.on,
--                           capped at 512 KB with one rotation to
--                           SBR_debug.prev.log; when off no debug reads/writes.
--   logs/SBR_state_<what>_<participant>_<hash>.txt  machine state, flat.
--   logs/SBR_old_<old name>  old lowercase logs/sbr* files renamed once.
-- Every new file name starts uppercase SBR; no folder creation is required
-- (Anno Lua has no mkdir). Every file call runs inside pcall(function() ... end)
-- so a missing io or os table cannot break the gate.
--
-- Restore markers are stamped "v2|<signature>|<os.time>". A marker only counts
-- when the signature (script ident + item count) matches and it is younger
-- than MARKER_AGE seconds. Empty, garbled, foreign and stale markers are
-- treated as absent, so a marker that survives a failed removal expires
-- instead of latching a restore off forever.
-- ---------------------------------------------------------------------------
local IDENT = "sbr"
local LOGFILE = LOG_STATE.dir .. "/SBR.log"
local DEBUGLOG = LOG_STATE.dir .. "/SBR_debug.log"
local DEBUGBACKUP = LOG_STATE.dir .. "/SBR_debug.prev.log"
local LOGCURSOR = LOG_STATE.state_path("cursor")
local DEBUGLIMIT = 524288
local LOGWINDOW = 60
local MARKER_AGE = 21600
local NAMED_SESSIONS = { 180023, 180025, 112132, 180045, 110934 }
local KNOWN_SESSIONS = {
    [110934] = "Cape Trelawney",
    [112132] = "Enbesa",
    [180023] = "Old World",
    [180025] = "New World",
    [180039] = "World map",
    [180045] = "Arctic",
    [2121100] = "Kingsgrove",
    [133700000] = "Horai",
    [1404000000] = "Orient",
    [1405000000] = "Manuhiva",
    [1999003005] = "Mayabeque",
    [2030000000] = "Beaufort Bay",
}

-- Startup line identity. BUILD is the version in modinfo.json: change both
-- together. REGISTRY_HASH is a fixed part of the state file names.
local BUILD = "1.0.2"
local REGISTRY_HASH = "88fdb22c"

-- fails/note_fail and marker_exists moved up into the shared Lua helpers
-- (before LOG_LUA). Do not redeclare them here.

-- Local clock time (the player's timezone, matching the game's own log file
-- and the file mtimes). Lines written before 2026-12-20 23:35 were UTC via
-- os.date("!..."), 5 h 30 min behind local time.
local function log_stamp()
    local ok, s = pcall(function() return os.date("%Y-%m-%d %H:%M:%S") end)
    if ok and type(s) == "string" and s ~= "" then return s end
    return "0000-00-00 00:00:00"
end

local function log_now()
    local ok, t = pcall(function() return os.time() end)
    if ok and type(t) == "number" then return t end
    return nil
end

local function debug_enabled()
    -- Debug is opt-in: logs/SBR_debug.on. The flag is checked once per game
    -- process and cached in _G, so debug-off costs one flag probe per launch
    -- and zero debug-log reads/writes per pass.
    if _G.__sbr_debug_enabled ~= nil then return _G.__sbr_debug_enabled end
    local on = false
    local okp, f = pcall(function() return io.open(LOG_STATE.debug_flag, "r") end)
    if okp and f then
        on = true
        pcall(function() f:close() end)
    end
    _G.__sbr_debug_enabled = on
    return on
end

-- Append one line to the main log. Append mode only: no code path ever opens
-- SBR.log for reading (pinned by test_sbr_log_is_never_read).
LOG_STATE.log_write = function(line)
    if LOG_STATE.no_write then return false end
    local wrote = false
    pcall(function()
        local f = io.open(LOGFILE, "a")
        if f then
            f:write(line .. "\n")
            f:close()
            wrote = true
        end
    end)
    return wrote
end

-- SBR-37: one scan_wait line per wait (scan missing until ready), never one
-- per timer tick. The flag lives in _G so chunk re-runs share it.
LOG_STATE.scan_wait_log = function(where)
    if _G.SBR_SCAN_WAIT_LOGGED then return end
    _G.SBR_SCAN_WAIT_LOGGED = true
    LOG_STATE.log_write(log_stamp() .. " | " .. IDENT
        .. " | scan_wait | where=" .. tostring(where))
end
LOG_STATE.scan_wait_clear = function()
    _G.SBR_SCAN_WAIT_LOGGED = nil
end

-- Append one block to the opt-in debug log. Off = no reads beyond the cached
-- flag check above and zero writes. Size is tracked in memory per process
-- (_G.__sbr_debug_size); the file is rotated once to SBR_debug.prev.log when
-- the next block would pass 512 KB.
LOG_STATE.debug_write = function(text)
    if not debug_enabled() then return end
    if LOG_STATE.no_write then return end
    if type(text) ~= "string" or text == "" then return end
    if type(_G.__sbr_debug_size) ~= "number" then
        local size = 0
        local f = io.open(DEBUGLOG, "r")
        if f then
            local ok, s = pcall(function() return f:seek("end") end)
            if ok and type(s) == "number" then size = s end
            pcall(function() f:close() end)
        end
        _G.__sbr_debug_size = size
    end
    if #text >= DEBUGLIMIT then text = text:sub(1, DEBUGLIMIT - 1) end
    if _G.__sbr_debug_size + #text > DEBUGLIMIT then
        portable_replace(DEBUGLOG, DEBUGBACKUP)
        _G.__sbr_debug_size = 0
    end
    local wrote = false
    pcall(function()
        local out = io.open(DEBUGLOG, "a")
        if out then
            out:write(text)
            out:close()
            wrote = true
        end
    end)
    if wrote then _G.__sbr_debug_size = _G.__sbr_debug_size + #text end
end

-- ---------------------------------------------------------------- markers --
-- marker_exists moved up into the shared Lua helpers (before LOG_LUA).

-- participant_id/participant_key moved up into the shared Lua helpers
-- (before LOG_LUA).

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
    local f = io_open_any(path, "r")
    if not f then return false end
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
    if LOG_STATE.no_write then return end
    local ok, err = pcall(function()
        local out = io.open(write_path(path), "w")
        if not out then error("cannot open for write") end
        out:write("v2|" .. tostring(sig) .. "|" .. tostring(at) .. "\n")
        out:close()
    end)
    if not ok then note_probe(path, "marker_write:" .. tostring(err)) end
end

-- Removing a marker must never latch a restore off. If the file cannot be
-- deleted, overwrite it with an invalid stamp so the next restore still runs.
-- A failed write here is logged and the age limit bounds the damage.
local function marker_remove(path)
    if LOG_STATE.no_write then return end
    if not marker_exists(path) then return end
    local ok, err = pcall(function()
        local rok, rerr = os.remove(write_path(path))
        if not rok then error(tostring(rerr or "remove failed")) end
    end)
    if ok then return end
    note_probe(path, "marker_remove:" .. tostring(err))
    marker_write(path, "invalidated", 0)
end

-- -------------------------------------------------------------------- log --
-- Cursor: one "epoch|ident|session|branch|marker|failed=N" line per distinct
-- key, so two modules alternating every 2 s do not overwrite each other's
-- dedup state. It is rewritten through a temp file and renamed into place, so
-- an interrupted write cannot truncate the history.
local function log_state_read(key)
    local f = io_open_any(LOGCURSOR, "r")
    if not f then return nil end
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
    if LOG_STATE.no_write then return end
    pcall(function()
        local kept = {}
        local f = io_open_any(LOGCURSOR, "r")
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
            if not portable_replace(tmp, LOGCURSOR) then
                -- Last resort: write the cursor directly (housekeeping).
                local direct = io.open(LOGCURSOR, "w")
                if direct then
                    direct:write(table.concat(kept, "\n") .. "\n")
                    direct:close()
                end
                pcall(function() os.remove(tmp) end)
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

-- Display label for a session GUID. An Enclave's name comes from its own
-- Enclave file through the scan; KNOWN_SESSIONS names host sessions. This
-- affects LOG TEXT ONLY. It never changes branch, via, marker, item actions,
-- dedupe or rotation, and a GUID not in the table still restores exactly as
-- before and logs as `unregistered`.
local function session_name(num)
    local n = tonumber(num)
    if not n then return tostring(num) end
    local rt = _G.SBR_RUNTIME_SCAN
    local names = rt and rt.enclaves and rt.enclaves.names
    local name = (names and names[n]) or KNOWN_SESSIONS[n]
    if name then return tostring(num) .. "(" .. name .. ")" end
    return tostring(num) .. "(unregistered)"
end

-- Per-save trip counter (brief 2026-12-15T003000 req 8): one count
-- per save, incremented on every Enclave entry in apply and carried
-- into the departure line in restore. Stored in LOG_STATE (no new
-- main-chunk local: sbr.lua is at the 200-local limit).
LOG_STATE.trip = LOG_STATE.trip or 0
-- Entered-token helpers (shared apply+restore; on LOG_STATE so no
-- new main-chunk locals). State file, rewritten never appended:
-- "entered|<enclave>|<trip>" or "v0|cleared|0".
LOG_STATE.entered_path = LOG_STATE.state_path("entered")
LOG_STATE.session_confirm = LOG_STATE.session_confirm or {}
LOG_STATE.token_read = function()
    local f = io_open_any(LOG_STATE.entered_path, "r")
    if not f then return nil end
    local ok, data = pcall(function() return f:read("*a") end)
    pcall(function() f:close() end)
    if not (ok and type(data) == "string") then return nil end
    local sess, trip = data:match("^entered|(%d+)|(%d+)")
    if not sess then return nil end
    return tonumber(sess), tonumber(trip)
end
LOG_STATE.token_write = function(sess)
    if LOG_STATE.no_write then return end
    pcall(function()
        local out = io.open(LOG_STATE.entered_path, "w")
        if out then
            out:write("entered|" .. tostring(sess) .. "|"
                .. tostring(LOG_STATE.trip or 0) .. "\n")
            out:close()
        end
    end)
end
LOG_STATE.token_clear = function()
    LOG_STATE.session_confirm = {}
    if LOG_STATE.no_write then return end
    pcall(function()
        local out = io.open(LOG_STATE.entered_path, "w")
        if out then out:write("v0|cleared|0\n") out:close() end
    end)
end
-- Peer-session probe (log-only): ts.MetaGameManager.
-- GetActiveSessionGUIDOfPeerInt(i) for i=0..3, each pcall'd.
-- Caveat (Serpens synchronization.md): values can be retained for
-- disconnected peers, so this never proves presence on its own.
-- Local peer index is NOT proven (participant id != PeerInt in
-- general), so all four slots are logged; no behaviour reads them.
LOG_STATE.active_peer_tag = function()
    local parts = {}
    for i = 0, 3 do
        local ok, v = pcall(function()
            return ts.MetaGameManager.GetActiveSessionGUIDOfPeerInt(i) end)
        parts[#parts + 1] = i .. ":" .. (ok and tostring(v) or "?")
    end
    return "active_peer=" .. table.concat(parts, ",")
end
-- Native-event probe and event restore path: register
-- OnSessionEnter/Load/Loaded once per process via a global guard;
-- each callback pcall-wrapped and writes one sbr.log line. Nothing
-- escapes (an escaping callback error can crash silently). Inside
-- OnSessionEnter, session.getSessionGUID() is already the entered
-- (destination) session and is trusted as such; GetActiveSessionGUIDOfPeerInt(0)
-- lags one arrival there, so peer0 is logged as prev= and expected lag
-- still acts. A host entered session calls the one shared restore
-- routine (LOG_STATE.restore_body, set by apply/restore on P.restore)
-- with via=event. Non-callback paths keep their strict agreement rule.
-- Never yields, sleeps or loops unboundedly.
-- F3 (audit): the event callback must never reuse state cached by the
-- previous timer chunk. Reset the per-invocation save ID and the fails/notes
-- arrays before every callback-driven entry/restore.
LOG_STATE.reset_event_state = function()
    fails = {}
    notes = {}
    saveid_memory = nil
    saveid_verified = nil
end
LOG_STATE.native_probe = function()
    pcall(function()
        _G.__sbr_native_probe = _G.__sbr_native_probe or {}
        local P = _G.__sbr_native_probe
        if not (event and event.OnSessionEnter and event.OnSessionLoad
                and event.OnSessionLoaded) then return end
        local function list_has(list, fn)
            if type(list) ~= "table" or type(fn) ~= "function" then return false end
            for _, cb in ipairs(list) do if cb == fn then return true end end
            return false
        end
        -- Self-healing registration (residual risk 4): if the engine clears
        -- the event lists on a save load but keeps _G, re-insert our own
        -- callbacks. Never remove another mod's callback; keep one copy.
        if P.registered and P.callbacks and P.callbacks.enter then
            if not list_has(event.OnSessionEnter, P.callbacks.enter) then
                table.insert(event.OnSessionEnter, P.callbacks.enter)
            end
            if not list_has(event.OnSessionLoad, P.callbacks.load) then
                table.insert(event.OnSessionLoad, P.callbacks.load)
            end
            if not list_has(event.OnSessionLoaded, P.callbacks.loaded) then
                table.insert(event.OnSessionLoaded, P.callbacks.loaded)
            end
            return
        end
        local function mk(name)
            return function(a1)
                local ok, err = pcall(function()
                    local payload = "none"
                    if type(a1) == "number" then
                        payload = tostring(a1)
                    elseif type(a1) == "table" then
                        payload = tostring(a1.sessionGUID or "table")
                    end
                    local cur = "?"
                    local _ok, _v = pcall(function()
                        return session.getSessionGUID() end)
                    if _ok and _v ~= nil then cur = tostring(_v) end
                    local peers = LOG_STATE.active_peer_tag()
                    local peer = peers:match("^active_peer=0:([^,]*)") or "?"
                    local line = log_stamp() .. " | " .. IDENT
                        .. " | branch=native_probe"
                        .. " | event=" .. name
                        .. " | payload=" .. payload
                        .. " | session=" .. cur
                        .. " | prev=" .. tostring(peer)
                        .. " | " .. peers
                        .. " | trip=" .. tostring(LOG_STATE.trip or 0)
                    if name == "OnSessionEnter" then
                        -- Decision comparison (log-only): what the
                        -- restore/apply decision WOULD do from inside
                        -- the callback, with the session read there.
                        local dec = "none"
                        local _n = tonumber(cur)
                        if _n then
                            local _scan_ready = _G.SBR_RT and _G.SBR_RT.get
                                and _G.SBR_RT.get()
                            if not _scan_ready then dec = "defer"
                            elseif _G.SBR_RT.is_session(_n) then dec = "apply"
                            else dec = "restore" end
                        end
                        line = line .. " | decision=" .. dec
                    end
                    LOG_STATE.log_write(line)
                    if name == "OnSessionEnter" then
                        -- Trust the entered session; peer0 is previous.
                        local cur_n = tonumber(cur)
                        if cur_n and cur_n ~= 180039 then
                            local _P = _G.__sbr_native_probe
                            local _rt_event = _G.SBR_RT and _G.SBR_RT.get
                                and _G.SBR_RT.get()
                            if not _rt_event then
                                -- SBR-37: scan missing. Defer; never restore
                                -- or apply on a missing scan. The next timer
                                -- tick decides once the scan is ready.
                                if type(LOG_STATE.scan_wait_log) == "function" then
                                    pcall(LOG_STATE.scan_wait_log, "event")
                                end
                            else
                            if type(LOG_STATE.scan_wait_clear) == "function" then
                                pcall(LOG_STATE.scan_wait_clear)
                            end
                            if _G.SBR_RT and _G.SBR_RT.is_session(cur_n) then
                                -- Enclave entry: event-primary entry work
                                -- (record -> hide host menus -> unlock).
                                local _eok, _eerr = false, nil
                                if type(LOG_STATE.reset_event_state) == "function" then
                                    pcall(LOG_STATE.reset_event_state)
                                end
                                if _P and type(_P.enter) == "function" then
                                    _eok, _eerr = pcall(_P.enter, "event")
                                elseif type(LOG_STATE.apply_entry) == "function" then
                                    _eok, _eerr = pcall(LOG_STATE.apply_entry, "event")
                                end
                                if not _eok then
                                    if _P then _P.failed = true end
                                    LOG_STATE.log_write(log_stamp() .. " | " .. IDENT
                                        .. " | branch=native_probe_error"
                                        .. " | event=OnSessionEnter.enter"
                                        .. " | err=" .. log_clean(tostring(_eerr)))
                                end
                            elseif _P and type(_P.restore) == "function" then
                                if type(LOG_STATE.reset_event_state) == "function" then
                                    pcall(LOG_STATE.reset_event_state)
                                end
                                pcall(_P.restore, "event")
                            elseif type(LOG_STATE.restore_body) == "function" then
                                pcall(LOG_STATE.restore_body, "event")
                            end
                            -- A third-party SessionEnter lock can land after
                            -- our event pass; re-assert the always-unlocked
                            -- set once more before leaving the callback.
                            if type(LOG_STATE.unlock_always) == "function" then
                                pcall(LOG_STATE.unlock_always)
                            end
                            end
                        end
                    else
                        -- Non-callback events keep the strict agreement
                        -- rule: peer0 matched reality on those passes.
                        local cur_n = tonumber(cur)
                        local peer_n = tonumber(peer)
                        if not (cur_n and peer_n and cur_n == peer_n) then
                            LOG_STATE.log_write(log_stamp() .. " | " .. IDENT
                                .. " | branch=restore | via=event"
                                .. " | reason=session_disagree"
                                .. " | session=" .. tostring(cur)
                                .. " | peer0=" .. tostring(peer)
                                .. " | " .. peers)
                        end
                    end
                end)
                if not ok then
                    local _P = _G.__sbr_native_probe
                    if _P then _P.failed = true end
                    LOG_STATE.log_write(log_stamp() .. " | " .. IDENT
                        .. " | branch=native_probe_error"
                        .. " | event=" .. name
                        .. " | err=" .. log_clean(tostring(err)))
                end
            end
        end
        P.callbacks = {
            enter = mk("OnSessionEnter"),
            load = mk("OnSessionLoad"),
            loaded = mk("OnSessionLoaded"),
        }
        if not list_has(event.OnSessionEnter, P.callbacks.enter) then
            table.insert(event.OnSessionEnter, P.callbacks.enter)
        end
        if not list_has(event.OnSessionLoad, P.callbacks.load) then
            table.insert(event.OnSessionLoad, P.callbacks.load)
        end
        if not list_has(event.OnSessionLoaded, P.callbacks.loaded) then
            table.insert(event.OnSessionLoaded, P.callbacks.loaded)
        end
        P.registered = true
    end)
end
local function gate_log(sid, branch, via, marker, items, okc, extra)
    if LOG_STATE.no_write then return end
    -- Req 8: every Enclave entry (branch=apply) and every host
    -- departure (branch=restore/creative) writes exactly one line,
    -- never deduped across trips. The cursor key (below) carries
    -- trip=<n>, so a new trip never collides with a prior trip's
    -- identical line; repeats within the same trip still dedupe
    -- for LOGWINDOW seconds (the 2 s re-fire flood stays bounded).
    local _trip = LOG_STATE.trip or 0
    if _trip == 0 then
        -- Restore runs in a separate chunk: recover the counter
        -- apply persisted in the pulse file ("now|trip").
        local _pf = io_open_any(LOG_STATE.state_path("pulse"), "r")
        if _pf then
            local _pok, _pdata = pcall(function() return _pf:read("*a") end)
            pcall(function() _pf:close() end)
            if _pok and type(_pdata) == "string" then
                local _pt = tonumber(((_pdata:match("|%-?%d+") or ""):gsub("%D","")))
                if _pt then _trip = _pt LOG_STATE.trip = _pt end
            end
        end
    end
    -- Defensive: skip nils in every list (a holed extra must never crash
    -- the success line -- table.concat raises on a nil element).
    local clean_extra = nil
    if extra then
        clean_extra = {}
        for i = 1, #extra do
            if extra[i] ~= nil then clean_extra[#clean_extra + 1] = tostring(extra[i]) end
        end
    end
    extra = clean_extra
    -- The failed count is part of the key: a successful hide must never mask a
    -- failed one with the same key. With no clock, dedupe is skipped entirely.
    local extra_key = ""
    if extra then extra_key = "|" .. table.concat(extra, "|") end
    local key = IDENT .. "|" .. tostring(sid) .. "|" .. tostring(branch)
        .. "|" .. tostring(marker) .. "|trip=" .. tostring(_trip)
        .. "|failed=" .. tostring(#fails) .. extra_key
    -- Idle quiet: a marker-valid or not-enclave no-op line is emitted once
    -- per trip and then never again, so a settled host writes 0 bytes while
    -- idle (a repeat of the same trip key is suppressed for ten years).
    local dedupe_window = LOGWINDOW
    if extra_key:find("reason=marker_valid", 1, true)
            or extra_key:find("reason=not_enclave", 1, true) then
        dedupe_window = 315360000
    end
    local now = log_now()
    if now then
        local at = log_state_read(key)
        if at and (now - at) < dedupe_window then return end
    end
    local parts = {
        log_stamp(),
        IDENT,
        "session=" .. session_name(sid),
        "branch=" .. tostring(branch),
        "via=" .. tostring(via),
        "trip=" .. tostring(_trip),
        "marker=" .. tostring(marker),
        "items=" .. tostring(items),
        "ok=" .. tostring(okc),
        "failed=" .. tostring(#fails),
        LOG_STATE.active_peer_tag(),
    }
    if extra then
        for i = 1, #extra do
            parts[#parts + 1] = extra[i]
        end
    end
    -- SBR-30: every branch line carries the pass's ledger counters and
    -- the ledger's line count after the pass (defaults 0 when untouched).
    local _lstats = LOG_STATE.ledger_stats or {}
    parts[#parts + 1] = "ledger_taken=" .. tostring(_lstats.taken or 0)
    parts[#parts + 1] = "ledger_returned=" .. tostring(_lstats.returned or 0)
    parts[#parts + 1] = "ledger_lines=" .. tostring(LOG_STATE.ledger_lines or 0)
    local shown = 0
    for i = 1, #fails do
        if fails[i] and fails[i][1] ~= nil then
            shown = shown + 1
            if shown > 5 then
                parts[#parts + 1] = "..."
                break
            end
            parts[#parts + 1] = "fail=" .. tostring(fails[i][1]) .. ":" .. log_clean(fails[i][2])
        end
    end
    -- Optional-probe findings ride as note= (hotfix): visible, never
    -- counted in failed=, never blocking the marker.
    shown = 0
    for i = 1, #notes do
        if notes[i] and notes[i][1] ~= nil then
            shown = shown + 1
            if shown > 5 then
                parts[#parts + 1] = "..."
                break
            end
            parts[#parts + 1] = "note=" .. tostring(notes[i][1]) .. ":" .. log_clean(notes[i][2])
        end
    end
    local line = table.concat(parts, " | ")
    local wrote = LOG_STATE.log_write(line)
    -- Only remember the line once it was actually appended, so a failed append
    -- cannot suppress the next report.
    if wrote and now then log_state_write(now, key) end
end

local function session_guid()
    local active = nil
    pcall(function() active = session.getSessionGUID() end)
    local n = tonumber(active)
    if n then return tostring(n), n end
    return "unknown", nil
end

-- Read-only state for the side features in sbr_features.lua. sbr.lua is the
-- only writer; features read these fields and never call lock functions.
--   session  current session GUID number, or nil when unknown
--   enclave  current registered Enclave GUID number, else nil
--   entries  process-lifetime Enclave entry count
--   exits    process-lifetime Enclave exit count
LOG_STATE.publish_state = function()
    local _, sid_num = session_guid()
    local enclave = nil
    if sid_num and _G.SBR_RT and _G.SBR_RT.is_session(sid_num) then
        enclave = sid_num
    end
    local prev = _G.SBR_STATE
    local entries = (type(prev) == "table" and type(prev.entries) == "number")
        and prev.entries or 0
    local exits = (type(prev) == "table" and type(prev.exits) == "number")
        and prev.exits or 0
    local prev_enclave = type(prev) == "table" and prev.enclave or nil
    if enclave and not prev_enclave then
        entries = entries + 1
    elseif prev_enclave and not enclave then
        exits = exits + 1
    end
    local state = {}
    rawset(state, "session", sid_num)
    rawset(state, "enclave", enclave)
    rawset(state, "entries", entries)
    rawset(state, "exits", exits)
    setmetatable(state, { __newindex = function()
        error("SBR_STATE is read-only", 2)
    end })
    _G.SBR_STATE = state
end

local function via_for(sid_num)
    for i = 1, #NAMED_SESSIONS do
        if sid_num == NAMED_SESSIONS[i] then return "named" end
    end
    return "generic"
end

-- One-time flat migration (Aveline decision 2026-12-16): on the first run,
-- rename every old lowercase logs/sbr* file to logs/SBR_old_<original name>,
-- in the same folder, so os.rename works with no directory creation. Nothing
-- is deleted and nothing is read back as state. No new name starts lowercase
-- sbr, so this migration can never touch a new file.
LOG_STATE.migrate_old = function()
    if _G.__sbr_migrated then return end
    _G.__sbr_migrated = true
    if LOG_STATE.no_write then return end
    local mig = LOG_STATE.state_path("migrated")
    if marker_exists(mig) then return end
    local prefix = LOG_STATE.dir .. "/SBR_old_"
    local function move_base(name)
        if type(name) ~= "string" then return end
        -- Never touch a new uppercase SBR file; only old lowercase sbr*.
        if name:sub(1, 3) ~= "sbr" then return end
        local src = LOG_STATE.dir .. "/" .. name
        local dst = prefix .. name
        local r = os.rename(src, dst)
        if r then return end
        for n = 1, 4 do
            local r2 = os.rename(src, dst .. "." .. tostring(n))
            if r2 then return end
        end
    end
    local index_name = "sbr_snapshot_index.txt"
    local old_index = LOG_STATE.dir .. "/" .. index_name
    do
        local f = io.open(old_index, "r")
        if f then
            local data = f:read("*a")
            f:close()
            if type(data) == "string" then
                for line in data:gmatch("[^\r\n]+") do
                    local k, token = line:match("^(.-)|([^|]*)")
                    if k and token and token ~= "" then
                        move_base("sbr_snapshot_" .. k .. "_" .. token .. ".txt")
                        move_base("sbr_snapshot_" .. k .. "_" .. token .. ".stale.txt")
                    end
                    if k and k ~= "" then
                        move_base("sbr_snapshot_" .. k .. ".txt")
                        move_base("sbr_snapshot_" .. k .. ".stale.txt")
                    end
                end
            end
        end
    end
    local old_names = {
        "sbr.log", "sbr.cursor", "sbr.prev.log",
        "sbr_watch.log", "sbr_watch.prev.log",
        "sbr_watch.log.apply:pre.hash", "sbr_watch.log.restore:pre.hash",
        "sbr_watch.log.restore:post.hash", "sbr_watch.log.restore:settle.hash",
        "sbr_entered.txt", "sbr_apply.pulse", "sbr_apply.restore",
        "sbr_restore.restore", "sbr_restore_creative.restore",
        "sbr_verify.stamp", "sbr_rehide_full.stamp", "sbr_rehide_watch.stamp",
        "sbr_ts_dump.txt", "sbr_debug.off", "sbr_probe.tmp",
        "sbr_snapshot_0.txt", "sbr_snapshot_0.stale.txt",
        index_name,
    }
    for i = 1, #old_names do move_base(old_names[i]) end
    pcall(function()
        local out = io.open(mig, "w")
        if out then out:write("v1\n") out:close() end
    end)
end

-- One header line per game launch. It names the layout version, SBR version,
-- registry hash, session and participant, so a bug-report zip is readable on
-- its own. Repeated script chunks in one launch skip it (in-memory guard).
local function startup_log()
    if _G.__sbr_log_header_done then return end
    _G.__sbr_log_header_done = true
    local cur = "unknown"
    local okc, s = pcall(function() return session.getSessionGUID() end)
    if okc and s ~= nil then cur = session_name(s) end
    local line = table.concat({
        log_stamp(),
        "sbr",
        "format=v1",
        "script=" .. IDENT,
        "build=" .. BUILD,
        "registry=" .. REGISTRY_HASH,
        "session=" .. cur,
        "participant=" .. participant_label(),
        "paths=event,heartbeat",
    }, " | ")
    LOG_STATE.log_write(line)
end

LOG_STATE.migrate_old()
startup_log()
LOG_STATE.native_probe()
-- Watch list for SBR-21 re-hide: the CURRENT session's hide-set GUIDs a third
-- party trigger can unlock. Built at runtime from the session's own hide set
-- (never the union, which also holds this Enclave's own content through the
-- other Enclaves' hide sets) and the game's trigger lookup; read first, right
-- after a write never. Empty means no re-hide pass.
local function rehide_watch_runtime(hide_items)
    local rt = _G.SBR_RT and _G.SBR_RT.get()
    if not rt then return {} end
    local items = hide_items or {}
    if rt.rehide_watch_list == items and rt.rehide_watch then
        return rt.rehide_watch
    end
    local out = {}
    local has_api = ts and ts.ToolOneDataHelper
        and ts.ToolOneDataHelper.GetUnlockTriggerForAsset
    if has_api then
        local special = false
        for i = 1, #items do
            local g = items[i]
            if g == 1742004391 then special = true end
            local ok, t = pcall(ts.ToolOneDataHelper.GetUnlockTriggerForAsset, g)
            if ok and t and tonumber(t) and tonumber(t) ~= 0 then
                out[#out + 1] = g
            end
        end
        if special then
            local seen = false
            for i = 1, #out do if out[i] == 1742004391 then seen = true break end end
            if not seen then out[#out + 1] = 1742004391 end
        end
    else
        for i = 1, #items do out[i] = items[i] end
    end
    rt.rehide_watch_list = items
    rt.rehide_watch = out
    return out
end
local REHIDE_INTERVAL = 10
local REHIDE_FULL_INTERVAL = 60

local function rehide_stamp()
    return math.floor((marker_now() or 0) / REHIDE_INTERVAL) * REHIDE_INTERVAL
end

local function rehide_due(path, interval)
    local now = marker_now()
    if not now then return true end
    local f = io_open_any(path, "r")
    if f then
        local rok, data = pcall(function() return f:read("*a") end)
        pcall(function() f:close() end)
        if rok and type(data) == "string" then
            local last = tonumber(data:match("^%s*(%-?%d+)"))
            if last and now - last >= 0 and now - last < interval then
                return false
            end
        end
    end
    if LOG_STATE.no_write then return true end
    pcall(function()
        local out = io.open(write_path(path), "w")
        if out then out:write(tostring(now) .. "\n") out:close() end
    end)
    return true
end

-- SBR's own unlock grants this pass, for the record guard: an item SBR
-- itself unlocked in the same pass, or the pass before, must never be
-- written into the ledger as taken. Net writes land late, so a grant from
-- the previous pass can still read unlocked now.
local sbr_granted_now = {}
local sbr_granted_prev = {}

-- Append unlocked GUIDs to this save's ledger, deduped against every line
-- already present (any owner or state), and write the file once. Owner is
-- resolved per GUID (Enclave ID or "host"). Never adds a never_unlock GUID.
LOG_STATE.ledger_add = function(unlocked_guids)
    if not unlocked_guids or #unlocked_guids == 0 then return 0 end
    local token = LOG_STATE.ledger_token()
    local led = LOG_STATE.ledger_read(token)
    local entries = led and led.entries or {}
    local seen = {}
    for i = 1, #entries do seen[entries[i].guid] = true end
    local now = LOG_STATE.ledger_now()
    local added = 0
    for i = 1, #unlocked_guids do
        local g = unlocked_guids[i]
        if not seen[g] and not (NEVER_UNLOCK_LOOKUP and NEVER_UNLOCK_LOOKUP[g]) then
            seen[g] = true
            entries[#entries + 1] = {
                guid = g, owner = LOG_STATE.ledger_owner_of(g),
                at = now, state = "t",
            }
            added = added + 1
        end
    end
    if added == 0 then return 0 end
    local tries = led and led.tries or 0
    local ok, err = LOG_STATE.ledger_write(token, entries, tries)
    if not ok then note_probe(LOG_STATE.ledger_path(token),
        "ledger_write:" .. tostring(err)) end
    LOG_STATE.ledger_stats.taken =
        (LOG_STATE.ledger_stats.taken or 0) + added
    LOG_STATE.ledger_lines = #entries
    return added
end

-- Last-trip memory. ledger_return deletes a host line once the item is back.
-- A save made inside an Enclave can be loaded again after that, with its hide
-- set still locked and nothing left in the ledger to give back. So the host
-- set of the last trip is kept beside the ledger, one GUID per line, and a
-- trip that starts with the hide set already locked puts it back
-- (ledger_reseed; lines already in the ledger are kept as they are).
LOG_STATE.lasttrip_path = function(token)
    return LOG_STATE.dir .. "/SBR_state_lasttrip_" .. participant_key()
        .. "_" .. tostring(token) .. ".txt"
end
LOG_STATE.lasttrip_write = function(token, entries)
    if LOG_STATE.no_write then return end
    local lines = { "v1|" .. participant_key() .. "|" .. tostring(token) }
    for i = 1, #entries do
        if tostring(entries[i].owner) == "host" then
            lines[#lines + 1] = tostring(entries[i].guid)
        end
    end
    lines[#lines + 1] = "end"
    local path = write_path(LOG_STATE.lasttrip_path(token))
    local ok, err = pcall(function()
        local out = io.open(path .. ".tmp", "w")
        if not out then error("cannot open temp for write") end
        out:write(table.concat(lines, "\n") .. "\n")
        out:close()
        if not portable_replace(path .. ".tmp", path) then error("rename failed") end
    end)
    if not ok then note_probe(path, "lasttrip_write:" .. tostring(err)) end
end
LOG_STATE.ledger_reseed = function(hide_items)
    local token = LOG_STATE.ledger_token()
    local f = io_open_any(LOG_STATE.lasttrip_path(token), "r")
    if not f then return 0 end
    local rok, data = pcall(function() return f:read("*a") end)
    pcall(function() f:close() end)
    local head = "v1|" .. participant_key() .. "|" .. tostring(token) .. "\n"
    if not rok or type(data) ~= "string" or data:sub(1, #head) ~= head
            or data:sub(-4) ~= "end\n" then return 0 end
    local hidden = {}
    for i = 1, #hide_items do hidden[hide_items[i]] = true end
    for g in pairs(_G.SBR_NETWORK_HOME or {}) do hidden[g] = true end
    local back = {}
    for line in data:sub(#head + 1):gmatch("%d+") do
        local g = tonumber(line)
        if hidden[g] and LOG_STATE.ledger_owner_of(g) == "host" then
            back[#back + 1] = g
        end
    end
    return LOG_STATE.ledger_add(back)
end

-- Read the state of each GUID SBR is about to relock; any GUID that reads
-- unlocked (read call: ts.Unlock.GetIsUnlocked, the same call the old entry
-- snapshot used) is added to the ledger BEFORE the caller locks anything.
-- Never records the keep list (ALWAYS_LOOKUP), never_unlock chains, or an
-- item SBR itself just granted. Returns the number of new lines written.
LOG_STATE.ledger_take = function(guids)
    if not guids or #guids == 0 then return 0 end
    local unlocked = {}
    for i = 1, #guids do
        local g = guids[i]
        if not (NEVER_UNLOCK_LOOKUP and NEVER_UNLOCK_LOOKUP[g])
                and not (ALWAYS_LOOKUP and ALWAYS_LOOKUP[g])
                and not sbr_granted_now[g] and not sbr_granted_prev[g] then
            local ok, v = pcall(function() return ts.Unlock.GetIsUnlocked(g) end)
            if ok and (v == true or v == 1) then
                unlocked[#unlocked + 1] = g
            end
        end
    end
    if #unlocked == 0 then return 0 end
    return LOG_STATE.ledger_add(unlocked)
end

-- Give back every ledger line owned by `owner` ("host" or an Enclave ID).
-- An item that already reads unlocked needs no write and its line drops
-- at once. A locked item gets SetUnlockNet and its line becomes pending
-- (p) until a later pass reads it back unlocked (Net writes land late;
-- this is the deferred retry the old snapshot verified with). Returns
-- (returned_n, pending_n, lookup) where lookup marks the GUIDs handled.
LOG_STATE.ledger_return = function(owner)
    local want = tostring(owner)
    local token = LOG_STATE.ledger_token()
    local led = LOG_STATE.ledger_read(token)
    if not led then
        LOG_STATE.ledger_lines = 0
        return 0, 0, {}, 0, 0
    end
    local entries = led.entries
    local kept = {}
    local returned, pending, fresh = 0, 0, 0
    local lookup = {}
    for i = 1, #entries do
        local e = entries[i]
        if tostring(e.owner) == want then
            if e.state == "t" then fresh = fresh + 1 end
            local ok, v = pcall(function() return ts.Unlock.GetIsUnlocked(e.guid) end)
            if ok and (v == true or v == 1) then
                returned = returned + 1
                lookup[e.guid] = true
            else
                local wok, werr = pcall(ts.Unlock.SetUnlockNet, e.guid)
                if wok then
                    returned = returned + 1
                    lookup[e.guid] = true
                    e.state = "p"
                    kept[#kept + 1] = e
                    pending = pending + 1
                else
                    note_probe(e.guid, "dead_guid:" .. tostring(werr))
                    returned = returned + 1
                    lookup[e.guid] = true
                end
            end
        else
            kept[#kept + 1] = e
        end
    end
    if want == "host" and fresh > 0 then LOG_STATE.lasttrip_write(token, entries) end
    local tries = 0
    if pending > 0 then
        if fresh > 0 then tries = 1 else tries = (led.tries or 0) + 1 end
    end
    -- SBR-53: after 5 passes an item that still reads locked will not come
    -- back (for example its mod was removed). Drop its line and log it; the
    -- caller latches on the returned tries exactly as before.
    local file_tries = tries
    if pending > 0 and tries >= 5 then
        local live, dropped = {}, {}
        for i = 1, #kept do
            local e = kept[i]
            if tostring(e.owner) == want and e.state == "p" then
                dropped[#dropped + 1] = tostring(e.guid)
            else
                live[#live + 1] = e
            end
        end
        kept = live
        file_tries = 0
        LOG_STATE.log_write(log_stamp() .. " | " .. IDENT
            .. " | ledger_dropped | owner=" .. want
            .. " | n=" .. tostring(#dropped)
            .. " | guids=" .. table.concat(dropped, ",", 1, math.min(#dropped, 20)))
    end
    if returned > 0 then
        local ok, err = LOG_STATE.ledger_write(token, kept, file_tries)
        if not ok then note_probe(LOG_STATE.ledger_path(token),
            "ledger_write:" .. tostring(err)) end
    end
    LOG_STATE.ledger_lines = #kept
    LOG_STATE.ledger_stats.returned =
        (LOG_STATE.ledger_stats.returned or 0) + returned
    return returned, pending, lookup, tries, fresh
end

-- Cheap owner probe used by the host heartbeat guard: true when this
-- save's ledger has any line owned by `owner`.
LOG_STATE.ledger_has_owner = function(owner)
    local token = LOG_STATE.ledger_token()
    local led = LOG_STATE.ledger_read(token)
    if not led then return false end
    local want = tostring(owner)
    for i = 1, #led.entries do
        if tostring(led.entries[i].owner) == want then return true end
    end
    return false
end

local function rehide_pass(hide_items)
    -- SBR-21 + SBR-30: relock watch-list items a third-party trigger
    -- unlocked while the player sits inside the Enclave. Full hide-set
    -- relock at most every 60 s; watch items every 10 s. Read BEFORE
    -- write in each pass. Every item found unlocked is recorded in the
    -- ledger first (written to disk before the relock) with its owner,
    -- so the owning Enclave or host gets it back on arrival; then it is
    -- relocked so it stays hidden inside. Guard: never record an item SBR
    -- itself granted this pass or the pass before, never NEVER_UNLOCK.
    if not hide_items then return 0 end
    local n = 0
    local function scan(list, acc)
        for i = 1, #list do
            local g = list[i]
            local ok, v = pcall(function() return ts.Unlock.GetIsUnlocked(g) end)
            if ok and (v == true or v == 1) then
                if not sbr_granted_now[g] and not sbr_granted_prev[g]
                        and not NEVER_UNLOCK_LOOKUP[g] then
                    acc[#acc + 1] = g
                end
            end
        end
    end
    local function relock_list(list)
        for i = 1, #list do
            local g = list[i]
            local ok, err = pcall(ts.Unlock.SetRelockNet, g)
            if ok then n = n + 1 else note_fail(g, "rehide:" .. tostring(err)) end
        end
    end
    local function full_pass()
        local acc = {}
        scan(hide_items, acc)
        if #acc > 0 then LOG_STATE.ledger_add(acc) end
        relock_list(acc)
        local _stamp = LOG_STATE.state_path("rehide_full_stamp")
        if not LOG_STATE.no_write then
            local _now = marker_now()
            if _now then
                pcall(function()
                    local out = io.open(_stamp, "w")
                    if out then out:write(tostring(_now) .. "\n") out:close() end
                end)
            end
        end
    end
    local full = rehide_due(LOG_STATE.state_path("rehide_full_stamp"), REHIDE_FULL_INTERVAL)
    if full then
        full_pass()
    elseif rehide_due(LOG_STATE.state_path("rehide_watch_stamp"), REHIDE_INTERVAL) then
        local before = n
        local acc = {}
        scan(rehide_watch_runtime(hide_items), acc)
        if #acc > 0 then LOG_STATE.ledger_add(acc) end
        relock_list(acc)
        if n > before then full_pass() end
    end
    return n
end

-- watch1 begin
local watch_file = LOG_STATE.dir .. "/SBR_debug.log"
local watch_backup = LOG_STATE.dir .. "/SBR_debug.prev.log"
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
-- Fix #12: tail read only. The context scan needs the visit boundary,
-- the cooldown stamps and the last inside/post sample -- all in the
-- last ~64 KB. Rotation keeps ≤2 MB; reading the whole file every
-- 2 s pass was the idle New World cost. seek-based tail, pcall'd.
local WATCH_TAIL = 65536
local function watch_read(path)
    local f = io_open_any(path, "r")
    if not f then return "" end
    local ok, data = pcall(function()
        local sok, size = pcall(function() return f:seek("end") end)
        if sok and type(size) == "number" and size > WATCH_TAIL then
            f:seek("set", size - WATCH_TAIL)
        else
            f:seek("set", 0)
        end
        return f:read("*a")
    end)
    f:close()
    if not ok or type(data) ~= "string" then return "" end
    return (data:gsub("\r\n", "\n"))
end

local function watch_context(sid, mode)
    if not debug_enabled() then return end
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
            elseif not (_G.SBR_RT and _G.SBR_RT.is_session(tonumber(label:match("^session=(%d+)")))) then
                ctx.last = label
            end
            if label == key then
                ctx.seen[phase] = tonumber(at)
                if phase == "inside" or phase == "apply:post"
                        or phase == "restore:pre" then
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
    if not debug_enabled() then return end
    local hidden = {}
    local ctx_hide = (_G.SBR_RT and _G.SBR_RT.hide(ctx.sid)) or {}
    for _, g in ipairs(ctx_hide) do hidden[g] = true end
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
    -- Fix #12: probe rows are excluded from the restore:pre hash below
    -- (a fresh chunk re-probes every pass, which would flip the hash).
    local probe_start = #rows + 1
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
    -- Fix #12: write only on change. `inside` compares its sample text;
    -- `restore:pre` (the idle New World flood) compares a hash of the
    -- freshly read rows against the hash recorded when this visit last
    -- wrote restore:pre, so an unchanged idle pass writes nothing.
    if phase == "inside" and ctx.sample then
        local previous = body(ctx.prefix)
        if ctx.data:sub(ctx.sample, ctx.sample + #previous - 1) == previous then return end
    end
    if phase == "restore:pre" or phase == "restore:post"
            or phase == "restore:settle" then
        -- Rows-hash suppression (fix #12): hash only the item/level
        -- rows (before the probe rows), compared against the stamp.
        -- restore:post is the every-pass writer once pre is quiet, so
        -- it gets the same change-only rule under its own stamp.
        local core = {}
        for i = 1, probe_start - 1 do core[#core + 1] = rows[i] end
        local sig_text = phase .. " | " .. table.concat(core, "\n" .. phase .. " | ") .. "\n"
        local function rows_hash(text)
            local h = 2166136261
            for i = 1, #text do h = (h ~ text:byte(i)) * 16777619 % 4294967296 end
            return string.format("%08x", h)
        end
        local sig = rows_hash(sig_text)
        local hstate = LOG_STATE.state_path(
            "watch_" .. tostring(phase):gsub(":", "_"))
        local prev = nil
        local pf = io_open_any(hstate, "r")
        if pf then
            local ok, data = pcall(function() return pf:read("*a") end)
            pcall(function() pf:close() end)
            if ok and type(data) == "string" then prev = data:match("^%s*([0-9a-f]+)") end
        end
        if prev == sig then return end
        if not LOG_STATE.no_write then
            pcall(function()
                local out = io.open(write_path(hstate), "w")
                if out then out:write(sig .. "\n") out:close() end
            end)
        end
    end
    local header = phase .. " | at=" .. tostring(log_now() or ctx.now) .. " | " .. ctx.key
        .. " | time=" .. log_stamp() .. (extra or "") .. "\n"
    local block = header .. body(phase)
    -- Final debug log: one shared writer owns the 512 KB cap, the single
    -- rotation to SBR_debug.prev.log and the in-memory size tracking.
    LOG_STATE.debug_write(block)
end

-- Part C runtime API dump (read-only probe, once per process).
-- Enumerates keys under the global ts table and the other globals to
-- depth 4, recording name + Lua type per key. Also calls the five
-- named getters from the Part C addendum (exact paths from the Lua
-- API index) and logs each return's type/tostring plus its keys to
-- depth 2 when it is a table/userdata. Calls nothing else, ever.
local DUMP_CAP = 2097152

local function dump_value_type(v)
    local ok, t = pcall(function() return type(v) end)
    if ok and type(t) == "string" then return t end
    return "unknown"
end

-- Userdata managers list nothing under pairs(); their methods hang off
-- the metatable. Try __index (table of methods, or a function) and log
-- __name when present. Read-only; every access pcall'd.
local function dump_metatable(obj, prefix, lines, budget)
    local ok, mt = pcall(function() return getmetatable(obj) end)
    if not ok or type(mt) ~= "table" then return end
    local nok, nm = pcall(function() return mt.__name end)
    if nok and nm ~= nil then
        lines[#lines + 1] = prefix .. ".__name | " .. log_clean(tostring(nm))
        budget.n = budget.n - #prefix - 60
    end
    local iok, idx = pcall(function() return mt.__index end)
    if not iok then return end
    if type(idx) == "table" then
        local keys = {}
        local cok = pcall(function()
            for k in pairs(idx) do keys[#keys + 1] = k end
        end)
        if cok then
            table.sort(keys, function(a, b) return tostring(a) < tostring(b) end)
            for i = 1, #keys do
                if budget.n <= 0 then return end
                local k = keys[i]
                local vok, v = pcall(function() return idx[k] end)
                local name = prefix .. "." .. tostring(k)
                lines[#lines + 1] = name .. " | "
                    .. (vok and dump_value_type(v) or "error")
                budget.n = budget.n - #name - 30
            end
        end
    elseif type(idx) == "function" then
        lines[#lines + 1] = prefix .. ".__index | function (method dispatch)"
        budget.n = budget.n - #prefix - 60
    end
end

local function dump_keys(obj, prefix, depth, lines, budget)
    if budget.n <= 0 then return end
    local t = dump_value_type(obj)
    if t == "userdata" then
        dump_metatable(obj, prefix, lines, budget)
        return
    end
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
    -- Debug-only probe: off by default (zero work and zero I/O when off).
    -- Once per process: first apply pass with debug on.
    if not debug_enabled() then return end
    if _G.__sbr_ts_dump_done then return end
    _G.__sbr_ts_dump_done = true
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
    -- GetIsTransfering needs an argument in game ("no matching overload
    -- found" bare). Try participant, then session GUID, then bare --
    -- each pcall'd; log which shape answered, or say plainly it didn't.
    local transfer_line = nil
    local function try_transfering(label, fn)
        if transfer_line then return end
        local ok, ret = pcall(fn)
        if ok then
            transfer_line = label .. " | " .. dump_value_type(ret)
                .. " | " .. log_clean(tostring(ret))
        end
    end
    try_transfering("call ts.SessionTransfer.GetIsTransfering(participant)",
        function() return ts.SessionTransfer.GetIsTransfering(
            ts.Participants.GetGetCurrentParticipantID()) end)
    try_transfering("call ts.SessionTransfer.GetIsTransfering(session)",
        function()
            local _, sn = session_guid()
            return ts.SessionTransfer.GetIsTransfering(sn)
        end)
    try_transfering("call ts.SessionTransfer.GetIsTransfering()",
        function() return ts.SessionTransfer.GetIsTransfering() end)
    lines[#lines + 1] = transfer_line
        or "call ts.SessionTransfer.GetIsTransfering | no overload answered (participant/session/bare all failed)"
    local text = table.concat(lines, "\n") .. "\n"
    if #text > DUMP_CAP then text = text:sub(1, DUMP_CAP) end
    LOG_STATE.debug_write(text)
end

-- Per-pass travelling signal (addendum): read on every apply/restore
-- pass so tomorrow's log shows whether a session transfer was live.
local function watch_transfering_tag()
    local ok, v = pcall(function() return ts.SessionTransfer.GetIsTransfering() end)
    if ok then return "transfering=" .. log_clean(tostring(v)) end
    return "transfering=unavailable"
end

local watch_pairs = {}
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
    local extra = ""
    if watch_due(ctx, "restore:pre") then
        local plan = {items={}, never=never, content={}}
        for _, g in ipairs(items) do plan.items[g] = true end
        for _, g in ipairs(content) do plan.content[g] = true end
        pcall(watch_write, ctx, "restore:pre", extra, function(g, good, trigger)
            return watch_route(plan, mode, g, good, trigger)
        end)
    end
    return ctx
end

local function watch_repeat(ctx)
    -- The settle re-check now rides the heartbeat retry, not the retired
    -- settle trigger/flag. A pending repeat still clears the pending flag.
    if ctx then ctx.pending = false end
end
local function watch_apply(sid, mode)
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



local MARKER = LOG_STATE.state_path("restore_marker")
local MARKER_CREATIVE = LOG_STATE.state_path("creative_marker")
local APPLY_MARKER = LOG_STATE.state_path("apply_marker")

LOG_STATE.thresholds = {
    { item = 625, level = 15000002, count = 1 },
    { item = 632, level = 15000006, count = 300 },
    { item = 3700, level = 15000003, count = 500 },
    { item = 4797, level = 15000006, count = 1500 },
    { item = 24792, level = 15000006, count = 1 },
    { item = 24793, level = 15000006, count = 1 },
    { item = 24798, level = 15000006, count = 1 },
    { item = 24801, level = 15000006, count = 1 },
    { item = 25003, level = 15000006, count = 1 },
    { item = 25005, level = 15000006, count = 300 },
    { item = 25006, level = 15000006, count = 1 },
    { item = 25009, level = 15000006, count = 600 },
    { item = 25019, level = 15000006, count = 1 },
    { item = 25020, level = 15000006, count = 1 },
    { item = 25064, level = 15000006, count = 600 },
    { item = 25126, level = 15000006, count = 1 },
    { item = 25128, level = 15000006, count = 1 },
    { item = 25350, level = 15000006, count = 1 },
    { item = 25508, level = 15000006, count = 1 },
    { item = 100415, level = 15000002, count = 1 },
    { item = 100519, level = 15000002, count = 250 },
    { item = 100586, level = 15000001, count = 150 },
    { item = 101255, level = 15000005, count = 200 },
    { item = 101274, level = 15000005, count = 300 },
    { item = 101275, level = 15000005, count = 200 },
    { item = 101276, level = 15000006, count = 600 },
    { item = 101284, level = 15000005, count = 50 },
    { item = 101285, level = 15000006, count = 1 },
    { item = 101286, level = 15000005, count = 100 },
    { item = 101311, level = 15000006, count = 300 },
    { item = 102282, level = 15000006, count = 1000 },
    { item = 102283, level = 15000006, count = 1500 },
    { item = 102284, level = 15000006, count = 300 },
    { item = 114445, level = 114330, count = 1500 },
    { item = 118736, level = 118745, count = 7000 },
    { item = 118938, level = 114330, count = 300 },
    { item = 118940, level = 114330, count = 300 },
    { item = 120286, level = 118745, count = 1000 },
    { item = 120287, level = 118745, count = 2000 },
    { item = 120288, level = 118745, count = 2000 },
    { item = 120289, level = 118745, count = 4000 },
    { item = 120290, level = 118745, count = 300 },
    { item = 127050, level = 118745, count = 1 },
    { item = 500013, level = 15000002, count = 500 },
    { item = 1010339, level = 15000005, count = 300 },
    { item = 1010344, level = 15000000, count = 100 },
    { item = 1010345, level = 15000001, count = 750 },
    { item = 1010346, level = 15000002, count = 1500 },
    { item = 1010347, level = 15000003, count = 1750 },
    { item = 1010462, level = 15000001, count = 500 },
    { item = 1010463, level = 15000000, count = 150 },
    { item = 1010464, level = 15000002, count = 900 },
    { item = 1010470, level = 15000002, count = 500 },
    { item = 1010471, level = 15000002, count = 1500 },
    { item = 1010489, level = 15000004, count = 1 },
    { item = 1010492, level = 15000004, count = 5000 },
    { item = 1010516, level = 15000001, count = 1 },
    { item = 1010522, level = 15000001, count = 150 },
    { item = 1010523, level = 15000001, count = 300 },
    { item = 1010524, level = 15000003, count = 500 },
    { item = 1010525, level = 15000002, count = 250 },
}

do
    local function restore_decision_body(via_override)
    LOG_STATE.ledger_stats = { taken = 0, returned = 0 }
    LOG_STATE.publish_state()
    local ITEMS = _G.SBR_RT and _G.SBR_RT.items()
    if not ITEMS then
        local rsid = session_guid()
        if type(LOG_STATE.scan_wait_log) == "function" then
            pcall(LOG_STATE.scan_wait_log, "restore")
        end
        pcall(gate_log, rsid, "restore", via_override or "heartbeat", "none", 0, 0, {
            "reason=scan_not_ready",
        })
        return
    end
    if type(LOG_STATE.scan_wait_clear) == "function" then
        pcall(LOG_STATE.scan_wait_clear)
    end
    -- Fresh harmony with the save currently loaded: a stale closure must
    -- not keep a previous save's minted ID or cached ledger token.
    saveid_memory = nil
    saveid_verified = nil
    LOG_STATE.ledger_token_cached = nil
    local watch_ctx = watch_ctx
    local watch_pairs = watch_pairs or {}
    local transfering_tag = transfering_tag or "transfering=deferred"
    local RESTORE_THRESHOLDS = RESTORE_THRESHOLDS or LOG_STATE.thresholds or {}
    -- Canonical restore/creative marker signatures: fixed script prefix so the
    -- apply event/heartbeat path and any standalone restore script agree on
    -- the same marker.
    local SIG = "sbr_restore|" .. tostring(#ITEMS) .. "|" .. participant_key()
    local SIG_CREATIVE = "sbr_restore_creative|" .. tostring(#ITEMS)
        .. "|" .. participant_key()
    local never = never or NEVER_UNLOCK_LOOKUP
    local CONTENT_ITEMS = CONTENT_ITEMS or sbr_enclaves_now().content_items or {}
    local NEVER_UNLOCK = NEVER_UNLOCK or NEVER_UNLOCK_APPLY
    local sid, sid_num = session_guid()
    local via_path = via_override
    if via_path ~= "event" and via_path ~= "heartbeat" then
        via_path = "heartbeat"
    end
    -- Creative restore lives in this one shared routine. The event callback
    -- (OnSessionEnter) and the apply heartbeat both call it in a host.
    local content_lookup = {}
    for i = 1, #CONTENT_ITEMS do content_lookup[CONTENT_ITEMS[i]] = true end
    local default_unlocked_lookup = _G.SBR_RT.default_unlocked() or {}
    local _cvok, _creative = pcall(function() return ts.GameSetup.GetIsCreativeMode() end)
    if _cvok and _creative == true then
        if sid_num == 180039 then return end
        if sid_num and _G.SBR_RT.is_session(sid_num) then return end
        local cwatch_ctx = nil
        if type(watch_restore) == "function" then
            local _, _ctx = pcall(watch_restore, "creative", ITEMS, never, CONTENT_ITEMS)
            cwatch_ctx = _ctx
        end
        marker_remove(APPLY_MARKER)
        LOG_STATE.token_clear()
        if marker_valid(MARKER_CREATIVE, SIG_CREATIVE, MARKER_AGE) then
            if type(watch_repeat) == "function" then pcall(watch_repeat, cwatch_ctx) end
            pcall(gate_log, sid, "creative", via_path, "present", #ITEMS, 0, {
                "reason=marker_valid",
                "path=" .. via_path,
                transfering_tag,
            })
            return
        end
        -- SBR-30: give back every host-owned ledger line before today's grants.
        local cret_n, cpending_n, cret_lookup, ctries, cfresh_n =
            LOG_STATE.ledger_return("host")
        if cfresh_n == 0 and cret_n > 0 and cpending_n == 0 then
            local _now = marker_now()
            if _now then marker_write(MARKER_CREATIVE, SIG_CREATIVE, _now) end
            if type(watch_repeat) == "function" then pcall(watch_repeat, cwatch_ctx) end
            return
        end
        for i = 1, #ALWAYS_UNLOCKED do
            local ok, err = unlock_if_locked(ALWAYS_UNLOCKED[i])
            if not ok then note_fail(ALWAYS_UNLOCKED[i], "keep_unlocked:" .. tostring(err)) end
        end
        local okc = 0
        local never_skipped = 0
        for i = 1, #ITEMS do
            local g = ITEMS[i]
            if never[g] then
                never_skipped = never_skipped + 1
            elseif cret_lookup[g] or content_lookup[g] then
                okc = okc + 1
            else
                local ok, err = unlock_if_locked(g)
                if ok then okc = okc + 1 else note_fail(g, err) end
            end
        end
        -- Never-unlock items stay locked for the current participant even in
        -- creative, and custom-session content is recorded then relocked
        -- outside its session.
        for i = 1, #NEVER_UNLOCK do
            local ok, err = pcall(ts.Unlock.SetRelockNet, NEVER_UNLOCK[i])
            if not ok then note_fail(NEVER_UNLOCK[i], "never_unlock:" .. tostring(err)) end
        end
        LOG_STATE.ledger_take(CONTENT_ITEMS)
        for i = 1, #CONTENT_ITEMS do
            local ok, err = pcall(ts.Unlock.SetRelockNet, CONTENT_ITEMS[i])
            if not ok then note_fail(CONTENT_ITEMS[i], "content_relock:" .. tostring(err)) end
        end
        if type(watch_write) == "function" then
            pcall(watch_write, cwatch_ctx, "restore:post", nil, nil, watch_pairs)
        end
        if okc + never_skipped == #ITEMS and #fails == 0
                and (cpending_n == 0 or (ctries or 0) >= 5) then
            local now = marker_now()
            if now then marker_write(MARKER_CREATIVE, SIG_CREATIVE, now) end
        end
        if type(watch_transfering_tag) == "function" then
            local wok, wtag = pcall(watch_transfering_tag)
            if wok and wtag then transfering_tag = wtag end
        end
        pcall(gate_log, sid, "creative", via_path, "absent", #ITEMS, okc, {
            "skipped=" .. tostring(never_skipped),
            "path=" .. via_path,
            transfering_tag,
        })
        return
    end

    -- Normal host arrival.
    if watch_ctx == nil and type(watch_restore) == "function" then
        local _, _wctx = pcall(watch_restore, "normal", ITEMS, never, CONTENT_ITEMS)
        watch_ctx = _wctx
    end
    marker_remove(APPLY_MARKER)
    LOG_STATE.token_clear()
    if marker_valid(MARKER, SIG, MARKER_AGE) then
        local _apply_live = marker_exists(APPLY_MARKER)
        if _apply_live then
            LOG_STATE.apply_live = true
            marker_remove(MARKER)
        else
            pcall(watch_repeat, watch_ctx)
            pcall(gate_log, sid, "restore", via_path, "present", #ITEMS, 0, {
                "reason=marker_valid",
                transfering_tag,
            })
            return
        end
    end
    -- SBR-30: give back host-owned ledger lines, then run today's grants.
    local ret_n, pending_n, ret_lookup, ret_tries, fresh_n =
        LOG_STATE.ledger_return("host")
    local pure_verify = (fresh_n == 0 and ret_n > 0 and pending_n == 0)
    if pending_n > 0 and (ret_tries or 0) >= 5 then
        note_probe("ledger", "restore_gave_up pending=" .. tostring(pending_n))
    end
    if pure_verify then
        -- A later pass confirmed the pending returns; latch and stay quiet
        -- (the arrival pass already did the work).
        local _now = marker_now()
        if _now then marker_write(MARKER, SIG, _now) end
        if type(watch_repeat) == "function" then pcall(watch_repeat, watch_ctx) end
        return
    end
    for i = 1, #ALWAYS_UNLOCKED do
        local ok, err = unlock_if_locked(ALWAYS_UNLOCKED[i])
        if not ok then note_fail(ALWAYS_UNLOCKED[i], "keep_unlocked:" .. tostring(err)) end
    end
    local catchup_n = 0
    local okc = 0
    local never_skipped = 0

    -- One pre-pass reads lock state AND trigger lookup together (read before
    -- any write below). Already-unlocked items need nothing.
    local locked_now = {}
    local unlocked_now = {}
    local trigger_first = {}
    local triggers = {}
    for i = 1, #ITEMS do
        local g = ITEMS[i]
        if never[g] or content_lookup[g] then
        else
            local ok, v = pcall(function() return ts.Unlock.GetIsUnlocked(g) end)
            local is_unlocked = ok and (v == true or v == 1)
            if is_unlocked then unlocked_now[g] = true end
            if not never[g] and ok and (ret_lookup[g] or not is_unlocked) then
                locked_now[g] = not is_unlocked
                local tok, t = pcall(ts.ToolOneDataHelper.GetUnlockTriggerForAsset, g)
                trigger_first[g] = { tok, t }
                if watch_pairs[g] then
                    pcall(function() watch_pairs[g][1] = watch_value(tok, t) end)
                end
                if tok and t and tonumber(t) and tonumber(t) ~= 0 then
                    triggers[tonumber(t)] = true
                end
            end
        end
    end
    local reg_ok, reg_err = {}, {}
    for t in pairs(triggers) do
        local ok, err = pcall(ts.Conditions.RegisterTriggerForCurrentParticipant, t)
        reg_ok[t] = ok
        if not ok then reg_err[t] = err end
    end
    for i = 1, #ITEMS do
        local g = ITEMS[i]
        if never[g] then
            never_skipped = never_skipped + 1
        else
            local qok, t = true, nil
            if trigger_first[g] then qok, t = trigger_first[g][1], trigger_first[g][2] end
            if watch_pairs[g] then
                pcall(function() watch_pairs[g][2] = watch_value(qok, t) end)
            end
            if not qok then
                note_fail(g, "lookup:" .. tostring(t))
            elseif ret_lookup[g] then
                -- Handed back directly by the ledger above this pass.
                okc = okc + 1
            elseif unlocked_now[g] then
                okc = okc + 1
            elseif t and tonumber(t) and tonumber(t) ~= 0 then
                local tt = tonumber(t)
                if reg_ok[tt] == true then
                    okc = okc + 1
                else
                    note_fail(g, reg_err[tt] or "trigger not registered")
                end
            elseif content_lookup[g] then
                -- Enclave content is never a host restore grant; the
                -- CONTENT_ITEMS relock below records any that are unlocked.
                okc = okc + 1
            elseif default_unlocked_lookup[g] then
                local ok, err = locked_now[g]
                    and pcall(ts.Unlock.SetUnlockNet, g)
                    or unlock_if_locked(g)
                if ok then okc = okc + 1 else note_fail(g, err) end
            else
                okc = okc + 1
            end
        end
    end

    -- Max-ever catch-up for plain PopulationByLevel host items (covers
    -- progress made while away; survives a later population fall).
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
                    if ok then catchup_n = catchup_n + 1
                    else note_fail(row.item, "catchup_unlock:" .. tostring(err)) end
                end
            end
        end
    end

    -- SBR-63: lock again what an Enclave opened early. An item the ledger just
    -- gave back, or one whose base-game level is reached, stays open.
    do
        local early = _G.__sbr_net_early
        if type(early) == "table" and early.token == LOG_STATE.ledger_token() then
            for g in pairs(early.items) do
                if not ret_lookup[g] and not (_G.SBR_NETWORK_HOME_EARNED
                        and _G.SBR_NETWORK_HOME_EARNED(g)) then
                    local ok, err = pcall(ts.Unlock.SetRelockNet, g)
                    if not ok then note_fail(g, "network_relock:" .. tostring(err)) end
                end
            end
        end
        _G.__sbr_net_early = nil
        _G.__sbr_net_trip = nil
    end

    -- Never-unlock items are held locked for the current participant.
    for i = 1, #NEVER_UNLOCK do
        local ok, err = pcall(ts.Unlock.SetRelockNet, NEVER_UNLOCK[i])
        if not ok then note_fail(NEVER_UNLOCK[i], "never_unlock:" .. tostring(err)) end
    end
    -- SBR-30: record every content item that reads unlocked BEFORE relocking
    -- it (owner = its Enclave), so returning to that Enclave gives it back.
    LOG_STATE.ledger_take(CONTENT_ITEMS)
    for i = 1, #CONTENT_ITEMS do
        local ok, err = pcall(ts.Unlock.SetRelockNet, CONTENT_ITEMS[i])
        if not ok then note_fail(CONTENT_ITEMS[i], "content_relock:" .. tostring(err)) end
    end

    pcall(watch_write, watch_ctx, "restore:post", nil, nil, watch_pairs)

    -- Latch the marker only when every item succeeded, no write failed, and
    -- no returned line is still waiting for its late Net write (bounded by
    -- 5 retries, then give up and latch so the 2 s re-fire cannot loop).
    if okc + never_skipped == #ITEMS and #fails == 0
            and (pending_n == 0 or (ret_tries or 0) >= 5) then
        local now = marker_now()
        if now then marker_write(MARKER, SIG, now) end
    end

    transfering_tag = watch_transfering_tag()

    if not pure_verify then
        local restore_extra = {
            "catchup=" .. tostring(catchup_n),
            "skipped=" .. tostring(never_skipped),
            "path=" .. via_path,
            "reason=" .. via_path,
            transfering_tag,
        }
        pcall(gate_log, sid, "restore", via_path, "absent", #ITEMS, okc,
            restore_extra)
    end
    end
LOG_STATE.restore_body = restore_decision_body
end
do
    local _p = _G.__sbr_native_probe
    if _p then
        _p.restore = function(via)
            if type(LOG_STATE.reset_event_state) == "function" then
                pcall(LOG_STATE.reset_event_state)
            end
            LOG_STATE.restore_body(via or "event")
        end
    end
end


local PULSE = LOG_STATE.state_path("pulse")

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
    local f = io_open_any(PULSE, "r")
    if f then
        local rok, data = pcall(function() return f:read("*a") end)
        pcall(function() f:close() end)
        if rok and type(data) == "string" then
            last = tonumber(data:match("^%s*(%-?%d+)"))
            local _ptrip = tonumber(((data:match("|%-?%d+") or ""):gsub("%D","")))
            if _ptrip and (LOG_STATE.trip or 0) < _ptrip then
                LOG_STATE.trip = _ptrip
            end
        end
    end
    local fresh = (last == nil) or (now < last) or ((now - last) > PULSE_GAP)
    if LOG_STATE.no_write then return fresh end
    pcall(function()
        local out = io.open(PULSE, "w")
        if out then
            out:write(tostring(now) .. "|" .. tostring(LOG_STATE.trip or 0) .. "\n")
            out:close()
        end
    end)
    return fresh
end

local function apply_entry(via_override)
LOG_STATE.ledger_stats = { taken = 0, returned = 0 }
saveid_memory = nil
saveid_verified = nil
LOG_STATE.ledger_token_cached = nil
local via_path = (via_override == "event") and "event" or "timer"
-- Pulse every run, including outside runs that return below: the gap tells
-- the next entry whether this process has been ticking outside (arrived
-- from outside) or is fresh (loaded directly inside).
local pulse_new = pulse_new_process()
if pulse_new then _G.__sbr_reseed_done = nil end
LOG_STATE.entry_t0 = os.clock()
local sid, sid_num = session_guid()
LOG_STATE.publish_state()
if not sid_num then return end

-- Runtime scan gate: if scan3 has not finished, lock nothing and log it.
-- Never fall back to an old baked list.
local scan_rt = _G.SBR_RT and _G.SBR_RT.get()
if not scan_rt then
    if type(LOG_STATE.scan_wait_log) == "function" then
        pcall(LOG_STATE.scan_wait_log, "apply")
    end
    pcall(gate_log, sid, "apply", "scan_not_ready", "none", 0, 0, {
        "reason=scan3_not_finished",
    })
    return
end
if type(LOG_STATE.scan_wait_clear) == "function" then
    pcall(LOG_STATE.scan_wait_clear)
end
local ITEMS = scan_rt.items
local hide_items = _G.SBR_RT.hide(sid_num)

-- Host guard (token belt): outside every registered Enclave apply
-- does nothing (restore owns hosts). Inside, relock additionally
-- requires the entered-token below — never session_guid() alone.
if not hide_items then
    local _hg_tok_sess = LOG_STATE.token_read()
    LOG_STATE.token_clear()
    -- Marker housekeeping moved to the host heartbeat: a host pass
    -- invalidates the Enclave apply marker even when no restore runs
    -- (the retired restore trigger used to clear it on every host arrival).
    marker_remove(APPLY_MARKER)
    -- Keep the always-unlocked set unlocked on every host tick. A third-party
    -- SessionEnter trigger can relock one of these after the restore pass
    -- (for example AncientShores' Session Lock Controller(Old World) (2001200902)
    -- locks Paved Street (1010035) when entering Old World (180023)), and a
    -- latched marker stops the restore from running again until the next
    -- arrival. ALWAYS_UNLOCKED is vanilla plus Streets Unified data only.
    LOG_STATE.unlock_always()
    -- Heartbeat backup (2026-12-15 owner decision): the event callback is
    -- the primary restore path and the old per-host restore triggers are
    -- retired. This timer apply still fires in every session and is proven
    -- alive, so in a HOST session it runs the one shared restore routine
    -- itself, logging via=heartbeat. Both modes use the same routine:
    -- creative mode takes its creative branch.
    if sid_num ~= 180039 then
        local _cok, _is_creative = pcall(function()
            return ts.GameSetup.GetIsCreativeMode()
        end)
        local _sig = "sbr_restore|" .. tostring(#ITEMS) .. "|"
            .. participant_key()
        if _cok and _is_creative == true then
            local _csig = "sbr_restore_creative|" .. tostring(#ITEMS)
                .. "|" .. participant_key()
            if not marker_valid(MARKER_CREATIVE, _csig, MARKER_AGE) then
                LOG_STATE.restore_body("heartbeat")
                return
            end
        else
            if not marker_valid(MARKER, _sig, MARKER_AGE) then
                -- SBR-30: the heartbeat restores when the hide set is in
                -- effect (sentinels locked) or when this save's ledger still
                -- carries a host-owned line (pending return or unreturned).
                local _hide_in_effect = not sentinel_unlocked(_hg_tok_sess)
                local _ledger_host = false
                if not _hide_in_effect then
                    _ledger_host = LOG_STATE.ledger_has_owner("host")
                end
                if _hide_in_effect or _ledger_host then
                    LOG_STATE.restore_body("heartbeat")
                    return
                end
            end
        end
    end
    pcall(gate_log, sid, "apply", "host_guard", "absent", 0, 0, {
        "reason=not_enclave",
    })
    return
end
-- (seeded again after the trip increment below)

local enclave_tables = scan_rt.enclaves or sbr_enclaves_now()
local progression_items = (enclave_tables.progression or {})[sid_num]
local forced_items = (enclave_tables.forced or {})[sid_num]
local always_items = (enclave_tables.always or {})[sid_num]
local tier_items = (enclave_tables.tier_goods or {})[sid_num]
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

-- Runtime self-check: an Enclave with no hide set is not applied. The Enclave
-- file itself is validated by scanner.lua before it is published, so no item
-- counts are expected here. Log one BAD-FRAGMENT line (the 60 s dedupe
-- collapses repeats) and take no lock or unlock action.
local hide_count = hide_items and #hide_items or 0
if hide_count == 0 then
    pcall(gate_log, sid, "BAD-FRAGMENT", "selfcheck", "none", total, 0, {
        "hide=" .. tostring(hide_count),
        "progression=" .. tostring(progression_count),
        "always=" .. tostring(always_count),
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
-- Creative skips this per-pass verify; its ID is minted or read through
-- ledger_token, before any ledger use.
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
-- and the ts dump all run after the ledger record and the hide relock
-- below, so a probe error can never block the core. Each is pcall'd
-- and its done-flags are set before the call.
local _, watch_entry = pcall(watch_apply, sid_num, mode)
-- A marker from another Enclave/state is stale for this entry state; clear it
-- so returning A -> B -> A never sees A's old marker and skips its unlock.
if not marker_valid(APPLY_MARKER, sig, MARKER_AGE) then
    marker_remove(APPLY_MARKER)
end
-- Trip counter (req 8): AFTER the watch hook and the stale-clear,
-- no valid apply marker means a new Enclave entry — count it
-- (re-fires do not recount), then REWRITE the pulse with the new
-- count. Stored in LOG_STATE (no new main-chunk local: apply is at
-- the 200-local limit). Restore reads the same counter.
-- Proof of presence (replaces the old sbr_entered trigger token mint):
-- the OnSessionEnter callback is the primary proof (inside it the script
-- session IS the entered session). The timer backup may mint only on a
-- fresh process/direct load (pulse_new), after an event callback error
-- (P.failed), or when peer0 agrees with the read session; if peer0
-- disagrees (a sustained lying read) no entry work or relock runs. If the
-- peer API is unavailable (offline harness), the bootstrap is allowed.
local _presence_ok = false
local _presence_src = "none"
if via_path == "event" then
    _presence_ok = true _presence_src = "event"
else
    local _P = _G.__sbr_native_probe
    if _P and _P.failed then
        _presence_ok = true _presence_src = "event_error" _P.failed = false
    else
        local _pok, _peer = pcall(function()
            return ts.MetaGameManager.GetActiveSessionGUIDOfPeerInt(0)
        end)
        if _pok then
            if tonumber(_peer) == sid_num then
                _presence_ok = true _presence_src = "peer"
            end
        else
            _presence_ok = true _presence_src = "peer_unavailable"
        end
    end
    -- Direct load inside an Enclave (no arrival event): the hide set is
    -- already applied in the save, so every sentinel reads locked.
    if not _presence_ok and pulse_new and not sentinel_unlocked(sid_num) then
        _presence_ok = true _presence_src = "bootstrap_direct"
    end
end
LOG_STATE.tok_sess, LOG_STATE.tok_trip = LOG_STATE.token_read()
do
    local _pf2 = io_open_any(PULSE, "r")
    if _pf2 then
        local _ok2, _d2 = pcall(function() return _pf2:read("*a") end)
        pcall(function() _pf2:close() end)
        if _ok2 and type(_d2) == "string" then
            local _pt2 = tonumber(_d2:match("|%-?%d+"))
            if _pt2 and _pt2 > (LOG_STATE.trip or 0) then
                LOG_STATE.trip = _pt2
            end
        end
    end
end
if not (mode == "normal" and marker_valid(APPLY_MARKER, sig, MARKER_AGE)) then
    if not (LOG_STATE.tok_sess ~= nil and LOG_STATE.tok_sess == sid_num
            and LOG_STATE.tok_trip ~= nil and LOG_STATE.tok_trip == (LOG_STATE.trip or 0)
            and (LOG_STATE.trip or 0) > 0) then
        LOG_STATE.trip = (LOG_STATE.trip or 0) + 1
    end
    if not LOG_STATE.no_write then
        local _tnow = marker_now()
        if _tnow then
            pcall(function()
                local out = io.open(PULSE, "w")
                if out then
                    out:write(tostring(_tnow) .. "|" .. tostring(LOG_STATE.trip or 0) .. "\n")
                    out:close()
                end
            end)
        end
    end
end
local _confirmed = (LOG_STATE.tok_sess ~= nil
    and LOG_STATE.tok_sess == sid_num
    and LOG_STATE.tok_trip ~= nil
    and LOG_STATE.tok_trip == (LOG_STATE.trip or 0)) or false
if hide_items and _presence_ok and not _confirmed then
    LOG_STATE.token_write(sid_num)
    LOG_STATE.tok_sess = sid_num
    LOG_STATE.tok_trip = LOG_STATE.trip or 0
    _confirmed = true
end
LOG_STATE.session_confirm[sid_num] = _confirmed
if hide_items and not _confirmed then
    pcall(gate_log, sid, "apply", "host_guard", "absent", total, 0, {
        "reason=session_unconfirmed",
        "token=" .. tostring(LOG_STATE.tok_sess) .. "/" .. tostring(LOG_STATE.tok_trip),
    })
    return
end
local transfering_tag = "transfering=deferred"

-- SBR-21 + SBR-30 re-hide, BEFORE the marker return: on every apply pass
-- inside the Enclave, record and relock watch-list items a third-party
-- trigger unlocked during the stay (read first, ledger write, relock).
-- When the apply marker is valid this pass is a re-fire, not an arrival --
-- the marker return below skips the work.
local apply_already = (mode == "normal"
    and marker_valid(APPLY_MARKER, sig, MARKER_AGE))
if mode == "normal" and not apply_already
        and not (saveid_memory and saveid_verified == 1) then
    -- Mint/read the save ID before the ledger key is used (ledger_token
    -- also mints or reads it in every mode before any ledger use).
    saveid_ensure()
end

-- SBR-63: shared Network items (paved road, quay, railway, canal). They are in
-- no hide set. Each pass sets every one to what this Enclave's file says, so an
-- item opens as soon as its level is reached. On the first pass of a trip that
-- started at home, an item that reads unlocked is the player's own and goes
-- into the ledger, which gives it back on return. An item this Enclave opens
-- early is remembered in __sbr_net_early, and the restore locks it again.
LOG_STATE.network_pass = function()
    local key = tostring(sid_num) .. "|" .. tostring(LOG_STATE.trip or 0)
    -- From home: a host tab that is always open there still reads unlocked. In a
    -- save made inside an Enclave, or coming from another one, all are locked.
    local from_home = false
    if _G.__sbr_net_trip ~= key then
        local open_at_home = _G.SBR_RT.default_unlocked() or {}
        for i = 1, #hide_items do
            if open_at_home[hide_items[i]] then
                local ok, v = pcall(function() return ts.Unlock.GetIsUnlocked(hide_items[i]) end)
                if ok and (v == true or v == 1) then from_home = true break end
            end
        end
    end
    _G.__sbr_net_trip = key
    local token = LOG_STATE.ledger_token()
    local early = _G.__sbr_net_early
    if type(early) ~= "table" or early.token ~= token then
        early = { token = token, items = {} }
        _G.__sbr_net_early = early
    end
    local home, writes = {}, {}
    for _, row in ipairs((enclave_tables.network or {})[sid_num] or {}) do
        local g = row.item
        local ok, v = pcall(function() return ts.Unlock.GetIsUnlocked(g) end)
        if ok then
            local open = v == true or v == 1
            if open and from_home then home[#home + 1] = g end
            local want = row.count >= 0 and (mode == "creative" or row.count == 0
                or (_G.SBR_NETWORK_REACHED and _G.SBR_NETWORK_REACHED(row.level, row.count)))
            if want and not (open and from_home) then early.items[g] = true end
            if want and not open then writes[#writes + 1] = { ts.Unlock.SetUnlockNet, g }
            elseif open and not want then writes[#writes + 1] = { ts.Unlock.SetRelockNet, g } end
        end
    end
    if #home > 0 then LOG_STATE.ledger_add(home) end
    for i = 1, #writes do
        local ok, err = pcall(writes[i][1], writes[i][2])
        if not ok then note_probe(writes[i][2], "network:" .. tostring(err)) end
    end
end
if mode ~= "unknown" and LOG_STATE.session_confirm[sid_num] then
    local ok, err = pcall(LOG_STATE.network_pass)
    if not ok then note_probe("network", "pass:" .. tostring(err)) end
end

local rehide_n = 0
-- Token belt covers rehide too: a stale timer pass is a relock
-- however it is spelled. No live entered-token for this trip ->
-- no rehide relock (the pass still verify-reads above, read-only).
-- On an arrival pass the hide block below does the full read and relock, and
-- unlock writes land late, so a re-hide here would relock every item twice.
if apply_already and hide_items and LOG_STATE.session_confirm[sid_num] then
    rehide_n = rehide_pass(hide_items)
    if rehide_n > 0 then
        pcall(gate_log, sid, "apply", "rehide", "absent", total, rehide_n, {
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

-- SBR-30: give back every ledger line owned by this Enclave before today's
-- grants. A mode that could not be read defers every grant (and every
-- unlock), so it does not return lines either.
if mode ~= "unknown" then
    LOG_STATE.ledger_return(sid_num)
end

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
local apply_state = { caught = 0, csrc = "none", cmiss = 0 }
apply_state.rows = (enclave_tables.thresholds or {})[sid_num]
apply_state.rcount = apply_state.rows and #apply_state.rows or 0
apply_state.caught = 0
apply_state.csrc = "none"
-- A level no population source answered for. It must not count as success: the
-- marker stays unwritten and the next tick retries. Reported in the apply line.
apply_state.cmiss = 0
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
    -- reported in apply_state.csrc, never a crash.
    if apply_state.rows then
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
        for i = 1, #apply_state.rows do
            local row = apply_state.rows[i]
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
                if apply_state.csrc == "none" then apply_state.csrc = cached.source end
                if cached.value >= row.count then
                    local ok, err = unlock_if_locked(row.item)
                    if ok then
                        sbr_granted_now[row.item] = true
                        apply_state.caught = apply_state.caught + 1
                    else
                        note_fail(row.item, "catchup_unlock:" .. tostring(err))
                    end
                end
            elseif apply_state.csrc == "none" then
                apply_state.csrc = cached.source
            end
        end
        if apply_state.csrc == "none" then apply_state.csrc = "unavailable" end
        apply_state.cmiss = missing_levels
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

-- Relock the hide set last — ONLY with the entered-token for this
-- trip (minted on this pass's genuine entry outcome; cleared by
-- every host pass). Never on session_guid() alone.
do
    -- Relock the hide set only with this trip's confirmed token. The token
    -- is minted above from the event arrival, or by the timer bootstrap on a
    -- fresh direct load, after a callback error, or when peer0 agrees.
    local _sess, _trip = LOG_STATE.token_read()
    local _token_ok = (_sess ~= nil and _sess == sid_num
        and _trip ~= nil and _trip == (LOG_STATE.trip or 0)
        and LOG_STATE.session_confirm[sid_num] == true)
    if hide_items and _token_ok then
        -- SBR-30: read state, record every unlocked hide-set GUID in the
        -- ledger BEFORE relocking it (owner host or owning Enclave), and
        -- relock only the GUIDs that read unlocked. Repeating SetRelockNet on
        -- an already locked GUID every timer tick did nothing to the lock
        -- state but made the creative-mode apply (which never latches a
        -- marker) issue 300+ relock calls per tick against the menu UI.
        -- Once per process and trip, read before any relock: the hide set is
        -- already locked only when this trip did not start from a host, as
        -- when a save made inside the Enclave is loaded.
        local _rkey = tostring(sid_num) .. "|" .. tostring(_trip)
        local _reseed = false
        if mode ~= "unknown" and _G.__sbr_reseed_done ~= _rkey then
            _G.__sbr_reseed_done = _rkey
            _reseed = not sentinel_unlocked(sid_num)
        end
        local unlocked = {}
        for i = 1, #hide_items do
            local g = hide_items[i]
            if not (NEVER_UNLOCK_LOOKUP and NEVER_UNLOCK_LOOKUP[g])
                    and not (ALWAYS_LOOKUP and ALWAYS_LOOKUP[g])
                    and not sbr_granted_now[g] and not sbr_granted_prev[g] then
                local ok, v = pcall(function() return ts.Unlock.GetIsUnlocked(g) end)
                if ok and (v == true or v == 1) then
                    unlocked[#unlocked + 1] = g
                end
            end
        end
        if #unlocked > 0 then
            LOG_STATE.ledger_add(unlocked)
            for i = 1, #unlocked do
                local ok, err = pcall(ts.Unlock.SetRelockNet, unlocked[i])
                if not ok then note_fail(unlocked[i], err) end
            end
        end
        local _reseeded = _reseed and LOG_STATE.ledger_reseed(hide_items) or 0
        -- This pass was a full read, so the 60 s full re-hide starts from
        -- here; its unlock writes have not landed yet.
        if mode == "normal" then
            rehide_due(LOG_STATE.state_path("rehide_full_stamp"), 0)
            rehide_due(LOG_STATE.state_path("rehide_watch_stamp"), 0)
        end
        -- SBR-26: measure the pass. Log only; decides nothing. One line per
        -- arrival, then at most 3 timer lines per trip: in creative mode some
        -- hide items read unlocked again every few seconds (SBR-57), and
        -- SBR.log has no size cap. The timer lines name those items.
        local _cost = _G.__sbr_cost
        if type(_cost) ~= "table" or _cost.key ~= _rkey then
            _cost = { key = _rkey, n = 0 }
            _G.__sbr_cost = _cost
        end
        local _timer_hid = via_path ~= "event" and #unlocked > 0
        if via_path == "event" or _reseeded > 0
                or (_timer_hid and _cost.n < 3) then
            local _names = ""
            if _timer_hid then
                _cost.n = _cost.n + 1
                _names = " | guids=" .. table.concat(unlocked, ",", 1,
                    math.min(#unlocked, 40))
            end
            LOG_STATE.log_write(log_stamp() .. " | " .. IDENT
                .. " | entry_cost | session=" .. tostring(sid_num)
                .. " | via=" .. via_path .. " | trip=" .. tostring(_trip)
                .. " | ms=" .. string.format("%.0f",
                    (os.clock() - LOG_STATE.entry_t0) * 1000)
                .. " | hide=" .. tostring(#hide_items)
                .. " | relocked=" .. tostring(#unlocked)
                .. " | reseeded=" .. tostring(_reseeded) .. _names)
        end
    elseif hide_items then
        pcall(gate_log, sid, "apply", "host_guard", "absent", total, 0, {
            "reason=session_unconfirmed",
            "token=" .. tostring(_sess) .. "/" .. tostring(_trip),
        })
    end
end

-- Diagnostics, after capture and relock (addendum §7.3): dump, watch
-- post-block, travelling read. Each pcall'd; dump sets its flag first.
pcall(ts_dump_probe)
pcall(watch_write, watch_entry, "apply:post")
transfering_tag = watch_transfering_tag()

-- Write the marker only in normal mode, and only when every item is resolved:
-- unlocked (okc) or deliberately left locked because it has no trigger
-- (no_trigger). Any other CORE failure leaves #fails above no_trigger, and a
-- level no population source answered for leaves apply_state.cmiss above zero;
-- either way a partial apply is retried on the next fire instead of being
-- latched. HARD RULE (brief fix 2): #fails holds CORE unlock/relock/registry
-- failures only; ledger/archive/index/tries/log/marker-file/fingerprint
-- housekeeping is note= and can never hold this latch. Pinned by
-- test_marker_latch_depends_only_on_unlock_and_relock.
-- Creative and unknown modes never write it, because their apply must run
-- again on every re-fire.
if mode == "normal" and apply_state.cmiss == 0
        and okc + no_trigger == total and #fails == no_trigger then
    local now = marker_now()
    if now then marker_write(APPLY_MARKER, sig, now) end
end

pcall(gate_log, sid, "apply", via_path, marker_before and "present" or "absent", total, okc, {
    "saveid=" .. saveid_hex(),
    "verified=" .. tostring(saveid_verified or 0),
    "progression=" .. tostring(progression_count),
    "forced=" .. tostring(forced_count),
    "always=" .. tostring(always_count),
    "tier=" .. tostring(tier_count),
    "left_locked=" .. tostring(no_trigger),
    "catchup=" .. tostring(apply_state.caught) .. "/" .. tostring(apply_state.rcount),
    "catchup_src=" .. apply_state.csrc,
    "catchup_missing=" .. tostring(apply_state.cmiss),
    "pulse=" .. (pulse_new and "new" or "seen"),
    "participant=" .. participant_label(),
    "creative=" .. creative_log,
    "deferred=" .. tostring(deferred or "none"),
    transfering_tag,
})
end

LOG_STATE.apply_entry = apply_entry
do
    local _p = _G.__sbr_native_probe
    if _p then
        _p.enter = function(via)
            if type(LOG_STATE.reset_event_state) == "function" then
                pcall(LOG_STATE.reset_event_state)
            end
            apply_entry(via or "event")
        end
    end
end
-- Timer trigger: bootstrap (register the listener) and backup entry/restore.
-- Called at the end of the chunk, after SBR_SCAN3 has populated the runtime
-- scan result, so the first lock already reads scan3's sets.


apply_entry("timer")
