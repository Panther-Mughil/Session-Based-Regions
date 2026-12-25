-- Session Based Regions 1.0.3 (Mod1) core. Runs on trigger "Run Session Based
-- Regions" (Session Based Regions 2001229992) every 2 s, beside scanner.lua.
--
-- One job: when the active session is a registered Enclave, show that
-- Enclave's earned items and lock the items of the OTHER Enclaves. Earned
-- items are its start and entry lists, every population row whose population
-- level has ever reached the row's count (the save's max-ever count), plus
-- anything already recorded as earned for that Enclave, and in creative mode
-- everything the Enclave lists. The six shared Network items (brief 18) follow
-- the Enclave's network rows: start opens on entry, a tier and count opens at
-- that max-ever population, never stays closed (creative opens all but never).
--
-- No writes:
--   * outside every Enclave (vanilla regions and the world map);
--   * when the same Enclave is revisited and every item already reads right;
--   * when only one Enclave is installed (nothing of another Enclave to lock);
--   * the earned-record write only happens when a foreign unlocked item is
--     locked, so a revisit that locks nothing writes no state file either.
--
-- Every unlock and relock is read-before-write (ts.Unlock.GetIsUnlocked):
-- an item already in the wanted state causes no write. Lock calls stay in
-- Lua. There is no host hide set, no host restore, no ledger and no
-- base-game scan in 1.0.3. Files use the SBR2_ prefix.

-- Per-save ID flags (kept from 1.0.2; SBR's reserved numbers are never
-- reused). They are read only when an earned record must be located, and
-- written only when the first earned record for a save is stored.
local SAVEID_FLAGS = {
    2001229975, 2001229976, 2001229977, 2001229978, 2001229979, 2001229980,
    2001229981, 2001229982, 2001229983, 2001229984, 2001229985, 2001229986,
    2001229987, 2001229988, 2001229989, 2001229990,
}
local SAVEID_CHECK = 2001229991

local IDENT = "sbr"
local BUILD = "1.0.3"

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

local LOG_STATE = { dir = "logs", alt = nil, no_write = false }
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

local LOGFILE = LOG_STATE.dir .. "/SBR2_log.txt"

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

-- Portable replace (Windows os.rename refuses to overwrite an existing file).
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

local function log_clean(value)
    local s = tostring(value or "")
    s = s:gsub("[%c]", " ")
    s = s:gsub("|", "/")
    if #s > 120 then s = s:sub(1, 120) end
    return s
end

local function startup_log()
    if _G.SBR2_HEADER_DONE then return end
    _G.SBR2_HEADER_DONE = true
    log_write(log_stamp() .. " | " .. IDENT .. " | start | build=" .. BUILD
        .. " | prefix=SBR2_ | participant=" .. participant_key())
end

local function session_guid()
    local active = nil
    pcall(function() active = session.getSessionGUID() end)
    return tonumber(active)
end

local function creative_mode()
    local ok, v = pcall(function() return ts.GameSetup.GetIsCreativeMode() end)
    if ok and type(v) == "boolean" then return v end
    return nil
end

local function read_unlocked(g)
    local ok, v = pcall(function() return ts.Unlock.GetIsUnlocked(g) end)
    if not ok then return nil end
    return (v == true or v == 1)
end

-- ---------------------------------------------------------------------------
-- Per-save earned record: one map per Enclave of items that were unlocked
-- when this Enclave's own items had to be locked for another Enclave. It is
-- a plain text file, not the retired host ledger: no token, no tries, no
-- host owner. Keyed by participant and SBR's per-save ID flags.
-- ---------------------------------------------------------------------------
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

local function saveid_cached()
    if _G.SBR2_SAVEID then return _G.SBR2_SAVEID end
    if _G.SBR2_SAVEID_STATE ~= nil then
        if _G.SBR2_SAVEID_STATE then return _G.SBR2_SAVEID_STATE end
        return nil
    end
    local value, complete, confirmed = saveid_read()
    if value ~= 0 and confirmed then
        _G.SBR2_SAVEID = value
        _G.SBR2_SAVEID_STATE = value
        return value
    end
    if value ~= 0 and not confirmed then
        -- Half-written flags: leave them alone and do not persist a record.
        _G.SBR2_SAVEID_STATE = false
        return nil
    end
    _G.SBR2_SAVEID_STATE = false
    return nil
