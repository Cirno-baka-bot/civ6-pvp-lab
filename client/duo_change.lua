-- Load the installed context. The native Return handler decides whether a no-password
-- hotseat can proceed. Never touch password fields or dismiss any popup directly.
include("PlayerChange.lua")
if GameConfiguration.IsHotseat() then
    local lastSeat,lastTurn
    LuaEvents.PvpLabPair_Start.Add(function(seat,turn)
        if lastSeat==seat and lastTurn==turn then return end
        if GameConfiguration.IsHotseat()~=true or GameConfiguration.IsNetworkMultiplayer()~=false
           or GameConfiguration.IsPlayByCloud()~=false
           or not GameConfiguration.IsSavedGame or GameConfiguration.IsSavedGame()~=false
           or not GameConfiguration.IsWorldBuilderEditor or GameConfiguration.IsWorldBuilderEditor()~=false
           or GameConfiguration.GetValue("GAME_SYNC_RANDOM_SEED")~=trialGame
           or MapConfiguration.GetValue("RANDOM_SEED")~=trialMap
           or Game.GetLocalPlayer()~=seat or Game.GetCurrentGameTurn()~=turn
           or ContextPtr:IsHidden() or Controls.PopupAlphaIn:IsHidden()
           or not Controls.PasswordStack:IsHidden() or Controls.OkButton:IsDisabled()
           or Controls.OkButton:IsHidden() or not Players[seat]:IsTurnActive() then return end
        lastSeat,lastTurn=seat,turn
        LuaEvents.PvpLabPair_Opening(seat,turn)
        OnKeyUp_Return()
    end)
end
