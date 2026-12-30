-- Both seats see a fork north of their own capital. The eastern route reaches distance four.
return function(play,own,order,unit,k,members,mode)
    local seat,turn=Game.GetLocalPlayer,Game.GetCurrentGameTurn
    local function anchor(id) return id*8 end
    local pieces={}
    local sent,reads,ended
    GlobalParameters=GlobalParameters or {CITY_MIN_RANGE=3}
    Game.GetReligion=k({})
    for id=0,1 do
        local p=Players[id]
        p.GetReligion=k({GetPantheon=k(-1),CanCreatePantheon=k(false)})
        local u=unit(id,1)
        pieces[id]=u
        u.GetID=k(80)
        u.GetX=function() return own(id).tx or anchor(id) end
        u.GetY=function() return own(id).ty or 1 end
        u.GetPlotId=function() return 100*u:GetY()+u:GetX() end
        u.GetMovesRemaining=function()
            return math.max(0,(turn()==3 and 3 or 5)-u:GetY())
        end
        u.IsReadyToMove=function() return u:GetMovesRemaining()>0 end
        local units,cities=p.GetUnits,p.GetCities
        p.GetUnits=function(self)
            local base=units(self)
            if turn()<3 or own(id).settled then return base end
            local list={u}
            for _,item in base:Members() do list[#list+1]=item end
            local result=members(list)
            result.GetFirstReadyUnit=function()
                if u:IsReadyToMove() then return u end
                return base.GetFirstReadyUnit()
            end
            return result
        end
        p.GetCities=function(self)
            local base=cities(self)
            if not own(id).settled then return base end
            local list={}
            for _,c in base:Members() do list[#list+1]=c end
            local q={GetCurrentProductionTypeHash=k(12),GetSize=k(1),GetUnitProgress=k(0),GetUnitCost=k(40)}
            list[#list+1]={GetID=k(60+id),GetOwner=k(id),GetX=k(anchor(id)+1),GetY=k(4),
                           GetPopulation=k(1),GetYield=k(2),GetBuildQueue=k(q)}
            local result=members(list)
            result.GetNextCapturedCity=base.GetNextCapturedCity
            return result
        end
        local visible=PlayersVisibility[id].IsVisible
        PlayersVisibility[id].IsVisible=function(self,x,y)
            if mode()=="fogged_feature" and x==0 and y==0 then return false end
            if y and y>=1 then
                own(id)
                return y<5 and x>=anchor(id) and x<=anchor(id)+1
            end
            return visible(self,x,y)
        end
    end
    local adjacent,distance=Map.GetAdjacentPlot,Map.GetPlotDistance
    local occupants=Units.GetUnitsInPlotLayerID
    Units.GetUnitsInPlotLayerID=function(x,y,...)
        if y==0 then return occupants(x,y,...) end
        assert(PlayersVisibility[seat()]:IsVisible(x,y))
        return {}
    end
    Map.GetPlotDistance=function(x,y,xx,yy)
        if y==0 and yy==0 then return distance(x,y,xx,yy) end
        local dx=x-math.floor(y/2)-xx+math.floor(yy/2)
        return math.max(math.abs(dx),math.abs(y-yy),math.abs(dx+y-yy))
    end
    Map.GetAdjacentPlot=function(x,y,d)
        if y==0 then return adjacent(x,y,d) end
        local a=anchor(seat())
        local left,right=x+y%2-1,x+y%2
        local row=({{left,y+1},{right,y+1},{x-1,y},{x+1,y},{left,y-1},{right,y-1}})[d+1]
        if not row then return end
        local nx,ny=row[1],row[2]
        if ny<1 or nx<a or nx>a+1 or (ny>=3 and nx==a) or (ny==1 and nx>a) then return end
        local function checked()
            assert(ny<5,"terrain past fog")
            return false
        end
        return {GetIndex=k(ny*100+nx),GetX=k(nx),GetY=k(ny),GetDistrictType=k(-1),
                GetOwner=k(-1),IsWater=checked,IsImpassable=checked}
    end
    local get,reach,can,send=UnitManager.GetUnit,UnitManager.GetReachableMovement,
        UnitManager.CanStartOperation,UnitManager.RequestOperation
    UnitManager.GetUnit=function(id,i)
        if i==80 then assert(seat()==id);return pieces[id] end
        return get(id,i)
    end
    UnitManager.GetReachableMovement=function(u)
        if u:GetID()~=80 then return reach(u) end
        local y=u:GetY()
        local a=anchor(seat())
        reads=reads+1
        if mode()=="changed" and reads>1 then return {200+a} end
        if y==1 then return {200+a,201+a} end
        return {(y+1)*100+a+1}
    end
    UnitManager.CanStartOperation=function(u,op,...)
        if u:GetID()~=80 then return can(u,op,...) end
        if op==1 then return u:GetY()==4,{} end
        assert(op==2)
        return true
    end
    UnitManager.RequestOperation=function(u,op,args)
        if u:GetID()~=80 then return send(u,op,args) end
        local s=order()
        sent=sent+1
        if op==1 then
            assert(s.ty==4)
            s.settled=true
        else
            assert(op==2 and args[3]==anchor(seat())+1 and args[4]==u:GetY()+1 and args[5]==0)
            if mode()~="lost_step" then s.tx,s.ty=args[3],args[4] end
        end
    end
    local pass=UI.RequestAction
    local calls,checks=0,0
    if FoundProbe then
        local eligibility,request=UnitManager.CanStartOperation,UnitManager.RequestOperation
        UnitOperationResults.FEATURE_TYPE=17
        GameInfo.Features={[0]={Index=0,FeatureType="FEATURE_FOREST"},[1]={Index=1,FeatureType="FEATURE_JUNGLE"}}
        GameInfo.Features[300]=GameInfo.Features[1]
        Map.GetPlot=function(x,y)
            assert(PlayersVisibility[seat()]:IsVisible(x,y),"hidden feature lookup")
            return {GetFeatureType=k(seat()==0 and 0 or 1)}
        end
        UnitManager.CanStartOperation=function(u,op,...)
            local ok,extra=eligibility(u,op,...)
            if op~=1 or not ok then return ok,extra end
            local _,exclude,results=...
            assert(exclude==false and results==OperationResultsTypes.ALL)
            checks=checks+1
            local result={[17]=seat()==0 and 0 or 300}
            if mode()=="denied" then return false,result end
            if mode()=="unrelated" then result[99]=true end
            if mode()=="incorrect" then result[17]=1 end
            if mode()=="unknown" then result[17]=404 end
            if mode()=="changed_feature" and checks==2 then result={} end
            if mode()=="changed_permit" and checks==2 then return false,{} end
            return true,result
        end
        UnitManager.RequestOperation=function(u,op,...)
            if op==1 then
                calls=calls+1
                assert(u:GetOwner()==seat() and u:GetUnitType()==1)
            end
            return request(u,op,...)
        end
    end
    Game.GetWinningTeam=function() if ended then return 15,3 end end
    UI.RequestAction=function(...)
        if turn()==4 and seat()==1 then ended=true;Events.TeamVictory(15,3) end
        pass(...)
    end
    local function run(name,stop,n)
        sent,reads,ended=0,0,false
        local result=play(name,stop or "|terminal|1|VICTORY_TECHNOLOGY|-",stop and 4 or 8)
        assert(sent==n)
        return result
    end
    if FoundProbe then
        if FoundProbe=="feature-old" then
            local result=play("feature","|found_unconfirmed",0)
            assert(calls==0 and checks==1)
            return result
        end
        for _,name in ipairs({"denied","unrelated","incorrect","unknown","fogged_feature","changed_feature","changed_permit"}) do
            calls,checks=0,0
            local changed=name:match("^changed_")
            play(name,changed and "|found_changed" or "|found_unconfirmed",0)
            assert(calls==0 and checks==(changed and 2 or 1))
        end
        calls,checks=0,0
        local result=run("feature",nil,8)
        assert(calls==5 and checks==10)
        return result
    end
    local result=run("path",nil,8)
    run("changed","|settler_changed",0)
    run("lost_step","|timeout",1)
    return result
end
