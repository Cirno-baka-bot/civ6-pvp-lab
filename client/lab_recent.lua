-- Separate one seat's short movement history from the current hand's hard exclusions.
local depth=8
local function distance(s,x,y)
    if not s.war then return end
    local nearest=nil
    for _,t in pairs(s.targets or {}) do
        local d=Map.GetPlotDistance(x,y,t.x,t.y)
        if not nearest or d<nearest then nearest=d end
    end
    return nearest
end

local function entry(s,u)
    local item=s.recent and s.recent[u:GetID()]
    if item and item.seat==trial.seat and item.kind==u:GetUnitType() and item.at==u:GetPlotId() then
        return item
    end
end

local function avoid(s,u)
    local hard=s.departed[u:GetID()] or {}
    local item=entry(s,u)
    if not item then return hard,false end
    local d=distance(s,u:GetX(),u:GetY())
    if not d or d<=3 then return hard,false end
    local combined={}
    for id in pairs(hard) do combined[id]=true end
    local changed=false
    for _,id in ipairs(item.steps) do
        if not combined[id] then changed=true end
        combined[id]=true
    end
    return combined,changed
end

local function explore(s,u,profile,safe,selector)
    local hard=s.departed[u:GetID()]
    local restricted,changed=avoid(s,u)
    local hold=s.hold[u:GetID()]
    local a,why=selector(trial.seat,u,s.visits,hold,profile,restricted,safe)
    if changed and a and a.kind=="skip" and not why and not hold then
        a,why=selector(trial.seat,u,s.visits,hold,profile,hard,safe)
        if a and a.kind=="move" then a.retraced=true end
    end
    return a,why
end

-- Called after matching the owner, unit type, position and movement expenditure.
local function remember(s,u,a)
    assert(u:GetOwner()==trial.seat and a.unit==u:GetID() and a.id==u:GetPlotId() and a.from~=a.id)
    s.recent=s.recent or {}
    local prior=s.recent[a.unit]
    local kind=u:GetUnitType()
    local steps={}
    if prior and prior.seat==trial.seat and prior.kind==kind and prior.at==a.from then steps=prior.steps end
    local n=#steps
    steps[n+1]=assert(a.from)
    if #steps>depth then table.remove(steps,1) end
    s.recent[a.unit]={seat=trial.seat,kind=kind,at=a.id,steps=steps}
    local before=distance(s,a.ox,a.oy)
    local after=distance(s,a.x,a.y)
    print(table.concat({"Walk66",trial.turn,trial.seat,a.unit,a.from,a.id,n,before or -1,after or -1,
        a.retraced and 1 or 0},"|"))
end

local function prune(s,p)
    if not s.recent then return end
    local keep={}
    for _,u in p:GetUnits():Members() do
        assert(u:GetOwner()==trial.seat)
        local item=entry(s,u)
        if item then keep[u:GetID()]=item end
    end
    s.recent=keep
end
return {avoid=avoid,explore=explore,remember=remember,prune=prune}
