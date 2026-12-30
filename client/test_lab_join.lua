-- Replay the local city list at the handoff. Map access is limited to visible positions.
local function k(v) return function() return v end end
local function city(id,x,y)
    return {GetID=k(id),GetX=k(x),GetY=k(y),GetOwner=k(0),
        GetBuildQueue=k({GetSize=k(0),GetCurrentProductionTypeHash=k(0)})}
end
trial={seat=0,turn=143}
MilitaryFormationTypes={STANDARD_MILITARY_FORMATION=0}
campaign=true
local home=city(65536,9,16)
local joined=city(524293,11,13)
local list={home,city(131073,11,20),city(196610,7,12),city(262147,7,21),city(327684,5,17),joined}
local p={GetCities=k({Members=function() return ipairs(list) end})}
local function reset()
    local s={known={},targets={[531]={x=11,y=13,turn=129},[823]={x=23,y=20,turn=130}}}
    for i=1,5 do
        local c=list[i]
        s.known[c:GetID()]={x=c:GetX(),y=c:GetY()}
    end
    return s
end
local empire=dofile("client/duo_empire.lua")
local s=reset()
local result,why=empire.read(p,s.known,{})
assert(not result and why=="unexpected_city")
if arg[1]=="baseline" then print("reproduced unexpected_city");return end
local admit=dofile("client/lab_join.lua")
local visible=true
local at=joined
Players={[0]=p}
PlayersVisibility={[0]={IsVisible=function(_,x,y) assert(x==11 and y==13);return visible end}}
CityManager={GetCityAt=function(x,y) assert(visible and x==11 and y==13);return at end}
Game={GetLocalPlayer=k(0)}
assert(admit(p,s))
assert(s.known[524293].x==11 and not s.targets[531] and s.targets[823])
local heads={}
local view=assert(empire.read(p,s.known,heads))
assert(#view.all==6 and not view.newCity and heads[524293].size==0)
assert(admit(p,s))
joined.GetBuildQueue=k({GetSize=k(1),GetCurrentProductionTypeHash=k(0)})
result,why=empire.read(p,s.known,{})
assert(not result and why=="queue_shape")
joined.GetBuildQueue=k({GetSize=k(0),GetCurrentProductionTypeHash=k(0)})
local function reject()
    local clean=reset()
    assert(not admit(p,clean) and not clean.known[524293] and clean.targets[531])
end
visible=false;reject();visible=true
at=city(100,11,13);reject()
at=city(524293,11,13);at.GetOwner=k(1);reject()
at=joined
Game.GetLocalPlayer=k(1);reject();Game.GetLocalPlayer=k(0)
list[7]=city(524293,12,14);reject()
list[7]=city(7,11,13);reject()
list[7]=nil
pending={kind="assault",x=10,y=13}
reject()
result,why=empire.read(p,reset().known,{})
assert(not result and why=="unexpected_city")
pending.x=11
assert(empire.read(p,reset().known,{}).newCity==joined)
pending=nil
local moved=reset()
moved.known[65536].x=10
assert(not admit(p,moved))
print("handoff ok")
