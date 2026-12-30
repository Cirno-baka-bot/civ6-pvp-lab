-- All six neighbours are occupied. Only the merchant on the quarry can leave.
local function k(x) return function() return x end end
local function unit(id,kind,x,y)
    return {GetID=k(id),GetUnitType=k(kind),GetX=k(x),GetY=k(y),GetOwner=k(1),GetComponentID=k(id),
        GetMovesRemaining=k(2),IsDelayedDeath=k(false),IsReadyToMove=k(true),
        IsEmbarked=k(false),HasMovedIntoZOC=k(false),GetGreatPerson=k({GetIndividual=k(1)})}
end
local function plot(x,y,d)
    return {GetX=k(x),GetY=k(y),GetIndex=k(x+40*y),GetDistrictType=k(d),GetOwner=k(1),
        IsWater=k(false),IsImpassable=k(false)}
end
local settler=unit(11,1,26,21)
local tiles={plot(27,22,-1),plot(27,21,1),plot(27,20,2),plot(26,20,-1),plot(25,21,3),plot(26,22,-1)}
local dest=plot(26,19,-1)
local occupants={[866]={settler}}
for i,t in ipairs(tiles) do occupants[t:GetIndex()]={unit(20+i,2,t:GetX(),t:GetY())} end
local merchant=occupants[826][1]
local team={settler,merchant}
local p={GetUnits=k({Members=function() return ipairs(team) end})}
local view={all={plot(26,21,0)}}
local fog,unsafe,permit,war=false,false,true,false
MilitaryFormationTypes={STANDARD_MILITARY_FORMATION=0}
trial={seat=1,turn=130}
GameInfo={Units={{UnitType="UNIT_SETTLER",Domain="DOMAIN_LAND",FormationClass="FORMATION_CLASS_CIVILIAN"},
    {UnitType="UNIT_GREAT_MERCHANT",Domain="DOMAIN_LAND",FormationClass="FORMATION_CLASS_CIVILIAN"}},
    UnitOperations={UNITOPERATION_SKIP_TURN={Hash=9}},
    GreatPersonIndividuals={{GreatPersonClassType=1}},GreatPersonClasses={{UnitType="UNIT_GREAT_MERCHANT"}}}
DirectionTypes={NUM_DIRECTION_TYPES=6}
Map={GetAdjacentPlot=function(x,y,d)
    if x==26 and y==21 then return tiles[d+1] end
    if x==26 and y==20 and d==0 then return dest end
end,GetPlotDistance=function(x,y,a,b) return math.max(math.abs(x-a),math.abs(y-b)) end}
MapLayers={ANY=0}
PlayersVisibility={[1]={IsVisible=function(_,x,y) return not fog or y~=19 end,IsUnitVisible=k(true)}}
Units={GetUnitsInPlotLayerID=function(x,y) assert(not fog or y~=19);return occupants[x+40*y] or {} end}
UnitOperationTypes={MOVE_TO=5,PARAM_X=1,PARAM_Y=2,PARAM_MODIFIERS=3,FOUND_CITY=10}
UnitOperationMoveModifiers={NONE=0}
OperationResultsTypes={NO_TARGETS=7,ALL=8}
CombatManager={IsAttackChangeWarState=function() return war and {1} or {} end}
UnitManager={GetReachableMovement=function(u) return u==merchant and {786} or {826} end,
    CanStartOperation=function(_,op) return op==5 and permit end}
local scout
scout,allowed=dofile("client/duo_scout.lua")
empire=dofile("client/duo_empire.lua")
assert(not empire.colonize(settler,view,{}))
local a,why=scout(1,settler,{},nil,nil,nil,empire.safe)
assert(not a and why=="no_order")
if arg[1]=="baseline" then print("reproduced no_order");return end
local plan=dofile(arg[1] or "client/lab_clear_exit.lua")
local function choose(done)
    return plan(p,view,done or {})
end
local prior=empire.safe
empire.safe=function(x,y) return not unsafe and prior(x,y) end
local action,actor,blocked=choose()
assert(actor==merchant and blocked==11 and action.id==786 and action.params[2]==19)
assert(not choose({[11]=true}))
fog=true;assert(not choose());fog=false
unsafe=true;assert(not choose());unsafe=false
war=true;assert(not choose());war=false
permit=false;assert(not choose());permit=true
occupants[786]={settler};assert(not choose());occupants[786]=nil
merchant.GetOwner=k(0);assert(not choose());merchant.GetOwner=k(1)
merchant.IsReadyToMove=k(false);assert(not choose());merchant.IsReadyToMove=k(true)
occupants[826]=nil
assert(empire.colonize(settler,view,{}).id==826)
assert(not choose())
-- A builder completed while the settler was still in the capital.
-- The sole free exit would immediately be occupied by the first civilian.
occupants[826]={merchant}
occupants[907]=nil
GameInfo.Units[3]={UnitType="UNIT_BUILDER",Domain="DOMAIN_LAND",FormationClass="FORMATION_CLASS_CIVILIAN"}
local builder=unit(12,3,26,21)
team[3]=builder
occupants[866]={settler,builder}
UnitManager.GetReachableMovement=function(u) return u==merchant and {786} or {826,907} end
local second,helper,uid=choose({[11]=true})
assert(second and second.id==786 and helper==merchant and uid==12,"second civilian lacks an exit")
occupants[826]=nil
assert(not choose())
if arg[1] then
    -- Two already free tiles for two civilians. A newly recruited person
    -- changes demand and must trigger a fresh assessment of the ring.
    local gp=unit(13,2,26,21)
    team[4]=gp
    occupants[866]={settler,builder,gp}
    local additional,caller,unitID=choose({[11]=true,[12]=true})
    assert(not additional) -- no helper left
    occupants[826]={merchant}
    additional,caller,unitID=choose({[11]=true,[12]=true})
    assert(additional and caller==merchant and unitID==13)
    merchant.GetMovesRemaining=k(0)
    assert(not choose())
end
print("exit clear")
