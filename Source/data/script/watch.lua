-- Session Based Regions 1.0.3 timer watch. Runs last on both SBR triggers:
-- Run Enclaves (2001229997, 2000 ms) and Run Enclaves Backup
-- (2001229998, 7000 ms). The beat script ran first and noted its trigger
-- in _G.SBR2_BEATS.
--
-- One job: revive SBR's own frozen timer triggers. A timer is frozen when
-- the other timer has beaten at least twice since its own last beat and
-- their summed cycles exceed four of its own cycles plus 5 s. Then
-- ts.Conditions.RegisterTriggerForCurrentParticipant(<its GUID>) is called
-- once in pcall, its count is reset, and timer_revive is logged. When the
-- timer beats again timer_back is logged. At most 3 tries per timer per
-- load. Only SBR's two timers, main and backup, are watched, each
-- reviving the other; no other mod's trigger is touched. Nothing is
-- repaired before the first beat of a healthy timer.
--
-- Native Lua game events (registered once per process under key "SBR2"):
--   event.OnSessionEnter["SBR2"]: run the core tick and quick menu tick.
--   event.OnLeaveUIState["SBR2"]: on UI state 60 left (save loaded) clear
--   beats, tries, SBR2_LAST, SBR2_SEEN_SESSION, SBR2_LAST_TIER_AT and
--   SBR2_LAST_FULL_AT, then after system.waitForGameTimeDelta(700) inside
--   system.start run both ticks. If neither timer has beaten 20 s after the
--   load, both timers are registered once each with reason=both_silent; a
--   waiting load does nothing after a newer load or in the main menu. Every
--   callback is fully inside pcall: an escaping error would crash the game.
-- The game's event may be a C++ object, not a Lua table, so no type() test
-- is made on event or its slots. Each callback is read and set inside its own
-- pcall, read back to confirm it stuck, and retried on later ticks up to 5
-- times; one log line per process reports events | session_enter=... |
-- ui_state=... with the error text when a slot failed.

local IDENT = "sbr"
local BUILD = "1.0.3"

local TIMERS = {
    { key = "main", name = "main", guid = 2001229997, cycle = 2000 },
    { key = "backup", name = "backup", guid = 2001229998, cycle = 7000 },
}
local MAX_TRIES = 3
local EXTRA_MS = 5000

local function log_stamp()
    local ok, s = pcall(function() return os.date("%Y-%m-%d %H:%M:%S") end)
    if ok and type(s) == "string" and s ~= "" then return s end
    return "0000-00-00 00:00:00"
end

-- The log folder is probed once per game start; sbr.lua, quick_menus.lua and
-- this module share the result through _G.SBR2_LOG_STATE.
local LOG_STATE = _G.SBR2_LOG_STATE
if type(LOG_STATE) ~= "table" then
    LOG_STATE = { dir = "logs", alt = nil, no_write = false }
    do
        local function try_dir(dir)
            local ok, f = pcall(function() return io.open(dir .. "/SBR2_probe.tmp", "a") end)
            if ok and f then
                pcall(function() f:close() end)
                pcall(function() os.remove(dir .. "/SBR2_probe.tmp") end)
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
    end
    _G.SBR2_LOG_STATE = LOG_STATE
end

local LOGFILE = LOG_STATE.dir .. "/SBR2_log.txt"

local function log_write(line)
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

local function log_error(err)
    local text = tostring(err or "error"):gsub("[\r\n]+", "\\n"):sub(1, 300)
    if _G.SBR2_WATCH_ERR_LAST == text then return end
    _G.SBR2_WATCH_ERR_LAST = text
    log_write(log_stamp() .. " | " .. IDENT .. " | watch_error | " .. text)
end

