-- Explore only the public list. Never open or dismiss a UI panel.
local function eligible(player,religion)
    if player:GetPantheon()>=0 then return nil end
    local option=GameConfiguration.GetValue("NO_WAIT_PANTHEON")
    if option==true or option==1 then
        if player:GetFaithBalance()>=religion:GetMinimumFaithNextPantheon() then return "no_wait" end
    elseif player:CanCreatePantheon()==true then return "normal" end
end

local function available(row,religion)
    return row.BeliefClassType=="BELIEF_CLASS_PANTHEON"
        and religion:IsInSomePantheon(row.Index)==false
        and religion:IsInSomeReligion(row.Index)==false
end

local function request(p,s)
    local player,religion=p:GetReligion(),Game.GetReligion()
    if s.belief then
        local active=GameInfo.Beliefs[player:GetPantheon()]
        if not active or active.BeliefType~=s.belief then error("pantheon changed") end
        return false
    end
    local mode=eligible(player,religion)
    if not mode then return false end
    local choices={}
    for row in GameInfo.Beliefs() do
        if available(row,religion) then choices[#choices+1]=row end
    end
    if #choices==0 then finish("refuse|no_belief");return true end
    table.sort(choices,function(a,b) return a.BeliefType<b.BeliefType end)
    local slot=1+(trial.choice+trial.seat)%#choices
    local row=choices[slot]
    local op=PlayerOperations
    local params={[op.PARAM_BELIEF_TYPE]=row.Hash,[op.PARAM_INSERT_MODE]=op.VALUE_EXCLUSIVE}
    if not gate() or eligible(player,religion)~=mode or not available(row,religion)
        or not row.Hash or not op.FOUND_PANTHEON or not op.VALUE_EXCLUSIVE then
        finish("refuse|belief_changed")
        return true
    end
    pending={kind="pantheon",key=row.BeliefType}
    log("sent|pantheon|"..row.BeliefType.."|"..mode..","..slot..","..#choices)
    UI.RequestPlayerOperation(trial.seat,op.FOUND_PANTHEON,params)
    return true
end

local function observe(p,s)
    local id=p:GetReligion():GetPantheon()
    if id<0 then return false end
    local row=GameInfo.Beliefs[id]
    if not row or row.BeliefType~=pending.key then return nil end
    s.belief=row.BeliefType
    return true
end
return {request=request,observe=observe}
