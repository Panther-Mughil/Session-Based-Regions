-- SBR side features. Runs every second in every session on trigger "Keep
-- always unlocked streets" (2001229993). Each section runs in its own pcall:
-- a failing section logs one line to SBR.log and never stops the other
-- section or the core sbr.lua. Both sections read _G.SBR_STATE (published by
-- sbr.lua) and never call the core's lock functions (AGENTS.md ruling 3).
--
-- Sections:
--   roads       the always-unlocked road guard, formerly sbr_always.lua.
--   right_click the right-click menu switch, moved out of sbr.lua.

-- Log folder resolution matches sbr.lua: the game's logs/ folder first, then
-- Documents/Anno 1800/logs. Resolved once per game process and cached in _G.
local function log_state()
    if _G.__sbr_features_log then return _G.__sbr_features_log end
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
    local alt = home and (home .. "/Documents/Anno 1800/logs") or nil
    local st
    if try_dir("logs") then
        st = { dir = "logs", alt = alt, no_write = false }
    elseif alt and try_dir(alt) then
        st = { dir = alt, alt = "logs", no_write = false }
    else
        st = { dir = "logs", alt = alt, no_write = true }
    end
    _G.__sbr_features_log = st
    return st
end

local function log_stamp()
    local ok, s = pcall(function() return os.date("%Y-%m-%d %H:%M:%S") end)
    if ok and type(s) == "string" and s ~= "" then return s end
    return "0000-00-00 00:00:00"
end

local function log_error(section, err)
    local st = log_state()
    if st.no_write then return end
    pcall(function()
        local f = io.open(st.dir .. "/SBR.log", "a")
        if f then
            local msg = tostring(err or "error"):gsub("[\r\n]+", " ")
            if #msg > 200 then msg = msg:sub(1, 200) end
            f:write(log_stamp() .. " | sbr | features_error | section="
                .. tostring(section) .. " | err=" .. msg .. "\n")
            f:close()
        end
    end)
end

local function run_section(name, fn)
    local ok, err = pcall(fn)
    if not ok then log_error(name, err) end
end

-- ===========================================================================
-- Section: roads. The single owner of the Streets tabs and every vanilla
-- street in every region. Trigger 2001229993 runs this every second in every
-- session, so the set appears from the first features tick in a new game and
-- any relock (for example AncientShores' Session Lock Controller (Old World)
-- 2001200902 locks Paved Street 1010035 when entering the Old World 180023)
-- is undone within about 1 s instead of waiting for the main sbr.lua pass.
-- Lock state stays in Lua (AGENTS.md ruling 3).
-- Streets: Dirt Street 1000178 and Stone Street 1010035 (Moderate),
-- Simple Street Colony01 101308 and Fast Street Colony01 101309 (Colony01),
-- AF | Dirt Street 114523 and AF | Fast Street 119029 (Africa),
-- Snow Street 112113 (Arctic).
-- Tabs: Network Moderate 2001229950, Colony01 2001229951, Africa 2001229952,
-- Arctic 2001229953.
local ALWAYS_UNLOCKED = {
    1000178, 101308, 112113, 114523,
    2001229950, 2001229951, 2001229952, 2001229953
}
-- SBR-63: at home every shared Network item follows the base game's own
-- population level. The base game unlocks it; this only puts it back when
-- another mod locks an item the player has already earned (AncientShores locks
-- Paved Street 1010035 on every Old World visit). sbr.lua reads the same table.
-- Enbesa Rails 119035 needs a DLC and Canal 112842 is open from the start, so
-- the base game keeps both.
_G.SBR_NETWORK_HOME = {
    [1010035] = { { 15000001, 1 } },
    [1010567] = { { 15000001, 150 } },
    [1010136] = { { 15000003, 1 }, { 15000006, 600 } },
    [101309] = { { 15000006, 1 } },
    [101339] = { { 15000005, 100 } },
    [119029] = { { 114330, 1 } },
    [117729] = { { 114329, 150 } },
}
_G.SBR_NETWORK_REACHED = function(level, count)
    local ok, v = pcall(function() return ts.Economy.GetMaxReachedPopulationCount(level) end)
    return ok and type(v) == "number" and v >= count
end
_G.SBR_NETWORK_HOME_EARNED = function(g)
    -- Creative mode has no levels: every item in the table is open at home.
    local ok, creative = pcall(function() return ts.GameSetup.GetIsCreativeMode() end)
    if ok and creative == true then return _G.SBR_NETWORK_HOME[g] ~= nil end
    for _, row in ipairs(_G.SBR_NETWORK_HOME[g] or {}) do
        if _G.SBR_NETWORK_REACHED(row[1], row[2]) then return true end
    end
    return false
end

local function section_roads()
    if ts and ts.Unlock and ts.Unlock.GetIsUnlocked and ts.Unlock.SetUnlockNet then
        for i = 1, #ALWAYS_UNLOCKED do
            local g = ALWAYS_UNLOCKED[i]
            local ok, v = pcall(function() return ts.Unlock.GetIsUnlocked(g) end)
            if ok and not (v == true or v == 1) then
                pcall(ts.Unlock.SetUnlockNet, g)
            end
        end
        -- Only in a session SBR knows is not an Enclave: before the scan is
        -- ready nothing is touched.
        local rt = _G.SBR_RT
        local scan = _G.SBR_RUNTIME_SCAN
        local sok, sid = pcall(function() return session.getSessionGUID() end)
        if not (rt and scan and scan.ready and sok and tonumber(sid) and tonumber(sid) ~= 0)
                or tonumber(sid) == 180039 or rt.is_session(sid) then return end
        for g in pairs(_G.SBR_NETWORK_HOME) do
            local ok, v = pcall(function() return ts.Unlock.GetIsUnlocked(g) end)
            if ok and not (v == true or v == 1) and _G.SBR_NETWORK_HOME_EARNED(g) then
                pcall(ts.Unlock.SetUnlockNet, g)
            end
        end
    end
