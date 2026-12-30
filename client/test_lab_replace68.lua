local function k(v) return function() return v end end
trial={turn=173,seat=0}
Game={GetLocalPlayer=k(0)}
gate=k(true)
CityProductionDirectives={CONSTRUCT=1}
MilitaryFormationTypes={STANDARD_MILITARY_FORMATION=0}
PlayerComponentTypes={CITY=2}
EndTurnBlockingTypes={ENDTURN_BLOCKING_PRODUCTION=55}
local note={GetPlayerID=k(0),GetTypeName=k("NOTIFICATION_CHOOSE_CITY_PRODUCTION"),IsTargetValid=k(true),
    GetTarget=function() return 0,15,2 end}
NotificationManager={GetFirstEndTurnBlocking=k(55),FindEndTurnBlocking=k(note)}
local granary={Index=3,Hash=-77,BuildingType="BUILDING_GRANARY"}
local nextJob={Index=4,Hash=-89,BuildingType="BUILDING_LIBRARY"}
GameInfo={Buildings={[3]=granary,[4]=nextJob},
          Units=function() return function() end end}
setmetatable(GameInfo.Buildings,{__call=function() return function(_,last)
    if not last then return nextJob end
end end})
local q={GetSize=k(1),GetAt=k({Directive=1,BuildingType=3}),GetCurrentProductionTypeHash=k(0),
    GetPreviousProductionTypeHash=k(0),GetBuildingProgress=k(34),GetBuildingCost=k(32),
    CanProduce=function(_,hash) return hash==-89 end,GetTurnsLeft=k(4)}
local city={GetOwner=k(0),GetID=k(15),GetX=k(23),GetY=k(20),GetBuildQueue=k(q),
    GetBuildings=k({HasBuilding=k(true),IsPillaged=k(false)})}
local p={GetCities=k({Members=function() return ipairs({city}) end}),
    GetUnits=k({Members=function() return ipairs({}) end})}
Players={[0]=p}
local heads={}
local empire=dofile(arg[1])
local view=assert(empire.read(p,{[15]={x=23,y=20}},heads))
local action=assert(empire.choose(p,view))
assert(action.completed==-77 and action.hash==-89)
CityOperationTypes={BUILD=10,PARAM_BUILDING_TYPE=11,PARAM_INSERT_MODE=12,VALUE_REPLACE_AT=13,
    PARAM_QUEUE_DESTINATION_LOCATION=14,VALUE_APPEND=15}
local issued=0
CityManager={RequestOperation=function(c,op,args)
    assert(c==city and op==10 and args[11]==-89 and args[12]==13 and args[14]==0)
    issued=issued+1
end}
finish=function(why) return why end
log=function() end
local function stale(obj,key,wrong)
    local old=obj[key]
    obj[key]=wrong
    assert(not empire.choose(p,view))
    assert(empire.sendBuild(p,view,heads,action)=="refuse|production_changed")
    assert(issued==0 and not pending and heads[15])
    obj[key]=old
end
stale(note,"GetTarget",function() return 0,16,2 end)
stale(note,"GetTarget",function() return 1,15,2 end)
stale(note,"GetTarget",function() return 0,15,1 end)
stale(note,"GetPlayerID",k(1))
stale(note,"IsTargetValid",k(false))
stale(note,"GetTypeName",k("OTHER"))
stale(NotificationManager,"GetFirstEndTurnBlocking",k(10))
stale(NotificationManager,"FindEndTurnBlocking",k(nil))
stale(q,"GetSize",k(2))
stale(q,"GetBuildingProgress",k(0))
if arg[2]=="stalled" then
    YieldTypes={PRODUCTION=3}
    city.GetYield=k(0)
    q.GetTurnsLeft=k(-1)
    q.GetBuildingProgress=function(_,index) return index==3 and 34 or 1 end
    local paused=assert(empire.choose(p,view))
    assert(paused.turns==-1 and paused.hash==-89 and paused.remaining==31)
    stale(city,"GetYield",k(1))
    stale(q,"GetTurnsLeft",k(-2))
    city.GetYield=k(1)
    assert(empire.sendBuild(p,view,heads,paused)=="refuse|production_changed")
    city.GetYield=k(0)
    action=paused
end
empire.sendBuild(p,view,heads,action)
assert(issued==1 and pending==action)
assert(empire.observe(p,view,heads)==false)
q.GetCurrentProductionTypeHash=k(-99)
assert(empire.observe(p,view,heads)==nil)
q.GetCurrentProductionTypeHash=k(-89)
assert(empire.observe(p,view,heads)==true and heads[15].hash==-89)
print("replacement ok")
