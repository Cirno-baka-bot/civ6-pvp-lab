-- One intervention on the active seat's first hand. Keep it separate from ordinary orders.
local before,complete
local formation=MilitaryFormationTypes.STANDARD_MILITARY_FORMATION
local function send(p)
    local menu=menu72(p,trial.seat)
    local target
    for _,v in ipairs(menu.choices) do
        if v.city:IsCapital() and v.row.UnitType=="UNIT_INFANTRY" then
            assert(not target,"duplicate infantry")
            target=v
        end
    end
    if not target or target.resource~="RESOURCE_NITER" or target.cost~=10 or target.stock~=50
        or target.price~=800 or menu.balance~=4121 or target.city:GetID()~=65536 then
        return finish("refuse|buy_quote")
    end
    local c=target.city
    local all={}
    for _,city in p:GetCities():Members() do all[#all+1]=city end
    local reserved,_,tail=empire.budget(p,{all=all})
    local locked=reserved[target.resource] or 0
    if tail or locked+target.cost>target.stock then return finish("refuse|buy_stock") end
    local cmd=CityCommandTypes
    local args={[cmd.PARAM_UNIT_TYPE]=target.row.Hash,[cmd.PARAM_YIELD_TYPE]=GameInfo.Yields.YIELD_GOLD.Index,
        [cmd.PARAM_MILITARY_FORMATION_TYPE]=formation}
    if CityManager.CanStartCommand(c,cmd.PURCHASE,false,args,true)~=true
        or not gate() or c:GetOwner()~=trial.seat then return finish("refuse|buy_changed") end
    before={target=target,units=menu.units,balance=menu.balance,head=c:GetBuildQueue():GetCurrentProductionTypeHash()}
    print(table.concat({"Buy72","sent",trial.turn,trial.seat,c:GetID(),target.row.UnitType,menu.balance,
        target.price,target.resource,target.stock,target.cost,locked,before.head},"|"))
    CityManager.RequestCommand(c,cmd.PURCHASE,args)
end

local function observe(p)
    local target=before.target
    local gold=math.floor(p:GetTreasury():GetGoldBalance())
    local stock=p:GetResources():GetResourceAmount(GameInfo.Resources[target.resource].Index)
    local c=target.city
    -- Same capital, save and order only. The queue tooltip says 10, but 72d measured 45 left.
    local expectedStock=45
    if (gold~=before.balance and gold~=before.balance-target.price)
        or (stock~=target.stock and stock~=expectedStock)
        or c:GetOwner()~=trial.seat or c:GetBuildQueue():GetCurrentProductionTypeHash()~=before.head then
        return finish("refuse|buy_balance")
    end
    local added
    local seen={}
    for _,u in p:GetUnits():Members() do
        if u:GetOwner()~=trial.seat then return finish("refuse|buy_owner") end
        if not u:IsDelayedDeath() then
            local id=u:GetID()
            seen[id]=true
            if not before.units[id] then
                if added or u:GetUnitType()~=target.row.Index or u:GetMilitaryFormation()~=formation then
                    return finish("refuse|buy_spawn")
                end
                added=u
            end
        end
    end
    for id in pairs(before.units) do if not seen[id] then return finish("refuse|buy_lost") end end
    if not added or gold~=before.balance-target.price or stock~=expectedStock then return end
    if not gate() then return finish("refuse|buy_seat") end
    print(table.concat({"Buy72","observed",trial.turn,trial.seat,c:GetID(),target.row.UnitType,
        gold,stock,added:GetID(),added:GetX(),added:GetY(),added:GetMovesRemaining(),before.head},"|"))
    complete=true
    before=nil
end

return function(p)
    if complete then return false end
    if trial.turn~=201 or trial.seat~=0 or p~=Players[0] or pending or commandCount~=0 or not gate() then
        finish("refuse|buy_scope")
    elseif before then observe(p)
    else send(p) end
    return true
end
