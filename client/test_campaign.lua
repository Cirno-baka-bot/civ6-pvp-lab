-- Scripted callbacks for PAIR4. Neither a game simulator nor training data.
return function(run,own,order,unit,k,members,mode,event)
    local seat,turn=Game.GetLocalPlayer,Game.GetCurrentGameTurn
    local war,delay,wall,held,keep,ended,wait,dead,declared
    Events={TeamVictory=event()}
    GlobalParameters=GlobalParameters or {}
    GlobalParameters.COMBAT_BASE_DAMAGE=24
    GlobalParameters.COMBAT_MAX_EXTRA_DAMAGE=12
    Game.IsVictoryEnabled=function(name)
        if name=="VICTORY_SCORE" or name=="VICTORY_DIPLOMATIC" then return mode()=="score" end
        return name~="VICTORY_RELIGIOUS" or mode()=="religion"
    end
    GameInfo.Victories={[2]={VictoryType="VICTORY_CONQUEST"},[3]={VictoryType="VICTORY_TECHNOLOGY"}}
    GameInfo.Districts[55]={CityCenter=true}
    function CampaignTestTick()
        if ended then
            wait=wait+1
            if wait==2 and (mode()=="late" or mode()=="border") then dead=true end
            if wait==3 then Events.TeamVictory(14,ended) end
        end
    end
    Game.GetWinningTeam=function()
        if ended and wait>=4 then return 14,ended end
    end
    local function play(name,ending,n)
        war,delay,wall,held,keep,ended,wait,dead,declared=false,0,25,{},nil,nil,0,false,0
        return run(name,ending,n)
    end
    local function city(x,id,owner)
        local q={GetCurrentProductionTypeHash=k(12),GetSize=k(1),GetUnitProgress=k(0),GetUnitCost=k(40)}
        return {GetID=k(id),GetX=k(x),GetY=k(0),GetOwner=k(owner),GetOriginalOwner=k(1),
            IsOriginalCapital=k(x==8),GetJustConqueredFrom=k(1),GetPopulation=k(2),GetYield=k(2),
            GetDistrictID=k(100+x),GetBuildQueue=k(q)}
    end
    local bow=unit(0,2)
    bow.GetRangedCombat=k(25)
    bow.GetID=k(43)
    bow.GetX=k(6)
    bow.GetRange=k(2)
    local function bowTurn() return turn()==(arg[7] and 12 or 3) end
    bow.IsReadyToMove=function() return bowTurn() and not own(0).shot end
    bow.GetAttacksRemaining=function() return own(0).shot and 0 or 1 end
    local settler=unit(1,1)
    local companion=unit(0,2)
    companion.GetID=k(44)
    companion.GetX=k(2)
    companion.IsReadyToMove=k(false)
    companion.GetMovesRemaining=k(0)
    settler.GetID=k(70)
    settler.GetX=k(10)
    for id=0,1 do
        local p=Players[id]
        p.GetTeam=k(14+id)
        p.IsAlive=function() return id==0 or not dead end
        local cities,units=p.GetCities,p.GetUnits
        function p:GetCities()
            local s=own(id)
            local list={}
            for _,c in cities(self):Members() do
                if id==1 then c.GetX=k(8) end
                if id==0 or not held[8] then list[#list+1]=c end
            end
            if s.second and not held[10] then list[#list+1]=city(10,17,1) end
            if id==0 then
                for _,c in pairs(held) do list[#list+1]=c end
            end
            local result=members(list)
            result.GetNextCapturedCity=function()
                assert(seat()==id)
                return keep
            end
            return result
        end
        function p:GetUnits()
            local s=own(id)
            local second=id==1 and turn()==2 and not s.second
            local list=second and {settler} or {}
            if id==0 and mode()=="border" and (turn()==1 or turn()==11) then list[#list+1]=companion end
            if id==0 and bowTurn() then list[#list+1]=bow end
            local base=units(self)
            for _,u in base:Members() do
                function u:GetPlotId() return self:GetX() end
                if id==1 and u:GetUnitType()==1 then u.GetX=k(8) end
                list[#list+1]=u
            end
            local result=members(list)
            result.GetFirstReadyUnit=function()
                if second then return settler end
                if id==0 and bow:IsReadyToMove() then return bow end
                return base.GetFirstReadyUnit()
            end
            return result
        end
        p.GetDiplomacy=function()
            own(id)
            return {HasMet=k(mode()~="unmet"),IsAtWarWith=function(_,other)
                assert(other==1-id)
                if delay>0 then delay=delay-1;if delay==0 then war=true end end
                return war
            end,IsDiplomaticActionValid=function(_,kind,other,test)
                assert(kind=="DIPLOACTION_DECLARE_SURPRISE_WAR" and other==1-id and test==true)
                if mode()=="edge_changed" then own(id).disappeared=true end
                return mode()~="invalid"
            end}
        end
        PlayersVisibility[id].IsVisible=function(_,x)
            local s=own(id)
            if mode()=="fog_edge" and x>=6 then return false end
            if mode()=="border" then return id==0 and math.abs(x-s.x)<=2 end
            local contact=arg[7] and mode()=="late" and turn()>=11
            return id==0 and math.abs(x-s.x)<=3 and (x<8 or contact or (not arg[7] and mode()~="hidden"))
        end
        if id==1 then PlayersVisibility[id].IsVisible=function(_,x) own(id);return x==8 or x==10 end end
    end
    DiplomacyManager={RequestSession=function(a,b,kind)
        assert(a==0 and b==1 and kind=="DECLARE_SURPRISE_WAR" and not war and delay==0)
        order()
        declared=declared+1
        if mode()~="no_war" then delay=3 end
    end}
    local function plot(x)
        local function owner()
            if arg[8] and x>=6 then
                assert(PlayersVisibility[seat()]:IsVisible(x,0))
                if x==8 or x==10 then return 1 end
                if turn()<11 or own(seat()).disappeared or not ({late=true,border=true,unmet=true,invalid=true,
                        no_war=true,fog_edge=true,edge_changed=true})[mode()] then return 9 end
            end
            return x>=6 and 1 or -1
        end
        return {GetIndex=k(x),GetX=k(x),GetY=k(0),GetOwner=owner,
            GetDistrictType=k((x==8 or x==10) and 55 or -1),IsWater=k(false),IsImpassable=k(false)}
    end
    Map.GetAdjacentPlot=function(x,y,d)
        if d==0 then return plot(x+1) end
        if d==1 and x>0 then return plot(x-1) end
    end
    Map.GetPlotByIndex=plot
    Units.GetUnitsInPlotLayerID=function(x)
        assert(PlayersVisibility[seat()]:IsVisible(x,0))
        return {}
    end
    CityManager.GetCityAt=function(x,y)
        assert(PlayersVisibility[seat()]:IsVisible(x,y))
        if x==8 or (x==10 and turn()>=3) then return held[x] or city(x,x==8 and 12 or 17,1) end
    end
    DefenseTypes={DISTRICT_GARRISON=1,DISTRICT_OUTER=2}
    CityManager.GetDistrictAt=function(x,y)
        assert(seat()==0 and war and PlayersVisibility[0]:IsVisible(x,y))
        return {GetID=k(100+x),GetOwner=k(1),GetType=k(55),
            GetMaxDamage=function(_,t) return t==1 and 200 or 100 end,
            GetDamage=function(_,t) return t==1 and 180 or 100-(x==8 and wall or 0) end}
    end
    UnitOperationTypes.RANGE_ATTACK=7
    UnitOperationTypes.PARAM_FLAGS=77
    UnitOperationResults={PLOTS=1,MODIFIERS=2,MODIFIER_IS_TARGET=9}
    UnitManager.GetOperationTargets=function(u) assert(u==bow);return {{8},{9}} end
    UnitManager.GetReachableTargets=function(u)
        if seat()~=0 or not war then return {} end
        return {u:GetX()+1}
    end
    UnitManager.GetReachableMovement=function(u)
        if FirstMenu and seat()==1 then
            if FirstMenu.range=="absent" then return nil end
            if FirstMenu.range=="invalid" then return false end
        end
        return seat()==0 and {u:GetX()+1} or {}
    end
    UnitManager.GetMoveToPathEx=function(u,goal)
        local plots,turns={},{}
        for i=u:GetPlotId(),goal do
            plots[#plots+1]=i
            turns[#turns+1]=1
        end
        return {plots=plots,turns=turns}
    end
    local get=UnitManager.GetUnit
    UnitManager.GetUnit=function(id,num)
        if num==43 then assert(id==0);return bow end
        return get(id,num)
    end
    CombatTypes.RANGED=2
    CombatResultParameters.ID=4
    CombatResultParameters.DEFENSE_DAMAGE_TO=5
    ComponentType={DISTRICT=9}
    CombatManager.SimulateAttackInto=function(_,kind,x)
        assert(war and not held[x] and (x==8 or x==10))
        local dst={player=1,id=100+x,type=mode()=="garrison" and 2 or 9}
        if kind==2 then return {2,{0,0,0},{0,0,0,dst,25}} end
        assert(kind==nil)
        if wall>0 then return {1,{0,0,8},{0,0,1,dst,5}} end
        return {1,{0,0,8},{0,0,25,dst,0}}
    end
    local request=UnitManager.RequestOperation
    UnitManager.RequestOperation=function(u,op,args)
        if arg[8] and op==2 and args[3]>=6 then assert(war and delay==0) end
        if u==settler then
            assert(op==1);order().second=true
        elseif u==bow and op==4 then
            assert(not war)
            order().shot=true
        elseif op==7 then
            assert(u==bow and args[3]==8 and wall==25)
            order().shot=true
            if mode()=="false_capture" then held[8]=city(8,28,0) end
            wall=mode()=="no_damage" and 25 or 0
        elseif op==2 and args[5]==1 then
            local x=args[3]
            local s=order()
            assert(wall==0 and x==s.x+1 and not keep and not held[x] and war)
            s.x,s.moves,s.resolved=x,0,true
            held[x]=city(x,20+x,0)
            keep=held[x]
            if mode()=="early" then ended=2;Events.TeamVictory(14,2) end
        else request(u,op,args) end
    end
    CityCommandTypes={DESTROY=8}
    CityDestroyDirectives={KEEP=5,RAZE=4}
    CityManager.CanStartCommand=function(c,op,args)
        assert(c==keep and op==8 and args[77]==5)
        return mode()~="no_keep"
    end
    CityManager.RequestCommand=function(c,op,args)
        assert(CityManager.CanStartCommand(c,op,args))
        order()
        if keep:GetX()==10 then ended=2 end
        keep=nil
    end
    local pass=UI.RequestAction
    UI.RequestAction=function(...)
        assert(not keep and (not ended or mode()=="late"))
        own(seat()).resolved=false
        if mode()=="science" and seat()==1 and turn()==1 then ended=3;Events.TeamVictory(14,3) end
        pass(...)
    end
    if arg[4]=="strategy" then
        return dofile(arg[6])(play,own,order,unit,k,members,mode)
    end
    play("religion","|overlap",0)
    play("online",nil,0)
    for _,name in ipairs({"invalid","unmet","hidden"}) do
        play(name,"|complete",20)
        assert(declared==0)
    end
    play("no_war","|timeout",2);assert(declared==1)
    play("garrison","|api",4)
    play("false_capture","|unexpected_city",4)
    play("no_damage","|timeout",4)
    play("no_keep","|api",4)
    local science=play("science","|terminal|0|VICTORY_TECHNOLOGY|-",2)
    local early=play("early","|terminal|0|VICTORY_CONQUEST|assault",4)
    local late=play("late","|terminal|0|VICTORY_CONQUEST|-",6)
    assert(declared==1)
    assert(late:find("|effect|defense,20,0",1,true))
    assert(late:find("|3|1|snapshot|17|",1,true))
    if arg[4]=="support" then
        return dofile(arg[6])(play,own,order,unit,k,members,mode)
    end
    return late.."#SESSION#"..early.."#SESSION#"..science
end
