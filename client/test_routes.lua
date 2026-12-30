-- Exercise the deployed Lua policy through each individual prerequisite choice.
local function rows(t)
    return setmetatable(t,{__call=function()
        local n=0
        return function() n=n+1; return t[n] end
    end})
end
local entries,edges,parents={},rows({}),{}
for _,key in ipairs(nodes) do entries[key]={Index=key} end
for _,s in ipairs(links) do
    local child,parent=s:match("^([A-Z0-9_]+)>([A-Z0-9_]+)$")
    assert(entries[child] and entries[parent])
    parents[child]=parents[child] or {}
    parents[child][#parents[child]+1]=parent
    edges[#edges+1]={Technology=child,PrereqTech=parent,Civic=child,PrereqCivic=parent}
end
GameInfo={Technologies=entries,Civics=entries,TechnologyPrereqs=edges,CivicPrereqs=edges}
local done={}
local function known(_,id) return done[id]==true end
local function allowed(_,id)
    if done[id] then return false end
    for _,pre in ipairs(parents[id] or {}) do if not done[pre] then return false end end
    return true
end
local state={HasTech=known,HasCivic=known,CanResearch=allowed,CanProgress=allowed}
if scheduleCases then
    state.GetResearchCost=function(_,id) return prices[id] end
    state.GetCultureCost=state.GetResearchCost
    state.GetResearchProgress=function() return 0 end
    state.GetCulturalProgress=state.GetResearchProgress
end
local player={GetTechs=function() return state end,GetCulture=function() return state end}
for i,group in ipairs(groups) do
    local isTech=group[1]:sub(1,4)=="TECH"
    done={}
    local trace={}
    for _=1,#nodes+1 do
        local action,why
        if scheduleCases then
            local left=false
            for _,key in ipairs(group) do if not done[key] then left=true end end
            if not left then break end
            action,why=decide.planTargets(player,isTech,scheduleCases[i])
        else action,why=decide.choose(group,player,isTech) end
        if not action then assert(why=="complete",why); break end
        assert(allowed(nil,action.key))
        trace[#trace+1]=action.key
        done[action.key]=true
    end
    for _,goal in ipairs(group) do assert(done[goal]) end
    print(table.concat(trace,","))
end
