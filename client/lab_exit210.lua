-- Called only if the game refuses to skip, there is a same-class stack
-- and no adjacent destination passed the normal candidate checks.
if not chosen and person then
    local function crossing(to)
        if not to or Map.GetPlotDistance(ox,oy,to:GetX(),to:GetY())~=2 or not candidate(to) then return end
        local path=UnitManager.GetMoveToPathEx(u,to:GetIndex())
        local ids=path and path.plots
        local turns=path and path.turns
        if not ids or #ids~=3 or ids[1]~=u:GetPlotId() or ids[3]~=to:GetIndex()
            or not turns or #turns~=3 or turns[2]~=1 or turns[3]~=1 then return end
        local mid=Map.GetPlotByIndex(ids[2])
        if not mid or (departed and departed[ids[2]]) then return end
        local x,y=mid:GetX(),mid:GetY()
        if not vis:IsVisible(x,y) or mid:GetOwner()~=seat or mid:IsWater() or mid:IsImpassable()
            or Map.GetPlotDistance(ox,oy,x,y)~=1 or Map.GetPlotDistance(x,y,to:GetX(),to:GetY())~=1
            or not safe(x,y) then return end
        for _,v in ipairs(Units.GetUnitsInPlotLayerID(x,y,MapLayers.ANY)) do
            if vis:IsUnitVisible(v) and v:GetOwner()~=seat then return end
        end
        return ids[2]
    end
    local via
    for _,id in ipairs(UnitManager.GetReachableMovement(u) or {}) do
        local to=Map.GetPlotByIndex(id)
        local step=crossing(to)
        if step and (not chosen or id<chosen:GetIndex()) then chosen,via=to,step end
    end
    if chosen then
        if crossing(chosen)~=via then return nil,"scout_changed" end
        print(table.concat({"Exit210",trial.turn,seat,u:GetID(),other,u:GetPlotId(),via,chosen:GetIndex()},"|"))
    end
end
