-- SBR beat marker for Run Enclave Quick Menus (2001229999), the 5000 ms timer.
-- Only notes that this trigger fired in _G.SBR2_BEATS; watch.lua reads it.
local beats = _G.SBR2_BEATS
if type(beats) ~= "table" then
    beats = {}
    _G.SBR2_BEATS = beats
end
beats.quick = (tonumber(beats.quick) or 0) + 1
