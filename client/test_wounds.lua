-- Synthetic engine responses. No orders; the real forecast must still be observed.
local function k(x) return function() return x end end
local function unit(id,hp)
    return {GetOwner=k(id),GetDamage=k(100-hp),GetCombat=k(14),GetRangedCombat=k(0),
        GetComponentID=k(id),GetID=k(id),GetUnitType=k(1),GetX=k(id),GetY=k(0),
        GetBombardCombat=k(0),GetMaxDamage=k(100),IsEmbarked=k(false),IsDelayedDeath=k(false),
        GetMovesRemaining=k(3),GetAttacksRemaining=k(1)}
end
local source,target=unit(0,72),unit(1,100)
GameInfo={Units={{Domain="DOMAIN_LAND",FormationClass="FORMATION_CLASS_LAND_COMBAT"}}}
Game={GetLocalPlayer=k(0),GetCurrentGameTurn=k(23)}
UI={IsGameCoreBusy=k(false),IsProcessingMessages=k(false)}
Players={[0]={GetDiplomacy=k({IsAtWarWith=k(true)})}}
PlayersVisibility={[0]={IsVisible=k(true),IsUnitVisible=k(true)}}
Map={GetPlotByIndex=k({GetX=k(1),GetY=k(0),GetDistrictType=k(-1)}),GetPlotDistance=k(1)}
MapLayers={ANY=0}
Units={GetUnitsInPlotLayerID=k({target})}
CombatTypes={MELEE=1,RANGED=2}
CombatResultParameters={COMBAT_TYPE=1,ATTACKER=2,DEFENDER=3,COMBAT_STRENGTH=1,STRENGTH_MODIFIER=2,
    DAMAGE_TO=3,PREVIEW_TEXT_HEALTH=4}
