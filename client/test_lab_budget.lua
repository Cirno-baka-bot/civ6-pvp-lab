local f=assert(io.open("client/lab_budget.lua"))
local limit=assert(load(f:read("*a").."\nreturn handLimit"))()
f:close()
local function player(n,moves,owner)
    local units={}
    for i=1,n do
        units[i]={GetOwner=function() return owner end,IsDelayedDeath=function() return false end,
            GetMovesRemaining=function() return moves end}
    end
    return {GetUnits=function() return {Members=function() return ipairs(units) end} end}
end
assert(limit(player(3,2,0),0)==64)
local max,n=limit(player(41,2,1),1)
assert(n==41 and max==155)
assert(limit(player(400,4,1),1)==256)
assert(not limit(player(1,2,1),0))
assert(not limit(player(1,-1,0),0))
assert(not limit(player(1,math.huge,0),0))
assert(not limit(player(1,0/0,0),0))
