-- Same standard-formation queries as ComposeUnitForPurchase. No order here.
local cmd=CityCommandTypes
local formation=MilitaryFormationTypes.STANDARD_MILITARY_FORMATION
local function flag(v)
    assert(type(v)=="boolean","missing purchase flag")
    return v and 1 or 0
end
return function(p,seat)
    assert(gate() and Game.GetLocalPlayer()==seat and p==Players[seat],"purchase seat")
    local gold=GameInfo.Yields.YIELD_GOLD.Index
    local treasury=p:GetTreasury()
    local balance=math.floor(treasury:GetGoldBalance())
    local units,sites,rows,choices={},{},{},{}
    for _,u in p:GetUnits():Members() do
        assert(u:GetOwner()==seat,"unit owner")
        if not u:IsDelayedDeath() then
            units[u:GetID()]=true
            local key=u:GetX()..","..u:GetY()
            sites[key]=(sites[key] or 0)+1
        end
    end
    for _,c in p:GetCities():Members() do
        assert(c:GetOwner()==seat,"city owner")
        local x,y,id=c:GetX(),c:GetY(),c:GetID()
        local q=c:GetBuildQueue()
        rows[#rows+1]=table.concat({"city",id,x,y,sites[x..","..y] or 0,q:GetCurrentProductionTypeHash()},"|")
        for r in GameInfo.Units() do
            if r.PurchaseYield=="YIELD_GOLD" then
                local args={[cmd.PARAM_UNIT_TYPE]=r.Hash,[cmd.PARAM_YIELD_TYPE]=gold}
                local shown=CityManager.CanStartCommand(c,cmd.PURCHASE,true,args,false)
                if flag(shown)==1 then
                    local legal=CityManager.CanStartCommand(c,cmd.PURCHASE,false,args,true)
                    local afford=treasury:CanAfford(id,r.Hash)
                    local price=c:GetGold():GetPurchaseCost(gold,r.Hash,formation)
                    assert(type(price)=="number" and price>=0 and price%1==0,"purchase price")
                    local resource,stock,cost=r.StrategicResource,0,0
                    if resource then
                        stock=p:GetResources():GetResourceAmount(GameInfo.Resources[resource].Index)
                        cost=q:GetUnitResourceCost(r.Index,formation)
                    end
                    rows[#rows+1]=table.concat({"unit",id,r.UnitType,price,flag(legal),flag(afford),
                        resource or "-",stock,cost},"|")
                    if legal and afford then
                        choices[#choices+1]={city=c,row=r,price=price,resource=resource,stock=stock,cost=cost}
                    end
                end
            end
        end
    end
    table.sort(rows)
    return {rows=rows,choices=choices,balance=balance,units=units}
end