local preview={1,{14,-3,23,{"wound"}},{5,0,38}}
CombatManager={SimulateAttackVersus=k(preview),IsAttackChangeWarState=k({})}
local function attack() return strike.compare(0,23,source,{1},1) end
local r=assert(attack())
assert(r.delta==1594/256 and r.kill==0 and r.loss==0)
preview[2][3]=22
assert(not attack())
preview[2][3]=23
preview[2][4]=nil
assert(not attack())
preview[2][4]={"wound"}
preview[3][3]=37
assert(not attack())
preview[3][3]=38
PlayersVisibility[0].IsUnitVisible=k(false)
assert(not attack())
PlayersVisibility[0].IsUnitVisible=k(true)
source.GetDamage=k(79)
target.GetDamage=k(42)
preview[2]={14,-8,24,{"wound"}}
preview[3]={5,-4,37,{"wound"}}
local fatal=assert(attack())
assert(fatal.delta==1354/256 and fatal.loss>0 and fatal.kill==0 and fatal.score<0)
preview[2][3]=21
assert(attack().loss==fatal.loss)
preview[2][3]=22
assert(not attack())
-- T32 fixture: prediction confirmed by local-36a MeleeCheck before PAIR5 event 1737.
source.GetDamage=k(33)
target.GetDamage=k(63)
preview[2]={20,-3,15,{"wound"}}
preview[3]={5,-6,61,{"wound"}}
local low=assert(attack())
assert(low.delta==4610/256 and low.kill==4294967296 and low.loss==0)
preview[3][3]=37
assert(attack().kill==low.kill)
preview[3][3]=60
assert(not attack())
preview[3][3]=61
preview[3][4]=nil
assert(not attack())
preview[3]={0,0,61,{"wound"}}
assert(not attack())
-- T47: 39 versus 13. Check both raw predictions and reverse the matchup.
source.GetDamage=k(0)
target.GetDamage=k(0)
preview[2]={39,0,11}
preview[3]={13,0,83}
local wide=assert(attack())
assert(wide.delta==26 and wide.kill==0 and wide.loss==0)
preview[3][3]=82
assert(not attack())
preview[3][3]=83
preview[2],preview[3]=preview[3],preview[2]
assert(attack().delta==-26)
preview[2]={53,0,6}
preview[3]={13,0,100}
assert(attack().kill==4294967296)
preview[3][3]=143
assert(not attack())
preview[2][1]=54
preview[3][3]=100
assert(not attack())
-- T47 second seat: scout versus horseman. Incoming damage is capped at
-- maximum health even though current health is only 28.
source.GetDamage=k(72)
target.GetDamage=k(13)
preview[2]={10,-7,100,{"wound"}}
preview[3]={36,5,7,{"wound"}}
local scout=assert(attack())
assert(scout.delta*256==-9702 and scout.loss==4294967296 and scout.kill==0)
preview[2][3]=131
assert(not attack())
preview[2][3]=99
assert(not attack())
-- T51: only the surviving warrior's preview changes, from 47 to 45.
source.GetDamage=k(99)
target.GetDamage=k(54)
preview[2]={36,-10,19,{"wound"}}
preview[3]={20,-5,45,{"wound"}}
local horse=assert(attack())
assert(horse.delta*256==2946 and horse.loss==4294967296 and horse.kill==0)
preview[3][3]=46
assert(not attack())
preview[3][3]=45
preview[2][3]=18
assert(not attack())
preview[2][3]=19
source.GetDamage=k(54)
target.GetDamage=k(99)
preview[2],preview[3]=preview[3],preview[2]
local warrior=assert(attack())
assert(warrior.delta*256==-2946 and warrior.kill==4294967296 and warrior.loss==0)
-- Equal overkill leaves the attacking unit on one HP.
assert(strike.contact(20,20,0,19,30,30,30))
assert(not strike.contact(20,20,0,30,19,30,30))
print("melee passed")
source.GetDamage=k(0)
source.IsReadyToMove=k(true)
source.GetRangedCombat=k(15)
target.GetDamage=k(46)
preview={2,{15,0,0},{5,-7,57,{"wound"}}}
CombatManager.SimulateAttackVersus=k(preview)
Players[0].GetUnits=k({Members=function() return ipairs({source}) end})
UnitOperationTypes={RANGE_ATTACK=9,PARAM_X=1,PARAM_Y=2}
UnitOperationResults={PLOTS=1,MODIFIERS=2,MODIFIER_IS_TARGET=4}
UnitManager={GetUnit=k(source),GetOperationTargets=k({{1},{4}}),CanStartOperation=k(true)}
local shot=assert(volley.choose(0,23))
assert(shot.delta==4242/256 and shot.p*65536==38229)
source.GetAttacksRemaining=k(0)
target.GetDamage=k(92)
local ok,effect=volley.observe(0,shot)
assert(ok and effect=="hp_8")
target.GetDamage=k(93)
assert(volley.observe(0,shot)==nil)
Units.GetUnitsInPlotLayerID=k({})
ok,effect=volley.observe(0,shot)
assert(ok and effect=="vacant")
source.GetAttacksRemaining=k(1)
target.GetDamage=k(46)
Units.GetUnitsInPlotLayerID=k({target})
preview[3][3]=56
assert(not volley.choose(0,23))
preview[3][3]=57
preview[3][4]=nil
assert(not volley.choose(0,23))
print("ranged passed")
target.GetDamage=k(0)
preview[2]={39,0,0}
preview[3]={13,0,83}
local strong=assert(volley.choose(0,23))
assert(strong.delta==26 and strong.method=="single" and strong.p==0)
source.GetAttacksRemaining=k(0)
target.GetDamage=k(91)
local fired,result=volley.observe(0,strong)
assert(fired and result=="hp_9")
target.GetDamage=k(90)
assert(volley.observe(0,strong)==nil)
source.GetAttacksRemaining=k(1)
preview[2]={15,0,0}
target.GetDamage=k(75)
preview[3]={13,-8,25,{"wound"}}
local saved,diagnostic=print,nil
print=function(line) diagnostic=line end
local refused,reason=volley.choose(0,23)
print=saved
assert(not refused and reason=="bounds")
assert(diagnostic=="RangedBounds|23|0|0|1|100|25|15|5|0|1|25","missing bounds evidence")
for _,q in ipairs({2432,2688}) do
    preview[3][3]=q==2432 and 43 or 45
    local resolved=assert(volley.choose(0,23))
    assert(resolved.delta*256==q)
end
-- Recorded strength and health in trial 57. Both previews saturate at 100.
preview[2]={42,3,0}
preview[3]={15,-4,100,{"wound"}}
local guaranteed=assert(volley.choose(0,23))
assert(guaranteed.method=="single" and guaranteed.delta*256==8576 and guaranteed.p==1)
assert(guaranteed.upper==8832 and guaranteed.effective==25)
source.GetAttacksRemaining=k(0)
Units.GetUnitsInPlotLayerID=k({})
local acknowledged,vacant=volley.observe(0,guaranteed)
assert(acknowledged and vacant=="vacant")
Units.GetUnitsInPlotLayerID=k({target})
target.GetDamage=k(76)
assert(volley.observe(0,guaranteed)==nil)
source.GetAttacksRemaining=k(1)
target.GetDamage=k(75)
preview[3][3]=99
assert(not volley.choose(0,23))
local output,count=print,0
print=function() end
source.GetRangedCombat=k(0)
for line in io.lines() do
    local data={}
    for n in line:gmatch("%-?%d+") do data[#data+1]=tonumber(n) end
    local a,b,ap,bp,q,taken,dealt,kill,loss=table.unpack(data)
    source.GetDamage=k(100-a)
    target.GetDamage=k(100-b)
    preview={1,{14,ap-14,taken,a<100 and {"wound"} or nil},{17,bp-17,dealt,b<100 and {"wound"} or nil}}
    CombatManager.SimulateAttackVersus=k(preview)
    local choice=assert(attack(),line)
    assert(choice.delta*256==q and choice.kill==kill and choice.loss==loss,line)
    count=count+1
end
output(count.." cases")
