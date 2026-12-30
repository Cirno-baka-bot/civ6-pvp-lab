-- Isolated policy callbacks. No game data or real logs are used by this fixture.
return function(run,own,order,unit,k,members,mode,setupOnly)
    local now=Game.GetCurrentGameTurn
    local function rows(t)
        return setmetatable(t,{__call=function()
            local i=0
            return function() i=i+1;return t[i] end
        end})
    end
    local gov="GOVERNMENT_CHIEFDOM"
    local military,economic,wild="SLOT_MILITARY","SLOT_ECONOMIC","SLOT_WILDCARD"
    GameInfo.Governments={[0]={GovernmentType=gov}}
    GameInfo.GovernmentSlots={{GovernmentSlotType=military},{GovernmentSlotType=economic},{GovernmentSlotType=wild}}
    local cards=rows({})
    GameInfo.Policies,GameInfo.Types=cards,{}
    GameInfo.Modifiers,GameInfo.PolicyModifiers=rows({}),rows({})
    local function policy(key,slot,civic)
        local i=#cards+1
        local row={PolicyType=key,GovernmentSlotType=slot,PrereqCivic=civic,Hash=800+i,Index=i}
        cards[i],cards[key],GameInfo.Types[key]=row,row,{Hash=row.Hash}
    end
    policy("POLICY_DISCIPLINE",military)
    policy("POLICY_SURVEY",military)
    policy("POLICY_URBAN_PLANNING",economic,"CIVIC_CODE_OF_LAWS")
    policy("POLICY_COLONIZATION",economic,"CIVIC_EARLY_EMPIRE")
    policy("POLICY_ILKUM",economic,"CIVIC_CRAFTSMANSHIP")
    policy("POLICY_GOD_KING",economic)
    local function effect(i,id,kind,values)
        table.insert(GameInfo.Modifiers,{ModifierId=id,ModifierType=kind})
        table.insert(GameInfo.PolicyModifiers,{PolicyType=cards[i].PolicyType,ModifierId=id})
        for name,value in pairs(values) do
            table.insert(GameInfo.ModifierArguments,{ModifierId=id,Name=name,Value=value})
        end
    end
    local modifier="MODIFIER_PLAYER_UNITS_ADJUST_UNIT_PRODUCTION"
    effect(3,"URBAN_PLANNING_ALLCITYPRODUCTION","MODIFIER_PLAYER_CITIES_ADJUST_CITY_YIELD_CHANGE",
           {Amount="1",YieldType="YIELD_PRODUCTION"})
    effect(4,"COLONIZATION_SETTLERPRODUCTION",modifier,{Amount="50",UnitType="UNIT_SETTLER"})
    effect(5,"ILKUM_BUILDERPRODUCTION",modifier,{Amount="30",UnitType="UNIT_BUILDER"})
    Game.IsAllowStrategicCommands=function(id) own(id);return mode()~="locked" end
    if setupOnly then return policy end
    local function keys(id) return own(id).cards or {-1,-1} end
    local function open(id)
        if now()<2 then return 0 end
        local n=0
        for _,v in ipairs(keys(id)) do if v==-1 then n=n+1 end end
        return n
    end
    local baseManager=CityManager.RequestOperation
    CityManager.RequestOperation=function(c,op,args)
        if args[5]~=11 then return baseManager(c,op,args) end
        local s=order()
        assert(now()==5 and s.build==0 and c:GetOwner()==Game.GetLocalPlayer())
        s.build=11
    end
    for id=0,1 do
        local p=Players[id]
        local base,cities=p.GetCulture,p.GetCities
        function p:GetCities()
            local list=cities(self)
            for _,city in list:Members() do
                city.GetYield=function() return keys(id)[2]==3 and 7 or 6 end
                city:GetBuildQueue().CanProduce=function(_,args)
                    return args.UnitType==(now()==5 and 11 or 12)
                end
            end
            return list
        end
        function p:GetCulture()
            local c=base(self)
            if c.GetSlotType then return c end
            c.GetTurnsLeft=k(arg[4]=="joint" and 2 or 4)
            c.GetCurrentGovernment=function() return now()<2 and -1 or 0 end
            c.GetNumPolicySlots=function() return now()<2 and 0 or 2 end
            c.GetSlotType=function(_,i)
                if mode()=="wild" then return i==0 and 3 or 1 end
                return i+1
            end
            c.GetSlotPolicy=function(_,i) return keys(id)[i+1] end
            c.GetNumPolicySlotsOpen=function() return open(id) end
            c.GetCostToUnlockPolicies=function()
                local s=own(id)
                if mode()=="price" and s.checked then return 20 end
                return (now()==2 or now()==5) and 0 or 25
            end
            c.CivicCompletedThisTurn=function() return now()==2 or now()==5 end
            c.PolicyChangeMade=function() return own(id).changed==now() end
            c.IsPolicyBanned=function(_,h) return h==801 and id==1 end
            c.IsPolicyObsolete=function(_,h) return h==802 and id==0 end
            c.CanPolicyBeSlotted=function(_,h)
                local s=own(id)
                s.checked=true
                for _,idx in ipairs(keys(id)) do if h==800+idx then return false end end
                if mode()=="missing" and h>=803 then return false end
                if h==804 then return now()>=5 end
                return h~=805
            end
            c.RequestPolicyChanges=function(_,clear,add)
                assert(mode()~="locked" and mode()~="price" and mode()~="missing")
                assert(#clear==2 and clear[1]==0 and clear[2]==1 and add[2]==nil)
                local s=order()
                assert(s.changed~=now() and (now()==2 or now()==5))
                local militaryHash=801+id
                if mode()=="wild" then
                    assert(add[1]==militaryHash and add[0]>=803 and now()==2)
                else
                    assert(add[0]==militaryHash and add[1]==(now()==2 and 803 or 804))
                end
                if mode()=="lost_cards" then return end
                s.cards={add[0]-800,add[1]-800}
                if mode()=="swapped" then s.cards={s.cards[2],s.cards[1]} end
                s.changed=now()
            end
            return c
        end
    end
    NotificationManager.GetFirstEndTurnBlocking=function(id)
        return open(id)>0 and 10 or 0
    end
    if arg[4]=="joint" then
        local multi=dofile(arg[6])
        return multi(run,own,order,unit,k,members,mode)
    end
    local result=run("free","|complete",20)
    assert(result:find("|sent|cards|"..gov..",POLICY_DISCIPLINE,POLICY_URBAN_PLANNING|fill",1,true))
    assert(result:find("|sent|cards|"..gov..",POLICY_SURVEY,POLICY_COLONIZATION|",1,true))
    run("wild","|complete",20)
    run("swapped","|mismatch",2)
    run("lost_cards","|timeout",2)
    run("missing","|blocker",2)
    run("price","|card_locked",2)
    run("locked","|blocker",2)
    table.insert(GameInfo.ModifierArguments,{ModifierId="COLONIZATION_SETTLERPRODUCTION",Name="Amount",Value="99"})
    run("changed_rule","|card_rules",2)
    return result
end
