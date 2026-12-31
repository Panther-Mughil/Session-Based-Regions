-- SBR beat marker for Run Enclave Scanner (2001229998), the 7000 ms timer.
-- Only notes that this trigger fired in _G.SBR2_BEATS; watch.lua reads it.
local beats = _G.SBR2_BEATS
if type(beats) ~= "table" then
    beats = {}
    _G.SBR2_BEATS = beats
end
beats.scan = (tonumber(beats.scan) or 0) + 1
