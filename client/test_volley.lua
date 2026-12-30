-- Reuse the two-seat handoff fixture, injecting a two-shooter menu for the first seat only.
return function(run,own,order,unit,k,members,mode)
    local archers={}
    local function active()
        return Game.GetLocalPlayer()==0 and Game.GetCurrentGameTurn()==1
    end
    GameInfo.Units[3]={Hash=13,UnitType="UNIT_ARCHER",Index=3,Domain="DOMAIN_LAND",
                       FormationClass="FORMATION_CLASS_LAND_COMBAT"}
    UnitOperationTypes.RANGE_ATTACK=9
    UnitOperationResults={PLOTS=1,MODIFIERS=2,MODIFIER_IS_TARGET=4}
    CombatTypes.RANGED=2
    local baseGetUnits=Players[0].GetUnits
    local baseGetUnit=UnitManager.GetUnit
    local baseOrder=UnitManager.RequestOperation
    local basePlots=Units.GetUnitsInPlotLayerID
    local baseTarget=Map.GetPlotByIndex
    local function defender(id)
        local v=unit(1,2)
        v.GetID=k(id)
        v.GetComponentID=k(id)
        v.visible=true
        v.GetDamage=function()
            if id==91 and own(0).hit then return mode()=="outside" and 71 or 96 end
            return 70
        end
        return v
    end
    local a,b=defender(91),defender(92)
    for i=1,2 do
        local archer=unit(0,3)
        archer.GetID=k(i)
        archer.GetComponentID=k(i)
        archer.GetX=k(i)
        archer.GetRangedCombat=k(25)
        archer.GetCombat=k(15)
        archer.GetAttacksRemaining=function() return own(0)[i] and 0 or 1 end
        archer.GetMovesRemaining=archer.GetAttacksRemaining
        archer.IsReadyToMove=function() return not own(0)[i] end
        archers[i]=archer
    end
    Players[0].GetDiplomacy=function()
        return {IsAtWarWith=function() return active() and not own(0)[1] end}
    end
    Players[0].GetUnits=function(self)
        if not active() or not own(0).city then return baseGetUnits(self) end
        local list=members(archers)
        list.GetFirstReadyUnit=function()
            for _,u in ipairs(archers) do if u:IsReadyToMove() then return u end end
        end
        return list
    end
    UnitManager.GetUnit=function(seat,num)
        if active() and archers[num] then assert(seat==0);return archers[num] end
        return baseGetUnit(seat,num)
    end
    UnitManager.GetOperationTargets=function(u,op)
        assert(op==9 and active() and not own(0)[u:GetID()])
        if mode()=="shape" then return {{3},{}} end
        if u==archers[2] then return {{3,5,4},{4,4,0}} end
        if mode()=="zero_defense" then return {{0},{4}} end
        if own(0)[2] and mode()=="mask" then return {{0},{4}} end
        return {{0,3,5,4,3},{4,4,4,0,4}}
    end
    Map.GetPlotByIndex=function(id)
        assert(id~=4,"untargetable hex")
        return baseTarget(id)
    end
    Units.GetUnitsInPlotLayerID=function(x)
        if not active() then return basePlots(x) end
        assert(x~=5,"invisible plot")
        if x==0 then return {b} end
        if x==3 then
            if own(0).gone then return {} end
            return {a}
        end
        return {}
    end
    CombatManager.SimulateAttackVersus=function(s,t,kind)
        assert(active() and kind==2 and not (s==2 and t==92))
        local bonus=own(0).hit and t==91 and 2 or 0
        local hit=bonus==2 and 4 or 30
        if t==91 and mode()=="zero_defense" then return {2,{15,0,0},{5,-7,30}} end
        if t==91 and mode()=="bad_zero" then return {2,{15,0,0},{5,-7,12}} end
        if mode()=="bad_preview" then hit=29 end
        return {2,{25,bonus,0},{25,0,hit}}
    end
    UnitManager.RequestOperation=function(u,op,args)
        if op~=9 then return baseOrder(u,op,args) end
        assert(active() and args[4]==0 and not args[5])
        local s=order()
        local id=u:GetID()
        assert(not s[id])
        if id==2 then
            assert(not s[1] and args[3]==3)
            if mode()=="missing_shot" then return end
            if mode()=="lethal" or mode()=="zero_defense" then s.gone=true else s.hit=true end
        else
            assert(s[2],"did not use constrained archer first")
            if mode()=="lethal" or mode()=="mask" or mode()=="zero_defense" then assert(args[3]==0)
            else assert(args[3]==3 and s.hit) end
            if args[3]==3 then s.gone=true else
                b.GetDamage=function() return own(0)[1] and 95 or 70 end
            end
            s.moves=0
        end
        s[id]=true
    end
    local result=run("focus","|complete",20)
    assert(result:find("|shot|2|91|30|0|32768|2|2|learned",1,true))
    assert(result:find("|shot|1|91|4|2|65536|1|2|single",1,true))
    assert(result:find("|effect|hp_4",1,true) and result:find("|effect|vacant",1,true))
    assert(run("lethal","|complete",20):find("|shot|1|92|30|",1,true))
    assert(run("mask","|complete",20):find("|shot|1|92|30|",1,true))
    run("bad_preview","|ranged_preview",0)
    if LabZeroDefense then
        assert(run("zero_defense","|complete",20):find("|shot|2|91|30|15|",1,true))
        run("bad_zero","|ranged_preview",0)
    end
    run("missing_shot","|timeout",0)
    run("outside","|mismatch",0)
    run("shape","|ranged_shape",0)
    return result
end
