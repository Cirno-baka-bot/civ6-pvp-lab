-- Inject offers and payment feedback. Turn numbers and costs are test inputs.
return function(play,own,order,unit,k,members,mode)
    local seat,turn=Game.GetLocalPlayer,Game.GetCurrentGameTurn
    local reads,sent,ended,payment
    local tick=CampaignTestTick
    function CampaignTestTick()
        tick()
        if payment then
            payment.wait=payment.wait-1
            if payment.wait==0 then
                payment.account.gold=payment.account.gold+payment.delta
                payment=nil
            end
        end
    end
    local troops={}
    Events.UnitUpgraded=UpgradeEvent()
    Events.UnitAddedToMap=UpgradeEvent()
    Events.UnitRemovedFromMap=UpgradeEvent()
    local replacement
    local queue,head,size
    Game.GetReligion=k({})
    UnitCommandTypes={TYPE=25,UPGRADE=26}
    UnitCommandResults={UNIT_TYPE=27}
    local rows=GameInfo.Units
    rows[2].Maintenance,rows[4].Maintenance=0,0
    rows[3].Maintenance,rows[7].Maintenance=1,2
    rows[4].Range,rows[3].Range=1,2
    PlayerConfigurations[1]={GetLeaderTypeName=k("LEADER_HOJO"),GetCivilizationTypeName=k("CIVILIZATION_JAPAN")}
    local function active() return turn()==4 end
    local function wallet(id)
        local s=own(id)
        if not s.pay then
            local g=id==0 and 60 or 55
            if mode()=="poor" then g=29 end
            s.pay={gold=g,stock=mode()=="short" and 9 or 10,income=mode()=="deficit" and -1 or 2}
        end
        return s.pay
    end
    for id=0,1 do
        local p=Players[id]
        troops[id]={}
        p.GetReligion=k({GetPantheon=k(-1),CanCreatePantheon=k(false)})
        function p:GetTreasury()
            local w=wallet(id)
            return {GetGoldBalance=function() return w.gold+0.25 end,GetGoldYield=k(5),
                GetTotalMaintenance=function() return 5-w.income end}
        end
        local units,techs,cities,resources=p.GetUnits,p.GetTechs,p.GetCities,p.GetResources
        function p:GetResources()
            if not active() then return resources(self) end
            return {GetResourceAmount=function(_,i) assert(i==2);return wallet(id).stock end}
        end
        function p:GetTechs()
            local t=techs(self)
            local has=t.HasTech
            if active() then
                t.HasTech=function(self0,i)
                    local key=GameInfo.Technologies[i].TechnologyType
                    if key=="TECH_ARCHERY" or key=="TECH_IRON_WORKING" then return mode()~="locked" end
                    return has(self0,i)
                end
            end
            return t
        end
        function p:GetCities()
            local base=cities(self)
            if active() and id==1 and (mode()=="reserved" or mode()=="tail") then
                for _,c in base:Members() do
                    if c:GetID()==12 then
                        local q=c:GetBuildQueue()
                        if not queue then queue,head,size=q,q.GetCurrentProductionTypeHash,q.GetSize end
                        q.GetCurrentProductionTypeHash=k(mode()=="reserved" and 17 or 13)
                        q.GetSize=k(mode()=="tail" and 2 or 1)
                        q.GetUnitResourceCost=function(_,index,formation)
                            assert(index==7 and formation==9)
                            reads.iron=reads.iron+1
                            return 10
                        end
                    end
                end
            end
            return base
        end
        for i=80,id==0 and 82 or 80 do
            local sword=i==80
            local u=unit(id,sword and 2 or 4)
            troops[id][i]=u
            u.GetID=k(i)
            u.GetX=k(i)
            u.GetPlotId=k(i)
            u.GetMilitaryFormation=k(9)
            u.GetFormationUnitCount=k(1)
            u.IsReadyToMove=function() return not own(id)[i] end
            u.GetUnitType=function() return own(id)[i] or (sword and 2 or 4) end
            u.GetCombat=function() return rows[u:GetUnitType()].Combat end
            u.GetRangedCombat=function() return rows[u:GetUnitType()].RangedCombat or 0 end
            u.GetMovesRemaining=function() return u:IsReadyToMove() and 2 or 0 end
            u.GetUpgradeCost=function()
                if i==81 then
                    reads.price=reads.price+1
                    if reads.price==2 and mode()=="changed" then return 31 end
                end
                return sword and 55 or 30
            end
            u.GetUpgradeResourceCost=function()
                if sword then return 2,10 end
                return -1,0
            end
        end
        function p:GetUnits()
            local base=units(self)
            local list={}
            for _,u in base:Members() do
                u.GetMilitaryFormation=k(9)
                u.GetFormationUnitCount=k(1)
                list[#list+1]=u
            end
            if active() then
                for i=80,id==0 and 82 or 80 do
                    if mode()=="reverse" then table.insert(list,1,troops[id][i])
                    else list[#list+1]=troops[id][i] end
                end
            end
            local result=members(list)
            result.GetFirstReadyUnit=base.GetFirstReadyUnit
            return result
        end
    end
    local get=UnitManager.GetUnit
    UnitManager.GetUnit=function(id,i)
        if i<80 then return get(id,i) end
        assert(seat()==id)
        if replacement and id==0 then
            if i==81 and mode()~="still_alive" then return nil end
            if i==181 then return replacement end
        end
        return troops[id][i]
    end
    UnitManager.CanStartCommand=function(u,op,visible,results)
        assert(op==26 and u:GetOwner()==seat())
        if u:GetID()<80 then return false end
        assert(active() and mode()~="locked" and u:IsReadyToMove())
        if visible then return true end
        assert(results==true)
        if mode()=="denied" then return false end
        return true,{[27]=mode()=="unique" and 5 or (u:GetID()==80 and 7 or 3)}
    end
    local function installed(u,op)
        if #UpgradeSource==0 then return end
        local calls=0
        local env={g_isOkayToProcess=true,UI={GetHeadSelectedUnit=k(u)},UnitCommandTypes=UnitCommandTypes,
            InterfaceModeTypes={NONE=0},GameInfo={UnitCommands={[op]={}},Units_XP2={},
                Resources={[2]={Name="iron",ResourceType="RESOURCE_IRON"}}},
            Locale={Lookup=function(key,cost)
                if cost then assert(cost==10) end
                return key
            end},UnitManager={RequestCommand=function(v,cmd,...)
                assert(v==u and cmd==op and select("#",...)==0)
                calls=calls+1
            end}}
        assert(load(UpgradeSource,"installed upgrade callbacks","t",env))()
        env.OnUnitActionClicked(25,op,0)
        assert(calls==1 and (env.AddUpgradeResourceCost(u)~="")==(u:GetID()==80))
    end
    UnitManager.RequestCommand=function(u,op,...)
        local id,i=seat(),u:GetID()
        assert(active() and troops[id][i]==u and op==26 and select("#",...)==0)
        installed(u,op)
        local s,w=order(),wallet(id)
        assert(not s[i])
        sent=sent+1
        if mode()=="missing" then return end
        s[i]=mode()=="wrong" and 5 or (i==80 and 7 or 3)
        w.gold=w.gold-u:GetUpgradeCost()-(mode()=="bad_gold" and 1 or 0)
        w.stock=w.stock-(i==80 and 10 or 0)-(mode()=="bad_iron" and 1 or 0)
        w.income=w.income-(i==80 and 2 or 1)
        if i==81 and (mode()=="rekey" or mode()=="bad_event" or mode()=="other_seat"
            or mode()=="duplicate" or mode()=="still_alive" or mode()=="missing_event" or mode()=="old_event") then
            replacement=setmetatable({GetID=k(181)},{__index=u})
            local actor=mode()=="other_seat" and 1 or id
            Events.UnitRemovedFromMap(actor,i)
            Events.UnitAddedToMap(actor,181,u:GetX(),u:GetY())
            if mode()~="missing_event" then
                Events.UnitUpgraded(actor,mode()=="old_event" and i or 181,mode()=="bad_event" and 7 or 3)
            end
            if mode()=="duplicate" then Events.UnitUpgraded(actor,181,3) end
        end
        if mode()=="delayed" then
            w.gold=w.gold+u:GetUpgradeCost()
            payment={wait=3,account=w,delta=-u:GetUpgradeCost()}
        elseif mode()=="rollback" then
            payment={wait=2,account=w,delta=u:GetUpgradeCost()}
        end
        assert(w.gold>=0 and w.stock>=0)
    end
    local pass=UI.RequestAction
    Game.GetWinningTeam=function() if ended then return 15,3 end end
    UI.RequestAction=function(...)
        if active() and seat()==1 then ended=true;Events.TeamVictory(15,3) end
        pass(...)
    end
    local function run(name,n,reason)
        replacement=nil
        reads,sent,ended,payment={price=0,iron=0},0,false,nil
        local log=play(name,reason or "|terminal|1|VICTORY_TECHNOLOGY|-",reason and 6 or 8)
        if queue then queue.GetCurrentProductionTypeHash,queue.GetSize=head,size end
        assert(sent==n,name.." sent "..sent)
        if name=="reserved" then assert(reads.iron>0) end
        return log
    end
    local normal=run("normal",3)
    if UpgradeTrace then
        assert(run("fast_poll",3)==normal)
        assert(run("rekey",3):find("UpgradeCheck|",1,true))
        local faults={"bad_event","duplicate","still_alive"}
        if StrictUpgradeID then faults[#faults+1]="old_event" end
        for _,key in ipairs(faults) do run(key,1,"|mismatch") end
        for _,key in ipairs({"missing_event","other_seat"}) do run(key,1,"|timeout") end
    end
    assert(run("reverse",3)==normal)
    local delayed=run("delayed",3)
    if UpgradeTrace then
        local function receipts(log) return (log:gsub("UpgradeCheck|[^\n]*\n","")) end
        assert(delayed~=normal and receipts(delayed)==receipts(normal))
    else assert(delayed==normal) end
    run("rollback",1,"|upgrade_balance")
    for _,key in ipairs({"short","reserved","tail"}) do run(key,2) end
    for _,key in ipairs({"denied","locked","poor","unique"}) do run(key,0) end
    run("deficit",1)
    run("changed",0,"|upgrade_changed")
    for _,key in ipairs({"bad_gold","bad_iron","wrong"}) do run(key,1,"|mismatch") end
    run("missing",1,"|timeout")
    return normal
end
