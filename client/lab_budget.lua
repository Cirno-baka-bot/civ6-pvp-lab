-- Freeze the allowance at hand entry. Receipts, stall and session timeouts still apply.
local function handLimit(p,seat)
    local allowance,count=32,0
    for _,u in p:GetUnits():Members() do
        if u:GetOwner()~=seat then return end
        if not u:IsDelayedDeath() then
            local moves=u:GetMovesRemaining()
            if type(moves)~="number" or not (moves>=0 and moves<math.huge) then return end
            allowance=allowance+1+math.ceil(moves)
            count=count+1
        end
    end
    return math.min(256,math.max(64,allowance)),count
end
local commandLimit
