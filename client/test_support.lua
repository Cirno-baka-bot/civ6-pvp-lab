-- A single shot has two targets. Only one is reachable by the warrior.
return function(play,own,order,unit,k,members,mode)
    local seat,turn=Game.GetLocalPlayer,Game.GetCurrentGameTurn
    local function active() return seat()==0 and turn()==2 end
    local shooter=unit(0,2)
    shooter.GetID=k(44)
    shooter.GetComponentID=k(44)
    shooter.GetX=k(4)
    shooter.GetRange=k(2)
    shooter.GetRangedCombat=k(25)
    shooter.IsReadyToMove=function() return not own(0).fired end
    shooter.GetAttacksRemaining=function() return own(0).fired and 0 or 1 end
    local function target(id)
        local v=unit(1,2)
        v.GetID=k(id)
        v.GetComponentID=k(id)
        v.visible=true
        v.GetDamage=function()
            if id==91 then return own(0).fired and 82 or 52 end
            return 69
        end
        return v
    end
    local near,far=target(91),target(92)
    local list,get,plots=Players[0].GetUnits,UnitManager.GetUnit,Units.GetUnitsInPlotLayerID
    Players[0].GetUnits=function(self)
        local base=list(self)
        if not active() then return base end
        local all={shooter}
        for _,u in base:Members() do all[#all+1]=u end
        local result=members(all)
        result.GetFirstReadyUnit=base.GetFirstReadyUnit
        return result
    end
    UnitManager.GetUnit=function(id,num)
        if num==44 then assert(active() and id==0);return shooter end
        return get(id,num)
    end
    Units.GetUnitsInPlotLayerID=function(x,y,...)
        if active() then
            if x==6 and not own(0).advanced then return {near} end
            if x==3 then return {far} end
        end
        return plots(x,y,...)
    end
    local targets,attack=UnitManager.GetOperationTargets,UnitManager.GetReachableTargets
    UnitManager.GetOperationTargets=function(u,op)
        if u~=shooter then return targets(u,op) end
        local s=own(0)
        if mode()=="changed" and s.menu then return {{3},{9}} end
        s.menu=true
        return {{6,3},{9,9}}
    end
    UnitManager.GetReachableTargets=function(u)
        if active() and mode()=="lost_target" and own(0).fired then return {} end
        return attack(u)
    end
    CombatManager.SimulateAttackVersus=function(a,b,kind)
        assert(active())
        if kind==2 then
            assert(a==44 and (b==91 or b==92))
            return {2,{25,0,0},{25,0,30}}
        end
        assert(kind==nil and a==42 and b==91)
        if own(0).fired then return {1,{23,0,27},{20,0,18}} end
        return {1,{20,0,30},{20,0,30}}
    end
    local request=UnitManager.RequestOperation
    UnitManager.RequestOperation=function(u,op,args)
        if not active() then return request(u,op,args) end
        if op==7 then
            assert(not own(0).fired and u==shooter and args[3]==6)
            order().fired=true
        elseif op==2 and args[5]==1 then
            local s=order()
            assert(s.fired and args[3]==6 and mode()~="lost_target")
            s.resolved,s.advanced,s.x,s.moves=true,true,6,0
        else request(u,op,args) end
    end
    local blocking=NotificationManager.GetFirstEndTurnBlocking
    NotificationManager.GetFirstEndTurnBlocking=function(id)
        if active() and mode()=="lost_target" and own(0).fired then return 1 end
        return blocking(id)
    end
    play("changed","|ranged_changed",2)
    local lost=play("lost_target","|blocker",2)
    assert(not lost:find("|sent|melee|",1,true))
    local result=play("late","|terminal|0|VICTORY_CONQUEST|-",6)
    assert(result:find("|shot|44|91|48|0|0|1|2|support",1,true))
    assert(result:find("|effect|hp_18",1,true) and result:find("|sent|melee|42,5,0,6,0",1,true))
    return result
end
