-- Resolve only the current seat's blocking notification. No popup automation.
local blocks,ops=EndTurnBlockingTypes,PlayerOperations

local function met(p,id)
    local d=p:GetDiplomacy()
    return d:HasMet(id)==true and d:IsAtWarWith(id)==false
end

local function envoy(p)
    local src=p:GetInfluence()
    if src:CanGiveInfluence()~=true then return end
    local left=src:GetTokensToGive()
    if left<1 then return end
    local ids={}
    for _,id in ipairs(PlayerManager.GetAliveMinorIDs()) do
        if id>1 and met(p,id) and src:CanGiveTokensToPlayer(id)==true
            and Players[id]:GetInfluence():CanReceiveInfluence()==true then
            ids[#ids+1]=id
        end
    end
    if #ids==0 then return end
    table.sort(ids)
    local slot=1+(trial.choice+trial.seat+left)%#ids
    local id=ids[slot]
    local received=Players[id]:GetInfluence():GetTokensReceived(trial.seat)
    if received<0 then return end
    return {kind="envoy",key=tostring(id),goal=table.concat({left,received,slot,#ids},","),
            id=id,left=left,received=received,op=ops.GIVE_INFLUENCE_TOKEN,param=ops.PARAM_PLAYER_ONE}
end

local function active(eras)
    local set,n={},0
    for _,index in ipairs(eras:GetPlayerActiveCommemorations(trial.seat)) do
        local row=GameInfo.CommemorationTypes[index]
        if not row or set[row.Index] then return nil end
        set[row.Index]=true
        n=n+1
    end
    return set,n
end

local function dedication(s)
    local eras=Game.GetEras()
    local era=eras:GetCurrentEra()
    if era<1 or trial.turn==GameConfiguration.GetStartTurn() then return end
    local picks,n=active(eras)
    if not picks then return end
    local count=eras:GetPlayerNumAllowedCommemorations(trial.seat)
    local state=s.dedications
    if not state or state.era<era then
        if n~=0 then return end
        state={era=era,count=count,chosen={},n=0}
    end
    if era~=state.era or n~=state.n or n>=state.count
        or (count~=state.count and count~=state.count-n) then return end
    for index in pairs(state.chosen) do if not picks[index] then return end end
    local list,seen={},{}
    for _,index in ipairs(eras:GetPlayerCommemorateChoices(trial.seat)) do
        local r=GameInfo.CommemorationTypes[index]
        if not r or seen[r.Index] then return end
        seen[r.Index]=true
        if not picks[r.Index] then list[#list+1]=r end
    end
    if #list<state.count-n then return end
    table.sort(list,function(a,b) return a.CommemorationType<b.CommemorationType end)
    local slot=1+(trial.choice+trial.seat)%#list
    local row=list[slot]
    return {kind="dedicate",key=row.CommemorationType,id=row.Index,state=state,
            goal=table.concat({era,n+1,state.count,slot,#list},","),
            op=ops.COMMEMORATE,param=ops.PARAM_COMMEMORATION_TYPE}
end

local function request(p,s,blocker)
    local a,b,reason
    if blocker and blocker==blocks.ENDTURN_BLOCKING_GIVE_INFLUENCE_TOKEN then
        a=envoy(p)
        if not a then return false end
        b,reason=envoy(p),"envoy_changed"
    elseif blocker and blocker==blocks.ENDTURN_BLOCKING_COMMEMORATION_AVAILABLE then
        a,b,reason=dedication(s),dedication(s),"dedication_changed"
    elseif s.dedications and s.dedications.n<s.dedications.count then
        finish("refuse|dedication_incomplete")
        return true
    else return false end
    if not a or not b or not a.op or not a.param or a.key~=b.key or a.goal~=b.goal or a.id~=b.id
        or NotificationManager.GetFirstEndTurnBlocking(trial.seat)~=blocker or not gate() then
        finish("refuse|"..reason)
        return true
    end
    pending=a
    log("sent|"..a.kind.."|"..a.key.."|"..a.goal)
    UI.RequestPlayerOperation(trial.seat,a.op,{[a.param]=a.id})
    return true
end

local function observe(p,s)
    local a=pending
    if a.kind=="envoy" then
        if not met(p,a.id) then return nil end
        local left=p:GetInfluence():GetTokensToGive()
        local received=Players[a.id]:GetInfluence():GetTokensReceived(trial.seat)
        if left>a.left or left<a.left-1 or received<a.received then return nil end
        if left==a.left or received==a.received then return false end
        return true,table.concat({left,received},",")
    end
    local eras,state=Game.GetEras(),a.state
    if eras:GetCurrentEra()~=state.era then return nil end
    local set,n=active(eras)
    if not set or n<state.n or n>state.n+1 then return nil end
    for index in pairs(state.chosen) do if not set[index] then return nil end end
    if n==state.n then return false end
    if not set[a.id] then return nil end
    state.chosen[a.id],state.n=true,n
    s.dedications=state
    return true
end
return {request=request,observe=observe}
