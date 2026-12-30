local used=false
LuaEvents.PvpLab94_Load.Add(function()
    if used or not fresh() or Network.IsInSession()~=false or type(OnAdUpdate)~="function"
        or type(MPT_UpdateEnabledMods)~="function" or type(OnReadyButton)~="function" then return end
    used=true
    local wait,stable=0,false
    print("Lab94|armed")
    ContextPtr:SetUpdate(function(dt)
        OnAdUpdate(dt)
        wait=wait+dt
        if wait>40 then ContextPtr:SetUpdate(OnAdUpdate);print("Lab94|refuse|timeout");return end
        if not Network.IsInSession() or ContextPtr:IsHidden() then return end
        if g.IsSavedGame()~=true or g.IsHotseat()~=true or g.IsNetworkMultiplayer()~=false
            or g.IsPlayByCloud()~=false or g.IsWorldBuilderEditor()~=false
            or not Network.IsGameHost() or Network.GetLocalPlayerID()~=0 or not humans()
            or UserConfiguration.IsAutoEndTurn()~=false or duel.validate(false) then
            ContextPtr:SetUpdate(OnAdUpdate)
            print("Lab94|refuse|room|"..tostring(g.IsSavedGame()).."|"..tostring(duel.validate(false)))
            return
        end
        if Controls.ReadyButton:IsHidden() or Controls.ReadyButton:IsDisabled()
            or PlayerConfigurations[0]:GetReady()~=false then stable=false;return end
        if not stable then stable=true;return end
        ContextPtr:SetUpdate(OnAdUpdate)
        print("Lab94|ready")
        OnReadyButton()
    end)
end)
