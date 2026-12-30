-- Read-only hotseat UI diagnostic. No event handlers, orders or file access.
local function identifier(n)
    return type(n)=="number" and n>=0 and n%1==0
end

local function checkSeat(seat, turn)
    if Game.GetLocalPlayer()~=seat or Game.GetCurrentGameTurn()~=turn then return "stale" end
    if UI.IsGameCoreBusy() or UI.IsProcessingMessages() then return "busy" end
    if not GameConfiguration.IsHotseat() then return "not_hotseat" end
    local seats=GameConfiguration.GetHumanPlayerIDs()
    if not seats or #seats~=2 or seats[1]==seats[2] then return "seat_count" end
    if seats[1]~=seat and seats[2]~=seat then return "not_local" end
    local player=Players[seat]
    if not player or not player:IsAlive() or not player:IsTurnActive()
       or not player:IsTurnActiveComplete() then return "inactive" end
    local other=Players[seats[1]==seat and seats[2] or seats[1]]
    if not other or other:IsTurnActive()~=false then return "overlap" end
    return nil
end

local function readProduction(city)
    local queue=city:GetBuildQueue()
    if not queue then return nil,"no_queue" end
    local status={}
    for row in GameInfo.Units() do
        if not row.MustPurchase then
            local args={UnitType=row.Hash,MilitaryFormationType=MilitaryFormationTypes.STANDARD_MILITARY_FORMATION}
            local listed=queue:CanProduce(args,true)
            if type(listed)~="boolean" then return nil,"production_shape" end
            if listed then
                local enabled=queue:CanProduce(args,false,true)
                if type(enabled)~="boolean" then return nil,"production_shape" end
                status[row.UnitType]=enabled and "enabled" or "disabled"
            else
                status[row.UnitType]="filtered"
            end
        end
    end
    return status
end

-- Visible plot ids only. A highlighted tile is not proof that an attack will execute.
local function visiblePlots(vision, plots, flags)
    if type(plots)~="table" then return nil end
    local output,seen={},{}
    for i,id in ipairs(plots) do
        if not identifier(id) then return nil end
        if not flags or flags[i]==UnitOperationResults.MODIFIER_IS_TARGET then
            local plot=Map.GetPlotByIndex(id)
            if not plot then return nil end
            if not seen[id] and vision:IsVisible(plot:GetX(),plot:GetY()) then
                output[#output+1]=id
                seen[id]=true
            end
        end
    end
    return output
end

local function readUnit(seat,unit,result)
    local info=GameInfo.Units[unit:GetUnitType()]
    local vision=PlayersVisibility[seat]
    if not info or info.IgnoreMoves or info.Spy or info.MakeTradeRoute then return "unsupported" end
    if not vision then return "no_vision" end
    if unit:GetMovesRemaining()<=0 then return "no_moves" end
    result.moves,result.targets,result.ranged={},{},{}
    if not unit:HasMovedIntoZOC() then
        result.moves=visiblePlots(vision,UnitManager.GetReachableMovement(unit))
        if not result.moves then return "movement_shape" end
    end
    if unit:GetAttacksRemaining()<=0 then return nil end
    local targets=UnitManager.GetReachableTargets(unit)
    if targets~=nil then
        result.targets=visiblePlots(vision,targets)
        if not result.targets then return "target_shape" end
    end
    local range=UnitManager.GetOperationTargets(unit,UnitOperationTypes.RANGE_ATTACK)
    if type(range)~="table" then return "range_shape" end
    local plots,flags=range[UnitOperationResults.PLOTS],range[UnitOperationResults.MODIFIERS]
    if plots==nil and flags==nil then return nil end
    if type(plots)~="table" or type(flags)~="table" or #plots~=#flags then return "range_shape" end
    result.ranged=visiblePlots(vision,plots,flags)
    if not result.ranged then return "range_shape" end
    return nil
end

return function(seat,turn,cityID,unitID)
    if not identifier(seat) or not identifier(turn) or (cityID==nil and unitID==nil)
       or (cityID~=nil and not identifier(cityID)) or (unitID~=nil and not identifier(unitID)) then
        return nil,"invalid"
    end
    local reason=checkSeat(seat,turn)
    if reason then return nil,reason end
    local result={seat=seat,turn=turn,city=cityID,unit=unitID}
    if cityID~=nil then
        local city=CityManager.GetCity(seat,cityID)
        if not city or city:GetOwner()~=seat then return nil,"wrong_city" end
        result.production,reason=readProduction(city)
        if reason then return nil,reason end
    end
    if unitID~=nil then
        reason=checkSeat(seat,turn)
        if reason then return nil,reason end
        local unit=UnitManager.GetUnit(seat,unitID)
        if not unit or unit:GetOwner()~=seat then return nil,"wrong_unit" end
        reason=readUnit(seat,unit,result)
        if reason then return nil,reason end
    end
    reason=checkSeat(seat,turn)
    if reason then return nil,reason end
    return result
end
