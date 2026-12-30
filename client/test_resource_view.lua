local turn,seat,met,alive,busy=8,0,true,true,false
local queries=0
local function k(v) return function() return v end end
local function resource(name,kind,n)
    return {ResourceType=name,ResourceClassType="RESOURCECLASS_"..kind,Index=n}
end
local rows={resource("IRON","STRATEGIC",1),resource("TEA","LUXURY",2),resource("WHEAT","BONUS",3)}
for _,r in ipairs(rows) do rows[r.ResourceType]=r end
GameInfo={GameCapabilities={CAPABILITY_DIPLOMACY_DEALS={}},Resources=setmetatable(rows,{__call=function()
    local i=0
    return function() i=i+1;return rows[i] end
end})}
Game={GetLocalPlayer=function() return seat end,GetCurrentGameTurn=function() return turn end}
UI={IsGameCoreBusy=function() return busy end,IsProcessingMessages=k(false)}
local war=false
local diplomacy={HasMet=function(_,id) return id==0 or met end,IsAtWarWith=function() return war end}
local mine={IsBarbarian=k(false),IsTurnActive=k(true),IsTurnActiveComplete=k(true),
    GetDiplomacy=k(diplomacy),GetResources=k({GetResourceAmount=function(_,i) return 4-i end})}
local rival={IsBarbarian=k(false),GetResources=function() error("read private inventory") end}
Players={[0]=mine,[1]=rival}
PlayerManager={GetAliveIDs=k({0,1}),GetAliveMajors=function() return alive and {mine,rival} or {mine} end}
DealDirection={OUTGOING=1}
DealItemTypes={RESOURCES=2}
local menu={{ForType=1,MaxAmount=17},{ForType=2,MaxAmount=1},{ForType=3,MaxAmount=5}}
local changed=false
DealManager={GetWorkingDeal=function(d,a,b) assert(d==1 and a==0 and b==1);return 7 end,
    GetPossibleDealItems=function(a,b,kind,deal)
        assert(a==1 and b==1 and kind==2 and deal==7)
        queries=queries+1
        if changed then seat=1 end
        return menu
    end}
local function native()
    local visible={[0]={},[1]={}}
    for _,row in ipairs(PopulateData()) do
        if row.isPossessed and (row.class=="RESOURCECLASS_STRATEGIC" or row.class=="RESOURCECLASS_LUXURY") then
            for _,p in ipairs(row.kOwnerList) do
                if p.isSelf or p.isMet then visible[p.playerID][row.type]=p.amount end
            end
        end
    end
    return visible
end
local observe,sample=dofile("client/resource_view.lua")
local function same(previous)
    local expected=native()
    local actual=assert(observe(0,turn,previous))
    for _,row in ipairs(rows) do
        assert(actual.own[row.ResourceType]==expected[0][row.ResourceType])
        assert(actual.limits[row.ResourceType]==expected[1][row.ResourceType])
    end
    return actual
end
local first=same()
local history={}
local function logRow()
    local report=sample(seat,turn,history)
    assert(history.last==report)
    return report
end
assert(logRow().limits.IRON==17)
assert(first.own.IRON==3 and first.limits.IRON==17 and not first.limits.WHEAT)
turn=9
menu={{ForType=1,MaxAmount=7},{ForType=2,MaxAmount=0}}
local second=same(first)
war=true
assert(logRow().changes.IRON==-10)
assert(logRow().changes.IRON==-10)
assert(second.changes.IRON==-10 and second.changes.TEA==nil)
assert(not next(same(second).changes))
turn=11
assert(not next(same(second).changes))
turn=10
assert(not next(same({seat=1,turn=9,status="reported",limits={IRON=91}}).changes))
menu=nil
assert(logRow().status=="no_rows")
turn=11
menu={{ForType=1,MaxAmount=20}}
assert(not next(logRow().changes))
menu=nil;turn=10
local empty=same(second)
assert(empty.status=="no_rows" and not next(empty.changes))
menu={{ForType=1,MaxAmount=6}}
met=false
local prior=queries
local hidden=observe(0,10,second)
assert(queries==prior and hidden.status=="not_visible" and not next(hidden.limits))
same(second)
alive=false;met=true;same()
alive=true;busy=true;assert(not observe(0,10))
assert(not sample(0,10,history) and not history.last)
busy=false;seat=-1;assert(not observe(0,10))
seat=0;changed=true
local bad,why=observe(0,10)
assert(not bad and why=="changed")
seat=0;changed=false
menu[2]=menu[1]
bad,why=observe(0,10)
assert(not bad and why=="report_error")
GameInfo.GameCapabilities={}
assert(not observe(0,10))
print("resource view ok")
