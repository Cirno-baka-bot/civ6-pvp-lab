-- Run the generated UI file under simulated game calls.
local source=assert(arg[1])
local current,visible,busy,change,war,preview,dialog=0,true,false,false,true,30,true
local tick,log
local function constant(x) return function() return x end end
local function rows(values)
    return setmetatable(values,{__call=function()
        local i=0
        return function() i=i+1; return values[i] end
    end})
end
local function collection(items) return {Members=function() return ipairs(items) end} end
local function unit(id,owner,kind,x)
    return {GetID=constant(id),GetOwner=constant(owner),GetUnitType=constant(kind),GetX=constant(x),
            GetY=constant(0),GetComponentID=constant(id),GetMaxDamage=constant(100),GetDamage=constant(0),
            IsEmbarked=constant(false),IsDelayedDeath=constant(false),HasMovedIntoZOC=constant(false),
            GetCombat=constant(20),GetRangedCombat=constant(0),GetBombardCombat=constant(0),
            GetMovesRemaining=constant(2),GetAttacksRemaining=constant(1)}
end
local settler,warrior,enemy=unit(1,0,1,0),unit(2,0,2,1),unit(3,1,2,2)
local city={GetID=constant(4),GetOwner=constant(0),
            GetBuildQueue=constant({GetCurrentProductionTypeHash=constant(12),CanProduce=constant(true)})}
local t={HasTech=constant(false),GetResearchingTech=constant(4),CanResearch=constant(true),GetResearchProgress=constant(5),
         GetResearchCost=constant(20),GetResearchQueue=constant({4})}
local c={HasCivic=constant(false),GetProgressingCivic=constant(-1),CanProgress=constant(true),GetCulturalProgress=constant(0),
         GetCultureCost=constant(10),GetCivicQueue=constant({})}
local p={GetTechs=constant(t),GetCulture=constant(c),IsTurnActive=constant(true),IsAlive=constant(true),
         IsTurnActiveComplete=constant(true),GetCities=constant(collection({city})),
         GetUnits=constant(collection({settler,warrior})),
         GetDiplomacy=constant({IsAtWarWith=function() return war end})}
Players={[0]=p,[1]={IsTurnActive=constant(false)}}
Game={GetLocalPlayer=function() return current end, GetCurrentGameTurn=constant(3)}
GameConfiguration={IsHotseat=constant(true),GetHumanPlayerIDs=constant({0,1})}
PlayerManager={GetAliveMajorIDs=constant({1,0})}
UI={IsGameCoreBusy=function() return busy end, IsProcessingMessages=constant(false)}
GameInfo={Units=rows({{Hash=1,UnitType="UNIT_SETTLER"},
    {Hash=2,UnitType="UNIT_WARRIOR",Domain="DOMAIN_LAND",FormationClass="FORMATION_CLASS_LAND_COMBAT"}}),
    Moments={MOMENT_PLAYER_MET_ALL_MAJORS={EraScore=15},MOMENT_PLAYER_MET_ALL_MAJORS_FIRST_IN_WORLD={EraScore=15}},
    ModifierArguments=rows({{ModifierId="TRAIT_EXTRALIGHTCAVALRY",Name="Amount",Value="0"},
                            {ModifierId="TRAIT_EXTRASAKAHORSEARCHER",Name="Amount",Value="0"}}),
    Technologies=rows({{Index=4,TechnologyType="TECH_MINING"}}),
    Civics=rows({{Index=0,CivicType="CIVIC_CODE_OF_LAWS"}})}
GameInfo.Units.UNIT_SWORDSMAN={Combat=36}
PlayersVisibility={[0]={IsVisible=constant(true),IsUnitVisible=function() return visible end}}
UnitOperationResults={PLOTS=1,MODIFIERS=2,MODIFIER_IS_TARGET=3}
UnitOperationTypes={RANGE_ATTACK=1,FOUND_CITY=2}
OperationResultsTypes={ALL=1}
MilitaryFormationTypes={STANDARD_MILITARY_FORMATION=1}
UnitManager={GetUnit=function(_,id) return id==1 and settler or warrior end,
    GetReachableMovement=constant({}),GetReachableTargets=function(u) return u==warrior and {2} or {} end,
    GetOperationTargets=constant({}), CanStartOperation=function(u,op)
        assert(u==settler and op==2)
        return true,dialog and {feature=2} or {}
    end}
CityManager={GetCity=constant(city)}
Map={GetPlotByIndex=constant({GetX=constant(2),GetY=constant(0),GetDistrictType=constant(-1)}),
     GetPlotDistance=constant(1)}
MapLayers={ANY=1}
Units={GetUnitsInPlotLayerID=constant({enemy})}
CombatResultParameters={COMBAT_TYPE=1,ATTACKER=2,DEFENDER=3,COMBAT_STRENGTH=1,STRENGTH_MODIFIER=2,DAMAGE_TO=3}
CombatTypes={MELEE=1}
local calls=0
CombatManager={SimulateAttackVersus=function(a,b)
    calls=calls+1; assert(a==2 and b==3)
    if change then current=1 end
    return {1,{20,0,preview},{20,0,30}}
end}
ContextPtr={SetUpdate=function(_,fn) tick=fn end}
local output=print
print=function(value) assert(not log); log=value end
local function sample()
    tick,log=nil,nil
    dofile(source)
    tick(1); tick(1)
    return log
end
local result=sample()
output(result)
for _,value in ipairs({"snapshot|3|0","T:TECH_MINING:1:1:5:20","V:CIVIC_CODE_OF_LAWS:0:1:0:10",
                       "F:1:confirm","C:4:12:UNIT_SETTLER,UNIT_WARRIOR","M:2:2:2:0:0"}) do
    assert(result:find(value,1,true),result)
end
dialog=false; visible=false
assert(sample():find("F:1:ready") and not log:find("M:") and calls==1)
visible=true; war=false
assert(not sample():find("M:") and calls==1)
war=true; change=true
assert(sample()=="STRIKE1|refuse|stale")
change=false; current=0; preview=28
assert(sample()=="STRIKE1|refuse|preview")
preview=30; GameInfo.ModifierArguments[1].Value="1"
assert(sample()=="STRIKE1|refuse|rules")
GameInfo.ModifierArguments[1].Value="0"; busy=true
assert(not sample()); tick(60); assert(log=="STRIKE1|timeout")
busy=false; Players[1].IsTurnActive=constant(true)
assert(sample()=="STRIKE1|refuse|overlap")
GameConfiguration.IsHotseat=constant(false); tick=nil
dofile(source); assert(not tick)
output("StrikeCheck fixtures OK")
