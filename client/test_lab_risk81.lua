local seat,hp,plot,skip=0,0,5,true
trial={seat=0,turn=1}
warning={true,true,true}
Game={GetLocalPlayer=function() return seat end}
OperationResultsTypes={NO_TARGETS=0}
UnitManager={CanStartOperation=function() return skip end}
local row={UnitType="UNIT_BOMBARD",PromotionClass="PROMOTION_CLASS_SIEGE",Domain="DOMAIN_LAND",
    FormationClass="FORMATION_CLASS_LAND_COMBAT"}
GameInfo={Units={[0]=row},UnitOperations={UNITOPERATION_SKIP_TURN={Hash=1}}}
local function zero() return 0 end
local function no() return false end
local u={GetOwner=function() return seat end,GetUnitType=zero,IsDelayedDeath=no,IsEmbarked=no,
         GetID=function() return 2 end,GetPlotId=function() return plot end,GetDamage=function() return hp end,
         GetMaxDamage=function() return 100 end}
local function units() return {Members=function() return ipairs({u}) end} end
Players={[0]={GetUnits=units},[1]={GetUnits=units}}
local m=dofile("client/lab_risk81.lua")
local a,b={id=5,score=2},{id=6,score=1}
local function pick() return m.choose(u,row,nil,nil,{a,b},a) end
m.sample(true)
assert(pick()==a)
m.sample(false)
assert(not pcall(pick))
trial.turn=2
hp=60
m.sample(true)
plot=4
assert(pick()==b and m.choose(u,row,true,nil,{a,b},a)==a)
assert(not m.choose(u,row,nil,nil,{a},a))
skip=false
assert(m.choose(u,row,nil,nil,{a},a)==a)
seat=1
assert(not pcall(pick))
trial.seat=1
m.sample(true)
assert(pick()==a)
seat,trial.seat=0,0
for t=3,10 do
    m.sample(false)
    trial.turn=t
    m.sample(true)
    assert(pick()==(t<=9 and b or a))
end
print("ok")
