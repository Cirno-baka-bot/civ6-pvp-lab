-- A corridor, two ends eligible. A nearer single unit vs two at distance two.
local function k(v) return function() return v end end
local function members(t) return {Members=function() return ipairs(t) end} end
trial={seat=0,turn=201}
gate=k(true)
commandCount=0
Game={GetLocalPlayer=k(0)}
local gold,niter,units=4121,50,{}
local function city(id,x)
    return {GetID=k(id),GetOwner=k(0),GetX=k(x),GetY=k(0),
        GetBuildQueue=k({GetCurrentProductionTypeHash=k(314)})}
end
local a,b=city(1,0),city(2,10)
local p={GetDiplomacy=k({IsAtWarWith=k(true)}),GetCities=k(members({a,b})),
    GetTreasury=k({GetGoldBalance=function() return gold end}),GetUnits=k(members(units)),
    GetResources=k({GetResourceAmount=function() return niter end})}
Players={[0]=p}
GameInfo={Terrains={[1]={Water=false,Mountain=false},[2]={Water=true}},
    Units={[3]={Domain="DOMAIN_LAND"}},Yields={YIELD_GOLD={Index=4}},Resources={RESOURCE_NITER={Index=9}}}
local hidden,wall=false,false
PlayersVisibility={[0]={IsRevealed=function(_,x) return x~=5 end,
    IsVisible=function(_,x) return x~=4 and (not hidden or x<7) end,
    IsUnitVisible=function(_,u) return not u.invisible end}}
DirectionTypes={NUM_DIRECTION_TYPES=2}
MapLayers={ANY=0}
local plots={}
local function tile(i)
    return {GetX=k(i),GetY=k(0),GetIndex=k(i),GetTerrainType=function()
        assert(i~=5,"unrevealed tile queried")
        return wall and i==9 and 2 or 1
    end}
end
for i=0,10 do plots[i]=tile(i) end
Map={GetPlot=function(x) return plots[x] end,GetAdjacentPlot=function(x,y,d)
    return plots[x+(d==0 and -1 or 1)]
end}
local function enemy(id,owner)
    return {GetID=k(id),GetOwner=k(owner),GetUnitType=k(3),GetCombat=k(50),IsDelayedDeath=k(false)}
end
local rivals={[1]={enemy(8,1)},[2]={enemy(9,62),{invisible=true}},[7]={enemy(10,1)},[8]={enemy(11,1)}}
Units={GetUnitsInPlotLayerID=function(x)
    assert(x~=4 and (not hidden or x<7),"queried fog")
    return rivals[x] or {}
end}
local function option(c)
    return {city=c,row={Index=3,UnitType="UNIT_INFANTRY",Hash=99},resource="RESOURCE_NITER",
        price=800,cost=10,stock=50}
end
local menu={choices={option(b),option(a)},balance=gold,units={}}
local pick=dofile(arg[1])
assert(pick(p,0,menu).city==b)
wall=true
assert(pick(p,0,menu).city==a)
wall,hidden=false,true
assert(pick(p,0,menu).city==a)
rivals[7]={enemy(100,1),enemy(101,1)}
assert(pick(p,0,menu).city==a)
rivals[1]={}
assert(not pick(p,0,menu))
assert(not pcall(pick,p,1,menu))
hidden=false
menu72=k(menu)
empire={budget=function() return {RESOURCE_NITER=40},false,false end}
MilitaryFormationTypes={STANDARD_MILITARY_FORMATION=1}
CityCommandTypes={PARAM_UNIT_TYPE="u",PARAM_MILITARY_FORMATION_TYPE="f",PARAM_YIELD_TYPE="y",PURCHASE=2}
local calls,stopped=0,nil
CityManager={CanStartCommand=k(true),RequestCommand=function(c,cmd,args)
    assert(c==b and cmd==2 and args.u==99 and args.y==4 and args.f==1)
    calls=calls+1
end}
finish=function(s) stopped=s end
local buy=dofile(arg[2])
elapsed=0
assert(buy(p) and buy(p) and calls==1 and not stopped)
gold,niter=3321,40
units[1]={GetOwner=k(0),GetID=k(77),GetUnitType=k(3),IsDelayedDeath=k(false),
    GetMilitaryFormation=k(1),GetMovesRemaining=k(0),GetX=k(10),GetY=k(0)}
assert(buy(p) and buy(p) and not stopped)
elapsed=1
assert(buy(p) and not buy(p) and calls==1 and not stopped)
gold,niter,units[1]=4121,50,nil
buy=dofile(arg[2])
assert(buy(p) and calls==2)
niter=39
assert(buy(p) and stopped=="refuse|buy_balance")
print("contact and purchase ok")
