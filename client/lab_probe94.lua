-- This context has only the archived selector, no order or end-turn functions.
local g=GameConfiguration
local elapsed,age,seen=0,0,nil
local function finish94(reason)
    ContextPtr:ClearUpdate()
    print("Lab94|stop|"..reason)
end
local function inspect()
    local p=Players[0]
    local state,seed=restore94()
    local count=0
    for _,city in p:GetCities():Members() do
        local pos=state.known[city:GetID()]
        assert(pos and pos.x==city:GetX() and pos.y==city:GetY(),"position")
        print(table.concat({"Lab94","city",city:GetID(),city:GetPopulation(),city:GetGrowth():GetFood(),
            city:GetYield(YieldTypes.FOOD),city:GetYield(YieldTypes.PRODUCTION)},"|"))
        count=count+1
    end
    assert(count==5 and seed,"incomplete")
    local tech=GameInfo.Technologies[p:GetTechs():GetResearchingTech()].TechnologyType
    local civic=GameInfo.Civics[p:GetCulture():GetProgressingCivic()].CivicType
    print(table.concat({"Lab94","study",tech,civic,seed},"|"))
    assert(tech=="TECH_GUNPOWDER" and civic=="CIVIC_HUMANISM","research")
    assert(sampleResources(0,94,state.report),"resources")
    local shot,why=volley.choose(0,94)
    assert(shot,why or "no shot")
    print(table.concat({"Lab94","preview",shot.unit,shot.target,shot.hp,shot.details,shot.upper or "-",
        shot.method,shot.p,shot.key},"|"))
    return finish94("preview")
end
local function tick(dt)
    elapsed,age=elapsed+dt,age+dt
    if elapsed>100 then return finish94("timeout") end
    if age<0.25 or UI.IsGameCoreBusy() or UI.IsProcessingMessages() then return end
    age=0
    if g.IsHotseat()~=true or g.IsNetworkMultiplayer()~=false or g.IsPlayByCloud()~=false
        or g.IsWorldBuilderEditor()~=false or g.IsSavedGame()~=true or UserConfiguration.IsAutoEndTurn()~=false then
        return finish94("mode")
    end
    local turn,id,phase=Game.GetCurrentGameTurn(),Game.GetLocalPlayer(),Game.GetCurrentTurnSegment()
    if turn==93 and seen==94 then return finish94("seat") end
    if seen~=turn then
        print("Lab94|phase|"..tostring(turn).."|"..tostring(id).."|"..tostring(phase).."|"..
            tostring(DB.MakeHash("TURNSEG_SINGLEPHASE")).."|"..tostring(DB.MakeHash("TURNSEG_SINGLEPLAYER")))
        seen=turn
    end
    if turn~=93 and turn~=94 or id~=0 and id~=-1 or Game.GetWinningTeam()~=nil then return finish94("seat") end
    if phase~=DB.MakeHash("TURNSEG_SINGLEPHASE") and phase~=DB.MakeHash("TURNSEG_SINGLEPLAYER") then
        return finish94("segment")
    end
    -- Engine reports the last committed turn before the new local hand opens.
    if turn==93 or id==-1 then return end
    local mismatch=duel.validate(true)
    if mismatch then return finish94(mismatch) end
    if PlayerConfigurations[0]:GetLeaderTypeName()~="LEADER_MENELIK"
        or PlayerConfigurations[1]:GetLeaderTypeName()~="LEADER_HAMMURABI"
        or not Players[0]:IsHuman() or not Players[1]:IsHuman() or Players[1]:IsTurnActive() then
        return finish94("players")
    end
    if not Players[0]:IsTurnActive() then return end
    if not Players[0]:IsTurnActiveComplete() or g.IsPaused() then
        LuaEvents.PvpLabPair_Start(0,94)
        return
    end
    inspect()
end
ContextPtr:SetUpdate(function(dt)
    local ok,why=pcall(tick,dt)
    if not ok then finish94(tostring(why)) end
end)
print("Lab94|context|"..tostring(g.IsSavedGame()))
ContextPtr:SetHide(false)
