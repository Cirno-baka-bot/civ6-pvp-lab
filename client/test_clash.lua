-- Independent two-on-two menus on the declaration turn. Case 2400072.
return function(play,own,order,unit,k,members)
    local seat,turn=Game.GetLocalPlayer,Game.GetCurrentGameTurn
    local function here() return turn()==11 end
    local variant,requests,reads
    local teams={[0]={},[1]={}}
    Game.GetReligion=k({})
    for id=0,1 do
        local p=Players[id]
        p.GetReligion=k({GetPantheon=k(-1),CanCreatePantheon=k(false)})
        for n=1,2 do
            local u=unit(id,2)
            teams[id][n]=u
            u.GetID=k(50+n)
            u.GetComponentID=u.GetID
            u.GetDamage=function()
                local count=own(id).contacts or 0
                if n==1 then return count>1 and 63 or 37 end
                return count>0 and 68 or 34
            end
            u.IsReadyToMove=function() return (own(id).contacts or 0)<3-n end
            u.GetX=function() return n==1 and 20 or 21 end
            u.GetY=function() return n==1 and own(id).contacts==2 and 11 or 10 end
            u.GetPlotId=k(1500+n)
            u.GetAttacksRemaining=function() return u:IsReadyToMove() and 1 or 0 end
            u.GetMovesRemaining=u.GetAttacksRemaining
        end
        local get=p.GetUnits
        p.GetUnits=function(self)
            local base=get(self)
            if not here() then return base end
            local list={teams[id][1],teams[id][2]}
            for _,u in base:Members() do list[#list+1]=u end
            local result=members(list)
            result.GetFirstReadyUnit=function()
                for _,u in ipairs(teams[id]) do if u:IsReadyToMove() then return u end end
                return base.GetFirstReadyUnit()
            end
            return result
        end
        local old=PlayersVisibility[id].IsVisible
        PlayersVisibility[id].IsVisible=function(self,x,y)
            if here() and x>=20 then own(id);return x<=21 end
            return old(self,x,y)
        end
    end
    local adjacent,plot,distance=Map.GetAdjacentPlot,Map.GetPlotByIndex,Map.GetPlotDistance
    Map.GetAdjacentPlot=function(x,y,d)
        if here() and y>=9 then return nil end
        return adjacent(x,y,d)
    end
    Map.GetPlotByIndex=function(id)
        if not here() or id<2001 then return plot(id) end
        return {GetIndex=k(id),GetX=k(id==2003 and 40 or 20),GetY=k(id==2001 and 9 or 11),GetDistrictType=k(-1)}
    end
    Map.GetPlotDistance=function(x,y,xx,yy)
        if y==10 and (x==20 or x==21) and xx==20 and (yy==9 or yy==11) then return 1 end
        return distance(x,y,xx,yy)
    end
    local get,targets,can=UnitManager.GetUnit,UnitManager.GetReachableTargets,UnitManager.CanStartOperation
    UnitManager.GetUnit=function(id,n)
        if not here() or n<51 or n>52 then return get(id,n) end
        assert(seat()==id)
        return teams[id][n-50]
    end
    UnitManager.GetReachableTargets=function(u)
        if not here() or (u:GetID()~=51 and u:GetID()~=52) then return targets(u) end
        if PartialContact and u:GetID()==52 then return {2002,2003} end
        if variant=="reverse" then return {2002,2001,2003} end
        return {2001,2002,2003}
    end
    UnitManager.CanStartOperation=function(u,op,args,params,...)
        if here() and (u:GetID()==51 or u:GetID()==52) then
            assert(u:GetOwner()==seat() and op==2 and params[5]==1 and params[3]==20)
            reads=reads+1
            return not (variant=="changed" and reads>(PartialContact and 3 or 4))
        end
        return can(u,op,args,params,...)
    end
    local units=Units.GetUnitsInPlotLayerID
    Units.GetUnitsInPlotLayerID=function(x,y,...)
        if not here() or x<20 then return units(x,y,...) end
        assert(x~=40,"hidden unit read")
        local count=own(seat()).contacts or 0
        if y==11 and count==2 then return {} end
        local v=unit(1-seat(),2)
        v.visible=true
        v.GetID=k(y==9 and 91 or 92)
        v.GetComponentID=v.GetID
        v.GetDamage=k(y==9 and 20 or count==1 and 67 or 41)
        return {v}
    end
    local sim,send=CombatManager.SimulateAttackVersus,UnitManager.RequestOperation
    CombatManager.SimulateAttackVersus=function(i,j,kind)
        if i~=51 and i~=52 then return sim(i,j,kind) end
        assert(here() and (j==91 or j==92) and kind==nil)
        local second=own(seat()).contacts==1
        local taken=j==91 and 32 or second and 27 or i==51 and 30 or 29
        local dealt=j==91 and 28 or second and 33 or i==51 and 30 or 31
        if variant=="modified" and reads>(PartialContact and 3 or 4) and i==51 and j==91 then dealt=dealt+1 end
        return {1,{20,i==51 and -4 or -3,taken},{20,j==91 and -2 or second and -7 or -4,dealt}}
    end
    UnitManager.RequestOperation=function(u,op,args)
        local i=u:GetID()
        if not here() or (i~=51 and i~=52) then return send(u,op,args) end
        local s=order()
        requests=requests+1
        assert(op==2 and i==(s.contacts and 51 or 52) and args[3]==20 and args[4]==11 and args[5]==1)
        if variant~="lost" then s.contacts=(s.contacts or 0)+1 end
    end
    local function run(which,stop,n)
        variant,requests,reads=which,0,0
        local result=play("late",stop or "|terminal|0|VICTORY_CONQUEST|-",stop and 20 or 24)
        assert(requests==n)
        return result
    end
    local result=run("normal",nil,4)
    assert(result==run("reverse",nil,4))
    run("changed","|contact_changed",0)
    run("modified","|contact_changed",0)
    run("lost","|timeout",1)
    return result
end
