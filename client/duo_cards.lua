-- A request carries a full slot map. No policy purchases or government changes.
local names={[0]="POLICY_URBAN_PLANNING","POLICY_COLONIZATION","POLICY_ILKUM"}
local checked=false
local function verifyRules()
    local ids,bindings,types,args={},{},{},{}
    for key,r in pairs(rules) do
        local row=GameInfo.Policies[key]
        if not row or row.GovernmentSlotType~="SLOT_ECONOMIC" or row.PrereqCivic~=r.civic then return false end
        ids[r.mod]=key
        args[key]={}
    end
    for r in GameInfo.PolicyModifiers() do
        local key=r.PolicyType
        if rules[key] then
            if bindings[key] or r.ModifierId~=rules[key].mod then return false end
            bindings[key]=true
        end
    end
    for r in GameInfo.Modifiers() do
        local key=ids[r.ModifierId]
        if key then
            if types[key] or r.ModifierType~=rules[key].kind then return false end
            types[key]=true
        end
    end
    for r in GameInfo.ModifierArguments() do
        local key=ids[r.ModifierId]
        if key then
            if args[key][r.Name] or rules[key].args[r.Name]~=tostring(r.Value) then return false end
            args[key][r.Name]=true
        end
    end
    for key,r in pairs(rules) do
        if not bindings[key] or not types[key] then return false end
        for name in pairs(r.args) do if not args[key][name] then return false end end
    end
    checked=true
    return true
