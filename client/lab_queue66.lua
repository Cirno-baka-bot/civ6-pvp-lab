-- Read only the active seat's visible production list and loyalty report.
return function(p,sample)
    local seat=trial.seat
    if not gate() or Game.GetLocalPlayer()~=seat or p~=Players[seat] then return false end
    local matched=true
    for _,c in p:GetCities():Members() do
        if c:GetOwner()~=seat then return false end
        local q=c:GetBuildQueue()
        local size,h=q:GetSize(),q:GetCurrentProductionTypeHash()
        local entry=q:GetAt(0)
        local d=c:GetCulturalIdentity()
        local governor=c:GetAssignedGovernor()
        print(table.concat({"Queue66",trial.turn,seat,sample,c:GetID(),c:GetX(),c:GetY(),
            size,tostring(h),tostring(q:GetPreviousProductionTypeHash()),
            entry and tostring(entry.Directive) or "-",entry and tostring(entry.UnitType or
            entry.BuildingType or entry.DistrictType or entry.ProjectType) or "-",
            d:GetLoyalty(),d:GetLoyaltyPerTurn(),governor and governor:GetType() or "-",
            tostring(NotificationManager.GetFirstEndTurnBlocking(seat))},"|"))
        if size<0 or (size==0)~=(h==0) then matched=false end
    end
    return matched
end
