-- Local one-shot. MainMenu.OnShow fires this after restoring the new-game defaults.
do
    local attempted=false
    LuaEvents.UpdateFiraxisLiveState.Add(function()
        if attempted then return end
        attempted=true
        local menu=ContextPtr:LookUpControl("/FrontEnd/MainMenu")
        if not menu or menu:IsHidden() or Modding.GetLastLoadError()~=nil
            or UI.HasFeature("Multiplayer")~=true or Network.IsInSession()~=false
            or GameConfiguration.IsSavedGame()~=false or GameConfiguration.IsWorldBuilderEditor()~=false
            or GameConfiguration.IsPlayByCloud()~=false or GameConfiguration.IsNetworkMultiplayer()~=false
            or GameConfiguration.GetGameState()~=GameStateTypes.GAMESTATE_PREGAME
            or active or used then
            print("LabMenu54|refused")
            return
        end
        print("LabMenu54|enter")
        LuaEvents.ChangeMPLobbyMode(MPLobbyTypes.HOTSEAT)
        LuaEvents.MainMenu_RaiseHostGame()
    end)
end
