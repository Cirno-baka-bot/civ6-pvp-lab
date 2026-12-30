local function k(v) return function() return v end end
local function members(rows) return {Members=function() return ipairs(rows) end} end
local money,stock,head,locked=4121,50,31,20
local c={IsCapital=k(true),GetOwner=k(0),GetID=k(65536),
    GetBuildQueue=k({GetCurrentProductionTypeHash=function() return head end})}
local all={}
local p={GetCities=k(members({c})),GetUnits=k(members(all)),
    GetResources=k({GetResourceAmount=function() return stock end}),
    GetTreasury=k({GetGoldBalance=function() return money end})}
local soldier={GetOwner=k(0),IsDelayedDeath=k(false),GetID=k(10),GetUnitType=k(21),
    GetX=k(9),GetY=k(16),GetMovesRemaining=k(0),GetMilitaryFormation=k(1)}
local target={city=c,row={UnitType="UNIT_INFANTRY",Hash=100,Index=21},stock=50,
    resource="RESOURCE_NITER",price=800,cost=10}
local called,stopped=0,nil
Players={[0]=p}
commandCount=0
gate=k(true)
trial={turn=201,seat=0}
menu72=k({choices={target},balance=4121,units={}})
GameInfo={Yields={YIELD_GOLD={Index=3}},Resources={RESOURCE_NITER={Index=7}}}
MilitaryFormationTypes={STANDARD_MILITARY_FORMATION=1}
CityCommandTypes={PARAM_UNIT_TYPE="u",PARAM_MILITARY_FORMATION_TYPE="f",PARAM_YIELD_TYPE="y",PURCHASE=2}
CityManager={CanStartCommand=k(true),RequestCommand=function(city,cmd,args)
    assert(city==c and cmd==2 and args.u==100 and args.f==1 and args.y==3)
    called=called+1
end}
empire={budget=function() return {RESOURCE_NITER=locked},false,false end}
finish=function(reason) stopped=reason end
local buy=dofile(arg[1])
assert(buy(p) and called==1)
for i=1,5 do assert(buy(p) and called==1 and not stopped) end
money=3321
all[1]=soldier
assert(buy(p) and buy(p) and not stopped)
stock=45
assert(buy(p) and not buy(p) and called==1 and not stopped)
trial.turn=202
assert(not buy(p))
trial.turn=201
all[1]=nil
stock,money=50,4121
buy=dofile(arg[1])
assert(buy(p) and called==2)
money=3320
assert(buy(p) and stopped=="refuse|buy_balance")
money,locked=4121,41
buy=dofile(arg[1])
assert(buy(p) and stopped=="refuse|buy_stock")
locked=20
buy=dofile(arg[1])
assert(buy(p) and called==3)
money,stock=3321,40
assert(buy(p) and stopped=="refuse|buy_balance")
money,stock=4121,50
buy=dofile(arg[1])
assert(buy(p) and called==4)
all[1],all[2]=soldier,soldier
assert(buy(p) and stopped=="refuse|buy_spawn")
trial.seat=1
assert(buy(p) and stopped=="refuse|buy_scope" and called==4)
print("purchase receipt ok")
