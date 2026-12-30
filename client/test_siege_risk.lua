-- Feed the actual decision routine a legal visible assault, without issuing an order.
local function k(value) return function() return value end end
trial={seat=1,turn=71}
local loss,left=97,100
local hp,wall,hit,breach=200,50,1,1
local u={GetOwner=k(1),GetUnitType=k(1),GetCombat=k(10),GetID=k(393219),GetX=k(8),GetY=k(15),
    GetComponentID=k(1),GetMovesRemaining=k(3),GetAttacksRemaining=k(1),GetMaxDamage=k(100),
    GetDamage=function() return 100-left end,IsEmbarked=k(false),IsReadyToMove=k(true),
    IsDelayedDeath=k(false),GetRangedCombat=k(0),GetBombardCombat=k(0)}
local p={GetUnits=k({Members=function() return ipairs({u}) end}),GetDiplomacy=k({IsAtWarWith=k(true)})}
local target={GetX=k(9),GetY=k(16),GetID=k(65536),GetOwner=k(0),GetDistrictID=k(42)}
GameInfo={Units={{Domain="DOMAIN_LAND",FormationClass="FORMATION_CLASS_LAND_COMBAT"}},
    Districts={{CityCenter=true}}}
GlobalParameters={COMBAT_BASE_DAMAGE=24,COMBAT_MAX_EXTRA_DAMAGE=12}
Map={GetPlotByIndex=k(target),GetPlotDistance=k(1)}
DefenseTypes={DISTRICT_GARRISON=1,DISTRICT_OUTER=2}
PlayersVisibility={[1]={IsVisible=k(true)}}
CityManager={GetCityAt=k(target),GetDistrictAt=k({GetID=k(42),GetOwner=k(0),GetType=k(1),
    GetMaxDamage=function(_,i) return i==1 and 200 or 50 end,
    GetDamage=function(_,i) return i==1 and 200-hp or 50-wall end})}
UnitOperationTypes={MOVE_TO=1,PARAM_X=1,PARAM_Y=2,PARAM_MODIFIERS=3}
UnitOperationMoveModifiers={ATTACK=1}
UnitManager={GetUnit=k(u),GetReachableTargets=k({649}),CanStartOperation=k(true)}
ComponentType={DISTRICT=1}
CombatTypes={MELEE=1}
CombatResultParameters={COMBAT_TYPE=1,ATTACKER=2,DEFENDER=3,ID=4,DAMAGE_TO=5,DEFENSE_DAMAGE_TO=6}
CombatManager={IsAttackChangeWarState=k(false),SimulateAttackInto=function()
    return {1,{[5]=loss},{[4]={type=1,id=42,player=0},[5]=hit,[6]=breach}}
end}
gate=k(true)
if arg[1]=="adjacent" then
    DirectionTypes={NUM_DIRECTION_TYPES=6}
    target.GetIndex=k(649)
    Map.GetAdjacentPlot=function(x,y,d) if d==0 then return target end end
    UnitManager.GetReachableTargets=k({})
end
local campaign=dofile(arg[1]=="adjacent" and arg[2] or "client/duo_campaign.lua")
assert(not campaign.attack(p),"lethal scout assault")
loss,left=85,100
assert(not campaign.attack(p),"high roll can still kill")
loss,left=32,38
assert(not campaign.attack(p),"exactly lethal")
left=39
assert(campaign.attack(p).kind=="assault")
if arg[1]=="matrix" then
    for line in io.lines() do
        local preview,maximum=line:match("^(%d+) (%d+)\r?$")
        assert(preview and maximum,"malformed risk case")
        loss,left=tonumber(preview),tonumber(maximum)
        assert(not campaign.attack(p),line)
    end
end
-- Trial 50, last assault. Preserve the real chance to finish a wall-free city.
loss,left,hp,wall,hit,breach=16,17,2,0,39,5
assert(campaign.attack(p),"missed conquest")
wall=1
assert(not campaign.attack(p),"wall still up")
wall,hp=0,40
assert(not campaign.attack(p),"cannot finish")
hp,left=2,16
assert(not campaign.attack(p),"preview already lethal")
loss,left,hp,wall,hit,breach=32,39,200,50,1,1
GlobalParameters.COMBAT_MAX_EXTRA_DAMAGE=11
local ok,err=pcall(campaign.attack,p)
assert(not ok and err:find("unverified assault parameters",1,true))
GlobalParameters.COMBAT_MAX_EXTRA_DAMAGE=12
if arg[1]=="adjacent" then
    loss,left,hp,wall,hit,breach=12,100,0,0,0,0
    local a,actor=campaign.attack(p)
    assert(a.kind=="assault" and a.id==649 and a.tier==3 and actor==u)
    UnitManager.CanStartOperation=k(false)
    assert(not campaign.attack(p))
    UnitManager.CanStartOperation=k(true)
    CombatManager.IsAttackChangeWarState=k({2})
    assert(not campaign.attack(p))
    CombatManager.IsAttackChangeWarState=k(false)
    local checks=0
    UnitManager.CanStartOperation=function() checks=checks+1;return checks==1 end
    local ok,why=pcall(campaign.attack,p)
    assert(not ok and why:find("stale preview",1,true))
    UnitManager.CanStartOperation=k(true)
end
PlayersVisibility[1].IsVisible=k(false)
CityManager.GetCityAt=function() error("hidden city") end
assert(not campaign.attack(p))
print("siege ok")
