-- Mandatory movement from a friendly city. No simulated win or damage.
local function k(v) return function() return v end end
local function archer(id)
    return {GetID=k(id),GetOwner=k(1),GetUnitType=k(1),GetX=k(26),GetY=k(21),
        GetComponentID=k(id),GetMovesRemaining=k(2),IsReadyToMove=k(true),
        IsDelayedDeath=k(false),IsEmbarked=k(false),HasMovedIntoZOC=k(false)}
end
local u,other=archer(1),archer(2)
local civilian={GetOwner=k(1),GetUnitType=k(2)}
GameInfo={Units={{Domain="DOMAIN_LAND",FormationClass="FORMATION_CLASS_LAND_COMBAT",UnitType="UNIT_ARCHER"},
    {Domain="DOMAIN_LAND",FormationClass="FORMATION_CLASS_CIVILIAN",UnitType="UNIT_SETTLER"}},
    UnitOperations={UNITOPERATION_SKIP_TURN={Hash=9}}}
trial={seat=1,turn=66}
UnitOperationTypes={MOVE_TO=5,PARAM_X=1,PARAM_Y=2,PARAM_MODIFIERS=3}
UnitOperationMoveModifiers={NONE=0}
OperationResultsTypes={NO_TARGETS=7}
DirectionTypes={NUM_DIRECTION_TYPES=1}
MapLayers={ANY=1}
local visible,owner,occupant,war,stack,skip,permit,reachable=true,1,nil,false,true,false,true,true
local plot={GetIndex=k(865),GetX=k(25),GetY=k(21),GetDistrictType=k(2),IsWater=k(false),
    IsImpassable=k(false),GetOwner=function() assert(visible);return owner end}
Map={GetAdjacentPlot=k(plot)}
Units={GetUnitsInPlotLayerID=function(x)
    if x==26 then return stack and {u,other} or {u} end
    assert(visible)
    return {occupant}
end}
PlayersVisibility={[1]={IsVisible=function(_,x) return x==26 or visible end,IsUnitVisible=k(true)}}
CombatManager={IsAttackChangeWarState=function() return war and {1} or {} end}
UnitManager={CanStartOperation=function(_,op) if op==9 then return skip end;return permit end,
    GetReachableMovement=function() if reachable then return {865} end end}
local scout=dofile(arg[1] or "client/duo_scout.lua")
local function check(expected)
    local a,why=scout(1,u,{},true)
    if expected then
        assert(a and a.kind==expected)
        if expected=="move" then assert(a.params[1]==25 and a.params[2]==21 and a.id==865) end
    else assert(not a and why=="no_order") end
end
check("move")
occupant=civilian;check("move")
occupant=other;check()
occupant={GetOwner=k(0)};check()
occupant=nil;owner=0;check()
owner=1;war=true;check()
war=false;visible=false;check()
visible=true;stack=false;check()
stack=true;permit=false;check()
permit=true;reachable=false;check()
reachable=true;skip=true;check("skip")
-- Turn 79, the second merchant appears in Babylon's capital.
trial.turn=79
GameInfo.Units[3]={Domain="DOMAIN_LAND",FormationClass="FORMATION_CLASS_CIVILIAN",UnitType="UNIT_GREAT_MERCHANT"}
u,other=archer(3604482),archer(2490388)
u.GetUnitType,other.GetUnitType,u.GetMovesRemaining=k(3),k(3),k(4)
local function merchant(guard,departed)
    return scout(1,u,{},nil,nil,departed,guard)
end
local safe=k(true)
u.GetGreatPerson=k({GetIndividual=k(80)})
GameInfo.GreatPersonClasses={merchant={UnitType="UNIT_GREAT_MERCHANT"},scientist={UnitType="UNIT_GREAT_SCIENTIST"}}
GameInfo.GreatPersonIndividuals={[80]={GreatPersonClassType="merchant",ActionRequiresCompletedDistrictType="DISTRICT_COMMERCIAL_HUB"}}
GameInfo.Districts={[1]={DistrictType="DISTRICT_COMMERCIAL_HUB"}}
local hub={GetX=k(27),GetY=k(21),GetOwner=k(1),IsComplete=k(true),IsPillaged=k(false),GetType=k(1)}
Players={[1]={GetDistricts=k({Members=function() return ipairs({hub}) end})}}
assert(merchant(safe).kind=="skip")
skip=false
local action=merchant(safe)
assert(action and action.kind=="move" and action.id==865,"missing merchant move")
assert(not merchant(nil) and not merchant(k(false)) and not merchant(safe,{[865]=true}))
occupant=civilian;assert(not merchant(safe))
occupant=archer(7);assert(merchant(safe).kind=="move")
occupant=nil;visible=false;assert(not merchant(safe))
visible=true;owner=0;assert(not merchant(safe))
owner=1;war=true;assert(not merchant(safe))
war=false;reachable=false;assert(not merchant(safe))
reachable=true;stack=false;assert(not merchant(safe))
stack=true;other.GetUnitType=k(1);assert(not merchant(safe))
other.GetUnitType=k(3)
local calls=0
local changed,why=merchant(function() calls=calls+1;return calls==1 end)
assert(not changed and why=="scout_changed")
DirectionTypes.NUM_DIRECTION_TYPES=2
local east={GetIndex=k(867),GetX=k(27),GetY=k(21),IsWater=k(false),IsImpassable=k(false),GetOwner=k(1)}
Map.GetAdjacentPlot=function(_,_,dir) return dir==0 and plot or east end
UnitManager.GetReachableMovement=k({865,867})
assert(merchant(safe).id==867)
hub.IsPillaged=k(true)
assert(merchant(safe).id==865)
trial.turn=83
GameInfo.Units[4]={Domain="DOMAIN_LAND",FormationClass="FORMATION_CLASS_CIVILIAN",UnitType="UNIT_GREAT_SCIENTIST"}
GameInfo.GreatPersonIndividuals[81]={GreatPersonClassType="scientist"}
u.GetID,u.GetUnitType=k(3932187),k(4)
assert(not merchant(safe)) -- wrong person class
u.GetGreatPerson=k({GetIndividual=k(81)})
assert(not merchant(k(false)))
assert(merchant(safe).id==865)
u.GetUnitType=k(2)
if not arg[1] then
    assert(not merchant(safe))
else
    trial.turn=130
    GameInfo.Units[5]={Domain="DOMAIN_LAND",FormationClass="FORMATION_CLASS_CIVILIAN",UnitType="UNIT_BUILDER"}
    u.GetGreatPerson=k(nil)
    for _,kind in ipairs({5,2}) do
        u.GetUnitType=k(kind)
        assert(not merchant(nil) and not merchant(k(false)))
        assert(merchant(safe) and merchant(safe).kind=="move","civilian needs an exit")
        skip=true;assert(merchant(safe).kind=="skip");skip=false
        stack=false;assert(not merchant(safe));stack=true
        occupant=civilian;assert(not merchant(safe));occupant=nil
        occupant=archer(7);assert(merchant(safe).kind=="move");occupant=nil
        UnitManager.GetReachableMovement=k({})
        assert(not merchant(safe))
        UnitManager.GetReachableMovement=k({865,867})
    end
end
print("unstack ok")