local function watch_state()
    local W = _G.SBR2_WATCH
    if type(W) ~= "table" then
        W = {
            prev = {},
            missed_count = {},
            missed_ms = {},
            grace = {},
            pending = {},
            seen_any = false,
        }
        _G.SBR2_WATCH = W
    end
    local beats = _G.SBR2_BEATS
    if type(beats) ~= "table" then
        beats = {}
        _G.SBR2_BEATS = beats
    end
    local tries = _G.SBR2_TRIES
    if type(tries) ~= "table" then
        tries = {}
        _G.SBR2_TRIES = tries
    end
    return W, beats, tries
end

local function check_timers()
    local W, beats, tries = watch_state()
    local inc = {}
    for _, t in ipairs(TIMERS) do
        local cur = tonumber(beats[t.key]) or 0
        local prev = tonumber(W.prev[t.key]) or 0
        local d = cur - prev
        if d < 0 then d = 0 end
        inc[t.key] = d
        W.prev[t.key] = cur
        if d > 0 then W.seen_any = true end
    end

    for _, t in ipairs(TIMERS) do
        local key = t.key
        if inc[key] > 0 then
            if W.pending[key] then
                W.pending[key] = nil
                log_write(log_stamp() .. " | " .. IDENT
                    .. " | timer_back name=" .. t.name)
            end
            W.missed_count[key] = 0
            W.missed_ms[key] = 0
            -- Several timers can fire in the same frame. The first two
            -- other-timer beats right after its own beat are not elapsed
            -- cycles since its beat, so ignore them.
            W.grace[key] = 2
        else
            local cnt = tonumber(W.missed_count[key]) or 0
            local ms = tonumber(W.missed_ms[key]) or 0
            local grace = tonumber(W.grace[key]) or 0
            for _, o in ipairs(TIMERS) do
                local n = inc[o.key] or 0
                if o.key ~= key and n > 0 then
                    for _ = 1, n do
                        if grace > 0 then
                            grace = grace - 1
                        else
                            cnt = cnt + 1
                            ms = ms + o.cycle
                        end
                    end
                end
            end
            W.missed_count[key] = cnt
            W.missed_ms[key] = ms
            W.grace[key] = grace
        end
    end

    if not W.seen_any then return end

    for _, t in ipairs(TIMERS) do
        local key = t.key
        if (inc[key] or 0) == 0 then
            local cnt = tonumber(W.missed_count[key]) or 0
            local ms = tonumber(W.missed_ms[key]) or 0
            local used = tonumber(tries[key]) or 0
            if cnt >= 2 and ms > (4 * t.cycle + EXTRA_MS) and used < MAX_TRIES then
                local try_no = used + 1
                tries[key] = try_no
                pcall(function()
                    ts.Conditions.RegisterTriggerForCurrentParticipant(t.guid)
                end)
                log_write(log_stamp() .. " | " .. IDENT
                    .. " | timer_revive name=" .. t.name
                    .. " try=" .. tostring(try_no))
                W.missed_count[key] = 0
                W.missed_ms[key] = 0
                W.pending[key] = true
            end
        end
    end
end

local function run_ticks()
    local core = _G["SBR2_CORE_" .. BUILD]
    if core and type(core.tick) == "function" then
        pcall(core.tick)
    end
    local quick = _G["SBR2_QUICK_MENUS_" .. BUILD]
    if quick and type(quick.tick) == "function" then
        pcall(quick.tick)
    end
end

local function reset_on_load()
    _G.SBR2_BEATS = {}
    _G.SBR2_TRIES = {}
    _G.SBR2_WATCH = nil
    _G.SBR2_LAST = nil
    _G.SBR2_SEEN_SESSION = nil
    _G.SBR2_LAST_TIER_AT = nil
    _G.SBR2_LAST_FULL_AT = nil
end

local function on_session_enter_impl()
    run_ticks()
end

local function session_guid()
    local ok, active = pcall(function() return session.getSessionGUID() end)
    if ok and type(active) == "number" then return active end
    return nil
end

local function beat_count(key)
    local beats = _G.SBR2_BEATS
    if type(beats) ~= "table" then return 0 end
    return tonumber(beats[key]) or 0
end

