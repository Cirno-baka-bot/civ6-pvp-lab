-- Long protocol fixtures. Endings are injected events, never game results.
return function(play,own,order,unit,k,members,mode,rows)
    local seat,turn=Game.GetLocalPlayer,Game.GetCurrentGameTurn
    local beliefs={}
    for i,name in ipairs({"DIVINE_SPARK","GOD_OF_THE_SEA","GOD_OF_THE_FORGE","FERTILITY_RITES","TITHE"}) do
        beliefs[i]={Index=i,Hash=600+i,BeliefType="BELIEF_"..name,
            BeliefClassType=i==5 and "BELIEF_CLASS_FOUNDER" or "BELIEF_CLASS_PANTHEON"}
    end
    GameInfo.Beliefs=setmetatable(beliefs,{__call=rows(beliefs)})
    local claimed,attempts={},0
    local function run(name,suffix,n)
        claimed,attempts={},0
        return play(name,suffix,n)
    end
    local base=GameConfiguration.GetValue
    GameConfiguration.GetValue=function(name)
        if name=="NO_WAIT_PANTHEON" then return mode()=="culture" and 1 or 0 end
        return base(name)
    end
    local checks=0
    local religion={GetMinimumFaithNextPantheon=k(25),IsInSomeReligion=function(_,i) return i==3 end,
        IsInSomePantheon=function(_,i)
            if i==1 and mode()=="taken" then checks=checks+1;return checks>1 end
            return i==4 or claimed[i]==true or mode()=="none"
        end}
    Game.GetReligion=k(religion)
    for id=0,1 do
        Players[id].GetReligion=function()
            local s=own(id)
            return {GetPantheon=function() return s.belief or -1 end,
                CanCreatePantheon=k(turn()>=7 and mode()~="culture"),
                GetFaithBalance=k(turn()>=7 and 25 or 24)}
        end
    end
    local send=UI.RequestPlayerOperation
    PlayerOperations.FOUND_PANTHEON=9
    PlayerOperations.PARAM_BELIEF_TYPE=10
    UI.RequestPlayerOperation=function(id,op,args)
        if op~=9 then return send(id,op,args) end
        local i=args[10]-600
        assert(id==seat() and turn()==7 and args[6]==7 and i==1+id and not claimed[i])
        for _,source in ipairs(PantheonChecks or {}) do
            local calls=0
            local env={GameInfo={Beliefs=beliefs},PlayerOperations=PlayerOperations,Game={GetLocalPlayer=seat},
                m_pGameReligion=religion,DATA_FIELD_BELIEF_INDEX="index",m_uiSelectedBeliefInstance={index=i},
                Close=k(nil),LuaEvents={PantheonChooser_OpenReligionPanel=k(nil)},
                UI={PlaySound=k(nil),RequestPlayerOperation=function(who,action,params)
                    assert(who==id and action==op and params[10]==args[10] and params[6]==args[6])
                    calls=calls+1
                end}}
            assert(load(source,"installed chooser","t",env))()
            for j,row in ipairs(beliefs) do
                assert(env.CanSelectBelief(row)==(j<=2 and not claimed[j]))
            end
            env.ConfirmPantheon()
            assert(calls==1)
        end
        local s=order()
        attempts=attempts+1
        if mode()=="lost_belief" then return end
        s.belief=mode()=="wrong_belief" and 2 or i
        claimed[i]=true
    end
    GameInfo.Victories[4]={VictoryType="VICTORY_CULTURE"}
    local win,pass,request=Game.GetWinningTeam,UI.RequestAction,UnitManager.RequestOperation
    local result=false
    Game.GetWinningTeam=function()
        if result then return 15,4 end
        return win()
    end
    UI.RequestAction=function(...)
        assert(not result)
        if mode()=="culture" and turn()==12 and seat()==1 then
            result=true
            Events.TeamVictory(15,4)
        end
        pass(...)
    end
    UnitManager.RequestOperation=function(...)
        assert(not result)
        request(...)
        if mode()=="interrupted" and turn()==12 and seat()==0 then
            result=true
            Events.TeamVictory(15,4)
        end
    end
    if FirstMenu then
        Game.IsVictoryEnabled=function(name) return GameConfiguration.GetValue(name) end
        local log=run("native",FirstMenu.expected or "|cutoff",FirstMenu.expected and 0 or 22)
        if FirstMenu.expected then assert(not log:find("|sent|",1,true)) end
        return log
    end
    run("online",nil,0)
    if HasPvpMap then
        for name,why in pairs({fallback="placement",safe="balance",distance="distance"}) do
            local log=run(name,"|duel_bbs_"..why,0)
            assert(not log:find("|sent|",1,true))
        end
    end
    if HasDuel then
        for name,why in pairs({world="Map",trade="TPT_NO_TRADING_LUXURIES",peace="peace_turns",
           drift="TPT_NO_TRADING_LUXURIES",score="VICTORY_DIPLOMATIC"}) do
            local log=run(name,"|duel_"..why,0)
            assert(not log:find("|sent|",1,true))
        end
        local actions=GameInfo.DiplomaticActions
        GameInfo.DiplomaticActions=rows({{DiplomaticActionType="DIPLOACTION_PROPOSE_PEACE_DEAL"}})
        run("peace_action","|duel_peace_action",0)
        GameInfo.DiplomaticActions=actions
    end
    if HasSessionCheck then
        for i,id in ipairs({"3344571433","3475004450","3475173328","2673025199","3804214074","3259466135"}) do
            run("mod_remove_"..i,"|mod_missing_"..id,0)
        end
        for name,reason in pairs({mod_remove_7="mod_context",mod_remove_8="mod_context",mod_api="mod_api",
            mod_duplicate="mod_duplicate",mod_malformed="mod_entry",mod_changed="mod_missing_3804214074",
            mod_unknown="mod_unknown",mod_extra="mod_extra",mod_ruleset="ruleset",mod_xp="ruleset"}) do
            run(name,"|"..reason,0)
        end
    end
    run("password","|timeout",0)
    run("clock_limit","|timeout",nil)
    run("none","|no_belief",12)
    run("taken","|belief_changed",12)
    assert(attempts==0)
    run("wrong_belief","|mismatch",12)
    run("lost_belief","|timeout",12)
    assert(attempts==1)
    local blocked=run("blocked","|blocker",0)
    assert(blocked:find("|blocked|UNKNOWN|1",1,true))
    local delayed=run("late","|terminal|0|VICTORY_CONQUEST|-",24)
    local border=nil
    if arg[8] then
        border=run("border","|terminal|0|VICTORY_CONQUEST|-",24)
        assert(border:find("|contact|",1,true) and border:find("|search|",1,true))
        local missing=run("no_war","|timeout",20)
        local _,sent=missing:gsub("|sent|declare|","")
        assert(sent==1 and not missing:find("|search|",1,true))
        local stale=run("edge_changed","|api",20)
        assert(not stale:find("|sent|declare|",1,true))
        for _,which in ipairs({"invalid","unmet","fog_edge"}) do
            local safe=run(which,"|cutoff",300)
            assert(not safe:find("|sent|declare|",1,true))
        end
    end
    GameInfo.GameCapabilities={CAPABILITY_DIPLOMACY_DEALS={}}
    local iron={Index=2,ResourceType="RESOURCE_IRON",ResourceClassType="RESOURCECLASS_STRATEGIC"}
    GameInfo.Resources=setmetatable({RESOURCE_IRON=iron,[2]=iron},{__call=rows({iron})})
    for id=0,1 do Players[id].IsBarbarian=k(false) end
    PlayerManager.GetAliveMajors=k({Players[0],Players[1]})
    DealDirection={OUTGOING=1}
    DealItemTypes={RESOURCES=3}
    DealManager={GetWorkingDeal=function(dir,a,b)
        assert(dir==1 and seat()==a and b==1-a)
        return b
    end,GetPossibleDealItems=function(a,b,kind,deal)
        assert(a==b and b==deal and kind==3 and b==1-seat())
        return {{ForType=2,MaxAmount=180+10*b-turn()}}
    end}
    local full=run("long","|cutoff",300)
    assert(attempts==2)
    if NativeHandoff then
        run("native_locked","|timeout",0)
        assert(run("native","|cutoff",300)==full)
        local source=assert(io.open(arg[1],"r"))
        local congress=source:read("*a"):find("local congress=(function()",1,true)
        source:close()
        if congress then
            local log=run("native_congress","|cutoff",300)
            assert(log:find("Congress|submitted|61|2|1|0",1,true))
            assert(log:gsub("Congress|[^\n]+\n","")==full)
        end
        if NativeLaunch then
            assert(run("native_base","|cutoff",300)==full)
            assert(run("native_auto","|cutoff",300)==full)
            run("native_manual","|timeout",0)
            assert(run("native_slow","|cutoff",300)==full)
            run("native_stalled","|timeout",0)
        end
    end
    run("saved",nil,0)
    run("editor",nil,0)
    run("premature","|timeout",0)
    if arg[8] then assert(not full:find("|sent|declare|",1,true)) end
    local culture=run("culture","|terminal|1|VICTORY_CULTURE|-",24)
    result=false
    local interrupted=run("interrupted","|terminal|1|VICTORY_CULTURE|skip",22)
    return table.concat({full,culture,interrupted,delayed,border},"#SESSION#")
end
