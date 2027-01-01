-- Offline test for format 3 never_lock: shared across mods, global lock
-- exclusion, base-game good allowed, and the old field names refused.
-- Run from the repository root: lua5.4 tests/scanner_tier_good_test.lua

local SRC = "Source/data/sbr/scripts/scanner.lua"
local TMP = "tests/tmp_scanner_tg"
local LOGDIR = "tests"
local LOGFILE = LOGDIR .. "/SBR2_log.txt"
local failures = 0
local function check(cond, msg)
    if cond then print("ok   " .. msg) else failures = failures + 1; print("FAIL " .. msg) end
end
local function mkdirs(p) os.execute('mkdir -p "' .. p .. '"') end
local function write_file(p, s) local f = assert(io.open(p, "w")); f:write(s); f:close() end
local function read_file(p) local f = io.open(p, "r"); if not f then return "" end; local s = f:read("*a"); f:close(); return s end
local function contains(l, v) for _, x in ipairs(l or {}) do if x == v then return true end end return false end

local A_DIR = TMP .. "/enclave_a"
local B_DIR = TMP .. "/enclave_b"
mkdirs(A_DIR .. "/data/sbr")
mkdirs(B_DIR .. "/data/sbr")
write_file(A_DIR .. "/modinfo.json", '{"ModID": "enclave_a", "Version": "1.0.0"}\n')
write_file(B_DIR .. "/modinfo.json", '{"ModID": "enclave_b", "Version": "1.0.0"}\n')
write_file(A_DIR .. "/data/sbr/enclave.json", [[
{
  "sbr_enclave_format": 3,
  "mod_id": "enclave_a",
  "session": 2001229100,
  "name": "Alpha",
  "population_levels": { "worker": 2001229101 },
  "tabs": [2001229104],
  "open_at_start": [2001229102],
  "open_by_switch": [ { "switch": 2001229105, "items": [2001229104] } ],
  "never_lock": [ 2001229101, 2001229120, 1440200 ],
  "roads": {
    "dirt_road": "start",
    "quay": { "level": "worker", "count": 5 },
    "canal": "never"
  }
}
]])
write_file(B_DIR .. "/data/sbr/enclave.json", [[
{
  "sbr_enclave_format": 3,
  "mod_id": "enclave_b",
  "session": 2001229103,
  "name": "Beta",
  "open_at_start": [ 2001229130 ],
  "never_lock": [ 2001229120 ]
}
]])
local LOADER = TMP .. "/mod-loader.log"
write_file(LOADER, table.concat({
    "[info] Load mods",
    "[info] Load [Enclave] Alpha (1, enclave_a) from " .. A_DIR,
    "[info] Load [Enclave] Beta (1, enclave_b) from " .. B_DIR,
}, "\n") .. "\n")
os.remove(LOGFILE)
local real_getenv = os.getenv
os.getenv = function(name)
    if name == "SBR_SCAN3_LOADER_LOG" then return LOADER end
    if name == "SBR_SCAN3_OUT_DIR" then return LOGDIR end
    return real_getenv(name)
end
_G.ts = {}
_G.SBR2_SCAN_LOG_STATE = { dir = LOGDIR, no_write = false }
_G.SBR_RUNTIME_SCAN = nil
_G.SBR_SCAN3_DONE = nil
_G.SBR_SCAN3_TRIES = nil
local ok, err = xpcall(assert(loadfile(SRC)), debug.traceback)
os.getenv = real_getenv
check(ok, "scanner ran: " .. tostring(err))
local log = read_file(LOGFILE)
check(not log:find("enclave_warn", 1, true), "no warnings for valid never_lock files")
check(log:find("accepted=2", 1, true) ~= nil, "both Enclaves accepted")
local encl = _G.SBR_RUNTIME_SCAN and _G.SBR_RUNTIME_SCAN.enclaves
local A_SID, B_SID = 2001229100, 2001229103
if encl then
    check(encl.never_lock[A_SID][2001229120] == true, "never_lock visible for all Enclaves")
    check(not contains(encl.lockable[A_SID], 2001229120), "never_lock item excluded from A lock list")
    check(not contains(encl.lockable[B_SID], 2001229120), "never_lock item excluded from B lock list")
    check(contains(encl.always[A_SID], 2001229102), "A start item kept")
    check(not contains(encl.content[A_SID], 2001229120), "never_lock-only item not in creative content")
else
    check(false, "tables published")
end
-- Old names are refused with the new name.
for _, old in ipairs({ "tier_good", "network" }) do
    write_file(A_DIR .. "/data/sbr/enclave.json",
        '{"sbr_enclave_format":3,"mod_id":"enclave_a","session":2001229100,"name":"A","open_at_start":[2001229102],"'
        .. old .. '":[]}')
    os.remove(LOGFILE)
    _G.SBR2_SCAN_LOG_STATE = { dir = LOGDIR, no_write = false }
    _G.SBR_RUNTIME_SCAN = nil
    _G.SBR_SCAN3_DONE = nil
    _G.SBR_SCAN3_TRIES = nil
    os.getenv = function(name)
        if name == "SBR_SCAN3_LOADER_LOG" then return LOADER end
        if name == "SBR_SCAN3_OUT_DIR" then return LOGDIR end
        return real_getenv(name)
    end
    xpcall(assert(loadfile(SRC)), debug.traceback)
    os.getenv = real_getenv
    local l = read_file(LOGFILE)
    check(l:find("reason=old_key", 1, true) ~= nil, old .. " refused as old_key")
end
os.remove(LOGFILE)
os.remove(LOADER)
for _, d in ipairs({ A_DIR, B_DIR }) do
    os.remove(d .. "/modinfo.json"); os.remove(d .. "/data/sbr/enclave.json")
    os.remove(d .. "/data/sbr"); os.remove(d .. "/data"); os.remove(d)
end
os.remove(TMP)
if failures == 0 then print("ALL PASS"); os.exit(0) else print(failures .. " FAILURE(S)"); os.exit(1) end
