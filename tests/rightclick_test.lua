-- Offline test for the SBR 1.0.5 quick_menus module right-click logic
-- (Source/data/sbr/scripts/quick_menus.lua).
-- Run from the repository root: lua5.4 tests/rightclick_test.lua
-- Uses a stubbed ts (no game), the existing tests/ folder for SBR2_ log
-- files (removed at the end) and a controlled clock.

local SRC = "Source/data/sbr/scripts/quick_menus.lua"
local SBR_SRC = "Source/data/sbr/scripts/sbr.lua"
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
        unlocked = {},
        unlock_calls = {},
        relock_calls = {},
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
            GetIsUnlocked = function(g) return state.unlocked[g] == true end,
            SetUnlockNet = function(g)
                state.unlock_set_calls = state.unlock_set_calls + 1
                state.unlock_calls[#state.unlock_calls + 1] = g
                state.unlocked[g] = true
            end,
            SetRelockNet = function(g)
                state.relock_calls[#state.relock_calls + 1] = g
                state.unlocked[g] = false
            end,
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
    return _G["SBR2_QUICK_MENUS_1.0.5"].tick
end

local function fresh_everything() clean_dir() end

local function apply_logs()
    local out = {}
    local f = io.open(LOGDIR .. "/SBR2_log.txt", "r")
    if not f then return out end
    for line in f:lines() do
        if line:find("| apply |", 1, true) then out[#out + 1] = line end
    end
    f:close()
    return out
end

local function contains(list, value)
    for _, v in ipairs(list) do
        if v == value then return true end
    end
    return false
end

-- Enclave 1 (session 111): 2001229001 is a grey preview item (locked),
-- 2001229002 is unlocked; 1010196 is a base-game good in tier_good.
-- Enclave 2 (session 222, current): 2001229003 is its own locked item,
-- 2001229004 its start item. Shared Network items 2001229801 (start) and
-- 2001229807 (never).
local function make_sbr_encl()
    return {
        by_session = {
            [111] = { name = "Alpha", tiers = {} },
            [222] = { name = "Beta", tiers = {} },
        },
        session_ids = { 111, 222 },
        always = { [111] = {}, [222] = { 2001229004 } },
        forced = { [111] = {}, [222] = {} },
        thresholds = { [111] = {}, [222] = {} },
        flags = { [111] = {}, [222] = {} },
        network = {
            [111] = {},
            [222] = {
                { item = 2001229801, level = 0, count = 0 },
                { item = 2001229807, level = 0, count = -1 },
            },
        },
        content = {
            [111] = { 1010196, 2001229001, 2001229002 },
            [222] = { 2001229003, 2001229004 },
        },
        -- 111 uses the fallback lockable_of() path, so the base-game
        -- tier_good item 1010196 is excluded by never_lock.
        lockable = {
            [222] = { 2001229003, 2001229004 },
        },
        never_lock = {
            [111] = { [1010196] = true },
            [222] = {},
        },
        removed = { [111] = {}, [222] = {} },
    }
end

local function setup_sbr(encl_table, unlocked_map, sid)
    state = {
        value = true, get = 0, set = 0, set_values = {}, drop_sets = 0,
        fail_set = false, unlock_set_calls = 0,
        unlocked = {}, unlock_calls = {}, relock_calls = {},
    }
    for g, v in pairs(unlocked_map or {}) do state.unlocked[g] = v end
    ts = {
        Options = {
            GetRightclickMenuEnabled = function() return true end,
            SetRightclickMenuEnabled = function() end,
        },
        Participants = { GetGetCurrentParticipantID = function() return 1 end },
        GameSetup = { GetIsCreativeMode = function() return false end },
        Unlock = {
            GetIsUnlocked = function(g) return state.unlocked[g] == true end,
            SetUnlockNet = function(g)
                state.unlock_set_calls = state.unlock_set_calls + 1
                state.unlock_calls[#state.unlock_calls + 1] = g
                state.unlocked[g] = true
            end,
            SetRelockNet = function(g)
                state.relock_calls[#state.relock_calls + 1] = g
                state.unlocked[g] = false
            end,
        },
        Economy = {},
    }
    _G.ts = ts
    current_sid = sid
    _G.session = { getSessionGUID = function() return current_sid end }
    encl = encl_table
    reset_globals()
    _G.SBR_RUNTIME_SCAN = { ready = true, token = 1, enclaves = encl }
    dofile(SBR_SRC)
    return _G["SBR2_CORE_1.0.5"].tick
end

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

-- 8. sbr.lua: grey preview of Enclave 1 relocked in Enclave 2; current
--    Enclave's own items, base-game/tier_good and shared Network untouched.
print("-- scenario 8: grey item of Enclave 1 relocked in Enclave 2")
fresh_everything()
fake_now = 8000
local sbr_tick = setup_sbr(make_sbr_encl(), {
    [2001229001] = false, -- grey preview item (locked, still visible)
    [2001229002] = true,  -- earned item of Enclave 1
    [2001229003] = false, -- current Enclave's own locked item
    [2001229004] = false, -- current Enclave's start item
}, 222)
check(contains(state.relock_calls, 2001229001), "grey item of Enclave 1 relocked in Enclave 2")
check(contains(state.relock_calls, 2001229002), "unlocked item of Enclave 1 relocked in Enclave 2")
check(#state.relock_calls == 2, "only the other Enclave's lockable items relocked (cost 2)")
check(not contains(state.relock_calls, 2001229003), "current Enclave's own locked item not relocked")
check(not contains(state.relock_calls, 2001229004), "current Enclave's own start item not relocked")
check(not contains(state.relock_calls, 1010196), "base-game tier_good item not relocked")
check(not contains(state.unlock_calls, 1010196), "base-game tier_good item not unlocked")
check(not contains(state.relock_calls, 2001229807), "shared Network never item not relocked")
check(contains(state.unlock_calls, 2001229004), "current Enclave's start item unlocked")
check(contains(state.unlock_calls, 2001229801), "shared Network start item unlocked")
local logs8 = apply_logs()
check(#logs8 == 1, "one apply log line on session change")
check(logs8[1]:find("relocked_grey=1", 1, true) ~= nil, "relocked_grey=1 on session change")
check(logs8[1]:find("| locked=1", 1, true) ~= nil, "locked=1 (earned item of Enclave 1)")

-- 9. Light tick does no lock writes; a regular full pass relocks every other
--    Enclave lockable item again (cost per pass) and adds no log line.
print("-- scenario 9: light tick and regular full pass cost")
state.relock_calls = {}
state.unlock_calls = {}
fake_now = fake_now + 1
sbr_tick()
check(#state.relock_calls == 0 and #state.unlock_calls == 0, "light tick does no lock writes")
check(#apply_logs() == 1, "light tick writes no log line")
state.relock_calls = {}
state.unlock_calls = {}
fake_now = fake_now + 30
sbr_tick()
check(#state.relock_calls == 2, "full pass relocks each other-Enclave lockable item once")
check(contains(state.relock_calls, 2001229001) and contains(state.relock_calls, 2001229002),
    "full pass covers both Enclave 1 items")
check(#state.unlock_calls == 0, "full pass unlocks nothing already open")
check(#apply_logs() == 1, "full pass with only grey relocks writes no log line")

-- 10. Switch to Enclave 1: Enclave 2's items relocked, Enclave 1's own not.
print("-- scenario 10: switch to Enclave 1 relocks Enclave 2's items only")
state.relock_calls = {}
state.unlock_calls = {}
current_sid = 111
fake_now = fake_now + 1
sbr_tick()
check(contains(state.relock_calls, 2001229003), "Enclave 2's own locked item relocked as other Enclave")
check(contains(state.relock_calls, 2001229004), "Enclave 2's unlocked item relocked as other Enclave")
check(#state.relock_calls == 2, "only Enclave 2's lockable items relocked")
check(not contains(state.relock_calls, 2001229001), "Enclave 1's own locked item not relocked")
check(not contains(state.relock_calls, 2001229002), "Enclave 1's own unlocked item not relocked")
check(not contains(state.relock_calls, 1010196), "base-game item untouched on session change")
local logs10 = apply_logs()
check(#logs10 == 2, "session change adds one apply log line")
check(logs10[2]:find("relocked_grey=1", 1, true) ~= nil, "relocked_grey=1 on second session change")

clean_dir()
if failures == 0 then
    print("ALL PASS")
    os.exit(0)
else
    print(failures .. " FAILURE(S)")
    os.exit(1)
end
