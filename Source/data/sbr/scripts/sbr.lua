-- Session Based Regions 1.0.6 (Mod1) core. Runs on trigger "Run Enclaves"
-- (2001229997) every 2000 ms, beside scanner.lua, quick_menus.lua and watch.lua.
--
-- One job: when the active session is a registered Enclave, show that
-- Enclave's earned items and lock the items of the OTHER Enclaves. Earned
-- items are its start and entry lists, every population row whose population
-- level has ever reached the row's count (the save's max-ever count), and
-- every item of a flags row whose author FeatureUnlock flag is open in the
-- savegame; in creative mode everything the Enclave lists. The six shared
-- Network items follow the Enclave's network rows: start opens on entry, a
-- tier and count opens at that max-ever population, never stays closed
-- (creative opens all but never).
--
-- Speed:
--   * first thing in a tick: read the session. An unchanged session inside
--     the 2 s tier-check window returns at once. A changed session applies in
--     that same tick, never delayed by the 2 s window.
--   * tier, flag and creative checks run at most every 2 s; a full pass runs
--     at least every 30 s as the safety net for another save loaded in the
--     same process. Nothing read from the savegame is cached for an unlock
--     decision.
--   * the functions are built once and kept in _G under SBR2_CORE_<BUILD>;
--     a normal tick is only a call.
--   * each Enclave's sorted lock list is built once after a successful scan
--     and reused. The creative unlock list is cached too; no other unlock
--     list is cached.
--
-- No writes:
--   * outside every Enclave (vanilla regions and the world map);
--   * when the same Enclave is revisited and everything already reads right,
--     apart from the relock of the other Enclaves' lockable items below;
--   * when only one Enclave is installed (nothing of another Enclave to lock).
--
-- Every unlock and relock is read-before-write (ts.Unlock.GetIsUnlocked):
-- an item already in the wanted state causes no write, except the other
-- Enclaves' lockable items. On a session change and on each regular full
-- pass those always receive SetRelockNet, also when they already read
-- locked, so a grey preview (visible, still locked) left by another Enclave's
-- trigger is hidden again. The current Enclave's own items, base-game items,
--   trigger is hidden again. The current Enclave's own items, base-game items,
-- never_lock items and shared Network items are never in that list. The count
-- of relocks sent while the item already read locked is logged as
-- relocked_grey=<n> on a session change only. Lock calls stay in Lua. There
-- is no host hide set, no host restore, no ledger and no base-game scan in
-- 1.0.6. Files use the SBR2_ prefix. There is no earned file and no save ID:
-- an Enclave's own FeatureUnlock flags in the savegame say which of its
-- flag-listed items are open.

local IDENT = "sbr"
local BUILD = "1.0.6"
local CORE_KEY = "SBR2_CORE_" .. BUILD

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

local function clock_seconds()
    local ok, t = pcall(function() return os.clock() end)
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

-- The log folder is probed once per game start; the result is kept in _G.
local LOG_STATE = _G.SBR2_LOG_STATE
if not LOG_STATE then
    LOG_STATE = { dir = "logs", no_write = false }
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
        elseif alt_root and try_dir(alt_root) then
            LOG_STATE.dir = alt_root
        else
            LOG_STATE.no_write = true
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

local function log_clean(value)
    local s = tostring(value or "")
    s = s:gsub("[%c]", " ")
    s = s:gsub("|", "/")
    if #s > 120 then s = s:sub(1, 120) end
    return s
end

local function log_error(err)
    local text = tostring(err):gsub("[\r\n]+", "\\n"):sub(1, 300)
    if _G.SBR2_SBR_ERR_LAST == text then return end
    _G.SBR2_SBR_ERR_LAST = text
    log_write(log_stamp() .. " | " .. IDENT .. " | error | " .. text)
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

local function build_signature(encl, sid, is_creative)
    local sig = { sid = sid, creative = is_creative, levels = {}, flags = {} }
    local by_session = encl.by_session or {}
    local sids = encl.session_ids or {}
    -- Every Enclave's tiers, flags and open_when_all switches are in the
    -- comparison, not only the current one: an item another Enclave just
    -- earned is locked at once here.
    for _, other_sid in ipairs(sids) do
        local other = by_session[other_sid] or {}
        for _, g in pairs(other.tiers or {}) do
            local level = tonumber(g)
            if level and sig.levels[level] == nil then
                local value = max_ever_count(level)
                if value == nil then value = false end
                sig.levels[level] = value
            end
        end
        local flag_rows = (encl.flags and encl.flags[other_sid]) or {}
        for _, row in ipairs(flag_rows) do
            if sig.flags[row.flag] == nil then
                sig.flags[row.flag] = (read_unlocked(row.flag) == true)
            end
        end
        local when_rows = (encl.when_all and encl.when_all[other_sid]) or {}
        for _, row in ipairs(when_rows) do
            for _, need in ipairs(row.needs or {}) do
                if need.kind == "switch" then
                    if sig.flags[need.flag] == nil then
                        sig.flags[need.flag] = (read_unlocked(need.flag) == true)
                    end
                elseif need.kind == "population" then
                    local level = tonumber(need.level)
                    if level and sig.levels[level] == nil then
                        local value = max_ever_count(level)
                        if value == nil then value = false end
                        sig.levels[level] = value
                    end
                end
            end
        end
    end
    return sig
