-- Inject the same two visible targets for each side after the normal declaration.
return function(play,own,order,unit,k,members)
    local seat,turn=Game.GetLocalPlayer,Game.GetCurrentGameTurn
    local shooters={}
    Game.GetReligion=k({})
    local function here() return turn()==11 end
    for id=0,1 do
        local actor=Players[id]
        actor.GetReligion=k({GetPantheon=k(-1),CanCreatePantheon=k(false)})
        local shooter=unit(id,3)
        shooters[id]=shooter
        shooter.GetID=k(45)
        shooter.GetComponentID=k(45)
        shooter.GetX=k(22)
        shooter.GetPlotId=k(22)
        shooter.GetRangedCombat=k(25)
        shooter.GetRange=k(2)
        shooter.GetAttacksRemaining=function() return own(id).fired and 0 or 1 end
        shooter.IsReadyToMove=function() return not own(id).fired end
        local read=actor.GetUnits
        function actor:GetUnits()
            local base=read(self)
            if not here() then return base end
            local list={shooter}
            for _,u in base:Members() do list[#list+1]=u end
            local result=members(list)
            result.GetFirstReadyUnit=base.GetFirstReadyUnit
            return result
        end
        local vis=PlayersVisibility[id].IsVisible
        PlayersVisibility[id].IsVisible=function(self,x,y)
            if here() and x>=20 and x<=25 then own(id);return true end
            return vis(self,x,y)
        end
    end
    local get,targets=UnitManager.GetUnit,UnitManager.GetOperationTargets
    UnitManager.GetUnit=function(id,number)
        if number~=45 then return get(id,number) end
        assert(here() and seat()==id)
        return shooters[id]
    end
    UnitManager.GetOperationTargets=function(u,op)
        if u~=shooters[seat()] then return targets(u,op) end
        assert(here() and op==7)
        return {{23,21},{9,9}}
    end
    local units=Units.GetUnitsInPlotLayerID
    Units.GetUnitsInPlotLayerID=function(x,...)
        if not here() or (x~=21 and x~=23) then return units(x,...) end
        local v=unit(1-seat(),2)
        v.visible=true
        v.GetID=k(x==21 and 91 or 92)
        v.GetComponentID=v.GetID
        v.GetDamage=function()
            local fired=own(seat()).fired==x
            if x==21 then return fired and 78 or 49 end
            return fired and 58 or 27
        end
        return {v}
    end
    local sim,request=CombatManager.SimulateAttackVersus,UnitManager.RequestOperation
    CombatManager.SimulateAttackVersus=function(a,b,kind)
        if a~=45 then return sim(a,b,kind) end
        assert(kind==2 and (b==91 or b==92))
        return {2,{25,0,0},{b==91 and 26 or 24,0,b==91 and 29 or 31}}
    end
    local count=0
    UnitManager.RequestOperation=function(u,op,args)
        if u~=shooters[seat()] then return request(u,op,args) end
        assert(here() and op==7 and (args[3]==21 or args[3]==23) and args[4]==0)
        local s=order()
        assert(not s.fired)
        s.fired=args[3]
        count=count+1
    end
    local result=play("late","|terminal|0|VICTORY_CONQUEST|-",24)
    assert(count==2)
    return result
end
