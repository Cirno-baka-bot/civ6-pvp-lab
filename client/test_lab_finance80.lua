local k=function(x) return function() return x end end
local seat,net,available=1,-20,true
trial={turn=130,seat=1}
gate=function() return available end
local treasury={GetGoldBalance=k(194),GetGoldYield=function() return 100+net end,GetTotalMaintenance=k(100)}
local p={GetTreasury=k(treasury)}
Players={[seat]=p}
local module=dofile("client/lab_finance80.lua")
local slot={key="POLICY_BASTIONS",tag="SLOT_WILDCARD"}
local state={open=0,slots={{key="POLICY_AESTHETICS",tag="SLOT_ECONOMIC"},slot},used={}}
local menu={POLICY_CONSCRIPTION={GovernmentSlotType="SLOT_MILITARY"}}
local function pick() return module.choose(p,state,menu) end
local pos,key,method=pick()
assert(pos==2 and key=="POLICY_CONSCRIPTION" and method=="reserve80")
net=-19
assert(not pick())
net=-20
assert(not module.choose(p,state,{}))
state.used.POLICY_CONSCRIPTION=true
assert(not pick())
state.used.POLICY_CONSCRIPTION=nil
state.open=1
assert(not pick())
state.open=0
slot.tag="SLOT_ECONOMIC"
assert(not pick())
slot.tag="SLOT_MILITARY"
assert(pick()==2)
trial.turn=131
assert(not pick())
trial.turn=130
trial.seat=0
assert(not pick() and not pcall(module.sample,p,"begin"))
trial.seat=1
available=false
assert(not pcall(pick))
print("ok")
