-- Offline runtime tests for SBR 1.0.7: open_when_all conditions, base-game
-- levels and switches in build_signature, never_lock, open_by_trigger and
-- one error line per load. Runs scanner then sbr.lua with stubbed game calls.
-- Run from the repository root: lua5.4 tests/runtime_test.lua

local SCANNER = "Source/data/sbr/scripts/scanner.lua"
local SBR = "Source/data/sbr/scripts/sbr.lua"
local TMP = "tests/tmp_runtime"
local LOGDIR = "tests"
local LOGFILE = LOGDIR .. "/SBR2_log.txt"
local CORE = "SBR2_CORE_1.0.7"

local failures = 0
local function check(cond, msg)
    if cond then print("ok   " .. msg) else failures = failures + 1; print("FAIL " .. msg) end
end
local function mkdirs(p) os.execute('mkdir -p "' .. p .. '"') end
local function write_file(p, s) local f = assert(io.open(p, "w")); f:write(s); f:close() end
local function read_file(p) local f = io.open(p, "r"); if not f then return "" end; local s = f:read("*a"); f:close(); return s end
local function contains(list, v) for _, x in ipairs(list or {}) do if x == v then return true end end return false end

local GITEM, BITEM = 2001229110, 2001229120
local CLEVEL, CITEM = 2001229101, 2001229130
local CSW, CITEM2 = 15000099, 2001229140
local BASE_SWITCH_ITEM2 = 2001229150
local NEVER_ITEM = 2001229160
local TRIG_ITEM = 2001229180
local MOD_SWITCH = 2001229201

local mods = {
    { id = "enclave_a", session = 2001229401, enclave = [[
{"sbr_enclave_format":3,"mod_id":"enclave_a","session":2001229401,"name":"A",
 "population_levels":{"s":2001229101},
 "open_when_all":[{"needs":[{"level":"s","count":100},{"switch":2001229201}],"items":[2001229110]}]}
]] },
    { id = "enclave_b", session = 2001229402, enclave =
        '{"sbr_enclave_format":3,"mod_id":"enclave_b","session":2001229402,"name":"B","open_at_start":[2001229120]}' },
    { id = "enclave_c", session = 2001229403, enclave = [[
{"sbr_enclave_format":3,"mod_id":"enclave_c","session":2001229403,"name":"C",
 "population_levels":{"farmer":15000000},
 "open_at_population":[{"level":"farmer","count":50,"items":[2001229130]}]}
]] },
    { id = "enclave_d", session = 2001229404, enclave = [[
{"sbr_enclave_format":3,"mod_id":"enclave_d","session":2001229404,"name":"D",
 "open_by_switch":[{"switch":15000099,"items":[2001229140]}]}
]] },
    { id = "enclave_e", session = 2001229405, enclave = [[
{"sbr_enclave_format":3,"mod_id":"enclave_e","session":2001229405,"name":"E",
 "open_by_switch":[{"switch":15000099,"items":[2001229150]}]}
]] },
    { id = "enclave_f", session = 2001229406, enclave =
        '{"sbr_enclave_format":3,"mod_id":"enclave_f","session":2001229406,"name":"F","open_at_start":[2001229160]}' },
    { id = "enclave_g", session = 2001229407, enclave =
        '{"sbr_enclave_format":3,"mod_id":"enclave_g","session":2001229407,"name":"G","open_at_start":[2001229170],"never_lock":[2001229160]}' },
    { id = "enclave_i", session = 2001229408, enclave =
        '{"sbr_enclave_format":3,"mod_id":"enclave_i","session":2001229408,"name":"I","open_by_trigger":[2001229180]}' },
}

