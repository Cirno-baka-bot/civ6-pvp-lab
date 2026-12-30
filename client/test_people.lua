-- Scripted public timeline and local units. No real point production or victory.
return function(play,own,order,unit,k,members,mode,rows)
    local seat,turn=Game.GetLocalPlayer,Game.GetCurrentGameTurn
    local ops=PlayerOperations
    local codes,handlers={},{}
    local source,checkReason=PeopleSource:gsub("^%-%-CHECK_RECRUIT%-%-\n","")
    for block in (source.."\n--NEXT--\n"):gmatch("(.-)\n%-%-NEXT%-%-\n") do
        if #block>0 then codes[#codes+1]=block end
    end
    local class="GREAT_PERSON_CLASS_SCIENTIST"
    GameInfo.GameCapabilities={CAPABILITY_GREAT_PEOPLE_CAN_RECRUIT={}}
    GameInfo.GreatPersonClasses={[0]={Index=0,GreatPersonClassType=class}}
    GameInfo.GreatPersonIndividuals={}
    local bonus="GREATPERSON_LIBRARIES_SCIENCE"
    local hypatia="GREAT_PERSON_INDIVIDUAL_HYPATIA"
    GameInfo.GreatPersonIndividualActionModifiers=rows({{GreatPersonIndividualType=hypatia,
        ModifierId=bonus,AttachmentTargetType="GREAT_PERSON_ACTION_ATTACHMENT_TARGET_DISTRICT_IN_TILE"}})
    local modifier={ModifierId=bonus,ModifierType="MODIFIER_PLAYER_CITIES_ADJUST_BUILDING_YIELD_CHANGE",
        Permanent=true,RunOnce=false}
    GameInfo.Modifiers=rows({modifier})
    for name,value in pairs({BuildingType="BUILDING_LIBRARY",YieldType="YIELD_SCIENCE",Amount="1"}) do
        table.insert(GameInfo.ModifierArguments,{ModifierId=bonus,Name=name,Value=value})
    end
    for i,name in ipairs({"EUCLID","HYPATIA"}) do
        GameInfo.GreatPersonIndividuals[i-1]={Index=i-1,GreatPersonIndividualType="GREAT_PERSON_INDIVIDUAL_"..name,
            GreatPersonClassType=class,ActionCharges=1,ActionRequiresCompletedDistrictType="DISTRICT_CAMPUS"}
    end
    GameInfo.Units[89]={Index=89,UnitType="UNIT_GREAT_SCIENTIST",FormationClass="FORMATION_CLASS_CIVILIAN",
                        Domain="DOMAIN_LAND",MustPurchase=true,Combat=0}
    local cmd={Hash=78,CommandType="UNITCOMMAND_ACTIVATE_GREAT_PERSON"}
    GameInfo.UnitCommands={[78]=cmd,UNITCOMMAND_ACTIVATE_GREAT_PERSON=cmd}
    ops.RECRUIT_GREAT_PERSON,ops.PARAM_GREAT_PERSON_INDIVIDUAL_TYPE=75,76
    EndTurnBlockingTypes.ENDTURN_BLOCKING_CLAIM_GREAT_PERSON=77
    local function verify(id,u)
        if #codes==0 then return end
        local hits=0
        for _,block in ipairs(codes) do
            local env={Players=Players,Game=Game,GameInfo=GameInfo,PlayerOperations=ops,Close=k(nil),
                UI={GetHeadSelectedUnit=k(u),RequestPlayerOperation=function(actor,op,args)
                    assert(actor==id and op==75 and args[76]==id and next(args,76)==nil)
                    hits=hits+1
                end},g_isOkayToProcess=true,UnitCommandTypes={TYPE=3},InterfaceModeTypes={NONE=0},
                UnitManager={RequestCommand=function(p,h,...)
                    assert(p==u and h==78 and select("#",...)==0)
                    hits=hits+1
                end}}
            assert(load(block,"installed command","t",env))()
            if u and env.OnUnitActionClicked then env.OnUnitActionClicked(3,78,0)
            elseif not u and env.OnRecruitButtonClick then env.OnRecruitButtonClick(id) end
        end
        assert(hits==(u and 1 or 3))
    end
    Events.UnitGreatPersonActivated={
        Add=function(fn) assert(not handlers.fn);handlers.fn=fn end,
        Remove=function(fn) assert(fn==handlers.fn);handlers.fn=nil end}
    local past,ended,claims,uses,after,steps
    local function travel() return mode():match("^route_") end
    local adjacent,units=Map.GetAdjacentPlot,Units.GetUnitsInPlotLayerID
    local function plot(x,y)
        return {GetX=k(x),GetY=k(y),GetIndex=k(y*100+x),IsWater=k(false),IsImpassable=k(false),
                GetOwner=function()
                    assert(PlayersVisibility[seat()]:IsVisible(x,y))
                    return seat()
                end}
    end
    Map.GetAdjacentPlot=function(x,y,d)
        if y<90 then return adjacent(x,y,d) end
        local offset=x-(2+seat())
        if offset==0 and y==90 and d==0 then return plot(x,91) end
        if offset==0 and d==1 then return plot(x+1,y) end
        if offset==1 and d==(y==90 and 1 or 2) then return plot(x+1,90) end
    end
    Units.GetUnitsInPlotLayerID=function(x,y,...)
        if y<90 then return units(x,y,...) end
        assert(PlayersVisibility[seat()]:IsVisible(x,y))
        if y==90 and x==3+seat() then return {{GetOwner=seat,visible=true}} end
        return {}
    end
    GameInfo.Districts[86]={DistrictType="DISTRICT_CAMPUS"}
    GameInfo.Districts[87]={DistrictType="DISTRICT_SEOWON"}
    GameInfo.DistrictReplaces=function()
        local done=false
        return function()
            if not done then
                done=true
                return {CivUniqueDistrictType="DISTRICT_SEOWON",ReplacesDistrictType="DISTRICT_CAMPUS"}
            end
        end
    end
    local people={}
    function people:GetTimeline()
        local id=seat()
        local s=own(id)
        s.reads=(s.reads or 0)+1
        local cost=(mode()=="price" and s.reads>1) and 61 or 60
        local entry={Individual=id,Class=0,Cost=cost}
        if mode()=="current_claimant" or mode()=="claimant_denied" then entry.Claimant=id end
        if mode()=="duplicate_person" then return {entry,entry} end
        return {{Class=2},entry}
    end
    function people:GetPastTimeline() return past end
    function people:CanRecruitPerson(id,index)
        assert(id==seat() and index==id)
        return mode()~="denied_person" and mode()~="claimant_denied"
            and not (mode()=="race_person" and own(id).reads>1)
    end
    Game.GetGreatPeople=k(people)
    Game.GetReligion=k({})
    local function scientist(id)
        local u=unit(id,89)
        u.GetID=k(80+id)
        u.GetCombat=k(0)
        u.px,u.py,u.left=2+id,travel() and 90 or 0,4
        u.GetComponentID=u.GetID
        u.GetX=function() return u.px end
        u.GetY=function() return u.py end
        u.GetMovesRemaining=function() return u.left end
        u.GetGreatPerson=k({GetIndividual=k(id),GetActionCharges=k(1)})
        u.IsReadyToMove=function()
            if mode()=="route_research" and turn()==2 then return false end
            return not own(id).skipped
        end
        return u
    end
    for id=0,1 do
        local p=Players[id]
        local visible=PlayersVisibility[id].IsVisible
        PlayersVisibility[id].IsVisible=function(self,x,y)
            if y<90 then return visible(self,x,y) end
            assert(id==seat())
            return mode()~="route_fog" or y==90
        end
        PlayersVisibility[id].IsUnitVisible=function(_,v) return v.visible==true end
        p.GetDistricts=function()
            assert(id==seat())
            if not travel() then return members({}) end
            return members({{GetType=k(mode()=="route_campus" and 86+id or 86),GetOwner=k(id),GetX=k(4+id),GetY=k(90),
                IsComplete=k(mode()~="route_incomplete"),IsPillaged=k(mode()=="route_pillaged")}})
        end
        p.GetReligion=k({GetPantheon=k(-1),CanCreatePantheon=k(false)})
        local get=p.GetUnits
        function p:GetUnits()
            local list=get(self)
            local u=own(id).person
            if not u then return list end
            local all={u}
            for _,v in list:Members() do all[#all+1]=v end
            local result=members(all)
            result.GetFirstReadyUnit=function()
                if u:IsReadyToMove() then return u end
                return list.GetFirstReadyUnit()
            end
            return result
        end
    end
    local read=UnitManager.GetUnit
    UnitManager.GetUnit=function(id,n)
        if n==80+id then return own(id).person end
        return read(id,n)
    end
    NotificationManager.GetFirstEndTurnBlocking=function(id)
        if turn()==2 and (not own(id).claimed or mode()=="stale_person") then return 77 end
        return 0
    end
    local tick=CampaignTestTick
    CampaignTestTick=function()
        tick()
        if after then local fn=after;after=nil;fn() end
    end
    local send=UI.RequestPlayerOperation
    UI.RequestPlayerOperation=function(id,op,args)
        if op~=75 then return send(id,op,args) end
        local s=order()
        assert(id==seat() and args[76]==id and turn()==2 and not s.claimed)
        verify(id)
        claims=claims+1
        if mode()=="lost_person" then return end
        if mode()=="interrupted_person" then ended=true;Events.TeamVictory(15,3);return end
        local function grant()
            local row={Individual=id,Class=0,Claimant=mode()=="stolen" and 1-id or id,TurnGranted=turn()}
            past[#past+1]=row
            s.claimed=true
            s.person=scientist(id)
        end
        if mode()=="slow_person" then after=grant else grant() end
    end
    UnitManager.CanStartCommand=function(u,h,listed,wantResults)
        local s=own(seat())
        assert(u==s.person and h==78 and (listed==true or (listed==false and wantResults==true)))
        if travel() and u:GetX()~=4+seat() then return false end
        if not listed then s.tries=(s.tries or 0)+1 end
        return mode()~="outside" and (mode()~="blocked_use" or listed or s.tries==1)
    end
    UnitManager.RequestCommand=function(u,h,...)
        local id,s=seat(),order()
        assert(u==s.person and h==78 and select("#",...)==0 and not s.used)
        verify(id,u)
        uses=uses+1
        s.used=true
        s.person=nil
        if mode()=="lost_use" then return end
        local function notify()
            handlers.fn(mode()=="wrong_actor" and 1-id or id,u:GetID(),0,mode()=="bad_event" and 1-id or id)
            if mode()=="repeated_event" then handlers.fn(id,u:GetID(),0,id) end
        end
        if mode()=="slow_person" then after=notify else notify() end
    end
    local can,move,reachable=UnitManager.CanStartOperation,UnitManager.RequestOperation,UnitManager.GetReachableMovement
    UnitManager.GetReachableMovement=function(u)
        if u~=own(seat()).person then return reachable(u) end
        if mode()=="route_isolated" then return {} end
        if mode()=="route_absent" then return nil end
        return {9003+seat(),9102+seat(),9103+seat(),9004+seat()}
    end
    UnitManager.CanStartOperation=function(u,op,...)
        if u==own(seat()).person then
            if op==2 and travel() then
                local _,params=...
                local s=own(seat())
                s.checked=(s.checked or 0)+1
                assert(params[3]==u.px+(u.py==90 and 0 or 1) and params[4]==(u.px==2+seat() and 91 or 90))
                return mode()~="route_changed" or s.checked==1
            end
            return op==4
        end
        return can(u,op,...)
    end
    UnitManager.RequestOperation=function(u,op,...)
        if u~=own(seat()).person then return move(u,op,...) end
        if op==2 and travel() then
            local params=...
            order()
            steps=steps+1
            u.px,u.py=params[3],params[4]
            if mode()=="route_spent" then u.GetGreatPerson().GetActionCharges=k(0) end
            if mode()~="route_no_cost" then u.left=u.left-1 end
            return
        end
        assert((mode()=="outside" or travel()) and op==4)
        order().skipped=true
    end
    local pass=UI.RequestAction
    Game.GetWinningTeam=function() if ended then return 15,3 end end
    UI.RequestAction=function(...)
        assert(NotificationManager.GetFirstEndTurnBlocking(seat())==0)
        if turn()==2 and seat()==1 and mode()~="route_research" then ended=true;Events.TeamVictory(15,3) end
        pass(...)
    end
    local function run(which,suffix,n,m)
        past,ended,claims,uses,after,steps={},false,0,0,nil,0
        local result=play(which,suffix or "|terminal|1|VICTORY_TECHNOLOGY|-",which=="bonus_removed" and 3 or suffix and 2 or 4)
        assert(not handlers.fn and claims==(n or 2) and uses==(m or 2),which.." "..claims.." "..uses)
        return result
    end
    local full=run("people")
    assert(run("slow_person")==full)
    run("outside",nil,2,0)
    local function rejected(which,reason)
        local result=run(which,"|recruit_changed",0,0)
        if checkReason==1 then
            assert(result:find("RecruitCheck|2|0|"..reason.."\n",1,true),which.." missing "..reason)
        end
    end
    rejected("price","choice_changed")
    rejected("denied_person","first_empty")
    rejected("race_person","second_empty")
    rejected("duplicate_person","first_duplicate")
    if checkReason==1 then
        assert(run("current_claimant")==full,"active candidate is not a historical award")
        rejected("claimant_denied","first_empty")
    end
    GameInfo.GameCapabilities.CAPABILITY_GREAT_PEOPLE_CAN_RECRUIT=nil
    rejected("no_capability","first_capability")
    GameInfo.GameCapabilities.CAPABILITY_GREAT_PEOPLE_CAN_RECRUIT={}
    run("stolen","|mismatch",1,0)
    run("lost_person","|timeout",1,0)
    run("interrupted_person","|terminal|1|VICTORY_TECHNOLOGY|recruit",1,0)
    run("blocked_use","|activation_changed",1,0)
    run("bad_event","|mismatch",1,1)
    run("wrong_actor","|mismatch",1,1)
    run("repeated_event","|mismatch",1,1)
    run("lost_use","|timeout",1,1)
    modifier.Permanent=false
    run("bonus_removed","|library_rule",2,1)
    modifier.Permanent=true
    run("stale_person","|recruit_changed",1,1)
    for _,which in ipairs({"route_fog","route_pillaged","route_incomplete","route_isolated","route_absent"}) do
        run(which,nil,2,0)
        assert(steps==0)
    end
    run("route_changed","|campus_changed",1,0)
    run("route_no_cost","|timeout",1,0)
    run("route_spent","|mismatch",1,0)
    run("route_campus")
    assert(steps==6)
    past,ended,claims,uses,after,steps={},false,0,0,nil,0
    local study=dofile((arg[7]:gsub("test_people%.lua$","test_study.lua")))
    local linked=study(play,own,order,unit,k,members,mode,rows,modifier)
    assert(steps==6 and claims==2 and uses==2 and not handlers.fn)
    return linked
end
