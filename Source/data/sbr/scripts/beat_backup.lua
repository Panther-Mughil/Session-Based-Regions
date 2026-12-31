-- SBR beat marker for Run Enclaves Backup (2001229998), the 7000 ms timer.
-- Only notes that this trigger fired in _G.SBR2_BEATS; watch.lua reads it.
local beats = _G.SBR2_BEATS
if type(beats) ~= "table" then
    beats = {}
    _G.SBR2_BEATS = beats
end
beats.backup = (tonumber(beats.backup) or 0) + 1