end

local function saveid_mint()
    if _G.SBR2_SAVEID then return _G.SBR2_SAVEID end
    local drawn = 0
    local tries = 0
    while drawn == 0 and tries < 8 do
        tries = tries + 1
        local ok, r = pcall(function() return math.random(1, 65535) end)
        if ok and type(r) == "number" then drawn = math.floor(r) end
        if drawn == 0 then
            local t = now_seconds()
            if t then drawn = (t % 65535) + 1 end
        end
    end
    if drawn == 0 then drawn = 1 end
    for i = 1, #SAVEID_FLAGS do
        if drawn & (1 << (i - 1)) ~= 0 then
            pcall(ts.Unlock.SetUnlockNet, SAVEID_FLAGS[i])
        end
    end
    pcall(ts.Unlock.SetUnlockNet, SAVEID_CHECK)
    _G.SBR2_SAVEID = drawn
    _G.SBR2_SAVEID_STATE = drawn
    return drawn
end

local function earned_path(id)
    return LOG_STATE.dir .. "/SBR2_state_earned_" .. participant_key()
        .. "_" .. string.format("%04x", id) .. ".txt"
end

local function earned_load(id)
    local path = earned_path(id)
    local f = io_open_any(path, "r")
    if not f then return {}, path end
    local ok, data = pcall(function() return f:read("*a") end)
    pcall(function() f:close() end)
    local out = {}
    if not (ok and type(data) == "string") then return out, path end
    local lines = {}
    for line in data:gmatch("[^\r\n]+") do lines[#lines + 1] = line end
    local head = lines[1] or ""
    local part = head:match("^v2|([^|]+)|")
    if part ~= participant_key() then return out, path end
    for i = 2, #lines do
        local sid_text, body = lines[i]:match("^(%d+)|(.*)$")
        if sid_text then
            local sid = tonumber(sid_text)
            local set = out[sid]
            if not set then set = {} out[sid] = set end
            for g in body:gmatch("%d+") do set[tonumber(g)] = true end
        end
    end
    return out, path
end

local function earned_serialize(earned)
    local lines = { "v2|" .. participant_key() .. "|" .. tostring(now_seconds() or 0) }
    local sids = {}
    for sid in pairs(earned) do sids[#sids + 1] = sid end
    table.sort(sids)
    for _, sid in ipairs(sids) do
        local set = earned[sid]
        local list = {}
        for g in pairs(set) do list[#list + 1] = g end
        table.sort(list)
        if #list > 0 then
            local parts = {}
            for i = 1, #list do parts[i] = tostring(list[i]) end
            lines[#lines + 1] = tostring(sid) .. "|" .. table.concat(parts, ",")
        end
    end
    return table.concat(lines, "\n") .. "\n"
end

local function earned_save(earned)
    if LOG_STATE.no_write then return false end
    local id = saveid_cached() or saveid_mint()
    if not id then return false end
    local path = write_path(earned_path(id))
    local tmp = path .. ".tmp"
    local body = earned_serialize(earned)
    local ok = pcall(function()
        local out = io.open(tmp, "w")
        if not out then error("cannot open temp") end
        out:write(body)
        out:close()
        if portable_replace(tmp, path) then return end
        local direct = io.open(path, "w")
        if not direct then error("cannot open path") end
        direct:write(body)
        direct:close()
        pcall(function() os.remove(tmp) end)
    end)
    if not ok then pcall(function() os.remove(tmp) end) end
    return ok
end

-- Population max-ever for a level (fallbacks mirror the 1.0.2 order).
local function max_ever_count(level)
    local function numeric(fn)
        local ok, value = pcall(fn)
        if ok and type(value) == "number" then return value end
        return nil
    end
    local value
    if ts.Economy and ts.Economy.GetMaxReachedPopulationCount then
        value = numeric(function() return ts.Economy.GetMaxReachedPopulationCount(level) end)
        if value then return value end
    end
    if ts.Economy and ts.Economy.GetPopulationCount then
        value = numeric(function() return ts.Economy.GetPopulationCount(level) end)
        if value then return value end
    end
    local area = ts.AreaManager and ts.AreaManager.AreaPopulation
    if area and area.GetPopulationCount then
        value = numeric(function() return area:GetPopulationCount(level) end)
        if value then return value end
    end
    area = ts.AreaPopulation
    if area and area.GetPopulationCount then
        value = numeric(function() return area:GetPopulationCount(level) end)
        if value then return value end
    end
    if ts.AreaManager and ts.AreaManager.GetAreaPopulation then
        value = numeric(function()
            local a = ts.AreaManager.GetAreaPopulation()
            if a and a.GetPopulationCount then return a:GetPopulationCount(level) end
            return nil
        end)
        if value then return value end
    end
    if ts.GetAreaPopulation then
        value = numeric(function()
            local a = ts.GetAreaPopulation()
            if a and a.GetPopulationCount then return a:GetPopulationCount(level) end
            return nil
        end)
        if value then return value end
    end
    return nil
end

-- Register the Enclave's own population unlock triggers once per process,
-- so an item also opens the moment its count is reached while inside.
local function register_triggers(sid, progression_items)
    if type(progression_items) ~= "table" or #progression_items == 0 then return end
    local reg = _G.SBR2_REGISTERED
    if not reg then reg = {} _G.SBR2_REGISTERED = reg end
    local triggers = {}
    for i = 1, #progression_items do
        local g = progression_items[i]
        local key = tostring(sid) .. ":" .. tostring(g)
        if not reg[key] then
            reg[key] = true
            local qok, t = pcall(ts.ToolOneDataHelper.GetUnlockTriggerForAsset, g)
            if qok and t and tonumber(t) and tonumber(t) ~= 0 then
                triggers[tonumber(t)] = true
            end
        end
    end
    for t in pairs(triggers) do
        pcall(ts.Conditions.RegisterTriggerForCurrentParticipant, t)
    end
end

local function apply()
    startup_log()
    local sid = session_guid()
    if not sid then return end
    local rt = _G.SBR_RUNTIME_SCAN
    local encl = rt and rt.ready and rt.enclaves
    if not encl then
        if not _G.SBR2_SCAN_WAIT_LOGGED then
            _G.SBR2_SCAN_WAIT_LOGGED = true
            log_write(log_stamp() .. " | " .. IDENT .. " | scan_wait | where=apply")
        end
        return
    end
    _G.SBR2_SCAN_WAIT_LOGGED = nil

    local sessions = encl.by_session or {}
    local cur = sessions[sid]
    if not cur then
        -- Outside every Enclave (vanilla region, world map): write nothing.
        return
    end

    local session_ids = encl.session_ids or {}
    local multi = #session_ids > 1
    local creative = creative_mode()
    local is_creative = (creative == true)

    -- Earned record is only needed when there is another Enclave to protect.
    local earned_all = nil
    if multi then
        local id = saveid_cached()
        if id then
            earned_all = (_G.SBR2_EARNED_CACHE and _G.SBR2_EARNED_CACHE.id == id)
                and _G.SBR2_EARNED_CACHE.earned or nil
            if not earned_all then
                earned_all = earned_load(id)
                _G.SBR2_EARNED_CACHE = { id = id, earned = earned_all }
            end
        else
            if not _G.SBR2_EARNED_CACHE then
                earned_all = {}
                _G.SBR2_EARNED_CACHE = { id = false, earned = earned_all }
            else
                earned_all = _G.SBR2_EARNED_CACHE.earned or {}
            end
        end
    else
        earned_all = {}
    end
    local record = earned_all[sid] or {}

    -- ---- wanted-unlocked set for the current Enclave ---------------
    local unlock_set = {}
    local unlock_seen = {}
    local function add_unlock(g)
        if unlock_seen[g] then return end
        unlock_seen[g] = true
        unlock_set[#unlock_set + 1] = g
    end
    local level_cache = {}
    local function cached_level(level)
        local value = level_cache[level]
        if value == nil then
            value = max_ever_count(level)
            if value == nil then value = false end
            level_cache[level] = value
        end
        return value
    end
    if is_creative then
        for _, g in ipairs(encl.content[sid] or {}) do add_unlock(g) end
    else
        for _, g in ipairs(encl.always[sid] or {}) do add_unlock(g) end
        for _, g in ipairs(encl.forced[sid] or {}) do add_unlock(g) end
        for g in pairs(record) do add_unlock(g) end
        local rows = encl.thresholds[sid] or {}
        for i = 1, #rows do
            local row = rows[i]
            local value = cached_level(row.level)
            if value and value ~= false and value >= row.count then
                add_unlock(row.item)
            end
        end
    end
    table.sort(unlock_set)

    -- ---- shared Network items for the current Enclave ---------------
    -- scanner.lua publishes one row per shared Network item: { item, level,
    -- count }, where count 0 is "start", count -1 is "never", and count > 0
    -- opens once that tier's max-ever population reaches it. "never" stays
    -- closed in normal and creative mode; creative opens every other one.
    local net_want = {}
    local net_items = {}
    local net_rows = (encl.network and encl.network[sid]) or {}
    for i = 1, #net_rows do
        local row = net_rows[i]
        local g = row.item
        if g then
            local count = row.count
            local want = false
            if count == -1 then
                want = false
            elseif is_creative then
                want = true
            elseif count == 0 then
                want = true
            else
                local value = cached_level(row.level)
                want = (value ~= false and value >= count)
            end
            if net_want[g] == nil then net_items[#net_items + 1] = g end
            net_want[g] = want
        end
    end
    table.sort(net_items)

    -- ---- lock set: every OTHER Enclave's lockable items ------------
    local lock_set = {}
    local lock_owner = {}
    if multi then
        for _, other in ipairs(session_ids) do
            if other ~= sid then
                local list = encl.lockable and encl.lockable[other]
                if not list then
                    list = {}
                    for _, g in ipairs((encl.content or {})[other] or {}) do
                        if not (encl.never_lock and encl.never_lock[g]) then
                            list[#list + 1] = g
                        end
                    end
                end
                for _, g in ipairs(list) do
                    if not unlock_seen[g] and not lock_owner[g] then
                        lock_owner[g] = other
                        lock_set[#lock_set + 1] = g
                    end
                end
            end
        end
        table.sort(lock_set)
    end

    if not is_creative then
        register_triggers(sid, (encl.progression or {})[sid])
    end

    -- ---- read before write -----------------------------------------
    local unlocked_count, locked_count = 0, 0
    local earned_dirty = false
    for i = 1, #unlock_set do
        local g = unlock_set[i]
        local open = read_unlocked(g)
        if open == false then
            local ok = pcall(ts.Unlock.SetUnlockNet, g)
            if ok then unlocked_count = unlocked_count + 1 end
        end
    end
    for i = 1, #net_items do
        local g = net_items[i]
        if not unlock_seen[g] and not lock_owner[g] then
            local open = read_unlocked(g)
            if net_want[g] then
                if open == false then
                    local ok = pcall(ts.Unlock.SetUnlockNet, g)
                    if ok then unlocked_count = unlocked_count + 1 end
                end
            else
                if open == true then
                    local ok = pcall(ts.Unlock.SetRelockNet, g)
                    if ok then locked_count = locked_count + 1 end
                end
            end
        end
    end
    for i = 1, #lock_set do
        local g = lock_set[i]
        local open = read_unlocked(g)
        if open == true then
            local owner = lock_owner[g]
            if multi and owner then
                local set = earned_all[owner]
                if not set then set = {} earned_all[owner] = set end
                if not set[g] then
                    set[g] = true
                    earned_dirty = true
                end
            end
            local ok = pcall(ts.Unlock.SetRelockNet, g)
            if ok then locked_count = locked_count + 1 end
        end
    end
    if earned_dirty then earned_save(earned_all) end

    if unlocked_count > 0 or locked_count > 0 then
        log_write(log_stamp() .. " | " .. IDENT .. " | apply"
            .. " | session=" .. tostring(sid)
            .. " | name=" .. log_clean(cur.name or (encl.names or {})[sid] or "")
            .. " | mode=" .. (creative == nil and "unknown" or (is_creative and "creative" or "normal"))
            .. " | unlocked=" .. tostring(unlocked_count)
            .. " | locked=" .. tostring(locked_count)
            .. " | participant=" .. participant_key())
    end
end

local ok_apply, err_apply = xpcall(apply, function(err)
    return tostring(err) .. "\n" .. (debug and debug.traceback and debug.traceback() or "")
end)
if not ok_apply then
    log_write(log_stamp() .. " | " .. IDENT .. " | error | "
        .. tostring(err_apply):gsub("[\r\n]+", "\\n"):sub(1, 300))
end
