-- Read the local player's production alert and city building panels, without opening either.
return function(p,sample)
    local seat=trial.seat
    if not gate() or Game.GetLocalPlayer()~=seat or p~=Players[seat] then return false end
    local key=EndTurnBlockingTypes.ENDTURN_BLOCKING_PRODUCTION
    local note=NotificationManager.FindEndTurnBlocking(key,seat)
    local x,y,owner,id,kind
    if note then
        if note:GetPlayerID()~=seat then return false end
        if note:IsLocationValid() then x,y=note:GetLocation() end
        if note:IsTargetValid() then owner,id,kind=note:GetTarget() end
    end
    print(table.concat({"Notice68",sample,tostring(key),tostring(NotificationManager.GetFirstEndTurnBlocking(seat)),
        note and note:GetTypeName() or "-",tostring(x),tostring(y),tostring(owner),tostring(id),tostring(kind)},"|"))
    for _,c in p:GetCities():Members() do
        if c:GetOwner()~=seat then return false end
        local q=c:GetBuildQueue()
        local entry=q:GetAt(0)
        local h=q:GetCurrentProductionTypeHash()
        if h==0 then
            local b=c:GetBuildings()
            local isBuilding=entry and entry.Directive==CityProductionDirectives.CONSTRUCT
            local r=isBuilding and GameInfo.Buildings[entry.BuildingType] or GameInfo.Buildings["BUILDING_GRANARY"]
            local d=c:GetCulturalIdentity()
            print(table.concat({"Production68",sample,c:GetID(),c:GetX(),c:GetY(),q:GetSize(),h,
                tostring(q:GetPreviousProductionTypeHash()),tostring(isBuilding),r.BuildingType,r.Index,r.Hash,
                tostring(b:HasBuilding(r.Hash)),tostring(b:IsPillaged(r.Hash)),q:GetBuildingProgress(r.Index),
                q:GetBuildingCost(r.Index),tostring(q:CanProduce(r.Hash,true)),tostring(q:CanProduce(r.Hash,false,true)),
                d:GetLoyalty(),d:GetLoyaltyPerTurn()},"|"))
        end
    end
    return true
end
