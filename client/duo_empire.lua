-- One local seat at a time. Only client-approved choices, never replace a queue.
local function read(p,known,heads)
    local all,byID,newCity={},{},nil
    for _,c in p:GetCities():Members() do
        local id=c:GetID()
        if c:GetOwner()~=trial.seat or byID[id] then return nil,"city" end
        byID[id]=c
        all[#all+1]=c
        local pos=known[id]
        if pos then
            if pos.x~=c:GetX() or pos.y~=c:GetY() then return nil,"city" end
        else
            if newCity or not pending or (pending.kind~="settle" and pending.kind~="found"
                and not (campaign and pending.kind=="assault"))
                or pending.x~=c:GetX() or pending.y~=c:GetY() then return nil,"unexpected_city" end
            newCity=c
        end
        local q=c:GetBuildQueue()
        local size,h=q:GetSize(),q:GetCurrentProductionTypeHash()
        if (size==0)~=(h==0) or size<0 then return nil,"queue_shape" end
        if heads[id] then
            if h~=heads[id].hash or size~=heads[id].size then return nil,"queue_changed" end
            if heads[id].placement and districts.placed(c,heads[id].placement)~=heads[id].locked then
                return nil,"district_replaced"
            end
        elseif not (pending and (pending.kind=="build" or pending.kind=="district") and pending.city==id) then
            heads[id]={size=size,hash=h}
        end
    end
    for id in pairs(known) do if not byID[id] then return nil,"city_lost" end end
    table.sort(all,function(a,b) return a:GetID()<b:GetID() end)
    return {all=all,byID=byID,newCity=newCity}
end

local function record(c,known)
    local id,x,y=c:GetID(),c:GetX(),c:GetY()
    known[id]={x=x,y=y}
    log(table.concat({"founded",id,x,y},"|"))
end

local function observe(p,view,heads)
    if pending.kind=="settle" then
        if not view.newCity then return false end
        for _,u in p:GetUnits():Members() do
            if u:GetOwner()~=trial.seat then return nil end
            if u:GetID()==pending.unit then return false end
        end
        return true
    end
    local c=view.byID[pending.city]
    if not c then return nil end
    local q=c:GetBuildQueue()
    if q:GetSize()==0 then return false end
    if q:GetSize()~=1 or q:GetCurrentProductionTypeHash()~=pending.hash then return nil end
    heads[pending.city]={size=1,hash=pending.hash}
    return true
end

local formation=MilitaryFormationTypes.STANDARD_MILITARY_FORMATION
local function resource(q,row)
    if not row.StrategicResource then return 0 end
    local cost=q:GetUnitResourceCost(row.Index,formation)
    if type(cost)~="number" or cost<0 then error("resource cost") end
    return cost
end

local function budget(p,view)
    local reserved,settler,tail,worker={},false,false,false
    for _,u in p:GetUnits():Members() do
        if u:GetOwner()~=trial.seat then error("unit owner") end
        if GameInfo.Units[u:GetUnitType()].UnitType=="UNIT_SETTLER" then settler=true end
        if GameInfo.Units[u:GetUnitType()].UnitType=="UNIT_BUILDER" then worker=true end
    end
    for _,c in ipairs(view.all) do
        local q=c:GetBuildQueue()
        if q:GetSize()>1 then tail=true end
        if q:GetSize()>0 then
            local row=GameInfo.Units[q:GetCurrentProductionTypeHash()]
            if row then
                if row.UnitType=="UNIT_SETTLER" then settler=true end
                if row.UnitType=="UNIT_BUILDER" then worker=true end
                local key=row.StrategicResource
                if key then reserved[key]=(reserved[key] or 0)+resource(q,row) end
            end
        end
    end
    return reserved,settler or tail,tail,worker or tail
end

local function legal(p,q,row,unit,reserved,occupied,tail,worker)
    if row.MustPurchase then return false end
    if not unit and (row.IsWonder or row.RequiresPlacement) then return false end
    if unit and occupied and row.UnitType=="UNIT_SETTLER" then return false end
    if builder and unit and worker and row.UnitType=="UNIT_BUILDER" then return false end
    local args=unit and {UnitType=row.Hash,MilitaryFormationType=formation} or row.Hash
    local listed=q:CanProduce(args,true)
    if type(listed)~="boolean" then error("production list") end
    if not listed then return false end
    local ok=q:CanProduce(args,false,true)
    if type(ok)~="boolean" then error("production eligibility") end
    if not ok then return false end
    if unit and row.StrategicResource then
        local key=row.StrategicResource
        local amount=p:GetResources():GetResourceAmount(GameInfo.Resources[key].Index)
        if tail or amount<(reserved[key] or 0)+resource(q,row) then return false end
    end
    return true
end

local function priority(a)
    if a.missing then return a.military and 16 or 6 end
    if a.behind then return 14 end
    if a.military then return 12 end
    if a.work then return 8 end
    if a.expand then return 4 end
    if a.kind=="district" then return 1 end
    return 0
end

local function earlier(a,b)
    if not b then return true end
    if priority(a)~=priority(b) then return priority(a)>priority(b) end
    if a.group and a.group==b.group and a.strength~=b.strength then return a.strength>b.strength end
    if a.turns~=b.turns then return a.turns<b.turns end
    if a.city~=b.city then return a.city<b.city end
    return a.key<b.key
end

local function combined(a,b)
    local score=priority(a)+priority(b)
    if a.group and a.group==b.group and (a.missing or a.behind) then
        score=score-priority(b)+(b.military and 12 or 0)
    end
    return score
end

-- Pick the first order of the best feasible two-city assignment, then re-query.
local function pair(a,b)
    local best,second,total=nil,nil,nil
    for _,x in ipairs(a) do
        for _,y in ipairs(b) do
            local conflict=(x.expand and y.expand) or (x.work and y.work)
            if x.plot and x.plot==y.plot then conflict=true end
            if x.resource and x.resource==y.resource then
                conflict=conflict or x.cost+y.cost>math.min(x.stock,y.stock)
            end
            if not conflict then
                local first,last=x,y
                if earlier(y,x) then first,last=y,x end
                local sum=x.turns+y.turns
                local score=combined(first,last)
                local previous=best and combined(best,second)
                if not best or score>previous
                    or (score==previous and (sum<total or (sum==total and
                        (earlier(first,best) or (first==best and earlier(last,second)))))) then
                    best,second,total=first,last,sum
                end
            end
        end
    end
    return best
end

local function choose(p,view)
    local reserved,occupied,tail,worker=budget(p,view)
    local counts=strategy and strategy.roster(p)
    local explore=economy and p:GetDiplomacy():IsAtWarWith(1-trial.seat)
    local best,menus=nil,{}
    for _,c in ipairs(view.all) do
        local q=c:GetBuildQueue()
        if q:GetSize()==0 then
            local menu={}
            menus[#menus+1]=menu
            local function consider(row,unit)
                if not legal(p,q,row,unit,reserved,occupied,tail,worker) then return end
                local work=builder~=nil and unit and row.UnitType=="UNIT_BUILDER"
                if work and not builder.demand(p,c,explore) then return end
                local turns=q:GetTurnsLeft(row.Hash)
                if type(turns)~="number" or turns<1 then return end
                local item=unit and row.UnitType or row.BuildingType
                local a={kind="build",key=c:GetID()..","..item,city=c:GetID(),hash=row.Hash,
                         unitItem=unit,turns=turns,expand=item=="UNIT_SETTLER",work=work,row=row}
                if strategy and unit then
                    strategy.production(a,counts,p:GetDiplomacy():IsAtWarWith(1-trial.seat))
                elseif campaign and unit and p:GetDiplomacy():IsAtWarWith(1-trial.seat) then
                    a.military=row.Domain=="DOMAIN_LAND" and row.FormationClass=="FORMATION_CLASS_LAND_COMBAT"
                        and (row.Combat or 0)>0
                end
                if unit and row.StrategicResource then
                    local key=row.StrategicResource
                    a.resource,a.cost=key,resource(q,row)
                    a.stock=p:GetResources():GetResourceAmount(GameInfo.Resources[key].Index)-(reserved[key] or 0)
                end
                menu[#menu+1]=a
                if earlier(a,best) then best=a end
            end
            for row in GameInfo.Units() do consider(row,true) end
            for row in GameInfo.Buildings() do consider(row,false) end
            if districts and (explore or not p:GetDiplomacy():IsAtWarWith(1-trial.seat)) then
                local area=districts.choose(c)
                if area then
                    menu[#menu+1]=area
                    if earlier(area,best) then best=area end
                end
            end
            if explore then
                local sampled=economy(menu,counts,#view.all,earlier)
                if sampled then return sampled end
            end
        end
    end
    if #menus==2 then best=pair(menus[1],menus[2]) end
    if #menus>0 and not best then return nil,"no_production" end
    if longTrial and study and best and priority(best)<=1 then
        return study.choose(p,view,menus,best)
    end
    return best
end

local function sendBuild(p,view,heads,a)
    local city=view.byID[a.city]
    if a.kind=="district" then return districts.send(city,heads,a) end
    local q=city:GetBuildQueue()
    if not gate() or city:GetOwner()~=trial.seat or q:GetSize()~=0 or q:GetCurrentProductionTypeHash()~=0
        or (a.work and not builder.demand(p,city,economy and p:GetDiplomacy():IsAtWarWith(1-trial.seat)))
        or not legal(p,q,a.row,a.unitItem,budget(p,view))
        or (a.forecast and not study.recheck(p,view,a))
        or q:GetTurnsLeft(a.hash)~=a.turns or not gate() then return finish("refuse|production_changed") end
    local k=CityOperationTypes
    local param=a.unitItem and k.PARAM_UNIT_TYPE or k.PARAM_BUILDING_TYPE
    heads[a.city]=nil
    pending=a
    log("sent|build|"..a.key.."|"..(a.forecast or "-"))
    CityManager.RequestOperation(city,k.BUILD,{[param]=a.hash,[k.PARAM_INSERT_MODE]=k.VALUE_APPEND})
end

local function safe(x,y)
    local vis=PlayersVisibility[trial.seat]
    for d=0,DirectionTypes.NUM_DIRECTION_TYPES-1 do
        local near=Map.GetAdjacentPlot(x,y,d)
        if near and vis:IsVisible(near:GetX(),near:GetY()) then
            for _,v in ipairs(Units.GetUnitsInPlotLayerID(near:GetX(),near:GetY(),MapLayers.ANY)) do
                if vis:IsUnitVisible(v) and v:GetOwner()~=trial.seat then return false end
            end
        end
    end
    return true
end

local function planSettlement(u,view,visits,previous)
    if u:IsDelayedDeath() or u:IsEmbarked() or u:GetMovesRemaining()<=0 then return nil end
    local x,y=u:GetX(),u:GetY()
    if not PlayersVisibility[trial.seat]:IsVisible(x,y) then return nil end
    local k=UnitOperationTypes
    local ok,extra=UnitManager.CanStartOperation(u,k.FOUND_CITY,nil,false,OperationResultsTypes.ALL)
    if ok==true then
        local accepted,feature=foundResult(u,extra)
        if not accepted then return nil end
        return {kind="settle",op=k.FOUND_CITY,x=x,y=y,feature=feature}
    end
    if ok~=false or u:HasMovedIntoZOC() then return nil end
    local function distance(nx,ny)
        local d=math.huge
        for _,c in ipairs(view.all) do
            d=math.min(d,Map.GetPlotDistance(nx,ny,c:GetX(),c:GetY()))
        end
        return d
    end
    local function range(plot)
        return math.min(4,distance(plot:GetX(),plot:GetY()))
    end
    local function neighbors(plot)
        local land={}
        for d=0,DirectionTypes.NUM_DIRECTION_TYPES-1 do
            local near=Map.GetAdjacentPlot(plot:GetX(),plot:GetY(),d)
            if near and PlayersVisibility[trial.seat]:IsVisible(near:GetX(),near:GetY())
                and not near:IsWater() and not near:IsImpassable() and near:GetDistrictType()==-1
                and (near:GetOwner()==-1 or near:GetOwner()==trial.seat) then
                land[#land+1]=near
            end
        end
        return land
    end
    local search=settler and GlobalParameters and GlobalParameters.CITY_MIN_RANGE==3 and distance(x,y)<=3
    -- A slow forward tile may only be reachable after movement refreshes.
    -- Leave the retreat available if the settler is now exposed.
    local avoid=search and previous and safe(x,y) and previous
    local reachable,best,rows={},nil,{}
    local moves=UnitManager.GetReachableMovement(u)
    if moves==nil then return end
    for _,id in ipairs(moves) do reachable[id]=true end
    for d=0,DirectionTypes.NUM_DIRECTION_TYPES-1 do
        local plot=Map.GetAdjacentPlot(x,y,d)
        if plot and plot:GetIndex()~=avoid and reachable[plot:GetIndex()] then
            local params=allowed(trial.seat,u,plot)
            local nx,ny,id=plot:GetX(),plot:GetY(),plot:GetIndex()
            if params and safe(nx,ny) then
                local gap=distance(nx,ny)
                local seen=visits[id] or 0
                local row={kind="move",op=k.MOVE_TO,params=params,x=nx,y=ny,id=id,distance=gap,seen=seen}
                if search then
                    row.siteFrom=u:GetPlotId()
                    row.factors=settler.factors(row.siteFrom,plot,visits,range,neighbors)
                    rows[#rows+1]=row
                elseif not best or seen<best.seen or (seen==best.seen and gap>best.distance) then
                    best=row
                end
            end
        end
    end
    if search and #rows>0 then
        local chosen,depth=settler.select(rows)
        local evidence={"site,"..depth}
        for _,r in ipairs(rows) do
            local f=r.factors
            evidence[#evidence+1]=table.concat({r.x,r.y,f[1],f[2],f[3],f[7]},",")
        end
        chosen.site=table.concat(evidence,"/")
        return chosen
    end
    return best
end

local function colonize(u,view,visits,previous)
    local x,y=u:GetX(),u:GetY()
    local a=planSettlement(u,view,visits,previous)
    if not settler or not a then return a end
    if not gate() or not u:IsReadyToMove() then return nil,"settler_changed" end
    local b=planSettlement(u,view,visits,previous)
    if not b or a.kind~=b.kind or a.x~=b.x or a.y~=b.y or a.id~=b.id or a.site~=b.site or a.feature~=b.feature
        or a.siteFrom~=b.siteFrom or u:GetX()~=x or u:GetY()~=y or not gate() then return nil,"settler_changed" end
    return b
end

return {read=read,record=record,observe=observe,choose=choose,sendBuild=sendBuild,colonize=colonize,safe=safe,budget=budget}
