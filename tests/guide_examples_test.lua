-- Runs every ```json example in README.md and docs/*.md through the real
-- scanner.lua and fails on any enclave_skip or enclave_warn line.
-- A block that starts with "{" is a whole file (with "enclaves" it is an
-- add-on file). Any other block is a single field; it is put into a small
-- base Enclave file.
-- Run from the repository root: lua5.4 tests/guide_examples_test.lua

local SRC = "Source/data/sbr/scripts/scanner.lua"
local TMP = "tests/tmp_guide_examples"
local LOGFILE = "tests/SBR2_log.txt"
local DOCS = { "README.md", "docs/guide.md", "docs/settings.md", "docs/extras.md", "docs/guids.md" }

local failures = 0
local function check(cond, msg)
    if cond then
        print("ok   " .. msg)
    else
        failures = failures + 1
        print("FAIL " .. msg)
    end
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

local function examples()
    local out = {}
    for _, doc in ipairs(DOCS) do
        local block, start, n = nil, 0, 0
        for line in (read_file(doc) .. "\n"):gmatch("([^\n]*)\n") do
            n = n + 1
            if block then
                if line:match("^```%s*$") then
                    out[#out + 1] = { doc = doc, line = start, text = table.concat(block, "\n") }
                    block = nil
                else
                    block[#block + 1] = line
                end
            elseif line:match("^```json%s*$") then
                block, start = {}, n
            end
        end
    end
    return out
end

local function wrap(fragment)
    local key = fragment:match('^%s*"([%w_]+)"')
    local parts = {}
    local function base(name, line)
        if key ~= name then parts[#parts + 1] = line end
    end
    base("sbr_enclave_format", '"sbr_enclave_format": 3')
    base("mod_id", '"mod_id": "your_mod_id"')
    base("session", '"session": 1999000000')
    base("name", '"name": "Example Isle"')
    base("population_levels", '"population_levels": { "settler": 1999000001, "trader": 1999000002 }')
    base("open_at_start", '"open_at_start": [1999000010, 1999000020]')
    parts[#parts + 1] = fragment
    return "{" .. table.concat(parts, ",\n") .. "}"
end

local all = examples()

-- The add-on example changes items of the guide's normal Enclave file.
local normal = nil
for _, ex in ipairs(all) do
    if ex.doc == "docs/guide.md" and ex.text:find('"open_at_population"', 1, true) then
        normal = ex.text
    end
end
check(normal ~= nil, "found the guide's normal Enclave file")

local MOD = TMP .. "/your_mod"
local ADDON = TMP .. "/your_addon"
os.execute('mkdir -p "' .. MOD .. '/data/sbr" "' .. ADDON .. '/data/sbr"')
write_file(MOD .. "/modinfo.json", '{"ModID": "your_mod_id", "Version": "1.0.0"}\n')
write_file(ADDON .. "/modinfo.json", '{"ModID": "your_addon_id", "Version": "1.0.0"}\n')
local LOADER = TMP .. "/mod-loader.log"
write_file(LOADER, table.concat({
    "[info] Load mods",
    "[info] Load [Enclave] Example (x) (1.0, your_mod_id) from " .. MOD,
    "[info] Load [Addon] Addon (x) (1.0, your_addon_id) from " .. ADDON,
}, "\n") .. "\n")

local real_getenv = os.getenv
local function scan()
    os.remove(LOGFILE)
    os.getenv = function(name)
        if name == "SBR_SCAN3_LOADER_LOG" then return LOADER end
        if name == "SBR_SCAN3_OUT_DIR" then return "tests" end
        return real_getenv(name)
    end
    _G.ts = {}
    _G.SBR2_SCAN_LOG_STATE = { dir = "tests", alt = nil, no_write = false }
    _G.SBR_RUNTIME_SCAN = nil
    _G.SBR_SCAN3_DONE = nil
    _G.SBR_SCAN3_TRIES = nil
    _G.SBR2_SCAN_LAST_TRY = nil
    local ok, err = xpcall(assert(loadfile(SRC)), debug.traceback)
    os.getenv = real_getenv
    return ok, err, read_file(LOGFILE)
end

check(#all > 0, "found " .. #all .. " json examples")
for _, ex in ipairs(all) do
    local where = ex.doc .. ":" .. ex.line
    local text = ex.text:match("^%s*{") and ex.text or wrap(ex.text)
    local addon = text:find('"enclaves"', 1, true) ~= nil
    os.remove(ADDON .. "/data/sbr/addons.json")
    if addon then
        write_file(MOD .. "/data/sbr/enclave.json", normal or "")
        write_file(ADDON .. "/data/sbr/addons.json", text)
    else
        write_file(MOD .. "/data/sbr/enclave.json", text)
    end
    local ok, err, log = scan()
    local good = ok and log:find("enclave_ok", 1, true) ~= nil
        and not log:find("enclave_refused", 1, true)
        and not log:find("enclave_skip", 1, true)
        and not log:find("enclave_warn", 1, true)
        and not log:find("addon_file_refused", 1, true)
        and not log:find("addon_section_refused", 1, true)
        and (not addon or log:find("enclave_addon_ok", 1, true) ~= nil)
    check(good, where .. " accepted without a warning")
    if not good then print(tostring(err) .. "\n" .. log) end
end

os.remove(LOGFILE)
os.remove(LOADER)
for _, d in ipairs({ MOD, ADDON }) do
    os.remove(d .. "/modinfo.json")
    os.remove(d .. "/data/sbr/enclave.json")
    os.remove(d .. "/data/sbr/addons.json")
    os.remove(d .. "/data/sbr")
    os.remove(d .. "/data")
    os.remove(d)
end
os.remove(TMP)

if failures == 0 then
    print("ALL PASS")
    os.exit(0)
else
    print(failures .. " FAILURE(S)")
    os.exit(1)
end
