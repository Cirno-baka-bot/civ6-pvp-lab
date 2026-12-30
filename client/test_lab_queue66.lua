local sample=dofile("client/lab_queue66.lua")
local function k(v) return function() return v end end
trial={seat=0,turn=173}
local q={GetSize=k(1),GetCurrentProductionTypeHash=k(0),GetPreviousProductionTypeHash=k(2),
    GetAt=function(_,i) assert(i==0);return {Directive=4,UnitType=17} end}
local c={GetOwner=k(0),GetBuildQueue=k(q),GetID=k(17),GetX=k(23),GetY=k(20),
    GetCulturalIdentity=k({GetLoyalty=k(12),GetLoyaltyPerTurn=k(-5)}),GetAssignedGovernor=k(nil)}
local p={GetCities=k({Members=function() return ipairs({c}) end})}
Players={[0]=p}
Game={GetLocalPlayer=k(0)}
NotificationManager={GetFirstEndTurnBlocking=k(-1)}
gate=k(true)
assert(not sample(p,1))
q.GetSize=k(0);q.GetAt=k(nil);assert(sample(p,2))
q.GetCurrentProductionTypeHash=k(5);assert(not sample(p,3))
q.GetSize=k(1);assert(sample(p,4))
c.GetOwner=k(1);c.GetBuildQueue=function() error("foreign city") end
assert(not sample(p,5))
print("queue checks ok")
