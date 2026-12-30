local escape=dofile(arg[1])
local choose=dofile(arg[2])
assert(loadfile(arg[3]))
local function k(v) return function() return v end end
local function key(x,y) return 1000+100*x+y end
local function plot(x,y)
    return {GetIndex=k(key(x,y)),GetX=k(x),GetY=k(y),GetTerrainType=k(1),
        GetFeatureType=k(-1),GetDistrictType=k(-1)}
end
local dirs={{1,0},{1,-1},{0,-1},{-1,0},{-1,1},{0,1}}
Map={GetPlot=plot,GetAdjacentPlot=function(x,y,d)
    return plot(x+dirs[d+1][1],y+dirs[d+1][2])
end,GetPlotDistance=function(x,y,a,b)
    return math.max(math.abs(x-a),math.abs(y-b),math.abs(x-a+y-b))
end}
trial={seat=0,turn=1}
gate=k(true)
Game={GetLocalPlayer=k(0),GetCurrentGameTurn=k(1)}
GameInfo={Units={{UnitType="UNIT_INFANTRY"},{UnitType="UNIT_FIELD_CANNON"}},
    Terrains={{DefenseModifier=0}},UnitOperations={UNITOPERATION_SKIP_TURN={Hash=9}}}
MilitaryFormationTypes={STANDARD_MILITARY_FORMATION=0}
DirectionTypes={NUM_DIRECTION_TYPES=6}
MapLayers={ANY=0}
local function unit(id,hp,owner)
    return {GetID=k(id),GetOwner=k(owner),GetUnitType=k(owner+1),IsDelayedDeath=k(false),
        GetCombat=k(50),GetDamage=k(100-hp),GetMaxDamage=k(100),GetMilitaryFormation=k(0),
        IsEmbarked=k(false),GetX=k(0),GetY=k(0),IsReadyToMove=k(true),GetMovesRemaining=k(1),
        GetAttacksRemaining=k(1),GetPlotId=k(1000),HasMovedIntoZOC=k(false)}
end
local u=unit(77,60,0)
local target=unit(88,70,1)
local cells={[1100]={target},[1002]={unit(89,100,1)},[1101]={unit(90,100,1)},[1102]={unit(91,100,1)}}
local fog=false
local function visible(_,x,y) return not fog or Map.GetPlotDistance(x,y,0,0)<=2 end
PlayersVisibility={[0]={IsVisible=visible,IsUnitVisible=k(true)}}
Units={GetUnitsInPlotLayerID=function(x,y)
    assert(visible(nil,x,y))
    return cells[key(x,y)] or {}
end}
local move={x=0,y=1,id=1001,kind="move",advance="77,1001,1001,1"}
local hit={x=1,y=0,target=88,kind="melee",damage=30,kill=2863267840,loss=0}
fight={choose=k(hit)}
local forbidden={}
recent={avoid=k(forbidden)}
local disabled=false
allowed=function(_,_,p)
    if not disabled or p:GetIndex()~=900 then return {to=p:GetIndex()} end
end
UnitOperationTypes={MOVE_TO=1}
OperationResultsTypes={NO_TARGETS=0}
local turn=1
UnitManager={GetReachableMovement=k({1001,900}),CanStartOperation=k(true),
    GetMoveToPathEx=function(_,id)
        return {plots={1000,id},turns={1,id==900 and turn or 1}}
    end}
local side=choose(u,move)
assert(side.id==900 and side.params.to==900 and side.from==1000 and side.advance=="77,1001,900,2")
turn=2
assert(not escape.decide(u,hit,move))
turn=1
forbidden[900]=true
assert(not escape.decide(u,hit,move))
forbidden[900]=nil
disabled=true
assert(not escape.decide(u,hit,move))
disabled=false
UnitManager.GetReachableMovement=k({1001})
assert(not escape.decide(u,hit,move))
UnitManager.GetReachableMovement=k({1001,900})
fight.choose=function() disabled=true;return hit end
local action,err=escape.decide(u,hit,move)
assert(not action and err=="stale")
disabled=false
fight.choose=k(hit)
fog=true
cells={[1100]={target},[1102]={unit(91,100,1)}}
u.GetDamage=k(75)
hit.damage,hit.kill=5,0
target.GetDamage=k(5)
assert(choose(u,move).kind=="skip")
UnitManager.CanStartOperation=k(false)
assert(choose(u,move).id==1001)
u.HasMovedIntoZOC=k(true)
assert(not escape.decide(u,hit,move))
u.HasMovedIntoZOC=k(false)
Game.GetLocalPlayer=k(1)
assert(not choose(u,move))
local evaluated=0
for line in io.lines(arg[4]) do
    local row={}
    for n in line:gmatch("%d+") do row[#row+1]=tonumber(n) end
    local options={}
    for i=10,#row do
        local features={table.unpack(row,4,9)}
        features[7]=row[i]
        options[#options+1]={id=i-9,features=features}
    end
    assert(#options>=2 and #options<=5)
    local id=escape.selectStep(options,row[1]==1,row[2]==1)
    assert((id=="attack" and 7 or id=="hold" and 6 or id)==row[3])
    evaluated=evaluated+1
end
assert(evaluated==131072)
print("escape ok")
