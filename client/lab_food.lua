-- Private observation in the one-off hotseat shell. Never send data to the controller.
do
    local function sample(seat,turn)
        local player=Players[seat]
        local visibility=PlayersVisibility[seat]
        local rows={}
        for _,city in player:GetCities():Members() do
            assert(city:GetOwner()==seat,"foreign city")
            local growth=city:GetGrowth()
            local people=city:GetCitizens()
            local tiles={}
            for _,id in ipairs(Map.GetCityPlots():GetPurchasedPlots(city)) do
                local plot=Map.GetPlotByIndex(id)
                local x,y=plot:GetX(),plot:GetY()
                if visibility:IsVisible(x,y) and plot:GetOwner()==seat then
                    local worked=people:IsPlotWorked(x,y)
                    assert(type(worked)=="boolean","work flag")
                    tiles[#tiles+1]=table.concat({id,worked and 1 or 0,plot:GetYield(YieldTypes.FOOD),
                                                  plot:GetYield(YieldTypes.PRODUCTION)},",")
                end
            end
            rows[#rows+1]=table.concat({"Food55",turn,seat,city:GetID(),city:GetPopulation(),
                growth:GetFood(),growth:GetGrowthThreshold(),city:GetYield(YieldTypes.FOOD),
                growth:GetFoodSurplus(),growth:GetOverallGrowthModifier(),growth:GetHousing(),
                growth:GetAmenities(),growth:GetAmenitiesNeeded(),city:GetYield(YieldTypes.PRODUCTION),
                table.concat(tiles,"/")},"|")
        end
        return rows
    end
    LuaEvents.PvpLabPair_Opening.Add(function(seat,turn)
        if (seat~=0 and seat~=1) or Game.GetLocalPlayer()~=seat or Game.GetCurrentGameTurn()~=turn
            or not GameConfiguration.IsHotseat() or GameConfiguration.IsNetworkMultiplayer()
            or GameConfiguration.IsPlayByCloud() or GameConfiguration.IsSavedGame()
            or GameConfiguration.GetValue("GAME_SYNC_RANDOM_SEED")~=trialGame
            or MapConfiguration.GetValue("RANDOM_SEED")~=trialMap or not Players[seat]:IsTurnActive() then return end
        local phase=Game.GetCurrentTurnSegment()
        if phase==DB.MakeHash("TURNSEG_WORLDCONGRESS_1") or phase==DB.MakeHash("TURNSEG_WORLDCONGRESS_2") then return end
        local ok,rows=pcall(sample,seat,turn)
        if not ok or Game.GetLocalPlayer()~=seat or Game.GetCurrentGameTurn()~=turn then
            print("Food55|refuse|"..turn.."|"..seat.."|"..(ok and "changed" or tostring(rows)))
            return
        end
        for _,line in ipairs(rows) do print(line) end
    end)
end
