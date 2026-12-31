-- Session Based Regions 1.0.5 quick_menus module. Runs from both SBR
-- timers (Run Enclaves 2001229997 and Run Enclaves Backup 2001229998),
-- beside scanner.lua, sbr.lua and watch.lua.
--
-- One job: turn the right-click wheel off inside every registered Enclave
-- and put the player's own setting back outside every Enclave (vanilla
-- regions and the world map included). It only reads which sessions are
-- Enclaves from the scanner's published result (_G.SBR_RUNTIME_SCAN); if the
-- scan is not ready it does nothing and tries again on the next tick. It
-- never depends on which script runs first, and removing it from the script
-- list leaves SBR working.
--
-- The option belongs to the player's profile, not the save, so the original
-- setting is kept in SBR2_rightclick.txt until the restore is verified. It
-- is remembered once, before SBR turns the wheel off, and never overwritten
-- by SBR's own off. The restore is read back from the option and the saved
-- value is dropped only after the restored value holds for 5 s. Each real
-- change writes one rightclick line to SBR2_log.txt. An unchanged tick does
-- no file access and no option write. Every call is protected so a failed
-- option call never stops this module or the unlock code in sbr.lua.

local IDENT = "sbr"
local BUILD = "1.0.5"
local CORE_KEY = "SBR2_QUICK_MENUS_" .. BUILD

local core = _G[CORE_KEY]
if core then
    local ok, err = xpcall(core.tick, function(e)
        return tostring(e) .. "\n" .. (debug and debug.traceback and debug.traceback() or "")
    end)
    if not ok then core.log_error(err) end
    return
end

local function log_stamp()
    local ok, s = pcall(function() return os.date("%Y-%m-%d %H:%M:%S") end)
    if ok and type(s) == "string" and s ~= "" then return s end
    return "0000-00-00 00:00:00"
end

local function now_seconds()
    local ok, t = pcall(function() return os.time() end)
    if ok and type(t) == "number" then return t end
    return nil
end

local function participant_id()
    local ok, id = pcall(function()
        if ts.Participants and ts.Participants.GetGetCurrentParticipantID then
            return ts.Participants.GetGetCurrentParticipantID()
        end
        return nil
    end)
    if ok and type(id) == "number" then return id end
    ok, id = pcall(function()
        if ts.Participants and ts.Participants.GetCurrentParticipantID then
            return ts.Participants.GetCurrentParticipantID
        end
        return nil
    end)
    if ok and type(id) == "number" then return id end
    return nil
end

local function participant_key()
    local id = participant_id()
    if id then return tostring(id) end
    return "?"
end

-- The log folder is probed once per game start; sbr.lua and this module share
-- the result through _G.SBR2_LOG_STATE so either may run first.
local LOG_STATE = _G.SBR2_LOG_STATE
if not LOG_STATE then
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
    if _G.SBR2_QUICK_MENUS_ERR_LAST == text then return end
    _G.SBR2_QUICK_MENUS_ERR_LAST = text
    log_write(log_stamp() .. " | " .. IDENT .. " | quick_menus_error | " .. text)
end

local RC = _G.SBR2_RIGHTCLICK
if type(RC) ~= "table" then
    RC = {
        loaded = false,
        saved = nil,
        confirm_at = nil,
        restoring = false,
        off_pending = false,
    }
    _G.SBR2_RIGHTCLICK = RC
end

local function rc_path()
    return LOG_STATE.dir .. "/SBR2_rightclick.txt"
end

local function rc_norm(v)
    if v == true or v == 1 then return true end
    if v == false or v == 0 then return false end
    return nil
end

local function rc_get()
    local ok, v = pcall(function()
        return ts.Options.GetRightclickMenuEnabled()
    end)
    if not ok then return nil end
    return rc_norm(v)
end

local function rc_set(value)
    return pcall(function()
        ts.Options.SetRightclickMenuEnabled(value)
    end)
end

local function rc_read_file()
    local ok, f = pcall(function() return io.open(rc_path(), "r") end)
    if not ok or not f then return nil end
    local ok2, data = pcall(function() return f:read("*a") end)
    pcall(function() f:close() end)
    if not (ok2 and type(data) == "string") then return nil end
    local v = data:match("^%s*(%d)")
    if v == "1" then return true end
    if v == "0" then return false end
    return nil
end

local function rc_write_file(saved)
    if LOG_STATE.no_write then return end
    pcall(function()
        local f = io.open(rc_path(), "w")
        if f then
            f:write(saved and "1\n" or "0\n")
            f:close()
        end
    end)
end

local function rc_delete_file()
    if LOG_STATE.no_write then return end
    pcall(function() os.remove(rc_path()) end)
end

local function rc_ensure_loaded()
    if RC.loaded then return end
    RC.loaded = true
    RC.saved = rc_read_file()
end

local function rc_log(kind, fields)
    log_write(log_stamp() .. " | " .. IDENT .. " | rightclick | " .. kind
        .. " | " .. fields .. " | participant=" .. participant_key())
end

local function session_guid()
    local active = nil
    pcall(function() active = session.getSessionGUID() end)
    return tonumber(active)
end

local function quick_menus_tick()
    local encl = _G.SBR_RUNTIME_SCAN
    encl = encl and encl.ready and encl.enclaves
    if not encl then return end

    rc_ensure_loaded()
    local sid = session_guid()
    local inside = false
    if sid then
        local by_session = encl.by_session or {}
        inside = by_session[sid] ~= nil
    end

    if inside then
        local cur = rc_get()
        if RC.saved == nil then
            if cur == nil then return end
            RC.saved = cur
            rc_write_file(cur)
            rc_log("remember", "value=" .. (cur and "1" or "0"))
        end
        if cur == nil then return end
        if cur == true then
            RC.off_pending = true
            rc_set(false)
            local after = rc_get()
            if after == false then
                RC.off_pending = false
                rc_log("off", "session=" .. tostring(sid))
            end
        elseif RC.off_pending then
            RC.off_pending = false
            rc_log("off", "session=" .. tostring(sid))
        end
        return
    end

    local saved = RC.saved
    if saved == nil then return end
    local cur = rc_get()
    if cur == nil then return end
    local now = now_seconds()

    if cur ~= saved then
        RC.restoring = true
        RC.confirm_at = nil
        rc_set(saved)
        local after = rc_get()
        if after == saved then
            RC.restoring = false
            RC.confirm_at = now
            rc_log("restore", "value=" .. (saved and "1" or "0"))
        end
        return
    end

    if RC.restoring then
        RC.restoring = false
        RC.confirm_at = now
        rc_log("restore", "value=" .. (saved and "1" or "0"))
    end
    if RC.confirm_at == nil then RC.confirm_at = now end
    if now ~= nil and RC.confirm_at ~= nil and (now - RC.confirm_at) >= 5 then
        RC.saved = nil
        RC.confirm_at = nil
        rc_delete_file()
    end
end

local function tick()
    local ok, err = pcall(quick_menus_tick)
    if not ok then log_error(err) end
end

core = { tick = tick, log_error = log_error }
_G[CORE_KEY] = core

local ok_apply, err_apply = xpcall(core.tick, function(err)
    return tostring(err) .. "\n" .. (debug and debug.traceback and debug.traceback() or "")
end)
if not ok_apply then
    core.log_error(err_apply)
end
