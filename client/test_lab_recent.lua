local function k(v) return function() return v end end
trial={seat=0,turn=151}
local pos=10
local u={GetOwner=function() return trial.seat end,GetID=k(2),GetUnitType=k(7),
    GetX=function() return pos end,GetY=k(0),GetPlotId=function() return pos end}
Map={GetPlotDistance=function(x,y,a,b) return math.abs(x-a) end}
local function state()
    return {city=3,known={[3]={x=0,y=0}},war=true,targets={[30]={x=30,y=0}},visits={},departed={},hold={}}
end
local s=state()
local recent=dofile("client/lab_recent.lua")
assert(not next((recent.avoid(s,u))))
for i=1,10 do
    pos=10+i
    recent.remember(s,u,{unit=2,id=pos,from=pos-1,ox=pos-1,oy=0,x=pos,y=0})
end
local avoid,changed=recent.avoid(s,u)
assert(changed and not avoid[11] and avoid[12] and avoid[19] and not avoid[20])
trial.seat=1
assert(not next((recent.avoid(s,u))))
trial.seat=0
s.departed[2]={[9]=true}
local calls=0
local function scout(seat,unit,visits,hold,profile,blocked)
    calls=calls+1
    assert(seat==0 and unit==u and visits==s.visits and blocked[9])
    if blocked[19] then return {kind="skip"} end
    return {kind="move",id=19}
end
local a=recent.explore(s,u,nil,nil,scout)
assert(a.id==19 and a.retraced and calls==2 and not s.departed[2][19])
local _,why=recent.explore(s,u,nil,nil,function() return nil,"changed" end)
assert(why=="changed")
s.hold[2]=true
assert(recent.explore(s,u,nil,nil,scout).kind=="skip" and calls==3)
s.targets[30].x=23
assert(not recent.avoid(s,u)[19])
s.targets[30].x=30
assert(recent.avoid(s,u)[19])
if arg[1] then
    local capture=dofile(arg[1])
    local decode=dofile("client/read_memory.lua")
    local session=string.rep("b",64)
    local pages=capture(session,151,0,101,s,32)
    local restored,seed=decode(pages,session,151,0,101,capture)
    assert(seed==32 and not restored.departed and not restored.hold)
    restored.departed={}
    assert(recent.avoid(restored,u)[12] and not recent.avoid(restored,u)[11])
    assert(not pcall(decode,pages,session,151,1,101,capture))
end
pos=21
recent.prune(s,{GetUnits=k({Members=function() return ipairs({u}) end})})
assert(not next(s.recent))
print("movement memory ok")
