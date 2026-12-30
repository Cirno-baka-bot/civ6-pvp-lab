-- Supply only visible local cities and an artificial title schedule. No engine outcomes.
return function(play,own,order,unit,k,members,mode,rows)
    local seat,turn=Game.GetLocalPlayer,Game.GetCurrentGameTurn
    local educator="GOVERNOR_THE_EDUCATOR"
    local names={"EDUCATOR_LIBRARIAN","EDUCATOR_RESEARCHER","EDUCATOR_CONNOISSEUR","EDUCATOR_GRANTS"}
    local governors,promos,sets,mods,links={}, {}, {}, {}, {}
    for i,key in ipairs({educator,"GOVERNOR_THE_DEFENDER","GOVERNOR_OWLS_OF_MINERVA"}) do
        local r={Index=i,Hash=1200+i,GovernorType=key}
        governors[i],governors[key]=r,r
    end
    for i,name in ipairs(names) do
        local key="GOVERNOR_PROMOTION_"..name
        local r={Index=i,Hash=1300+i,GovernorPromotionType=key,BaseAbility=i==1}
        promos[i],promos[key]=r,r
        sets[i]={GovernorType=educator,GovernorPromotion=key}
    end
    for i,entry in ipairs({{"RESEARCHER","SCIENCE",0.8},{"CONNOISSEUR","CULTURE",0.6}}) do
        local key=entry[1].."_"..entry[2].."_CITIZEN"
        mods[i]={ModifierId=key,ModifierType="MODIFIER_SINGLE_CITY_ADJUST_CITY_YIELD_PER_POPULATION"}
        links[i]={GovernorPromotionType=promos[i+1].GovernorPromotionType,ModifierId=key}
        table.insert(GameInfo.ModifierArguments,{ModifierId=key,Name="Amount",Value=entry[3]})
        table.insert(GameInfo.ModifierArguments,{ModifierId=key,Name="YieldType",Value="YIELD_"..entry[2]})
    end
    GameInfo.Modifiers=rows(mods)
    GameInfo.GovernorPromotionModifiers=rows(links)
    GameInfo.Governors=setmetatable(governors,{__call=rows(governors)})
    GameInfo.GovernorPromotions=setmetatable(promos,{__call=rows(promos)})
    GameInfo.GovernorPromotionSets=rows(sets)
    GameInfo.GovernorsCannotAssign=rows({{GovernorType=governors[3].GovernorType,CannotAssign=false}})
    GameInfo.SecretSocieties=rows({{GovernorType=governors[3].GovernorType}})
    Game.GetReligion=k({})
    Game.IsAllowStrategicCommands=function(id) own(id);return mode()~="locked" end
    local function points() return turn()==1 and 1 or 2 end
    for id=0,1 do
        local player=Players[id]
        player.GetReligion=k({GetPantheon=k(-1),CanCreatePantheon=k(false)})
        local base=player.GetCities
        function player:GetCities()
            local list=base(self)
            for _,city in list:Members() do
                city.GetPopulation=k(5)
                city.GetAssignedGovernor=function()
                    local s=own(id)
                    if mode()=="occupied" then return {GetType=k(2),GetOwner=k(id)} end
                    if s.site==city:GetID() then return s.instance end
                end
            end
            return list
        end
        local tech=player.GetTechs
        function player:GetTechs()
            local t=tech(self)
            t.GetScienceYield=k(id==0 and 2 or 25)
            return t
        end
        local culture=player.GetCulture
        function player:GetCulture()
            local c=culture(self)
            c.GetCultureYield=k(id==0 and 25 or 2)
            return c
        end
        function player:GetGovernors()
            local s=own(id)
            s.spent=s.spent or 0
            return {
                GetGovernorPoints=points,GetGovernorPointsSpent=function() return s.spent end,
                GetGovernorList=function() return s.instance~=nil,s.instance and {s.instance} or {} end,
                HasGovernor=function(_,h) return h==1201 and s.instance~=nil end,
                CanAppoint=function() return s.spent<points() end,
                CanEverAppointGovernor=function(_,h) return h==1201 or h==1203 end,
                CanAssignGovernor=function(_,h,city,check)
                    assert(h==1201 and city:GetOwner()==id and check)
                    s.queries=(s.queries or 0)+1
                    return mode()~="cannot" and (mode()~="race" or s.queries==1)
                end,
                CanPromoteGovernor=function(_,h) return h==1201 and s.spent<points() end,
                CanEarnPromotion=function(_,h,promo)
                    return h==1201 and (promo==1302 or promo==1303) and mode()~="locked_promo"
                end}
        end
    end
    local ops=PlayerOperations
    ops.PARAM_GOVERNOR_TYPE,ops.PARAM_GOVERNOR_PROMOTION_TYPE=21,22
    ops.PARAM_PLAYER_ONE,ops.PARAM_CITY_DEST=23,24
    ops.APPOINT_GOVERNOR,ops.ASSIGN_GOVERNOR,ops.PROMOTE_GOVERNOR=31,32,33
    local calls,done,waiting=0,false,nil
    local function official(id,op,params)
        if GovernorSource=="" then return end
        local matched=0
        local env={Players=Players,Game=Game,PlayerOperations=ops,Refresh=k(nil),Close=k(nil),
            m_GovernorIndex=1,m_SelectedGovernorID=1,m_SelectedCityOwner=id,m_SelectedCityID=11+id,
            m_SelectedPromotion=id+2,UI={RequestPlayerOperation=function(actor,command,args)
                assert(actor==id and command==op)
                for key,value in pairs(args) do assert(params[key]==value) end
                for key,value in pairs(params) do assert(args[key]==value) end
                matched=matched+1
            end}}
        assert(load(GovernorSource,"installed governor callbacks","t",env))()
        if op==31 then env.OnAppointGovernor(1)
        elseif op==32 then env.ConfirmedAssignment()
        else env.ApplyPromotion() end
        assert(matched==1)
    end
    local original=UI.RequestPlayerOperation
    UI.RequestPlayerOperation=function(id,op,params)
        if op~=31 and op~=32 and op~=33 then return original(id,op,params) end
        assert(id==seat() and params[21]==1)
        local s=order()
        calls=calls+1
        official(id,op,params)
        if op==31 then
            assert(turn()==1 and not s.instance and s.spent==0)
            if mode()=="lost_appoint" then return end
            s.spent=mode()=="cost" and 2 or 1
            s.instance={GetType=k(1),GetOwner=k(id),GetNeutralizedTurns=k(mode()=="disabled" and 1 or 0),
                IsEstablished=function() return turn()>1 end,
                GetAssignedCity=function()
                    if not s.site then return end
                    for _,c in Players[id]:GetCities():Members() do
                        if c:GetID()==s.site then return c end
                    end
                end,
                HasPromotion=function(_,hash) return hash==1301 or s.promo==hash end}
        elseif op==32 then
            assert(turn()==1 and not s.site and s.instance and params[23]==id and params[24]==11+id)
            if mode()=="lost_assign" then return end
            if mode()=="foreign" then s.instance.GetAssignedCity=k({GetID=k(11+id),GetOwner=k(1-id)});return end
            s.site=params[24]
        else
            assert(turn()==2 and s.spent==1 and s.site and params[22]==id+2 and not s.promo)
            if mode()=="lost_promo" then return end
            s.spent=2
            if mode()=="delay" then s.later=1300+params[22];waiting=id
            else s.promo=mode()=="wrong_promo" and 1304 or 1300+params[22] end
        end
    end
    local tick=CampaignTestTick
    function CampaignTestTick()
        tick()
        if waiting then
            local s=own(waiting)
            if s.later then
                s.age=(s.age or 0)+1
                if s.age==3 then s.promo,s.later,waiting=s.later,nil,nil end
            end
        end
    end
    local pass=UI.RequestAction
    EndTurnBlockingTypes.ENDTURN_BLOCKING_GOVERNOR_APPOINTMENT=51
    EndTurnBlockingTypes.ENDTURN_BLOCKING_GOVERNOR_IDLE=52
    EndTurnBlockingTypes.ENDTURN_BLOCKING_GOVERNOR_PROMOTION=53
    NotificationManager.GetFirstEndTurnBlocking=function(id)
        local s=own(id)
        if not s.instance then return 51 end
        if not s.site then return 52 end
        if s.spent<points() then return 53 end
        return 0
    end
    Game.GetWinningTeam=function() if done then return 15,3 end end
    UI.RequestAction=function(...)
        assert(NotificationManager.GetFirstEndTurnBlocking(seat())==0)
        if turn()==2 and seat()==1 then done=true;Events.TeamVictory(15,3) end
        pass(...)
    end
    local function run(which,suffix,n,count)
        calls,done=0,false
        local log=play(which,suffix or "|terminal|1|VICTORY_TECHNOLOGY|-",n or 4)
        assert(calls==(count or 6),which.." "..calls)
        return log
    end
    local normal=run("titles")
    assert(run("delay")==normal)
    run("locked","|blocker",0,0)
    run("occupied","|blocker",0,0)
    run("cannot","|blocker",0,1)
    run("disabled","|blocker",0,1)
    run("locked_promo","|blocker",2,4)
    run("race","|governor_changed",0,1)
    run("cost","|mismatch",0,1)
    run("foreign","|mismatch",0,2)
    run("lost_appoint","|timeout",0,1)
    run("lost_assign","|timeout",0,2)
    run("lost_promo","|timeout",2,5)
    run("wrong_promo","|mismatch",2,5)
    GameInfo.ModifierArguments[#GameInfo.ModifierArguments-1].Value=1
    run("changed","|governor_rules",2,4)
    return normal
end
