-- Synthetic handoffs, charges and local menus. No actual game files or simulation.
return function(run,own,order,unit,k,members,mode)
    local turn,seat=Game.GetCurrentGameTurn,Game.GetLocalPlayer
    local function rows(t)
        return setmetatable(t,{__call=function()
            local i=0
            return function() i=i+1;return t[i] end
        end})
    end
    local types=GameInfo.Units
    types[3]={UnitType="UNIT_BUILDER",Hash=13,Index=3,Domain="DOMAIN_LAND",FormationClass="FORMATION_CLASS_CIVILIAN"}
    types.UNIT_BUILDER,types[13]=types[3],types[3]
    GameInfo.Resources={[4]={Hash=204,ResourceType="RESOURCE_IRON"}}
    GameInfo.Terrains={{TerrainType="TERRAIN_GRASS"},{TerrainType="TERRAIN_GRASS_HILLS"}}
    local imp={}
    GameInfo.Improvements=imp
    for i,suffix in ipairs({"FARM","MINE","PASTURE"}) do
        local row={Index=i,Hash=500+i,ImprovementType="IMPROVEMENT_"..suffix}
        imp[i],imp[row.Hash],imp[row.ImprovementType]=row,row,row
    end
    GameInfo.Improvement_ValidTerrains=rows({
        {ImprovementType="IMPROVEMENT_FARM",TerrainType="TERRAIN_GRASS"},
        {ImprovementType="IMPROVEMENT_MINE",TerrainType="TERRAIN_GRASS_HILLS"}})
    GameInfo.Improvement_ValidResources=rows({{ImprovementType="IMPROVEMENT_MINE",ResourceType="RESOURCE_IRON"}})
    UnitOperationTypes.BUILD_IMPROVEMENT=8
    UnitOperationTypes.PARAM_IMPROVEMENT_TYPE=9
    UnitOperationResults={IMPROVEMENTS=1}
    local function tile(x,y)
        if y<0 or y>4 then return nil end
        local id=seat()
        local function read()
            assert(id==seat() and x==id*100 and y~=4,"fog or seat access")
            return own(id)
        end
        return {GetX=k(x),GetY=k(y),GetIndex=k(1000+x+y),
            GetOwner=function() read();return id end,GetDistrictType=k(y==0 and 1 or -1),
            GetResourceType=function()
                if y==2 or (y==1 and mode()=="unrevealed") then return 4 end
                return -1
            end,
            GetTerrainType=k(y==2 and 2 or 1),GetFeatureType=k(-1),
            GetImprovementType=function() return (read().done or {})[y] or -1 end,
            IsWater=k(false),IsImpassable=k(false),GetWorkerCount=k(1)}
    end
    Map.GetPlot=tile
    local adj=Map.GetAdjacentPlot
    Map.GetAdjacentPlot=function(x,y,d)
        if x~=seat()*100 then return adj(x,y,d) end
        if d==0 then return tile(x,y+1) end
        if d==1 then return tile(x,y-1) end
    end
    local workers={}
    for id=0,1 do
        local vis=PlayersVisibility[id]
        local original=vis.IsVisible
        vis.IsVisible=function(self,x,y)
            if x==id*100 then return y~=4 end
            return original(self,x,y)
        end
        local p=Players[id]
        local cities,units=p.GetCities,p.GetUnits
        function p:GetResources()
            return {IsResourceVisible=function(_,h) assert(h==204);return mode()=="resource" end}
        end
        function p:GetCities()
            local result=cities(self)
            for _,city in result:Members() do
                local q=city:GetBuildQueue()
                q.CanProduce=function(_,args) return args.UnitType==12 or args.UnitType==13 end
                q.GetTurnsLeft=function(_,h) return h==13 and 6 or 3 end
            end
            return result
        end
        local w=unit(id,3)
        w.GetX=k(id*100)
        w.GetY=function() return own(id).y end
        w.GetBuildCharges=function() return own(id).charges end
        w.GetMovesRemaining=function() return own(id).wm end
        w.IsReadyToMove=function() return own(id).wm>0 end
        workers[id]=w
        function p:GetUnits()
            local s,base=own(id),units(self)
            if not s.charges or s.charges==0 then return base end
            local list={w}
            for _,v in base:Members() do list[#list+1]=v end
            local result=members(list)
            result.GetFirstReadyUnit=function()
                if w:IsReadyToMove() then return w end
                return base.GetFirstReadyUnit()
            end
            return result
        end
    end
    local train=CityManager.RequestOperation
    CityManager.RequestOperation=function(c,op,args)
        if turn()~=1 then return train(c,op,args) end
        assert(args[5]==13 and op==4 and args[6]==8)
        local s=order()
        assert(s.build==0)
        s.build=13
    end
    local load=include
    include=function(name)
        load(name)
        local open=OnKeyUp_Return
        OnKeyUp_Return=function()
            open()
            local s=own(seat())
            if turn()==2 then
                assert(s.build==13)
                s.y,s.charges,s.done,s.build=0,3,{},0
            end
            s.wm=2
        end
    end
    local get,reach,can,send=UnitManager.GetUnit,UnitManager.GetReachableMovement,
        UnitManager.CanStartOperation,UnitManager.RequestOperation
    UnitManager.GetUnit=function(id,num)
        if num~=43 then return get(id,num) end
        if own(id).charges>0 then return workers[id] end
    end
    UnitManager.GetReachableMovement=function(u)
        if u:GetID()~=43 then return reach(u) end
        if mode()=="worker_absent" then return nil end
        if mode()=="worker_empty" then return {} end
        local n=1000+u:GetX()+u:GetY()
        return {n-1,n+1}
    end
    UnitManager.CanStartOperation=function(u,op,unused,args,results)
        if op~=8 then return can(u,op,unused,args,results) end
        local s=own(seat())
        assert(u==workers[seat()] and args[3]==u:GetX() and args[4]==s.y and results==true)
        local i=s.y==2 and 2 or 1
        if not args[9] then return true,{{3,i}} end
        if args[9]==i then return mode()~="denied" end
        assert(args[9]==500+i)
        return mode()~="changed"
    end
    UnitManager.RequestOperation=function(u,op,args)
        if u:GetID()~=43 then return send(u,op,args) end
        local s=order()
        if op==4 then s.wm=0;return end
        assert(args[3]==seat()*100 and s.wm>0 and s.charges>0)
        if op==2 then
            assert(math.abs(args[4]-s.y)==1 and args[4]<=3)
            s.y,s.wm=args[4],s.wm-1
            return
        end
        local index=s.y==2 and 2 or 1
        assert(mode()~="denied" and op==8 and args[4]==s.y and args[9]==500+index and not s.done[s.y])
        s.wm=0
        s.done[s.y]=mode()=="wrong" and 3 or index
        if mode()=="sticky" then return end
        s.charges=s.charges-(mode()=="double" and 2 or 1)
        if mode()=="last" and s.charges==0 then s.done[s.y]=nil end
    end
    local normal=run("worker","|complete",20)
    local absent=run("worker_absent","|complete",20)
    assert(absent==run("worker_empty","|complete",20) and not absent:find("|sent|move|43,",1,true))
    assert(normal:find("|sent|improve|43,0,1,3,IMPROVEMENT_FARM",1,true))
    assert(normal:find("|sent|improve|43,100,2,2,IMPROVEMENT_MINE",1,true))
    assert(run("unrevealed","|complete",20)==normal)
    local resource=run("resource","|complete",20)
    assert(resource:match("|sent|improve|([^|]+)")=="43,0,2,3,IMPROVEMENT_MINE","spent charge before reaching iron")
    local denied=run("denied","|complete",20)
    assert(not denied:find("|sent|improve|",1,true))
    run("wrong","|mismatch",2)
    run("double","|mismatch",2)
    run("sticky","|timeout",2)
    run("changed","|improvement_changed",2)
    run("last","|timeout",6)
    return normal
end
