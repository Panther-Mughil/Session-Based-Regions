-- SBR 1.0.4 runtime scanner. Runs as its own chunk from both SBR timer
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
_G.SBR_SCAN3_ATTEMPTED = true
--
-- One job only: read every loaded mod's data/sbr/enclave.json (format 2) and
-- data/sbr/addons/<enclave_mod_id>.json from the roots named in
-- mod-loader.log, validate them as plain JSON data, merge add-ons and publish
-- the Enclave tables in _G.SBR_RUNTIME_SCAN.enclaves.
--
-- There is no base-game scan, no construction-menu scan, no host hide set and
-- no asset-XML reading in 1.0.4. A GUID below 1,000,000,000 is in the base-game
-- range and is refused (the offline tools/check_enclave_file.py checks that
-- every GUID exists in the Enclave mod). Files use the SBR2_ prefix.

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
local LOG_STATE = _G.SBR2_SCAN_LOG_STATE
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
    -- Enclave file reader (data only), format 2.
    -- -----------------------------------------------------------------------
    local ENCLAVE_MAX_BYTES = 262144
    local SUPPORTED_ENCLAVE_FORMAT = 2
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
    -- Retired Enbesa names still present in old Enclave files are ignored
    -- silently, with any value; every other unknown name still warns.
    local IGNORED_NETWORK_ITEMS = {
        enbesa_dirt_road = true,
        enbesa_brick_road = true,
        enbesa_quay = true,
    }

    local function enclave_log(token, detail)
        scan_log(token, detail)
    end

    -- Small JSON decoder (data only). Arrays carry a marker metatable so an
    -- empty list and an empty object stay distinguishable.
    local JSON_ARRAY = {}
    local function json_decode_impl(text)
        local pos, len = 1, #text
        local function fail(msg) error({ json_err = msg }, 0) end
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
            skip_ws()
            if text:byte(pos) == 125 then pos = pos + 1 return obj end
            while pos <= len do
                skip_ws()
                if text:byte(pos) ~= 34 then fail("expected key") end
                local key = parse_string()
                skip_ws()
                if text:byte(pos) ~= 58 then fail("expected :") end
                pos = pos + 1
                skip_ws()
                obj[key] = parse_value(depth + 1)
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
            if b == 110 and text:sub(pos, pos + 3) == "null" then pos = pos + 4 return nil end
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
        return v
    end
    local function json_decode(text)
        local ok, res = pcall(json_decode_impl, text)
        if not ok then
            local err = res
            if type(err) == "table" and err.json_err then return nil, err.json_err end
            return nil, tostring(err)
        end
        return res, nil
    end
    local function is_json_array(t)
        return type(t) == "table" and getmetatable(t) == JSON_ARRAY
    end
    local function is_json_object(t)
        return type(t) == "table" and getmetatable(t) ~= JSON_ARRAY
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

    local BASE_GROUPED_FIELDS = {
        sbr_enclave_format = true, format_version = true, format = true,
        mod_id = true, mod_name = true, name = true, session = true,
        host = true, region = true, tiers = true, tabs = true, start = true,
        entry = true, population = true, tier_good = true, own_trigger = true,
        keep_visible = true, about = true, network = true, flags = true,
        protected = true,
    }
    local ADDON_FIELDS = {
        sbr_enclave_format = true, format_version = true, format = true,
        mod_id = true, mod_name = true, adds_to = true, about = true,
        tiers = true, tabs = true, start = true, entry = true,
        population = true, tier_good = true, own_trigger = true,
        menu = true, other = true, keep_visible = true, flags = true,
    }
    local POP_FIELDS = { tier = true, count = true, guids = true }
    local FLAG_FIELDS = { flag = true, guids = true }

    local function validate_enclave_doc(doc, opts)
        local warnings = {}
        local function warn(msg) warnings[#warnings + 1] = msg end
        if not is_json_object(doc) then return nil, "not_object" end
        local version = doc.sbr_enclave_format
        if version == nil then version = doc.format_version end
        if version == nil then version = doc.format end
        if version == nil then return nil, "missing_field:format" end
        if type(version) ~= "number" or version ~= math.floor(version) then
            return nil, "bad_format"
        end
        if version < 1 then return nil, "bad_format" end
        if version ~= SUPPORTED_ENCLAVE_FORMAT then
            return nil, "unsupported_format:" .. tostring(version)
        end

        local allowed = opts.is_addon and ADDON_FIELDS or BASE_GROUPED_FIELDS
        for field in pairs(doc) do
            if not allowed[field] then warn("unknown_field:" .. tostring(field)) end
        end

        local mod_id = doc.mod_id
        if doc.mod_id ~= nil then
            if type(doc.mod_id) ~= "string" or not doc.mod_id:match("^[%w_]+$")
                    or doc.mod_id:find("-", 1, true) then
                return nil, "mod_id_mismatch"
            end
            if doc.mod_id ~= opts.mod.mod_id then
                return nil, "mod_id_mismatch:expected=" .. tostring(opts.mod.mod_id)
            end
            mod_id = doc.mod_id
        else
            mod_id = opts.mod.mod_id
        end
        if mod_id == nil or mod_id == "" then return nil, "missing_field:mod_id" end

        local rec = {
            path = opts.path, mod_id = mod_id, holding_mod = opts.mod,
            tiers = {}, tier_names = {}, tabs = {}, start = {}, entry = {},
            population = {}, tier_good = {}, own_trigger = {},
            keep_visible = {}, flags = {}, protected = {}, warnings = warnings,
        }
        if not opts.is_addon then
            if type(doc.name) ~= "string" or doc.name == "" then
                return nil, "missing_field:name"
            end
            rec.name = doc.name
            if doc.session == nil then return nil, "missing_field:session" end
            local sraw = raw_guid_digits(doc.session)
            if sraw and tonumber(sraw) < MIN_MOD_GUID then
                return nil, "base_game_guid:" .. sraw
            end
            local sid = guid_text(doc.session)
            if not sid then return nil, "bad_guid:session" end
            rec.session = sid
            -- Format 2: Mod1 is the only region. host is optional; if given
            -- it must name mod1.
            if doc.host ~= nil then
                if type(doc.host) ~= "string"
                        or (doc.host ~= "mod1" and doc.host ~= "Mod1") then
                    return nil, "unknown_host"
                end
            end
            rec.region = "Mod1"
        else
            if doc.adds_to ~= nil then
                if type(doc.adds_to) ~= "string" or not doc.adds_to:match("^[%w_]+$")
                        or doc.adds_to:find("-", 1, true) then
                    return nil, "bad_adds_to"
                end
                if opts.target and doc.adds_to ~= opts.target then
                    return nil, "addon_orphan:" .. tostring(doc.adds_to)
                end
            end
        end

        -- tiers: object name -> GUID
        if doc.tiers ~= nil then
            if not is_json_object(doc.tiers) then return nil, "bad_tiers" end
            for tname, tval in pairs(doc.tiers) do
                if type(tname) ~= "string" or not tname:match("^[%a_][%w_]*$")
                        or tname:find("-", 1, true) then
                    return nil, "bad_tier_name:" .. tostring(tname)
                end
                local traw = raw_guid_digits(tval)
                if traw and tonumber(traw) < MIN_MOD_GUID then
                    return nil, "base_game_guid:" .. traw
                end
                local g = guid_text(tval)
                if not g then return nil, "bad_guid:tier:" .. tostring(tname) end
                if rec.tiers[tname] then return nil, "duplicate_tier:" .. tname end
                rec.tiers[tname] = g
                rec.tier_names[#rec.tier_names + 1] = tname
            end
        end

        -- Network levels: the six shared Mod1 Network items. Names not in
        -- the table are ignored with a warning, except the retired Enbesa
        -- names, which are ignored silently with any value.
        if not opts.is_addon then
            local net = doc.network
            if net ~= nil and not is_json_object(net) then return nil, "bad_network" end
            net = net or {}
            for nname in pairs(net) do
                if not NETWORK_ITEMS[nname] and not IGNORED_NETWORK_ITEMS[nname] then
                    warn("unknown_network_item:" .. tostring(nname))
                end
            end
            rec.network = {}
            for _, nname in ipairs(NETWORK_NAMES) do
                local item = NETWORK_ITEMS[nname]
                local rule = net[nname]
                if rule == nil then rule = NETWORK_DEFAULT[nname] end
                local row = { item = item, level = 0, count = 0 }
                if rule == "never" then
                    row.count = -1
                elseif is_json_object(rule) then
                    if not rec.tiers[rule.tier] then
                        return nil, "unknown_tier:" .. tostring(rule.tier)
                    end
                    local c = rule.count
                    if type(c) ~= "number" or c ~= math.floor(c) or c <= 0 then
                        return nil, "bad_count"
                    end
                    row.level, row.count = tonumber(rec.tiers[rule.tier]), c
                elseif rule ~= "start" then
                    return nil, "bad_network:" .. tostring(nname)
                end
                rec.network[#rec.network + 1] = row
            end
            table.sort(rec.network, function(a, b) return a.item < b.item end)
        end

        local claimed = {}
        local tabs_seen = {}
        local function claim_guid(section, v)
            local raw = raw_guid_digits(v)
            -- tier_good is the goods list; a shared submod good may keep an
            -- older number such as shared Rice (1440200).
            if raw and section ~= "tier_good" and tonumber(raw) < MIN_MOD_GUID then
                return nil, "base_game_guid:" .. raw
            end
            local g = guid_text(v)
            if not g then return nil, "bad_guid:" .. section end
            local n = tonumber(g)
            if section == "tabs" then
                if tabs_seen[g] then return nil, "duplicate_guid:" .. g end
                tabs_seen[g] = true
            else
                if claimed[g] then return nil, "duplicate_guid:" .. g end
                claimed[g] = section
            end
            return n
        end
        local function add_guid_list(section, raw, dest)
            if raw == nil then return nil end
            if not is_json_array(raw) then return "bad_" .. section end
            for _, v in ipairs(raw) do
                local n, err = claim_guid(section, v)
                if not n then return err end
                dest[#dest + 1] = n
            end
            return nil
        end

        for _, field in ipairs({ "tabs", "start", "entry", "tier_good", "own_trigger" }) do
            local dest = rec[field]
            local err = add_guid_list(field, doc[field], dest)
            if err then return nil, err end
        end
        if doc.population ~= nil then
            if not is_json_array(doc.population) then return nil, "bad_population" end
            for _, row in ipairs(doc.population) do
                if not is_json_object(row) then return nil, "bad_population_row" end
                for f in pairs(row) do
                    if not POP_FIELDS[f] then warn("unknown_field:population." .. tostring(f)) end
                end
                local tname = row.tier
                if type(tname) ~= "string" or not rec.tiers[tname] then
                    return nil, "unknown_tier:" .. tostring(tname)
                end
                local count = row.count
                if type(count) ~= "number" or count ~= math.floor(count) or count <= 0 then
                    return nil, "bad_count"
                end
                if not is_json_array(row.guids) then return nil, "bad_population_row" end
                local guids = {}
                for _, v in ipairs(row.guids) do
                    local n, err = claim_guid("population", v)
                    if not n then return nil, err end
                    guids[#guids + 1] = n
                end
                rec.population[#rec.population + 1] = {
                    tier = tname, count = count, guids = guids,
                }
            end
        end

        if doc.keep_visible ~= nil then
            if not is_json_array(doc.keep_visible) then return nil, "bad_keep_visible" end
            for _, v in ipairs(doc.keep_visible) do
                local n, err = claim_guid("keep_visible", v)
                if not n then return nil, err end
                rec.keep_visible[#rec.keep_visible + 1] = n
            end
        end

        -- flags: [{ "flag": GUID, "guids": [GUID, ...] }]. When the author's
        -- own FeatureUnlock flag is open in the savegame, its items open in
        -- this Enclave. The flag asset itself is claimed so two Enclaves
        -- cannot share one flag.
        if doc.flags ~= nil then
            if not is_json_array(doc.flags) then return nil, "bad_flags" end
            for _, row in ipairs(doc.flags) do
                if not is_json_object(row) then return nil, "bad_flags_row" end
                for f in pairs(row) do
                    if not FLAG_FIELDS[f] then warn("unknown_field:flags." .. tostring(f)) end
                end
                local fraw = raw_guid_digits(row.flag)
                if fraw and tonumber(fraw) < MIN_MOD_GUID then
                    return nil, "base_game_guid:" .. fraw
                end
                local fn, ferr = claim_guid("flags", row.flag)
                if not fn then return nil, ferr end
                if not is_json_array(row.guids) then return nil, "bad_flags_row" end
                local guids = {}
                for _, v in ipairs(row.guids) do
                    local n, err = claim_guid("flags", v)
                    if not n then return nil, err end
                    guids[#guids + 1] = n
                end
                rec.flags[#rec.flags + 1] = { flag = fn, guids = guids }
            end
        end

        -- protected: GUIDs an add-on may not remove. Without the list, the
        -- Enclave's tabs and start items are protected.
        if doc.protected ~= nil then
            if not is_json_array(doc.protected) then return nil, "bad_protected" end
            for _, v in ipairs(doc.protected) do
                local raw = raw_guid_digits(v)
                if raw and tonumber(raw) < MIN_MOD_GUID then
                    return nil, "base_game_guid:" .. raw
                end
                local g = guid_text(v)
                if not g then return nil, "bad_guid:protected" end
                rec.protected[#rec.protected + 1] = tonumber(g)
            end
        else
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

        local tier_seen = {}
        for tname, g in pairs(rec.tiers) do
            if tier_seen[g] then return nil, "duplicate_guid:" .. g end
            tier_seen[g] = true
        end

        return rec, nil
    end

    -- -----------------------------------------------------------------------
    -- Add-on section reader (data only). Tolerant: a bad entry is dropped and
    -- logged, the rest of the section and the other sections still load.
    -- -----------------------------------------------------------------------
    local refused_entries = 0
    local function addon_guid(v, allow_old)
        local raw = raw_guid_digits(v)
        if raw and not allow_old and tonumber(raw) < MIN_MOD_GUID then
            return nil, "base_game_guid:" .. raw
        end
        local g = guid_text(v)
        if not g then return nil, "bad_guid" end
        return tonumber(g)
    end

    local function parse_addon_section(section, addon_mod, target_id, root_format, path,
            target_tiers)
        if not is_json_object(section) then return nil, "not_object" end
        local warnings = {}
        local rec = {
            path = path, mod_id = addon_mod.mod_id, holding_mod = addon_mod,
            addon_id = addon_mod.mod_id, kind = "addon",
            tiers = {}, tier_names = {}, tabs = {}, start = {}, entry = {},
            population = {}, tier_good = {}, own_trigger = {}, keep_visible = {},
            flags = {}, change = {}, remove = {}, warnings = warnings,
        }
        local function drop(reason, section_name, value)
            refused_entries = refused_entries + 1
            enclave_log("enclave_warn", "addon=" .. tostring(addon_mod.mod_id)
                .. " adds_to=" .. tostring(target_id)
                .. " entry_refused:" .. tostring(reason) .. ":"
                .. tostring(section_name) .. ":" .. tostring(value))
        end
        local version = section.sbr_enclave_format
        if version == nil then version = section.format_version end
        if version == nil then version = section.format end
        if version == nil then version = root_format end
        if version == nil then return nil, "missing_field:format" end
        if type(version) ~= "number" or version ~= math.floor(version) then
            return nil, "bad_format"
        end
        if version < 1 then return nil, "bad_format" end
        if version ~= SUPPORTED_ENCLAVE_FORMAT then
            return nil, "unsupported_format:" .. tostring(version)
        end
        if section.mod_id ~= nil then
            if type(section.mod_id) ~= "string" or not section.mod_id:match("^[%w_]+$")
                    or section.mod_id:find("-", 1, true) then
                return nil, "mod_id_mismatch"
            end
            if section.mod_id ~= addon_mod.mod_id then
                return nil, "mod_id_mismatch:expected=" .. tostring(addon_mod.mod_id)
            end
        end
        if section.adds_to ~= nil then
            if type(section.adds_to) ~= "string" or not section.adds_to:match("^[%w_]+$")
                    or section.adds_to:find("-", 1, true) then
                return nil, "bad_adds_to"
            end
            if section.adds_to ~= target_id then
                return nil, "addon_orphan:" .. tostring(section.adds_to)
            end
        end
        local allowed_section = {
            sbr_enclave_format = true, format_version = true, format = true,
            mod_id = true, mod_name = true, adds_to = true, about = true,
            add = true, change = true, remove = true,
        }
        for f in pairs(section) do
            if not allowed_section[f] then
                warnings[#warnings + 1] = "unknown_field:" .. tostring(f)
            end
        end
        local add = section.add
        if add == nil then add = {} end
        if not is_json_object(add) then return nil, "bad_add" end
        local allowed_add = {
            sbr_enclave_format = true, format_version = true, format = true,
            mod_id = true, mod_name = true, adds_to = true, about = true,
            tiers = true, tabs = true, start = true, entry = true,
            population = true, tier_good = true, own_trigger = true,
            keep_visible = true, flags = true,
        }
        for f in pairs(add) do
            if not allowed_add[f] then
                warnings[#warnings + 1] = "unknown_field:add." .. tostring(f)
            end
        end
        local claimed = {}
        local tabs_seen = {}
        local function add_list(section_name, raw, dest, allow_old)
            if raw == nil then return end
            if not is_json_array(raw) then
                drop("bad_" .. section_name, section_name, "list")
                return
            end
            for _, v in ipairs(raw) do
                local n, err = addon_guid(v, allow_old)
                if not n then
                    drop(tostring(err), section_name, v)
                elseif section_name == "tabs" then
                    if tabs_seen[n] then
                        drop("duplicate_guid", section_name, v)
                    else
                        tabs_seen[n] = true
                        dest[#dest + 1] = n
                    end
                else
                    if claimed[n] then
                        drop("duplicate_guid", section_name, v)
                    else
                        claimed[n] = true
                        dest[#dest + 1] = n
                    end
                end
            end
        end
        if add.tiers ~= nil then
            if not is_json_object(add.tiers) then
                drop("bad_tiers", "tiers", "object")
            else
                local names = {}
                for tname in pairs(add.tiers) do names[#names + 1] = tname end
                table.sort(names)
                for _, tname in ipairs(names) do
                    local tval = add.tiers[tname]
                    if type(tname) ~= "string" or not tname:match("^[%a_][%w_]*$")
                            or tname:find("-", 1, true) then
                        drop("bad_tier_name", "tiers", tname)
                    else
                        local n, err = addon_guid(tval, false)
                        if not n then
                            drop(tostring(err) .. ":tier", "tiers", tname)
                        elseif claimed[n] then
                            drop("duplicate_guid", "tiers", tname)
                        else
                            claimed[n] = true
                            rec.tiers[tname] = n
                            rec.tier_names[#rec.tier_names + 1] = tname
                        end
                    end
                end
            end
        end
        for _, section_name in ipairs({ "tabs", "start", "entry", "own_trigger", "keep_visible" }) do
            add_list(section_name, add[section_name], rec[section_name], false)
        end
        add_list("tier_good", add.tier_good, rec.tier_good, true)
        if add.population ~= nil then
            if not is_json_array(add.population) then
                drop("bad_population", "population", "list")
            else
                for _, row in ipairs(add.population) do
                    if not is_json_object(row) then
                        drop("bad_population_row", "population", "row")
                    else
                        for f in pairs(row) do
                            if not POP_FIELDS[f] then
                                warnings[#warnings + 1] =
                                    "unknown_field:population." .. tostring(f)
                            end
                        end
                        local tname = row.tier
                        local count = row.count
                        local tier_ok = type(tname) == "string"
                            and (rec.tiers[tname] ~= nil
                                or (target_tiers and target_tiers[tname] ~= nil))
                        if not tier_ok then
                            drop("unknown_tier", "population", tostring(tname))
                        elseif type(count) ~= "number" or count ~= math.floor(count)
                                or count <= 0 then
                            drop("bad_count", "population", tostring(count))
                        elseif not is_json_array(row.guids) then
                            drop("bad_population_row", "population", "guids")
                        else
                            local guids = {}
                            for _, v in ipairs(row.guids) do
                                local n, err = addon_guid(v, false)
                                if not n then
                                    drop(tostring(err), "population", v)
                                elseif claimed[n] then
                                    drop("duplicate_guid", "population", v)
                                else
                                    claimed[n] = true
                                    guids[#guids + 1] = n
                                end
                            end
                            if #guids > 0 then
                                rec.population[#rec.population + 1] = {
                                    tier = tname, count = count, guids = guids,
                                }
                            end
                        end
                    end
                end
            end
        end
        if add.flags ~= nil then
            if not is_json_array(add.flags) then
                drop("bad_flags", "flags", "list")
            else
                for _, row in ipairs(add.flags) do
                    if not is_json_object(row) then
                        drop("bad_flags_row", "flags", "row")
                    else
                        local fn, ferr = addon_guid(row.flag, false)
                        if not fn then
                            drop(tostring(ferr) .. ":flag", "flags", tostring(row.flag))
                        elseif claimed[fn] then
                            drop("duplicate_guid", "flags", tostring(row.flag))
                        elseif not is_json_array(row.guids) then
                            drop("bad_flags_row", "flags", "guids")
                        else
                            local guids = {}
                            for _, v in ipairs(row.guids) do
                                local n, err = addon_guid(v, false)
                                if not n then
                                    drop(tostring(err), "flags", v)
                                elseif claimed[n] then
                                    drop("duplicate_guid", "flags", v)
                                else
                                    claimed[n] = true
                                    guids[#guids + 1] = n
                                end
                            end
                            if #guids > 0 then
                                claimed[fn] = true
                                rec.flags[#rec.flags + 1] = { flag = fn, guids = guids }
                            end
                        end
                    end
                end
            end
        end
        if section.change ~= nil then
            if not is_json_array(section.change) then
                drop("bad_change", "change", "list")
            else
                for _, row in ipairs(section.change) do
                    if not is_json_object(row) then
                        drop("bad_change_row", "change", "row")
                    else
                        local g, gerr = addon_guid(row.guid, false)
                        if not g then
                            drop(tostring(gerr) .. ":change", "change", tostring(row.guid))
                        else
                            local rule = row.rule
                            local parsed, rerr = nil, nil
                            if rule == "start" then
                                parsed = { kind = "start" }
                            elseif is_json_object(rule) then
                                if rule.tier ~= nil and rule.count ~= nil
                                        and rule.flag == nil then
                                    if type(rule.tier) ~= "string"
                                            or not rule.tier:match("^[%a_][%w_]*$") then
                                        rerr = "bad_change_rule"
                                    elseif type(rule.count) ~= "number"
                                            or rule.count ~= math.floor(rule.count)
                                            or rule.count <= 0 then
                                        rerr = "bad_count"
                                    else
                                        parsed = { kind = "population",
                                            tier = rule.tier, count = rule.count }
                                    end
                                elseif rule.flag ~= nil and rule.tier == nil
                                        and rule.count == nil then
                                    local fn, ferr = addon_guid(rule.flag, false)
                                    if not fn then
                                        rerr = tostring(ferr)
                                    else
                                        parsed = { kind = "flag", flag = fn }
                                    end
                                else
                                    rerr = "bad_change_rule"
                                end
                            else
                                rerr = "bad_change_rule"
                            end
                            if not parsed then
                                drop(tostring(rerr) .. ":change", "change", tostring(g))
                            else
                                rec.change[#rec.change + 1] = { guid = g, rule = parsed }
                            end
                        end
                    end
                end
            end
        end
        if section.remove ~= nil then
            if not is_json_array(section.remove) then
                drop("bad_remove", "remove", "list")
            else
                local seen = {}
                for _, v in ipairs(section.remove) do
                    local n, err = addon_guid(v, false)
                    if not n then
                        drop(tostring(err), "remove", v)
                    elseif not seen[n] then
                        seen[n] = true
                        rec.remove[#rec.remove + 1] = n
                    end
                end
            end
        end
        return rec, nil
    end

    -- ---- read candidate Enclave files --------------------------------
    local base_candidates = {}
    local skipped = 0
    local loaded_count = 0
    for _, mod in ipairs(mods_list) do
        local path = slash(mod.path) .. "/data/sbr/enclave.json"
        local text = mod.enclave_text
        if text then
            loaded_count = loaded_count + 1
            local doc, rerr
            if #text > ENCLAVE_MAX_BYTES then rerr = "too_large"
            else
                if text:sub(1, 3) == "\239\187\191" then text = text:sub(4) end
                local jerr
                doc, jerr = json_decode(text)
                if doc == nil then rerr = "bad_json" end
            end
            if not doc then
                skipped = skipped + 1
                enclave_log("enclave_skip", "path=" .. path .. " mod="
                    .. tostring(mod.mod_id) .. " reason=" .. tostring(rerr))
            else
                local rec, verr = validate_enclave_doc(doc, {
                    is_addon = false, path = path, mod = mod,
                })
                if not rec then
                    skipped = skipped + 1
                    enclave_log("enclave_skip", "path=" .. path .. " mod="
                        .. tostring(mod.mod_id) .. " reason=" .. tostring(verr))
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
        -- tier_good is never locked, so it never claims a GUID between
        -- Enclaves or add-ons (shared goods may repeat in any number).
        for _, g in ipairs(rec.own_trigger) do set[g] = true end
        for _, g in ipairs(rec.keep_visible) do set[g] = true end
        for _, row in ipairs(rec.population) do
            for _, g in ipairs(row.guids) do set[g] = true end
        end
        for _, row in ipairs(rec.flags or {}) do
            set[row.flag] = true
            for _, g in ipairs(row.guids) do set[g] = true end
        end
        for _, g in pairs(rec.tiers) do set[tonumber(g)] = true end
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
        -- tiers first: a refused tier drops its population rows too.
        local dropped_tiers = {}
        local dropped_levels = {}
        local tier_names = {}
        for tname in pairs(rec.tiers) do tier_names[#tier_names + 1] = tname end
        table.sort(tier_names)
        for _, tname in ipairs(tier_names) do
            local g = rec.tiers[tname]
            local owner = global_claims[g]
            if owner and owner ~= rec.mod_id then
                refuse_entry(rec, "tier", g, owner)
                dropped_tiers[tname] = true
                dropped_levels[g] = true
                rec.tiers[tname] = nil
            end
        end
        -- plain GUID lists; tier_good never claims between Enclaves
        for _, section in ipairs({ "tabs", "start", "entry",
                "own_trigger", "keep_visible" }) do
            local list = rec[section]
            local kept = {}
            for i = 1, #list do
                local g = list[i]
                local owner = global_claims[g]
                if owner and owner ~= rec.mod_id then
                    refuse_entry(rec, section, g, owner)
                else
                    kept[#kept + 1] = g
                end
            end
            rec[section] = kept
        end
        -- population rows: refuse one guid, keep the row and file
        local rows = {}
        for i = 1, #rec.population do
            local row = rec.population[i]
            if not dropped_tiers[row.tier] then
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
        -- network rules whose tier was refused stay closed
        for i = 1, #(rec.network or {}) do
            local row = rec.network[i]
            if row.level and dropped_levels[row.level] then
                row.count = -1
            end
        end
        for g in pairs(claimed_set(rec)) do
            global_claims[g] = rec.mod_id
            if base_owner[g] == nil then base_owner[g] = rec.mod_id end
        end
        accepted[#accepted + 1] = rec
    end

    -- tier_good may share a GUID with another tier_good entry (goods are
    -- shared between Enclaves and add-ons), but not with a lockable item of
    -- another Enclave. Refuse that tier_good entry only.
    for _, rec in ipairs(accepted) do
        local kept = {}
        for _, g in ipairs(rec.tier_good) do
            local owner = global_claims[g]
            if owner and owner ~= rec.mod_id then
                refuse_entry(rec, "tier_good", g, owner)
            else
                kept[#kept + 1] = g
            end
        end
        rec.tier_good = kept
    end

    -- ---- add-on files ------------------------------------------------
    -- Base merged records first, then all add-on files are collected:
    -- old form data/sbr/addons/<enclave_mod_id>.json and new form
    -- data/sbr/addons.json with an "enclaves" section per Enclave mod_id.
    local addon_ok_count = 0
    local base_by_mod = {}
    local merged_by_mod = {}
    for _, rec in ipairs(accepted) do
        local merged = {
            session = rec.session, name = rec.name, region = rec.region,
            mod_id = rec.mod_id, path = rec.path, tiers = {}, tabs = {},
            start = {}, entry = {}, population = {}, tier_good = {},
            own_trigger = {}, keep_visible = {}, flags = {},
            protected = rec.protected or {}, removed = {},
            warnings = rec.warnings or {}, network = rec.network,
        }
        for k, v in pairs(rec.tiers) do merged.tiers[k] = v end
        for _, f in ipairs({ "tabs", "start", "entry", "tier_good", "own_trigger", "keep_visible" }) do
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
        base_by_mod[rec.mod_id] = rec
        merged_by_mod[rec.mod_id] = merged
    end

    local addons_by_target = {}
    local function push_addon(target_id, arec)
        local list = addons_by_target[target_id]
        if not list then list = {} addons_by_target[target_id] = list end
        list[#list + 1] = arec
    end

    -- New form: one data/sbr/addons.json with "enclaves": { mod_id: section }.
    for _, mod in ipairs(mods_list) do
        if mod.addons_text ~= nil then
            local apath = slash(mod.path) .. "/data/sbr/addons.json"
            loaded_count = loaded_count + 1
            local adoc, aerr
            if #mod.addons_text > ENCLAVE_MAX_BYTES then aerr = "too_large"
            else
                local atext = mod.addons_text
                if atext:sub(1, 3) == "\239\187\191" then atext = atext:sub(4) end
                local jerr
                adoc, jerr = json_decode(atext)
                if adoc == nil then aerr = "bad_json" end
            end
            if not adoc then
                skipped = skipped + 1
                enclave_log("enclave_skip", "path=" .. apath .. " mod="
                    .. tostring(mod.mod_id) .. " reason=" .. tostring(aerr))
            elseif not is_json_object(adoc) then
                skipped = skipped + 1
                enclave_log("enclave_skip", "path=" .. apath .. " mod="
                    .. tostring(mod.mod_id) .. " reason=not_object")
            else
                local root_format = adoc.sbr_enclave_format
                if root_format == nil then root_format = adoc.format_version end
                if root_format == nil then root_format = adoc.format end
                local root_err = nil
                if root_format == nil then root_err = "missing_field:format"
                elseif type(root_format) ~= "number" or root_format ~= math.floor(root_format) then
                    root_err = "bad_format"
                elseif root_format < 1 then root_err = "bad_format"
                elseif root_format ~= SUPPORTED_ENCLAVE_FORMAT then
                    root_err = "unsupported_format:" .. tostring(root_format)
                end
                if not root_err and adoc.mod_id ~= nil then
                    if type(adoc.mod_id) ~= "string"
                            or not adoc.mod_id:match("^[%w_]+$")
                            or adoc.mod_id:find("-", 1, true) then
                        root_err = "mod_id_mismatch"
                    elseif adoc.mod_id ~= mod.mod_id then
                        root_err = "mod_id_mismatch:expected=" .. tostring(mod.mod_id)
                    end
                end
                if root_err then
                    skipped = skipped + 1
                    enclave_log("enclave_skip", "path=" .. apath .. " mod="
                        .. tostring(mod.mod_id) .. " reason=" .. tostring(root_err))
                elseif not is_json_object(adoc.enclaves) then
                    skipped = skipped + 1
                    enclave_log("enclave_skip", "path=" .. apath .. " mod="
                        .. tostring(mod.mod_id) .. " reason=bad_enclaves")
                else
                    local targets = {}
                    for tid in pairs(adoc.enclaves) do targets[#targets + 1] = tid end
                    table.sort(targets)
                    for _, tid in ipairs(targets) do
                        -- An Enclave that is not installed is ignored without an error.
                        if base_by_mod[tid] and mod.mod_id ~= tid then
                            local arec, verr = parse_addon_section(
                                adoc.enclaves[tid], mod, tid, root_format, apath,
                                base_by_mod[tid].tiers)
                            if not arec then
                                refused_entries = refused_entries + 1
                                enclave_log("enclave_warn", "addon=" .. tostring(mod.mod_id)
                                    .. " adds_to=" .. tostring(tid)
                                    .. " section_refused:" .. tostring(verr)
                                    .. " path=" .. apath)
                            else
                                push_addon(tid, arec)
                            end
                        end
                    end
                end
            end
        end
    end

    -- Old form: data/sbr/addons/<enclave_mod_id>.json, one file per Enclave.
    for _, target in ipairs(accepted) do
        for _, root in ipairs(all_roots) do
            local apath = root .. "/data/sbr/addons/" .. target.mod_id .. ".json"
            local atext = open_read(apath)
            if atext ~= nil then
                local mod = mod_record_for(root)
                if mod.mod_id ~= target.mod_id then
                    loaded_count = loaded_count + 1
                    local adoc, aerr
                    if #atext > ENCLAVE_MAX_BYTES then aerr = "too_large"
                    else
                        local text = atext
                        if text:sub(1, 3) == "\239\187\191" then text = text:sub(4) end
                        local jerr
                        adoc, jerr = json_decode(text)
                        if adoc == nil then aerr = "bad_json" end
                    end
                    if not adoc then
                        skipped = skipped + 1
                        enclave_log("enclave_skip", "path=" .. apath .. " mod="
                            .. tostring(mod.mod_id) .. " reason=" .. tostring(aerr))
                    elseif not is_json_object(adoc) then
                        skipped = skipped + 1
                        enclave_log("enclave_skip", "path=" .. apath .. " mod="
                            .. tostring(mod.mod_id) .. " reason=not_object")
                    else
                        local root_format = adoc.sbr_enclave_format
                        if root_format == nil then root_format = adoc.format_version end
                        if root_format == nil then root_format = adoc.format end
                        local section
                        if adoc.add ~= nil or adoc.change ~= nil or adoc.remove ~= nil then
                            section = adoc
                        else
                            section = {
                                sbr_enclave_format = root_format,
                                mod_id = adoc.mod_id, adds_to = adoc.adds_to,
                                about = adoc.about, mod_name = adoc.mod_name,
                                add = {},
                            }
                            for _, f in ipairs({ "tiers", "tabs", "start", "entry",
                                    "population", "tier_good", "own_trigger",
                                    "keep_visible", "flags" }) do
                                section.add[f] = adoc[f]
                            end
                        end
                        local arec, verr = parse_addon_section(
                            section, mod, target.mod_id, root_format, apath,
                            target.tiers)
                        if not arec then
                            skipped = skipped + 1
                            enclave_log("enclave_skip", "path=" .. apath .. " mod="
                                .. tostring(mod.mod_id) .. " reason=" .. tostring(verr))
                        else
                            push_addon(target.mod_id, arec)
                        end
                    end
                end
            end
        end
    end

    local function merged_has(merged, g)
        for _, field in ipairs({ "tabs", "start", "entry", "tier_good",
                "own_trigger", "keep_visible" }) do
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
    -- tier_good is free to share with any tier_good entry, but not with a
    -- lockable claim of another Enclave or an add-on.
    local function can_claim_tier_good(target_id, g)
        local bo = base_owner[g]
        if bo then
            if bo ~= target_id then
                return false, "other_enclave_item:" .. tostring(bo)
            end
            return false, "duplicate_guid"
        end
        local ao = addon_owner[g]
        if ao then return false, "other_addon_item:" .. tostring(ao) end
        return true, nil
    end
    local tier_good_addon_src = {}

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
        for _, field in ipairs({ "start", "entry", "tier_good", "own_trigger",
                "keep_visible" }) do
            for _, g in ipairs(rec[field]) do own_claims[g] = true end
        end
        for _, row in ipairs(rec.population) do
            for _, g in ipairs(row.guids) do own_claims[g] = true end
        end
        for _, row in ipairs(rec.flags or {}) do
            own_claims[row.flag] = true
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
            for _, field in ipairs({ "tabs", "start", "entry", "tier_good",
                    "own_trigger", "keep_visible" }) do
                local items = arec[field]
                for i = 1, #items do
                    local g = items[i]
                    if field == "tier_good" then
                        -- Shared goods may repeat in any number of tier_good
                        -- entries, but a tier_good entry may not name another
                        -- Enclave's lockable item.
                        local ok, why = can_claim_tier_good(target_id, g)
                        if ok then
                            merged.tier_good[#merged.tier_good + 1] = g
                            local by_target = tier_good_addon_src[target_id]
                            if not by_target then
                                by_target = {}
                                tier_good_addon_src[target_id] = by_target
                            end
                            local srcs = by_target[g]
                            if not srcs then srcs = {} by_target[g] = srcs end
                            srcs[addon_id] = true
                        else
                            log_addon_refuse(arec, target_id, why, field, g)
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
                local ok, why = can_claim_addon(addon_id, target_id, row.flag, own_claims)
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
                        claim_addon(addon_id, row.flag, own_claims)
                        merged.flags[#merged.flags + 1] = { flag = row.flag, guids = guids }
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
                    if rule.kind == "population" and not merged.tiers[rule.tier] then
                        rerr = "unknown_tier:" .. tostring(rule.tier)
                    elseif rule.kind == "flag" and not own_claims[rule.flag] then
                        local ok, why = can_claim_addon(addon_id, target_id,
                            rule.flag, own_claims)
                        if not ok then rerr = why end
                    end
                    if rerr then
                        log_addon_refuse(arec, target_id, rerr, "change", g)
                    else
                        for _, field in ipairs({ "start", "entry", "tier_good",
                                "own_trigger", "keep_visible" }) do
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
                                if not own_claims[rule.flag] then
                                    claim_addon(addon_id, rule.flag, own_claims)
                                end
                                merged.flags[#merged.flags + 1] = {
                                    flag = rule.flag, guids = { g },
                                }
                            end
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
                    for _, field in ipairs({ "tabs", "start", "entry", "tier_good",
                            "own_trigger", "keep_visible" }) do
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

    -- Final cross-check: a tier_good entry from any base file or add-on is
    -- refused when any Enclave (including its own) claims that GUID as a
    -- lockable item. tier_good-to-tier_good sharing stays free.
    local final_lockable = {}
    for _, rec in ipairs(final) do
        for g in pairs(claimed_set(rec)) do
            if final_lockable[g] == nil then final_lockable[g] = rec.mod_id end
        end
    end
    for _, rec in ipairs(final) do
        local base_rec = base_by_mod[rec.mod_id]
        local base_tg = {}
        if base_rec then
            for _, g in ipairs(base_rec.tier_good) do base_tg[g] = true end
        end
        -- This Enclave's own population tiers, and every other GUID it claims.
        -- A tier is not in content: listing it in tier_good is a harmless
        -- repeat, dropped silently; any other claim keeps its warning.
        local own_tiers = {}
        for _, tg in pairs(rec.tiers or {}) do own_tiers[tonumber(tg)] = true end
        local own_other = {}
        for _, g in ipairs(rec.tabs or {}) do own_other[g] = true end
        for _, g in ipairs(rec.start or {}) do own_other[g] = true end
        for _, g in ipairs(rec.entry or {}) do own_other[g] = true end
        for _, g in ipairs(rec.own_trigger or {}) do own_other[g] = true end
        for _, g in ipairs(rec.keep_visible or {}) do own_other[g] = true end
        for _, row in ipairs(rec.population or {}) do
            for _, g in ipairs(row.guids) do own_other[g] = true end
        end
        for _, row in ipairs(rec.flags or {}) do
            if row.flag then own_other[row.flag] = true end
            for _, g in ipairs(row.guids) do own_other[g] = true end
        end
        local kept = {}
        local refused_g = {}
        for _, g in ipairs(rec.tier_good) do
            local owner = final_lockable[g]
            if owner then
                if not refused_g[g] then
                    refused_g[g] = true
                    local own_tier_repeat = (owner == rec.mod_id)
                        and own_tiers[g] == true and not own_other[g]
                    if not own_tier_repeat then
                        if base_tg[g] then
                            refused_entries = refused_entries + 1
                            enclave_log("enclave_warn", "mod=" .. rec.mod_id
                                .. " entry_refused:duplicate_guid:tier_good:"
                                .. tostring(g) .. ":with:" .. tostring(owner))
                        end
                        local by_target = tier_good_addon_src[rec.mod_id]
                        local srcs = by_target and by_target[g]
                        if srcs then
                            local why = (owner ~= rec.mod_id)
                                and ("other_enclave_item:" .. tostring(owner))
                                or "duplicate_guid"
                            for src_addon in pairs(srcs) do
                                refused_entries = refused_entries + 1
                                enclave_log("enclave_warn", "addon=" .. tostring(src_addon)
                                    .. " adds_to=" .. tostring(rec.mod_id)
                                    .. " entry_refused:" .. why .. ":tier_good:"
                                    .. tostring(g))
                            end
                        end
                        if not base_tg[g] and not srcs then
                            refused_entries = refused_entries + 1
                            enclave_log("enclave_warn", "mod=" .. rec.mod_id
                                .. " entry_refused:duplicate_guid:tier_good:"
                                .. tostring(g) .. ":with:" .. tostring(owner))
                        end
                    end
                end
            else
                kept[#kept + 1] = g
            end
        end
        rec.tier_good = kept
    end

    -- ---- build the runtime tables ------------------------------------
    local progression, thresholds, forced, always, tier_goods = {}, {}, {}, {}, {}
    local content_by_session = {}
    local content_items_set = {}
    local content_owners = {}
    local keep_by_session = {}
    local lockable_by_session = {}
    local never_lock = {}
    local flags_out = {}
    local protected_out = {}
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
    for _, rec in ipairs(final) do
        local sid = tonumber(rec.session)
        local content = {}
        for _, f in ipairs({ "tabs", "start", "entry", "tier_good", "own_trigger" }) do
            for _, g in ipairs(rec[f]) do content[#content + 1] = g end
        end
        local rows = {}
        local prog_items = {}
        for _, row in ipairs(rec.population) do
            local level = tonumber(rec.tiers[row.tier])
            for _, g in ipairs(row.guids) do
                content[#content + 1] = g
                rows[#rows + 1] = { item = g, level = level, count = row.count }
                prog_items[#prog_items + 1] = g
            end
        end
        local flag_rows = {}
        local flag_covered = {}
        for _, row in ipairs(rec.flags or {}) do
            local guids = sorted_copy(row.guids)
            for _, g in ipairs(guids) do
                content[#content + 1] = g
                flag_covered[g] = true
            end
            flag_rows[#flag_rows + 1] = { flag = row.flag, guids = guids }
        end
        table.sort(flag_rows, function(a, b) return a.flag < b.flag end)
        for _, g in ipairs(rec.own_trigger or {}) do
            if not flag_covered[g] then
                local msg = "own_trigger_unremembered:" .. tostring(g)
                rec.warnings[#rec.warnings + 1] = msg
            end
        end
        table.sort(rows, function(a, b) return a.item < b.item end)
        local content_sorted = sorted_copy(content)
        progression[sid] = sorted_copy(prog_items)
        thresholds[sid] = rows
        forced[sid] = sorted_copy(rec.entry)
        always[sid] = sorted_copy(rec.start)
        local own_plus = {}
        for _, g in ipairs(rec.tier_good) do own_plus[#own_plus + 1] = g end
        for _, g in ipairs(rec.own_trigger) do own_plus[#own_plus + 1] = g end
        tier_goods[sid] = sorted_copy(own_plus)
        content_by_session[sid] = content_sorted
        keep_by_session[sid] = sorted_copy(rec.keep_visible)
        flags_out[sid] = flag_rows
        local prot = {}
        for _, g in ipairs(rec.protected or {}) do prot[g] = true end
        protected_out[sid] = prot
        removed_out[sid] = rec.removed or {}
        for _, g in ipairs(content_sorted) do
            content_items_set[g] = true
            if content_owners[g] == nil then content_owners[g] = sid end
        end
        -- Lockable items: content minus this Enclave's tier_good. Goods,
        -- lists, fertilities and populations belong in tier_good; the
        -- offline tools/check_enclave_file.py checks the kinds. SBR reads no
        -- asset XML at runtime. tier_good and keep_visible count only for
        -- the Enclave that lists them.
        local nl = {}
        for _, g in ipairs(rec.tier_good) do nl[g] = true end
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
            session = sid, mod_id = rec.mod_id, name = rec.name,
            region = rec.region, tiers = rec.tiers,
            tabs = sorted_copy(rec.tabs), start = always[sid], entry = forced[sid],
            population = rec.population, tier_good = sorted_copy(rec.tier_good),
            own_trigger = sorted_copy(rec.own_trigger),
            keep_visible = keep_by_session[sid], network = rec.network,
            flags = flag_rows, protected = sorted_copy(rec.protected or {}),
        }
        enclave_log("enclave_ok", "mod=" .. rec.mod_id .. " session="
            .. tostring(rec.session) .. " name=" .. tostring(rec.name)
            .. " region=" .. tostring(rec.region) .. " content="
            .. tostring(#content_sorted))
        for _, w in ipairs(rec.warnings or {}) do
            enclave_log("enclave_warn", "mod=" .. rec.mod_id .. " " .. tostring(w))
        end
    end
    table.sort(session_ids, num_sort)
    local content_items = {}
    for g in pairs(content_items_set) do content_items[#content_items + 1] = g end
    table.sort(content_items, num_sort)

    local enclave_out = {
        progression = progression, thresholds = thresholds,
        forced = forced, always = always, tier_goods = tier_goods,
        content = content_by_session, content_items = content_items,
        content_owners = content_owners, keep = keep_by_session,
        lockable = lockable_by_session, never_lock = never_lock,
        names = names, network = network_out, session_ids = session_ids,
        flags = flags_out, protected = protected_out, removed = removed_out,
        by_session = by_session_full,
    }
    enclave_log("enclave_scan", "loaded=" .. tostring(loaded_count)
        .. " accepted=" .. tostring(#final)
        .. " skipped=" .. tostring(skipped)
        .. " addons=" .. tostring(addon_ok_count))

    local token = tostring(os.time()) .. "-" .. tostring(os.clock())
    _G.SBR2_SCAN_TOKEN = token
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
    _G.SBR_SCAN3_ATTEMPTED = true
elseif ok_scan and scan3_skipped then
    _G.SBR_SCAN3_DONE = nil
    _G.SBR_SCAN3_ATTEMPTED = true
    if scan_attempt >= MAX_SCAN_TRIES then
        scan_log("enclave_scan_skip", "tries=" .. tostring(scan_attempt)
            .. " " .. tostring(scan3_fail_reason or "reason=no_mod_loader_log"))
    end
else
    _G.SBR_SCAN3_DONE = nil
    _G.SBR_SCAN3_ATTEMPTED = true
    if scan_attempt >= MAX_SCAN_TRIES then
        scan_log("scan2_error", "tries=" .. tostring(scan_attempt) .. " err="
            .. tostring(err_scan):gsub("[\r\n]+", "\\n"))
    end
end
