-- Called only after the original march and melee checks. Reconfirm before returning an action.
local function selectStep(menu,hold,fog)
    local best=menu[1]
    for i=2,#menu do
        if menu[i].features[7]<best.features[7] then best=menu[i] end
    end
    local features=best.features
    local stay=hold and (features[6]<features[7] or (fog and features[6]==features[7]))
    if stay then
        features={table.unpack(features)}
        features[7]=features[6]
    end
    if scorer.choose(features,fog) then return "attack",features end
    if stay then return "hold",features end
    return best.id,features
end

local function menu(u,hit,move)
    if not gate() or Game.GetLocalPlayer()~=trial.seat or Game.GetCurrentGameTurn()~=trial.turn
        or u:GetOwner()~=trial.seat or not u:IsReadyToMove() then return nil,"stale" end
    if u:GetMovesRemaining()~=1 or u:HasMovedIntoZOC() then return end
    local reachable={}
    for _,id in ipairs(UnitManager.GetReachableMovement(u) or {}) do reachable[id]=true end
    local avoid=recent.avoid(seatState,u)
    local options,seen,fog={},{},false
    local origin=u:GetPlotId()
    local function add(p)
        if not p then return end
        local id,x,y=p:GetIndex(),p:GetX(),p:GetY()
        if seen[id] or avoid[id] or not reachable[id] or (x==hit.x and y==hit.y)
            or Map.GetPlotDistance(u:GetX(),u:GetY(),x,y)~=1 then return end
        local args=allowed(trial.seat,u,p,true)
        if not args then return end
        local path=UnitManager.GetMoveToPathEx(u,id)
        if not path or not path.plots or not path.turns or #path.plots~=2 or #path.turns~=2
            or path.plots[1]~=origin or path.plots[2]~=id or path.turns[2]~=1 then return end
        local action={kind="move",op=UnitOperationTypes.MOVE_TO,unit=u:GetID(),
            from=origin,id=id,x=x,y=y,params=args}
        local features,obscured=scorer.features(u,hit,action)
        if not features then return end
        for j=1,6 do
            if options[1] and options[1].features[j]~=features[j] then return nil,"stale" end
        end
        seen[id]=true
        fog=fog or obscured
        options[#options+1]={id=id,action=action,features=features}
    end
    add(Map.GetPlot(move.x,move.y))
    if not options[1] or options[1].id~=move.id then return end
    for d=0,DirectionTypes.NUM_DIRECTION_TYPES-1 do
        local _,why=add(Map.GetAdjacentPlot(u:GetX(),u:GetY(),d))
        if why then return nil,why end
    end
    if #options<2 then return end
    local skip=GameInfo.UnitOperations.UNITOPERATION_SKIP_TURN.Hash
    local hold=UnitManager.CanStartOperation(u,skip,nil,false,OperationResultsTypes.NO_TARGETS)==true
    local choice,features=selectStep(options,hold,fog)
    local evidence={trial.turn,trial.seat,u:GetID(),hit.target,origin,move.id,
        hold and 1 or 0,fog and 1 or 0,table.concat(features,","),choice}
    local action
    for _,v in ipairs(options) do
        evidence[#evidence+1]=v.id..","..v.features[7]
        if v.id==choice then
            action=v.action
            if choice==move.id then
                action.advance=move.advance
            else
                action.advance=table.concat({u:GetID(),move.id,choice,#options},",")
            end
        end
    end
    if choice=="hold" then action={kind="skip",op=skip,x=u:GetX(),y=u:GetY()} end
    if choice=="attack" then action=hit end
    if not action or not gate() then return nil,"stale" end
    return {action=action,record=table.concat(evidence,"|")}
end

local function decide(u,hit,move)
    local first,why=menu(u,hit,move)
    if not first then return nil,why end
    local nextHit=fight.choose(trial.seat,trial.turn,u)
    if not nextHit or nextHit.kind~="melee" or nextHit.target~=hit.target or nextHit.x~=hit.x
        or nextHit.y~=hit.y or nextHit.damage~=hit.damage then return nil,"stale" end
    local second=menu(u,nextHit,move)
    if not second or first.record~=second.record then return nil,"stale" end
    print("Escape75|"..second.record)
    return second.action
end
return {decide=decide,selectStep=selectStep}
