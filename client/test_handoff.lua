-- Execute the installed PlayerChange context with delayed presentation.
-- Only synthetic controls and synthetic player configurations are provided.
return function(native,change,actions,event,locked,accept,mode)
    local function noop() end
    local function control()
        local hidden,disabled=true,false
        return {
            IsHidden=function() return hidden end,IsDisabled=function() return disabled end,
            SetHide=function(_,b) hidden=b end,SetDisabled=function(_,b) disabled=b end,
            SetToBeginning=noop,Play=noop,SetText=noop,TakeFocus=noop,
            RegisterStringChangedCallback=noop,RegisterCommitCallback=noop,
            RegisterCallback=noop,CalculateSize=noop,ReprocessAnchoring=noop}
    end
    local controls={}
    for _,name in ipairs({"PasswordEntry","PasswordStack","PopupAlphaIn","PopupSlideIn","OkButton",
            "MenuButton","SaveButton","BottomButtonsStack","PlayerChangingText","TitleText"}) do
        controls[name]=control()
    end
    local hidden,show,queued=true,nil,false
    local pauses={[0]=false,[1]=false}
    local configs={}
    for i=0,1 do
        configs[i]={
            GetPlayerName=function() return "test" end,
            GetHotseatPassword=function() return locked and "locked" or "" end,
            GetWantsPause=function() return pauses[i] end,
            SetWantsPause=function(_,b) assert(Game.GetLocalPlayer()==i);pauses[i]=b end}
    end
    local hooks={LocalPlayerTurnBegin=event(),LocalPlayerTurnEnd=event(),LoadScreenClose=event(),
        TeamVictory=event(),PlayerDestroyed=event(),UserRequestClose=event()}
    actions.PlayerChange_Show=event()
    actions.EndGameMenu_OneMoreTurn=event()
    actions.EndGameMenu_ViewingPlayerDefeat=event()
    local context={IsHidden=function() return hidden end,SetInputHandler=noop,
        SetShowHandler=function(_,fn) show=fn end}
    local manager={
        QueuePopup=function(_,c) assert(c==context);queued=true end,
        DequeuePopup=function(_,c)
            assert(c==context and not hidden and not pauses[Game.GetLocalPlayer()] and not locked)
            hidden=true
            accept()
        end}
    local env={print=noop,Controls=controls,ContextPtr=context,Players=Players,PlayerConfigurations=configs,
        LuaEvents=actions,Events=hooks,Game=Game,GameConfiguration=GameConfiguration,MapConfiguration=MapConfiguration,
        Locale={Lookup=noop,ToUpper=noop},Network={BroadcastPlayerInfo=noop},UIManager=manager,
        EffectsManager={PauseAllEffects=noop,ResumeAllEffects=noop},Mouse={eLClick=1},PopupPriority={PlayerChange=1}}
    env.include=function(name,all)
        if name=="PopupPriorityLoader_" and all then return end
        assert(name=="PlayerChange.lua")
        assert(load(native,"local PlayerChange.lua","t",env))()
    end
    assert(loadfile(change,"t",env))()
    local function display()
        assert(queued and hidden and show)
        hidden,queued=false,false
        show()
    end
    local first=true
    local loadDone=NativeLaunch and NativeLaunch(LaunchSource,mode,hooks)
    local function update(ticks)
        if mode=="native_manual" and first and ticks>2 then return end
        if first and mode=="native_slow" then ticks=ticks-180 end
        if first and mode=="native_stalled" then ticks=ticks-500 end
        if ticks==2 then
            if not first then display()
            elseif loadDone then assert(loadDone()==(mode~="native_manual"))
            else hooks.LoadScreenClose() end
        elseif ticks==4 then
            if first then display();first=false else hooks.LocalPlayerTurnBegin() end
            assert(pauses[Game.GetLocalPlayer()] and not controls.PopupAlphaIn:IsHidden())
            assert(controls.PasswordStack:IsHidden()==not locked)
        end
    end
    local function leave()
        assert(hidden and not pauses[Game.GetLocalPlayer()])
        hooks.LocalPlayerTurnEnd()
    end
    return {update=update,leave=leave}
end
