-- A visible tile is only a travel hint. Actual construction requires the per-unit operation menu.
local function ownLand(plot)
    return plot and PlayersVisibility[trial.seat]:IsVisible(plot:GetX(),plot:GetY())==true
        and plot:GetOwner()==trial.seat and plot:IsWater()==false and plot:IsImpassable()==false
        and plot:GetDistrictType()==-1
end

local function openTile(plot)
    return ownLand(plot) and plot:GetImprovementType()==-1 and plot:GetFeatureType()==-1
end

local function unlocked(p,row)
    if row.PrereqTech and not p:GetTechs():HasTech(GameInfo.Technologies[row.PrereqTech].Index) then return false end
    if row.PrereqCivic and not p:GetCulture():HasCivic(GameInfo.Civics[row.PrereqCivic].Index) then return false end
    return true
end

local function catalog(p)
    local terrain,resources={},{}
    local function collect(t,key,row)
        local name=row.ImprovementType
        if land[name] and unlocked(p,row) and unlocked(p,GameInfo.Improvements[name]) then
            t[key]=t[key] or {}
            t[key][name]=true
        end
    end
    for row in GameInfo.Improvement_ValidTerrains() do collect(terrain,row.TerrainType,row) end
    for row in GameInfo.Improvement_ValidResources() do collect(resources,row.ResourceType,row) end
    return {terrain=terrain,resources=resources}
end

local function hint(p,plot,book)
    if not openTile(plot) then return nil end
    local index=plot:GetResourceType()
    if index~=-1 then
        local r=GameInfo.Resources[index]
        if p:GetResources():IsResourceVisible(r.Hash)==true then
            local types=book.resources[r.ResourceType]
            if types then return types,3 end
            return nil
        end
    end
    local types=book.terrain[GameInfo.Terrains[plot:GetTerrainType()].TerrainType]
    if types then return types,plot:GetWorkerCount()>0 and 2 or 1 end
    return nil
end

