local function k(v) return function() return v end end
gate=k(true)
Game={GetLocalPlayer=k(0)}
CityCommandTypes={PARAM_UNIT_TYPE="unit",PARAM_YIELD_TYPE="yield",PURCHASE=42}
MilitaryFormationTypes={STANDARD_MILITARY_FORMATION=3}
local function members(rows)
    return {Members=function() return ipairs(rows) end}
end
local owner=0
local city={GetID=k(7),GetOwner=function() return owner end,GetX=k(4),GetY=k(10),
    GetBuildQueue=k({GetCurrentProductionTypeHash=k(123),GetUnitResourceCost=k(5)}),
    GetGold=k({GetPurchaseCost=function(_,y,h,f)
        assert(y==6 and f==3)
        return h==3 and 500 or 90
    end})}
local u={GetID=k(12),GetOwner=k(0),GetX=k(4),GetY=k(10),IsDelayedDeath=k(false)}
local p={GetCities=k(members({city})),GetUnits=k(members({u})),
    GetTreasury=k({GetGoldBalance=k(100.75),CanAfford=function(_,id,h)
        assert(id==7)
        return h~=3
    end}),GetResources=k({GetResourceAmount=k(8)})}
Players={[0]=p}
GameInfo={Yields={YIELD_GOLD={Index=6}},Resources={RESOURCE_IRON={Index=2}},Units=function()
    local n=0
    return function()
        n=n+1
        if n<=5 then return {Hash=n,Index=n+10,UnitType="UNIT_"..n,
            PurchaseYield=n==5 and "YIELD_FAITH" or "YIELD_GOLD",StrategicResource="RESOURCE_IRON"} end
    end
end}
CityManager={CanStartCommand=function(c,cmd,show,args,reasons)
    assert(c==city and cmd==42 and show~=reasons and args.yield==6 and args.unit~=5)
    if show then return args.unit~=1 end
    assert(args.unit~=1)
    return args.unit~=2
end}
local menu=dofile(arg[1])
local result=menu(p,0)
assert(result.balance==100 and #result.rows==4 and result.rows[1]=="city|7|4|10|1|123")
assert(result.rows[2]=="unit|7|UNIT_2|90|0|1|RESOURCE_IRON|8|5")
assert(result.rows[3]=="unit|7|UNIT_3|500|1|0|RESOURCE_IRON|8|5")
assert(#result.choices==1 and result.choices[1].row.Hash==4 and result.units[12])
assert(not pcall(menu,p,1))
owner=1
assert(not pcall(menu,p,0))
owner=0
CityManager.CanStartCommand=k(nil)
assert(not pcall(menu,p,0))
print("purchase menu ok")