end

-- ===========================================================================
-- Section: right_click. Right-click menu switch: turned off inside an Enclave,
-- restored to the player's own setting on every host pass. The remembered
-- original value is stored in a state file so a crash or reload inside an
-- Enclave still restores it when the player next reaches a host session.
-- The state file path matches the one sbr.lua used before the split:
-- <logs>/SBR_state_rightclick_<participant>_88fdb22c.txt

local function participant_key()
    local ok, id = pcall(function()
        if ts.Participants and ts.Participants.GetGetCurrentParticipantID then
            return ts.Participants.GetGetCurrentParticipantID()
        end
        return nil
    end)
    if ok and type(id) == "number" then return tostring(id) end
    ok, id = pcall(function()
        if ts.Participants and ts.Participants.GetCurrentParticipantID then
            return ts.Participants.GetCurrentParticipantID
        end
        return nil
    end)
    if ok and type(id) == "number" then return tostring(id) end
    return "?"
end

local function rightclick_path()
    local st = log_state()
    return st.dir .. "/SBR_state_rightclick_" .. participant_key() .. "_88fdb22c.txt"
end

local function alt_path(path)
    local st = log_state()
    if type(path) ~= "string" then return nil end
    if st.alt and path:sub(1, 5) == "logs/" then
        return st.alt .. path:sub(5)
    end
    if st.dir ~= "logs"
            and path:sub(1, #st.dir + 1) == st.dir .. "/" then
        return "logs" .. path:sub(#st.dir + 1)
    end
    return nil
end

local function write_path(path)
    local st = log_state()
    if st.dir ~= "logs" and type(path) == "string"
            and path:sub(1, 5) == "logs/" then
        return st.dir .. path:sub(5)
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

local function marker_exists(path)
    local f = io_open_any(path, "r")
    if f then
        pcall(function() f:close() end)
        return true
    end
    return false
end

local function marker_now()
    local ok, t = pcall(function() return os.time() end)
    if ok and type(t) == "number" then return t end
    return nil
end

local function rightclick_read()
    local f = io_open_any(rightclick_path(), "r")
    if not f then return nil end
    local ok, data = pcall(function() return f:read("*a") end)
    pcall(function() f:close() end)
    if not (ok and type(data) == "string") then return nil end
    local v = data:match("^(%d+)")
    if v == "0" then return false end
    if v == "1" then return true end
    return nil
end

local function rightclick_write(saved, confirm_at)
    local st = log_state()
    if st.no_write then return end
    pcall(function()
        local out = io.open(write_path(rightclick_path()), "w")
        if out then
            out:write(saved and "1\n" or "0\n")
            if confirm_at then out:write(tostring(confirm_at) .. "\n") end
            out:close()
        end
    end)
end

local function rightclick_confirm_at()
    local f = io_open_any(rightclick_path(), "r")
    if not f then return nil end
    local ok, data = pcall(function() return f:read("*a") end)
    pcall(function() f:close() end)
    if not (ok and type(data) == "string") then return nil end
    local ts_conf = data:match("^%d+\r?\n(%d+)")
    return tonumber(ts_conf)
end

local function rightclick_remember()
    local saved = rightclick_read()
    if saved ~= nil then return saved end
    local ok, v = pcall(function() return ts.Options.GetRightclickMenuEnabled() end)
    if not ok or v == nil then return nil end
    saved = (v == true or v == 1)
    rightclick_write(saved, nil)
    return saved
end

local function rightclick_disable()
    local saved = rightclick_remember()
    if saved == nil then return end
    local ok, cur = pcall(function() return ts.Options.GetRightclickMenuEnabled() end)
    if ok and (cur == true or cur == 1) then
        pcall(function() ts.Options.SetRightclickMenuEnabled(false) end)
    end
    -- A new Enclave stay starts a fresh restore cycle: drop any earlier
    -- host confirmation stamp so the next host restore re-verifies the value.
    if rightclick_confirm_at() ~= nil then
        rightclick_write(saved, nil)
    end
end

local function rightclick_forget()
    local st = log_state()
    if st.no_write then return end
    pcall(function()
        if marker_exists(rightclick_path()) then
            os.remove(write_path(rightclick_path()))
        end
    end)
end

-- Put the player's remembered setting back and verify it stuck. The option
-- is a profile option: Set(true) can land before the game reloads the option
-- store on a session switch, and an early forget() then left the menu off
-- for good (the next Enclave entry remembered SBR's own false). Retry until
-- the getter agrees with the saved value, then only forget after it has
-- agreed for 5 seconds.
local function rightclick_restore()
    local saved = rightclick_read()
    if saved == nil then return end
    local ok, cur = pcall(function() return ts.Options.GetRightclickMenuEnabled() end)
    if not ok then return end
    local cur_b = (cur == true or cur == 1)
    if cur_b ~= saved then
        pcall(function() ts.Options.SetRightclickMenuEnabled(saved) end)
        if rightclick_confirm_at() ~= nil then
            rightclick_write(saved, nil)
        end
        return
    end
    local now = marker_now()
    local conf = rightclick_confirm_at()
    if conf == nil then
        if now then rightclick_write(saved, now) end
    elseif now and (now - conf) >= 5 then
        rightclick_forget()
    end
end

local function section_right_click()
    local state = _G.SBR_STATE
    if type(state) ~= "table" then return end
    if state.enclave ~= nil then
        rightclick_disable()
    else
        rightclick_restore()
    end
end

run_section("roads", section_roads)
run_section("right_click", section_right_click)
