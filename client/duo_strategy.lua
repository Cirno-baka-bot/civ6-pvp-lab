-- Use the same player-filtered unlock list as the installed tech tree.
include("TechAndCivicUnlockables")

local function role(row)
    if not row or row.Domain~="DOMAIN_LAND" or row.FormationClass~="FORMATION_CLASS_LAND_COMBAT"
        or row.PromotionClass=="PROMOTION_CLASS_RECON" or (row.Combat or 0)<=0 then return end
    if (row.Bombard or 0)>0 then return "siege",row.Bombard end
    if (row.RangedCombat or 0)>0 then return "ranged",row.RangedCombat end
    return "front",row.Combat
end

local function roster(p)
    local counts={front=0,ranged=0,siege=0}
    local power={front=0,ranged=0,siege=0}
    local function record(row)
        local group,value=role(row)
        if group then
            counts[group]=counts[group]+1
            power[group]=math.max(power[group],value)
        end
    end
    for _,u in p:GetUnits():Members() do
        if u:GetOwner()~=trial.seat then error("roster") end
        if not u:IsDelayedDeath() then record(GameInfo.Units[u:GetUnitType()]) end
    end
    for _,c in p:GetCities():Members() do
        if c:GetOwner()~=trial.seat then error("roster city") end
        local hash=c:GetBuildQueue():GetCurrentProductionTypeHash()
        if hash~=0 then record(GameInfo.Units[hash]) end
    end
    return counts,power
end

local function demand(p,tech)
    local counts,power=roster(p)
    local needs={}
    local function add(name,w)
        if name and not dynamic[name] then needs[name]=(needs[name] or 0)+w end
    end
    local improvements={}
    for _,entry in ipairs(GetFilteredUnlockableItems(trial.seat)) do
        local row,name=entry[1],entry[2]
        local goal=row.PrereqCivic
        if tech then goal=row.PrereqTech end
        if row.ImprovementType==name and builder and builder.supports(name) then
            improvements[name]=row
        elseif goal and not row.MustPurchase then
            if row.UnitType==name then
                local group,value=role(row)
                if group and value>power[group] then
                    add(goal,counts[group]==0 and 2 or 1)
                end
            elseif row.PolicyType==name and cards and cards.supports(name) then
                add(goal,1)
            elseif row.DistrictType==name and districts and districts.supports(row) then
                add(goal,1)
            elseif row.BuildingType==name and not row.IsWonder and not row.RequiresPlacement then
                add(goal,1)
            end
        end
    end
    if builder and next(improvements) then
        local resources=builder.visibleResources(p)
        for row in GameInfo.Improvement_ValidResources() do
            local item=improvements[row.ImprovementType]
            if item and resources[row.ResourceType] then
                local goal,extra=item.PrereqCivic,row.PrereqCivic
                if tech then goal,extra=item.PrereqTech,row.PrereqTech end
                add(goal,resources[row.ResourceType])
                if extra~=goal then add(extra,resources[row.ResourceType]) end
            end
        end
    end
    return needs
end

local function planTargets(p,tech,needs)
    local data=tech and p:GetTechs() or p:GetCulture()
    local entries=tech and GameInfo.Technologies or GameInfo.Civics
    local source=tech and GameInfo.TechnologyPrereqs or GameInfo.CivicPrereqs
    local parents={}
    for row in source() do
        local name=tech and row.Technology or row.Civic
        local parent=tech and row.PrereqTech or row.PrereqCivic
        if not name or not parent then error("research edge") end
        parents[name]=parents[name] or {}
        table.insert(parents[name],parent)
    end
    local nodes={}
    local function read(name)
        if nodes[name] then return nodes[name] end
        if dynamic[name] then return nil end
        local row=entries[name]
        if not row then error("research node") end
        local i=row.Index
        local done,can,cost,progress
        if tech then done=data:HasTech(i) else done=data:HasCivic(i) end
        if type(done)~="boolean" then error("research status") end
        local node={done=done,index=i,hash=row.Hash}
        if not done then
            if tech then
                can,cost,progress=data:CanResearch(i),data:GetResearchCost(i),data:GetResearchProgress(i)
            else
                can,cost,progress=data:CanProgress(i),data:GetCultureCost(i),data:GetCulturalProgress(i)
            end
            if type(can)~="boolean" or type(cost)~="number" or type(progress)~="number"
                or cost<=0 or progress<0 or progress>=cost then error("invalid research quote") end
            node.can,node.cost=can,cost-progress
        end
        nodes[name]=node
        return node
    end
    local rows={}
    for goal,need in pairs(needs) do
        local path,amount,available={},0,false
        local function collect(name)
            if path[name] then return true end
            local node=read(name)
            if not node then return false end
            if node.done then return true end
            if node.can then available=true end
            path[name]=node.cost
            amount=amount+node.cost
            for _,pre in ipairs(parents[name] or {}) do
                if not collect(pre) then return false end
            end
            return true
        end
        if collect(goal) and available then
            rows[#rows+1]={goal=goal,need=need,cost=amount,path=path}
        end
    end
    if #rows==0 then
        for row in entries() do
            local name=tech and row.TechnologyType or row.CivicType
            local node=read(name)
            if node and node.can then
                rows[#rows+1]={goal=name,need=1,cost=node.cost,path={[name]=node.cost}}
            end
        end
    end
    if #rows==0 then return nil,"no_fixed_research" end
    table.sort(rows,function(a,b)
        local x,y=a.cost*b.need,b.cost*a.need
        if x~=y then return x<y end
        return a.goal<b.goal
    end)
    while #rows>6 do table.remove(rows) end
    local target,proposal=chooseGoal(rows)
    local best,peak=nil,-1
    for name in pairs(target.path) do
        if nodes[name].can then
            local benefit=0
            for _,r in ipairs(rows) do if r.path[name] then benefit=benefit+r.need end end
            if benefit>peak or (benefit==peak and (nodes[name].cost<nodes[best].cost or
                (nodes[name].cost==nodes[best].cost and name<best))) then best,peak=name,benefit end
        end
    end
    if not best then return nil,"unavailable" end
    return {key=best,index=nodes[best].index,hash=nodes[best].hash,goal=target.goal,
        intent=table.concat({proposal.goal,target.goal,target.need,target.cost,best,nodes[best].cost},"|")}
end

local function production(a,counts,war)
    local group,strength=role(a.row)
    if not group then return end
    a.group,a.strength=group,strength
    a.military=war
    if counts[group]==0 and (war or group~="siege") then
        a.missing=true
    elseif war and group~="siege" then
        a.behind=counts[group]<math.max(counts.front,counts.ranged)
    end
end

local function choose(_,p,tech)
    return planTargets(p,tech,demand(p,tech))
end

return {choose=choose,roster=roster,production=production,planTargets=planTargets}
