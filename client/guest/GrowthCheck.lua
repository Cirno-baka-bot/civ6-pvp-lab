-- Guest only. One bounded sample from the local seat. No model, orders or save access.
if not GameConfiguration.IsHotseat() then return end
local function readCities()
    if UI.IsGameCoreBusy() or UI.IsProcessingMessages() then return nil end
    local id=Game.GetLocalPlayer()
    if not id or id<0 then return nil end
    local player=Players[id]
    if not player or not player:IsTurnActive() or not player:IsTurnActiveComplete() then return nil end
    local speed=GameInfo.GameSpeeds[GameConfiguration.GetGameSpeedType()].GameSpeedType
    if speed~="GAMESPEED_ONLINE" then return "speed" end
    local turn=Game.GetCurrentGameTurn()
    local rows={}
    for _,city in player:GetCities():Members() do
        if city:GetOwner()~=id then return "owner" end
        local pop=city:GetPopulation()
        local threshold=city:GetGrowth():GetGrowthThreshold()
        if not pop or pop<1 or not threshold or threshold<=0 then return "value" end
        rows[#rows+1]=table.concat({"SLG1","city",turn,id,city:GetID(),pop,threshold},"|")
    end
    if #rows==0 then return nil end
    if id~=Game.GetLocalPlayer() or turn~=Game.GetCurrentGameTurn()
       or not player:IsTurnActive() or UI.IsGameCoreBusy() or UI.IsProcessingMessages() then
        return "changed"
    end
    return rows
end

local elapsed, tries, done=0,0,false
local function tick(dt)
    if done then return end
    elapsed=elapsed+dt
    if elapsed<1 then return end
    elapsed=0
    tries=tries+1
    local ok,result=pcall(readCities)
    if ok and result==nil and tries<60 then return end
    done=true
    ContextPtr:ClearUpdate()
    if not ok then print("SLG1|refuse|interface"); return end
    if type(result)~="table" then print("SLG1|refuse|"..(result or "timeout"));return end
    print("SLG1|start|GAMESPEED_ONLINE")
    for _,line in ipairs(result) do print(line) end
    print("SLG1|end|"..#result)
end
ContextPtr:SetUpdate(tick)
