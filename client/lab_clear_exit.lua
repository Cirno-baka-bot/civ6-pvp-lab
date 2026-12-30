-- Count distinct usable exits before the ordinary skip pass. Leave each
-- civilian's actual destination to its normal planner after the receipt.
local function ready(u,seat)
    return u:GetOwner()==seat and not u:IsDelayedDeath() and u:IsReadyToMove()
        and u:GetMovesRemaining()>0 and not u:IsEmbarked() and not u:HasMovedIntoZOC()
end

local function helper(plot,seat,vis)
    if not plot then return end
    local x,y=plot:GetX(),plot:GetY()
    if not vis:IsVisible(x,y) or plot:GetOwner()~=seat or plot:GetDistrictType()~=-1
        or plot:IsWater() or plot:IsImpassable() or not empire.safe(x,y) then return end
    local person
    for _,u in ipairs(Units.GetUnitsInPlotLayerID(x,y,MapLayers.ANY)) do
        if vis:IsUnitVisible(u) then
            if person or not ready(u,seat) or not u.GetGreatPerson then return end
            local row=GameInfo.Units[u:GetUnitType()]
            if row.Domain~="DOMAIN_LAND" or row.FormationClass~="FORMATION_CLASS_CIVILIAN" then return end
            local g=u:GetGreatPerson()
            local info=g and GameInfo.GreatPersonIndividuals[g:GetIndividual()]
            local class=info and GameInfo.GreatPersonClasses[info.GreatPersonClassType]
            if not class or class.UnitType~=row.UnitType then return end
            person=u
        end
    end
    return person
end

local function civilian(u,seat)
    if u:GetOwner()~=seat then return false end
    local kind=GameInfo.Units[u:GetUnitType()].UnitType
    return (kind=="UNIT_SETTLER" or kind=="UNIT_BUILDER") and ready(u,seat)
end

local function crowded(s,seat,x,y,vis)
    local demand=0
    for _,u in ipairs(Units.GetUnitsInPlotLayerID(x,y,MapLayers.ANY)) do
        if vis:IsUnitVisible(u) and civilian(u,seat) then demand=demand+1 end
    end
    local free=0
    local moves={}
    for _,id in ipairs(UnitManager.GetReachableMovement(s) or {}) do moves[id]=true end
    for d=0,DirectionTypes.NUM_DIRECTION_TYPES-1 do
        local t=Map.GetAdjacentPlot(x,y,d)
        if t and moves[t:GetIndex()] and allowed(seat,s,t) and empire.safe(t:GetX(),t:GetY()) then
            free=free+1
        end
    end
    return demand>free
end

local function plan(p,view,done)
    local seat=trial.seat
    local vis=PlayersVisibility[seat]
    for _,s in p:GetUnits():Members() do
        if civilian(s,seat) and not done[s:GetID()] then
            local x,y=s:GetX(),s:GetY()
            local home=false
            for _,city in ipairs(view.all) do
                if city:GetX()==x and city:GetY()==y then home=true;break end
            end
            if home and vis:IsVisible(x,y) and empire.safe(x,y) then
                if crowded(s,seat,x,y,vis) then
                    for d=0,DirectionTypes.NUM_DIRECTION_TYPES-1 do
                        local u=helper(Map.GetAdjacentPlot(x,y,d),seat,vis)
                        if u then
                            local moves={}
                            for _,i in ipairs(UnitManager.GetReachableMovement(u) or {}) do moves[i]=true end
                            for j=0,DirectionTypes.NUM_DIRECTION_TYPES-1 do
                                local to=Map.GetAdjacentPlot(u:GetX(),u:GetY(),j)
                                if to and moves[to:GetIndex()] then
                                    local tx,ty=to:GetX(),to:GetY()
                                    if vis:IsVisible(tx,ty) and to:GetOwner()==seat and empire.safe(tx,ty)
                                        and Map.GetPlotDistance(x,y,tx,ty)==2 then
                                        local args=allowed(seat,u,to)
                                        if args then
                                            return {kind="move",op=UnitOperationTypes.MOVE_TO,params=args,
                                                x=tx,y=ty,id=to:GetIndex()},u,s:GetID()
                                        end
                                    end
                                end
                            end
                        end
                    end
                end
            end
        end
    end
end

return function(p,view,done)
    local a,u,s=plan(p,view,done)
    if not a then return end
    local b,v,t=plan(p,view,done)
    if not b or s~=t or u:GetID()~=v:GetID() or a.id~=b.id then return nil,nil,nil,"exit_changed" end
    return b,v,t
end
