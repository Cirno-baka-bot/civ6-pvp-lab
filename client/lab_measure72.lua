    local c=before.target.city
    if c:GetOwner()~=trial.seat then return finish("refuse|measure_owner") end
    local q=c:GetBuildQueue()
    local added={}
    for _,u in p:GetUnits():Members() do
        if u:GetOwner()~=trial.seat then return finish("refuse|measure_unit") end
        if not u:IsDelayedDeath() and not before.units[u:GetID()] then
            added[#added+1]=table.concat({u:GetID(),GameInfo.Units[u:GetUnitType()].UnitType,
                u:GetX(),u:GetY(),u:GetMovesRemaining(),u:GetMilitaryFormation()},",")
        end
    end
    before.time=before.time or elapsed
    local sample=math.floor(elapsed-before.time)
    if sample==before.last then return end
    before.last=sample
    print(table.concat({"Measure72",sample,p:GetTreasury():GetGoldBalance(),
        p:GetResources():GetResourceAmount(GameInfo.Resources.RESOURCE_NITER.Index),q:GetSize(),
        q:GetCurrentProductionTypeHash(),q:GetUnitProgress(before.target.row.Index),
        #added,table.concat(added,";")},"|"))
    if sample>=2 then return finish("refuse|measured") end