local function demand(p,city,extended)
    if not GameInfo.Units.UNIT_BUILDER then return false end
    local book=catalog(p)
    local frontier,seen={city},{}
    for ring=1,extended and 3 or 1 do
        local nextRing={}
        for _,base in ipairs(frontier) do
            for d=0,DirectionTypes.NUM_DIRECTION_TYPES-1 do
                local plot=Map.GetAdjacentPlot(base:GetX(),base:GetY(),d)
                if plot and not seen[plot:GetIndex()] then
                    seen[plot:GetIndex()]=true
                    if ownLand(plot) then
                        local _,tier=hint(p,plot,book)
                        if tier and tier>=2 then return true end
                        nextRing[#nextRing+1]=plot
                    end
                end
            end
        end
        frontier=nextRing
    end
    return false
end

local function construct(p,u,plot,book)
    local types=hint(p,plot,book)
    if not types then return nil end
    local k=UnitOperationTypes
    local x,y=plot:GetX(),plot:GetY()
    local params={[k.PARAM_X]=x,[k.PARAM_Y]=y}
    local ok,result=UnitManager.CanStartOperation(u,k.BUILD_IMPROVEMENT,nil,params,true)
    if ok~=true or not result then return nil end
    local list=result[UnitOperationResults.IMPROVEMENTS]
    if not list then return nil end
    local best=nil
    for _,id in ipairs(list) do
        local row=GameInfo.Improvements[id]
        if row and types[row.ImprovementType] then
            params[k.PARAM_IMPROVEMENT_TYPE]=id
            if UnitManager.CanStartOperation(u,k.BUILD_IMPROVEMENT,nil,params,true)==true
                and (not best or row.ImprovementType<best.ImprovementType) then best=row end
        end
    end
    if not best then return nil end
    params[k.PARAM_IMPROVEMENT_TYPE]=best.Hash
    return {kind="improve",op=k.BUILD_IMPROVEMENT,x=x,y=y,params=params,charges=u:GetBuildCharges(),
            target=best.ImprovementType,hash=best.Hash}
end

local function recheck(u,a)
    if u:GetBuildCharges()~=a.charges or u:GetMovesRemaining()<=0 or u:IsDelayedDeath()
       or u:GetX()~=a.x or u:GetY()~=a.y or not openTile(Map.GetPlot(a.x,a.y)) then return false end
    return UnitManager.CanStartOperation(u,a.op,nil,a.params,true)==true
end

local function observe(seat,a)
    local plot=Map.GetPlot(a.x,a.y)
    if not ownLand(plot) then return nil end
    local id=plot:GetImprovementType()
    local u=UnitManager.GetUnit(seat,a.unit)
    if u and (u:GetOwner()~=seat or u:GetUnitType()~=a.unitType or u:GetX()~=a.x or u:GetY()~=a.y) then
        return nil
    end
    if id==-1 then return false end
    local row=GameInfo.Improvements[id]
    if not row or row.ImprovementType~=a.target or row.Hash~=a.hash then return nil end
    if a.charges==1 then
        if u then return false end
        return true,"consumed"
    end
    if not u or u:IsDelayedDeath() then return nil end
    local left=u:GetBuildCharges()
    if left==a.charges then return false end
    if left~=a.charges-1 then return nil end
    return true,"charges_"..left
end

local function neighbors(plot,fn)
    for d=0,DirectionTypes.NUM_DIRECTION_TYPES-1 do
        local near=Map.GetAdjacentPlot(plot:GetX(),plot:GetY(),d)
        if near then fn(near,near:GetIndex()) end
    end
end

local function clear(plot)
    local x,y=plot:GetX(),plot:GetY()
    local vis=PlayersVisibility[trial.seat]
    for _,u in ipairs(Units.GetUnitsInPlotLayerID(x,y,MapLayers.ANY)) do
        if vis:IsUnitVisible(u) then return false end
    end
    return true
end

local function distances(nodes,sites)
    local first,grid={},{}
    for i,site in ipairs(sites) do
        first[i]=site.steps
        local q,dist={site},{[site.id]=0}
        local cursor=1
        while q[cursor] do
            local node=q[cursor]
            cursor=cursor+1
            neighbors(node.plot,function(_,id)
                if nodes[id] and not dist[id] then
                    dist[id]=dist[node.id]+1
                    q[#q+1]=nodes[id]
                end
            end)
        end
        grid[i]={}
        for j,other in ipairs(sites) do
            grid[i][j]=dist[other.id]
            if not grid[i][j] then return nil end
        end
    end
    return first,grid
end

local function choose(u,safe,rejected)
    local seat=trial.seat
    if u:IsDelayedDeath() or u:IsEmbarked() or u:GetMovesRemaining()<=0 or u:GetBuildCharges()<1 then return nil end
    local origin=Map.GetPlot(u:GetX(),u:GetY())
    if not origin or not PlayersVisibility[seat]:IsVisible(u:GetX(),u:GetY()) then return nil end
    local p=Players[seat]
    local book=catalog(p)
    local action=construct(p,u,origin,book)
    local _,here=hint(p,origin,book)
    if action and here==3 then return action end
    if not action and here then rejected[origin:GetIndex()]=true end
    if u:HasMovedIntoZOC() then return action end
    local reachable={}
    local moves=UnitManager.GetReachableMovement(u)
    if moves==nil then return action end
    for _,id in ipairs(moves) do reachable[id]=true end
    local start={id=origin:GetIndex(),plot=origin,steps=0}
    local q,nodes={start},{[start.id]=start}
    local cursor,sites,tier=1,{},0
    while q[cursor] do
        local node=q[cursor]
        cursor=cursor+1
        if node.steps<5 then
            neighbors(node.plot,function(plot,id)
                if nodes[id] or not ownLand(plot) or not clear(plot) or not safe(plot:GetX(),plot:GetY()) then return end
                local params=node.params
                if node==start then
                    if not reachable[id] then return end
                    params=allowed(seat,u,plot)
                    if not params then return end
                end
                local nextNode={plot=plot,id=id,steps=node.steps+1,first=node.first or plot,params=params}
                nodes[id]=nextNode
                q[#q+1]=nextNode
                local _,rank=hint(p,plot,book)
                if rank and not rejected[id] and rank>=tier then
                    if rank>tier then tier,sites=rank,{} end
                    if #sites<10 then sites[#sites+1]=nextNode end
                end
            end)
        end
    end
    if action and here>=tier then return action end
    if #sites==0 then return nil end
    local first,grid=distances(nodes,sites)
    if not first then return nil,"route_shape" end
    local winner,raw=route(first,grid,u:GetBuildCharges())
    local site=sites[winner]
    local step=site.first
    local params=allowed(seat,u,step)
    if not params or not ownLand(step) or not safe(step:GetX(),step:GetY()) then return nil,"builder_changed" end
    return {kind="move",op=UnitOperationTypes.MOVE_TO,params=params,x=step:GetX(),y=step:GetY(),id=step:GetIndex(),
            charges=u:GetBuildCharges(),
            route=table.concat({site.id,#sites,u:GetBuildCharges(),sites[raw].id},",")}
end

local function visibleResources(p)
    local seen,counts={},{}
    for _,city in p:GetCities():Members() do
        if city:GetOwner()~=trial.seat then error("resource seat") end
        for d=0,DirectionTypes.NUM_DIRECTION_TYPES-1 do
            local plot=Map.GetAdjacentPlot(city:GetX(),city:GetY(),d)
            if openTile(plot) and not seen[plot:GetIndex()] then
                seen[plot:GetIndex()]=true
                local index=plot:GetResourceType()
                if index~=-1 then
                    local r=GameInfo.Resources[index]
                    if p:GetResources():IsResourceVisible(r.Hash)==true then
                        counts[r.ResourceType]=(counts[r.ResourceType] or 0)+1
                    end
                end
            end
        end
    end
    return counts
end

return {choose=choose,demand=demand,observe=observe,recheck=recheck,visibleResources=visibleResources,
        supports=function(name) return land[name]==true end}
