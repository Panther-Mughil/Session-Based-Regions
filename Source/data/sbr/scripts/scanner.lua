-- SBR 1.0.6 runtime scanner. Runs as its own chunk from both SBR timer
-- triggers, beside sbr.lua, quick_menus.lua and
-- watch.lua. Scripts run through ActionExecuteScript share one _G, but not
-- locals, so the helpers this chunk calls live here. It scans once per game
-- start; after an error or a missing mod-loader.log it retries on later
-- ticks, at most 5 tries, at least 2 s apart so close triggers cannot use
-- them up, then stops with one clear line. A
-- successful scan stops every later tick here.

local MAX_SCAN_TRIES = 5
local MIN_TRY_INTERVAL_S = 2
if _G.SBR_SCAN3_DONE then
    return
end
local prev_tries = tonumber(_G.SBR_SCAN3_TRIES) or 0
if prev_tries >= MAX_SCAN_TRIES then
    return
end
if prev_tries > 0 then
    local now_t = nil
    local ok_now, t_now = pcall(function() return os.time() end)
    if ok_now and type(t_now) == "number" then now_t = t_now end
    local last_try = tonumber(_G.SBR2_SCAN_LAST_TRY)
    if now_t ~= nil and last_try ~= nil
            and (now_t - last_try) < MIN_TRY_INTERVAL_S then
        return
    end
end
local ok_now, t_now = pcall(function() return os.time() end)
if ok_now and type(t_now) == "number" then
    _G.SBR2_SCAN_LAST_TRY = t_now
end
local scan_attempt = prev_tries + 1
_G.SBR_SCAN3_TRIES = scan_attempt
--
--
-- One job only: read every loaded mod's data/sbr/enclave.json (format 3) and
-- data/sbr/addons.json from the roots named in
-- mod-loader.log, validate them strictly as plain JSON data, refuse any file
-- with a mistake, merge add-ons and publish
-- the Enclave tables in _G.SBR_RUNTIME_SCAN.enclaves.
--
-- There is no base-game scan, no construction-menu scan, no host hide set and
-- no asset-XML reading in 1.0.6. A GUID below 1,000,000,000 is a base-game
-- number: refused in item lists and protected, allowed in population_levels,
-- switch conditions and never_lock. SBR does not check that a GUID exists in
-- the Enclave mod, so the mod's author checks that. Files use the SBR2_ prefix.
-- mod, so the mod's author checks that. Files use the SBR2_ prefix.

local function log_stamp()
    local ok, s = pcall(function() return os.date("%Y-%m-%d %H:%M:%S") end)
    if ok and type(s) == "string" and s ~= "" then return s end
    return "0000-00-00 00:00:00"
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

-- The log folder is probed once per game start, even across scan retries.
-- The log folder is probed once per game start, even across scan retries.
local LOG_STATE = _G.SBR2_SCAN_LOG_STATE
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
    _G.SBR2_SCAN_LOG_STATE = LOG_STATE
end

local SCAN_OUT_DIR = os.getenv("SBR_SCAN3_OUT_DIR") or LOG_STATE.dir

local function scan_log(token, detail)
    local line = log_stamp() .. " | sbr | " .. tostring(token)
        .. (detail and (" " .. tostring(detail)) or "")
    if LOG_STATE.no_write then return end
    pcall(function()
        local f = io.open(SCAN_OUT_DIR .. "/SBR2_log.txt", "a")
        if f then
            f:write(line .. "\n")
            f:close()
        end
    end)
end

-- Every own GUID is at least 1,000,000,000. All 96,102 vanilla GUIDs in the
-- extracted game data are 25,000,244 or below. tier_good is the goods list and
-- may name a shared submod good with an older number, such as shared Rice
-- (1440200).
local MIN_MOD_GUID = 1000000000

-- ---------------------------------------------------------------------------
-- Mod discovery from mod-loader.log (roots only; no base-game or menu scan).
-- ---------------------------------------------------------------------------
local function getenv(name)
    local ok, v = pcall(function() return os.getenv(name) end)
    if ok and type(v) == "string" and v ~= "" then return v end
    return nil
end

