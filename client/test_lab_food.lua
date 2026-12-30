local function k(x) return function() return x end end
local cb,seat,owner,online,changed=nil,1,1,false,false
local lines={}
local phase="normal"
local function record(line) lines[#lines+1]=line end
local g={GetFood=k(5),GetGrowthThreshold=k(12),GetFoodSurplus=k(3),GetOverallGrowthModifier=k(0.5),
    GetHousing=k(3),GetAmenities=k(1),GetAmenitiesNeeded=k(2)}
local c={GetID=k(50),GetOwner=function() return owner end,GetPopulation=k(2),GetGrowth=k(g),
    GetCitizens=k({IsPlotWorked=k(true)}),GetYield=function(_,kind) if changed then seat=0 end;return kind+6 end}
local player={IsTurnActive=k(true),GetCities=k({Members=function() return ipairs({c}) end})}
local env={trialGame=42,trialMap=20,GameConfiguration={IsHotseat=k(true),IsNetworkMultiplayer=function() return online end,
    IsSavedGame=k(false),IsPlayByCloud=k(false),GetValue=k(42)},MapConfiguration={GetValue=k(20)},
    DB={MakeHash=function(s) return s end},
    Game={GetLocalPlayer=function() return seat end,GetCurrentGameTurn=k(12),
          GetCurrentTurnSegment=function() return phase end},Players={[1]=player},
    PlayersVisibility={[1]={IsVisible=function(_,x,y) return x==11 end}},
    Map={GetCityPlots=k({GetPurchasedPlots=k({11,12})}),GetPlotByIndex=function(id)
        return {GetX=k(id),GetY=k(0),GetOwner=function() assert(id==11);return 1 end,GetYield=k(3)}
    end},YieldTypes={FOOD=1,PRODUCTION=2},print=record,
    LuaEvents={PvpLabPair_Opening={Add=function(f) cb=f end}}}
assert(loadfile("client/lab_food.lua","t",setmetatable(env,{__index=_G})))()
cb(0,12);cb(1,13)
online=true;cb(1,12)
online=false;phase="TURNSEG_WORLDCONGRESS_1";cb(1,12)
phase="normal"
assert(#lines==0)
online=false;cb(1,12)
assert(lines[1]=="Food55|12|1|50|2|5|12|7|3|0.5|3|1|2|8|11,1,3,3")
owner=0;cb(1,12)
assert(lines[2]:match("^Food55|refuse|12|1|.*foreign city"))
owner=1;changed=true;cb(1,12)
assert(lines[3]=="Food55|refuse|12|1|changed")
print("ok")
