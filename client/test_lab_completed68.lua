local function k(v) return function() return v end end
local row={Index=3,Hash=-77,BuildingType="BUILDING_GRANARY"}
local b={HasBuilding=k(true),IsPillaged=k(false)}
local q={GetSize=k(1),GetAt=k({Directive=1,BuildingType=3}),GetCurrentProductionTypeHash=k(0),
    GetPreviousProductionTypeHash=k(0),GetBuildingProgress=k(34),GetBuildingCost=k(32),CanProduce=k(false)}
local city={GetOwner=k(0),GetID=k(15),GetX=k(23),GetY=k(20),GetBuildQueue=k(q),GetBuildings=k(b)}
local p={GetCities=k({Members=function() return ipairs({city}) end})}
Players={[0]=p}
trial={turn=173,seat=0}
Game={GetLocalPlayer=k(0)}
gate=k(true)
CityProductionDirectives={CONSTRUCT=1}
GameInfo={Buildings={[3]=row}}
MilitaryFormationTypes={STANDARD_MILITARY_FORMATION=0}
local known={[15]={x=23,y=20}}
local original=dofile("client/duo_empire.lua")
local _,why=original.read(p,known,{})
assert(why=="queue_shape")
local empire=dofile(arg[1])
local heads={}
assert(empire.read(p,known,heads))
local function reject(object,key,v)
    local before=object[key]
    object[key]=k(v)
    assert(not empire.read(p,known,{}))
    object[key]=before
end
reject(b,"HasBuilding",false)
reject(b,"IsPillaged",true)
reject(q,"GetBuildingProgress",31)
reject(q,"GetBuildingCost",0)
reject(q,"GetSize",2)
reject(q,"GetAt",{Directive=2,BuildingType=3})
reject(q,"GetAt",{Directive=1,BuildingType=9})
reject(q,"GetPreviousProductionTypeHash",42)
reject(q,"CanProduce",true)
reject(city,"GetOwner",1)
reject(Game,"GetLocalPlayer",1)
row.Hash=-78
assert(not empire.read(p,known,heads))
row.Hash=-77
q.GetSize=k(0)
assert(not empire.read(p,known,heads))
assert(empire.read(p,known,{}))
q.GetCurrentProductionTypeHash=k(-77)
assert(not empire.read(p,known,{}))
q.GetSize=k(1)
assert(empire.read(p,known,{}))
print("completed queue ok")
