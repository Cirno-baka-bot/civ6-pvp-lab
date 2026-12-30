-- Single-seat diagnostic, no orders. Never subscribe outside hotseat.
if not GameConfiguration.IsHotseat() then return end
local function matches()
    local units=GameInfo.Units
    if not units.UNIT_SWORDSMAN or units.UNIT_SWORDSMAN.Combat~=36 then return false end
    local m=GameInfo.Moments
    if not m or not m.MOMENT_PLAYER_MET_ALL_MAJORS or not m.MOMENT_PLAYER_MET_ALL_MAJORS_FIRST_IN_WORLD
       or m.MOMENT_PLAYER_MET_ALL_MAJORS.EraScore~=15
       or m.MOMENT_PLAYER_MET_ALL_MAJORS_FIRST_IN_WORLD.EraScore~=15 then return false end
    local need={TRAIT_EXTRALIGHTCAVALRY=true, TRAIT_EXTRASAKAHORSEARCHER=true}
    for row in GameInfo.ModifierArguments() do
        if need[row.ModifierId]~=nil and row.Name=="Amount" then
            if not need[row.ModifierId] or tonumber(row.Value)~=0 then return false end
            need[row.ModifierId]=false
        end
    end
    return not need.TRAIT_EXTRALIGHTCAVALRY and not need.TRAIT_EXTRASAKAHORSEARCHER
end

local function research(lines,player)
    local t,c=player:GetTechs(),player:GetCulture()
    local ti,ci=t:GetResearchingTech(),c:GetProgressingCivic()
    local completed={}
    local function record(tag,idx,key,current,allowed,progress,cost)
        if type(allowed)~="boolean" or type(progress)~="number" or type(cost)~="number" then
            error("research_shape")
        end
        if idx==current or allowed then
            lines[#lines+1]=table.concat({tag,key,idx==current and 1 or 0,allowed and 1 or 0,progress,cost},":")
        end
    end
    for row in GameInfo.Technologies() do
        local i=row.Index
        local known=t:HasTech(i)
        if type(known)~="boolean" then error("tech_shape") end
        if known then completed[#completed+1]=row.TechnologyType end
        local allowed=t:CanResearch(i)
        if i==ti or allowed~=false then
            record("T",i,row.TechnologyType,ti,allowed,t:GetResearchProgress(i),t:GetResearchCost(i))
        end
    end
    for row in GameInfo.Civics() do
        local i=row.Index
        local known=c:HasCivic(i)
        if type(known)~="boolean" then error("civic_shape") end
        if known then completed[#completed+1]=row.CivicType end
        local allowed=c:CanProgress(i)
        if i==ci or allowed~=false then
            record("V",i,row.CivicType,ci,allowed,c:GetCulturalProgress(i),c:GetCultureCost(i))
        end
    end
    table.sort(completed)
    lines[#lines+1]="D:"..table.concat(completed,",")
    lines[#lines+1]="TQ:"..table.concat(t:GetResearchQueue({}),",")
    lines[#lines+1]="VQ:"..table.concat(c:GetCivicQueue({}),",")
end

local function read()
    local seat,turn=Game.GetLocalPlayer(),Game.GetCurrentGameTurn()
    if not seat or seat<0 or not turn or UI.IsGameCoreBusy() or UI.IsProcessingMessages() then return nil end
    local player=Players[seat]
    if not player or not player:IsTurnActive() or not player:IsTurnActiveComplete() then return nil end
    local seats,majors=GameConfiguration.GetHumanPlayerIDs(),PlayerManager.GetAliveMajorIDs()
    if #seats~=2 or #majors~=2 or seats[1]==seats[2] or (seat~=seats[1] and seat~=seats[2])
        or not ((majors[1]==seats[1] and majors[2]==seats[2])
             or (majors[1]==seats[2] and majors[2]==seats[1])) then return "refuse|seats" end
    local opponent=seats[1]==seat and seats[2] or seats[1]
    if Players[opponent]:IsTurnActive()~=false then return "refuse|overlap" end
    if not matches() then return "refuse|rules" end
    local lines={}
    research(lines,player)
    for _,city in player:GetCities():Members() do
        local data,why=probe(seat,turn,city:GetID(),nil)
        if not data then return "refuse|"..why end
        local enabled={}
        for name,state in pairs(data.production) do
            if state=="enabled" then enabled[#enabled+1]=name end
        end
        table.sort(enabled)
        lines[#lines+1]=table.concat({"C",city:GetID(),city:GetBuildQueue():GetCurrentProductionTypeHash(),
                                      table.concat(enabled,",")},":")
    end
    for _,u in player:GetUnits():Members() do
        local id=u:GetID()
        local data,why=probe(seat,turn,nil,id)
        if data then
            local tag=GameInfo.Units[u:GetUnitType()].UnitType
            lines[#lines+1]=table.concat({"U",id,tag,#data.moves},":")
            if tag=="UNIT_SETTLER" then
                local ok,results=UnitManager.CanStartOperation(u,UnitOperationTypes.FOUND_CITY,nil,false,
                                                               OperationResultsTypes.ALL)
                if type(ok)~="boolean" then return "refuse|found_shape" end
                local status=ok and (results and next(results) and "confirm" or "ready") or "blocked"
                lines[#lines+1]="F:"..id..":"..status
            elseif #data.targets>0 then
                local result,reason=strike.compare(seat,turn,u,data.targets,opponent)
                if result then
                    lines[#lines+1]=table.concat({"M",id,result.proposed,result.id,result.kill,result.loss},":")
                elseif reason~="empty" and reason~="peace" and reason~="unsupported" then
                    return "refuse|"..reason
                end
            end
        elseif why~="unsupported" and why~="no_moves" then return "refuse|"..why end
    end
    if seat~=Game.GetLocalPlayer() or turn~=Game.GetCurrentGameTurn() or UI.IsProcessingMessages()
        or UI.IsGameCoreBusy() or not player:IsTurnActive() or not player:IsTurnActiveComplete()
        or Players[opponent]:IsTurnActive()~=false then return "refuse|stale" end
    table.sort(lines)
    return "snapshot|"..turn.."|"..seat.."|"..table.concat(lines,";").."|end"
end

local seconds,done=0,false
ContextPtr:SetUpdate(function(dt)
    if done then return end
    seconds=seconds+dt
    if seconds>60 then done=true; print("STRIKE1|timeout"); return end
    if seconds<1 then return end
    local ok,value=pcall(read)
    if not ok then value="refuse|api" end
    if value then done=true; print("STRIKE1|"..value) end
end)
