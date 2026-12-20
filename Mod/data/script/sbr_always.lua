-- Keep the always-unlocked set unlocked (vanilla roads plus Streets Unified
-- data only: 101308, 101309, 112113, 114523, 119029, 1000178, 1010035,
-- 1500005200). Trigger 2001229993 runs this every second in every session, so
-- a third-party SessionEnter lock (AncientShores' Session Lock Controller
-- (Old World) 2001200902 locks Paved Street 1010035 when entering the Old
-- World 180023) is undone at once instead of waiting for the main sbr.lua
-- pass. Lock state stays in Lua (AGENTS.md ruling 3).
local ALWAYS_UNLOCKED = {
    101308, 101309, 112113, 114523, 119029, 1000178, 1010035, 1500005200
}
if ts and ts.Unlock and ts.Unlock.GetIsUnlocked and ts.Unlock.SetUnlockNet then
    for i = 1, #ALWAYS_UNLOCKED do
        local g = ALWAYS_UNLOCKED[i]
        local ok, v = pcall(function() return ts.Unlock.GetIsUnlocked(g) end)
        if ok and not (v == true or v == 1) then
            pcall(ts.Unlock.SetUnlockNet, g)
        end
    end
end
