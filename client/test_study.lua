-- Both seats receive a synthetic production choice after the first three rounds.
return function(play,own,order,unit,k,members,mode,rows,additional)
    local seat,turn=Game.GetLocalPlayer,Game.GetCurrentGameTurn
    Game.GetReligion=k({})
    CityOperationTypes.PARAM_BUILDING_TYPE=9
    local monument,library="BUILDING_MONUMENT","BUILDING_LIBRARY"
    local bonus="MONUMENT_CULTURE_AT_FULL_LOYALTY"
    local req="MONUMENT_FULL_LOYALTY_REQUIREMENTS"
    local buildings=GameInfo.Buildings
    for i,name in ipairs({monument,library}) do
        local row={Index=i,Hash=i+20,BuildingType=name}
        buildings[i],buildings[i+20],buildings[name]=row,row,row
    end
    local base={BuildingType=monument,YieldType="YIELD_CULTURE",YieldChange=1}
    GameInfo.Building_YieldChanges=rows({base,{BuildingType=library,YieldType="YIELD_SCIENCE",YieldChange=2}})
    GameInfo.BuildingModifiers=rows({{BuildingType=monument,ModifierId=bonus},
        {BuildingType="BUILDING_OLD_GOD_OBELISK",ModifierId=bonus}})
    GameInfo.Modifiers=rows({{ModifierId=bonus,ModifierType="MODIFIER_SINGLE_CITY_ADJUST_YIELD_CHANGE",
        SubjectRequirementSetId=req},additional})
    GameInfo.RequirementSets=rows({{RequirementSetId=req,RequirementSetType="REQUIREMENTSET_TEST_ALL"}})
    GameInfo.RequirementSetRequirements=rows({{RequirementSetId=req,RequirementId="REQUIRES_FULL_LOYALTY"}})
    GameInfo.Requirements=rows({{RequirementId="REQUIRES_FULL_LOYALTY",RequirementType="REQUIREMENT_CITY_HAS_FULL_LOYALTY"}})
    table.insert(GameInfo.ModifierArguments,{ModifierId=bonus,Name="Amount",Value="1"})
    table.insert(GameInfo.ModifierArguments,{ModifierId=bonus,Name="YieldType",Value="YIELD_CULTURE"})
    for id=0,1 do
        local p=Players[id]
        p.GetReligion=k({GetPantheon=k(-1),CanCreatePantheon=k(false)})
        local get,read,t,c=p.GetCities,p.GetUnits,p.GetTechs,p.GetCulture
        function p:GetTechs()
            local tech=t(self)
            if turn()==4 then
                local s=own(id)
                local currency=GameInfo.Technologies.TECH_CURRENCY.Index
                s.known[GameInfo.Technologies.TECH_POTTERY.Index]=true
                s.known[GameInfo.Technologies.TECH_WRITING.Index]=true
                s.tech=currency
                local price,progress=tech.GetResearchCost,tech.GetResearchProgress
                local switched=mode()=="switch" and s.changed
                if switched then s.tech=GameInfo.Technologies.TECH_IRON_WORKING.Index end
                tech.GetResearchCost=function(_,i)
                    if i==currency or switched then return 60 end
                    return price(tech,i)
                end
                tech.GetResearchProgress=function(_,i)
                    if i==currency or switched then return 10 end
                    return progress(tech,i)
                end
            end
            tech.GetScienceYield=k(mode()=="race" and own(id).changed and 5 or id==0 and 3 or 6)
            return tech
        end
        function p:GetCulture()
            local civic=c(self)
            civic.HasCivic=function(_,i) return turn()==4 and i==GameInfo.Civics.CIVIC_CODE_OF_LAWS.Index end
            if turn()==4 then
                own(id).civic=GameInfo.Civics.CIVIC_CRAFTSMANSHIP.Index
                civic.GetCultureCost=k(20)
            end
            civic.GetCultureYield=k(id==0 and 3 or 2)
            return civic
        end
        function p:GetUnits()
            local list=read(self)
            if turn()~=4 or mode()=="missing" then return list end
            local ranger=unit(id,3)
            ranger.GetID=k(67)
            ranger.IsReadyToMove=k(false)
            local all={ranger}
            for _,u in list:Members() do all[#all+1]=u end
            local result=members(all)
            result.GetFirstReadyUnit=list.GetFirstReadyUnit
            return result
        end
        function p:GetCities()
            local list=get(self)
            for _,city in list:Members() do
                local q=city:GetBuildQueue()
                local legal=q.CanProduce
                function q:CanProduce(args,...)
                    if type(args)=="table" then return legal(self,args,...) end
                    if turn()~=4 or city:GetID()~=11+id then return false end
                    if (mode()=="race" or mode()=="switch") and args==22 and (...)==false then
                        local state=own(id)
                        state.changed=state.quoted
                        state.quoted=true
                    end
                    if args==22 and (mode()=="locked" or not p:GetTechs():HasTech(GameInfo.Technologies.TECH_WRITING.Index)) then
                        return false
                    end
                    return (args==21 and not additional) or args==22
                end
                if city:GetID()==11+id then
                    local s=own(id)
                    if turn()==4 and not s.opened then s.opened=true;s.build=0 end
                    if turn()==4 then
                        city.GetYield=k(10)
                        city.GetPopulation=k(4)
                        q.GetTurnsLeft=function(_,h)
                            if h==21 or h==22 then
                                if mode()=="late_build" then return 30 end
                                return h==21 and 3 or 4
                            end
                            return 2
                        end
                    end
                elseif turn()==4 and mode()=="booked" then
                    q.GetCurrentProductionTypeHash=k(21)
                    q.GetTurnsLeft=k(1)
                end
                city.GetCulturalIdentity=function()
                    return {GetLoyalty=k(mode()=="low" and 87 or 100),GetMaxLoyalty=k(100),
                            GetLoyaltyPerTurn=k(mode()=="falling" and -1 or 1)}
                end
                q.GetBuildingCost=function(_,i) return i==1 and 30 or 45 end
                q.GetBuildingProgress=function(_,i) return i==2 and 5 or 0 end
            end
            return list
        end
    end
    local send,pass=CityManager.RequestOperation,UI.RequestAction
    local choices,ended
    CityManager.RequestOperation=function(city,op,args)
        if turn()~=4 then return send(city,op,args) end
        local id=seat()
        assert(city:GetOwner()==id and op==4 and args[6]==8 and city:GetID()==11+id)
        local s=order()
        assert(s.build==0 and not choices[id])
        local h=args[9] or args[5]
        choices[id]=h
        if mode()=="lost_build" then return end
        s.build=mode()=="wrong_build" and 12 or h
    end
    Game.GetWinningTeam=function() if ended then return 15,3 end end
    UI.RequestAction=function(...)
        if turn()==4 and seat()==1 then ended=true;Events.TeamVictory(15,3) end
        pass(...)
    end
    local function run(which,ending)
        choices,ended={},false
        local log=play(which,ending or "|terminal|1|VICTORY_TECHNOLOGY|-",ending and 6 or 8)
        return log
    end
    if additional then return run("route_research") end
    local full=run("invest")
    assert(choices[0]==22 and choices[1]==21,"study choices "..tostring(choices[0])..","..tostring(choices[1]))
    local low=run("low")
    assert(low==run("falling"))
    assert(low:find("|study,512,5120,3,256,10,8",1,true))
    assert(run("booked"):find("|study,512,5120,3,512,6,5,1,512",1,true))
    run("locked")
    assert(choices[0]==21)
    run("late_build")
    assert(choices[0]<20 and choices[1]<20)
    run("missing")
    assert(choices[0]<20 and choices[1]<20)
    run("race","|production_changed")
    assert(not choices[0])
    run("switch","|production_changed")
    assert(not choices[0])
    run("lost_build","|timeout")
    run("wrong_build","|mismatch")
    base.YieldChange=2
    run("changed_yield","|study_rules")
    assert(not choices[0])
    return full
end
