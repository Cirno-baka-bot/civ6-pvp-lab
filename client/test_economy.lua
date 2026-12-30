-- Standalone test, no game or user saves.
trial={seat=0,map=381629}
Game={GetCurrentGameTurn=function() return 25 end}
local function policy()
    return dofile("client/duo_economy.lua")
end
local function draw(fn,seat,menu)
    trial.seat=seat
    return fn(menu,{front=3,ranged=2,siege=0},2,function(a,b) return not b or a.turns<b.turns end)
end
local menu={{military=true,turns=5,key="1,UNIT_WARRIOR"},
            {military=true,turns=3,key="1,UNIT_ARCHER"},
            {work=true,turns=3,key="1,UNIT_BUILDER"},
            {expand=true,turns=6,key="1,UNIT_SETTLER"},
            {kind="district",turns=7,key="1,DISTRICT_CAMPUS,5,4"},
            {row={BuildingType="BUILDING_LIBRARY"},turns=3,key="1,BUILDING_LIBRARY"}}
local first,again=policy(),policy()
local seen={}
for i=1,60 do
    local pick=draw(first,0,menu)
    seen[pick.key]=true
    draw(first,1,menu)
    assert(draw(again,0,menu)==pick)
end
assert(not seen[menu[1].key])
for i=2,#menu do assert(seen[menu[i].key]) end
assert(draw(first,1,{menu[3]})==menu[3])
assert(draw(first,0,{})==nil)
assert(not pcall(draw,first,1,{{work=true,key="1,UNIT_BUILDER",turns=0}}))

local function k(x) return function() return x end end
local function rows(t)
    return function() local i=0;return function() i=i+1;return t[i] end end
end
land={IMPROVEMENT_FARM=true}
GameInfo={Units={UNIT_BUILDER={}},Improvements={IMPROVEMENT_FARM={}},Terrains={{TerrainType="GRASS"}},
          Improvement_ValidTerrains=rows({{TerrainType="GRASS",ImprovementType="IMPROVEMENT_FARM"}}),
          Improvement_ValidResources=rows({})}
trial.seat=0
DirectionTypes={NUM_DIRECTION_TYPES=2}
local fog,worked,owner=3,3,0
PlayersVisibility={[0]={IsVisible=function(_,x) return x~=fog end}}
local city={GetX=k(0),GetY=k(0)}
Map={GetAdjacentPlot=function(x,y,d)
    local i=x+(d==0 and 1 or -1)
    if i<0 or i>4 then return end
    return {GetX=k(i),GetY=k(0),GetIndex=k(i),
        GetOwner=function() assert(i~=fog);return owner end,IsWater=k(false),IsImpassable=k(false),
        GetDistrictType=k(i==0 and 0 or -1),GetImprovementType=k(-1),GetFeatureType=k(-1),
        GetResourceType=k(-1),GetTerrainType=k(1),GetWorkerCount=k(i==worked and 1 or 0)}
end}
local b=dofile("client/duo_builder.lua")
assert(not b.demand({},city,true))
fog=-1
assert(not b.demand({},city))
assert(b.demand({},city,true))
worked=4
assert(not b.demand({},city,true))
worked,owner=2,1
assert(not b.demand({},city,true))
print("economy ok")
