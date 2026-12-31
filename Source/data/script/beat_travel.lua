-- SBR beat marker for Run Enclaves On Travel (2001229996), the SessionEnter
-- starter. Only notes that this trigger fired in _G.SBR2_BEATS; watch.lua
-- reads it. Travel is not one of SBR's timers and is never treated as frozen.
local beats = _G.SBR2_BEATS
if type(beats) ~= "table" then
    beats = {}
    _G.SBR2_BEATS = beats
end
beats.travel = (tonumber(beats.travel) or 0) + 1
