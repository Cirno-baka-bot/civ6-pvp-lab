-- Build with seat_probe.lua. Only the local seat's UI objects are queried.
if not GameConfiguration.IsHotseat() then return end
local function log(s) print("SLAB1|" .. s) end
local elapsed, previous, finished = 0, nil, false
local function sample()
    local seat,turn=Game.GetLocalPlayer(),Game.GetCurrentGameTurn()
    if not seat or seat<0 or not turn then return "wait" end
    local humans=GameConfiguration.GetHumanPlayerIDs()
    if not humans or #humans~=2 then return "refuse|seat_count" end
    local player=Players[seat]
    if not player or not player:IsTurnActive() or not player:IsTurnActiveComplete()
       or UI.IsProcessingMessages() or UI.IsGameCoreBusy() then return "wait" end
    local lines={}
    for _,city in player:GetCities():Members() do
        local data,why=probe(seat,turn,city:GetID(),nil)
        if not data then return "refuse|"..why end
        local names={}
        for key,value in pairs(data.production) do
            if value=="enabled" then names[#names+1]=key end
        end
        table.sort(names)
        lines[#lines+1]="C:"..city:GetID()..":"..table.concat(names,",")
    end
    for _,unit in player:GetUnits():Members() do
        local data,why=probe(seat,turn,nil,unit:GetID())
        if not data and why~="unsupported" and why~="no_moves" then
            return "refuse|"..why
        end
        local tag=GameInfo.Units[unit:GetUnitType()].UnitType
        local summary=why
        if data then summary=table.concat({#data.moves,#data.targets,#data.ranged},",") end
        lines[#lines+1]="U:"..unit:GetID()..":"..tag..":"..summary
    end
    if #lines==0 then return "wait" end
    if seat~=Game.GetLocalPlayer() or turn~=Game.GetCurrentGameTurn() then return "wait" end
    table.sort(lines)
    return "snapshot|"..turn.."|"..seat.."|"..table.concat(lines,";")
end
local function tick(dt)
    if finished then return end
    elapsed=elapsed+dt
    if elapsed<1 then return end
    elapsed=0
    local ok,record=pcall(sample)
    if not ok then
        log("error|"..tostring(record))
        finished=true
        return
    end
    if record~=previous and record~="wait" then log(record) end
    previous=record
end
log("loaded")
ContextPtr:SetUpdate(tick)
