-- A new scientist shares the general's tile. The only legal exit is beyond a merchant.
local function k(v) return function() return v end end
local function person(id,kind)
    return {GetID=k(id),GetOwner=k(1),GetUnitType=k(kind),GetX=k(26),GetY=k(21),GetPlotId=k(866),
        GetComponentID=k(id),GetMovesRemaining=k(4),IsReadyToMove=k(true),IsDelayedDeath=k(false),
        IsEmbarked=k(false),HasMovedIntoZOC=k(false),GetGreatPerson=k({GetIndividual=k(1)})}
end
local u,other,helper=person(11,1),person(12,2),person(13,3)
local unseen=nil
local function tile(x)
    return {GetX=k(x),GetY=k(21),GetIndex=k(840+x),GetOwner=function() assert(unseen~=x);return 1 end,
        IsWater=k(false),IsImpassable=k(false)}
end
local mid,goal=tile(25),tile(24)
trial={turn=210,seat=1}
GameInfo={UnitOperations={UNITOPERATION_SKIP_TURN={Hash=9}},Units={},
    GreatPersonIndividuals={{GreatPersonClassType=1}},GreatPersonClasses={{UnitType="UNIT_GREAT_GENERAL"}}}
for i,name in ipairs({"GENERAL","SCIENTIST","MERCHANT"}) do
    GameInfo.Units[i]={UnitType="UNIT_GREAT_"..name,Domain="DOMAIN_LAND",FormationClass="FORMATION_CLASS_CIVILIAN"}
end
UnitOperationTypes={MOVE_TO=5,PARAM_X=1,PARAM_Y=2,PARAM_MODIFIERS=3}
UnitOperationMoveModifiers={NONE=0}
OperationResultsTypes={NO_TARGETS=7}
DirectionTypes={NUM_DIRECTION_TYPES=1}
MapLayers={ANY=1}
local skip,permit,stack,war=false,true,true,false
Map={GetAdjacentPlot=k(mid),GetPlotByIndex=function(id) return ({[865]=mid,[864]=goal})[id] end,
     GetPlotDistance=function(x,y,a,b) return math.abs(x-a) end}
PlayersVisibility={[1]={IsVisible=function(_,x) return unseen~=x end,IsUnitVisible=k(true)}}
Units={GetUnitsInPlotLayerID=function(x)
    assert(unseen~=x)
    if x==26 then return stack and {u,other} or {u} end
    return x==25 and {helper} or {}
end}
CombatManager={IsAttackChangeWarState=function() return war and {1} or {} end}
local path={plots={866,865,864},turns={1,1,1}}
UnitManager={CanStartOperation=function(_,op) if op==9 then return skip end;return permit end,
    GetReachableMovement=k({865,864}),GetMoveToPathEx=k(path)}
local scout=dofile(arg[1])
local function choose(unsafe)
    return scout(1,u,{},nil,nil,nil,function(x) return x~=unsafe end)
end
local a=assert(choose())
assert(a.kind=="move" and a.id==864 and a.x==24 and a.y==21)
for _,x in ipairs({24,25}) do
    unseen=x;assert(not choose());unseen=nil
    assert(not choose(x))
end
path.turns[3]=2;assert(not choose());path.turns[3]=1
path.plots[2]=866;assert(not choose());path.plots[2]=865
stack=false;assert(not choose());stack=true
war=true;assert(not choose());war=false
permit=false;assert(not choose());permit=true
skip=true;assert(choose().kind=="skip")
print("two-step exit ok")
