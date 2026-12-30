-- Guest experiment. No world seed or opposing units enter the policy.
local function choose(tree, player, tech)
    local data=tech and player:GetTechs() or player:GetCulture()
    local entries=tech and GameInfo.Technologies or GameInfo.Civics
    local parents={}
    local source=tech and GameInfo.TechnologyPrereqs or GameInfo.CivicPrereqs
    for row in source() do
        local name=tech and row.Technology or row.Civic
        local parent=tech and row.PrereqTech or row.PrereqCivic
        if not name or not parent then return nil,"edge" end
        parents[name]=parents[name] or {}
        parents[name][#parents[name]+1]=parent
    end
    local paths,goals,can,stats={},{},{},{}
    for _,goal in ipairs(tree) do
        local seen,path={},{}
        local function collect(key)
            if seen[key] then return end
            seen[key]=true
            local row=entries[key]
            if not row then error("missing node") end
            local done,allowed
            if tech then
                done=data:HasTech(row.Index)
                allowed=data:CanResearch(row.Index)
            else
                done=data:HasCivic(row.Index)
                allowed=data:CanProgress(row.Index)
            end
            if type(done)~="boolean" or type(allowed)~="boolean" then error("node shape") end
            if done then return end
            can[key]=allowed
            stats[key]=(stats[key] or 0)+1
            path[#path+1]=key
            for _,pre in ipairs(parents[key] or {}) do collect(pre) end
        end
        collect(goal)
        if #path>0 then
            table.sort(path)
            paths[#paths+1]=path
            goals[#goals+1]=goal
        end
    end
    if #paths==0 then return nil,"complete" end
    local index=#paths==1 and 1 or rank(paths,policy.weights)
    if not index then return nil,"rank" end
    local best=nil
    for _,name in ipairs(paths[index]) do
        if can[name] and (not best or stats[name]>stats[best]) then best=name end
    end
    if not best then return nil,"unavailable" end
    return {key=best,index=entries[best].Index,hash=entries[best].Hash,goal=goals[index]}
end

local function production(city)
    local queue=city:GetBuildQueue()
    if queue:GetSize()~=0 or queue:GetCurrentProductionTypeHash()~=0 then return nil,"occupied" end
    local candidates={}
    for row in GameInfo.Units() do
        if not row.MustPurchase then
            local arg={UnitType=row.Hash,MilitaryFormationType=MilitaryFormationTypes.STANDARD_MILITARY_FORMATION}
            local listed=queue:CanProduce(arg,true)
            if type(listed)~="boolean" then return nil,"listed" end
            if listed then
                local ok=queue:CanProduce(arg,false,true)
                if type(ok)~="boolean" then return nil,"production" end
                if ok then candidates[#candidates+1]=row end
            end
        end
    end
    if #candidates==0 then return nil,"no_unit" end
    table.sort(candidates,function(x,y) return x.UnitType<y.UnitType end)
    local row=candidates[1+policy.draw%#candidates]
    return {key=row.UnitType,hash=row.Hash}
end

return {choose=choose,production=production}
