-- Controlled second turn. Installed MPT is limited to the candidate menus below.
return function(play,own,order,unit,k,members,mode,rows)
    local seat,turn=Game.GetLocalPlayer,Game.GetCurrentGameTurn
    Game.GetReligion=k({})
    for id=0,1 do Players[id].GetReligion=k({GetPantheon=k(-1),CanCreatePantheon=k(false)}) end
    local techs,civics=GameInfo.Technologies,GameInfo.Civics
    local arch,sail=techs.TECH_ARCHERY.Index,techs.TECH_SAILING.Index
    local craft,trade=civics.CIVIC_CRAFTSMANSHIP.Index,civics.CIVIC_FOREIGN_TRADE.Index
    local code=civics.CIVIC_CODE_OF_LAWS.Index
    local function stale() return mode():match("^stale_")~=nil end
    local function boosted() return mode():match("^boost_")~=nil end
    local blocking=NotificationManager.GetFirstEndTurnBlocking
    EndTurnBlockingTypes.ENDTURN_BLOCKING_CIVIC=57
    EndTurnBlockingTypes.ENDTURN_BLOCKING_RESEARCH=58
    NotificationManager.GetFirstEndTurnBlocking=function(id)
        if stale() and id==0 and turn()==2 and own(id).civic==code then return 57 end
        if boosted() and id==0 and turn()==2 and own(id).tech==sail then return 58 end
        return blocking(id)
    end
    local function inject(t,c,s)
        if IdleSource=="" then s.tech,s.civic=sail,trade;return end
        local callback
        local id=0
        local p={GetTechs=k(t),GetCulture=k(c),IsHuman=k(true)}
        local env={table=table,pairs=pairs,ipairs=ipairs,print=k(nil),GameInfo=GameInfo,
            Game=Game,GameConfiguration=GameConfiguration,Players={[id]=p},
            PlayerManager={GetAliveMajorIDs=k({id})},PlayerConfigurations=PlayerConfigurations,
            GameEvents={OnGameTurnStarted={Add=function(fn) callback=fn end}}}
        assert(load(IdleSource,"installed MPT","t",env))()
        callback()
        assert(s.tech==sail and s.civic==trade)
    end
    local player=Players[0]
    local origTech,origCulture=player.GetTechs,player.GetCulture
    local function queue(idx,other)
        if mode()=="queued" then return {idx,other} end
        if mode()=="unknown_queue" then return {} end
        return {idx}
    end
    function player:GetCulture()
        local c=origCulture(self)
        if turn()~=2 then
            c.HasCivic,c.GetCivicQueue,c.GetCulturalProgress=k(false),k({}),k(0)
            return c
        end
        local s=own(0)
        c.HasCivic=function(_,i) return i==code and mode()~="unfinished" and mode()~="stale_unfinished" end
        c.CanProgress=function(_,i) return i==craft or i==trade end
        c.GetCultureCost=function(_,i) return i==trade and 60 or 40 end
        c.GetCulturalProgress=function(_,i) return mode()=="progress" and i==trade and 1 or 0 end
        c.GetCivicQueue=function()
            if mode()=="stale_tail" then return {code,trade} end
            if mode()=="stale_empty" then return {} end
            return queue(s.civic,craft)
        end
        c.SetProgressingCivic=function(_,i) assert(s.civic==-1);s.civic=i end
        return c
    end
    function player:GetTechs()
        local t=origTech(self)
        if turn()~=2 then t.GetResearchQueue=k({});return t end
        local s=own(0)
        t.CanResearch=function(_,i) return i==arch or i==sail end
        t.GetResearchCost=function(_,i) return i==sail and 80 or 50 end
        t.GetResearchProgress=function(_,i) return (mode()=="progress" or boosted()) and i==sail and 1 or 0 end
        t.GetResearchQueue=function()
            s.reads=(s.reads or 0)+1
            if mode()=="boost_empty" then return {} end
            if mode()=="boost_tail" or (mode()=="boost_race" and s.reads>1) then return {s.tech,arch} end
            if mode()=="race" and s.reads>1 then return {s.tech,arch} end
            return queue(s.tech,arch)
        end
        t.SetResearchingTech=function(_,i) assert(s.tech==-1);s.tech=i end
        if not s.injected then
            s.injected=true
            if mode()=="unfinished" then s.known={} end
            s.civic=-1
            inject(t,self:GetCulture(),s)
            if stale() then s.civic=code end
            if boosted() and mode()~="boost_unfinished" then s.known[sail]=true end
        end
        return t
    end
    local base=GameConfiguration.GetValue
    GameConfiguration.GetValue=function(key)
        if key=="MPT_NO_IDLE_RESEARCH" and mode()=="off" then return false end
        return base(key)
    end
    local send,pass=UI.RequestPlayerOperation,UI.RequestAction
    local done=false
    Game.GetWinningTeam=function() if done then return 15,3 end end
    UI.RequestAction=function(...)
        if turn()==2 and seat()==1 then done=true;Events.TeamVictory(15,3) end
        pass(...)
    end
    local calls=0
    UI.RequestPlayerOperation=function(id,op,args)
        if id~=0 or turn()~=2 then return send(id,op,args) end
        local s=order()
        calls=calls+1
        assert(args[6]==7)
        if mode()=="lost_idle" then return end
        if mode()=="wrong_idle" then s.tech=techs.TECH_MINING.Index;return end
        if op==2 then
            assert(s.tech==sail and args[4]==300+arch)
            s.tech=arch
        else
            assert(op==3 and s.civic==(stale() and code or trade) and args[5]==300+craft)
            s.civic=craft
        end
    end
    local function run(which,suffix,n)
        done,calls=false,0
        return play(which,suffix or "|terminal|1|VICTORY_TECHNOLOGY|-",n or 4)
    end
    local changed=run("idle")
    assert(changed:find("|2|0|research|TECH_SAILING|CIVIC_FOREIGN_TRADE|on",1,true))
    if calls==0 then return changed end
    assert(calls==2)
    for _,which in ipairs({"queued","progress","off","unknown_queue","unfinished"}) do
        local held=run(which)
        assert(calls==0 and not held:find("|2|0|sent|tech|",1,true))
    end
    run("lost_idle","|timeout",2)
    assert(calls==1)
    run("wrong_idle","|mismatch",2)
    assert(calls==1)
    run("race","|queue_changed",2)
    assert(calls==0)
    if HasFinishedCivicCheck then
        for _,which in ipairs({"stale_single","stale_empty"}) do
            local result=run(which)
            assert(calls==2 and result:find("|2|0|observed|civic|CIVIC_CRAFTSMANSHIP",1,true))
        end
        for _,which in ipairs({"stale_tail","stale_unfinished"}) do
            run(which,"|blocker",2)
            assert(calls==1)
        end
    end
    if HasFinishedTechCheck then
        for _,which in ipairs({"boost_single","boost_empty"}) do
            local result=run(which)
            assert(calls==2 and result:find("|2|0|observed|tech|TECH_ARCHERY",1,true))
        end
        for _,which in ipairs({"boost_tail","boost_unfinished"}) do
            run(which,"|blocker",2)
            assert(calls==1)
        end
        run("boost_race","|queue_changed",2)
        assert(calls==1)
    end
    return changed
end
