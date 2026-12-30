-- One checkpoint treatment. Policy legality and submission stay in duo_cards.
local function sample(p,stage)
    if not gate() or p~=Players[trial.seat] then error("wrong treasury seat") end
    local money=p:GetTreasury()
    local gold,income,cost=money:GetGoldBalance(),money:GetGoldYield(),money:GetTotalMaintenance()
    assert(type(gold)=="number" and type(income)=="number" and type(cost)=="number","treasury data")
    print(table.concat({"Finance80",trial.turn,trial.seat,stage,gold,income,cost},"|"))
    return gold,income-cost
end

local function choose(p,before,menu)
    if trial.turn~=130 or trial.seat~=1 then return end
    local target=menu.POLICY_CONSCRIPTION
    if not target or target.GovernmentSlotType~="SLOT_MILITARY" or before.used.POLICY_CONSCRIPTION
       or before.open~=0 then return end
    for i,slot in ipairs(before.slots) do
        if slot.key=="POLICY_BASTIONS" and (slot.tag=="SLOT_WILDCARD" or slot.tag=="SLOT_MILITARY") then
            local balance,net=sample(p,"quote")
            if balance+10*net<0 then return i,"POLICY_CONSCRIPTION","reserve80" end
            return
        end
    end
end
return {sample=sample,choose=choose}