local function revive_both_silent()
    local W, _, tries = watch_state()
    for _, t in ipairs(TIMERS) do
        local try_no = (tonumber(tries[t.key]) or 0) + 1
        tries[t.key] = try_no
        pcall(function()
            ts.Conditions.RegisterTriggerForCurrentParticipant(t.guid)
        end)
        log_write(log_stamp() .. " | " .. IDENT
            .. " | timer_revive name=" .. t.name
            .. " try=" .. tostring(try_no)
            .. " reason=both_silent")
        W.pending[t.key] = true
    end
end

local function load_wait_check(load_seq)
    if _G.SBR2_LOAD_SEQ ~= load_seq then return end
    local sid = session_guid()
    if sid == nil or sid == 0 then return end
    if beat_count("main") > 0 or beat_count("backup") > 0 then return end
    revive_both_silent()
end

local function on_leave_ui_state_impl(state_id)
    if state_id ~= 60 then return end
    reset_on_load()
    local load_seq = (tonumber(_G.SBR2_LOAD_SEQ) or 0) + 1
    _G.SBR2_LOAD_SEQ = load_seq
    system.start(function()
        local ok, err = pcall(function()
            system.waitForGameTimeDelta(700)
            if _G.SBR2_LOAD_SEQ ~= load_seq then return end
            run_ticks()
            system.waitForGameTimeDelta(20000)
            load_wait_check(load_seq)
        end)
        if not ok then log_error(err) end
    end)
end

local EVENT_MAX_TRIES = 5

local function event_state()
    local E = _G.SBR2_WATCH_EVENTS
    if type(E) ~= "table" then
        E = {
            tries = 0,
            logged = false,
            session_enter = false,
            ui_state = false,
            session_enter_err = "",
            ui_state_err = "",
        }
        _G.SBR2_WATCH_EVENTS = E
    end
    return E
end

local function event_error_text(err)
    return tostring(err or "error"):gsub("[\r\n]+", "\\n"):sub(1, 300)
end

local function make_session_enter_handler()
    return function()
        local ok, err = pcall(on_session_enter_impl)
        if not ok then pcall(log_error, err) end
    end
end

local function make_leave_ui_state_handler()
    return function(state_id)
        local ok, err = pcall(on_leave_ui_state_impl, state_id)
        if not ok then pcall(log_error, err) end
    end
end

local function ensure_event_slot(E, key, field, handler)
    local ok, err = pcall(function()
        local container = event[field]
        if container["SBR2"] == nil then
            container["SBR2"] = handler
        end
        if container["SBR2"] == nil then
            error("SBR2 entry did not stick")
        end
    end)
    if ok then
        E[key] = true
        E[key .. "_err"] = ""
        return true
    end
    E[key] = false
    E[key .. "_err"] = event_error_text(err)
    return false
end

local function log_event_result(E)
    local se = "ok"
    if not E.session_enter then
        se = "failed:" .. tostring(E.session_enter_err or "error")
    end
    local ui = "ok"
    if not E.ui_state then
        ui = "failed:" .. tostring(E.ui_state_err or "error")
    end
    log_write(log_stamp() .. " | " .. IDENT .. " | events | session_enter="
        .. se .. " | ui_state=" .. ui)
end

local function register_events()
    local E = event_state()
    if E.logged then return end
    if not (E.session_enter and E.ui_state) and E.tries < EVENT_MAX_TRIES then
        E.tries = E.tries + 1
        if not E.session_enter then
            ensure_event_slot(E, "session_enter", "OnSessionEnter",
                make_session_enter_handler())
        end
        if not E.ui_state then
            ensure_event_slot(E, "ui_state", "OnLeaveUIState",
                make_leave_ui_state_handler())
        end
    end
    if not E.logged
            and ((E.session_enter and E.ui_state)
                or E.tries >= EVENT_MAX_TRIES) then
        E.logged = true
        log_event_result(E)
    end
end

local ok_reg = pcall(register_events)
if not ok_reg then log_error("register_events") end
local ok_tick, err_tick = pcall(check_timers)
if not ok_tick then log_error(err_tick) end
