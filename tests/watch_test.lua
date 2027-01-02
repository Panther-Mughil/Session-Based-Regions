-- Offline test for the SBR 1.0.7 self-repairing timers
-- (Source/data/sbr/scripts/watch.lua and beat_main/backup.lua).
-- Run from the repository root: lua5.4 tests/watch_test.lua
-- Uses stubbed ts, event, system and session; no game.

local WATCH = "Source/data/sbr/scripts/watch.lua"
local BEAT = {
    main = "Source/data/sbr/scripts/beat_main.lua",
    backup = "Source/data/sbr/scripts/beat_backup.lua",
}
local LOGDIR = "tests"
local LOGFILE = LOGDIR .. "/SBR2_log.txt"

local GUID_MAIN = 2001229997
local GUID_BACKUP = 2001229998

local failures = 0
local function check(cond, msg)
    if cond then
        print("ok   " .. msg)
    else
        failures = failures + 1
        print("FAIL " .. msg)
    end
end

local function read_file(path)
    local f = io.open(path, "r")
    if not f then return nil end
    local s = f:read("*a")
    f:close()
    return s
end

local function log_lines()
    local out = {}
    local f = io.open(LOGFILE, "r")
    if not f then return out end
    for line in f:lines() do out[#out + 1] = line end
    f:close()
    return out
end

local function log_count(pattern)
    local n = 0
    for _, line in ipairs(log_lines()) do
        if line:find(pattern, 1, true) then n = n + 1 end
    end
    return n
end

local function count_value(list, value)
    local n = 0
    for _, v in ipairs(list) do
        if v == value then n = n + 1 end
    end
    return n
end

local state

local function reset_globals()
    local names = {}
    for k in pairs(_G) do
        if type(k) == "string" and (k:find("^SBR2_")
                or k == "SBR_RUNTIME_SCAN"
                or k == "SBR_SCAN3_DONE"
                or k == "SBR_SCAN3_TRIES"
                or k == "SBR_SCAN3_ATTEMPTED") then
            names[#names + 1] = k
        end
    end
    for _, k in ipairs(names) do _G[k] = nil end
    _G.SBR2_LOG_STATE = { dir = LOGDIR, alt = nil, no_write = false }
end

local function setup(opts)
    opts = opts or {}
    reset_globals()
    os.remove(LOGFILE)
    state = {
        revive_calls = {},
        revive_fail = opts.revive_fail == true,
        core_ticks = 0,
        quick_ticks = 0,
        core_error = opts.core_error == true,
        quick_error = opts.quick_error == true,
        start_calls = 0,
        wait_calls = {},
        wait_hook = nil,
        fail_start = opts.fail_start == true,
    }
    _G.event = {
        OnSessionEnter = {},
        OnLeaveUIState = {},
    }
    _G.system = {
        start = function(fn)
            state.start_calls = state.start_calls + 1
            if state.fail_start then error("stub system.start failure") end
            fn()
        end,
        waitForGameTimeDelta = function(ms)
            state.wait_calls[#state.wait_calls + 1] = ms
            if state.wait_hook then state.wait_hook(ms) end
        end,
    }
    _G.ts = {
        Conditions = {
            RegisterTriggerForCurrentParticipant = function(guid)
                state.revive_calls[#state.revive_calls + 1] = guid
                if state.revive_fail then error("stub revive failure") end
            end,
        },
    }
    _G.session = {
        getSessionGUID = function() return 111 end,
    }
    _G["SBR2_CORE_1.0.7"] = {
        tick = function()
            state.core_ticks = state.core_ticks + 1
            if state.core_error then error("stub core tick failure") end
        end,
    }
    _G["SBR2_QUICK_MENUS_1.0.7"] = {
        tick = function()
            state.quick_ticks = state.quick_ticks + 1
            if state.quick_error then error("stub quick tick failure") end
        end,
    }
end

local function load_script(path)
    local chunk = assert(loadfile(path))
    chunk()
end

local function watch()
    load_script(WATCH)
end

local function trigger(kind)
    load_script(BEAT[kind])
    watch()
end

-- 1. Healthy run: main beats every 2000 ms and backup every 7000 ms for
--    10 simulated minutes. No revive.
print("-- scenario 1: healthy 10 minute run, no revive")
setup()
for t = 1000, 600000, 1000 do
    if t % 2000 == 0 then trigger("main") end
    if t % 7000 == 0 then trigger("backup") end
end
check(#state.revive_calls == 0, "healthy run makes no revive call")
check(log_count("timer_revive") == 0, "healthy run logs no timer_revive")
check(_G.SBR2_BEATS.main == 300, "main beat counted 300 times in 10 min")
check(_G.SBR2_BEATS.backup == 85, "backup beat counted 85 times in 10 min")

-- 2. No repair before the first beat of a healthy timer.
print("-- scenario 2: no repair before any healthy timer beat")
setup()
watch()
watch()
check(#state.revive_calls == 0, "no revive with no beats")
check(log_count("timer_revive") == 0, "no timer_revive with no beats")

-- 3. Main frozen: backup beats; main is revived and logs timer_back
--    when it beats again.
print("-- scenario 3: main frozen")
setup()
trigger("main")
for _ = 1, 4 do trigger("backup") end
check(count_value(state.revive_calls, GUID_MAIN) == 1, "main revived once")
check(count_value(state.revive_calls, GUID_BACKUP) == 0, "backup never revived")
check(log_count("timer_revive name=main try=1") == 1, "timer_revive main try=1 logged")
trigger("main")
check(log_count("timer_back name=main") == 1, "timer_back main logged when main beats")
trigger("main")
check(log_count("timer_back name=main") == 1, "timer_back logged only once")

-- 4. Backup frozen: main beats; backup is revived and logs timer_back
--    when it beats again.
print("-- scenario 4: backup frozen")
setup()
trigger("backup")
for _ = 1, 19 do trigger("main") end
check(count_value(state.revive_calls, GUID_BACKUP) == 1, "backup revived once")
check(count_value(state.revive_calls, GUID_MAIN) == 0, "main never revived")
check(log_count("timer_revive name=backup try=1") == 1, "timer_revive backup try=1 logged")
trigger("backup")
check(log_count("timer_back name=backup") == 1, "timer_back backup logged when backup beats")
trigger("backup")
check(log_count("timer_back name=backup") == 1, "timer_back backup logged only once")

-- 5. Trigger XML shape: two timer triggers, 2000 ms and 7000 ms, the same
--    script list in order, and none of the removed trigger or script names.
print("-- scenario 5: trigger XML shape")
local xml = read_file("Source/data/sbr/assets/sbr.include.xml") or ""
check(xml:find("<GUID>2001229997</GUID>", 1, true) ~= nil
    and xml:find("<GUID>2001229998</GUID>", 1, true) ~= nil,
    "both timer trigger GUIDs exist in XML")
check(xml:find("<Name>Run Enclaves</Name>", 1, true) ~= nil
    and xml:find("<Name>Run Enclaves Backup</Name>", 1, true) ~= nil,
    "both timer trigger names exist in XML")
check(xml:find("<TimeLimit>2000</TimeLimit>", 1, true) ~= nil
    and xml:find("<TimeLimit>7000</TimeLimit>", 1, true) ~= nil,
    "2000 ms and 7000 ms timers exist in XML")
check(xml:find("<ScriptFileName>data/sbr/scripts/beat_main.lua</ScriptFileName>", 1, true) ~= nil
    and xml:find("<ScriptFileName>data/sbr/scripts/beat_backup.lua</ScriptFileName>", 1, true) ~= nil,
    "main beat and backup beat scripts exist in XML")
local ok_order = true
for _, t in ipairs({
    "<GUID>2001229997</GUID>",
    "<GUID>2001229998</GUID>",
}) do
    local p = xml:find(t, 1, true)
    local prev = p
    for _, s in ipairs({
        "scanner.lua", "sbr.lua", "quick_menus.lua", "watch.lua",
    }) do
        local q = xml:find(s, prev + 1, true)
        if not q then ok_order = false else prev = q end
    end
end
check(ok_order, "both triggers run scanner, sbr, quick_menus and watch in order")
check(select(2, xml:gsub("<Template>Trigger</Template>", "")) == 2,
    "exactly two Trigger assets in sbr.include.xml")
check(select(2, xml:gsub("<ScriptFileName>", "")) == 10,
    "both triggers carry five scripts")
local assets = read_file("Source/data/config/export/main/asset/assets.xml") or ""
check(select(2, assets:gsub("<Include ", "")) == 12,
    "assets.xml keeps the twelve Includes")

-- 6. Revive fails three times, then stops.
print("-- scenario 6: revive fails three times then stops")
setup({ revive_fail = true })
for _ = 1, 25 do trigger("backup") end
check(count_value(state.revive_calls, GUID_MAIN) == 3, "main revive tried exactly 3 times")
check(log_count("timer_revive name=main try=1") == 1, "try=1 logged once")
check(log_count("timer_revive name=main try=2") == 1, "try=2 logged once")
check(log_count("timer_revive name=main try=3") == 1, "try=3 logged once")
check(log_count("timer_revive name=main try=4") == 0, "no try=4")

-- 7. Save loaded in the same process: UI state 60 left clears all state and
--    runs both ticks after 700 ms inside system.start.
print("-- scenario 7: save loaded in the same process")
setup()
for _ = 1, 4 do trigger("backup") end
_G.SBR2_LAST = { stale = true }
_G.SBR2_SEEN_SESSION = 111
_G.SBR2_LAST_TIER_AT = 1234
_G.SBR2_LAST_FULL_AT = 1234
local before_had_tries = next(_G.SBR2_TRIES) ~= nil
check(before_had_tries, "tries state existed before load")
event.OnLeaveUIState["SBR2"](59)
check(_G.SBR2_LAST ~= nil, "UI state other than 60 changes nothing")
_G.SBR2_TRIES.sentinel = 99
local main_before = count_value(state.revive_calls, GUID_MAIN)
local backup_before = count_value(state.revive_calls, GUID_BACKUP)
event.OnLeaveUIState["SBR2"](60)
check(next(_G.SBR2_BEATS) == nil, "beats cleared on load")
check(_G.SBR2_TRIES.sentinel == nil, "old tries cleared on load")
check(_G.SBR2_TRIES.main == 1 and _G.SBR2_TRIES.backup == 1,
    "one silent-repair try counted for each timer")
check(_G.SBR2_LAST == nil, "SBR2_LAST cleared on load")
check(_G.SBR2_SEEN_SESSION == nil, "SBR2_SEEN_SESSION cleared on load")
check(_G.SBR2_LAST_TIER_AT == nil, "SBR2_LAST_TIER_AT cleared on load")
check(_G.SBR2_LAST_FULL_AT == nil, "SBR2_LAST_FULL_AT cleared on load")
check(#state.wait_calls == 2 and state.wait_calls[1] == 700
    and state.wait_calls[2] == 20000,
    "waitForGameTimeDelta(700) then (20000) called once each")
check(state.start_calls == 1, "ticks ran inside system.start")
check(state.core_ticks == 1 and state.quick_ticks == 1,
    "core tick and quick menu tick ran after load")
check(count_value(state.revive_calls, GUID_MAIN) == main_before + 1,
    "both silent after load: main registered once")
check(count_value(state.revive_calls, GUID_BACKUP) == backup_before + 1,
    "both silent after load: backup registered once")
-- Events added once per process by key.
local sess_fn = event.OnSessionEnter["SBR2"]
local leave_fn = event.OnLeaveUIState["SBR2"]
watch()
watch()
check(event.OnSessionEnter["SBR2"] == sess_fn, "OnSessionEnter SBR2 registered once")
check(event.OnLeaveUIState["SBR2"] == leave_fn, "OnLeaveUIState SBR2 registered once")
local sess_keys, leave_keys = 0, 0
for _ in pairs(event.OnSessionEnter) do sess_keys = sess_keys + 1 end
for _ in pairs(event.OnLeaveUIState) do leave_keys = leave_keys + 1 end
check(sess_keys == 1 and leave_keys == 1, "one event key per map")
state.core_ticks, state.quick_ticks = 0, 0
event.OnSessionEnter["SBR2"]()
check(state.core_ticks == 1 and state.quick_ticks == 1,
    "OnSessionEnter runs core tick and quick menu tick")
-- After the load no revive before a healthy timer beats.
local revs = #state.revive_calls
watch()
check(#state.revive_calls == revs, "no revive after load before a beat")

-- 8. Error inside a callback does not escape.
print("-- scenario 8: error inside a callback does not escape")
setup({ core_error = true, quick_error = true })
watch()
local ok_sess = pcall(function() event.OnSessionEnter["SBR2"]() end)
check(ok_sess, "OnSessionEnter callback error does not escape")
setup({ fail_start = true })
watch()
local ok_leave = pcall(function() event.OnLeaveUIState["SBR2"](60) end)
check(ok_leave, "OnLeaveUIState callback system.start error does not escape")
setup()
_G.ts = nil
local ok_watch = pcall(function()
    trigger("backup")
end)
check(ok_watch, "watch load with nil ts does not escape")

-- 9. event is not a table: a function value with __index gives the slots.
print("-- scenario 9: event is a function value, not a table")
setup()
local ev_fn = function() end
local enter_slot, leave_slot = {}, {}
debug.setmetatable(ev_fn, {
    __index = { OnSessionEnter = enter_slot, OnLeaveUIState = leave_slot },
})
_G.event = ev_fn
local ok_fn = pcall(watch)
debug.setmetatable(ev_fn, nil)
check(ok_fn, "non-table event does not escape")
check(enter_slot["SBR2"] ~= nil, "OnSessionEnter registered on non-table event")
check(leave_slot["SBR2"] ~= nil, "OnLeaveUIState registered on non-table event")
check(log_count("events | session_enter=ok | ui_state=ok") == 1,
    "one events ok log line")
state.core_ticks, state.quick_ticks = 0, 0
enter_slot["SBR2"]()
check(state.core_ticks == 1 and state.quick_ticks == 1,
    "non-table event callback runs ticks")
watch()
check(log_count("events | session_enter=ok | ui_state=ok") == 1,
    "events log is once per process")

-- 10. event is nil: nothing escapes; one failed log after at most 5 tries.
print("-- scenario 10: event is nil")
setup()
_G.event = nil
local ok_nil = pcall(watch)
check(ok_nil, "nil event does not escape")
for _ = 1, 4 do pcall(watch) end
check(log_count("events | session_enter=failed") == 1,
    "nil event logs one failed line")
check(log_count("ui_state=failed") == 1, "nil event logs ui_state failed")
for _ = 1, 3 do pcall(watch) end
check(log_count("events | ") == 1, "nil event log stays once per process")

-- 11. Setting a callback raises an error: nothing escapes, one failed log.
print("-- scenario 11: setting an event callback raises an error")
setup()
local boom = setmetatable({}, {
    __newindex = function() error("stub event set failure", 0) end,
})
_G.event = {
    OnSessionEnter = boom,
    OnLeaveUIState = {},
}
local ok_set = pcall(watch)
check(ok_set, "event set error does not escape")
check(boom["SBR2"] == nil, "failed slot stays empty")
check(event.OnLeaveUIState["SBR2"] ~= nil, "other slot still registered")
for _ = 1, 4 do pcall(watch) end
check(log_count("events | session_enter=failed:stub event set failure | ui_state=ok") == 1,
    "failed set logged once with error text")

-- 12. Both timers silent after a load: both registered once, timer_back follows.
print("-- scenario 12: both timers silent after a load")
setup()
watch()
event.OnLeaveUIState["SBR2"](60)
check(#state.wait_calls == 2 and state.wait_calls[2] == 20000,
    "load waits 20 s after the ticks")
check(count_value(state.revive_calls, GUID_MAIN) == 1, "main registered once")
check(count_value(state.revive_calls, GUID_BACKUP) == 1, "backup registered once")
check(log_count("timer_revive name=main try=1 reason=both_silent") == 1,
    "timer_revive main try=1 reason=both_silent logged")
check(log_count("timer_revive name=backup try=1 reason=both_silent") == 1,
    "timer_revive backup try=1 reason=both_silent logged")
check(_G.SBR2_TRIES.main == 1 and _G.SBR2_TRIES.backup == 1,
    "one try counted for each timer")
trigger("main")
check(log_count("timer_back name=main") == 1, "timer_back main follows main beat")
trigger("backup")
check(log_count("timer_back name=backup") == 1, "timer_back backup follows backup beat")

-- 13. One timer beats within 20 s: nothing registered by this path.
print("-- scenario 13: one timer beats within 20 s after a load")
setup()
watch()
state.wait_hook = function(ms)
    if ms == 20000 then
        _G.SBR2_BEATS = _G.SBR2_BEATS or {}
        _G.SBR2_BEATS.main = 1
    end
end
event.OnLeaveUIState["SBR2"](60)
check(#state.revive_calls == 0, "main beat means nothing registered")
check(log_count("reason=both_silent") == 0, "no both_silent revive logged")
check(next(_G.SBR2_TRIES) == nil, "no try counted")
setup()
watch()
state.wait_hook = function(ms)
    if ms == 20000 then
        _G.SBR2_BEATS = _G.SBR2_BEATS or {}
        _G.SBR2_BEATS.backup = 1
    end
end
event.OnLeaveUIState["SBR2"](60)
check(#state.revive_calls == 0, "backup beat means nothing registered")

-- 14. Two loads in a row: only the last one acts.
print("-- scenario 14: two loads in a row, only the last acts")
setup()
watch()
local second_fired = false
state.wait_hook = function(ms)
    if ms == 20000 and not second_fired then
        second_fired = true
        event.OnLeaveUIState["SBR2"](60)
    end
end
event.OnLeaveUIState["SBR2"](60)
check(count_value(state.revive_calls, GUID_MAIN) == 1,
    "main registered once by the last load only")
check(count_value(state.revive_calls, GUID_BACKUP) == 1,
    "backup registered once by the last load only")
check(log_count("timer_revive name=main try=1 reason=both_silent") == 1,
    "main both_silent logged once")
check(log_count("timer_revive name=backup try=1 reason=both_silent") == 1,
    "backup both_silent logged once")
check(state.core_ticks == 2, "each load ran its ticks")

-- 15. Player in the main menu after the load: nothing registered.
print("-- scenario 15: main menu after the load does nothing")
setup()
watch()
state.wait_hook = function(ms)
    if ms == 20000 then
        _G.session.getSessionGUID = function() return nil end
    end
end
event.OnLeaveUIState["SBR2"](60)
check(#state.revive_calls == 0, "nil session in main menu registers nothing")
setup()
watch()
state.wait_hook = function(ms)
    if ms == 20000 then
        _G.session.getSessionGUID = function() return 0 end
    end
end
event.OnLeaveUIState["SBR2"](60)
check(#state.revive_calls == 0, "session 0 in main menu registers nothing")

-- 16. An error in registering does not escape; each timer still tried once.
print("-- scenario 16: error in registering does not escape")
setup({ revive_fail = true })
watch()
local ok_silent = pcall(function() event.OnLeaveUIState["SBR2"](60) end)
check(ok_silent, "revive error does not escape")
check(count_value(state.revive_calls, GUID_MAIN) == 1, "main registration tried once")
check(count_value(state.revive_calls, GUID_BACKUP) == 1, "backup registration tried once")
check(log_count("timer_revive name=main try=1 reason=both_silent") == 1,
    "main both_silent still logged")
check(log_count("timer_revive name=backup try=1 reason=both_silent") == 1,
    "backup both_silent still logged")
setup()
watch()
_G.ts = nil
local ok_no_ts = pcall(function() event.OnLeaveUIState["SBR2"](60) end)
check(ok_no_ts, "nil ts does not escape the load handler")

os.remove(LOGFILE)
if failures == 0 then
    print("ALL PASS")
    os.exit(0)
else
    print(failures .. " FAILURE(S)")
    os.exit(1)
end
