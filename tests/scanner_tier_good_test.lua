-- Offline test for scanner.lua's final tier_good cross-check and its network
-- names: an Enclave may list its own population tier in tier_good and is
-- dropped without a warning; its own start item and another Enclave's item
-- keep their warnings. The retired Enbesa network names are ignored silently
-- with any value; any other unknown network name still warns.
-- Run from the repository root: lua5.4 tests/scanner_tier_good_test.lua
-- Uses stubbed os.getenv and temporary fixture mods under tests/tmp_scanner_tg.

local SRC = "Source/data/sbr/scripts/scanner.lua"
local TMP = "tests/tmp_scanner_tg"
local LOGDIR = "tests"
local LOGFILE = LOGDIR .. "/SBR2_log.txt"

local failures = 0
local function check(cond, msg)
    if cond then
        print("ok   " .. msg)
    else
        failures = failures + 1
        print("FAIL " .. msg)
    end
end

local function mkdirs(path)
    os.execute('mkdir -p "' .. path .. '"')
end

local function write_file(path, text)
    local f = assert(io.open(path, "w"))
    f:write(text)
    f:close()
end

local function read_file(path)
    local f = io.open(path, "r")
    if not f then return nil end
    local s = f:read("*a")
    f:close()
    return s
end

-- Fixture GUIDs (10 digits, outside SBR's own block).
local TIER = 2001229101       -- Enclave A's own tier, also in its tier_good
local A_START = 2001229102    -- Enclave A's own start item
local TIER_TAB = 2001229104   -- Enclave A's own tier, also listed in its tabs
local A_FREE = 2001229120     -- shared tier_good item that stays
local B_START = 2001229130    -- Enclave B's start item, in A's tier_good

local A_DIR = TMP .. "/enclave_a"
local B_DIR = TMP .. "/enclave_b"
local ADDON_DIR = TMP .. "/addon_x"
local SBR_DIR = TMP .. "/session_based_regions"
mkdirs(A_DIR .. "/data/sbr")
mkdirs(B_DIR .. "/data/sbr")
mkdirs(ADDON_DIR .. "/data/sbr")
mkdirs(SBR_DIR .. "/data/sbr/assets")
mkdirs(SBR_DIR .. "/data/sbr/scripts")
mkdirs(SBR_DIR .. "/data/sbr/streets/dirt_road_01")
mkdirs(SBR_DIR .. "/data/sbr/quays/quay_01")
mkdirs(SBR_DIR .. "/data/sbr/icons")

write_file(A_DIR .. "/modinfo.json",
    '{"ModID": "enclave_a", "Version": "1.0.0"}\n')
write_file(B_DIR .. "/modinfo.json",
    '{"ModID": "enclave_b", "Version": "1.0.0"}\n')
write_file(ADDON_DIR .. "/modinfo.json",
    '{"ModID": "addon_x", "Version": "1.0.0"}\n')
-- SBR's own new folder layout must never be read as an add-on.
write_file(SBR_DIR .. "/modinfo.json",
    '{"ModID": "session_based_regions", "Version": "1.0.5"}\n')
write_file(SBR_DIR .. "/data/sbr/assets/sbr.include.xml", "<ModOps />\n")
write_file(SBR_DIR .. "/data/sbr/scripts/scanner.lua", "-- test\n")
write_file(SBR_DIR .. "/data/sbr/streets/dirt_road_01/dirt_road_01.cfg", "<Config />\n")
write_file(SBR_DIR .. "/data/sbr/quays/quay_01/quay_system_01.cfg", "<Config />\n")
write_file(SBR_DIR .. "/data/sbr/icons/icon_street_menu.png", "")
write_file(A_DIR .. "/data/sbr/enclave.json", [[
{
  "sbr_enclave_format": 2,
  "mod_id": "enclave_a",
  "session": 2001229100,
  "name": "Alpha",
  "tiers": { "worker": 2001229101, "worker2": 2001229104 },
  "tabs": [2001229104],
  "start": [2001229102],
  "tier_good": [2001229101, 2001229104, 2001229120, 2001229130],
  "network": {
    "dirt_road": "start",
    "quay": "start",
    "enbesa_dirt_road": "start",
    "enbesa_brick_road": { "tier": "worker", "count": 5 },
    "enbesa_quay": { "tier": "nope", "count": 0 },
    "mystery_road": "start"
  }
}
]])
write_file(B_DIR .. "/data/sbr/enclave.json", [[
{
  "sbr_enclave_format": 2,
  "mod_id": "enclave_b",
  "session": 2001229103,
  "name": "Beta",
  "start": [2001229130]
}
]])
-- An add-on lists Enclave A's own start item in A's tier_good.
write_file(ADDON_DIR .. "/data/sbr/addons.json", [[
{
  "sbr_enclave_format": 2,
  "enclaves": {
    "enclave_a": {
      "sbr_enclave_format": 2,
      "adds_to": "enclave_a",
      "add": { "tier_good": [2001229102] }
    }
  }
}
]])

local LOADER = TMP .. "/mod-loader.log"
write_file(LOADER, table.concat({
    "[info] Load mods",
    "[info] Load [Enclave] Alpha (x) (1.0, enclave_a) from " .. A_DIR,
    "[info] Load [Enclave] Beta (x) (1.0, enclave_b) from " .. B_DIR,
    "[info] Load [Addon] Addon (x) (1.0, addon_x) from " .. ADDON_DIR,
    "[info] Load [Shared] Session Based Regions (x) (1.0, session_based_regions) from " .. SBR_DIR,
}, "\n") .. "\n")

os.remove(LOGFILE)
local real_getenv = os.getenv
os.getenv = function(name)
    if name == "SBR_SCAN3_LOADER_LOG" then return LOADER end
    if name == "SBR_SCAN3_OUT_DIR" then return LOGDIR end
    return real_getenv(name)
end
_G.ts = {}
_G.SBR2_SCAN_LOG_STATE = { dir = LOGDIR, alt = nil, no_write = false }
_G.SBR_RUNTIME_SCAN = nil
_G.SBR_SCAN3_DONE = nil
_G.SBR_SCAN3_TRIES = nil

local chunk = assert(loadfile(SRC))
local ok, err = xpcall(chunk, debug.traceback)
os.getenv = real_getenv
check(ok, "scanner ran without error: " .. tostring(err))
check(_G.SBR_SCAN3_DONE == true, "scanner published its tables")

local encl = _G.SBR_RUNTIME_SCAN and _G.SBR_RUNTIME_SCAN.enclaves
local A_SID = 2001229100
local function contains(list, value)
    for _, v in ipairs(list or {}) do
        if v == value then return true end
    end
    return false
end

local log = read_file(LOGFILE) or ""
check(not log:find("session_based_regions", 1, true),
    "SBR's own data/sbr folders are not read as add-ons")
local warn_lines = {}
for line in log:gmatch("[^\n]+") do
    if line:find("enclave_warn", 1, true) then
        warn_lines[#warn_lines + 1] = line
    end
end
check(#warn_lines == 4, "four warnings: own tab-tier, own start item, other Enclave's item, unknown network name")
check(log:find("unknown_network_item:mystery_road", 1, true) ~= nil,
    "unknown network name still warns")
check(not log:find("unknown_network_item:enbesa_", 1, true),
    "retired Enbesa network names produce no warning")
check(not log:find("tier_good:" .. TIER .. ":", 1, true),
    "own tier listed in tier_good wrote no warning")
check(log:find("entry_refused:duplicate_guid:tier_good:" .. TIER_TAB .. ":with:enclave_a", 1, true) ~= nil,
    "own tier also claimed in tabs keeps its warning")
check(log:find("entry_refused:duplicate_guid:tier_good:" .. A_START, 1, true) ~= nil,
    "own start item in tier_good keeps its warning")
check(log:find("entry_refused:duplicate_guid:tier_good:" .. B_START .. ":with:enclave_b", 1, true) ~= nil,
    "other Enclave's item in tier_good keeps its warning")

if encl then
    check(contains(encl.by_session[A_SID].tier_good, A_FREE),
        "free tier_good item kept")
    check(not contains(encl.by_session[A_SID].tier_good, TIER),
        "own tier dropped from tier_good")
    check(not contains(encl.by_session[A_SID].tier_good, TIER_TAB),
        "own tab-tier dropped from tier_good")
    check(not contains(encl.by_session[A_SID].tier_good, A_START),
        "own start item dropped from tier_good")
    check(not contains(encl.by_session[A_SID].tier_good, B_START),
        "other Enclave's item dropped from tier_good")
    check(not contains(encl.content[A_SID], TIER),
        "own tier is not in content (neither locked nor unlocked)")
    check(contains(encl.lockable[A_SID], A_START),
        "own start item stays lockable")
    check(encl.never_lock[A_SID][A_FREE] == true,
        "free tier_good item is never locked")
    check(encl.never_lock[A_SID][TIER] == nil,
        "own tier is not in never_lock")
    local net_rows = (encl.network and encl.network[A_SID]) or {}
    local function net_row(item)
        for _, row in ipairs(net_rows) do
            if row.item == item then return row end
        end
        return nil
    end
    check(#net_rows == 6, "only the six shared network items published")
    check(net_row(2001229803) and net_row(2001229803).count == 0,
        "quay start kept")
    check(net_row(2001229807) and net_row(2001229807).count == -1,
        "snow road keeps its never default")
    local allowed_items = {
        [2001229801] = true, [2001229802] = true, [2001229803] = true,
        [2001229805] = true, [2001229806] = true, [2001229807] = true,
    }
    local all_allowed = true
    for _, row in ipairs(net_rows) do
        if not allowed_items[row.item] then all_allowed = false end
    end
    check(all_allowed, "only the six shared network items are published")
else
    check(false, "enclave tables published")
end

-- Cleanup fixture files and directories.
os.remove(LOGFILE)
os.remove(LOADER)
for _, d in ipairs({ A_DIR, B_DIR, ADDON_DIR }) do
    os.remove(d .. "/modinfo.json")
    os.remove(d .. "/data/sbr/enclave.json")
    os.remove(d .. "/data/sbr/addons.json")
    os.remove(d .. "/data/sbr")
    os.remove(d .. "/data")
    os.remove(d)
end
os.execute('rm -rf "' .. SBR_DIR .. '"')
os.remove(TMP)

if failures == 0 then
    print("ALL PASS")
    os.exit(0)
else
    print(failures .. " FAILURE(S)")
    os.exit(1)
end
