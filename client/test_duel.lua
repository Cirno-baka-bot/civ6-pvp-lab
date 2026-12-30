-- Isolated menu callbacks. The game, network, event delivery and UI are fixtures.
local chunks={}
local first=...
local input=(first and first.source or io.read("*a")):gsub("\r\n","\n")
for chunk in (input.."\n--NEXT--\n"):gmatch("(.-)\n%-%-NEXT%-%-\n") do
    chunks[#chunks+1]=chunk
end
assert(#chunks==9)
local legacy=first and not chunks[8]:find('"DWPangaea.lua"',1,true)
local function noop() end
local function no() return false end
local function zero() return 0 end
local function events()
    return setmetatable({},{__index=function(t,k)
        local callbacks={}
        local e=setmetatable({Add=function(fn) table.insert(callbacks,fn) end},
            {__call=function(_,...)
                for _,fn in ipairs(callbacks) do fn(...) end
            end})
        t[k]=e
        return e
    end})
end
local function run(mode,expected)
    local bus,ev=events(),events()
    local hosts,launched,writes,ads,humans=0,0,0,0,0
    local ready,session,visible=false,mode=="session",false
    local slot=mode=="locked" and 4 or 2
    local initialAI=arg[1]=="two-computers" and mode=="ok"
    local hostSlot=initialAI and 2 or 1
    local outcome,failed=nil,nil
    local options,world,params={},{},{}
    local function makeHash(s) return #s*1000+s:byte(-1) end
    local players={}
    for i=0,2 do
        players[i]={GetCivilizationLevelTypeID=function() return 1 end,
            GetTeam=function() return mode=="team" and 1 or -1 end,
            GetSlotStatus=function() return i==0 and hostSlot or slot end,
            SetSlotStatus=function(_,v)
                assert(v==1)
                if i==0 then assert(initialAI and hostSlot==2);hostSlot=v
                else assert(i==1 and slot==2);slot=v end
                humans=humans+1
            end,
            GetReady=function() return ready end, SetReady=function(_,v)
                assert(i==0 and v and not ready and session);ready=v
            end}
    end
    local config={
        SetToDefaults=function(v) assert(v==83) end,
        SetToDefaultGameName=function() options.GAME_NAME="test" end,
        GetGameState=function() return mode=="late" and 2 or 1 end,
        GetHiddenPlayerCount=zero,SetParticipatingPlayerCount=function(n) assert(n==2);options.count=n end,
        IsHotseat=function() return mode~="other" end, IsPlayByCloud=function() return mode=="cloud" end,
        IsNetworkMultiplayer=function() return mode=="network" end,IsSavedGame=function() return mode=="save" end,
        IsWorldBuilderEditor=function() return mode=="editor" end,
        GetValue=function(k) return options[k] end,SetValue=function(k,v)
            if v~=nil then writes=writes+1 end
            options[k]=v
        end,
        GetParticipatingPlayerIDs=function() return mode=="third" and {0,1,2} or {0,1} end,
        GetHumanPlayerIDs=function() return slot==1 and mode~="single" and {0,1} or {0} end}
    local map={GetValue=function(k) return world[k] end,SetValue=function(k,v)
        world[k]=v
        if k=="MAP_SCRIPT" and v=="DWPangaea.lua" then
            world.start=1 -- Hotseat retains the previous map's option.
            if first and not chunks[8]:find('"StartPosition"',1,true) then world.start=params.defaults.start end
            world.resources=params.defaults.resources
            options.SpawnRecalculation=mode~="no_bbs" and params.defaults.SpawnRecalculation==1
        end
        if mode=="wrong_map" and k=="MAP_SCRIPT" then world[k]="other" end
    end,SetMinMajorPlayers=noop,SetMaxMajorPlayers=noop,SetMinMinorPlayers=noop,SetMaxMinorPlayers=noop}
    local net={GetLocalPlayerID=zero,BroadcastPlayerInfo=noop,BroadcastGameConfig=noop,
        IsInSession=function() return session end,IsGameHost=function() return mode~="not_host" end,
        HostGame=function(id)
            hosts=hosts+1
            assert(id==81 and not session and hosts==1 and options.GAME_NAME=="test")
            if mode=="host_error" then error("fixture host failed") end
            session=true
            if mode=="drift" then options.TPT_NO_TRADING_LUXURIES=false end
        end,LaunchGame=function()
            launched=launched+1
            assert(ready and session and hosts==1 and launched==1)
        end}
    ev.SetGameEntryMethod=function(method) assert(method=="Host Multiplayer") end
    local function environment(room)
        local context={IsHidden=function() return room and not session or not room and not visible end,
            SetUpdate=function(self,fn) self.update=fn end,ClearUpdate=function(self) self.update=nil end}
        local env={ContextPtr=context,LuaEvents=bus,Events=ev,GameConfiguration=config,MapConfiguration=map,
            UserConfiguration={IsAutoEndTurn=function() return mode=="auto" end},
            PlayerConfigurations=players,Network=net,GameStateTypes={GAMESTATE_PREGAME=1},
            SlotStatus={SS_COMPUTER=2,SS_OPEN=3,SS_TAKEN=1},TeamTypes={NO_TEAM=-1},
            CivilizationLevelTypes={CIVILIZATION_LEVEL_FULL_CIV=1},ServerType={SERVER_TYPE_HOTSEAT=81},
            GameModeTypes={HOTSEAT=83},DB={MakeHash=makeHash},Locale={Bundle=function(s) return s end},
            SetupParameters_Log=noop,SetupParameters={},PopupPriority={Current=1},
            UIManager={QueuePopup=function() visible=true end},Close=noop,
            IsCloudInProgress=no,IsUseReadyCountdown=no,UpdatePlayerEntry=noop,CheckGameAutoStart=noop,
            Controls={ConfirmButton={IsHidden=no,IsDisabled=function() return mode=="disabled" end},
                ReadyButton={IsHidden=no,IsDisabled=function() return mode=="timeout" end}},
            RebuildPlayerParameters=noop,GameSetup_RefreshParameters=noop,GetGameParametersError=noop,
            type=type,ipairs=ipairs,table=table,tostring=tostring,tonumber=tonumber,
            print=function(msg)
                outcome=msg
                if first and msg:sub(1,6)=="DUEL1|" then print(msg) end
            end,
            pcall=function(...)
                local ok,err=pcall(...)
                if not ok then failed=err end
                return ok,err
            end}
        local function source(i) assert(load(chunks[i],"local-"..i,"t",env))() end
        env.include=function(file)
            if room then
                assert(file=="StagingRoom.lua")
                source(5)
                env.OnAdUpdate=function() ads=ads+1 end
                context:SetUpdate(env.OnAdUpdate)
                if mode~="base" then env.MPT_UpdateEnabledMods=noop end
                if mode=="missing" then env.Controls.ReadyButton=nil end
            else
                assert(file=="HostGame.lua")
                for i=1,4 do source(i) end
                source(6)
                bus.ChangeMPLobbyMode.Add(env.OnChangeMPLobbyMode)
                bus.MainMenu_RaiseHostGame.Add(env.OnRaiseHostGame)
                env.parameter=function(p,v)
                    p.Values={{Domain=p.Domain,Value=v,RawName=v}}
                    params[p.ParameterId]=p
                end
                source(7)
                params.defaults=env.board.defaults
                params.StartPosition.ReadOnly=mode=="locked_start"
                if legacy then params.Map.Values[1].Value="Pangaea.lua" end
                env.CachedQuery=function(_,_,size) assert(size=="MAPSIZE_DUEL");return {env.board} end
                params.CityStates={AllValues={1,2,3},Value=mode=="excluded" and {1} or {}}
                params.CityStateCount={Value=env.board.DefaultCityStates}
                if mode=="readonly" then params.Map.ReadOnly=true end
                if mode=="invalid" then params.Map.Values[1].Invalid=true end
                if mode=="trade" then params.TPT_NO_TRADING_LUXURIES=nil end
                env.g_GameParameters=setmetatable({Parameters=params,Stalled=mode=="stalled",
                    Config_WriteAuxParameterValues=env.GameParameters_WriteAuxParameterValues},
                    {__index=env.SetupParameters})
            end
        end
        source(room and 9 or 8)
        return env
    end
    local room,host=environment(true),environment(false)
    local h,r=host.ContextPtr,room.ContextPtr
    assert(r.update==room.OnAdUpdate)
    if mode~="idle" then host.OnHotSeat() end
    for frame=1,75 do
        if frame==4 and mode=="close" then visible=false end
        if h.update then h.update(0.5) end
        if mode=="leave" and session then ev.LeaveGameComplete() end
        if mode=="switch" and session then bus.ChangeMPLobbyMode("OTHER") end
        r.update(1)
    end
    assert(ads==75 and r.update==room.OnAdUpdate and not h.update,mode.." leaked update")
    local expectedHosts=({ok=true,missing=true,leave=true,switch=true,timeout=true,not_host=true,
        drift=true,host_error=true})[mode] and 1 or 0
    assert(hosts==expectedHosts and launched==(mode=="ok" and 1 or 0),
        mode.." "..tostring(outcome).." "..tostring(failed))
    if expected then
        assert(outcome=="DUEL1|"..expected,mode.." "..tostring(outcome).." "..tostring(failed))
    else assert(outcome==nil and writes==0) end
    if expected=="stop|mode" then assert(writes==0) end
    if mode=="ok" then
        if initialAI then assert(options.MPT_TIMER_MODE=="MPT_TIMER_MODE_OFF","MPT timer still active") end
        assert(options.count==2 and options.CITY_STATE_COUNT==3 and humans==(initialAI and 2 or 1))
        assert(world.MAP_SCRIPT==(legacy and "Pangaea.lua" or "DWPangaea.lua") and world.MAP_SIZE==makeHash("MAPSIZE_DUEL"))
        assert(legacy or options.GAME_REALISM==0 and options.SpawnRecalculation and world.start==2)
        assert(options.RULESET=="RULESET_EXPANSION_2" and options.GAME_SPEED_TYPE==makeHash("GAMESPEED_ONLINE"))
        assert(options.GAME_SYNC_RANDOM_SEED==841729 and world.RANDOM_SEED==381629)
        assert(options.VICTORY_CULTURE and options.VICTORY_CONQUEST and options.VICTORY_TECHNOLOGY)
        assert(options.VICTORY_RELIGIOUS==false and options.VICTORY_SCORE==false and options.VICTORY_DIPLOMATIC==false)
        assert(options.TPT_NO_MAKE_PEACE=="NO_MAKE_PEACE" and options.SETTINGS_DIPLOMATIC_DEAL=="SETTINGS_DEAL_CUSTOM")
        local trade=host.MPT_ResolveTradeRules()
        for _,key in ipairs({"Gold","Favor","Strategics","Luxuries","Cities","Captives","GreatWorks","Agreements"}) do
            assert(trade[key]==false,key)
        end
        if first then
            assert(ready and session and launched==1)
            return {game=config,world=map,hash=makeHash,ready=players[0].GetReady,
                    launched=launched,session=net.IsInSession,options=options}
        end
        options.SETTINGS_DIPLOMATIC_DEAL="SETTINGS_DEAL_ALONE"
        assert(host.MPT_ResolveTradeRules().Luxuries==true)
        session=false
        host.OnHotSeat()
        assert(not h.update and hosts==1 and launched==1)
    end
    print(mode.." "..(expected or "idle"))
end
if first then return run("ok","launch") end
run("ok","launch")
run("locked_start","stop|parameter_StartPosition")
run("no_bbs","stop|changed_SpawnRecalculation")
run("idle")
run("session")
for _,mode in ipairs({"auto","cloud","other","editor","save","network","late"}) do run(mode,"stop|mode") end
for _,pair in ipairs({{"base","room"},{"third","seats"},{"team","seats"},{"locked","slot"},{"single","humans"},
    {"close","closed"},{"disabled","blocked"},{"excluded","blocked"},{"readonly","parameter_Map"},
    {"wrong_map","parameter_Map"},{"invalid","parameter_Map"},{"trade","parameter_TPT_NO_TRADING_LUXURIES"},
    {"stalled","stalled"},{"leave","left"},{"switch","mode_changed"},{"missing","ready_api"},{"not_host","ready_seat"},
    {"drift","ready_rules"},{"timeout","ready_timeout"},{"host_error","setup_api"}}) do
    run(pair[1],"stop|"..pair[2])
end
