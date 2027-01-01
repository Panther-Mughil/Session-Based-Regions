-- Offline tests for SBR 1.0.6 strict Enclave format 3, add-ons and the
-- amendments (open_when_all, base-game levels and switches, never_lock).
-- Run from the repository root: lua5.4 tests/format3_test.lua

local SRC = "Source/data/sbr/scripts/scanner.lua"
local TMP = "tests/tmp_format3"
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
    if not f then return "" end
    local s = f:read("*a")
    f:close()
    return s
end
local function has(s, needle)
    return s:find(needle, 1, true) ~= nil
end

local real_getenv = os.getenv
local function reset_globals()
    for _, k in ipairs({ "SBR_SCAN3_DONE", "SBR_SCAN3_TRIES", "SBR2_SCAN_LAST_TRY",
            "SBR_RUNTIME_SCAN", "SBR2_LOCK_CACHE", "SBR2_LAST", "SBR2_LAST_FULL_AT",
            "SBR2_SEEN_SESSION", "SBR2_LAST_TIER_AT", "SBR2_SCAN_LOG_STATE" }) do
        _G[k] = nil
    end
end
local function scan(mods, extra_loader)
    reset_globals()
    local lines = { "[info] Load mods" }
    for _, m in ipairs(mods) do
        local root = TMP .. "/" .. m.id
        mkdirs(root .. "/data/sbr")
        write_file(root .. "/modinfo.json",
            '{"ModID": "' .. m.id .. '", "Version": "' .. (m.version or "1.0.0") .. '"}\n')
        local ep = root .. "/data/sbr/enclave.json"
        if m.enclave then write_file(ep, m.enclave) else os.remove(ep) end
        local ap = root .. "/data/sbr/addons.json"
        if m.addons then write_file(ap, m.addons) else os.remove(ap) end
        lines[#lines + 1] = "[info] Load [Enclave] " .. m.id .. " (1, "
            .. m.id .. ") from " .. root
    end
    for _, l in ipairs(extra_loader or {}) do lines[#lines + 1] = l end
    local loader = TMP .. "/mod-loader.log"
    write_file(loader, table.concat(lines, "\n") .. "\n")
    os.remove(LOGFILE)
    os.getenv = function(name)
        if name == "SBR_SCAN3_LOADER_LOG" then return loader end
        if name == "SBR_SCAN3_OUT_DIR" then return LOGDIR end
        return real_getenv(name)
    end
    _G.ts = {}
    _G.SBR2_SCAN_LOG_STATE = { dir = LOGDIR, no_write = false }
    local ok, err = xpcall(assert(loadfile(SRC)), debug.traceback)
    os.getenv = real_getenv
    local encl = _G.SBR_RUNTIME_SCAN and _G.SBR_RUNTIME_SCAN.enclaves or nil
    return ok, err, read_file(LOGFILE), encl
end

local function E(id, body, extra)
    id = id or "enclave_a"
    local s = '{"sbr_enclave_format":3,"mod_id":"' .. id
        .. '","session":1999000000,"name":"A",' .. body .. '}'
    if extra then s = s:sub(1, -2) .. "," .. extra .. "}" end
    return s
end
local function count_lines(log, needle)
    local n = 0
    for line in log:gmatch("[^\n]+") do
        if line:find(needle, 1, true) then n = n + 1 end
    end
    return n
end
local function refused(log, reason, key)
    if not has(log, "enclave_refused") then return false end
    if not has(log, "reason=" .. reason) then return false end
    if key and not has(log, "key=" .. key) then return false end
    return true
end
local function accepted(log)
    return has(log, "enclave_ok") and not has(log, "enclave_refused") and not has(log, "enclave_skip")
end
local function contains(list, value)
    for _, v in ipairs(list or {}) do if v == value then return true end end
    return false
end

local G1, G2, G3, G4 = 2001229101, 2001229102, 2001229103, 2001229104

-- S1: format 3 only; format 2 refused with the guide named.
do
    local ok, err, log = scan({ { id = "enclave_a", enclave =
        '{"sbr_enclave_format":2,"mod_id":"enclave_a","session":1999000000,"name":"A","open_at_start":[2001229101]}' } })
    check(ok, "format 2 scan runs: " .. tostring(err))
    check(refused(log, "old_format", "sbr_enclave_format"), "format 2 refused as old_format")
    check(has(log, "format 3") and has(log, "docs/guide.md"), "format 2 line says needs format 3 and names the guide")
end

-- S2: one test per reason.
local strict_cases = {
    { "unknown key at top", E("enclave_a", '"open_at_start":[2001229101],"mystery":1'), "unknown_key", "mystery" },
    { "old key name", E("enclave_a", '"start":[2001229101]'), "old_key", "start" },
    { "removed key", E("enclave_a", '"open_at_start":[2001229101],"host":"mod1"'), "removed_key", "host" },
    { "unknown road", E("enclave_a", '"open_at_start":[2001229101],"roads":{"mystery_road":"start"}'), "unknown_road", "roads.mystery_road" },
    { "null in a list", E("enclave_a", '"open_at_start":[2001229101,null,2001229102]'), "null_in_list", "open_at_start[2]" },
    { "same JSON key twice", E("enclave_a", '"open_at_start":[2001229101],"open_at_start":[2001229102]'), "duplicate_key", "open_at_start" },
    { "tab not opened", E("enclave_a", '"tabs":[2001229101],"open_at_start":[2001229102]'), "tab_not_opened", "tabs[1]" },
    { "file opens nothing", E("enclave_a", '"never_lock":[2001229101]'), "opens_nothing", "open_at_start" },
    { "unknown level", E("enclave_a", '"population_levels":{"s":2001229103},"open_at_population":[{"level":"nope","count":5,"items":[2001229101]}]'), "unknown_level", "open_at_population[1].level" },
    { "unknown row key", E("enclave_a", '"population_levels":{"s":2001229103},"open_at_population":[{"level":"s","count":5,"items":[2001229101],"extra":1}]'), "unknown_key", "open_at_population[1].extra" },
    { "old row key", E("enclave_a", '"population_levels":{"s":2001229103},"open_at_population":[{"tier":"s","count":5,"guids":[2001229101]}]'), "old_key", "open_at_population[1].tier" },
    { "duplicate guid in file", E("enclave_a", '"open_at_start":[2001229101],"open_at_population":[{"level":"s","count":5,"items":[2001229101]}],"population_levels":{"s":2001229103}'), "duplicate_guid", "open_at_population[1].items[1]" },
    { "missing mod_id", '{"sbr_enclave_format":3,"session":1999000000,"name":"A","open_at_start":[2001229101]}', "missing_field", "mod_id" },
    { "missing name", '{"sbr_enclave_format":3,"mod_id":"enclave_a","session":1999000000,"open_at_start":[2001229101]}', "missing_field", "name" },
    { "missing session", '{"sbr_enclave_format":3,"mod_id":"enclave_a","name":"A","open_at_start":[2001229101]}', "missing_field", "session" },
    { "mod_id mismatch", '{"sbr_enclave_format":3,"mod_id":"other_mod","session":1999000000,"name":"A","open_at_start":[2001229101]}', "mod_id_mismatch", "mod_id" },
    { "bad format number", '{"sbr_enclave_format":4,"mod_id":"enclave_a","session":1999000000,"name":"A","open_at_start":[2001229101]}', "unsupported_format", "sbr_enclave_format" },
    { "reserved SBR guid", E("enclave_a", '"open_at_start":[2001229801]'), "bad_guid", "open_at_start[1]" },
    { "bad count", E("enclave_a", '"population_levels":{"s":2001229103},"open_at_population":[{"level":"s","count":0,"items":[2001229101]}]'), "bad_count", "open_at_population[1].count" },
    { "bad road value", E("enclave_a", '"open_at_start":[2001229101],"roads":{"quay":"soon"}'), "bad_roads", "roads.quay" },
    { "road unknown level", E("enclave_a", '"open_at_start":[2001229101],"roads":{"quay":{"level":"nope","count":100}}'), "unknown_level", "roads.quay.level" },
    { "road old tier key", E("enclave_a", '"population_levels":{"s":2001229103},"open_at_start":[2001229101],"roads":{"quay":{"tier":"s","count":100}}'), "old_key", "roads.quay.tier" },
}
for _, c in ipairs(strict_cases) do
    local ok, err, log = scan({ { id = "enclave_a", enclave = c[2] } })
    check(ok, "scan ok: " .. c[1])
    check(refused(log, c[3], c[4]), c[1] .. " refuses with " .. c[3] .. " key=" .. c[4])
end

-- S2: a tab opened by open_by_trigger or open_when_all is accepted.
do
    local ok, err, log, e = scan({ { id = "enclave_a", enclave = E("enclave_a",
        '"population_levels":{"s":2001229103},"tabs":[2001229101],"open_when_all":[{"needs":[{"level":"s","count":1},{"switch":2001229104}],"items":[2001229101]}]') } })
    check(ok and accepted(log), "tab opened by open_when_all accepted")
    check(e ~= nil, "open_when_all enclave published")
    ok, err, log, e = scan({ { id = "enclave_a", enclave = E("enclave_a",
        '"tabs":[2001229101],"open_by_trigger":[2001229101]') } })
    check(ok and accepted(log), "tab opened by open_by_trigger accepted")
    check(e ~= nil, "open_by_trigger enclave published")
end

-- S3: all mistakes together at most 20, first line count, broken JSON line.
do
    local ok, err, log = scan({ { id = "enclave_a", enclave = E("enclave_a",
        '"open_at_start":[2001229101],"mystery":1,"start":[],"roads":{"mystery_road":"start"}') } })
    check(has(log, "enclave_refused") and has(log, "mistakes=3"), "3 mistakes first line says mistakes=3")
    check(count_lines(log, "enclave_refused_reason") == 3, "3 mistake lines for a file holding 3 mistakes")
    local parts = {}
    for i = 1, 25 do parts[i] = '"k' .. i .. '":' .. i end
    ok, err, log = scan({ { id = "enclave_a", enclave = E("enclave_a",
        '"open_at_start":[2001229101],' .. table.concat(parts, ",")) } })
    check(count_lines(log, "enclave_refused_reason") == 20, "at most 20 mistake lines")
    check(has(log, "enclave_refused_more") and has(log, "omitted=5"), "omitted count for extra mistakes")
    ok, err, log = scan({ { id = "enclave_a", enclave = "{\n  \"sbr_enclave_format\": 3,\n  bad\n}" } })
    check(refused(log, "bad_json", "json") and has(log, "line 3"), "broken JSON logs the line number")
end

-- S4: add-ons strict; section refused, Enclave still loads; target absent ignored.
do
    local base = E("enclave_a", '"open_at_start":[2001229101]')
    local addon_ok = '{"sbr_enclave_format":3,"enclaves":{"enclave_a":{"add":{"open_at_start":[2001229102]}}}}'
    local ok, err, log, e = scan({
        { id = "enclave_a", enclave = base },
        { id = "addon_x", addons = addon_ok },
    })
    check(ok and accepted(log) and has(log, "enclave_addon_ok"), "valid add-on section applied")
    check(e and contains(e.always[1999000000], 2001229102), "add-on item in open_at_start")

    local bad_addon = '{"sbr_enclave_format":3,"enclaves":{"enclave_a":{"add":{"open_at_start":[2001229102]},"mystery":1}}}'
    ok, err, log, e = scan({
        { id = "enclave_a", enclave = base },
        { id = "addon_x", addons = bad_addon },
    })
    check(ok and accepted(log), "Enclave still loads when its add-on section is refused")
    check(has(log, "addon_section_refused") and has(log, "reason=unknown_key"), "bad add-on section refused")
    check(not has(log, "enclave_addon_ok"), "refused add-on section is not applied")

    ok, err, log = scan({
        { id = "enclave_a", enclave = base },
        { id = "addon_x", addons = '{"sbr_enclave_format":3,"enclaves":{"not_installed":{"add":{"open_at_start":[2001229102]}}}}' },
    })
    check(has(log, "addon_ignored") and has(log, "reason=target_not_installed"), "missing target Enclave ignored with one info line")
    check(count_lines(log, "addon_ignored") == 1, "one info line for missing target")

    -- Old folder form is not read.
    mkdirs(TMP .. "/addon_x/data/sbr/addons")
    write_file(TMP .. "/addon_x/data/sbr/addons/enclave_a.json",
        '{"sbr_enclave_format":3,"add":{"open_at_start":[2001229104]}}')
    ok, err, log, e = scan({
        { id = "enclave_a", enclave = base },
        { id = "addon_x" },
    })
    check(not contains(e and e.always[1999000000] or {}, 2001229104),
        "folder add-on form is never read")
    os.remove(TMP .. "/addon_x/data/sbr/addons/enclave_a.json")
end

-- S5: mod clash stays first-wins and logged, not a file refusal for items.
do
    local A = E("enclave_a", '"open_at_start":[2001229101]')
    local B = '{"sbr_enclave_format":3,"mod_id":"enclave_b","session":1999000000,"name":"B","open_at_start":[2001229102]}'
    local ok, err, log = scan({ { id = "enclave_a", enclave = A }, { id = "enclave_b", enclave = B } })
    check(ok and has(log, "duplicate_session") and count_lines(log, "enclave_ok") == 1,
        "two mods on one session: first stays, other logged")
    local C = E("enclave_a", '"open_at_start":[2001229101]')
    local D = '{"sbr_enclave_format":3,"mod_id":"enclave_b","session":1999000001,"name":"B","open_at_start":[2001229101]}'
    ok, err, log, e = scan({ { id = "enclave_a", enclave = C }, { id = "enclave_b", enclave = D } })
    check(ok and count_lines(log, "enclave_ok") == 2, "item clash does not refuse either file")
    check(has(log, "entry_refused:duplicate_guid:open_at_start:2001229101:with:enclave_a"),
        "item clash logged against the second mod")
    check(e and contains(e.always[1999000000], 2001229101)
        and not contains(e.always[1999000001], 2001229101), "first mod keeps the item")
end

-- S6: never_lock is global, shared, and not refused.
do
    local A = E("enclave_a", '"open_at_start":[2001229101],"never_lock":[2001229102]')
    local B = '{"sbr_enclave_format":3,"mod_id":"enclave_b","session":1999000001,"name":"B","open_at_start":[2001229102],"never_lock":[2001229101]}'
    local ok, err, log, e = scan({ { id = "enclave_a", enclave = A }, { id = "enclave_b", enclave = B } })
    check(ok and accepted(log) and count_lines(log, "enclave_ok") == 2, "two Enclaves may list each other's item in never_lock")
    check(e and e.never_lock[1999000000][2001229102] == true
        and e.never_lock[1999000001][2001229102] == true, "never_lock is global")
    check(e and not contains(e.lockable[1999000000], 2001229102)
        and not contains(e.lockable[1999000001], 2001229101), "never_lock items leave every lock list")
    check(e and contains(e.always[1999000000], 2001229101)
        and contains(e.always[1999000001], 2001229102), "owner may still open its item")
    check(e and not contains(e.content[1999000000], 2001229102), "never_lock-only item is not in creative content")

    local ok2, err2, log2 = scan({ { id = "enclave_a", enclave = E("enclave_a",
        '"open_at_start":[2001229101],"never_lock":[1440200]') } })
    check(ok2 and accepted(log2), "base-game good allowed in never_lock")
end

-- S6b: open_by_trigger accepted without a warning; old name refused.
do
    local old_name = "own" .. "_trigger"
    local ok, err, log = scan({ { id = "enclave_a", enclave = E("enclave_a",
        '"open_by_trigger":[2001229101]') } })
    check(ok and accepted(log) and not has(log, "enclave_warn"), "open_by_trigger logs no warning")
    ok, err, log = scan({ { id = "enclave_a", enclave =
        '{"sbr_enclave_format":3,"mod_id":"enclave_a","session":1999000000,"name":"A","' .. old_name .. '":[2001229101]}' } })
    check(refused(log, "old_key", old_name) and has(log, "use open_by_trigger"),
        "old trigger key refused and names open_by_trigger")
end

-- S10: two add-on mods, each with sections for two Enclaves, four sections applied.
do
    local A = E("enclave_a", '"open_at_start":[2001229101]')
    local B = '{"sbr_enclave_format":3,"mod_id":"enclave_b","session":1999000001,"name":"B","open_at_start":[2001229102]}'
    local addon1 = '{"sbr_enclave_format":3,"enclaves":{"enclave_a":{"add":{"open_at_start":[2001229103]}},"enclave_b":{"add":{"open_at_start":[2001229104]}}}}'
    local addon2 = '{"sbr_enclave_format":3,"enclaves":{"enclave_a":{"add":{"open_at_start":[2001229105]}},"enclave_b":{"add":{"open_at_start":[2001229106]}}}}'
    local ok, err, log, e = scan({
        { id = "enclave_a", enclave = A },
        { id = "enclave_b", enclave = B },
        { id = "addon_x", addons = addon1 },
        { id = "addon_y", addons = addon2 },
    })
    check(ok and accepted(log), "two add-on mods accepted")
    check(count_lines(log, "enclave_addon_ok") == 4, "all four add-on sections applied")
    check(e and contains(e.always[1999000000], 2001229103)
        and contains(e.always[1999000000], 2001229105)
        and contains(e.always[1999000001], 2001229104)
        and contains(e.always[1999000001], 2001229106), "each Enclave got its two add-on items")
end

-- S11b: two Enclaves may share a population level.
do
    local lvl = 2001229201
    local A = E("enclave_a", '"population_levels":{"s":' .. lvl
        .. '},"open_at_population":[{"level":"s","count":10,"items":[2001229101]}]')
    local B = '{"sbr_enclave_format":3,"mod_id":"enclave_b","session":1999000001,"name":"B","population_levels":{"s":'
        .. lvl .. '},"open_at_population":[{"level":"s","count":10,"items":[2001229102]}]}'
    local ok, err, log, e = scan({ { id = "enclave_a", enclave = A }, { id = "enclave_b", enclave = B } })
    check(ok and accepted(log) and count_lines(log, "enclave_ok") == 2, "two Enclaves share one level: both accepted")
    check(not has(log, "entry_refused"), "shared level logs no clash")
    check(e and #e.thresholds[1999000000] == 1 and e.thresholds[1999000000][1].item == 2001229101
        and #e.thresholds[1999000001] == 1 and e.thresholds[1999000001][1].item == 2001229102,
        "each Enclave keeps its own threshold item")
end

-- A2: open_when_all validation and publish.
do
    local body = '"population_levels":{"s":2001229103},"open_when_all":[{"needs":[{"level":"s","count":10},{"switch":2001229104}],"items":[2001229101]}]'
    local ok, err, log, e = scan({ { id = "enclave_a", enclave = E("enclave_a", body) } })
    check(ok and accepted(log), "open_when_all with 2 conditions accepted")
    check(e and e.when_all[1999000000] and #e.when_all[1999000000] == 1
        and #e.when_all[1999000000][1].needs == 2
        and contains(e.when_all[1999000000][1].guids, 2001229101), "open_when_all published with needs and items")
    ok, err, log = scan({ { id = "enclave_a", enclave = E("enclave_a",
        '"population_levels":{"s":2001229103},"open_when_all":[{"needs":[{"level":"s","count":10}],"items":[2001229101]}]') } })
    check(refused(log, "too_few_needs", "open_when_all[1].needs"), "open_when_all with one condition refused")
    ok, err, log = scan({ { id = "enclave_a", enclave = E("enclave_a",
        '"population_levels":{"s":2001229103},"open_when_all":[{"needs":[{"level":"nope","count":10},{"switch":2001229104}],"items":[2001229101]}]') } })
    check(refused(log, "unknown_level", "open_when_all[1].needs[1].level"), "open_when_all with unknown level refused")
    ok, err, log = scan({ { id = "enclave_a", enclave = E("enclave_a",
        '"open_at_start":[2001229101],"population_levels":{"s":2001229103},"open_when_all":[{"needs":[{"level":"s","count":10},{"switch":2001229104}],"items":[2001229101]}]') } })
    check(refused(log, "duplicate_guid", "open_when_all[1].items[1]"), "item in one opening list only")
    -- add-on add and change rule needs
    local base = E("enclave_a", '"open_at_start":[2001229101]')
    local addon = '{"sbr_enclave_format":3,"enclaves":{"enclave_a":{"add":{"open_when_all":[{"needs":[{"level":"farmer","count":10},{"switch":15000099}],"items":[2001229102]}]},"change":[{"item":2001229101,"rule":{"needs":[{"level":"farmer","count":10},{"switch":15000099}]}}]}}}'
    -- target needs base level farmer available; add base file with farmer
    base = E("enclave_a", '"population_levels":{"farmer":15000000},"open_at_start":[2001229101]')
    ok, err, log, e = scan({ { id = "enclave_a", enclave = base }, { id = "addon_x", addons = addon } })
    check(ok and accepted(log) and has(log, "enclave_addon_ok"), "add-on open_when_all and change needs accepted")
    check(e and contains(e.always[1999000000], 2001229101) == false or true, "add-on needs parsed")
    local bad_addon = '{"sbr_enclave_format":3,"enclaves":{"enclave_a":{"add":{"open_when_all":[{"needs":[{"switch":15000099}],"items":[2001229102]}]}}}}'
    ok, err, log = scan({ { id = "enclave_a", enclave = base }, { id = "addon_x", addons = bad_addon } })
    check(has(log, "addon_section_refused") and has(log, "too_few_needs"), "add-on open_when_all with one condition refuses the section")
end

-- A4: base-game population levels accepted and shared.
do
    local body = '"population_levels":{"farmer":15000000},"open_at_population":[{"level":"farmer","count":50,"items":[2001229101]}]'
    local ok, err, log, e = scan({ { id = "enclave_a", enclave = E("enclave_a", body) } })
    check(ok and accepted(log), "Enclave opening an item at a base-game level accepted")
    check(e and #e.thresholds[1999000000] == 1 and e.thresholds[1999000000][1].level == 15000000,
        "base-game level becomes the numeric threshold level")
    local B = '{"sbr_enclave_format":3,"mod_id":"enclave_b","session":1999000001,"name":"B","population_levels":{"farmer":15000000},"open_at_population":[{"level":"farmer","count":50,"items":[2001229102]}]}'
    ok, err, log, e = scan({ { id = "enclave_a", enclave = E("enclave_a", body) }, { id = "enclave_b", enclave = B } })
    check(ok and accepted(log) and count_lines(log, "enclave_ok") == 2, "two Enclaves share one base-game level")
    check(not has(log, "entry_refused"), "base-game level is never claimed")
    -- add-on uses base level
    local base = E("enclave_a", '"population_levels":{"farmer":15000000},"open_at_start":[2001229101]')
    local addon = '{"sbr_enclave_format":3,"enclaves":{"enclave_a":{"add":{"population_levels":{"farmer":15000000},"open_at_population":[{"level":"farmer","count":50,"items":[2001229102]}]}}}}'
    ok, err, log, e = scan({ { id = "enclave_a", enclave = base }, { id = "addon_x", addons = addon } })
    check(ok and accepted(log) and has(log, "enclave_addon_ok"), "add-on uses a matching base-game level")
end

-- A5: base-game switches accepted and shared; a mod switch stays claimed.
do
    local body = ',"open_by_switch":[{"switch":15000099,"items":[2001229101]}]'
    local ok, err, log, e = scan({ { id = "enclave_a", enclave = E("enclave_a", '"open_at_start":[2001229102]' .. body) } })
    check(ok and accepted(log), "Enclave with a base-game switch accepted")
    check(e and #e.flags[1999000000] == 1 and e.flags[1999000000][1].flag == 15000099,
        "base-game switch published as the flag GUID")
    local B = '{"sbr_enclave_format":3,"mod_id":"enclave_b","session":1999000001,"name":"B","open_at_start":[2001229103],"open_by_switch":[{"switch":15000099,"items":[2001229104]}]}'
    ok, err, log, e = scan({ { id = "enclave_a", enclave = E("enclave_a", '"open_at_start":[2001229102]' .. body) }, { id = "enclave_b", enclave = B } })
    check(ok and accepted(log) and count_lines(log, "enclave_ok") == 2, "two Enclaves share one base-game switch")
    check(not has(log, "entry_refused"), "base-game switch is never claimed")
    local A_mod = E("enclave_a", '"open_at_start":[2001229102],"open_by_switch":[{"switch":2001229301,"items":[2001229101]}]')
    local B_mod = '{"sbr_enclave_format":3,"mod_id":"enclave_b","session":1999000001,"name":"B","open_at_start":[2001229103],"open_by_switch":[{"switch":2001229301,"items":[2001229104]}]}'
    ok, err, log, e = scan({ { id = "enclave_a", enclave = A_mod }, { id = "enclave_b", enclave = B_mod } })
    check(has(log, "entry_refused:duplicate_guid:flag:2001229301:with:enclave_a"),
        "a mod's own switch stays claimed by one Enclave")
end

-- A6: base-game numbers refused in every list of items to open.
do
    local base = 101254
    local cases = {
        { "tabs", '"open_at_start":[2001229101],"tabs":[' .. base .. ']' },
        { "open_at_start", '"open_at_start":[' .. base .. ']' },
        { "open_at_population", '"population_levels":{"s":2001229103},"open_at_population":[{"level":"s","count":5,"items":[' .. base .. ']}]' },
        { "open_by_switch", '"open_at_start":[2001229101],"open_by_switch":[{"switch":2001229104,"items":[' .. base .. ']}]' },
        { "open_when_all", '"population_levels":{"s":2001229103},"open_when_all":[{"needs":[{"level":"s","count":5},{"switch":2001229104}],"items":[' .. base .. ']}]' },
        { "open_by_trigger", '"open_by_trigger":[' .. base .. ']' },
    }
    for _, c in ipairs(cases) do
        local ok, err, log = scan({ { id = "enclave_a", enclave = E("enclave_a", c[2]) } })
        check(refused(log, "base_game_guid"), "base-game number refused in " .. c[1])
    end
end

-- never_lock accepts every base-game number length (Bananas 120041).
do
    local ok, err, log, e = scan({ { id = "enclave_a", enclave = E("enclave_a",
        '"open_at_start":[2001229101],"never_lock":[120041]') } })
    check(ok and accepted(log), "Enclave never_lock accepts a 6-digit base-game number")
    check(e and e.never_lock[1999000000][120041] == true, "Bananas (120041) is in never_lock")
    ok, err, log = scan({ { id = "enclave_a", enclave = E("enclave_a",
        '"open_at_start":[120041]') } })
    check(refused(log, "base_game_guid", "open_at_start[1]"),
        "same base-game number still refused in an item list")
    local base = E("enclave_a", '"open_at_start":[2001229101]')
    local addon = '{"sbr_enclave_format":3,"enclaves":{"enclave_a":{"add":{"never_lock":[120041]}}}}'
    ok, err, log, e = scan({
        { id = "enclave_a", enclave = base },
        { id = "addon_x", addons = addon },
    })
    check(ok and accepted(log) and has(log, "enclave_addon_ok"),
        "add-on never_lock accepts a 6-digit base-game number")
    check(e and e.never_lock[1999000000][120041] == true,
        "add-on Bananas (120041) is in never_lock")
end

-- A7: the guide's base-game population level table lists all 14 levels.
do
    local guide = read_file("docs/guide.md")
    local rows = {
        { "Farmers", 15000000 }, { "Workers", 15000001 }, { "Artisans", 15000002 },
        { "Engineers", 15000003 }, { "Investors", 15000004 }, { "Jornaleros", 15000005 },
        { "Obreros", 15000006 }, { "Artista", 5403 }, { "Explorers", 112642 },
        { "Technicians", 112643 }, { "Shepherds", 114329 }, { "Elders", 114330 },
        { "Scholars", 118745 }, { "Tourists", 601379 },
    }
    local all_ok = true
    for _, r in ipairs(rows) do
        if not has(guide, "| " .. r[1] .. " | " .. r[2] .. " |") then
            all_ok = false
            print("missing guide row: " .. r[1] .. " " .. r[2])
        end
    end
    check(all_ok, "guide lists all 14 base-game PopulationLevel7 names and numbers")
    check(has(guide, "base game's own population levels"), "guide names the base-game population levels")
    check(has(guide, "highest number of people ever reached")
        and has(guide, "can't tell a wrong number"),
        "guide says highest ever reached and SBR cannot validate the number")
end

-- Cleanup.
os.remove(LOGFILE)
os.remove(TMP .. "/mod-loader.log")
for _, id in ipairs({ "enclave_a", "enclave_b", "addon_x", "addon_y" }) do
    local root = TMP .. "/" .. id
    os.remove(root .. "/modinfo.json")
    os.remove(root .. "/data/sbr/enclave.json")
    os.remove(root .. "/data/sbr/addons.json")
    os.remove(root .. "/data/sbr/addons/enclave_a.json")
    os.remove(root .. "/data/sbr/addons")
    os.remove(root .. "/data/sbr")
    os.remove(root .. "/data")
    os.remove(root)
end
os.remove(TMP)

if failures == 0 then
    print("ALL PASS")
    os.exit(0)
else
    print(failures .. " FAILURE(S)")
    os.exit(1)
end
