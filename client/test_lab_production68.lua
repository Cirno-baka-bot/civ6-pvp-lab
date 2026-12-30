local inspect=dofile("client/lab_production68.lua")
local function k(x) return function() return x end end
trial={turn=173,seat=0}
Game={GetLocalPlayer=k(0)}
gate=k(true)
EndTurnBlockingTypes={ENDTURN_BLOCKING_PRODUCTION=55}
CityProductionDirectives={CONSTRUCT=1}
local note={GetPlayerID=k(0),GetTypeName=k("PRODUCTION"),IsLocationValid=k(true),
    GetLocation=function() return 9,16 end,IsTargetValid=k(false)}
NotificationManager={FindEndTurnBlocking=k(note),GetFirstEndTurnBlocking=k(55)}
local row={Index=3,Hash=-77,BuildingType="BUILDING_GRANARY"}
GameInfo={Buildings={[3]=row,BUILDING_GRANARY=row}}
local q={GetSize=k(1),GetAt=k({Directive=1,BuildingType=3}),GetCurrentProductionTypeHash=k(0),
    GetPreviousProductionTypeHash=k(0),GetBuildingProgress=k(0),GetBuildingCost=k(32),CanProduce=k(false)}
local c={GetID=k(15),GetX=k(23),GetY=k(20),GetOwner=k(0),GetBuildQueue=k(q),
    GetBuildings=k({HasBuilding=k(true),IsPillaged=k(false)}),
    GetCulturalIdentity=k({GetLoyalty=k(8),GetLoyaltyPerTurn=k(-20)})}
local p={GetCities=k({Members=function() return ipairs({c}) end})}
Players={[0]=p}
assert(inspect(p,1))
q.GetAt=k(nil);q.GetSize=k(0);NotificationManager.FindEndTurnBlocking=k(nil)
assert(inspect(p,2))
c.GetOwner=k(1);c.GetBuildQueue=function() error("foreign production") end
assert(not inspect(p,3))
Game.GetLocalPlayer=k(1)
NotificationManager.FindEndTurnBlocking=function() error("foreign notification") end
assert(not inspect(p,4))
print("production probe ok")
