-- A scout once saw the city. Reinforcements have just two tiles of vision.
-- Only a real, visible next step can be issued. This fixture sends no orders.
local function k(v) return function() return v end end
local campaign,scout=dofile(arg[1])
local x,target,owner,mode,queries
local function visible(a) return math.abs(a-x)<=2 end
local function plot(a)
    return {GetX=k(a),GetY=k(0),GetIndex=k(a),
        IsWater=function() assert(visible(a));return mode=="water" and a==x+1 end,
        IsImpassable=k(false),GetDistrictType=function() assert(visible(a));return a==target and 1 or -1 end,
        GetOwner=function() assert(visible(a));return -1 end}
end
Map={GetAdjacentPlot=function(a,b,d)
        if d==0 then return plot(a+1) end
        if d==1 and a>0 then return plot(a-1) end
    end,GetPlotByIndex=plot,GetPlotDistance=function(a,b,c,d) return math.abs(a-c) end}
DirectionTypes={NUM_DIRECTION_TYPES=6}
GameInfo={Units={{Domain="DOMAIN_LAND",FormationClass="FORMATION_CLASS_LAND_COMBAT"}}}
local u={GetOwner=function() return trial.seat end,GetID=k(7),GetUnitType=k(1),GetCombat=k(20),
    IsEmbarked=k(false),IsReadyToMove=k(true),IsDelayedDeath=k(false),GetMovesRemaining=k(1),
    GetX=function() return x end,GetY=k(0),GetPlotId=function() return x end,GetComponentID=k(7),
    GetAttacksRemaining=k(1),GetRangedCombat=k(0),GetBombardCombat=k(0),
    HasMovedIntoZOC=function() return mode=="zone" end}
local p={GetUnits=k({Members=function() return ipairs({u}) end}),
    GetCities=k({GetNextCapturedCity=k(nil)}),GetDiplomacy=k({IsAtWarWith=k(true)})}
CityManager={GetCityAt=function(a)
    assert(visible(a),"hidden city read")
    if a==target and owner then return {GetOwner=k(owner),GetX=k(a),GetY=k(0)} end
end}
MapLayers={ANY=0}
Units={GetUnitsInPlotLayerID=function(a)
    assert(visible(a),"hidden unit read")
    return mode=="occupied" and a==x+1 and {{}} or {}
end}
CombatManager={IsAttackChangeWarState=function() return mode=="war" and {3} or {} end}
UnitOperationTypes={PARAM_X=1,PARAM_Y=2,PARAM_MODIFIERS=3,MOVE_TO=4}
UnitOperationMoveModifiers={NONE=0}
UnitManager={GetUnit=function(id,n) assert(id==trial.seat and n==7);return u end,
    GetReachableTargets=k({}),CanStartOperation=function() return mode~="denied" end,
    GetReachableMovement=function() return mode=="empty" and {} or {x+1} end,
    GetMoveToPathEx=function(_,a)
        assert(visible(a),"hidden goal")
        if a<=x then return end
        queries=queries+1
        if mode=="changed" and queries==2 then return end
        local plots,turns={x},{1}
        for i=x+1,a do plots[#plots+1]=i;turns[#turns+1]=i-x end
        return {plots=plots,turns=turns}
    end}
local function start(seat,distance,age)
    trial.seat,trial.turn=seat,1
    PlayersVisibility={[seat]={IsVisible=function(_,a) return visible(a) end,IsUnitVisible=k(true)}}
    Players={[seat]=p}
    x,target,owner,mode,queries=distance-1,distance,1-seat,"ok",0
    local s={departed={}}
    assert(not campaign.command(p,s) and s.targets[target])
    x,trial.turn=0,1+age
    local fresh={departed={}}
    assert(not campaign.command(p,fresh) and not next(fresh.targets))
    assert(not campaign.move(p,fresh))
    assert(not campaign.command(p,s))
    return s
end
local short,long,remembered=0,0,0
for seat=0,1 do
    for distance=4,17 do
        for _,age in ipairs({1,8}) do
            local s=start(seat,distance,age)
            if age==8 and s.targets[target] then remembered=remembered+1 end
            for i=1,distance-1 do
                local a,actor=campaign.move(p,s)
                if not a then break end
                assert(actor==u and a.id==x+1 and a.x==x+1 and a.params[1]==x+1 and a.advance)
                x,trial.turn,s.departed=x+1,trial.turn+1,{}
                assert(not campaign.command(p,s))
            end
            if x==target-1 then
                if age==1 then short=short+1 else long=long+1 end
            end
        end
    end
end
print(remembered,short,long)
if arg[2]=="strict" then
    -- The last step can reveal a city even when the unit is now spent.
    local lastStep=start(0,9,8)
    lastStep.targets={}
    x=target-1
    u.GetMovesRemaining,u.IsReadyToMove=k(0),k(false)
    assert(not campaign.command(p,lastStep) and lastStep.targets[target],"lost final-step sighting")
    assert(not campaign.move(p,lastStep))
    u.GetMovesRemaining,u.IsReadyToMove=k(1),k(true)
    local s=start(0,9,8)
    assert(s.targets[target])
    for _,case in ipairs({"zone","war","denied","occupied","empty","water"}) do
        mode=case
        assert(not campaign.move(p,s),case)
    end
    mode="ok"
    s.departed[7]={[1]=true}
    assert(not campaign.move(p,s))
    s.departed[7]=nil
    mode,queries="changed",0
    local ok,err=pcall(campaign.move,p,s)
    assert(not ok and err:find("changed path"))
    x,owner=target-1,nil
    assert(not campaign.command(p,s) and not next(s.targets))
    s=start(1,7,8)
    x,owner=target-1,1
    assert(not campaign.command(p,s) and not next(s.targets))
    -- A failed second advance must not let exploration undo a confirmed step.
    s=start(0,9,8)
    x=1
    PlayersVisibility[0].IsRevealed=k(true)
    GameInfo.UnitOperations={UNITOPERATION_SKIP_TURN={Hash=11}}
    OperationResultsTypes={NO_TARGETS=0}
    UnitManager.GetReachableMovement=k({0})
    s.departed[7]={[0]=true}
    local function fallback()
        return assert(scout(0,u,{},false,nil,s.departed[7]))
    end
    assert(fallback().kind=="skip","scout undid march")
    UnitManager.GetReachableMovement=k({0,2})
    assert(fallback().id==2)
    UnitManager.GetReachableMovement=k({0})
    s.departed={}
    assert(fallback().id==0)
end
