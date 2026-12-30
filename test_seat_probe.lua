-- Offline fixtures only. No game process, policy or recorded matches involved.
local probe = dofile("seat_probe.lua")
local seat, turn, busy, active, owner = 0, 12, false, true, 0
local zoc, change, calls, enemyActive = false, false, 0, false
local player, city, unit, queue = {}, {}, {}, {}
GameConfiguration = {
    IsHotseat = function() return true end,
    GetHumanPlayerIDs = function() return {0, 2} end
}
Game = {
    GetLocalPlayer = function() return seat end,
    GetCurrentGameTurn = function() return turn end
}
UI = {IsGameCoreBusy = function() return busy end, IsProcessingMessages = function() return false end}
Players = {[0]=player, [2]={IsTurnActive=function() return enemyActive end}}
function player:IsAlive() return true end
function player:IsTurnActive() return active end
function player:IsTurnActiveComplete() return true end
function city:GetOwner() return owner end
function city:GetBuildQueue() return queue end
function unit:GetOwner() return owner end
function unit:GetUnitType() return 4 end
function unit:GetMovesRemaining() return 2 end
function unit:GetAttacksRemaining() return 1 end
function unit:HasMovedIntoZOC() return zoc end
CityManager = {GetCity=function(s,id) assert(s==0 and id==8); return city end}
MilitaryFormationTypes = {STANDARD_MILITARY_FORMATION=42}
local rows = {
    {Index=4,UnitType="TEST_A",Hash=10,MustPurchase=false},
    {Index=5,UnitType="TEST_B",Hash=11,MustPurchase=false},
    {Index=6,UnitType="TEST_C",Hash=12,MustPurchase=false},
    {Index=7,UnitType="TEST_D",Hash=13,MustPurchase=true}
}
GameInfo = {Units=setmetatable({[4]=rows[1]}, {__call=function()
    local i=0
    return function() i=i+1; return rows[i] end
end})}
function queue:CanProduce(args, panel, details)
    calls=calls+1
    assert(args.MilitaryFormationType==42 and args.UnitType~=13)
    if change then seat=2 end
    if panel then return args.UnitType~=12 end
    assert(details and args.UnitType~=12)
    return args.UnitType==10
end
UnitOperationTypes={RANGE_ATTACK=5}
UnitOperationResults={PLOTS=1,MODIFIERS=2,MODIFIER_IS_TARGET=8}
UnitManager = {
    GetUnit=function(s,id) assert(s==0 and id==9); return unit end,
    GetReachableMovement=function() assert(not zoc); return {1,2,3} end,
    GetReachableTargets=function() return {2,3} end,
    GetOperationTargets=function(u,op)
        assert(u==unit and op==5)
        return {{1,2,3},{7,8,8}}
    end
}
Map={GetPlotByIndex=function(i) return {GetX=function() return i end,GetY=function() return 0 end} end}
PlayersVisibility={[0]={IsVisible=function(_,x,y) return x~=3 end}}
local function refused(reason)
    local result, err=probe(0,12,8,9)
    assert(result==nil and err==reason, tostring(err))
end
seat=2; refused("stale"); seat=0
turn=13; refused("stale"); turn=12
busy=true; refused("busy"); busy=false
active=false; refused("inactive"); active=true
enemyActive=true; refused("overlap"); enemyActive=false
owner=2; refused("wrong_city"); owner=0
assert(calls==0)
local result=assert(probe(0,12,8,9))
assert(calls==5 and result.production.TEST_A=="enabled" and result.production.TEST_B=="disabled")
assert(result.production.TEST_C=="filtered" and result.production.TEST_D==nil)
assert(table.concat(result.moves,",")=="1,2" and table.concat(result.targets,",")=="2")
assert(table.concat(result.ranged,",")=="2")
if arg[1] then
    local messages, update = {}, nil
    local original=print
    print=function(message) messages[#messages+1]=message end
    ContextPtr={SetUpdate=function(_,fn) update=fn end}
    function city:GetID() return 8 end
    function unit:GetID() return 9 end
    function player:GetCities() return {Members=function() return ipairs({city}) end} end
    function player:GetUnits() return {Members=function() return ipairs({unit}) end} end
    GameConfiguration.IsHotseat=function() return false end
    dofile(arg[1])
    assert(not update and #messages==0)
    GameConfiguration.IsHotseat=function() return true end
    dofile(arg[1])
    assert(messages[1]=="SLAB1|loaded" and update)
    busy=true; update(1); busy=false
    assert(#messages==1)
    update(1); update(1)
    assert(#messages==2 and messages[2]=="SLAB1|snapshot|12|0|C:8:TEST_A;U:9:TEST_A:2,1,1",messages[2])
    enemyActive=true; update(1); enemyActive=false
    assert(messages[3]=="SLAB1|refuse|overlap")
    turn=13; update(1); turn=12
    assert(messages[4]:find("SLAB1|snapshot|13|0|",1,true))
    print=original
    print("OK: packaged hotseat context and log")
end
zoc=true; assert(#probe(0,12,nil,9).moves==0); zoc=false
change=true; refused("stale"); seat=0; change=false
owner=2; local other,err=probe(0,12,nil,9)
assert(other==nil and err=="wrong_unit"); owner=0
UnitManager.GetOperationTargets=function() return {{1,2},{8}} end
refused("range_shape")
assert(probe(0,12,8,nil).production.TEST_A=="enabled")
local missing,why=probe(0,12,nil,nil)
assert(missing==nil and why=="invalid")
GameConfiguration.IsHotseat=function() return false end
refused("not_hotseat")
GameConfiguration.IsHotseat=function() return true end
GameConfiguration.GetHumanPlayerIDs=function() return {0,1,2} end
refused("seat_count")
GameConfiguration.GetHumanPlayerIDs=function() return {0,2} end
UI.IsProcessingMessages=function() return true end
refused("busy")
UI.IsProcessingMessages=function() return false end
function queue:CanProduce() return nil end
refused("production_shape")
print("OK: offline seat, turn, production, movement, visibility and range checks")
