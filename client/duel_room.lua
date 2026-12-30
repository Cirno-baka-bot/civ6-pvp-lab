-- Keep the MPT staging room's existing update handler. Never replace a base or unknown handler.
local armed,used,wait,shown,ready=false,false,0,false,false
local function restore()
    armed=false
    ContextPtr:SetUpdate(OnAdUpdate)
end
local function cancel(why)
    restore()
    status("stop|"..why)
end
local function poll(dt)
    wait=wait+dt
    if wait>30 then return cancel("ready_timeout") end
    if not fresh() or duel.validate(false) or not humans() or UserConfiguration.IsAutoEndTurn()~=false then
        return cancel("ready_rules")
    end
    if not Network.IsInSession() or ContextPtr:IsHidden() then
        if shown then cancel("room_closed") end
        return
    end
    shown=true
    if not Network.IsGameHost() or Network.GetLocalPlayerID()~=0 or PlayerConfigurations[0]:GetReady()~=false then
        return cancel("ready_seat")
    end
    if Controls.ReadyButton:IsHidden() or Controls.ReadyButton:IsDisabled() then ready=false;return end
    if not ready then ready=true;return end
    restore()
    status("launch")
    OnReadyButton()
end
if type(OnAdUpdate)=="function" and type(OnReadyButton)=="function" and type(MPT_UpdateEnabledMods)=="function" then
    LuaEvents.PvpLabDuel_Arm.Add(function(game,map)
        if used or game~=trial.game or map~=trial.map or Network.IsInSession()~=false
            or not fresh() or not humans() or duel.validate(false) then return end
        used,armed=true,true
        ContextPtr:SetUpdate(function(dt)
            OnAdUpdate(dt)
            if armed and not pcall(poll,dt) then cancel("ready_api") end
        end)
        LuaEvents.PvpLabDuel_Armed(game,map)
    end)
    LuaEvents.PvpLabDuel_Cancel.Add(function()
        if armed then cancel("host_cancelled") end
    end)
    LuaEvents.ChangeMPLobbyMode.Add(function()
        if armed then cancel("mode_changed") end
    end)
    Events.MultiplayerGameAbandoned.Add(function()
        if armed then cancel("abandoned") end
    end)
    Events.LeaveGameComplete.Add(function()
        if armed then cancel("left") end
    end)
end