end

local function signature_equal(a, b)
    if not a or not b then return false end
    if a.sid ~= b.sid or a.creative ~= b.creative then return false end
    for k, v in pairs(a.levels) do
        if b.levels[k] ~= v then return false end
    end
    for k in pairs(b.levels) do
        if a.levels[k] == nil then return false end
    end
    for k, v in pairs(a.flags) do
        if b.flags[k] ~= v then return false end
    end
    for k in pairs(b.flags) do
        if a.flags[k] == nil then return false end
    end
    return true
end

-- Cached per-scan tables: each Enclave's sorted lock list (items an add-on
-- removed in this Enclave plus every OTHER Enclave's lockable items), and
-- the sorted creative unlock list (creative mode only). Both come from the
-- scan result, not from the savegame.
local function build_scan_cache(rt, encl)
    local session_ids = encl.session_ids or {}
    local multi = #session_ids > 1
    local lock_lists = {}
    local other_owners = {}
    local creative_lists = {}
    for _, sid in ipairs(session_ids) do
        local nl = (encl.never_lock and encl.never_lock[sid]) or {}
        local seen, list = {}, {}
        local function add(g)
            if nl[g] then return end
            if not seen[g] then
                seen[g] = true
                list[#list + 1] = g
            end
        end
        local removed = (encl.removed and encl.removed[sid]) or {}
        for g in pairs(removed) do add(g) end
        local other_owner = {}
        if multi then
            for _, other in ipairs(session_ids) do
                if other ~= sid then
                    local other_list = (encl.lockable and encl.lockable[other]) or {}
                    for _, g in ipairs(other_list) do
                        add(g)
                        other_owner[g] = true
                    end
                end
            end
        end
        table.sort(list)
        lock_lists[sid] = list
        other_owners[sid] = other_owner

        local cseen, clist = {}, {}
        for _, g in ipairs((encl.content or {})[sid] or {}) do
            if not nl[g] and not cseen[g] then
                cseen[g] = true
                clist[#clist + 1] = g
            end
        end
        table.sort(clist)
        creative_lists[sid] = clist
    end
    return {
        scan = rt.token,
        rt = rt,
        enclaves = encl,
        lock_lists = lock_lists,
        other_owners = other_owners,
        creative_lists = creative_lists,
    }
end

local function ensure_scan_cache(rt, encl)
    local cache = _G.SBR2_LOCK_CACHE
    if cache and cache.rt == rt and cache.enclaves == encl and cache.scan == rt.token then
        return cache
    end
    cache = build_scan_cache(rt, encl)
    _G.SBR2_LOCK_CACHE = cache
    return cache
end

local function tick()
    local t0 = clock_seconds()
    local sid = session_guid()
    startup_log()
    if not sid then return end

    local now = now_seconds()
    local session_changed = (_G.SBR2_SEEN_SESSION ~= sid)
    local last_tier = _G.SBR2_LAST_TIER_AT
    if not session_changed and now ~= nil and last_tier ~= nil
            and (now - last_tier) < 2 then
        return
    end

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

    _G.SBR2_SEEN_SESSION = sid
    _G.SBR2_LAST_TIER_AT = now

    local sessions = encl.by_session or {}
    local cur = sessions[sid]
    if not cur then
        -- Outside every Enclave (vanilla region, world map): write nothing.
        -- Forget the last pass so returning to any Enclave is a full pass.
        _G.SBR2_LAST = nil
        return
    end

    local cache = ensure_scan_cache(rt, encl)
    local creative = creative_mode()
    local is_creative = (creative == true)

    -- Light tick: compare the session, creative mode, each tier's highest
    -- count and each author flag with the last pass. Stop when all equal,
    -- except for a full pass at least every 30 s. There is no proven signal
    -- that another save was loaded in the same game process, so the regular
    -- full pass is the safety net; nothing read from the save is cached for
    -- an unlock decision.
    local sig = build_signature(encl, sid, is_creative)
    local last_full = _G.SBR2_LAST_FULL_AT
    local due = (last_full == nil) or (now == nil)
        or ((now - last_full) >= 30)
    if not session_changed and not due and signature_equal(sig, _G.SBR2_LAST) then
        return
    end
    _G.SBR2_LAST = sig
    _G.SBR2_LAST_FULL_AT = now

    local session_ids = encl.session_ids or {}
    local multi = #session_ids > 1

    -- ---- wanted-unlocked set for the current Enclave ---------------
    local unlock_set = {}
    local unlock_seen = {}
    local function add_unlock(g)
        if unlock_seen[g] then return end
        unlock_seen[g] = true
        unlock_set[#unlock_set + 1] = g
    end
    local level_cache = {}
    for level, value in pairs(sig.levels) do level_cache[level] = value end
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
        for _, g in ipairs(cache.creative_lists[sid] or {}) do add_unlock(g) end
    else
        for _, g in ipairs(encl.always[sid] or {}) do add_unlock(g) end
        for _, g in ipairs(encl.forced[sid] or {}) do add_unlock(g) end
        local rows = encl.thresholds[sid] or {}
        for i = 1, #rows do
            local row = rows[i]
            local value = cached_level(row.level)
            if value and value ~= false and value >= row.count then
                add_unlock(row.item)
            end
        end
        local flag_rows = (encl.flags and encl.flags[sid]) or {}
        for i = 1, #flag_rows do
            local row = flag_rows[i]
            if sig.flags[row.flag] == true then
                for _, g in ipairs(row.guids or {}) do add_unlock(g) end
            end
        end
        local when_rows = (encl.when_all and encl.when_all[sid]) or {}
        for i = 1, #when_rows do
            local row = when_rows[i]
            local met = true
            for _, need in ipairs(row.needs or {}) do
                if need.kind == "population" then
                    local value = cached_level(need.level)
                    if not (value and value ~= false and value >= need.count) then
                        met = false
                        break
                    end
                elseif need.kind == "switch" then
                    if sig.flags[need.flag] ~= true then
                        met = false
                        break
                    end
                else
                    met = false
                    break
                end
            end
            if met then
                for _, g in ipairs(row.guids or {}) do add_unlock(g) end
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

    -- ---- lock set: items an add-on removed in this Enclave, plus every
    -- OTHER Enclave's lockable items (cached sorted list for this scan) --
    local lock_set = {}
    local lock_owner = {}
    for _, g in ipairs(cache.lock_lists[sid] or {}) do
        if not unlock_seen[g] and not lock_owner[g] then
            lock_owner[g] = true
            lock_set[#lock_set + 1] = g
        end
    end
    local other_owner = (cache.other_owners and cache.other_owners[sid]) or {}

    -- Mods' own triggers register themselves (AutoRegisterTrigger); SBR does
    -- not register another mod's trigger. watch.lua calls
    -- RegisterTriggerForCurrentParticipant only for SBR's own two timers.

    -- ---- read before write -----------------------------------------
    local unlocked_count, locked_count, relocked_grey = 0, 0, 0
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
        if other_owner[g] then
            -- Another Enclave's lockable item: a grey preview stays visible
            -- while already locked, so send the relock also when locked.
            local ok = pcall(ts.Unlock.SetRelockNet, g)
            if open == true then
                if ok then locked_count = locked_count + 1 end
            elseif open == false and ok then
                relocked_grey = relocked_grey + 1
            end
        elseif open == true then
            local ok = pcall(ts.Unlock.SetRelockNet, g)
            if ok then locked_count = locked_count + 1 end
        end
    end

    if unlocked_count > 0 or locked_count > 0
            or (session_changed and relocked_grey > 0) then
        local ms_text = ""
        if t0 ~= nil then
            local t1 = clock_seconds()
            if t1 ~= nil then
                local ms = (t1 - t0) * 1000
                if ms < 0 then ms = 0 end
                ms_text = " | ms=" .. string.format("%.0f", ms)
            end
        end
        local grey_text = ""
        if session_changed then
            grey_text = " | relocked_grey=" .. tostring(relocked_grey)
        end
        log_write(log_stamp() .. " | " .. IDENT .. " | apply"
            .. " | session=" .. tostring(sid)
            .. " | name=" .. log_clean(cur.name or (encl.names or {})[sid] or "")
            .. " | mode=" .. (creative == nil and "unknown" or (is_creative and "creative" or "normal"))
            .. " | unlocked=" .. tostring(unlocked_count)
            .. " | locked=" .. tostring(locked_count)
            .. grey_text
            .. " | participant=" .. participant_key()
            .. ms_text)
    end
end

core = { tick = tick, log_error = log_error }
_G[CORE_KEY] = core

local ok_apply, err_apply = xpcall(core.tick, function(err)
    return tostring(err) .. "\n" .. (debug and debug.traceback and debug.traceback() or "")
end)
if not ok_apply then
    core.log_error(err_apply)
end
