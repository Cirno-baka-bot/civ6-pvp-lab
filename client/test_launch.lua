-- MainMenu -> local host -> ready -> LoadScreen. No networking, game or UI.
return function(source,mode,hooks)
    local function noop() end
    local function yes() return true end
    local function no() return false end
    local function zero() return 0 end
    local state,ready,closed,button="menu",false,false,false
    local function change(from,to)
        assert(state==from,state.." expected "..from)
        state=to
    end
    local controls={
        BackgroundImage={UnloadTexture=noop},Portrait={UnloadTexture=noop},
        ActivateButton={RegisterCallback=noop,SetHide=function(_,hide) button=not hide end},
        LoadingContainer={SetHide=noop},FadeAnim={SetToBeginning=noop,Play=noop},
        StartLabelButton={SetText=noop,RegisterCallback=noop}}
    local config={
        IsPlayByCloud=no,IsWorldBuilderEditor=no,IsSavedGame=no,IsHotseat=yes,
        IsAnyMultiplayer=function() return mode~="native_manual" and mode~="native_auto" end,
        GetValue=function(key) assert(key=="GAME_NAME");return "local_test" end}
    local actor={GetReady=function() return ready end,SetReady=function(_,v)
        assert(v==true and state=="staging" and not ready)
        ready=true
    end}
    local events={SetGameEntryMethod=function(method)
        assert(method=="Host Multiplayer");change("setup","host")
    end,LoadScreenClose=function()
        assert(not closed and state=="launched")
        closed=true
        hooks.LoadScreenClose()
    end,InputActionTriggered={Add=noop}}
    local env={print=noop,tostring=tostring,PlayerConfigurations={[0]=actor},GameConfiguration=config,
        ServerType={SERVER_TYPE_HOTSEAT=81,SERVER_TYPE_NONE=82},GameModeTypes={HOTSEAT=83,SINGLEPLAYER=84},
        IsCloudInProgress=no,IsUseReadyCountdown=no,UpdatePlayerEntry=noop,CheckGameAutoStart=noop,
        AreNoCityStatesInGame=no,AreAllCityStateSlotsUsed=yes,Close=noop,Events=events,Controls=controls,
        Network={GetLocalPlayerID=zero,BroadcastPlayerInfo=noop,HostGame=function(id)
            assert(id==81);change("host","staging")
        end,LaunchGame=function() assert(ready);change("staging","launched") end},
        UI={SetExitOnClose=noop,PlaySound=noop,StartStopMenuMusic=noop},
        UIManager={SetUICursor=noop,DequeuePopup=function() assert(closed);change("launched","world") end},
        Mouse={eMouseEnter=1,eLClick=2},Input={SetActiveContext=noop},InputContext={World=1,Ready=2},
        ContextPtr={SetInputHandler=noop},UILens={IsPlayerLensSetToActive=no},Locale={Lookup=noop},
        Automation={IsAutoStartEnabled=function() return mode=="native_auto" end}}
    env.LuaEvents={ChangeMPLobbyMode=function(name)
        assert(name=="HOTSEAT" and env.GameModeTypeForMPLobbyType(name)==83)
        change("menu","hotseat")
        env.m_lobbyModeName=name
    end,MainMenu_RaiseHostGame=function() change("hotseat","setup") end}
    local shared,base,mpt=source:match("^(.-)\n%-%-ROOM%-%-\n(.-)\n%-%-ROOM%-%-\n(.*)$")
    assert(load(shared.."\n"..(mode=="native_base" and base or mpt),"installed hotseat callbacks","t",env))()
    if FirstMenu then
        assert(FirstMenu.ready() and FirstMenu.launched==1 and FirstMenu.session())
        state,ready="launched",true
        env.GameConfiguration=GameConfiguration
        env.GameConfiguration.IsAnyMultiplayer=function() return FirstMenu.session() end
    else
        env.OnHotSeat()
        env.OnConfirmClick()
        env.OnReadyButton()
    end
    assert(state=="launched" and ready and not closed)
    return function()
        env.OnLoadGameViewStateDone()
        if mode=="native_manual" then
            assert(button and not closed and state=="launched")
            return false
        end
        assert(state=="world" and closed and button==(mode=="native_auto"))
        return true
    end
end
