-- Scripted API feedback only. None of these schedules are outcome or training data.
return function(run,own,order,unit,k,members,mode)
    local turn=Game.GetCurrentGameTurn
    local us=GameInfo.Units
    us[3]={UnitType="UNIT_SWORDSMAN",Hash=13,Index=3,StrategicResource="RESOURCE_IRON"}
    us[13]=us[3]
    local bs=GameInfo.Buildings
    bs[1]={BuildingType="BUILDING_MONUMENT",Hash=21,Index=1}
    bs[2]={BuildingType="BUILDING_WONDER_TEST",Hash=22,Index=2,IsWonder=true}
    bs[3]={BuildingType="BUILDING_PLOT_TEST",Hash=23,Index=3,RequiresPlacement=true}
    bs[21]=bs[1]
    GameInfo.Resources={RESOURCE_IRON={Index=5}}
    CityOperationTypes.PARAM_BUILDING_TYPE=9
    local function queue(id,field)
        local function head() return own(id)[field] end
        return {GetSize=function() return head()~=0 and 1 or 0 end,GetCurrentProductionTypeHash=head,
            GetBuildingCost=k(30),GetBuildingProgress=k(3),
            GetUnitProgress=function()
                return mode()=="progress" and field=="localBuild" and 2 or 0
            end,
            GetUnitCost=function()
                if arg[4]=="joint" and turn()>=5 then return field=="build" and 24 or 67 end
                return 40
            end,
            GetUnitResourceCost=function(_,i,f) assert(i==3 and f==9);return 10 end,
            GetTurnsLeft=function(_,h)
                if h==11 then return 6 end
                if h==13 then return field=="localBuild" and 1 or 2 end
                if mode()=="opportunity" and field=="build" and turn()>=5 then return 10 end
                return h==21 and 3 or 4
            end,
            CanProduce=function(_,args,listed,results)
                assert(head()==0 and (listed or (listed==false and results==true)))
                local s=own(id)
                if type(args)=="number" then
                    assert(args==21)
                    return field=="localBuild" and turn()<5 or turn()>=5
                end
                assert(args.MilitaryFormationType==9)
                if args.UnitType==11 then
                    return turn()==1 or turn()==2 or (arg[4]=="joint" and turn()==5 and field=="build")
                end
                if args.UnitType==13 then
                    if turn()<5 then return listed end
                    if mode()=="invalidated" and s.localBuild==13 then
                        s.rechecked=true
                        return listed
                    end
                    return true
                end
                return args.UnitType==12
            end}
    end
    local settlers={}
    for id=0,1 do
        local p=Players[id]
        local cities,units=p.GetCities,p.GetUnits
        local u=unit(id,1)
        u.GetID=k(77)
        u.GetX=function() return own(id).sx end
        u.GetMovesRemaining=function() return own(id).sm end
        u.IsReadyToMove=function() return own(id).sm>0 end
        settlers[id]=u
        local second={GetID=k(7),GetOwner=k(id),GetPopulation=k(1),GetYield=k(4),
            GetX=function() return own(id).town end,GetY=k(0),GetBuildQueue=k(queue(id,"localBuild"))}
        if arg[4]=="joint" then second.GetYield=k(6) end
        function p:GetCities()
            local all={}
            for _,c in cities(self):Members() do
                c.GetBuildQueue=k(queue(id,"build"))
                all[#all+1]=c
            end
            if own(id).town then all[#all+1]=second end
            return members(all)
        end
        function p:GetUnits()
            local s=own(id)
            local base=units(self)
            if not s.sx or s.used then return base end
            local list={u}
            for _,other in base:Members() do list[#list+1]=other end
            local out=members(list)
            out.GetFirstReadyUnit=function()
                if u:IsReadyToMove() then return u end
                return base.GetFirstReadyUnit()
            end
            return out
        end
        function p:GetResources()
            return {GetResourceAmount=function(_,index)
                assert(index==5)
                return mode()=="invalidated" and 20 or 10
            end}
        end
    end
    local get,can,request,reachable=UnitManager.GetUnit,UnitManager.CanStartOperation,
        UnitManager.RequestOperation,UnitManager.GetReachableMovement
    UnitManager.GetUnit=function(id,n)
        if n==77 then return settlers[id] end
        return get(id,n)
    end
    UnitManager.GetReachableMovement=function(u)
        if u:GetID()==77 then return {u:GetX()+1} end
        return reachable(u)
    end
    UnitManager.CanStartOperation=function(u,op,...)
        if u:GetID()==77 and op==1 then
            return u:GetX()==u:GetOwner()*100+4,mode()=="confirm" and {alert=true} or {}
        end
        return can(u,op,...)
    end
    UnitManager.RequestOperation=function(u,op,args)
        if u:GetID()~=77 then return request(u,op,args) end
        local s=order()
        if op==2 then
            assert(args[3]==s.sx+1 and args[5]==0)
            s.sx,s.sm=s.sx+1,s.sm-1
        elseif op==4 then s.sm=0
        else
            assert(op==1 and not s.town and mode()~="confirm")
            s.town=s.sx+(mode()=="wrong_city" and 1 or 0)
            s.used=mode()~="not_used"
            s.localBuild=0
        end
    end
    CityManager.RequestOperation=function(c,op,args)
        local s=order()
        local field=c:GetID()==7 and "localBuild" or "build"
        assert(c:GetOwner()==Game.GetLocalPlayer() and op==4 and args[6]==8 and s[field]==0)
        local h=args[5] or args[9]
        assert((h==21)==(args[9]~=nil))
        if turn()==1 then assert(h==11)
        elseif turn()<5 then assert(h==(field=="build" and 12 or 21))
        elseif arg[4]=="joint" then
            if field=="build" then assert(h==11 and s.localBuild==0)
            else assert(h==13 and s.build==11) end
        elseif mode()=="confirm" then assert(field=="build" and h==13)
        elseif mode()=="opportunity" then
            if field=="build" then assert(h==13 and s.localBuild==0)
            else assert(h==21 and s.build==13) end
        elseif field=="localBuild" then
            assert(h==13 and s.build==0)
            if mode()=="wrong_queue" then s.build=h;return end
            if mode()=="wrong_hash" then s.localBuild=12;return end
        else
            assert(h==21 and s.localBuild==13)
            if mode()=="invalidated" then assert(s.rechecked) end
        end
        s[field]=h
    end
    local pass=UI.RequestAction
    local unlock=false
    local function prepare(id)
        local s=own(id)
        if turn()==2 then s.sx=id*100;s.build=0 end
        if turn()==5 then s.localBuild=0 end
        s.sm=2
    end
    UI.RequestAction=function(...)
        pass(...)
        unlock=true
    end
    local oldInclude=include
    include=function(name)
        oldInclude(name)
        local open=OnKeyUp_Return
        OnKeyUp_Return=function()
            open()
            if unlock then prepare(Game.GetLocalPlayer());unlock=false end
        end
    end
    if arg[4]=="district" then
        local check=dofile(arg[6])
        return check(run,own,order,unit,k,members,mode)
    end
    if arg[4]=="joint" then
        local baseline=run("joint","|complete",20)
        local changed=run("progress","|complete",20)
        assert(not changed:find("|5|0|sent|cards|",1,true))
        assert(changed:find("|5|0|deck|GOVERNMENT_CHIEFDOM,POLICY_DISCIPLINE,POLICY_URBAN_PLANNING",1,true))
        return baseline
    end
    local result=run("empire","|complete",20)
    assert(result:find("|sent|settle|77,4,0,4,0",1,true))
    assert(result:find("|sent|settle|77,104,0,104,0",1,true))
    assert(run("invalidated","|complete",20)==result)
    assert(run("opportunity","|complete",20):find("|sent|build|11,UNIT_SWORDSMAN",1,true))
    run("wrong_city","|unexpected_city",6)
    run("not_used","|timeout",6)
    run("wrong_queue","|queue_changed",8)
    run("wrong_hash","|mismatch",8)
    assert(not run("confirm","|complete",20):find("|sent|settle|",1,true))
    return result
end
