-- Candidate ranking only. Never inspect other seats' collections.
local function openLand(seat,plot,advance)
    local x,y=plot:GetX(),plot:GetY()
    local vis=PlayersVisibility[seat]
    if not vis:IsVisible(x,y) or plot:IsWater() or plot:IsImpassable()
        or plot:GetDistrictType()~=-1 then return nil end
    local owner=plot:GetOwner()
    if owner~=-1 and owner~=seat and not (advance and owner==1-seat
        and Players[seat]:GetDiplomacy():IsAtWarWith(owner)==true) then return nil end
    for _,obj in ipairs(Units.GetUnitsInPlotLayerID(x,y,MapLayers.ANY)) do
        if vis:IsUnitVisible(obj) then return nil end
    end
    return true
end

local function moveParams(u,plot)
    local x,y=plot:GetX(),plot:GetY()
    local war=CombatManager.IsAttackChangeWarState(u:GetComponentID(),x,y)
    if war~=nil and next(war)~=nil then return nil end
    local k=UnitOperationTypes
    local params={[k.PARAM_X]=x,[k.PARAM_Y]=y,[k.PARAM_MODIFIERS]=UnitOperationMoveModifiers.NONE}
    if UnitManager.CanStartOperation(u,k.MOVE_TO,nil,params)~=true then return nil end
    return params
end

local function allowed(seat,u,plot,advance)
    if openLand(seat,plot,advance) then return moveParams(u,plot) end
end

local function personGoal(seat,wanted,vis)
    if not wanted then return end
    local goals={}
    for _,d in Players[seat]:GetDistricts():Members() do
        local x,y=d:GetX(),d:GetY()
        if d:GetOwner()==seat and vis:IsVisible(x,y) and d:IsComplete() and not d:IsPillaged()
            and GameInfo.Districts[d:GetType()].DistrictType==wanted then
            goals[x..","..y]=true
        end
    end
    return goals
end

-- Only after SKIP was denied and a second friendly unit shares the formation class.
local function separate(seat,u,row,departed,safe)
    local vis=PlayersVisibility[seat]
    local ox,oy=u:GetX(),u:GetY()
    local person=nil
    if row.FormationClass=="FORMATION_CLASS_CIVILIAN" and safe and u.GetGreatPerson then
        local component=u:GetGreatPerson()
        person=component and GameInfo.GreatPersonIndividuals[component:GetIndividual()]
        local class=person and GameInfo.GreatPersonClasses[person.GreatPersonClassType]
        if not class or class.UnitType~=row.UnitType then return end
    end
    if row.Domain~="DOMAIN_LAND" or (not person and row.FormationClass~="FORMATION_CLASS_LAND_COMBAT")
        or u:IsEmbarked() or u:HasMovedIntoZOC() or u:GetMovesRemaining()<=0
        or not vis:IsVisible(ox,oy) then return end
    local other=nil
    for _,v in ipairs(Units.GetUnitsInPlotLayerID(ox,oy,MapLayers.ANY)) do
        if vis:IsUnitVisible(v) and v:GetOwner()==seat and v:GetID()~=u:GetID()
            and not v:IsDelayedDeath() and GameInfo.Units[v:GetUnitType()].FormationClass==row.FormationClass then
            other=v:GetID()
            break
        end
    end
    if not other then return end
    local function candidate(plot)
        if not plot or (departed and departed[plot:GetIndex()]) then return end
        local x,y=plot:GetX(),plot:GetY()
        if not vis:IsVisible(x,y) or plot:GetOwner()~=seat or plot:IsWater() or plot:IsImpassable() then return end
        if person and not safe(x,y) then return end
        local allowedClass=person and "FORMATION_CLASS_LAND_COMBAT" or "FORMATION_CLASS_CIVILIAN"
        for _,v in ipairs(Units.GetUnitsInPlotLayerID(x,y,MapLayers.ANY)) do
            if vis:IsUnitVisible(v) and (v:GetOwner()~=seat
                or GameInfo.Units[v:GetUnitType()].FormationClass~=allowedClass) then return end
        end
        local moves=UnitManager.GetReachableMovement(u)
        if not moves then return end
        for _,id in ipairs(moves) do
            if id==plot:GetIndex() then return moveParams(u,plot) end
        end
    end
    local goals=person and personGoal(seat,person.ActionRequiresCompletedDistrictType,vis)
    local chosen=nil
    for d=0,DirectionTypes.NUM_DIRECTION_TYPES-1 do
        local plot=Map.GetAdjacentPlot(ox,oy,d)
        if candidate(plot) then
            if not goals or goals[plot:GetX()..","..plot:GetY()] then chosen=plot;break end
            chosen=chosen or plot
        end
    end
    if not chosen then return end
    local params=candidate(chosen)
    if not params then return nil,"scout_changed" end
    print(table.concat({"Unstack",trial.turn,seat,u:GetID(),other,ox,oy,chosen:GetX(),chosen:GetY()},"|"))
    return {kind="move",op=UnitOperationTypes.MOVE_TO,params=params,
        x=chosen:GetX(),y=chosen:GetY(),id=chosen:GetIndex()}