local function find_mod_loader_log(physical)
    local candidates = {}
    local env_log = getenv("SBR_SCAN3_LOADER_LOG")
    if env_log then candidates[#candidates + 1] = env_log end
    local userprofile = getenv("USERPROFILE")
    if userprofile then
        local base = userprofile:gsub("[/\\]+$", "")
        candidates[#candidates + 1] = base .. "/Documents/Anno 1800/log/mod-loader.log"
        candidates[#candidates + 1] = base .. "/Documents/Anno 1800/logs/mod-loader.log"
        candidates[#candidates + 1] = base .. "/OneDrive/Documents/Anno 1800/log/mod-loader.log"
    end
    local onedrive = getenv("OneDrive")
    if onedrive then
        local base = onedrive:gsub("[/\\]+$", "")
        candidates[#candidates + 1] = base .. "/Documents/Anno 1800/log/mod-loader.log"
    end
    candidates[#candidates + 1] = "C:\\users\\steamuser/Documents/Anno 1800/log/mod-loader.log"
    candidates[#candidates + 1] = "C:\\users\\steamuser/Documents/Anno 1800/logs/mod-loader.log"
    candidates[#candidates + 1] = "C:\\Users\\Public/Documents/Anno 1800/log/mod-loader.log"
    -- Field evidence for the loader's <install>/logs folder (the game's
    -- logs directory exists beside the install); relative to the game's
    -- working directory (Bin/Win64, so two levels up is the install root).
    candidates[#candidates + 1] = "logs/mod-loader.log"
    candidates[#candidates + 1] = "../logs/mod-loader.log"
    candidates[#candidates + 1] = "../../logs/mod-loader.log"
    local tried = {}
    for _, path in ipairs(candidates) do
        tried[#tried + 1] = path
        local ok, f = pcall(function()
            local fp = physical and physical(path) or path
            return io.open(fp, "rb")
        end)
        if ok and f then
            pcall(function() f:close() end)
            return path, tried
        end
    end
    return nil, tried
end

local scan3_published = false
local scan3_skipped = false
local scan3_fail_reason = nil
local ok_scan, err_scan = xpcall(function()
    local function slash(p) return (p:gsub("\\", "/")) end
    local function collapse(p)
        p = slash(p)
        local drive = p:match("^(%a:)/")
        local body = p
        local is_abs = false
        if drive then
            body = p:sub(4)
        elseif p:sub(1, 1) == "/" then
            is_abs = true
            body = p:sub(2)
        end
        local parts = {}
        for seg in body:gmatch("[^/]+") do
            if seg == ".." then
                if #parts > 0 and parts[#parts] ~= ".." then
                    table.remove(parts)
                elseif not drive and not is_abs then
                    parts[#parts + 1] = ".."
                end
            elseif seg ~= "." then
                parts[#parts + 1] = seg
            end
        end
        local res = table.concat(parts, "/")
        if drive then return drive .. "/" .. res end
        if is_abs then return "/" .. res end
        return res
    end
    local function dirname(p)
        local i = p:match("^.*()/")
        if not i then return "." end
        if i == 1 then return "/" end
        return p:sub(1, i - 1)
    end
    local LOWER_CACHE = {}
    local function lower(s)
        local v = LOWER_CACHE[s]
        if v == nil then
            v = s:gsub("%u", string.lower)
            if #s <= 64 then LOWER_CACHE[s] = v end
        end
        return v
    end

    local function encode_utf8(n)
        if type(n) ~= "number" or n < 0 or n > 0x10FFFF or n ~= math.floor(n) then return "" end
        if n < 0x80 then return string.char(n) end
        if n < 0x800 then
            return string.char(0xC0 + math.floor(n / 0x40), 0x80 + (n % 0x40))
        end
        if n < 0x10000 then
            return string.char(0xE0 + math.floor(n / 0x1000),
                0x80 + (math.floor(n / 0x40) % 0x40), 0x80 + (n % 0x40))
        end
        return string.char(0xF0 + math.floor(n / 0x40000),
            0x80 + (math.floor(n / 0x1000) % 0x40),
            0x80 + (math.floor(n / 0x40) % 0x40), 0x80 + (n % 0x40))
    end

    local OFF_GAME = os.getenv("SBR_SCAN3_GAME_ROOT")
    local OFF_DRIVE = os.getenv("SBR_SCAN3_DRIVE_C")
    local OFF_CASEMAP_PATH = os.getenv("SBR_SCAN3_CASEMAP")
    local CASEMAP = nil
    local function load_casemap()
        CASEMAP = {}
        if not OFF_CASEMAP_PATH then return end
        local f = io.open(OFF_CASEMAP_PATH, "rb")
        if not f then return end
        local text = f:read("*a") or ""
        f:close()
        for low, real in text:gmatch("([^\t\n]+)\t([^\n]+)") do
            CASEMAP[low] = real
        end
    end
    local function physical(raw)
        if not OFF_GAME then return raw end
        local p = slash(raw)
        if p:sub(1, 1) == "/" then return p end
        if lower(p:sub(1, 3)) == "c:/" then
            if not OFF_DRIVE or OFF_DRIVE == "" then return raw end
            return OFF_DRIVE .. "/" .. p:sub(4)
        end
        return OFF_GAME .. "/" .. p
    end

    local function decode_text(s)
        if type(s) ~= "string" or #s < 2 then return s end
        local b1, b2 = s:byte(1), s:byte(2)
        if not ((b1 == 0xFF and b2 == 0xFE) or (b1 == 0xFE and b2 == 0xFF)) then
            return s
        end
        local big = (b1 == 0xFE)
        local out = {}
        local i = 3
        local n = #s
        while i + 1 <= n do
            local x, y = s:byte(i), s:byte(i + 1)
            local cp
            if big then cp = x * 256 + y else cp = y * 256 + x end
            i = i + 2
            if cp >= 0xD800 and cp <= 0xDBFF and i + 1 <= n then
                local x2, y2 = s:byte(i), s:byte(i + 1)
                local lo
                if big then lo = x2 * 256 + y2 else lo = y2 * 256 + x2 end
                if lo >= 0xDC00 and lo <= 0xDFFF then
                    cp = 0x10000 + (cp - 0xD800) * 0x400 + (lo - 0xDC00)
                    i = i + 2
                end
            end
            out[#out + 1] = encode_utf8(cp)
        end
        return table.concat(out)
    end

    local function open_read(p)
        local phys = physical(p)
        local ok, f = pcall(function() return io.open(phys, "rb") end)
        if not (ok and f) then
            if OFF_CASEMAP_PATH then
                if not CASEMAP then load_casemap() end
                local real = CASEMAP and CASEMAP[lower(phys)]
                if real then
                    ok, f = pcall(function() return io.open(real, "rb") end)
                end
            end
        end
        if not (ok and f) then return nil end
        local okr, s = pcall(function() return f:read("*a") end)
        pcall(function() f:close() end)
        if okr and type(s) == "string" then
            local b1, b2 = s:byte(1), s:byte(2)
            if (b1 == 0xFF and b2 == 0xFE) or (b1 == 0xFE and b2 == 0xFF) then
                s = decode_text(s)
            end
            return s
        end
        return nil
    end

    local loader_path, loader_tried = find_mod_loader_log(physical)
    local loader_text = loader_path and open_read(loader_path) or nil
    if not loader_text then
        scan3_skipped = true
        scan3_fail_reason = "reason=no_mod_loader_log message="
            .. "SBR could not find mod-loader.log, so no Enclave files were read; tried="
            .. table.concat(loader_tried or {}, " ; ")
        return
    end
    local lines = {}
    for raw in loader_text:gmatch("[^\n]+") do
        lines[#lines + 1] = (raw:gsub("\r$", ""))
    end
    local block_start = 1
    for i = 1, #lines do
        if lines[i]:find("Load mods", 1, true) then block_start = i end
    end
    local roots, seen_root = {}, {}
    for i = block_start, #lines do
        if lines[i]:find("] Load [", 1, true) then
            local fp = lines[i]:match(".* from (.+)$")
            if fp then
                fp = slash(fp)
                if not seen_root[fp] then
                    seen_root[fp] = true
                    roots[#roots + 1] = fp
                end
            end
        end
    end

    local function folder_name(p)
        p = slash(p):gsub("/+$", "")
        return p:match("([^/]+)$") or p
    end
    local function strip_jsonc(t)
        if t:sub(1, 3) == "\239\187\191" then t = t:sub(4) end
        if not t:find("//", 1, true) and not t:find("/*", 1, true) then
            return t
        end
        local out = {}
        local i, n = 1, #t
        while i <= n do
            local j = t:find("[\"'/]", i)
            if not j then
                out[#out + 1] = t:sub(i)
                break
            end
            if j > i then out[#out + 1] = t:sub(i, j - 1) end
            local b = t:byte(j)
            if b == 47 then
                local b2 = t:byte(j + 1)
                if b2 == 47 then
                    local e = t:find("\n", j + 2, true)
                    i = e or (n + 1)
                elseif b2 == 42 then
                    local e = t:find("*/", j + 2, true)
                    i = e and (e + 2) or (n + 1)
                else
                    out[#out + 1] = "/"
                    i = j + 1
                end
            else
                local q = b == 34 and "\"" or "'"
                local k = t:find(q, j + 1, true)
                while k do
                    local bs = 0
                    local p = k - 1
                    while p > j and t:byte(p) == 92 do
                        bs = bs + 1
                        p = p - 1
                    end
                    if bs % 2 == 0 then break end
                    k = t:find(q, k + 1, true)
                end
                if k then
                    out[#out + 1] = t:sub(j, k)
                    i = k + 1
                else
                    out[#out + 1] = t:sub(j)
                    i = n + 1
                end
            end
        end
        return table.concat(out)
    end
    local function read_mod_id(root)
        local t = open_read(root .. "/modinfo.jsonc")
        if not t then t = open_read(root .. "/modinfo.json") end
        if not t then return folder_name(root), "0", {} end
        t = strip_jsonc(t)
        local mid = t:match('"ModID"%s*:%s*"([^"]*)"')
        local ver = t:match('"Version"%s*:%s*"([^"]*)"') or "0"
        if not mid or mid == "" then mid = folder_name(root) end
        return mid, ver, {}
    end
    local function version_key(v)
        local out = {}
        for part in tostring(v):gmatch("%d+") do out[#out + 1] = tonumber(part) end
        return out
    end
    local function version_gt(a, b)
        local ka, kb = version_key(a), version_key(b)
        for i = 1, math.max(#ka, #kb) do
            local x, y = ka[i] or 0, kb[i] or 0
            if x ~= y then return x > y end
        end
        return false
    end
    -- Look for an Enclave or add-on file FIRST; read modinfo only for a root
    -- where one exists. Base-game data and other mod files are never read.
    local all_roots = {}
    for i = 1, #roots do
        all_roots[#all_roots + 1] = slash(roots[i]):gsub("/+$", "")
    end
    local modinfo_cache = {}
    local function mod_record_for(root)
        local cached = modinfo_cache[root]
        if cached then return cached end
        local mid, ver = read_mod_id(root)
        local rec = { path = root, root = root, mod_id = mid, version = ver }
        modinfo_cache[root] = rec
        return rec
    end
    local mods_list, mods_by_id = {}, {}
    for _, root in ipairs(all_roots) do
        local et = open_read(root .. "/data/sbr/enclave.json")
        local at = open_read(root .. "/data/sbr/addons.json")
        if et ~= nil or at ~= nil then
            local base = mod_record_for(root)
            local mid, ver = base.mod_id, base.version
            if mid then
                local existing = mods_by_id[mid]
                local rec = {
                    path = root, root = root, mod_id = mid, version = ver,
                    enclave_text = et, addons_text = at,
                }
                if not existing then
                    mods_by_id[mid] = rec
                    mods_list[#mods_list + 1] = rec
                elseif version_gt(ver, existing.version) then
                    mods_by_id[mid] = rec
                    for i = 1, #mods_list do if mods_list[i].mod_id == mid then mods_list[i] = rec end end
                end
            end
        end
    end

    -- -----------------------------------------------------------------------
    -- Enclave file reader (data only), format 3, strict.
    -- -----------------------------------------------------------------------
    local ENCLAVE_MAX_BYTES = 262144
    local SUPPORTED_ENCLAVE_FORMAT = 3
    -- The six shared Mod1 Network items and their default level.
    local NETWORK_ITEMS = {
        dirt_road = 2001229801,
        brick_road = 2001229802,
        snow_road = 2001229807,
        quay = 2001229803,
        railway = 2001229805,
        canal = 2001229806,
    }
    local NETWORK_DEFAULT = {
        dirt_road = "start",
        brick_road = "start",
        snow_road = "never",
        quay = "never",
        railway = "never",
        canal = "never",
    }
    local NETWORK_NAMES = {
        "dirt_road", "brick_road", "snow_road", "quay", "railway", "canal",
    }

    local function enclave_log(token, detail)
        scan_log(token, detail)
    end

    -- Small strict JSON decoder (data only). Arrays carry a marker metatable
    -- and null carries its own marker so an empty list, an object and a null
    -- stay distinguishable. Duplicate keys and syntax problems carry a line.
    local JSON_ARRAY = {}
    local JSON_NULL = {}
    local function is_json_array(t)
        return type(t) == "table" and getmetatable(t) == JSON_ARRAY
    end
    local function is_json_object(t)
        return type(t) == "table" and t ~= JSON_NULL
            and getmetatable(t) ~= JSON_ARRAY
    end
    local function is_null(v) return v == JSON_NULL end

    local function json_decode_impl(text)
        local pos, len = 1, #text
        local dups = {}
        local function line_at(p)
            local line = 1
            local i = 1
            while true do
                local nl = text:find("\n", i, true)
                if not nl or nl >= p then break end
                line = line + 1
                i = nl + 1
            end
            return line
        end
        local function fail(msg) error({ json_err = msg, line = line_at(pos) }, 0) end
        local function skip_ws()
            while pos <= len do
                local b = text:byte(pos)
                if b == 32 or b == 9 or b == 10 or b == 13 then pos = pos + 1
                else break end
            end
        end
        local function parse_string()
            pos = pos + 1
            local out = {}
            while pos <= len do
                local b = text:byte(pos)
                if b == 34 then pos = pos + 1 return table.concat(out) end
                if b == 92 then
                    pos = pos + 1
                    if pos > len then fail("bad escape") end
                    local e = text:sub(pos, pos)
                    if e == '"' or e == "\\" or e == "/" then out[#out + 1] = e
                    elseif e == "b" then out[#out + 1] = "\b"
                    elseif e == "f" then out[#out + 1] = "\f"
                    elseif e == "n" then out[#out + 1] = "\n"
                    elseif e == "r" then out[#out + 1] = "\r"
                    elseif e == "t" then out[#out + 1] = "\t"
                    elseif e == "u" then
                        local h = text:sub(pos + 1, pos + 4)
                        if not h:match("^%x%x%x%x$") then fail("bad unicode escape") end
                        local n = tonumber(h, 16)
                        pos = pos + 4
                        if n >= 0xD800 and n <= 0xDBFF then
                            local h2 = text:match("^\\u(%x%x%x%x)", pos + 1)
                            if h2 then
                                local n2 = tonumber(h2, 16)
                                if n2 >= 0xDC00 and n2 <= 0xDFFF then
                                    n = 0x10000 + (n - 0xD800) * 0x400 + (n2 - 0xDC00)
                                    pos = pos + 6
                                end
                            end
                        end
                        out[#out + 1] = encode_utf8(n)
                    else fail("bad escape") end
                    pos = pos + 1
                else
                    if b < 32 then fail("control character in string") end
                    local s = pos
                    while pos <= len do
                        local c = text:byte(pos)
                        if c == 34 or c == 92 or c < 32 then break end
                        pos = pos + 1
                    end
                    out[#out + 1] = text:sub(s, pos - 1)
                end
            end
            fail("unterminated string")
        end
        local parse_value
        local function parse_array(depth)
            pos = pos + 1
            local arr = setmetatable({}, JSON_ARRAY)
            skip_ws()
            if text:byte(pos) == 93 then pos = pos + 1 return arr end
            local idx = 0
            while pos <= len do
                skip_ws()
                idx = idx + 1
                arr[idx] = parse_value(depth + 1)
                skip_ws()
                local b = text:byte(pos)
                if b == 44 then pos = pos + 1
                elseif b == 93 then pos = pos + 1 return arr
                else fail("expected , or ]") end
            end
            fail("unterminated array")
        end
        local function parse_object(depth)
            pos = pos + 1
            local obj = {}
            local key_lines = {}
            skip_ws()
            if text:byte(pos) == 125 then pos = pos + 1 return obj end
            while pos <= len do
                skip_ws()
                if text:byte(pos) ~= 34 then fail("expected key") end
                local key_line = line_at(pos)
                local key = parse_string()
                skip_ws()
                if text:byte(pos) ~= 58 then fail("expected :") end
                pos = pos + 1
                skip_ws()
                local value = parse_value(depth + 1)
                if key_lines[key] ~= nil then
                    dups[#dups + 1] = {
                        reason = "duplicate_key", key = key, value = value,
                        detail = "line " .. tostring(key_line),
                    }
                end
                key_lines[key] = key_line
                obj[key] = value
                skip_ws()
                local b = text:byte(pos)
                if b == 44 then pos = pos + 1
                elseif b == 125 then pos = pos + 1 return obj
                else fail("expected comma or close object") end
            end
            fail("unterminated object")
        end
        parse_value = function(depth)
            if depth > 64 then fail("too deep") end
            skip_ws()
            local b = text:byte(pos)
            if b == 123 then return parse_object(depth) end
            if b == 91 then return parse_array(depth) end
            if b == 34 then return parse_string() end
            if b == 116 and text:sub(pos, pos + 3) == "true" then pos = pos + 4 return true end
            if b == 102 and text:sub(pos, pos + 4) == "false" then pos = pos + 5 return false end
            if b == 110 and text:sub(pos, pos + 3) == "null" then pos = pos + 4 return JSON_NULL end
            local num = text:match("^-?%d+%.?%d*[eE][+-]?%d+", pos)
                or text:match("^-?%d+%.?%d*", pos)
            if num then
                pos = pos + #num
                local v = tonumber(num)
                if not v then fail("bad number") end
                return v
            end
            fail("unexpected character")
        end
        skip_ws()
        if pos > len then fail("empty") end
        local v = parse_value(0)
        skip_ws()
        if pos <= len then fail("trailing data") end
        return v, dups
    end

    local function json_decode(text)
        local ok, res, dups = pcall(json_decode_impl, text)
        if not ok then
            local err = res
            if type(err) == "table" and err.json_err then
                return nil, err.json_err .. " at line " .. tostring(err.line or 1), nil
            end
            return nil, tostring(err), nil
        end
        return res, nil, dups
    end

    -- A short readable value for a log line, never longer than 60 chars.
    local function fmt_value(v, depth)
        depth = depth or 0
        if v == nil or v == JSON_NULL then return "null" end
        local tv = type(v)
        if tv == "string" then
            local s = v:gsub('"', '\\"'):gsub("[\r\n]+", " ")
            if #s > 60 then s = s:sub(1, 57) .. "..." end
            return '"' .. s .. '"'
        end
        if tv == "number" or tv == "boolean" then return tostring(v) end
        if tv == "table" then
            if depth >= 1 then
                if is_json_array(v) then return "[...]" end
                return "{...}"
            end
            local parts = {}
            if is_json_array(v) then
                for i = 1, #v do
                    if i > 4 then parts[#parts + 1] = "..."; break end
                    parts[#parts + 1] = fmt_value(v[i], depth + 1)
                end
                return "[" .. table.concat(parts, ",") .. "]"
            end
            local keys = {}
            for k in pairs(v) do keys[#keys + 1] = tostring(k) end
            table.sort(keys)
            for i, k in ipairs(keys) do
                if i > 4 then parts[#parts + 1] = "..."; break end
                parts[#parts + 1] = k .. ":" .. fmt_value(v[k], depth + 1)
            end
            return "{" .. table.concat(parts, ",") .. "}"
        end
        return tostring(v)
    end

    local function raw_guid_digits(v)
        if type(v) == "number" then
            if v ~= math.floor(v) or v <= 0 then return nil end
            return string.format("%.0f", v)
        elseif type(v) == "string" then
            local s = v:match("^%s*(%d+)%s*$")
            if not s then return nil end
            local n = tonumber(s)
            if not n then return nil end
            return string.format("%d", n)
        end
        return nil
    end
    local function guid_text(v)
        local s = raw_guid_digits(v)
        if not s then return nil end
        if #s < 7 or #s > 10 then return nil end
        local n = tonumber(s)
        if not n then return nil end
        -- Reserved: SBR's own GUID block.
        if (n >= 2001229800 and n <= 2001229999) then return nil end
        return string.format("%d", n)
    end
    local function base_game_guid_text(v)
        local s = raw_guid_digits(v)
        if not s or #s > 10 then return nil end
        local n = tonumber(s)
        if not n or n <= 0 or n >= MIN_MOD_GUID then return nil end
        return string.format("%d", n)
    end
    -- Old format 2 names, each with the format 3 name to use instead.
    -- Older spellings are assembled so no removed name appears in Source.
    local OLD_OWN_KEY = "own" .. "_trigger"
    local OLD_OPENED_KEY = "opened" .. "_by_my_mod"
    local OLD_ENCLAVE_KEYS = {
        tiers = "population_levels",
        start = "open_at_start",
        entry = "open_at_start",
        population = "open_at_population",
        flags = "open_by_switch",
        [OLD_OWN_KEY] = "open_by_trigger",
        [OLD_OPENED_KEY] = "open_by_trigger",
        network = "roads",
        tier_good = "never_lock",
    }
    local REMOVED_ENCLAVE_KEYS = {
        keep_visible = true, host = true, region = true,
        mod_name = true, format = true, format_version = true,
    }
    local ALLOWED_ENCLAVE_KEYS = {
        sbr_enclave_format = true, mod_id = true, name = true, session = true,
        population_levels = true, tabs = true, open_at_start = true,
        open_at_population = true, open_by_switch = true, open_when_all = true,
        never_lock = true, open_by_trigger = true, protected = true,
        about = true, roads = true,
    }
    local OLD_ROW_KEYS = { tier = "level", guids = "items", flag = "switch" }
    local OLD_NEED_KEYS = { tier = "level", flag = "switch" }

    local function new_error_list()
        local errors = {}
        local function add(reason, key, value, detail)
            errors[#errors + 1] = {
                reason = reason, key = key, value = value, detail = detail,
            }
        end
        return errors, add
    end

    local function describe_bad_key(add, path, key, value, old_map, removed_map, detail_suffix)
        local old = old_map[key]
        if old then
            add("old_key", path, value, "use " .. old .. (detail_suffix or ""))
        elseif removed_map[key] then
            add("removed_key", path, value, "remove it" .. (detail_suffix or ""))
        else
            add("unknown_key", path, value, nil)
        end
    end

    local function validate_levels(add, raw, path, dest_tiers, dest_names, seen_guids, target_guids)
        if raw == nil then return end
        if not is_json_object(raw) then
            add("bad_population_levels", path, raw, "expected an object of name to GUID")
            return
        end
        local names = {}
        for k in pairs(raw) do names[#names + 1] = k end
        table.sort(names)
        for _, tname in ipairs(names) do
            local tval = raw[tname]
            local p = path .. "." .. tostring(tname)
            if type(tname) ~= "string" or not tname:match("^[%a_][%w_]*$")
                    or tname:find("-", 1, true) then
                add("bad_level_name", p, tval)
            elseif is_null(tval) then
                add("null_value", p, tval)
            else
                local rawg = raw_guid_digits(tval)
                if rawg and tonumber(rawg) < MIN_MOD_GUID then
                    -- Base-game population level: shared, never claimed.
                    local g = base_game_guid_text(tval)
                    if not g then
                        add("bad_guid", p, tval)
                    else
                        dest_tiers[tname] = g
                        dest_names[#dest_names + 1] = tname
                    end
                else
                    local g = guid_text(tval)
                    if not g then
                        add("bad_guid", p, tval)
                    elseif seen_guids[g] then
                        add("duplicate_guid", p, tval, "already " .. tostring(seen_guids[g]))
                    elseif target_guids and target_guids[g] then
                        add("duplicate_guid", p, tval, "already in the Enclave")
                    else
                        seen_guids[g] = path .. "." .. tname
                        dest_tiers[tname] = g
                        dest_names[#dest_names + 1] = tname
                    end
                end
            end
        end
    end

    local function validate_enclave_doc(doc, opts, pre_errors)
        local errors = pre_errors or {}
        local function add(reason, key, value, detail)
            errors[#errors + 1] = {
                reason = reason, key = key, value = value, detail = detail,
            }
        end
        if not is_json_object(doc) then
            add("not_object", "file", "not an object", "the file must hold one JSON object")
            return nil, errors
        end

        local top_keys = {}
        for k in pairs(doc) do top_keys[#top_keys + 1] = k end
        table.sort(top_keys, function(a, b) return tostring(a) < tostring(b) end)
        for _, key in ipairs(top_keys) do
            if not ALLOWED_ENCLAVE_KEYS[key] then
                describe_bad_key(add, key, key, doc[key], OLD_ENCLAVE_KEYS, REMOVED_ENCLAVE_KEYS)
            end
        end

        local version = doc.sbr_enclave_format
        if version == nil then
            add("missing_field", "sbr_enclave_format", nil, "the file needs sbr_enclave_format 3, see docs/guide.md")
        elseif is_null(version) or type(version) ~= "number" or version ~= math.floor(version) then
            add("bad_format", "sbr_enclave_format", version, "only the number 3 is accepted")
        elseif version == 2 or version < 3 then
            add("old_format", "sbr_enclave_format", version,
                "format " .. tostring(version) .. " is not supported; this file needs format 3, see docs/guide.md")
        elseif version ~= SUPPORTED_ENCLAVE_FORMAT then
            add("unsupported_format", "sbr_enclave_format", version, "only format 3 is accepted, see docs/guide.md")
        end

        local mod_id = doc.mod_id
        if mod_id == nil then
            add("missing_field", "mod_id", nil, "mod_id is required")
        elseif type(mod_id) ~= "string" or not mod_id:match("^[%w_]+$")
                or mod_id:find("-", 1, true) then
            add("mod_id_mismatch", "mod_id", mod_id, "expected=" .. tostring(opts.mod.mod_id))
            mod_id = nil
        elseif mod_id ~= opts.mod.mod_id then
            add("mod_id_mismatch", "mod_id", mod_id, "expected=" .. tostring(opts.mod.mod_id))
            mod_id = nil
        end

        local rec = {
            path = opts.path, mod_id = mod_id or opts.mod.mod_id,
            region = "Mod1", holding_mod = opts.mod,
            tiers = {}, tier_names = {}, tabs = {}, start = {}, entry = {},
            population = {}, tier_good = {}, open_by_trigger = {},
            when_all = {}, flags = {}, protected = {}, warnings = {},
        }
        if doc.name == nil then
            add("missing_field", "name", nil, "name is required")
        elseif is_null(doc.name) or type(doc.name) ~= "string" or doc.name == "" then
            add("bad_name", "name", doc.name, "name must be a non-empty string")
        else
            rec.name = doc.name
        end

        if doc.session == nil then
            add("missing_field", "session", nil, "session is required")
        elseif is_null(doc.session) then
            add("null_value", "session", doc.session)
        else
            local sraw = raw_guid_digits(doc.session)
            if sraw and tonumber(sraw) < MIN_MOD_GUID then
                add("base_game_guid", "session", doc.session)
            else
                local sid = guid_text(doc.session)
                if not sid then
                    add("bad_guid", "session", doc.session)
                else
                    rec.session = sid
                end
            end
        end

        if doc.about ~= nil then
            if is_null(doc.about) or type(doc.about) ~= "string" then
                add("bad_about", "about", doc.about, "about must be a string")
            end
        end

        validate_levels(add, doc.population_levels, "population_levels",
            rec.tiers, rec.tier_names, {}, nil)

        -- roads: exactly six names. Unknown names are refused; values are
        -- "start", "never" or { "level": name, "count": N }.
        local net = doc.roads
        if net ~= nil then
            if is_null(net) or not is_json_object(net) then
                add("bad_roads", "roads", net, "roads must be an object")
                net = {}
            else
                local rnames = {}
                for k in pairs(net) do rnames[#rnames + 1] = k end
                table.sort(rnames)
                for _, nname in ipairs(rnames) do
                    if not NETWORK_ITEMS[nname] then
                        add("unknown_road", "roads." .. tostring(nname), net[nname],
                            "the road names are dirt_road, brick_road, snow_road, quay, railway, canal")
                    end
                end
            end
        end
        net = net or {}
        rec.network = {}
        for _, nname in ipairs(NETWORK_NAMES) do
            local item = NETWORK_ITEMS[nname]
            local rule = net[nname]
            if rule == nil then rule = NETWORK_DEFAULT[nname] end
            local row = { item = item, level = 0, count = 0 }
            local p = "roads." .. nname
            if rule == "never" then
                row.count = -1
            elseif rule == "start" then
                row.count = 0
            elseif is_json_object(rule) then
                local rkeys = {}
                for k in pairs(rule) do rkeys[#rkeys + 1] = k end
                table.sort(rkeys)
                for _, k in ipairs(rkeys) do
                    if k ~= "level" and k ~= "count" then
                        if OLD_ROW_KEYS[k] then
                            add("old_key", p .. "." .. k, rule[k], "use " .. OLD_ROW_KEYS[k])
                        else
                            add("unknown_key", p .. "." .. k, rule[k])
                        end
                    end
                end
                local lvl = rule.level
                if type(lvl) ~= "string" then
                    add("bad_roads", p .. ".level", lvl, "level must be a name from population_levels")
                elseif not rec.tiers[lvl] then
                    add("unknown_level", p .. ".level", lvl,
                        "name it in population_levels")
                end
                local c = rule.count
                if type(c) ~= "number" or c ~= math.floor(c) or c <= 0 then
                    add("bad_count", p .. ".count", c)
                end
                if type(lvl) == "string" and rec.tiers[lvl] then
                    row.level = tonumber(rec.tiers[lvl])
                    if type(c) == "number" then row.count = c end
                elseif type(c) == "number" and c > 0 then
                    row.count = c
                end
            else
                add("bad_roads", p, rule, 'expected "start", "never" or {"level","count"}')
            end
            rec.network[#rec.network + 1] = row
        end
        table.sort(rec.network, function(a, b) return a.item < b.item end)

        local claimed = {}
        local tabs_seen = {}
        local protected_seen = {}
        local function check_guid(section, path, v, allow_old, seen, label)
            if v == nil or is_null(v) then
                add("null_in_list", path, v)
                return nil
            end
            local raw = raw_guid_digits(v)
            if raw and tonumber(raw) < MIN_MOD_GUID then
                if not allow_old then
                    add("base_game_guid", path, v)
                    return nil
                end
                -- never_lock accepts every base-game number, any length.
                local g = base_game_guid_text(v)
                if not g then
                    add("bad_guid", path, v)
                    return nil
                end
                if seen[g] then
                    add("duplicate_guid", path, v,
                        "already " .. tostring(seen[g]))
                    return nil
                end
                seen[g] = label or section
                return tonumber(g)
            end
            local g = guid_text(v)
            if not g then
                add("bad_guid", path, v)
                return nil
            end
            if seen[g] then
                add("duplicate_guid", path, v,
                    "already " .. tostring(seen[g]))
                return nil
            end
            seen[g] = label or section
            return tonumber(g)
        end
        local function read_guid_list(section, path, raw, dest, allow_old, seen)
            if raw == nil then return end
            if is_null(raw) or not is_json_array(raw) then
                add("bad_list", path, raw, path .. " must be a list")
                return
            end
            for i = 1, #raw do
                local v = raw[i]
                local n = check_guid(section, path .. "[" .. i .. "]", v, allow_old, seen, section)
                if n then dest[#dest + 1] = n end
            end
        end
        local function check_switch(path, v)
            if v == nil or is_null(v) then
                add("null_in_list", path, v)
                return nil
            end
            local raw = raw_guid_digits(v)
            if raw and tonumber(raw) < MIN_MOD_GUID then
                local g = base_game_guid_text(v)
                if not g then
                    add("bad_guid", path, v)
                    return nil
                end
                return tonumber(g)
            end
            return check_guid("switch", path, v, false, claimed, "switch")
        end
        local function read_needs(path, raw, dest, level_lookup, claim_seen)
            if raw == nil then
                add("missing_field", path, nil, "needs is required")
                return
            end
            if is_null(raw) or not is_json_array(raw) then
                add("bad_list", path, raw, "needs must be a list")
                return
            end
            if #raw < 2 then
                add("too_few_needs", path, raw,
                    "open_when_all needs at least 2 conditions")
            end
            for i = 1, #raw do
                local need = raw[i]
                local b = path .. "[" .. i .. "]"
                if need == JSON_NULL then
                    add("null_in_list", b, need)
                elseif not is_json_object(need) then
                    add("bad_row", b, need, "expected an object")
                else
                    local keys = {}
                    for k in pairs(need) do keys[#keys + 1] = k end
                    table.sort(keys)
                    local bad_key = false
                    for _, k in ipairs(keys) do
                        if k ~= "level" and k ~= "count" and k ~= "switch" then
                            bad_key = true
                            if OLD_NEED_KEYS[k] then
                                add("old_key", b .. "." .. tostring(k), need[k],
                                    "use " .. OLD_NEED_KEYS[k])
                            else
                                add("unknown_key", b .. "." .. tostring(k), need[k])
                            end
                        end
                    end
                    local has_level = need.level ~= nil
                    local has_count = need.count ~= nil
                    local has_switch = need.switch ~= nil
                    if not bad_key and has_switch and not has_level and not has_count then
                        local fn = check_switch(b .. ".switch", need.switch)
                        if fn then dest[#dest + 1] = { kind = "switch", flag = fn } end
                    elseif not bad_key and has_level and has_count and not has_switch then
                        local lvl = need.level
                        local count = need.count
                        if type(lvl) ~= "string" then
                            add("bad_level", b .. ".level", lvl,
                                "level must be a name from population_levels")
                        elseif not level_lookup[lvl] then
                            add("unknown_level", b .. ".level", lvl)
                        end
                        if type(count) ~= "number" or count ~= math.floor(count)
                                or count <= 0 then
                            add("bad_count", b .. ".count", count)
                        end
                        if type(lvl) == "string" and level_lookup[lvl]
                                and type(count) == "number" then
                            dest[#dest + 1] = {
                                kind = "population",
                                level = tonumber(level_lookup[lvl]),
                                level_name = lvl, count = count,
                            }
                        end
                    elseif not bad_key then
                        add("bad_need", b, need,
                            'expected {"level","count"} or {"switch"}')
                    end
                end
            end
        end

        read_guid_list("tabs", "tabs", doc.tabs, rec.tabs, false, tabs_seen)
        read_guid_list("open_at_start", "open_at_start", doc.open_at_start,
            rec.start, false, claimed)
        read_guid_list("open_by_trigger", "open_by_trigger",
            doc.open_by_trigger, rec.open_by_trigger, false, claimed)

        if doc.open_at_population ~= nil then
            if is_null(doc.open_at_population) or not is_json_array(doc.open_at_population) then
                add("bad_list", "open_at_population", doc.open_at_population,
                    "open_at_population must be a list")
            else
                for i = 1, #doc.open_at_population do
                    local row = doc.open_at_population[i]
                    local base = "open_at_population[" .. i .. "]"
                    if row == JSON_NULL then
                        add("null_in_list", base, row)
                    elseif not is_json_object(row) then
                        add("bad_row", base, row, "expected an object")
                    else
                        local rkeys = {}
                        for k in pairs(row) do rkeys[#rkeys + 1] = k end
                        table.sort(rkeys)
                        for _, k in ipairs(rkeys) do
                            if k ~= "level" and k ~= "count" and k ~= "items" then
                                if OLD_ROW_KEYS[k] then
                                    add("old_key", base .. "." .. tostring(k), row[k],
                                        "use " .. OLD_ROW_KEYS[k])
                                else
                                    add("unknown_key", base .. "." .. tostring(k), row[k])
                                end
                            end
                        end
                        local lvl = row.level
                        if lvl == nil then
                            add("missing_field", base .. ".level", nil, "level is required")
                        elseif type(lvl) ~= "string" then
                            add("bad_level", base .. ".level", lvl,
                                "level must be a name from population_levels")
                        elseif not rec.tiers[lvl] then
                            add("unknown_level", base .. ".level", lvl,
                                "name it in population_levels")
                        end
                        local count = row.count
                        if type(count) ~= "number" or count ~= math.floor(count) or count <= 0 then
                            add("bad_count", base .. ".count", count)
                        end
                        local guids = {}
                        if row.items == nil then
                            add("missing_field", base .. ".items", nil, "items is required")
                        elseif is_null(row.items) or not is_json_array(row.items) then
                            add("bad_list", base .. ".items", row.items,
                                base .. ".items must be a list")
                        else
                            for j = 1, #row.items do
                                local v = row.items[j]
                                local n = check_guid("population", base .. ".items[" .. j .. "]",
                                    v, false, claimed, "population")
                                if n then guids[#guids + 1] = n end
                            end
                        end
                        if type(lvl) == "string" and rec.tiers[lvl]
                                and type(count) == "number" then
                            rec.population[#rec.population + 1] = {
                                tier = lvl, count = count, guids = guids,
                            }
                        end
                    end
                end
            end
        end

        if doc.open_by_switch ~= nil then
            if is_null(doc.open_by_switch) or not is_json_array(doc.open_by_switch) then
                add("bad_list", "open_by_switch", doc.open_by_switch,
                    "open_by_switch must be a list")
            else
                for i = 1, #doc.open_by_switch do
                    local row = doc.open_by_switch[i]
                    local base = "open_by_switch[" .. i .. "]"
                    if row == JSON_NULL then
                        add("null_in_list", base, row)
                    elseif not is_json_object(row) then
                        add("bad_row", base, row, "expected an object")
                    else
                        local rkeys = {}
                        for k in pairs(row) do rkeys[#rkeys + 1] = k end
                        table.sort(rkeys)
                        for _, k in ipairs(rkeys) do
                            if k ~= "switch" and k ~= "items" then
                                if OLD_ROW_KEYS[k] then
                                    add("old_key", base .. "." .. tostring(k), row[k],
                                        "use " .. OLD_ROW_KEYS[k])
                                else
                                    add("unknown_key", base .. "." .. tostring(k), row[k])
                                end
                            end
                        end
                        local fn = nil
                        if row.switch == nil then
                            add("missing_field", base .. ".switch", nil, "switch is required")
                        else
                            fn = check_switch(base .. ".switch", row.switch)
                        end
                        local guids = {}
                        if row.items == nil then
                            add("missing_field", base .. ".items", nil, "items is required")
                        elseif is_null(row.items) or not is_json_array(row.items) then
                            add("bad_list", base .. ".items", row.items,
                                base .. ".items must be a list")
                        else
                            for j = 1, #row.items do
                                local v = row.items[j]
                                local n = check_guid("switch", base .. ".items[" .. j .. "]",
                                    v, false, claimed, "switch")
                                if n then guids[#guids + 1] = n end
                            end
                        end
                        if fn then
                            rec.flags[#rec.flags + 1] = { flag = fn, guids = guids }
                        end
                    end
                end
            end
        end

        if doc.open_when_all ~= nil then
            if is_null(doc.open_when_all) or not is_json_array(doc.open_when_all) then
                add("bad_list", "open_when_all", doc.open_when_all,
                    "open_when_all must be a list")
            else
                for i = 1, #doc.open_when_all do
                    local row = doc.open_when_all[i]
                    local base = "open_when_all[" .. i .. "]"
                    if row == JSON_NULL then
                        add("null_in_list", base, row)
                    elseif not is_json_object(row) then
                        add("bad_row", base, row, "expected an object")
                    else
                        local rkeys = {}
                        for k in pairs(row) do rkeys[#rkeys + 1] = k end
                        table.sort(rkeys)
                        for _, k in ipairs(rkeys) do
                            if k ~= "needs" and k ~= "items" then
                                add("unknown_key", base .. "." .. tostring(k), row[k])
                            end
                        end
                        local needs = {}
                        read_needs(base .. ".needs", row.needs, needs, rec.tiers, claimed)
                        local guids = {}
                        if row.items == nil then
                            add("missing_field", base .. ".items", nil, "items is required")
                        elseif is_null(row.items) or not is_json_array(row.items) then
                            add("bad_list", base .. ".items", row.items,
                                base .. ".items must be a list")
                        else
                            for j = 1, #row.items do
                                local v = row.items[j]
                                local n = check_guid("open_when_all",
                                    base .. ".items[" .. j .. "]", v, false,
                                    claimed, "open_when_all")
                                if n then guids[#guids + 1] = n end
                            end
                        end
                        rec.when_all[#rec.when_all + 1] = { needs = needs, guids = guids }
                    end
                end
            end
        end

        read_guid_list("never_lock", "never_lock", doc.never_lock,
            rec.tier_good, true, claimed)
        read_guid_list("protected", "protected", doc.protected,
            rec.protected, false, protected_seen)

        if doc.protected == nil then
            local seen_protected = {}
            for _, list in ipairs({ rec.tabs, rec.start }) do
                for _, g in ipairs(list) do
                    if not seen_protected[g] then
                        seen_protected[g] = true
                        rec.protected[#rec.protected + 1] = g
                    end
                end
            end
        end

        -- Every tab must be opened by an opening list.
        local opened = {}
        for _, g in ipairs(rec.start) do opened[g] = true end
        for _, row in ipairs(rec.population) do
            for _, g in ipairs(row.guids) do opened[g] = true end
        end
        for _, row in ipairs(rec.flags) do
            for _, g in ipairs(row.guids) do opened[g] = true end
        end
        for _, row in ipairs(rec.when_all) do
            for _, g in ipairs(row.guids) do opened[g] = true end
        end
        for _, g in ipairs(rec.open_by_trigger) do opened[g] = true end
        for i, g in ipairs(rec.tabs) do
            if not opened[g] then
                add("tab_not_opened", "tabs[" .. i .. "]", g,
                    "add it to open_at_start, open_at_population, open_by_switch, open_when_all or open_by_trigger")
            end
        end

        -- The file must open at least one thing.
        local opens_any = #rec.start > 0 or #rec.open_by_trigger > 0
        if not opens_any then
            for _, row in ipairs(rec.population) do
                if #row.guids > 0 then opens_any = true break end
            end
        end
        if not opens_any then
            for _, row in ipairs(rec.flags) do
                if #row.guids > 0 then opens_any = true break end
            end
        end
        if not opens_any then
            for _, row in ipairs(rec.when_all) do
                if #row.guids > 0 then opens_any = true break end
            end
        end
        if not opens_any then
            add("opens_nothing", "open_at_start", nil,
                "list at least one thing to open in open_at_start, open_at_population, open_by_switch, open_when_all or open_by_trigger")
        end

        if #errors > 0 then return nil, errors end
        return rec, nil
    end

    -- -----------------------------------------------------------------------
    -- Add-on section reader (data only), format 3, strictly one section at a
    -- time. Any mistake refuses that whole section; other sections and the
    -- Enclave itself still load.
    -- -----------------------------------------------------------------------
    local OLD_ADDON_SECTION_KEYS = {
        tiers = "population_levels", start = "open_at_start", entry = "open_at_start",
        population = "open_at_population", flags = "open_by_switch",
        [OLD_OWN_KEY] = "open_by_trigger", [OLD_OPENED_KEY] = "open_by_trigger",
        network = "roads", tier_good = "never_lock",
    }
    local REMOVED_ADDON_SECTION_KEYS = {
        keep_visible = true, mod_name = true, format = true, format_version = true,
        host = true, region = true,
    }
    local ALLOWED_ADDON_SECTION_KEYS = {
        sbr_enclave_format = true, mod_id = true, adds_to = true,
        about = true, add = true, change = true, remove = true,
    }
    local OLD_ADDON_KEYS = {
        tiers = "population_levels", start = "open_at_start", entry = "open_at_start",
        population = "open_at_population", flags = "open_by_switch",
        [OLD_OWN_KEY] = "open_by_trigger", [OLD_OPENED_KEY] = "open_by_trigger",
        tier_good = "never_lock",
    }
    local ALLOWED_ADDON_KEYS = {
        population_levels = true, tabs = true, open_at_start = true,
        open_at_population = true, open_by_switch = true, open_when_all = true,
        never_lock = true, open_by_trigger = true,
    }
    local OLD_CHANGE_KEYS = { guid = "item" }
    local OLD_RULE_KEYS = { tier = "level", flag = "switch" }

    local function addon_switch_guid_check(add, path2, v)
        local raw = raw_guid_digits(v)
        if raw and tonumber(raw) < MIN_MOD_GUID then
            local g = base_game_guid_text(v)
            if not g then
                add("bad_guid", path2, v)
                return nil
            end
            return tonumber(g)
        end
        local g = guid_text(v)
        if not g then
            add("bad_guid", path2, v)
            return nil
        end
        return tonumber(g)
    end

    local function parse_addon_section(section, addon_mod, target_id, root_format,
            path, target_info)
        local errors, add = new_error_list()
        if not is_json_object(section) then
            add("not_object", "section", section)
            return nil, errors
        end
        local rec = {
            path = path, mod_id = addon_mod.mod_id, holding_mod = addon_mod,
            addon_id = addon_mod.mod_id, kind = "addon",
            tiers = {}, tier_names = {}, tabs = {}, start = {}, entry = {},
            population = {}, tier_good = {}, open_by_trigger = {},
            when_all = {}, flags = {}, change = {}, remove = {}, warnings = {},
        }
        target_info = target_info or {}
        local target_tiers = target_info.tiers or {}
        local target_tier_guids = target_info.tier_guids or {}
        local target_opened = target_info.opened or {}
        local target_available = target_info.available or {}

        local skeys = {}
        for k in pairs(section) do skeys[#skeys + 1] = k end
        table.sort(skeys, function(a, b) return tostring(a) < tostring(b) end)
        for _, key in ipairs(skeys) do
            if not ALLOWED_ADDON_SECTION_KEYS[key] then
                describe_bad_key(add, "section." .. tostring(key), key, section[key],
                    OLD_ADDON_SECTION_KEYS, REMOVED_ADDON_SECTION_KEYS, " inside add")
            end
        end

        local version = section.sbr_enclave_format
        if version == nil then version = root_format end
        if version == nil then
            add("missing_field", "sbr_enclave_format", nil, "the add-on needs sbr_enclave_format 3, see docs/guide.md")
        elseif is_null(version) or type(version) ~= "number" or version ~= math.floor(version) then
            add("bad_format", "sbr_enclave_format", version, "only the number 3 is accepted")
        elseif version == 2 or version < 3 then
            add("old_format", "sbr_enclave_format", version,
                "format " .. tostring(version) .. " is not supported; this file needs format 3, see docs/guide.md")
        elseif version ~= SUPPORTED_ENCLAVE_FORMAT then
            add("unsupported_format", "sbr_enclave_format", version, "only format 3 is accepted, see docs/guide.md")
        end
        if section.mod_id ~= nil then
            if type(section.mod_id) ~= "string" or not section.mod_id:match("^[%w_]+$")
                    or section.mod_id:find("-", 1, true) then
                add("mod_id_mismatch", "mod_id", section.mod_id,
                    "expected=" .. tostring(addon_mod.mod_id))
            elseif section.mod_id ~= addon_mod.mod_id then
                add("mod_id_mismatch", "mod_id", section.mod_id,
                    "expected=" .. tostring(addon_mod.mod_id))
            end
        end
        if section.adds_to ~= nil then
            if type(section.adds_to) ~= "string" or not section.adds_to:match("^[%w_]+$")
                    or section.adds_to:find("-", 1, true) then
                add("bad_adds_to", "adds_to", section.adds_to)
            elseif section.adds_to ~= target_id then
                add("adds_to_mismatch", "adds_to", section.adds_to,
                    "expected=" .. tostring(target_id))
            end
        end
        if section.about ~= nil then
            if is_null(section.about) or type(section.about) ~= "string" then
                add("bad_about", "about", section.about, "about must be a string")
            end
        end

        local add_tbl = section.add
        if add_tbl == nil then add_tbl = {} end
        if is_null(add_tbl) or not is_json_object(add_tbl) then
            add("bad_add", "add", add_tbl, "add must be an object")
            add_tbl = {}
        else
            local akeys = {}
            for k in pairs(add_tbl) do akeys[#akeys + 1] = k end
            table.sort(akeys, function(a, b) return tostring(a) < tostring(b) end)
            for _, key in ipairs(akeys) do
                if not ALLOWED_ADDON_KEYS[key] then
                    describe_bad_key(add, "add." .. tostring(key), key, add_tbl[key],
                        OLD_ADDON_KEYS, REMOVED_ADDON_SECTION_KEYS)
                end
            end
        end

        validate_levels(add, add_tbl.population_levels, "add.population_levels",
            rec.tiers, rec.tier_names, {}, target_tier_guids)

        local function level_lookup()
            local out = {}
            for k, v in pairs(target_tiers) do out[k] = v end
            for k, v in pairs(rec.tiers) do out[k] = v end
            return out
        end

        local claimed = {}
        local tabs_seen = {}
        local function check_guid(path2, v, allow_old, seen, label)
            if v == nil or is_null(v) then
                add("null_in_list", path2, v)
                return nil
            end
            local raw = raw_guid_digits(v)
            if raw and tonumber(raw) < MIN_MOD_GUID then
                if not allow_old then
                    add("base_game_guid", path2, v)
                    return nil
                end
                -- never_lock accepts every base-game number, any length.
                local g = base_game_guid_text(v)
                if not g then
                    add("bad_guid", path2, v)
                    return nil
                end
                if seen[g] then
                    add("duplicate_guid", path2, v, "already " .. tostring(seen[g]))
                    return nil
                end
                seen[g] = label or path2
                return tonumber(g)
            end
            local g = guid_text(v)
            if not g then
                add("bad_guid", path2, v)
                return nil
            end
            if seen[g] then
                add("duplicate_guid", path2, v, "already " .. tostring(seen[g]))
                return nil
            end
            seen[g] = label or path2
            return tonumber(g)
        end
        local function check_switch(path2, v)
            if v == nil or is_null(v) then
                add("null_in_list", path2, v)
                return nil
            end
            local raw = raw_guid_digits(v)
            if raw and tonumber(raw) < MIN_MOD_GUID then
                local g = base_game_guid_text(v)
                if not g then
                    add("bad_guid", path2, v)
                    return nil
                end
                return tonumber(g)
            end
            return check_guid(path2, v, false, claimed, "switch")
        end
        local function read_list(section_name, path2, raw, dest, allow_old, seen)
            if raw == nil then return end
            if is_null(raw) or not is_json_array(raw) then
                add("bad_list", path2, raw, path2 .. " must be a list")
                return
            end
            for i = 1, #raw do
                local v = raw[i]
                local n = check_guid(path2 .. "[" .. i .. "]", v, allow_old, seen, section_name)
                if n then dest[#dest + 1] = n end
            end
        end
        local function read_needs(path2, raw, dest, levels, claim_seen)
            if raw == nil then
                add("missing_field", path2, nil, "needs is required")
                return
            end
            if is_null(raw) or not is_json_array(raw) then
                add("bad_list", path2, raw, "needs must be a list")
                return
            end
            if #raw < 2 then
                add("too_few_needs", path2, raw,
                    "open_when_all needs at least 2 conditions")
            end
            for i = 1, #raw do
                local need = raw[i]
                local b = path2 .. "[" .. i .. "]"
                if need == JSON_NULL then
                    add("null_in_list", b, need)
                elseif not is_json_object(need) then
                    add("bad_row", b, need, "expected an object")
                else
                    local keys = {}
                    for k in pairs(need) do keys[#keys + 1] = k end
                    table.sort(keys)
                    local bad_key = false
                    for _, k in ipairs(keys) do
                        if k ~= "level" and k ~= "count" and k ~= "switch" then
                            bad_key = true
                            if OLD_NEED_KEYS[k] then
                                add("old_key", b .. "." .. tostring(k), need[k],
                                    "use " .. OLD_NEED_KEYS[k])
                            else
                                add("unknown_key", b .. "." .. tostring(k), need[k])
                            end
                        end
                    end
                    local has_level = need.level ~= nil
                    local has_count = need.count ~= nil
                    local has_switch = need.switch ~= nil
                    if not bad_key and has_switch and not has_level and not has_count then
                        local fn = nil
                        if claim_seen then
                            fn = check_switch(b .. ".switch", need.switch)
                        else
                            fn = addon_switch_guid_check(add, b .. ".switch", need.switch)
                        end
                        if fn then dest[#dest + 1] = { kind = "switch", flag = fn } end
                    elseif not bad_key and has_level and has_count and not has_switch then
                        local lvl = need.level
                        local count = need.count
                        if type(lvl) ~= "string" then
                            add("bad_level", b .. ".level", lvl,
                                "level must be a name from population_levels")
                        elseif not levels[lvl] then
                            add("unknown_level", b .. ".level", lvl)
                        end
                        if type(count) ~= "number" or count ~= math.floor(count)
                                or count <= 0 then
                            add("bad_count", b .. ".count", count)
                        end
                        if type(lvl) == "string" and levels[lvl]
                                and type(count) == "number" then
                            dest[#dest + 1] = {
                                kind = "population",
                                level = tonumber(levels[lvl]),
                                level_name = lvl, count = count,
                            }
                        end
                    elseif not bad_key then
                        add("bad_need", b, need,
                            'expected {"level","count"} or {"switch"}')
                    end
                end
            end
        end

        read_list("tabs", "add.tabs", add_tbl.tabs, rec.tabs, false, tabs_seen)
        read_list("open_at_start", "add.open_at_start", add_tbl.open_at_start,
            rec.start, false, claimed)
        read_list("open_by_trigger", "add.open_by_trigger", add_tbl.open_by_trigger,
            rec.open_by_trigger, false, claimed)

        local levels = level_lookup()
        local function level_known(name)
            return type(name) == "string" and levels[name] ~= nil
        end

        if add_tbl.open_at_population ~= nil then
            if is_null(add_tbl.open_at_population) or not is_json_array(add_tbl.open_at_population) then
                add("bad_list", "add.open_at_population", add_tbl.open_at_population,
                    "open_at_population must be a list")
            else
                for i = 1, #add_tbl.open_at_population do
                    local row = add_tbl.open_at_population[i]
                    local base = "add.open_at_population[" .. i .. "]"
                    if row == JSON_NULL then
                        add("null_in_list", base, row)
                    elseif not is_json_object(row) then
                        add("bad_row", base, row, "expected an object")
                    else
                        local rkeys = {}
                        for k in pairs(row) do rkeys[#rkeys + 1] = k end
                        table.sort(rkeys)
                        for _, k in ipairs(rkeys) do
                            if k ~= "level" and k ~= "count" and k ~= "items" then
                                if OLD_ROW_KEYS[k] then
                                    add("old_key", base .. "." .. tostring(k), row[k],
                                        "use " .. OLD_ROW_KEYS[k])
                                else
                                    add("unknown_key", base .. "." .. tostring(k), row[k])
                                end
                            end
                        end
                        local lvl = row.level
                        if lvl == nil then
                            add("missing_field", base .. ".level", nil, "level is required")
                        elseif type(lvl) ~= "string" then
                            add("bad_level", base .. ".level", lvl,
                                "level must be a name from population_levels")
                        elseif not level_known(lvl) then
                            add("unknown_level", base .. ".level", lvl)
                        end
                        local count = row.count
                        if type(count) ~= "number" or count ~= math.floor(count) or count <= 0 then
                            add("bad_count", base .. ".count", count)
                        end
                        local guids = {}
                        if row.items == nil then
                            add("missing_field", base .. ".items", nil, "items is required")
                        elseif is_null(row.items) or not is_json_array(row.items) then
                            add("bad_list", base .. ".items", row.items, base .. ".items must be a list")
                        else
                            for j = 1, #row.items do
                                local v = row.items[j]
                                local n = check_guid(base .. ".items[" .. j .. "]", v,
                                    false, claimed, "population")
                                if n then guids[#guids + 1] = n end
                            end
                        end
                        if level_known(lvl) and type(count) == "number" then
                            rec.population[#rec.population + 1] = {
                                tier = lvl, count = count, guids = guids,
                            }
                        end
                    end
                end
            end
        end

        if add_tbl.open_by_switch ~= nil then
            if is_null(add_tbl.open_by_switch) or not is_json_array(add_tbl.open_by_switch) then
                add("bad_list", "add.open_by_switch", add_tbl.open_by_switch,
                    "open_by_switch must be a list")
            else
                for i = 1, #add_tbl.open_by_switch do
                    local row = add_tbl.open_by_switch[i]
                    local base = "add.open_by_switch[" .. i .. "]"
                    if row == JSON_NULL then
                        add("null_in_list", base, row)
                    elseif not is_json_object(row) then
                        add("bad_row", base, row, "expected an object")
                    else
                        local rkeys = {}
                        for k in pairs(row) do rkeys[#rkeys + 1] = k end
                        table.sort(rkeys)
                        for _, k in ipairs(rkeys) do
                            if k ~= "switch" and k ~= "items" then
                                if OLD_ROW_KEYS[k] then
                                    add("old_key", base .. "." .. tostring(k), row[k],
                                        "use " .. OLD_ROW_KEYS[k])
                                else
                                    add("unknown_key", base .. "." .. tostring(k), row[k])
                                end
                            end
                        end
                        local fn = nil
                        if row.switch == nil then
                            add("missing_field", base .. ".switch", nil, "switch is required")
                        else
                            fn = check_switch(base .. ".switch", row.switch)
                        end
                        local guids = {}
                        if row.items == nil then
                            add("missing_field", base .. ".items", nil, "items is required")
                        elseif is_null(row.items) or not is_json_array(row.items) then
                            add("bad_list", base .. ".items", row.items, base .. ".items must be a list")
                        else
                            for j = 1, #row.items do
                                local v = row.items[j]
                                local n = check_guid(base .. ".items[" .. j .. "]", v,
                                    false, claimed, "switch")
                                if n then guids[#guids + 1] = n end
                            end
                        end
                        if fn then
                            rec.flags[#rec.flags + 1] = { flag = fn, guids = guids }
                        end
                    end
                end
            end
        end

        if add_tbl.open_when_all ~= nil then
            if is_null(add_tbl.open_when_all) or not is_json_array(add_tbl.open_when_all) then
                add("bad_list", "add.open_when_all", add_tbl.open_when_all,
                    "open_when_all must be a list")
            else
                for i = 1, #add_tbl.open_when_all do
                    local row = add_tbl.open_when_all[i]
                    local base = "add.open_when_all[" .. i .. "]"
                    if row == JSON_NULL then
                        add("null_in_list", base, row)
                    elseif not is_json_object(row) then
                        add("bad_row", base, row, "expected an object")
                    else
                        local rkeys = {}
                        for k in pairs(row) do rkeys[#rkeys + 1] = k end
                        table.sort(rkeys)
                        for _, k in ipairs(rkeys) do
                            if k ~= "needs" and k ~= "items" then
                                add("unknown_key", base .. "." .. tostring(k), row[k])
                            end
                        end
                        local needs = {}
                        read_needs(base .. ".needs", row.needs, needs, levels, claimed)
                        local guids = {}
                        if row.items == nil then
                            add("missing_field", base .. ".items", nil, "items is required")
                        elseif is_null(row.items) or not is_json_array(row.items) then
                            add("bad_list", base .. ".items", row.items, base .. ".items must be a list")
                        else
                            for j = 1, #row.items do
                                local v = row.items[j]
                                local n = check_guid(base .. ".items[" .. j .. "]", v,
                                    false, claimed, "open_when_all")
                                if n then guids[#guids + 1] = n end
                            end
                        end
                        rec.when_all[#rec.when_all + 1] = { needs = needs, guids = guids }
                    end
                end
            end
        end

        read_list("never_lock", "add.never_lock", add_tbl.never_lock,
            rec.tier_good, true, claimed)

        -- Every added tab must be opened by this section or the target.
        local opened = {}
        for g in pairs(target_opened) do opened[g] = true end
        for _, g in ipairs(rec.start) do opened[g] = true end
        for _, row in ipairs(rec.population) do
            for _, g in ipairs(row.guids) do opened[g] = true end
        end
        for _, row in ipairs(rec.flags) do
            for _, g in ipairs(row.guids) do opened[g] = true end
        end
        for _, row in ipairs(rec.when_all) do
            for _, g in ipairs(row.guids) do opened[g] = true end
        end
        for _, g in ipairs(rec.open_by_trigger) do opened[g] = true end
        for i, g in ipairs(rec.tabs) do
            if not opened[g] then
                add("tab_not_opened", "add.tabs[" .. i .. "]", g,
                    "open it here or in the Enclave's own file")
            end
        end

        -- Things this section refers to in change/remove must exist in the
        -- target or be added by this section.
        local available = {}
        for g in pairs(target_available) do available[g] = true end
        for _, field in ipairs({ "tabs", "start", "open_by_trigger", "tier_good" }) do
            for _, g in ipairs(rec[field]) do available[g] = true end
        end
        for _, row in ipairs(rec.population) do
            for _, g in ipairs(row.guids) do available[g] = true end
        end
        for _, row in ipairs(rec.flags) do
            available[row.flag] = true
            for _, g in ipairs(row.guids) do available[g] = true end
        end
        for _, row in ipairs(rec.when_all) do
            for _, g in ipairs(row.guids) do available[g] = true end
        end

        if section.change ~= nil then
            if is_null(section.change) or not is_json_array(section.change) then
                add("bad_list", "change", section.change, "change must be a list")
            else
                local changed_seen = {}
                for i = 1, #section.change do
                    local row = section.change[i]
                    local base = "change[" .. i .. "]"
                    if row == JSON_NULL then
                        add("null_in_list", base, row)
                    elseif not is_json_object(row) then
                        add("bad_row", base, row, "expected an object")
                    else
                        local rkeys = {}
                        for k in pairs(row) do rkeys[#rkeys + 1] = k end
                        table.sort(rkeys)
                        for _, k in ipairs(rkeys) do
                            if k ~= "item" and k ~= "rule" then
                                if OLD_CHANGE_KEYS[k] then
                                    add("old_key", base .. "." .. tostring(k), row[k],
                                        "use " .. OLD_CHANGE_KEYS[k])
                                else
                                    add("unknown_key", base .. "." .. tostring(k), row[k])
                                end
                            end
                        end
                        local g = nil
                        if row.item == nil then
                            add("missing_field", base .. ".item", nil, "item is required")
                        else
                            g = check_guid(base .. ".item", row.item, false,
                                changed_seen, "change")
                            if g and not available[g] then
                                add("item_not_in_enclave", base .. ".item", row.item)
                            end
                        end
                        local rule = row.rule
                        local parsed = nil
                        if rule == nil then
                            add("missing_field", base .. ".rule", nil, "rule is required")
                        elseif rule == "start" then
                            parsed = { kind = "start" }
                        elseif is_null(rule) or not is_json_object(rule) then
                            add("bad_change_rule", base .. ".rule", rule,
                                'expected "start", {"level","count"}, {"switch"} or {"needs"}')
                        else
                            local ukeys = {}
                            for k in pairs(rule) do ukeys[#ukeys + 1] = k end
                            table.sort(ukeys)
                            local bad_key = false
                            for _, k in ipairs(ukeys) do
                                if k ~= "level" and k ~= "count" and k ~= "switch"
                                        and k ~= "needs" then
                                    bad_key = true
                                    if OLD_RULE_KEYS[k] then
                                        add("old_key", base .. ".rule." .. tostring(k), rule[k],
                                            "use " .. OLD_RULE_KEYS[k])
                                    else
                                        add("unknown_key", base .. ".rule." .. tostring(k), rule[k])
                                    end
                                end
                            end
                            if not bad_key and rule.needs ~= nil and rule.level == nil
                                    and rule.count == nil and rule.switch == nil then
                                local needs = {}
                                local before = #errors
                                read_needs(base .. ".rule.needs", rule.needs, needs, levels, nil)
                                if #errors == before then
                                    parsed = { kind = "when_all", needs = needs }
                                end
                            elseif not bad_key and rule.level ~= nil and rule.count ~= nil
                                    and rule.switch == nil and rule.needs == nil then
                                local lvl = rule.level
                                local count = rule.count
                                if type(lvl) ~= "string" then
                                    add("bad_change_rule", base .. ".rule.level", lvl)
                                elseif not level_known(lvl) then
                                    add("unknown_level", base .. ".rule.level", lvl)
                                end
                                if type(count) ~= "number" or count ~= math.floor(count)
                                        or count <= 0 then
                                    add("bad_count", base .. ".rule.count", count)
                                end
                                if type(lvl) == "string" and level_known(lvl)
                                        and type(count) == "number" then
                                    parsed = { kind = "population", tier = lvl, count = count }
                                end
                            elseif not bad_key and rule.switch ~= nil and rule.level == nil
                                    and rule.count == nil and rule.needs == nil then
                                local fn = nil
                                if is_null(rule.switch) then
                                    add("null_value", base .. ".rule.switch", rule.switch)
                                else
                                    fn = addon_switch_guid_check(add, base .. ".rule.switch", rule.switch)
                                end
                                if fn then parsed = { kind = "flag", flag = fn } end
                            elseif not bad_key then
                                add("bad_change_rule", base .. ".rule", rule,
                                    'expected "start", {"level","count"}, {"switch"} or {"needs"}')
                            end
                        end
                        if g and parsed then
                            rec.change[#rec.change + 1] = { guid = g, rule = parsed }
                        end
                    end
                end
            end
        end

        if section.remove ~= nil then
            if is_null(section.remove) or not is_json_array(section.remove) then
                add("bad_list", "remove", section.remove, "remove must be a list")
            else
                local removed_seen = {}
                for i = 1, #section.remove do
                    local v = section.remove[i]
                    local base = "remove[" .. i .. "]"
                    if v == nil or is_null(v) then
                        add("null_in_list", base, v)
                    else
                        local n = check_guid(base, v, false, removed_seen, "remove")
                        if n then
                            if not available[n] then
                                add("item_not_in_enclave", base, v)
                            else
                                rec.remove[#rec.remove + 1] = n
                            end
                        end
                    end
                end
            end
        end

        if #errors > 0 then return nil, errors end
        return rec, nil
    end

    -- ---- read candidate Enclave files --------------------------------
    local refused_entries = 0
    local function log_refused_file(path, mod_id, errors)
        enclave_log("enclave_refused", "path=" .. path .. " mod="
            .. tostring(mod_id) .. " mistakes=" .. tostring(#errors))
        local shown = math.min(#errors, 20)
        for i = 1, shown do
            local e = errors[i]
            local detail = "mod=" .. tostring(mod_id)
                .. " key=" .. tostring(e.key)
                .. " value=" .. fmt_value(e.value)
                .. " reason=" .. tostring(e.reason)
            if e.detail then detail = detail .. " " .. tostring(e.detail) end
            enclave_log("enclave_refused_reason", detail)
        end
        if #errors > shown then
            enclave_log("enclave_refused_more", "mod=" .. tostring(mod_id)
                .. " omitted=" .. tostring(#errors - shown))
        end
    end
    local function log_refused_section(addon_id, target_id, path, errors)
        enclave_log("addon_section_refused", "addon=" .. tostring(addon_id)
            .. " adds_to=" .. tostring(target_id) .. " path=" .. path
            .. " mistakes=" .. tostring(#errors))
        local shown = math.min(#errors, 20)
        for i = 1, shown do
            local e = errors[i]
            local detail = "addon=" .. tostring(addon_id)
                .. " adds_to=" .. tostring(target_id)
                .. " key=" .. tostring(e.key)
                .. " value=" .. fmt_value(e.value)
                .. " reason=" .. tostring(e.reason)
            if e.detail then detail = detail .. " " .. tostring(e.detail) end
            enclave_log("addon_section_refused_reason", detail)
        end
        if #errors > shown then
            enclave_log("addon_section_refused_more", "addon=" .. tostring(addon_id)
                .. " adds_to=" .. tostring(target_id)
                .. " omitted=" .. tostring(#errors - shown))
        end
    end

    local base_candidates = {}
    local skipped = 0
    local loaded_count = 0
    for _, mod in ipairs(mods_list) do
        local path = slash(mod.path) .. "/data/sbr/enclave.json"
        local text = mod.enclave_text
        if text then
            loaded_count = loaded_count + 1
            local doc, rerr, dups
            if #text > ENCLAVE_MAX_BYTES then
                rerr = "too_large"
            else
                if text:sub(1, 3) == "\239\187\191" then text = text:sub(4) end
                doc, rerr, dups = json_decode(text)
            end
            if not doc then
                skipped = skipped + 1
                log_refused_file(path, mod.mod_id, {
                    { reason = "bad_json", key = "json", value = tostring(rerr) },
                })
            else
                local rec, verr = validate_enclave_doc(doc, {
                    is_addon = false, path = path, mod = mod,
                }, dups)
                if not rec then
                    skipped = skipped + 1
                    log_refused_file(path, mod.mod_id, verr)
                else
                    rec.kind = "base"
                    base_candidates[#base_candidates + 1] = rec
                end
            end
        end
    end
    table.sort(base_candidates, function(a, b)
        if a.mod_id ~= b.mod_id then return a.mod_id < b.mod_id end
        return a.path < b.path
    end)

    local function claimed_set(rec)
        local set = {}
        for _, g in ipairs(rec.tabs) do set[g] = true end
        for _, g in ipairs(rec.start) do set[g] = true end
        for _, g in ipairs(rec.entry) do set[g] = true end
        -- never_lock is never locked and never claims a GUID between
        -- Enclaves or add-ons (shared goods may repeat in any number).
        for _, g in ipairs(rec.open_by_trigger) do set[g] = true end
        for _, row in ipairs(rec.population) do
            for _, g in ipairs(row.guids) do set[g] = true end
        end
        for _, row in ipairs(rec.flags or {}) do
            if row.flag >= MIN_MOD_GUID then set[row.flag] = true end
            for _, g in ipairs(row.guids) do set[g] = true end
        end
        for _, row in ipairs(rec.when_all or {}) do
            for _, need in ipairs(row.needs or {}) do
                if need.kind == "switch" and need.flag >= MIN_MOD_GUID then
                    set[need.flag] = true
                end
            end
            for _, g in ipairs(row.guids) do set[g] = true end
        end
        return set
    end

    -- Two mods claiming one session: the first by mod_id order stays, the
    -- other file is refused and named.
    local by_session = {}
    for _, rec in ipairs(base_candidates) do
        local b = by_session[rec.session]
        if not b then b = {} by_session[rec.session] = b end
        b[#b + 1] = rec
    end
    local remaining = {}
    local session_winner = {}
    for _, rec in ipairs(base_candidates) do
        local winner = session_winner[rec.session]
        if winner then
            skipped = skipped + 1
            enclave_log("enclave_skip", "path=" .. rec.path .. " mod="
                .. rec.mod_id .. " reason=duplicate_session session="
                .. rec.session .. " with=" .. winner.mod_id)
        else
            session_winner[rec.session] = rec
            remaining[#remaining + 1] = rec
        end
    end

    -- One GUID used by two Enclaves: refuse that entry only, never the whole
    -- file. The mod_id that sorts first keeps the GUID.
    local function refuse_entry(rec, section, g, owner)
        refused_entries = refused_entries + 1
        enclave_log("enclave_warn", "mod=" .. rec.mod_id
            .. " entry_refused:duplicate_guid:" .. section .. ":"
            .. tostring(g) .. ":with:" .. tostring(owner))
    end
    local accepted = {}
    local global_claims = {}
    local base_owner = {}
    for _, rec in ipairs(remaining) do
        -- plain GUID lists; never_lock never claims between Enclaves
        for _, item in ipairs({
            { field = "tabs", name = "tabs" },
            { field = "start", name = "open_at_start" },
            { field = "entry", name = "entry" },
            { field = "open_by_trigger", name = "open_by_trigger" },
        }) do
            local list = rec[item.field]
            local kept = {}
            for i = 1, #list do
                local g = list[i]
                local owner = global_claims[g]
                if owner and owner ~= rec.mod_id then
                    refuse_entry(rec, item.name, g, owner)
                else
                    kept[#kept + 1] = g
                end
            end
            rec[item.field] = kept
        end
        -- population rows: refuse one guid, keep the row and file
        local rows = {}
        for i = 1, #rec.population do
            local row = rec.population[i]
            local kept = {}
            for j = 1, #row.guids do
                local g = row.guids[j]
                local owner = global_claims[g]
                if owner and owner ~= rec.mod_id then
                    refuse_entry(rec, "population", g, owner)
                else
                    kept[#kept + 1] = g
                end
            end
            if #kept > 0 then
                row.guids = kept
                rows[#rows + 1] = row
            end
        end
        rec.population = rows
        -- flags rows: refuse a conflicting flag row or one guid of its list
        local flags = {}
        for i = 1, #(rec.flags or {}) do
            local row = rec.flags[i]
            local fowner = global_claims[row.flag]
            if fowner and fowner ~= rec.mod_id then
                refuse_entry(rec, "flag", row.flag, fowner)
            else
                local kept = {}
                for j = 1, #row.guids do
                    local g = row.guids[j]
                    local owner = global_claims[g]
                    if owner and owner ~= rec.mod_id then
                        refuse_entry(rec, "flags", g, owner)
                    else
                        kept[#kept + 1] = g
                    end
                end
                if #kept > 0 then
                    row.guids = kept
                    flags[#flags + 1] = row
                end
            end
        end
        rec.flags = flags
        -- open_when_all rows: refuse a row whose switch or one item belongs
        -- to another Enclave; keep the rest of the file. Base-game switches
        -- and levels are shared and never claimed.
        local when_all = {}
        for i = 1, #(rec.when_all or {}) do
            local row = rec.when_all[i]
            local ok_row = true
            for _, need in ipairs(row.needs or {}) do
                if need.kind == "switch" and need.flag >= MIN_MOD_GUID then
                    local owner = global_claims[need.flag]
                    if owner and owner ~= rec.mod_id then
                        refuse_entry(rec, "switch", need.flag, owner)
                        ok_row = false
                    end
                end
            end
            if ok_row then
                local kept = {}
                for j = 1, #row.guids do
                    local g = row.guids[j]
                    local owner = global_claims[g]
                    if owner and owner ~= rec.mod_id then
                        refuse_entry(rec, "open_when_all", g, owner)
                    else
                        kept[#kept + 1] = g
                    end
                end
                if #kept > 0 then
                    row.guids = kept
                    when_all[#when_all + 1] = row
                end
            end
        end
        rec.when_all = when_all
        for g in pairs(claimed_set(rec)) do
            global_claims[g] = rec.mod_id
            if base_owner[g] == nil then base_owner[g] = rec.mod_id end
        end
        accepted[#accepted + 1] = rec
    end

    -- ---- add-on files ------------------------------------------------
    -- Base merged records first, then every mod's data/sbr/addons.json.
    -- Each section under "enclaves" is one target Enclave mod_id.
    local addon_ok_count = 0
    local base_by_mod = {}
    local merged_by_mod = {}
    for _, rec in ipairs(accepted) do
        local merged = {
            session = rec.session, name = rec.name, region = rec.region,
            mod_id = rec.mod_id, path = rec.path, tiers = {}, tabs = {},
            start = {}, population = {}, tier_good = {},
            open_by_trigger = {}, when_all = {}, flags = {},
            protected = rec.protected or {}, removed = {},
            warnings = rec.warnings or {}, network = rec.network,
        }
        for k, v in pairs(rec.tiers) do merged.tiers[k] = v end
        for _, f in ipairs({ "tabs", "start", "tier_good", "open_by_trigger" }) do
            for _, g in ipairs(rec[f]) do merged[f][#merged[f] + 1] = g end
        end
        for _, row in ipairs(rec.population) do
            local copy = { tier = row.tier, count = row.count, guids = {} }
            for _, g in ipairs(row.guids) do copy.guids[#copy.guids + 1] = g end
            merged.population[#merged.population + 1] = copy
        end
        for _, row in ipairs(rec.flags or {}) do
            local copy = { flag = row.flag, guids = {} }
            for _, g in ipairs(row.guids) do copy.guids[#copy.guids + 1] = g end
            merged.flags[#merged.flags + 1] = copy
        end
        for _, row in ipairs(rec.when_all or {}) do
            local needs = {}
            for _, need in ipairs(row.needs or {}) do
                local c = {}
                for k, v in pairs(need) do c[k] = v end
                needs[#needs + 1] = c
            end
            local copy = { needs = needs, guids = {} }
            for _, g in ipairs(row.guids) do copy.guids[#copy.guids + 1] = g end
            merged.when_all[#merged.when_all + 1] = copy
        end
        base_by_mod[rec.mod_id] = rec
        merged_by_mod[rec.mod_id] = merged
    end

    local addons_by_target = {}
    local function push_addon(target_id, arec)
        local list = addons_by_target[target_id]
        if not list then list = {} addons_by_target[target_id] = list end
        list[#list + 1] = arec
    end
    local function log_refused_addon_file(path, mod_id, errors)
        enclave_log("addon_file_refused", "path=" .. path .. " mod="
            .. tostring(mod_id) .. " mistakes=" .. tostring(#errors))
        local shown = math.min(#errors, 20)
        for i = 1, shown do
            local e = errors[i]
            local detail = "mod=" .. tostring(mod_id)
                .. " key=" .. tostring(e.key)
                .. " value=" .. fmt_value(e.value)
                .. " reason=" .. tostring(e.reason)
            if e.detail then detail = detail .. " " .. tostring(e.detail) end
            enclave_log("addon_file_refused_reason", detail)
        end
        if #errors > shown then
            enclave_log("addon_file_refused_more", "mod=" .. tostring(mod_id)
                .. " omitted=" .. tostring(#errors - shown))
        end
    end
    local ALLOWED_ADDON_ROOT_KEYS = {
        sbr_enclave_format = true, mod_id = true, about = true, enclaves = true,
    }
    local function target_info_for(base)
        local info = { tiers = base.tiers, tier_guids = {}, opened = {}, available = {} }
        for _, g in pairs(base.tiers or {}) do info.tier_guids[g] = true end
        for _, g in ipairs(base.tabs or {}) do info.available[g] = true end
        for _, g in ipairs(base.start or {}) do
            info.opened[g] = true info.available[g] = true
        end
        for _, g in ipairs(base.open_by_trigger or {}) do
            info.opened[g] = true info.available[g] = true
        end
        for _, g in ipairs(base.tier_good or {}) do info.available[g] = true end
        for _, row in ipairs(base.population or {}) do
            for _, g in ipairs(row.guids) do
                info.opened[g] = true info.available[g] = true
            end
        end
        for _, row in ipairs(base.flags or {}) do
            info.available[row.flag] = true
            for _, g in ipairs(row.guids) do
                info.opened[g] = true info.available[g] = true
            end
        end
        for _, row in ipairs(base.when_all or {}) do
            for _, need in ipairs(row.needs or {}) do
                if need.kind == "switch" then info.available[need.flag] = true end
            end
            for _, g in ipairs(row.guids) do
                info.opened[g] = true info.available[g] = true
            end
        end
        return info
    end

    for _, mod in ipairs(mods_list) do
        if mod.addons_text ~= nil then
            local apath = slash(mod.path) .. "/data/sbr/addons.json"
            loaded_count = loaded_count + 1
            local adoc, aerr, adups
            if #mod.addons_text > ENCLAVE_MAX_BYTES then
                aerr = "too_large"
            else
                local atext = mod.addons_text
                if atext:sub(1, 3) == "\239\187\191" then atext = atext:sub(4) end
                adoc, aerr, adups = json_decode(atext)
            end
            if not adoc then
                skipped = skipped + 1
                log_refused_addon_file(apath, mod.mod_id, {
                    { reason = "bad_json", key = "json", value = tostring(aerr) },
                })
            elseif not is_json_object(adoc) then
                skipped = skipped + 1
                log_refused_addon_file(apath, mod.mod_id, {
                    { reason = "not_object", key = "file", value = "not an object" },
                })
            else
                local errors = adups or {}
                local function add(reason, key, value, detail)
                    errors[#errors + 1] = {
                        reason = reason, key = key, value = value, detail = detail,
                    }
                end
                local rkeys = {}
                for k in pairs(adoc) do rkeys[#rkeys + 1] = k end
                table.sort(rkeys, function(a, b) return tostring(a) < tostring(b) end)
                for _, key in ipairs(rkeys) do
                    if not ALLOWED_ADDON_ROOT_KEYS[key] then
                        describe_bad_key(add, "root." .. tostring(key), key, adoc[key],
                            { format = "sbr_enclave_format", format_version = "sbr_enclave_format" },
                            REMOVED_ENCLAVE_KEYS)
                    end
                end
                local root_format = adoc.sbr_enclave_format
                if root_format == nil then
                    add("missing_field", "sbr_enclave_format", nil,
                        "the add-on needs sbr_enclave_format 3, see docs/guide.md")
                elseif is_null(root_format) or type(root_format) ~= "number"
                        or root_format ~= math.floor(root_format) then
                    add("bad_format", "sbr_enclave_format", root_format,
                        "only the number 3 is accepted")
                elseif root_format == 2 or root_format < 3 then
                    add("old_format", "sbr_enclave_format", root_format,
                        "format " .. tostring(root_format) .. " is not supported; this file needs format 3, see docs/guide.md")
                elseif root_format ~= SUPPORTED_ENCLAVE_FORMAT then
                    add("unsupported_format", "sbr_enclave_format", root_format,
                        "only format 3 is accepted, see docs/guide.md")
                end
                if adoc.mod_id ~= nil then
                    if type(adoc.mod_id) ~= "string" or not adoc.mod_id:match("^[%w_]+$")
                            or adoc.mod_id:find("-", 1, true) then
                        add("mod_id_mismatch", "mod_id", adoc.mod_id,
                            "expected=" .. tostring(mod.mod_id))
                    elseif adoc.mod_id ~= mod.mod_id then
                        add("mod_id_mismatch", "mod_id", adoc.mod_id,
                            "expected=" .. tostring(mod.mod_id))
                    end
                end
                if adoc.about ~= nil then
                    if is_null(adoc.about) or type(adoc.about) ~= "string" then
                        add("bad_about", "about", adoc.about, "about must be a string")
                    end
                end
                if not is_json_object(adoc.enclaves) then
                    add("bad_enclaves", "enclaves", adoc.enclaves,
                        "enclaves must be an object keyed by Enclave mod_id")
                end
                if #errors > 0 then
                    skipped = skipped + 1
                    log_refused_addon_file(apath, mod.mod_id, errors)
                else
                    local targets = {}
                    for tid in pairs(adoc.enclaves) do targets[#targets + 1] = tid end
                    table.sort(targets)
                    for _, tid in ipairs(targets) do
                        local base = base_by_mod[tid]
                        if not base then
                            enclave_log("addon_ignored", "addon=" .. tostring(mod.mod_id)
                                .. " adds_to=" .. tostring(tid)
                                .. " reason=target_not_installed path=" .. apath)
                        elseif mod.mod_id == tid then
                            enclave_log("addon_ignored", "addon=" .. tostring(mod.mod_id)
                                .. " adds_to=" .. tostring(tid)
                                .. " reason=own_mod path=" .. apath)
                        else
                            local info = target_info_for(base)
                            local arec, verr = parse_addon_section(
                                adoc.enclaves[tid], mod, tid, root_format, apath, info)
                            if not arec then
                                refused_entries = refused_entries + #verr
                                log_refused_section(mod.mod_id, tid, apath, verr)
                            else
                                push_addon(tid, arec)
                            end
                        end
                    end
                end
            end
        end
    end

    local function merged_has(merged, g)
        for _, field in ipairs({ "tabs", "start", "tier_good",
                "open_by_trigger" }) do
            for _, x in ipairs(merged[field]) do
                if x == g then return true end
            end
        end
        for _, row in ipairs(merged.population) do
            for _, x in ipairs(row.guids) do if x == g then return true end end
        end
        for _, row in ipairs(merged.flags) do
            for _, x in ipairs(row.guids) do if x == g then return true end end
        end
        for _, row in ipairs(merged.when_all) do
            for _, x in ipairs(row.guids) do if x == g then return true end end
        end
        for _, v in pairs(merged.tiers) do if v == g then return true end end
        return false
    end

    local addon_owner = {}
    local function log_addon_refuse(arec, target_id, reason, section_name, value)
        refused_entries = refused_entries + 1
        enclave_log("enclave_warn", "addon=" .. tostring(arec.addon_id)
            .. " adds_to=" .. tostring(target_id) .. " entry_refused:"
            .. tostring(reason) .. ":" .. tostring(section_name) .. ":"
            .. tostring(value))
    end
    local function can_claim_addon(addon_id, target_id, g, own_claims)
        if own_claims[g] then return false, "duplicate_guid" end
        local bo = base_owner[g]
        if bo and bo ~= target_id then
            return false, "other_enclave_item:" .. tostring(bo)
        end
        local ao = addon_owner[g]
        if ao and ao ~= addon_id then
            return false, "other_addon_item:" .. tostring(ao)
        end
        return true, nil
    end
    local function claim_addon(addon_id, g, own_claims)
        own_claims[g] = true
        if base_owner[g] == nil and addon_owner[g] == nil then
            addon_owner[g] = addon_id
        end
    end
    local function can_claim_addon_tab(addon_id, target_id, g, tab_claims)
        if tab_claims[g] then return false, "duplicate_guid" end
        local bo = base_owner[g]
        if bo and bo ~= target_id then
            return false, "other_enclave_item:" .. tostring(bo)
        end
        local ao = addon_owner[g]
        if ao and ao ~= addon_id then
            return false, "other_addon_item:" .. tostring(ao)
        end
        return true, nil
    end

    for _, rec in ipairs(accepted) do
        local target_id = rec.mod_id
        local merged = merged_by_mod[target_id]
        -- Tabs are claimed apart from unlock lists: as in the Enclave file a
        -- tab may stand once in tabs and once in an unlock list.
        local own_claims = claimed_set(rec)
        local tab_claims = {}
        for _, g in ipairs(rec.tabs) do
            tab_claims[g] = true
            own_claims[g] = nil
        end
        for _, field in ipairs({ "start", "tier_good", "open_by_trigger" }) do
            for _, g in ipairs(rec[field]) do own_claims[g] = true end
        end
        for _, row in ipairs(rec.population) do
            for _, g in ipairs(row.guids) do own_claims[g] = true end
        end
        for _, row in ipairs(rec.flags or {}) do
            if row.flag >= MIN_MOD_GUID then own_claims[row.flag] = true end
            for _, g in ipairs(row.guids) do own_claims[g] = true end
        end
        for _, row in ipairs(rec.when_all or {}) do
            for _, need in ipairs(row.needs or {}) do
                if need.kind == "switch" and need.flag >= MIN_MOD_GUID then
                    own_claims[need.flag] = true
                end
            end
            for _, g in ipairs(row.guids) do own_claims[g] = true end
        end
        for _, g in pairs(rec.tiers) do own_claims[tonumber(g)] = true end
        local protected = {}
        for _, g in ipairs(rec.protected or {}) do protected[g] = true end
        local changed_by = {}
        local removed = {}
        local list = addons_by_target[target_id] or {}
        table.sort(list, function(a, b)
            if a.addon_id ~= b.addon_id then return a.addon_id < b.addon_id end
            return a.path < b.path
        end)
        for _, arec in ipairs(list) do
            local addon_id = arec.addon_id
            local refused_tiers = {}
            local tier_names = {}
            for tname in pairs(arec.tiers) do tier_names[#tier_names + 1] = tname end
            table.sort(tier_names)
            for _, tname in ipairs(tier_names) do
                local g = arec.tiers[tname]
                if merged.tiers[tname] then
                    log_addon_refuse(arec, target_id, "tier_conflict", "tiers", tname)
                    refused_tiers[tname] = true
                else
                    local ok, why = can_claim_addon(addon_id, target_id, g, own_claims)
                    if not ok then
                        log_addon_refuse(arec, target_id, why, "tiers", tname)
                        refused_tiers[tname] = true
                    else
                        merged.tiers[tname] = g
                        claim_addon(addon_id, g, own_claims)
                    end
                end
            end
            for _, field in ipairs({ "tabs", "start", "tier_good",
                    "open_by_trigger" }) do
                local items = arec[field]
                for i = 1, #items do
                    local g = items[i]
                    if field == "tier_good" then
                        -- never_lock may repeat in any number of mods and
                        -- is never refused for another Enclave's item.
                        local already = false
                        for _, x in ipairs(merged.tier_good) do
                            if x == g then already = true break end
                        end
                        if not already then
                            merged.tier_good[#merged.tier_good + 1] = g
                        end
                    elseif field == "tabs" then
                        local ok, why = can_claim_addon_tab(addon_id, target_id,
                            g, tab_claims)
                        if ok then
                            merged.tabs[#merged.tabs + 1] = g
                            tab_claims[g] = true
                            if base_owner[g] == nil and addon_owner[g] == nil then
                                addon_owner[g] = addon_id
                            end
                        else
                            log_addon_refuse(arec, target_id, why, field, g)
                        end
                    else
                        local ok, why = can_claim_addon(addon_id, target_id, g, own_claims)
                        if ok then
                            merged[field][#merged[field] + 1] = g
                            claim_addon(addon_id, g, own_claims)
                        else
                            log_addon_refuse(arec, target_id, why, field, g)
                        end
                    end
                end
            end
            for _, row in ipairs(arec.population) do
                if not refused_tiers[row.tier] then
                    local guids = {}
                    for _, g in ipairs(row.guids) do
                        local ok, why = can_claim_addon(addon_id, target_id, g, own_claims)
                        if ok then
                            guids[#guids + 1] = g
                            claim_addon(addon_id, g, own_claims)
                        else
                            log_addon_refuse(arec, target_id, why, "population", g)
                        end
                    end
                    if #guids > 0 then
                        merged.population[#merged.population + 1] = {
                            tier = row.tier, count = row.count, guids = guids,
                        }
                    end
                end
            end
            for _, row in ipairs(arec.flags or {}) do
                local ok, why = true, nil
                if row.flag >= MIN_MOD_GUID then
                    ok, why = can_claim_addon(addon_id, target_id, row.flag, own_claims)
                end
                if not ok then
                    log_addon_refuse(arec, target_id, why, "flag", row.flag)
                else
                    local guids = {}
                    for _, g in ipairs(row.guids) do
                        local gok, gwhy = can_claim_addon(addon_id, target_id, g, own_claims)
                        if gok then
                            guids[#guids + 1] = g
                            claim_addon(addon_id, g, own_claims)
                        else
                            log_addon_refuse(arec, target_id, gwhy, "flags", g)
                        end
                    end
                    if #guids > 0 then
                        if row.flag >= MIN_MOD_GUID then
                            claim_addon(addon_id, row.flag, own_claims)
                        end
                        merged.flags[#merged.flags + 1] = { flag = row.flag, guids = guids }
                    end
                end
            end
            for _, row in ipairs(arec.when_all or {}) do
                local needs = {}
                local ok_row = true
                for _, need in ipairs(row.needs or {}) do
                    local copy = {}
                    for k, v in pairs(need) do copy[k] = v end
                    if need.kind == "switch" and need.flag >= MIN_MOD_GUID then
                        local ok, why = can_claim_addon(addon_id, target_id,
                            need.flag, own_claims)
                        if not ok then
                            log_addon_refuse(arec, target_id, why, "switch", need.flag)
                            ok_row = false
                            break
                        end
                    end
                    needs[#needs + 1] = copy
                end
                if ok_row then
                    local guids = {}
                    for _, g in ipairs(row.guids) do
                        local ok, why = can_claim_addon(addon_id, target_id, g, own_claims)
                        if ok then
                            guids[#guids + 1] = g
                            claim_addon(addon_id, g, own_claims)
                        else
                            log_addon_refuse(arec, target_id, why, "open_when_all", g)
                        end
                    end
                    if #guids > 0 then
                        for _, need in ipairs(needs) do
                            if need.kind == "switch" and need.flag >= MIN_MOD_GUID then
                                claim_addon(addon_id, need.flag, own_claims)
                            end
                        end
                        merged.when_all[#merged.when_all + 1] = {
                            needs = needs, guids = guids,
                        }
                    end
                end
            end
            for _, ch in ipairs(arec.change or {}) do
                local g = ch.guid
                local prev = changed_by[g]
                if prev then
                    log_addon_refuse(arec, target_id,
                        "already_changed_by:" .. prev, "change", g)
                elseif not merged_has(merged, g) then
                    log_addon_refuse(arec, target_id, "item_not_in_enclave", "change", g)
                else
                    local rule = ch.rule
                    local rerr = nil
                    local to_claim = {}
                    if rule.kind == "population" and not merged.tiers[rule.tier] then
                        rerr = "unknown_tier:" .. tostring(rule.tier)
                    elseif rule.kind == "flag" and rule.flag >= MIN_MOD_GUID
                            and not own_claims[rule.flag] then
                        local ok, why = can_claim_addon(addon_id, target_id,
                            rule.flag, own_claims)
                        if not ok then rerr = why else to_claim[#to_claim + 1] = rule.flag end
                    elseif rule.kind == "when_all" then
                        for _, need in ipairs(rule.needs or {}) do
                            if need.kind == "population"
                                    and not merged.tiers[need.level_name] then
                                rerr = "unknown_tier:" .. tostring(need.level_name)
                                break
                            elseif need.kind == "switch" and need.flag >= MIN_MOD_GUID
                                    and not own_claims[need.flag] then
                                local ok, why = can_claim_addon(addon_id, target_id,
                                    need.flag, own_claims)
                                if not ok then rerr = why break end
                                to_claim[#to_claim + 1] = need.flag
                            end
                        end
                    end
                    if rerr then
                        log_addon_refuse(arec, target_id, rerr, "change", g)
                    else
                        for _, field in ipairs({ "start", "tier_good",
                                "open_by_trigger" }) do
                            local arr = merged[field]
                            local out = {}
                            for i = 1, #arr do
                                if arr[i] ~= g then out[#out + 1] = arr[i] end
                            end
                            merged[field] = out
                        end
                        local rows = {}
                        for _, row in ipairs(merged.population) do
                            local gs = {}
                            for _, x in ipairs(row.guids) do
                                if x ~= g then gs[#gs + 1] = x end
                            end
                            if #gs > 0 then
                                rows[#rows + 1] = {
                                    tier = row.tier, count = row.count, guids = gs,
                                }
                            end
                        end
                        merged.population = rows
                        local frows = {}
                        for _, row in ipairs(merged.flags) do
                            local gs = {}
                            for _, x in ipairs(row.guids) do
                                if x ~= g then gs[#gs + 1] = x end
                            end
                            if #gs > 0 then
                                frows[#frows + 1] = { flag = row.flag, guids = gs }
                            end
                        end
                        merged.flags = frows
                        local wrows = {}
                        for _, row in ipairs(merged.when_all) do
                            local gs = {}
                            for _, x in ipairs(row.guids) do
                                if x ~= g then gs[#gs + 1] = x end
                            end
                            if #gs > 0 then
                                wrows[#wrows + 1] = { needs = row.needs, guids = gs }
                            end
                        end
                        merged.when_all = wrows
                        if rule.kind == "start" then
                            merged.start[#merged.start + 1] = g
                        elseif rule.kind == "population" then
                            merged.population[#merged.population + 1] = {
                                tier = rule.tier, count = rule.count, guids = { g },
                            }
                        elseif rule.kind == "flag" then
                            local found = false
                            for _, row in ipairs(merged.flags) do
                                if row.flag == rule.flag then
                                    row.guids[#row.guids + 1] = g
                                    found = true
                                    break
                                end
                            end
                            if not found then
                                if rule.flag >= MIN_MOD_GUID and not own_claims[rule.flag] then
                                    claim_addon(addon_id, rule.flag, own_claims)
                                end
                                merged.flags[#merged.flags + 1] = {
                                    flag = rule.flag, guids = { g },
                                }
                            end
                        elseif rule.kind == "when_all" then
                            local needs = {}
                            for _, need in ipairs(rule.needs or {}) do
                                local copy = {}
                                for k, v in pairs(need) do copy[k] = v end
                                needs[#needs + 1] = copy
                            end
                            merged.when_all[#merged.when_all + 1] = {
                                needs = needs, guids = { g },
                            }
                        end
                        for _, sw in ipairs(to_claim) do
                            claim_addon(addon_id, sw, own_claims)
                        end
                        own_claims[g] = true
                        changed_by[g] = addon_id
                    end
                end
            end
            for _, g in ipairs(arec.remove or {}) do
                if protected[g] then
                    log_addon_refuse(arec, target_id, "protected", "remove", g)
                elseif not merged_has(merged, g) then
                    log_addon_refuse(arec, target_id, "item_not_in_enclave", "remove", g)
                else
                    for _, field in ipairs({ "tabs", "start", "tier_good",
                            "open_by_trigger" }) do
                        local arr = merged[field]
                        local out = {}
                        for i = 1, #arr do
                            if arr[i] ~= g then out[#out + 1] = arr[i] end
                        end
                        merged[field] = out
                    end
                    local rows = {}
                    for _, row in ipairs(merged.population) do
                        local gs = {}
                        for _, x in ipairs(row.guids) do
                            if x ~= g then gs[#gs + 1] = x end
                        end
                        if #gs > 0 then
                            rows[#rows + 1] = {
                                tier = row.tier, count = row.count, guids = gs,
                            }
                        end
                    end
                    merged.population = rows
                    local frows = {}
                    for _, row in ipairs(merged.flags) do
                        local gs = {}
                        for _, x in ipairs(row.guids) do
                            if x ~= g then gs[#gs + 1] = x end
                        end
                        if #gs > 0 then
                            frows[#frows + 1] = { flag = row.flag, guids = gs }
                        end
                    end
                    merged.flags = frows
                    local wrows = {}
                    for _, row in ipairs(merged.when_all) do
                        local gs = {}
                        for _, x in ipairs(row.guids) do
                            if x ~= g then gs[#gs + 1] = x end
                        end
                        if #gs > 0 then
                            wrows[#wrows + 1] = { needs = row.needs, guids = gs }
                        end
                    end
                    merged.when_all = wrows
                    removed[g] = true
                end
            end
            for _, w in ipairs(arec.warnings or {}) do
                merged.warnings[#merged.warnings + 1] = "addon=" .. addon_id .. ":" .. w
            end
            addon_ok_count = addon_ok_count + 1
            enclave_log("enclave_addon_ok", "addon=" .. addon_id
                .. " adds_to=" .. target_id .. " path=" .. arec.path)
        end
        merged.removed = removed
        merged.protected = rec.protected or {}
    end

    local final = {}
    for _, rec in ipairs(accepted) do
        final[#final + 1] = merged_by_mod[rec.mod_id]
    end


    -- ---- build the runtime tables ------------------------------------
    local thresholds, forced, always = {}, {}, {}
    local when_all_out = {}
    local content_by_session = {}
    local lockable_by_session = {}
    local never_lock = {}
    local flags_out = {}
    local removed_out = {}
    local by_session_full = {}
    local names = {}
    local network_out = {}
    local session_ids = {}
    local function num_sort(a, b) return a < b end
    local function sorted_copy(list)
        local out = {}
        local seen = {}
        for _, g in ipairs(list) do
            if not seen[g] then seen[g] = true out[#out + 1] = g end
        end
        table.sort(out, num_sort)
        return out
    end
    local global_never_lock = {}
    for _, rec in ipairs(final) do
        for _, g in ipairs(rec.tier_good) do global_never_lock[g] = true end
    end
    for _, rec in ipairs(final) do
        local sid = tonumber(rec.session)
        local content = {}
        for _, f in ipairs({ "tabs", "start", "open_by_trigger" }) do
            for _, g in ipairs(rec[f]) do content[#content + 1] = g end
        end
        local rows = {}
        for _, row in ipairs(rec.population) do
            local level = tonumber(rec.tiers[row.tier])
            for _, g in ipairs(row.guids) do
                content[#content + 1] = g
                rows[#rows + 1] = { item = g, level = level, count = row.count }
            end
        end
        local flag_rows = {}
        for _, row in ipairs(rec.flags or {}) do
            local guids = sorted_copy(row.guids)
            for _, g in ipairs(guids) do content[#content + 1] = g end
            flag_rows[#flag_rows + 1] = { flag = row.flag, guids = guids }
        end
        table.sort(flag_rows, function(a, b) return a.flag < b.flag end)
        local when_rows = {}
        for _, row in ipairs(rec.when_all or {}) do
            local guids = sorted_copy(row.guids)
            for _, g in ipairs(guids) do content[#content + 1] = g end
            local needs = {}
            for _, need in ipairs(row.needs or {}) do
                local copy = {}
                for k, v in pairs(need) do copy[k] = v end
                needs[#needs + 1] = copy
            end
            when_rows[#when_rows + 1] = { needs = needs, guids = guids }
        end
        table.sort(rows, function(a, b) return a.item < b.item end)
        local content_sorted = sorted_copy(content)
        thresholds[sid] = rows
        forced[sid] = {}
        always[sid] = sorted_copy(rec.start)
        content_by_session[sid] = content_sorted
        flags_out[sid] = flag_rows
        when_all_out[sid] = when_rows
        removed_out[sid] = rec.removed or {}
        -- Lockable items: content minus every Enclave's never_lock. Goods,
        -- lists, fertilities and populations belong in never_lock; the
        -- author checks the kinds, because SBR reads no asset XML at
        -- runtime. never_lock is global: an item listed by any mod is
        -- never in any lock list.
        local nl = {}
        for g in pairs(global_never_lock) do nl[g] = true end
        never_lock[sid] = nl
        local lockable = {}
        for _, g in ipairs(content_sorted) do
            if not nl[g] then
                lockable[#lockable + 1] = g
            end
        end
        lockable_by_session[sid] = lockable
        names[sid] = tostring(rec.name or "")
        network_out[sid] = rec.network or {}
        session_ids[#session_ids + 1] = sid
        by_session_full[sid] = {
            name = rec.name, tiers = rec.tiers,
        }
        enclave_log("enclave_ok", "mod=" .. rec.mod_id .. " session="
            .. tostring(rec.session) .. " name=" .. tostring(rec.name)
            .. " region=" .. tostring(rec.region or "Mod1") .. " content="
            .. tostring(#content_sorted))
        for _, w in ipairs(rec.warnings or {}) do
            enclave_log("enclave_warn", "mod=" .. rec.mod_id .. " " .. tostring(w))
        end
    end
    table.sort(session_ids, num_sort)

    local enclave_out = {
        thresholds = thresholds,
        forced = forced, always = always,
        content = content_by_session,
        lockable = lockable_by_session, never_lock = never_lock,
        names = names, network = network_out, session_ids = session_ids,
        flags = flags_out, when_all = when_all_out, removed = removed_out,
        by_session = by_session_full,
    }
    enclave_log("enclave_scan", "loaded=" .. tostring(loaded_count)
        .. " accepted=" .. tostring(#final)
        .. " skipped=" .. tostring(skipped)
        .. " addons=" .. tostring(addon_ok_count))

    local token = tostring(os.time()) .. "-" .. tostring(os.clock())
    _G.SBR_RUNTIME_SCAN = {
        ready = true, token = token,
        enclaves = enclave_out,
    }
    scan3_published = true
end, function(err)
    return tostring(err) .. "\n" .. (debug and debug.traceback and debug.traceback() or "")
end)

if ok_scan and scan3_published then
    _G.SBR_SCAN3_DONE = true
elseif ok_scan and scan3_skipped then
    _G.SBR_SCAN3_DONE = nil
    if scan_attempt >= MAX_SCAN_TRIES then
        scan_log("enclave_scan_skip", "tries=" .. tostring(scan_attempt)
            .. " " .. tostring(scan3_fail_reason or "reason=no_mod_loader_log"))
    end
else
    _G.SBR_SCAN3_DONE = nil
    if scan_attempt >= MAX_SCAN_TRIES then
        scan_log("scan2_error", "tries=" .. tostring(scan_attempt) .. " err="
            .. tostring(err_scan):gsub("[\r\n]+", "\\n"))
    end
end
