-- A completed construction can still occupy slot zero with no active production.
-- Never clear this slot, spend its overflow, or use it as a free production menu.
local function completed68(city,q)
    if not gate() or Game.GetLocalPlayer()~=trial.seat or city:GetOwner()~=trial.seat
        or q:GetSize()~=1 or q:GetCurrentProductionTypeHash()~=0
        or q:GetPreviousProductionTypeHash()~=0 then return end
    local entry=q:GetAt(0)
    if not entry or entry.Directive~=CityProductionDirectives.CONSTRUCT
        or type(entry.BuildingType)~="number" then return end
    local row=GameInfo.Buildings[entry.BuildingType]
    if not row or row.Index~=entry.BuildingType or not row.Hash or row.Hash==0 then return end
    local buildings=city:GetBuildings()
    if buildings:HasBuilding(row.Hash)~=true or buildings:IsPillaged(row.Hash)~=false
        or q:CanProduce(row.Hash,true)~=false or q:CanProduce(row.Hash,false,true)~=false then return end
    local progress,cost=q:GetBuildingProgress(row.Index),q:GetBuildingCost(row.Index)
    if type(cost)~="number" or cost<=0 or type(progress)~="number" or progress<cost then return end
    return row,progress,cost
end
