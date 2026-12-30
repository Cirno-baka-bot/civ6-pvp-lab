local read=assert(loadfile("client/lab_amenities79.lua"))()
local seat,owner,turn=1,1,136
Game={GetLocalPlayer=function() return seat end,GetCurrentGameTurn=function() return turn end}
local values={GetAmenities=3,GetAmenitiesNeeded=5,GetAmenitiesFromLuxuries=4,
              GetAmenitiesLostFromWarWeariness=1,GetOverallGrowthModifier=0.5}
local growth=setmetatable({},{__index=function(_,name) return function() return values[name] or 0 end end})
local city={GetOwner=function() return owner end,GetID=function() return 6 end,GetGrowth=function() return growth end}
local expected="Amenity79|136|1|6|3|5|4|0|0|0|0|0|0|0|0|1|0|0|0|0|0|0|0|0|0|0.5"
assert(read(city,seat,turn)==expected)
owner=0
assert(not pcall(read,city,seat,turn))
owner=1
assert(not pcall(read,city,0,turn))
assert(not pcall(read,city,1,137))
growth.GetAmenitiesFromLuxuries=function() return nil end
assert(not pcall(read,city,seat,turn))
growth.GetAmenitiesFromLuxuries=function() seat=0;return 4 end
assert(not pcall(read,city,1,turn))
print("ok")
