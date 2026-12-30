-- Local experiment only. Never open the first or most recent file by default.
local used,request,saveType=false,nil,nil
local function localOnly()
    return Network.IsInSession()==false and g.IsNetworkMultiplayer()==false
        and g.IsPlayByCloud()==false and g.IsWorldBuilderEditor()==false
        and g.IsSavedGame()==false and g.GetGameState()==GameStateTypes.GAMESTATE_PREGAME
        and Modding.GetLastLoadError()==nil and UI.HasFeature("Multiplayer")==true
end
LuaEvents.FileListQueryResults.Add(function(files,id)
    if request==nil or id~=request then return end
    request=nil
    local function selectCopy()
        if not localOnly() or not fresh() or not files or saveType~=Network.GetGameConfigurationSaveType() then return end
        local found
        for _,f in ipairs(files) do
            if f.Location==SaveLocations.LOCAL_STORAGE and not f.IsDirectory and type(f.Name)=="string"
                and Path.GetFileNameWithoutExtension(f.Name)=="Lab94_9ca746fecf03d9f1" then
                if found or type(f.RequiredMods)~="table" then return end
                found=f
            end
        end
        if not found then return end
        local errors=Modding.CheckRequirements(found.RequiredMods,saveType)
        if errors~=nil and not errors.Success then return end
        return found
    end
    local file=selectCopy()
    if file then
        print("Lab94|load")
        LuaEvents.PvpLab94_Load()
        Network.LoadGame(file,ServerType.SERVER_TYPE_HOTSEAT)
    else print("Lab94|refuse|file") end
    UI.CloseFileListQuery(id)
end)
LuaEvents.UpdateFiraxisLiveState.Add(function()
    if used then return end
    used=true
    local menu=ContextPtr:LookUpControl("/FrontEnd/MainMenu")
    if not menu or menu:IsHidden() or not localOnly() then return end
    LuaEvents.ChangeMPLobbyMode(MPLobbyTypes.HOTSEAT)
    LuaEvents.MainMenu_RaiseHostGame()
    local wait=0
    ContextPtr:SetUpdate(function(dt)
        wait=wait+dt
        if wait<1 then return end
        ContextPtr:ClearUpdate()
        if ContextPtr:IsHidden() or not localOnly() or not fresh() then print("Lab94|refuse|mode");return end
        saveType=Network.GetGameConfigurationSaveType()
        if not saveType or saveType==SaveTypes.SINGLE_PLAYER then return end
        request=UI.QuerySaveGameList(SaveLocations.LOCAL_STORAGE,saveType,
            SaveLocationOptions.NORMAL+SaveLocationOptions.LOAD_METADATA)
        print("Lab94|query|"..tostring(request))
    end)
end)
