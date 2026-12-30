-- Two simulated seats. A hidden city-state must never be inspected.
return function(play,own,order,unit,k,members,mode)
    local seat,turn=Game.GetLocalPlayer,Game.GetCurrentGameTurn
    local ops=PlayerOperations
    ops.GIVE_INFLUENCE_TOKEN,ops.COMMEMORATE=61,62
    ops.PARAM_PLAYER_ONE,ops.PARAM_COMMEMORATION_TYPE=63,64
    local function verify(id,op,params)
        if CounselSource=="" then return end
        local hits=0
        for block in (CounselSource.."\n--NEXT--\n"):gmatch("(.-)\n%-%-NEXT%-%-\n") do
            local selection=op==61 and params[63] or params[64]
            local env={Game=Game,Players=Players,PlayerOperations=ops,pairs=pairs,ipairs=ipairs,
                SumEnvoyChanges=k(1),m_kPlayerData={EnvoyTokens=1},m_kEnvoyChanges={[selection]=1},
                m_SelectedCommemorationTypes={selection},Close=k(nil),OnClose=k(nil),
                UI={PlaySound=k(nil),RequestPlayerOperation=function(actor,command,args)
                    assert(actor==id and command==op)
                    for key,value in pairs(args) do assert(params[key]==value) end
                    for key,value in pairs(params) do assert(args[key]==value) end
                    hits=hits+1
                end}}
            assert(load(block,"installed callback","t",env))()
            if op==61 and env.OnConfirmPlacement then env.OnConfirmPlacement()
            elseif op==62 and env.OnConfirm then env.OnConfirm() end
        end
        assert(hits==(op==61 and 2 or 1))
    end
    local calls,done,later
    local function remaining(s) return 2-(s.sent or 0) end
    Game.GetReligion=k({})
    for id=0,1 do
        local p=Players[id]
        p.GetReligion=k({GetPantheon=k(-1),CanCreatePantheon=k(false)})
        local diplomacy=p.GetDiplomacy
        function p:GetDiplomacy()
            local d=diplomacy(self)
            local war=d.IsAtWarWith
            d.HasMet=function(_,target) return target~=3 end
            d.IsAtWarWith=function(_,target)
                if target<=1 then return war(d,target) end
                assert(target~=3)
                return target==4
            end
            return d
        end
        function p:GetInfluence()
            local s=own(id)
            return {CanGiveInfluence=k(true),GetTokensToGive=function() return remaining(s) end,
                CanGiveTokensToPlayer=function(_,target)
                    assert(target~=3)
                    s.asks=(s.asks or 0)+1
                    return target==7 and mode()~="denied" and (mode()~="race" or s.asks==1)
                end}
        end
    end
    PlayerManager.GetAliveMinorIDs=k({3,4,7,9})
    for _,target in ipairs({3,4,7,9}) do
        Players[target]={GetInfluence=function()
            assert(target==7)
            return {CanReceiveInfluence=k(true),GetTokensReceived=function(_,id)
                return own(id).received or 0 end}
        end}
    end
    local rows={}
    for i,key in ipairs({"CULTURAL","INFRASTRUCTURE","RELIGIOUS","SCIENTIFIC"}) do
        local r={Index=i-1,CommemorationType="COMMEMORATION_"..key}
        rows[r.Index],rows[r.CommemorationType]=r,r
    end
    GameInfo.CommemorationTypes=rows
    local function allowed(id) return id==0 and 3 or 1 end
    local eras={GetCurrentEra=function() return mode()=="shift" and calls>2 and 2 or 1 end,
        GetPlayerNumAllowedCommemorations=function(_,id)
            local s=own(id)
            if mode()=="short" then return 5 end
            return allowed(id)-(mode()=="remaining" and #(s.active or {}) or 0)
        end,
        GetPlayerCommemorateChoices=function(_,id)
            local s=own(id)
            if mode()=="duplicate" then return {0,2,2,1} end
            local list={}
            for _,v in ipairs({2,3,1,0}) do
                if not (s.picked or {})[v] then list[#list+1]=v end
            end
            return list
        end,
        GetPlayerActiveCommemorations=function(_,id) return own(id).active or {} end}
    Game.GetEras=k(eras)
    EndTurnBlockingTypes.ENDTURN_BLOCKING_GIVE_INFLUENCE_TOKEN=71
    EndTurnBlockingTypes.ENDTURN_BLOCKING_COMMEMORATION_AVAILABLE=72
    NotificationManager.GetFirstEndTurnBlocking=function(id)
        local s=own(id)
        if turn()<2 then return 0 end
        if remaining(s)>0 then return 71 end
        if #(s.active or {})<allowed(id) or mode()=="stale" then return 72 end
        return 0
    end
    local request=UI.RequestPlayerOperation
    function UI.RequestPlayerOperation(id,op,params)
        if op~=61 and op~=62 then return request(id,op,params) end
        assert(seat()==id and turn()==2 and not later)
        local s=order()
        calls=calls+1
        verify(id,op,params)
        if op==61 then
            assert(params[63]==7 and remaining(s)>0)
            if mode()=="lost_envoy" then return end
            s.sent=(s.sent or 0)+(mode()=="overspend" and 2 or 1)
            if mode()=="no_credit" then return end
            if mode()=="interrupt" then done=true;Events.TeamVictory(15,3);return end
            later=function() s.received=(s.received or 0)+(s.sent==1 and 2 or 1) end
        else
            assert(remaining(s)==0)
            local pick=params[64]
            s.picked,s.active=s.picked or {},s.active or {}
            assert(rows[pick] and not s.picked[pick])
            if mode()=="lost_pick" then return end
            if mode()=="wrong" then pick=(pick+1)%4 end
            later=function()
                s.picked[pick]=true
                table.insert(s.active,rows[pick].CommemorationType)
            end
        end
        if mode()~="delay" then later();later=nil end
    end
    local tick,age=CampaignTestTick,0
    function CampaignTestTick()
        tick()
        if later then
            age=age+1
            if age==4 then later();later=nil;age=0 end
        end
    end
    local pass=UI.RequestAction
    Game.GetWinningTeam=function() if done then return 15,3 end end
    UI.RequestAction=function(...)
        assert(NotificationManager.GetFirstEndTurnBlocking(seat())==0)
        if turn()==2 and seat()==1 then done=true;Events.TeamVictory(15,3) end
        pass(...)
    end
    local function run(name,suffix,count)
        calls,done,later=0,false,nil
        local log=play(name,suffix or "|terminal|1|VICTORY_TECHNOLOGY|-",suffix and 2 or 4)
        assert(calls==(count or 8),name.." "..calls)
        return log
    end
    local normal=run("normal_choices")
    assert(run("delay")==normal)
    assert(run("remaining")==normal)
    run("interrupt","|terminal|1|VICTORY_TECHNOLOGY|envoy",1)
    run("denied","|blocker",0)
    run("race","|envoy_changed",0)
    run("overspend","|mismatch",1)
    run("lost_envoy","|timeout",1)
    run("no_credit","|timeout",1)
    run("duplicate","|dedication_changed",2)
    run("short","|dedication_changed",2)
    run("lost_pick","|timeout",3)
    run("wrong","|mismatch",3)
    run("shift","|mismatch",3)
    run("stale","|dedication_changed",5)
    return normal
end