end
local function state(c)
    local id=c:GetCurrentGovernment()
    local gov=id==-1 and "NONE" or GameInfo.Governments[id].GovernmentType
    local result={gov=gov,slots={},used={},open=0}
    local signature={gov}
    local count=c:GetNumPolicySlots()
    if count<0 or count>32 or (gov=="NONE" and count>0) then error("policy slot count") end
    for i=0,count-1 do
        local tag=GameInfo.GovernmentSlots[c:GetSlotType(i)].GovernmentSlotType
        local index=c:GetSlotPolicy(i)
        local key="EMPTY"
        if index~=-1 then
            key=GameInfo.Policies[index].PolicyType
            if result.used[key] then error("duplicate card") end
            result.used[key]=true
        else result.open=result.open+1 end
        result.slots[i+1]={tag=tag,key=key}
        signature[#signature+1]=key
    end
    result.key=table.concat(signature,",")
    return result
end

local function free(c)
    return c:GetCostToUnlockPolicies()==0 and c:PolicyChangeMade()==false
       and Game.IsAllowStrategicCommands(trial.seat)==true
       and (c:CivicCompletedThisTurn()==true or c:GetNumPolicySlotsOpen()>0)
end

local function available(c,row,active)
    return c:IsPolicyBanned(row.Hash)==false and c:IsPolicyObsolete(row.Hash)==false
       and (active or c:CanPolicyBeSlotted(row.Hash)==true)
end

local function fits(tag,row)
    return tag=="SLOT_WILDCARD" or tag==row.GovernmentSlotType
end

local function jobs(view,urban)
    if #view.all<1 or #view.all>4 then return nil end
    local list={}
    for _,city in ipairs(view.all) do
        local q=city:GetBuildQueue()
        local h=q:GetCurrentProductionTypeHash()
        local u,b=GameInfo.Units[h],GameInfo.Buildings[h]
        local kind,left=0,nil
        if u then
            if u.UnitType=="UNIT_SETTLER" then kind=1
            elseif u.UnitType=="UNIT_BUILDER" then kind=2 end
            left=q:GetUnitCost(u.Index)-q:GetUnitProgress(u.Index)
        elseif b then
            left=q:GetBuildingCost(b.Index)-q:GetBuildingProgress(b.Index)
        elseif districts and GameInfo.Districts[h] then
            local d=GameInfo.Districts[h]
            left=q:GetDistrictCost(d.Index)-q:GetDistrictProgress(d.Index)
        else return nil end
        local prod=city:GetYield(YieldTypes.PRODUCTION)-(urban and 1 or 0)
        if prod<1 or prod>24 or prod%1~=0 or left<1 or left>160 or left%1~=0 then return nil end
        list[#list+1]={kind,prod,left}
    end
    return list
end

local function economy(c,view,before,menu)
    local pos=nil
    for i,slot in ipairs(before.slots) do
        if slot.tag=="SLOT_WILDCARD" then return nil end
        if slot.tag=="SLOT_ECONOMIC" then
            if pos then return nil end
            pos=i
        end
    end
    if not pos then return nil end
    local current=before.slots[pos].key
    local candidates,known={},current=="EMPTY"
    for i=0,2 do
        if current==names[i] then known=true end
        if menu[names[i]] then candidates[#candidates+1]=i end
    end
    if not known or candidates[1]~=0 or #candidates<2 then return nil end
    local window=c:GetTurnsLeft()
    if window<1 or window>20 or window%1~=0 then return nil end
    local queue=jobs(view,before.used[names[0]])
    if not queue then return nil end
    local pick,raw,_,costs=chooseCard(queue,window,candidates)
    for i,k in ipairs(candidates) do
        if current==names[k] and costs[i]==math.min(costs[1],costs[2],costs[3] or math.huge) then
            return nil
        end
    end
    return pos,names[pick],pick==raw and "learned" or "corrected"
end

local function planCards(p,view)
    local c=p:GetCulture()
    local before=state(c)
    if #before.slots==0 or not free(c) then return nil end
    if not checked and not verifyRules() then return nil,"card_rules" end
    local menu,order={},{}
    for row in GameInfo.Policies() do
        if available(c,row,before.used[row.PolicyType]) then
            menu[row.PolicyType]=row
            order[#order+1]=row.PolicyType
        end
    end
    table.sort(order)
    local pos,replacement,method=economy(c,view,before,menu)
    local chosen,used={},{}
    for i,slot in ipairs(before.slots) do
        local key=i==pos and replacement or slot.key
        if key~="EMPTY" then
            if not menu[key] or not fits(slot.tag,menu[key]) or used[key] then return nil,"invalid_active" end
            chosen[i],used[key]=key,true
        end
    end
    -- Fill restricted slots before wildcards, even when the wildcard has a lower index.
    for pass=1,2 do
        for i,slot in ipairs(before.slots) do
            if not chosen[i] and (slot.tag=="SLOT_WILDCARD")==(pass==2) then
                local function take(key)
                    if not used[key] and menu[key] and fits(slot.tag,menu[key]) then
                        chosen[i],used[key]=key,true
                        return true
                    end
                end
                if slot.tag=="SLOT_ECONOMIC" then take(names[0]) end
                if not chosen[i] then
                    for _,key in ipairs(order) do if take(key) then break end end
                end
                if not chosen[i] then return nil end
            end
        end
    end
    local clear,add={},{}
    for i,key in ipairs(chosen) do
        local hash=GameInfo.Types[key].Hash
        if type(hash)~="number" or hash==0 or hash~=menu[key].Hash then return nil,"hash" end
        clear[i],add[i-1]=i-1,hash
    end
    local key=before.gov..","..table.concat(chosen,",")
    if key==before.key then return nil end
    return {kind="cards",key=key,goal=method or "fill",before=before,clear=clear,add=add,chosen=chosen}
end

local function request(p,a)
    local c=p:GetCulture()
    local now=state(c)
    if now.key~=a.before.key or not gate() then return finish("refuse|deck_changed") end
    for i,key in ipairs(a.chosen) do
        local row=GameInfo.Policies[key]
        if now.slots[i].tag~=a.before.slots[i].tag or not fits(now.slots[i].tag,row)
            or not available(c,row,now.used[key]) then return finish("refuse|card_changed") end
    end
    if not free(c) or not gate() then return finish("refuse|card_locked") end
    pending=a
    log("sent|cards|"..a.key.."|"..a.goal)
    c:RequestPolicyChanges(a.clear,a.add)
end

local function observe(p,a)
    local c=p:GetCulture()
    local now=state(c)
    if now.gov~=a.before.gov or #now.slots~=#a.chosen then return nil end
    for i,slot in ipairs(now.slots) do
        if slot.tag~=a.before.slots[i].tag then return nil end
    end
    if now.key==a.before.key then return false end
    if now.key~=a.key or now.open~=0 then return nil end
    return c:PolicyChangeMade()==true and c:GetNumPolicySlotsOpen()==0
end

return {plan=planCards,request=request,observe=observe,key=function(p) return state(p:GetCulture()).key end,
        supports=function(name) return rules[name]~=nil end}
