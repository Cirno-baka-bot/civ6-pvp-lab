-- The command and health change are injected, never included in training.
return function(play,own,order,unit,k,members,mode,rows)
    local seat,turn=Game.GetLocalPlayer,Game.GetCurrentGameTurn
    local variant,requests,reads
    local fighters={}
    Game.GetReligion=k({})
    GlobalParameters.EXPERIENCE_PROMOTE_HEALED=50
    UnitCommandTypes={PROMOTE=31,PARAM_PROMOTION_TYPE=32}
    UnitCommandResults={PROMOTIONS=15}
    local amounts={}
    for row in GameInfo.ModifierArguments() do amounts[#amounts+1]=row end
    for _,v in ipairs({{"BATTLECRY_BONUS_VS_MELEE_RANGED",7},{"TORTOISE_DEFENSE_BONUS_VS_RANGED_COMBAT",10}}) do
        amounts[#amounts+1]={Name="Amount",ModifierId=v[1],Value=v[2]}
    end
    GameInfo.ModifierArguments=rows(amounts)
    GameInfo.UnitPromotions={
        [0]={UnitPromotionType="PROMOTION_BATTLECRY",Index=0,Level=1,PromotionClass="PROMOTION_CLASS_MELEE"},
        [3]={UnitPromotionType="PROMOTION_TORTOISE",Index=3,Level=1,PromotionClass="PROMOTION_CLASS_MELEE"}}
    GameInfo.Units[501]={UnitType="UNIT_ARCHER"}
    for id=0,1 do
        local p=Players[id]
        p.GetReligion=k({GetPantheon=k(-1),CanCreatePantheon=k(false)})
        local u=unit(id,2)
        fighters[id]=u
        u.GetID=k(75)
        u.GetPlotId=k(3020)
        u.GetX=k(20)
        u.GetY=k(10)
        u.GetDamage=function()
            return own(id).promo and (variant=="bad_heal" and 16 or 15) or 65
        end
        u.GetExperience=k({GetPromotions=function()
            local value=own(id).promo
            if value then return {variant=="bad_id" and 3 or value} end
            return {}
        end})
        u.IsReadyToMove=function() return not own(id).promo end
        u.GetMovesRemaining=function() return u:IsReadyToMove() and 2 or 0 end
        u.GetAttacksRemaining=k(1)
        local base=p.GetUnits
        p.GetUnits=function(self)
            local old=base(self)
            if turn()~=11 then return old end
            local list={u}
            for _,v in old:Members() do list[#list+1]=v end
            local result=members(list)
            result.GetFirstReadyUnit=old.GetFirstReadyUnit
            return result
        end
        local visible=PlayersVisibility[id].IsVisible
        PlayersVisibility[id].IsVisible=function(self,x,y)
            if x>=20 then own(id);return x<=23 end
            return visible(self,x,y)
        end
    end
    local adj,occupants=Map.GetAdjacentPlot,Units.GetUnitsInPlotLayerID
    Map.GetAdjacentPlot=function(x,y,d)
        if x<20 then return adj(x,y,d) end
        if x==20 and d<4 then
            return {GetX=k(21+d),GetY=k(10),GetIndex=k(3021+d),GetOwner=k(-1)}
        end
    end
    Units.GetUnitsInPlotLayerID=function(x,y,...)
        if x<20 then return occupants(x,y,...) end
        assert(x<24,"hidden plot read")
        local foe=unit(1-seat(),x==21 and 2 or 501)
        foe.GetDamage=k(x==21 and 35 or 0)
        foe.GetRangedCombat=k(x==21 and 0 or 25)
        foe.visible=x==21 or seat()==1
        return {foe}
    end
    local get,targets=UnitManager.GetUnit,UnitManager.GetReachableTargets
    UnitManager.GetUnit=function(id,i)
        if i~=75 then return get(id,i) end
        assert(id==seat())
        return fighters[id]
    end
    UnitManager.GetReachableTargets=function(u)
        if u:GetID()==75 then return {} end
        return targets(u)
    end
    UnitManager.CanStartCommand=function(u,op,visible,results)
        assert(op==31 and results==true)
        if u:GetID()~=75 or own(seat()).promo then return false end
        if not visible then return true end
        reads=reads+1
        if variant=="changed" and reads==2 then return false end
        return true,{[15]=variant=="reverse" and {3,0} or {0,3}}
    end
    UnitManager.RequestCommand=function(u,op,params)
        local id=seat()
        assert(turn()==11 and u==fighters[id] and op==31 and params[32]==id*3)
        if #VeteranSource>0 then
            local count=0
            local env={Game=Game,Players={[id]={GetUnits=k({FindID=function(_,i) assert(i==75);return u end})}},
                UnitCommandTypes=UnitCommandTypes,UnitManager={RequestCommand=function(v,cmd,args)
                    assert(u==v and cmd==op and args[32]==params[32]);count=count+1
                end}}
            assert(load(VeteranSource,"installed promotion button","t",env))()
            env.OnPromoteUnit(params[32],75)
            assert(count==1)
        end
        local s=order()
        assert(not s.promo)
        requests=requests+1
        if variant~="lost" then s.promo=params[32] end
    end
    local function run(name,reason,count)
        variant,requests,reads=name,0,0
        local log=play("late",reason or "|terminal|0|VICTORY_CONQUEST|-",reason and 20 or 24)
        assert(requests==count)
        return log
    end
    local log=run("normal",nil,2)
    assert(log==run("reverse",nil,2))
    run("changed","|veteran_changed",0)
    run("bad_id","|mismatch",1)
    run("bad_heal","|mismatch",1)
    run("lost","|timeout",1)
    return log
end
