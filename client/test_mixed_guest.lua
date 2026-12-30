-- Fixture for the actual embedded selector and directUnit submission.
local function k(x) return function() return x end end
local function unit(id,owner,kind)
    return {GetID=k(id),GetOwner=k(owner),GetUnitType=k(kind),GetX=k(id),GetY=k(0),
        GetDamage=k(0),GetCombat=k(15),GetRangedCombat=k(25),GetBombardCombat=k(0),
        GetComponentID=k(id),GetMaxDamage=k(100),IsEmbarked=k(false),IsDelayedDeath=k(false),
        IsReadyToMove=k(true),GetMovesRemaining=k(1),GetAttacksRemaining=k(1)}
end
GameInfo={Units={}}
for i,name in ipairs({"UNIT_ARCHER","UNIT_CROSSBOWMAN","UNIT_MAN_AT_ARMS"}) do
    GameInfo.Units[i]={UnitType=name,Domain="DOMAIN_LAND",FormationClass="FORMATION_CLASS_LAND_COMBAT"}
end
local shooters={unit(1,0,1),unit(2,0,1)}
local targets={[3]=unit(91,1,2),[4]=unit(92,1,3)}
Game={GetLocalPlayer=k(0),GetCurrentGameTurn=k(64)}
UI={IsGameCoreBusy=k(false),IsProcessingMessages=k(false)}
Players={[0]={GetDiplomacy=k({IsAtWarWith=k(true)}),
    GetUnits=k({Members=function() return ipairs(shooters) end})}}
PlayersVisibility={[0]={IsVisible=function(_,x) return x~=5 end,IsUnitVisible=k(true)}}
Map={GetPlotByIndex=function(id) return {GetX=k(id),GetY=k(0),GetDistrictType=k(-1)} end}
MapLayers={ANY=0}
Units={GetUnitsInPlotLayerID=function(x) assert(x~=5,"fog");return {assert(targets[x])} end}
CombatTypes={RANGED=2}
CombatResultParameters={COMBAT_TYPE=1,ATTACKER=2,DEFENDER=3,COMBAT_STRENGTH=1,
    STRENGTH_MODIFIER=2,DAMAGE_TO=3,PREVIEW_TEXT_HEALTH=4}
CombatManager={IsAttackChangeWarState=k({}),SimulateAttackVersus=function(_,target)
    return {2,{25,0,0},target==91 and {32,0,23} or {45,0,14}}
end}
UnitOperationTypes={RANGE_ATTACK=9,PARAM_X=1,PARAM_Y=2}
UnitOperationResults={PLOTS=1,MODIFIERS=2,MODIFIER_IS_TARGET=4}
local scans,stale,orders=0,true,0
UnitManager={GetUnit=function(seat,id) assert(seat==0);return shooters[id] end,
    CanStartOperation=k(true),GetOperationTargets=function(u)
        if u==shooters[2] then return {{3},{4}} end
        scans=scans+1
        if stale and scans==2 then return {{3},{4}} end
        return {{4,3,5,3},{4,4,4,4}}
    end,
    RequestOperation=function(u,op,args)
        assert(u==shooters[2] and op==9 and args[1]==3)
        orders=orders+1
    end}
local shot,why=volley.choose(0,64)
assert(not shot and why=="changed" and orders==0)
stale=false
local chosen,err,u=volley.choose(0,64)
assert(chosen and not err and chosen.options.used==1 and #chosen.options==3)
assert(chosen.options.previous==1 and chosen.options.aim==91)
assert(chosen.unit==2 and chosen.target==91)
directUnit(u,chosen)
assert(orders==1)
