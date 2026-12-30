-- Called only after the native seat switch completes. Decode one hand at a time.
local function resume94(seat)
    if not session94() or Game.GetCurrentGameTurn()~=94 or Game.GetLocalPlayer()~=seat
        or (seat~=0 and seat~=1) or GameConfiguration.IsPaused()
        or not Players[seat]:IsTurnActiveComplete() or Players[1-seat]:IsTurnActive()
        or Game.GetCurrentTurnSegment()~=DB.MakeHash("TURNSEG_SINGLEPLAYER") then return end
    local restored,seed=read94(seat)
    local p=Players[seat]
    local count=0
    for _,city in p:GetCities():Members() do
        local pos=restored.known[city:GetID()]
        if not pos or pos.x~=city:GetX() or pos.y~=city:GetY() or city:GetOwner()~=seat then return end
        count=count+1
        print(table.concat({"Branch94","city",seat,city:GetID(),city:GetPopulation(),city:GetGrowth():GetFood(),
            city:GetYield(YieldTypes.FOOD),city:GetYield(YieldTypes.PRODUCTION)},"|"))
    end
    if count~=(seat==0 and 5 or 7) or seed~=(seat==0 and 1470971315 or 1382270172) then return end
    if seat==0 then
        local tech=GameInfo.Technologies[p:GetTechs():GetResearchingTech()]
        local civic=GameInfo.Civics[p:GetCulture():GetProgressingCivic()]
        if not tech or tech.TechnologyType~="TECH_GUNPOWDER" or not civic or civic.CivicType~="CIVIC_HUMANISM" then return end
        local shot=volley.choose(0,94)
        if not shot or not shot.options or not sameMenu94(shot.options) then return end
    end
    print(table.concat({"Branch94","resume",seat,seed,count},"|"))
    return restored,seed
end
