-- Public recruit menu, active seat only. No gold, faith or rival point queries.
local ops=PlayerOperations
local scientist="GREAT_PERSON_CLASS_SCIENTIST"
local hypatia="GREAT_PERSON_INDIVIDUAL_HYPATIA"
local listening=false

local function libraryRule()
    local bonus="GREATPERSON_LIBRARIES_SCIENCE"
    local actions,mods=0,0
    for row in GameInfo.GreatPersonIndividualActionModifiers() do
        if row.GreatPersonIndividualType==hypatia and row.ModifierId==bonus then
            if row.AttachmentTargetType~="GREAT_PERSON_ACTION_ATTACHMENT_TARGET_DISTRICT_IN_TILE" then return false end
            actions=actions+1
        end
    end
    for row in GameInfo.Modifiers() do
        if row.ModifierId==bonus then
            if row.ModifierType~="MODIFIER_PLAYER_CITIES_ADJUST_BUILDING_YIELD_CHANGE"
                or row.OwnerRequirementSetId or row.SubjectRequirementSetId
                or not (row.Permanent==true or row.Permanent==1)
                or not (row.RunOnce==false or row.RunOnce==0) then return false end
            mods=mods+1
        end
    end
    local required={BuildingType="BUILDING_LIBRARY",YieldType="YIELD_SCIENCE",Amount="1"}
    for row in GameInfo.ModifierArguments() do
        if row.ModifierId==bonus then
            if required[row.Name]~=tostring(row.Value) then return false end
            required[row.Name]=nil
        end
    end
    return actions==1 and mods==1 and not next(required)
end

local function past(index)
    local found=nil
    for _,row in ipairs(Game.GetGreatPeople():GetPastTimeline()) do
        if row.Individual==index then
            if found then error("duplicate great person") end
            found=row
        end
    end
    return found
end

