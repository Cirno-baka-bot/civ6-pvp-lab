-- Synthetic menus of UI-provided paths. No game orders.
local function k(v) return function() return v end end
local march=dofile(arg[1])
local function id(x,y) return 100+10*x+y end
local function point(n) return math.floor((n-95)/10),((n-95)%10)-5 end
local function dist(x,y,a,b) return math.max(math.abs(x-a),math.abs(y-b),math.abs(x+y-a-b)) end
local function unit(no,x,y,r)
    return {GetID=k(no),GetX=k(x),GetY=k(y),GetPlotId=k(id(x,y)),GetRange=k(r),
        GetRangedCombat=k(r>1 and 20 or 0),GetBombardCombat=k(0),GetAttacksRemaining=k(1),
        HasMovedIntoZOC=k(false),GetComponentID=k(no)}
end
local warrior,archer=unit(1,0,0,1),unit(2,1,-1,2)
local roster={warrior,archer}
local p={GetUnits=function() return {Members=function() return ipairs(roster) end} end,
         GetDiplomacy=k({IsAtWarWith=k(true)})}
Players={[0]=p}
local hidden,blocked,occupied,hostile,mask={}, {}, {}, {}, {}
local function plot(n)
    local x,y=point(n)
    return {GetX=k(x),GetY=k(y),GetIndex=k(n),IsWater=function() assert(not hidden[n]);return false end,
        IsImpassable=function() return blocked[n]==true end,GetDistrictType=k(-1),GetOwner=k(1)}
end
local directions={{1,0},{0,1},{-1,1},{-1,0},{0,-1},{1,-1}}
DirectionTypes={NUM_DIRECTION_TYPES=6}
Map={GetPlotByIndex=plot,GetPlotDistance=dist,GetAdjacentPlot=function(x,y,d)
    local v=directions[d+1]
    return plot(id(x+v[1],y+v[2]))
end}
MapLayers={ANY=0}
Units={GetUnitsInPlotLayerID=function(x,y)
    local n=id(x,y)
    assert(not hidden[n])
    return occupied[n] and {{}} or {}
end}
PlayersVisibility={[0]={IsVisible=function(_,x,y) return not hidden[id(x,y)] end,IsUnitVisible=k(true)}}
CombatManager={IsAttackChangeWarState=function(_,x,y) return hostile[id(x,y)] and {3} or {} end}
UnitOperationTypes={PARAM_X=1,PARAM_Y=2,PARAM_MODIFIERS=3,MOVE_TO=4}
UnitOperationMoveModifiers={NONE=0}
local a,b,c,d,e=id(0,1),id(1,1),id(2,1),id(1,0),id(2,0)
local paths={[1]={[c]={plots={100,a,b,c},turns={1,1,2,2}}},[2]={[b]={plots={109,d,b},turns={1,1,1}}}}
mask[1]={a,d}
mask[2]={d}
local count,change=0,false
UnitManager={CanStartOperation=k(true),GetUnit=function(seat,n) assert(seat==0);return roster[n] end,
    GetReachableMovement=function(u) return mask[u:GetID()] end,
    GetMoveToPathEx=function(u,n)
        assert(not hidden[n])
        local r=paths[u:GetID()][n]
        if r and u==warrior then
            count=count+1
            if change and count==2 then return nil end
        end
        return r
    end}
local s={targets={[130]={x=3,y=0}},war=true,departed={}}
local function choose()
    count=0
    return march(p,s,k(true))
end
local picked=choose()
assert(picked and picked.advance:match(",2$"))
roster={warrior}
local r=choose()
assert(r.unit==1 and r.id==a and r.goal==c and r.arrival==2)
local x,y=point(a)
assert(dist(0,0,3,0)==dist(x,y,3,0)) -- old distance rule would reject
hidden[b]=true
assert(not choose() and s.hold[1])
blocked[b]=true
assert(not choose())
blocked[b],hidden[b]=nil,nil
hidden[c]=true
assert(not choose())
hidden[c]=nil
for _,m in ipairs({blocked,occupied,hostile}) do
    m[a]=true
    assert(not choose())
    m[a]=nil
end
s.departed[1]={[a]=true}
assert(not choose())
s.departed[1]=nil
warrior.HasMovedIntoZOC=k(true)
assert(not choose())
warrior.HasMovedIntoZOC=k(false)
mask[1]=nil
assert(not choose())
mask[1]={d}
assert(not choose())
mask[1]={a,d}
paths[1][c].turns={1,2,2,3}
assert(not choose())
paths[1][c].turns={1,1,2,2}
paths[1][c].plots={100,a,a,c}
assert(not choose())
paths[1][c].plots={100,a,b,c}
change=true
local ok,err=pcall(choose)
assert(not ok and err:find("changed path"))
change=false
-- Two equal-distance melee routes. The archer needs the only direct step.
roster={warrior,archer}
paths[1][e]={plots={100,d,e},turns={1,1,1}}
picked=choose()
assert(picked.advance:match(",2$") and (picked.unit~=1 or picked.id~=d))
archer.GetAttacksRemaining=k(0)
archer.GetX=k(2);archer.GetY=k(-1)
assert(choose().unit==1 and s.hold[2])
s.war=false
assert(not choose())
-- A one-tile obstruction with no visible full path. Only the side step is legal.
roster={warrior}
s={targets={[160]={x=6,y=0}},war=true,departed={}}
hidden[160],blocked[d]=true,true
paths[1]={[a]={plots={100,a},turns={1,1}}}
mask[1]={a}
local side=choose()
assert(side and side.id==a and side.goal==a,"missed visible lateral exit")
for _,m in ipairs({hidden,occupied,blocked}) do
    m[b]=true
    assert(not choose(),"blocked or unseen exit")
    m[b]=nil
end
for _,m in ipairs({hidden,occupied,blocked,hostile}) do
    m[a]=true
    assert(not choose(),"unavailable side step")
    m[a]=nil
end
s.departed[1]={[b]=true}
assert(not choose(),"exit already left")
s.departed[1]={[a]=true}
assert(not choose(),"side already left")
s.departed[1]=nil
blocked[d]=nil
paths[1][d]={plots={100,d},turns={1,1}}
mask[1]={a,d}
assert(choose().id==d,"lateral move displaced direct advance")
print("march cases passed")