end

local function paired(seat)
    local count=0
    for _,u in Players[seat]:GetUnits():Members() do
        if u:GetOwner()~=seat then error("foreign scout") end
        local row=GameInfo.Units[u:GetUnitType()]
        if row.Domain=="DOMAIN_LAND" and row.FormationClass=="FORMATION_CLASS_LAND_COMBAT"
            and not u:IsDelayedDeath() and not u:IsEmbarked() then
            count=count+1
            if count>2 then return false end
        end
    end
    return count==2
end

local function rankStep(plot,vis,visits,seat,border,team)
    local id=plot:GetIndex()
    local seen={[id]=true}
    local wave={plot}
    local factors={0,0,0,visits[id] or 0,0,0}
    if border then factors[7],factors[8]=plot:GetOwner()==1-seat and 1 or 0,0 end
    for r=1,3 do
        local layer={}
        for _,center in ipairs(wave) do
            for d=0,DirectionTypes.NUM_DIRECTION_TYPES-1 do
                local p=Map.GetAdjacentPlot(center:GetX(),center:GetY(),d)
                if p and not seen[p:GetIndex()] then
                    local i,x,y=p:GetIndex(),p:GetX(),p:GetY()
                    layer[#layer+1]=p
                    seen[i]=true
                    if vis:IsRevealed(x,y)==false then factors[r]=factors[r]+1 end
                    if r==1 then
                        factors[5]=factors[5]+(visits[i] or 0)
                        if vis:IsVisible(x,y)==true then
                            if not p:IsWater() and not p:IsImpassable() then factors[6]=factors[6]+1 end
                            if border and p:GetOwner()==1-seat then factors[8]=factors[8]+1 end
                        end
                    end
                end
            end
        end
        wave=layer
    end
    local score=0
    local weights=border or team or exploreWeights
    for i,value in ipairs(factors) do score=score+value*weights[i] end
    return score,table.concat(factors,",")
end

local function scout(seat,u,visits,hold,border,departed,safe)
    if u:GetOwner()~=seat or u:IsDelayedDeath() or not u:IsReadyToMove() then return nil,"unit" end
    local row=GameInfo.Units[u:GetUnitType()]
    local best=nil
    if not hold and row.Domain=="DOMAIN_LAND" and row.FormationClass=="FORMATION_CLASS_LAND_COMBAT"
       and not u:IsEmbarked() and not u:HasMovedIntoZOC() and u:GetMovesRemaining()>0 then
        local reachable={}
        local moves=UnitManager.GetReachableMovement(u)
        if moves~=nil then
            for _,id in ipairs(moves) do reachable[id]=true end
        end
        local vis=PlayersVisibility[seat]
        local team=not border and teamWeights and paired(seat) and teamWeights or nil
        for d=0,DirectionTypes.NUM_DIRECTION_TYPES-1 do
            local plot=Map.GetAdjacentPlot(u:GetX(),u:GetY(),d)
            if plot and reachable[plot:GetIndex()] and not (departed and departed[plot:GetIndex()]) then
                local params=allowed(seat,u,plot,border~=nil)
                if params then
                    local x,y,id=plot:GetX(),plot:GetY(),plot:GetIndex()
                    local score,inputs=0,nil
                    if exploreWeights then
                        score,inputs=rankStep(plot,vis,visits,seat,border,team)
                    else
                        for j=0,DirectionTypes.NUM_DIRECTION_TYPES-1 do
                            local near=Map.GetAdjacentPlot(x,y,j)
                            if near and vis:IsRevealed(near:GetX(),near:GetY())==false then score=score+1 end
                        end
                    end
                    local seen=visits[id] or 0
                    if not best or score>best.score or (not exploreWeights and score==best.score and seen<best.seen) then
                        best={kind="move",op=UnitOperationTypes.MOVE_TO,params=params,x=x,y=y,id=id,
                              direction=d,seen=seen,score=score,explore=inputs,border=border~=nil,team=team~=nil}
                    end
                end
            end
        end
    end
    if best then
        if exploreWeights then
            local plot=Map.GetAdjacentPlot(u:GetX(),u:GetY(),best.direction)
            if not plot or plot:GetIndex()~=best.id then return nil,"scout_changed" end
            best.params=allowed(seat,u,plot,border~=nil)
            if not best.params then return nil,"scout_changed" end
        end
        return best
    end
    local skip=GameInfo.UnitOperations.UNITOPERATION_SKIP_TURN.Hash
    if UnitManager.CanStartOperation(u,skip,nil,false,OperationResultsTypes.NO_TARGETS)==true then
        return {kind="skip",op=skip,x=u:GetX(),y=u:GetY()}
    end
    local action,why=separate(seat,u,row,departed,safe)
    if action or why then return action,why end
    print(table.concat({"NoOrder",trial.turn,seat,u:GetID(),row.UnitType,u:GetX(),u:GetY(),
        u:GetMovesRemaining(),tostring(hold)},"|"))
    return nil,"no_order"
end
return scout,allowed,openLand