local function selectRecruit()
    if not GameInfo.GameCapabilities.CAPABILITY_GREAT_PEOPLE_CAN_RECRUIT then return nil,"capability" end
    local g=Game.GetGreatPeople()
    local choices,seen={},{}
    for _,entry in ipairs(g:GetTimeline()) do
        local id=entry.Individual
        if id~=nil and g:CanRecruitPerson(trial.seat,id)==true then
            local row=GameInfo.GreatPersonIndividuals[id]
            local group=GameInfo.GreatPersonClasses[entry.Class]
            if not row or not group then return nil,"metadata" end
            if seen[id] then return nil,"duplicate" end
            if row.Index~=id then return nil,"index" end
            -- The live offer may have a Claimant even with an enabled Recruit
            -- button. Only GetPastTimeline confirms an award and its owner.
            if group.GreatPersonClassType~=row.GreatPersonClassType then return nil,"class" end
            if type(entry.Cost)~="number" or entry.Cost<0 or entry.Cost>=100000000 then return nil,"cost" end
            if past(id) then return nil,"past" end
            seen[id]=true
            choices[#choices+1]={kind="recruit",key=row.GreatPersonIndividualType,id=id,class=entry.Class,
                                group=row.GreatPersonClassType,cost=entry.Cost}
        end
    end
    if #choices==0 then return nil,"empty" end
    table.sort(choices,function(a,b) return a.key<b.key end)
    local slot=1+(trial.choice+trial.seat)%#choices
    local a=choices[slot]
    a.goal=table.concat({a.group,a.class,a.id,a.cost,slot,#choices},",")
    return a
end

local function recruit(blocker)
    if not blocker or blocker~=EndTurnBlockingTypes.ENDTURN_BLOCKING_CLAIM_GREAT_PERSON then return false end
    local function refuse(reason)
        print(table.concat({"RecruitCheck",trial.turn,trial.seat,reason},"|"))
        finish("refuse|recruit_changed")
        return true
    end
    local a,first=selectRecruit()
    if not a then return refuse("first_"..first) end
    local b,second=selectRecruit()
    if not b then return refuse("second_"..second) end
    if a.key~=b.key or a.goal~=b.goal then return refuse("choice_changed") end
    if not ops.RECRUIT_GREAT_PERSON or not ops.PARAM_GREAT_PERSON_INDIVIDUAL_TYPE then return refuse("operation") end
    if NotificationManager.GetFirstEndTurnBlocking(trial.seat)~=blocker then return refuse("blocker") end
    if not gate() then return refuse("seat_gate") end
    pending=a
    log("sent|recruit|"..a.key.."|"..a.goal)
    UI.RequestPlayerOperation(trial.seat,ops.RECRUIT_GREAT_PERSON,{[ops.PARAM_GREAT_PERSON_INDIVIDUAL_TYPE]=a.id})
    return true
end

local function activated(owner,unit,class,index)
    local a=pending
    if not a or a.kind~="activate" then return end
    if a.event~=nil or owner~=trial.seat or unit~=a.unit or class~=a.class or index~=a.id then
        a.event=false
    else a.event=true end
end

local function close()
    if listening then
        Events.UnitGreatPersonActivated.Remove(activated)
        listening=false
    end
end

local function eligible(u,s)
    if u:GetOwner()~=trial.seat or not u:IsReadyToMove() or u:IsDelayedDeath()
        or u:IsEmbarked() or GameInfo.Units[u:GetUnitType()].UnitType~="UNIT_GREAT_SCIENTIST" then return end
    local g=u:GetGreatPerson()
    local id=g and g:GetIndividual()
    local row=id and GameInfo.GreatPersonIndividuals[id]
    local claimed=s.recruited and s.recruited[id]
    if not claimed or claimed.used or not row or row.GreatPersonClassType~=scientist
        or row.GreatPersonIndividualType~=claimed.key or row.ActionCharges~=1
        or row.ActionRequiresCompletedDistrictType~="DISTRICT_CAMPUS" or g:GetActionCharges()~=1 then return end
    return id,claimed
end

local function ready(u,s)
    local id,claimed=eligible(u,s)
    if not id then return end
    local cmd=GameInfo.UnitCommands.UNITCOMMAND_ACTIVATE_GREAT_PERSON
    if not cmd or cmd.InterfaceMode or not cmd.Hash or not Events.UnitGreatPersonActivated
        or UnitManager.CanStartCommand(u,cmd.Hash,true)~=true
        or UnitManager.CanStartCommand(u,cmd.Hash,false,true)~=true then return end
    return {kind="activate",key=claimed.key,id=id,class=claimed.class,unit=u:GetID(),op=cmd.Hash,
            goal=table.concat({u:GetID(),u:GetX(),u:GetY(),claimed.class,id},",")}
end

local function route(u,s,safe)
    local id=eligible(u,s)
    if not id or u:GetMovesRemaining()<=0 or u:HasMovedIntoZOC() then return end
    local x,y=u:GetX(),u:GetY()
    local vis=PlayersVisibility[trial.seat]
    local types={DISTRICT_CAMPUS=true}
    for r in GameInfo.DistrictReplaces() do
        if r.ReplacesDistrictType=="DISTRICT_CAMPUS" then types[r.CivUniqueDistrictType]=true end
    end
    local goals={}
    for _,d in Players[trial.seat]:GetDistricts():Members() do
        if d:GetOwner()~=trial.seat then error("foreign district") end
        local dx,dy=d:GetX(),d:GetY()
        if vis:IsVisible(dx,dy) and d:IsComplete() and not d:IsPillaged()
            and types[GameInfo.Districts[d:GetType()].DistrictType] then
            if x==dx and y==dy then return end
            goals[dx..","..dy]=true
        end
    end
    if not next(goals) then return end
    local reachable={}
    local moves=UnitManager.GetReachableMovement(u)
    if moves==nil then return end
    for _,index in ipairs(moves) do reachable[index]=true end
    local function clear(plot,nx,ny)
        if not vis:IsVisible(nx,ny) or plot:GetOwner()~=trial.seat or plot:IsWater()
            or plot:IsImpassable() then return false end
        for _,v in ipairs(Units.GetUnitsInPlotLayerID(nx,ny,MapLayers.ANY)) do
            if vis:IsUnitVisible(v) then return false end
        end
        return safe(nx,ny)
    end
    local function first(plot,nx,ny)
        if not reachable[plot:GetIndex()] then return end
        local war=CombatManager.IsAttackChangeWarState(u:GetComponentID(),nx,ny)
        if war and next(war) then return end
        local k=UnitOperationTypes
        local params={[k.PARAM_X]=nx,[k.PARAM_Y]=ny,[k.PARAM_MODIFIERS]=UnitOperationMoveModifiers.NONE}
        if UnitManager.CanStartOperation(u,k.MOVE_TO,nil,params)~=true then return end
        return {kind="move",op=k.MOVE_TO,params=params,x=nx,y=ny,id=plot:GetIndex(),person=id}
    end
    -- Visible friendly land only. The engine must authorize the next adjacent step.
    local queue,seen,head={{x=x,y=y,n=0}},{[x..","..y]=true},1
    while head<=#queue do
        local node=queue[head]
        head=head+1
        for dir=0,DirectionTypes.NUM_DIRECTION_TYPES-1 do
            local plot=Map.GetAdjacentPlot(node.x,node.y,dir)
            if plot then
                local nx,ny=plot:GetX(),plot:GetY()
                local key=nx..","..ny
                if not seen[key] and clear(plot,nx,ny) then
                    local step=node.step or first(plot,nx,ny)
                    if step then
                        if goals[key] then
                            step.campus=table.concat({"campus",id,nx,ny,node.n+1},",")
                            return step
                        end
                        seen[key]=true
                        queue[#queue+1]={x=nx,y=ny,n=node.n+1,step=step}
                    end
                end
            end
        end
    end
end

local function toward(u,s,safe)
    local a=route(u,s,safe)
    if not a then return end
    local current=UnitManager.GetUnit(trial.seat,u:GetID())
    local b=current and route(current,s,safe)
    if not b or a.campus~=b.campus or a.id~=b.id or a.x~=b.x or a.y~=b.y
        or u:GetX()~=current:GetX() or u:GetY()~=current:GetY() then return nil,"campus_changed" end
    return b
end

local function activate(u,s)
    local a=ready(u,s)
    if not a then return false end
    if a.key==hypatia and not libraryRule() then
        finish("refuse|library_rule")
        return true
    end
    local live=UnitManager.GetUnit(trial.seat,a.unit)
    local b=live and ready(live,s)
    if not b or b.key~=a.key or b.goal~=a.goal or b.op~=a.op or not gate() then
        finish("refuse|activation_changed")
        return true
    end
    pending=a
    Events.UnitGreatPersonActivated.Add(activated)
    listening=true
    log("sent|activate|"..a.key.."|"..a.goal)
    UnitManager.RequestCommand(live,a.op)
    return true
end

local function observe(s)
    local a=pending
    if a.kind=="recruit" then
        local row=past(a.id)
        if not row then return false end
        if row.Class~=a.class or row.Claimant~=trial.seat or row.TurnGranted~=trial.turn then return nil end
        s.recruited=s.recruited or {}
        if s.recruited[a.id] then return nil end
        s.recruited[a.id]={class=a.class,key=a.key}
        return true,table.concat({row.Claimant,row.Class,row.Individual,row.TurnGranted},",")
    end
    if a.event==false then return nil end
    if not a.event or UnitManager.GetUnit(trial.seat,a.unit) then return false end
    close()
    s.recruited[a.id].used=true
    if a.key==hypatia then s.hypatia=true end
    return true,table.concat({trial.seat,a.unit,a.class,a.id},",")
end

return {recruit=recruit,activate=activate,toward=toward,observe=observe,close=close}
