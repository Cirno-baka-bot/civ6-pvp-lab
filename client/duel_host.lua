-- Observe only a fresh MainMenu -> HOTSEAT request. Never join an existing room.
local lobby,used,active,accepted=nil,false,false,false
local index,elapsed,stable,converted=1,0,false,{}
local function stop(why)
    active=false
    ContextPtr:ClearUpdate()
    if stable then LuaEvents.PvpLabDuel_Cancel() end
    status("stop|"..why)
end

local function setOption(row)
    local p=g_GameParameters.Parameters[row[1]]
    if not p or p.ConfigurationGroup~=row[2] or p.ConfigurationId~=row[3] or p.Array
        or (p.Hash==true)~=(row[5]==true) then return false end
    if duel.matches(row) then return true end
    if p.ReadOnly or p.Enabled==false or not g_GameParameters:Config_CanWriteParameter(p) then return false end
    local v=row[4]
    if type(v)=="string" or row[1]=="StartPosition" then
        local entry=nil
        for _,item in ipairs(p.Values or {}) do
            if item.Value==v and not item.Invalid then
                if entry then return false end
                entry=item
            end
        end
        if not entry then return false end
        v=entry
    end
    g_GameParameters:SetParameterValue(p,v)
    GameSetup_RefreshParameters()
    return duel.matches(row)
end

local function setup(dt)
    elapsed=elapsed+dt
    if elapsed>30 then return stop("timeout") end
    if lobby~=MPLobbyTypes.HOTSEAT or not fresh() or Network.IsInSession()~=false
        or UserConfiguration.IsAutoEndTurn()~=false then return stop("mode") end
    if ContextPtr:IsHidden() then
        if index>1 then return stop("closed") end
        return
    end
    if not g_GameParameters or not g_GameParameters.Parameters then return end
    if g_GameParameters.Stalled then return stop("stalled") end
    local option=duel.settings[index]
    if option then
        if not setOption(option) then return stop("parameter_"..option[1]) end
        index=index+1
        return
    end
    local reason=duel.validate(false)
    if reason then return stop("changed_"..reason) end
    local players=seats()
    if not players then return stop("seats") end
    for id=0,1 do
        local slot=players[id]:GetSlotStatus()
        if slot~=SlotStatus.SS_TAKEN then
            -- Fresh local duels may start with two computer slots, including seat zero.
            if converted[id] or (slot~=SlotStatus.SS_COMPUTER and (id~=1 or slot~=SlotStatus.SS_OPEN)) then
                return stop("slot")
            end
            converted[id]=true
            players[id]:SetSlotStatus(SlotStatus.SS_TAKEN)
            RebuildPlayerParameters(true)
            GameSetup_RefreshParameters()
            return
        end
    end
    if not humans() then return stop("humans") end
    if Controls.ConfirmButton:IsHidden() or Controls.ConfirmButton:IsDisabled() or GetGameParametersError()
        or not (AreNoCityStatesInGame() or AreAllCityStateSlotsUsed()) then return stop("blocked") end
    if not stable then stable=true;return end
    local name=g.GetValue("GAME_NAME")
    if not name or #name==0 then g.SetToDefaultGameName() end
    accepted=false
    LuaEvents.PvpLabDuel_Arm(trial.game,trial.map)
    if not active or not accepted or not fresh() or Network.IsInSession()~=false or not humans() or duel.validate(false)
        or lobby~=MPLobbyTypes.HOTSEAT then return stop("room") end
    active=false
    ContextPtr:ClearUpdate()
    status("host")
    HostGame(ServerType.SERVER_TYPE_HOTSEAT)
end

LuaEvents.PvpLabDuel_Armed.Add(function(game,map)
    if active and stable and game==trial.game and map==trial.map then accepted=true end
end)
LuaEvents.ChangeMPLobbyMode.Add(function(value)
    lobby=value
    if active and value~=MPLobbyTypes.HOTSEAT then stop("mode_changed") end
end)
LuaEvents.MainMenu_RaiseHostGame.Add(function()
    if used or lobby~=MPLobbyTypes.HOTSEAT or Network.IsInSession()~=false then return end
    active,used=true,true
    status("setup")
    ContextPtr:SetUpdate(function(dt)
        if active and not pcall(setup,dt) then stop("setup_api") end
    end)
end)
