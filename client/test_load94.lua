local function check(mode)
    local function k(v) return function() return v end end
    local cb,list,step,room
    local opened,loaded,ready=false,0,0
    local env={
        ContextPtr={LookUpControl=k({IsHidden=k(false)}),IsHidden=k(false),
            SetUpdate=function(_,fn) step=fn end,ClearUpdate=function() step=nil end},
        g={IsNetworkMultiplayer=k(mode=="network"),IsPlayByCloud=k(false),IsWorldBuilderEditor=k(false),
            IsSavedGame=function() return opened end,GetGameState=k(1),IsHotseat=k(true)},
        GameStateTypes={GAMESTATE_PREGAME=1},MPLobbyTypes={HOTSEAT=4},ServerType={SERVER_TYPE_HOTSEAT=5},
        Network={IsInSession=function() return opened end,GetGameConfigurationSaveType=k(7),IsGameHost=k(true),
            GetLocalPlayerID=k(0),LoadGame=function(f,t) assert(t==5);opened=true;loaded=loaded+1 end},
        SaveLocations={LOCAL_STORAGE=3},SaveTypes={SINGLE_PLAYER=6},SaveLocationOptions={NORMAL=2,LOAD_METADATA=10},
        LuaEvents={FileListQueryResults={Add=function(f) list=f end},UpdateFiraxisLiveState={Add=function(f) cb=f end},
            ChangeMPLobbyMode=k(),MainMenu_RaiseHostGame=k(),PvpLab94_Load=setmetatable({Add=function(f) room=f end},
                {__call=function() room() end})},
        Modding={GetLastLoadError=k(nil),CheckRequirements=k({Success=mode~="mods"})},
        Path={GetFileNameWithoutExtension=function(s) return (s:gsub("%.Civ6Save$","")) end},
        UI={HasFeature=k(true),QuerySaveGameList=k(42),CloseFileListQuery=k()},
        fresh=k(true),humans=k(true),duel={validate=k(mode=="rules" and "Map" or nil)},
        OnReadyButton=function() ready=ready+1 end,OnAdUpdate=k(),MPT_UpdateEnabledMods=k(),
        PlayerConfigurations={[0]={GetReady=k(false)}},Controls={ReadyButton={IsHidden=k(false),IsDisabled=k(false)}},
        UserConfiguration={IsAutoEndTurn=k(false)}
    }
    setmetatable(env,{__index=_G})
    assert(loadfile("client/lab_room94.lua","t",env))()
    assert(loadfile("client/lab_load94.lua","t",env))()
    cb();cb()
    if step then step(2) end
    local file={Location=3,Name=mode=="wrong" and "other.Civ6Save" or "Lab94_9ca746fecf03d9f1.Civ6Save",RequiredMods={}}
    local files={file,mode=="duplicate" and file or nil}
    list(files,13);assert(loaded==0)
    list(files,42);list(files,42)
    if step then step(1);step(1);step(1) end
    assert(loaded==((mode=="ok" or mode=="rules") and 1 or 0))
    assert(ready==(mode=="ok" and 1 or 0))
end
for _,mode in ipairs({"network","wrong","duplicate","mods","rules","ok"}) do check(mode) end
