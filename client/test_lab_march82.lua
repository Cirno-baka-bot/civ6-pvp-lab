local me,owner=1,1
trial={turn=142,seat=1}
Game={GetLocalPlayer=function() return me end}
local row={UnitType="UNIT_BOMBARD",PromotionClass="PROMOTION_CLASS_SIEGE"}
GameInfo={Units={[1]=row}}
local u={GetOwner=function() return owner end,GetPlotId=function() return 785 end,
         GetID=function() return 23 end,GetUnitType=function() return 1 end}
local history={[825]=1}
function risk(id) return history[id] or 0 end
local allow=dofile("client/lab_march82.lua")
enabled=false
assert(allow(u,825,825,1))
enabled=true
assert(not allow(u,825,825,1))
assert(not allow(u,825,960,3))
assert(allow(u,784,784,1))
history[785]=2
assert(allow(u,825,825,1))
history[785]=nil
row.PromotionClass="PROMOTION_CLASS_MELEE"
assert(allow(u,825,825,1))
row.PromotionClass="PROMOTION_CLASS_RANGED"
assert(not allow(u,825,825,1))
owner=0
assert(not pcall(allow,u,825,825,1))
owner=1
me=0
assert(not pcall(allow,u,825,825,1))
print("ok")
