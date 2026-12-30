-- Deterministic mock of the guest interface. Not an in-game sample.
local output, tick, seat, owner, busy, hot, cleared, speed = {}, nil, 0, 0, false, true, false, "GAMESPEED_ONLINE"
local original=print
print=function(s) output[#output+1]=s end
ContextPtr={SetUpdate=function(_,fn) tick=fn end,ClearUpdate=function() cleared=true end}
GameConfiguration={IsHotseat=function() return hot end,GetGameSpeedType=function() return 4 end}
Game={GetCurrentGameTurn=function() return 9 end,GetLocalPlayer=function() return seat end}
UI={IsGameCoreBusy=function() return busy end,IsProcessingMessages=function() return false end}
local city={}
function city:GetID() return 41 end
function city:GetOwner() return owner end
function city:GetPopulation() return 1 end
function city:GetGrowth() return {GetGrowthThreshold=function() return 7 end} end
local active=function() return true end
Players={[0]={IsTurnActive=active,IsTurnActiveComplete=active,
    GetCities=function() return {Members=function() return ipairs({city}) end} end}}
local function start()
    output={};tick=nil;cleared=false
    GameInfo={GameSpeeds={[4]={GameSpeedType=speed}}}
    dofile("client/guest/GrowthCheck.lua")
end
hot=false;start();assert(not tick);hot=true
busy=true;start();tick(1);assert(#output==0)
busy=false;tick(1);tick(1)
assert(cleared and #output==3 and output[2]=="SLG1|city|9|0|41|1|7")
for _,line in ipairs(output) do original(line) end
busy=true;start();for i=1,61 do tick(1) end
assert(cleared and #output==1 and output[1]=="SLG1|refuse|timeout")
busy=false;owner=1;start();tick(1);assert(cleared and output[1]=="SLG1|refuse|owner")
owner=0;speed="GAMESPEED_STANDARD";start();tick(1);assert(output[1]=="SLG1|refuse|speed")
original("OK: fixture only")