local loader_lines = { "[info] Load mods" }
for _, m in ipairs(mods) do
    local root = TMP .. "/" .. m.id
    mkdirs(root .. "/data/sbr")
    write_file(root .. "/modinfo.json", '{"ModID":"' .. m.id .. '","Version":"1.0.0"}\n')
    write_file(root .. "/data/sbr/enclave.json", m.enclave)
    loader_lines[#loader_lines + 1] = "[info] Load [Enclave] " .. m.id .. " (1, " .. m.id .. ") from " .. root
end
local LOADER = TMP .. "/mod-loader.log"
write_file(LOADER, table.concat(loader_lines, "\n") .. "\n")

local NOW = 1000
os.time = function() return NOW end
local real_getenv = os.getenv
os.getenv = function(name)
    if name == "SBR_SCAN3_LOADER_LOG" then return LOADER end
    if name == "SBR_SCAN3_OUT_DIR" then return LOGDIR end
    return real_getenv(name)
end
_G.ts = {}
_G.SBR2_SCAN_LOG_STATE = { dir = LOGDIR, no_write = false }
_G.SBR_RUNTIME_SCAN = nil
_G.SBR_SCAN3_DONE = nil
_G.SBR_SCAN3_TRIES = nil
local ok, err = xpcall(assert(loadfile(SCANNER)), debug.traceback)
os.getenv = real_getenv
check(ok and _G.SBR_RUNTIME_SCAN ~= nil, "scanner published: " .. tostring(err))
local scanlog = read_file(LOGFILE)
check(scanlog:find("accepted=8", 1, true) ~= nil, "all eight fixture Enclaves accepted")
if not ok then os.exit(1) end

-- Game stubs for sbr.lua.
local OPEN, POP, UNLOCK, RELOCK = {}, {}, {}, {}
local SID, CREATIVE = 0, false
session = { getSessionGUID = function() return SID end }
ts = {
    Unlock = {
        GetIsUnlocked = function(g) return OPEN[g] == true end,
        SetUnlockNet = function(g) UNLOCK[#UNLOCK + 1] = g; OPEN[g] = true end,
        SetRelockNet = function(g) RELOCK[#RELOCK + 1] = g; OPEN[g] = false end,
    },
    Economy = { GetMaxReachedPopulationCount = function(level) return POP[level] or 0 end },
    GameSetup = { GetIsCreativeMode = function() return CREATIVE end },
    Participants = { GetGetCurrentParticipantID = function() return 1 end },
    Options = { GetRightclickMenuEnabled = function() return true end,
        SetRightclickMenuEnabled = function() end },
    Conditions = { RegisterTriggerForCurrentParticipant = function() end },
}
event = { OnSessionEnter = {}, OnLeaveUIState = {} }
system = { start = function() end, waitForGameTimeDelta = function() end }

local function reset_sbr_state()
    for k in pairs(_G) do
        if type(k) == "string" and (k:find("^SBR2_") or k == CORE) then _G[k] = nil end
    end
    _G.SBR2_LOG_STATE = { dir = LOGDIR, no_write = false }
end
local function fresh(sid, creative, opens, pops)
    reset_sbr_state()
    SID, CREATIVE = sid, creative and true or false
    OPEN, POP, UNLOCK, RELOCK = {}, {}, {}, {}
    for g, v in pairs(opens or {}) do OPEN[g] = v end
    for l, v in pairs(pops or {}) do POP[l] = v end
    NOW = 1000
    assert(loadfile(SBR))()
end
local function next_tick(dt)
    NOW = NOW + (dt or 2)
    UNLOCK, RELOCK = {}, {}
    assert(loadfile(SBR))()
end
local function clear_open() OPEN = {} end

-- A2: open_when_all needs every condition.
fresh(2001229401, false, { [MOD_SWITCH] = false }, { [CLEVEL] = 0 })
check(not contains(UNLOCK, GITEM), "open_when_all: none met, item closed")
POP[CLEVEL] = 100
next_tick()
check(not contains(UNLOCK, GITEM), "open_when_all: only level met, item closed")
POP[CLEVEL] = 0
OPEN[MOD_SWITCH] = true
next_tick()
check(not contains(UNLOCK, GITEM), "open_when_all: only switch met, item closed")
POP[CLEVEL] = 100
next_tick()
check(contains(UNLOCK, GITEM), "open_when_all: both met, item opened")
fresh(2001229401, true, { [MOD_SWITCH] = false }, { [CLEVEL] = 0 })
check(contains(UNLOCK, GITEM), "open_when_all: creative opens the item")
-- locked in another Enclave: when in B, A's item is relocked.
fresh(2001229402, false, {}, {})
check(contains(RELOCK, GITEM), "open_when_all: item locked in other Enclaves")

-- A4: base-game level in the change comparison.
fresh(2001229403, false, {}, { [15000000] = 0 })
check(not contains(UNLOCK, CITEM), "base-game level below count: item closed")
POP[15000000] = 50
next_tick()
check(contains(UNLOCK, CITEM), "base-game level reached: signature notices and opens item")

-- A5: base-game switch in the change comparison; shared by two Enclaves.
fresh(2001229404, false, { [CSW] = false }, {})
check(not contains(UNLOCK, CITEM2), "base-game switch off: item closed")
OPEN[CSW] = true
next_tick()
check(contains(UNLOCK, CITEM2), "base-game switch on: signature notices and opens item")
fresh(2001229405, false, { [CSW] = true }, {})
check(contains(UNLOCK, BASE_SWITCH_ITEM2), "second Enclave sharing the base-game switch opens its own item")

-- S6: never_lock is never relocked, owner still opens it, creative skips it.
fresh(2001229407, false, {}, {})
check(not contains(RELOCK, NEVER_ITEM), "never_lock item of another Enclave is never relocked")
fresh(2001229406, false, {}, {})
check(contains(UNLOCK, NEVER_ITEM), "owner Enclave still opens its never_lock item in normal mode")
fresh(2001229406, true, {}, {})
local a_opens_never = contains(UNLOCK, NEVER_ITEM)
fresh(2001229407, true, {}, {})
local b_opens_never = contains(UNLOCK, NEVER_ITEM)
check(a_opens_never and not b_opens_never,
    "never_lock on B: owner A still opens its item in creative, B does not")

-- S6b: open_by_trigger is left alone inside its Enclave, locked elsewhere.
fresh(2001229408, false, {}, {})
check(not contains(UNLOCK, TRIG_ITEM), "open_by_trigger item is not opened by SBR inside its Enclave")
fresh(2001229402, false, {}, {})
check(contains(RELOCK, TRIG_ITEM), "open_by_trigger item is locked in another Enclave")
fresh(2001229408, true, {}, {})
check(contains(UNLOCK, TRIG_ITEM), "open_by_trigger item opens in creative like before")

-- S7: a repeating sbr.lua error is logged once per load.
fresh(2001229401, false, {}, { [CLEVEL] = 0 })
os.remove(LOGFILE)
_G.SBR_RUNTIME_SCAN.enclaves.thresholds = nil
for i = 1, 10 do
    NOW = NOW + 3
    _G.SBR2_SEEN_SESSION = nil
    _G.SBR2_LAST = nil
    _G.SBR2_LAST_TIER_AT = nil
    _G.SBR2_LAST_FULL_AT = nil
    assert(loadfile(SBR))()
end
local errx = read_file(LOGFILE)
local nerr = 0
for line in errx:gmatch("[^\n]+") do
    if line:find("| error |", 1, true) then nerr = nerr + 1 end
end
check(nerr == 1, "10 failing ticks log 1 error line, got " .. nerr)

-- Cleanup.
os.remove(LOGFILE)
os.remove(LOADER)
for _, m in ipairs(mods) do
    local root = TMP .. "/" .. m.id
    os.remove(root .. "/modinfo.json"); os.remove(root .. "/data/sbr/enclave.json")
    os.remove(root .. "/data/sbr"); os.remove(root .. "/data"); os.remove(root)
end
os.remove(TMP)
if failures == 0 then print("ALL PASS"); os.exit(0) else print(failures .. " FAILURE(S)"); os.exit(1) end
