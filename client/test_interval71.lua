GameInfo.Units[1].UnitType="UNIT_FIELD_CANNON"
source.GetRangedCombat=k(60)
target.GetDamage=k(25)
preview[2]={60,0,0}
preview[3]={75,-2,18,{"wound"}}
local shot=assert(volley.choose(0,23))
assert(shot.delta*256==-3456 and shot.upper==-3200 and shot.p==0 and shot.method=="single")
assert(shot.rolls[1]==14 and shot.highRolls[1]==15)
source.GetAttacksRemaining=k(0)
for _,hit in ipairs({14,18,21}) do
    target.GetDamage=k(25+hit)
    local confirmed,effect=volley.observe(0,shot)
    assert(confirmed and effect=="hp_"..(75-hit))
end
target.GetDamage=k(47)
assert(volley.observe(0,shot)==nil)
source.GetAttacksRemaining=k(1)
target.GetDamage=k(25)
preview[3][3]=19
assert(not volley.choose(0,23))
preview[3][3]=18
local second=unit(1,100)
second.GetID=k(2)
second.GetComponentID=k(2)
Map.GetPlotByIndex=function(id) return {GetX=k(id),GetY=k(0),GetDistrictType=k(-1)} end
Units.GetUnitsInPlotLayerID=function(x) return x==1 and {target} or {second} end
UnitManager.GetOperationTargets=k({{1,2},{4,4}})
CombatManager.SimulateAttackVersus=function(_,id)
    if id==1 then return preview end
    return {2,{60,0,0},{70,0,20}}
end
local pick=assert(volley.choose(0,23))
assert(pick.target==2 and pick.method=="single" and pick.p==0 and pick.effective>shot.effective)
print("two previews ok")
