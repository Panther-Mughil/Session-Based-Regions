-- SBR beat marker for Run Enclaves (2001229997), the 2000 ms main timer.
-- Only notes that this trigger fired in _G.SBR2_BEATS; watch.lua reads it.
local beats = _G.SBR2_BEATS
if type(beats) ~= "table" then
    beats = {}
    _G.SBR2_BEATS = beats
end
beats.main = (tonumber(beats.main) or 0) + 1
