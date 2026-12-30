-- Only attached in the isolated checkpoint experiment. No window or keyboard input.
local function session94()
    local g=GameConfiguration
    return g.IsSavedGame()==true and g.IsHotseat()==true and g.IsPlayByCloud()==false
        and g.IsNetworkMultiplayer()==false and g.IsWorldBuilderEditor()==false
        and g.GetValue("GAME_SYNC_RANDOM_SEED")==841729 and MapConfiguration.GetValue("RANDOM_SEED")==381629
        and PlayerConfigurations[0]:GetLeaderTypeName()=="LEADER_MENELIK"
        and PlayerConfigurations[1]:GetLeaderTypeName()=="LEADER_HAMMURABI"
end
local queued=false
local function close94()
    local turn=Game.GetCurrentGameTurn()
    if queued or not session94() or turn<94 or turn>151 then return end
    queued=true
    local elapsed=0
    ContextPtr:SetUpdate(function(dt)
        elapsed=elapsed+dt
        if elapsed<4 then return end
        ContextPtr:ClearUpdate()
        if not session94() or Game.GetCurrentGameTurn()~=turn then return end
        print("Lab94|exit|"..turn)
        Events.UserConfirmedClose()
    end)
end
