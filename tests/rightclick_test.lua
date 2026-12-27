-- Offline test for the SBR 1.0.3 quick_menus module right-click logic
-- (Source/data/script/quick_menus.lua).
-- Run from the repository root: lua5.4 tests/rightclick_test.lua
-- Uses a stubbed ts (no game), the existing tests/ folder for SBR2_ log
-- files (removed at the end) and a controlled clock.

local SRC = "Source/data/script/quick_menus.lua"
local SBR_SRC = "Source/data/script/sbr.lua"
local LOGDIR = "tests"

local failures = 0
local function check(cond, msg)
    if cond then
        print("ok   " .. msg)
    else
        failures = failures + 1
        print("FAIL " .. msg)
    end
end

local function clean_dir()
    os.remove(LOGDIR .. "/SBR2_log.txt")
    os.remove(LOGDIR .. "/SBR2_rightclick.txt")
end

local function file_exists(path)
    local f = io.open(path, "r")
    if f then f:close(); return true end
    return false
end

local function file_text(path)
    local f = io.open(path, "r")
    if not f then return nil end
    local s = f:read("*a")
    f:close()
    return s
end

local function rc_logs()
    local out = {}
    local f = io.open(LOGDIR .. "/SBR2_log.txt", "r")
    if not f then return out end
    for line in f:lines() do
        if line:find("| rightclick |", 1, true) then out[#out + 1] = line end
    end
    f:close()
    return out
end

-- Fake clock (os.time is controlled; os.date and os.clock stay real).
local fake_now = 1000
os.time = function() return fake_now end

-- Count every io.open so an unchanged tick can be checked for file access.
local total_io = 0
local real_open = io.open
io.open = function(path, mode)
    total_io = total_io + 1
    return real_open(path, mode)
end

local state
local current_sid = nil
local encl
local ts

local function reset_globals()
    local names = {}
    for k in pairs(_G) do
        if type(k) == "string" and (k:find("^SBR2_") or k == "SBR_RUNTIME_SCAN") then
            names[#names + 1] = k
        end
    end
    for _, k in ipairs(names) do _G[k] = nil end
    _G.SBR2_LOG_STATE = { dir = LOGDIR, alt = nil, no_write = false }
end

local function make_encl(with_unlock)
    return {
        by_session = { [111] = { name = "Alpha" }, [222] = { name = "Beta" } },
        session_ids = { 111, 222 },
        always = with_unlock and { [111] = { 999 } } or {},
        forced = {},
        thresholds = {},
        flags = {},
        network = {},
        content = {},
        lockable = {},
        removed = {},
    }
end

local function setup(player_value, with_unlock, fail_set_before, scan_ready)
    state = {
        value = player_value,
        get = 0,
        set = 0,
        set_values = {},
        drop_sets = 0,
        fail_set = fail_set_before == true,
        unlock_set_calls = 0,
    }
    ts = {
        Options = {
            GetRightclickMenuEnabled = function()
                state.get = state.get + 1
                return state.value
            end,
            SetRightclickMenuEnabled = function(v)
                state.set = state.set + 1
                state.set_values[#state.set_values + 1] = v
                if state.fail_set then error("stub option failure") end
                if state.drop_sets > 0 then
                    state.drop_sets = state.drop_sets - 1
                    return
                end
                state.value = v
            end,
        },
        Participants = {
            GetGetCurrentParticipantID = function() return 1 end,
        },
        GameSetup = {
            GetIsCreativeMode = function() return false end,
        },
        Unlock = {
            GetIsUnlocked = function() return false end,
            SetUnlockNet = function()
                state.unlock_set_calls = state.unlock_set_calls + 1
            end,
            SetRelockNet = function() end,
        },
        Economy = {},
    }
    _G.ts = ts
    _G.session = {
        getSessionGUID = function() return current_sid end,
    }
    encl = make_encl(with_unlock)
    reset_globals()
    if scan_ready ~= false then
        _G.SBR_RUNTIME_SCAN = { ready = true, token = 1, enclaves = encl }
    end
    dofile(SRC)
    return _G["SBR2_QUICK_MENUS_1.0.3"].tick
end

local function fresh_everything() clean_dir() end

-- 1. Enter an Enclave: remembered once, turned off, then unchanged ticks do
--    no file access and no option write; leaving restores and forgets.
print("-- scenario 1: enter, unchanged tick, leave")
fresh_everything()
current_sid = 111
fake_now = 1000
local tick = setup(true)
check(state.value == false, "wheel is off after entering Enclave")
check(file_text(LOGDIR .. "/SBR2_rightclick.txt") == "1\n",
    "player's original 1 is remembered in SBR2_rightclick.txt")
check(#rc_logs() == 2, "remember and off logged once each")
check(rc_logs()[1]:find("| remember | value=1", 1, true) ~= nil, "remember log line")
check(rc_logs()[2]:find("| off |", 1, true) ~= nil, "off log line")

local set_before = state.set
local logs_before = #rc_logs()
total_io = 0
tick()
check(state.set == set_before, "unchanged tick makes no option write")
check(total_io == 0, "unchanged tick does no file access")
check(#rc_logs() == logs_before, "unchanged tick logs nothing")
check(state.value == false, "wheel stays off inside Enclave")

current_sid = 230      -- vanilla region outside
tick()
check(state.value == true, "wheel restored when leaving the Enclave")
check(file_text(LOGDIR .. "/SBR2_rightclick.txt") == "1\n",
    "remembered value kept until the restore is confirmed")
local restore_logs = 0
for _, l in ipairs(rc_logs()) do
    if l:find("| restore | value=1", 1, true) then restore_logs = restore_logs + 1 end
end
check(restore_logs == 1, "restore logged once")

fake_now = 1004
tick()
check(file_exists(LOGDIR .. "/SBR2_rightclick.txt"),
    "remembered file still kept before 5 s confirms the restore")
fake_now = 1006
tick()
check(not file_exists(LOGDIR .. "/SBR2_rightclick.txt"),
    "remembered file removed after the restore held 5 s")
total_io = 0
tick()
check(total_io == 0, "outside after restore does no file access on unchanged tick")

-- 2. Enclave to Enclave: stays off, original saved value untouched.
print("-- scenario 2: Enclave to Enclave")
fresh_everything()
current_sid = 111
fake_now = 2000
tick = setup(true)
check(state.value == false and file_text(LOGDIR .. "/SBR2_rightclick.txt") == "1\n",
    "first Enclave turns wheel off and remembers 1")
local set_mid = state.set
local logs_mid = #rc_logs()
current_sid = 222
tick()
check(state.value == false, "wheel stays off in the second Enclave")
check(file_text(LOGDIR .. "/SBR2_rightclick.txt") == "1\n",
    "remembered 1 not overwritten by SBR's off")
check(#rc_logs() == logs_mid, "no remember/off/restore log on Enclave switch")
check(state.set == set_mid, "no extra option write on Enclave switch")

-- 3. Quit inside an Enclave, start outside on the world map (no session).
print("-- scenario 3: quit inside Enclave, start outside on world map")
fresh_everything()
current_sid = 111
fake_now = 3000
tick = setup(true)
check(state.value == false and file_exists(LOGDIR .. "/SBR2_rightclick.txt"),
    "quit inside Enclave leaves wheel off and value remembered")
-- Fresh process: keep the option off and the state file, reset all in-memory state.
current_sid = nil   -- world map: session.getSessionGUID returns nil
local value_after_quit = state.value
tick = setup(value_after_quit)
check(state.value == true, "wheel restored on world map after restart")
local restore_after_restart = false
for _, l in ipairs(rc_logs()) do
    if l:find("| restore | value=1", 1, true) then restore_after_restart = true end
end
check(restore_after_restart, "restore after restart logged")
fake_now = 3006
tick()
check(not file_exists(LOGDIR .. "/SBR2_rightclick.txt"),
    "remembered file removed after restart restore held 5 s")

-- 4. Player had the wheel off already.
print("-- scenario 4: player had it off already")
fresh_everything()
current_sid = 111
fake_now = 4000
tick = setup(false)
check(state.value == false, "wheel stays off inside Enclave")
check(file_text(LOGDIR .. "/SBR2_rightclick.txt") == "0\n",
    "original 0 is remembered")
check(state.set == 0, "no option write when already off")
current_sid = 230
tick()
check(state.value == false, "still off outside the Enclave")
check(state.set == 0, "no restore write when the original was off")
fake_now = 4006
tick()
check(not file_exists(LOGDIR .. "/SBR2_rightclick.txt"),
    "remembered 0 forgotten after restore check")
check(state.set == 0, "no option write in the whole off-original case")

-- 5. Restore that does not stick the first time.
print("-- scenario 5: restore does not stick first time")
fresh_everything()
current_sid = 111
fake_now = 5000
tick = setup(true)
check(state.value == false, "wheel off inside Enclave")
current_sid = 230
state.drop_sets = 1
tick()
check(state.value == false, "first restore attempt did not stick")
local premature = 0
for _, l in ipairs(rc_logs()) do
    if l:find("| restore |", 1, true) then premature = premature + 1 end
end
check(premature == 0, "no restore logged while value did not stick")
check(file_exists(LOGDIR .. "/SBR2_rightclick.txt"),
    "remembered value kept while restore did not stick")
fake_now = 5001
tick()
check(state.value == true, "second restore attempt stuck")
local restore_retry_logs = 0
for _, l in ipairs(rc_logs()) do
    if l:find("| restore | value=1", 1, true) then restore_retry_logs = restore_retry_logs + 1 end
end
check(restore_retry_logs == 1, "restore logged once when it stuck")
fake_now = 5007
tick()
check(not file_exists(LOGDIR .. "/SBR2_rightclick.txt"),
    "remembered value dropped only after the stuck restore held 5 s")

-- 6. Scan not ready: the module does nothing and tries again next tick.
print("-- scenario 6: scan not ready, then ready")
fresh_everything()
current_sid = 111
fake_now = 6000
tick = setup(true, false, false, false)
check(state.get == 0 and state.set == 0, "no option read or write before scan ready")
check(state.value == true, "player option untouched before scan ready")
_G.SBR_RUNTIME_SCAN = { ready = true, token = 1, enclaves = encl }
tick()
check(state.value == false, "next tick after scan ready turns wheel off")
check(file_text(LOGDIR .. "/SBR2_rightclick.txt") == "1\n",
    "value remembered once scan is ready")

-- 7. A failed option call in the module does not stop the unlock code, and
--    the module works without sbr.lua loaded (separate scripts, no order).
print("-- scenario 7: module failure does not stop sbr.lua unlocks")
fresh_everything()
current_sid = 111
fake_now = 7000
tick = setup(true, true, true)
check(file_text(LOGDIR .. "/SBR2_rightclick.txt") == "1\n",
    "player value remembered even when option set failed")
check(state.value == true, "option left at player value when set failed")
reset_globals()
_G.SBR2_LOG_STATE = { dir = LOGDIR, alt = nil, no_write = false }
_G.SBR_RUNTIME_SCAN = { ready = true, token = 1, enclaves = encl }
dofile(SBR_SRC)
check(state.unlock_set_calls > 0, "sbr.lua unlock code still ran after module option failure")

clean_dir()
if failures == 0 then
    print("ALL PASS")
    os.exit(0)
else
    print(failures .. " FAILURE(S)")
    os.exit(1)
end
