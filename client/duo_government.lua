-- Long trials only. Explore unlocked upgrades at a free civic boundary.
local function tier(row)
    if row.GovernmentType=="GOVERNMENT_CHIEFDOM" then return 0 end
    local entry=row.Tier and GameInfo.GovernmentTiers[row.Tier]
    if entry and type(entry.Sorting)=="number" and entry.Sorting>=1 and entry.Sorting<=4
        and entry.Sorting%1==0 then return entry.Sorting end
end

local function options(c)
    if c:CanChangeGovernmentAtAll()~=true or c:GovernmentChangeMade()~=false
        or Game.IsAllowStrategicCommands(trial.seat)~=true or c:PolicyChangeMade()~=false
        or c:GetCostToUnlockPolicies()~=0 then return end
    local old=c:GetCurrentGovernment()
    if old~=-1 and c:CivicCompletedThisTurn()~=true then return end
    local previous,level="NONE",-1
    if old~=-1 then
        local before=GameInfo.Governments[old]
        previous,level=before.GovernmentType,tier(before)
        if not level then return end
    end
    local best,menu=level,{}
    for row in GameInfo.Governments() do
        local rank=tier(row)
        if rank and rank>level and rank>=best and type(row.Hash)=="number" and row.Hash~=0
            and row.Index~=old and c:IsGovernmentUnlocked(row.Hash)==true
            and c:GetAnarchyTurns(row.Index)==0 then
            if rank>best then menu={};best=rank end
            menu[#menu+1]=row
        end
    end
    if #menu==0 then return end
    table.sort(menu,function(a,b) return a.GovernmentType<b.GovernmentType end)
    local slot=1+(trial.choice+trial.seat)%#menu
    local row=menu[slot]
    return {kind="government",key=row.GovernmentType,index=row.Index,hash=row.Hash,old=old,
            goal=table.concat({previous,level,best,slot,#menu},",")}
end

local function request(p)
    local c=p:GetCulture()
    local a=options(c)
    if not a then return false end
    local check=options(c)
    if not check or check.key~=a.key or check.hash~=a.hash or check.index~=a.index or check.goal~=a.goal
        or check.old~=a.old or not gate() then
        finish("refuse|government_changed")
        return true
    end
    pending=a
    log("sent|government|"..a.key.."|"..a.goal)
    if c:RequestChangeGovernment(a.hash)~=true then finish("refuse|government_rejected") end
    return true
end

local function observe(p,a)
    local c=p:GetCulture()
    local current=c:GetCurrentGovernment()
    if current==a.old then return false end
    if current~=a.index or GameInfo.Governments[current].GovernmentType~=a.key then return nil end
    return c:GovernmentChangeMade()==true and c:GetNumPolicySlots()>0
end

-- RealizeGovernmentsPage marks the decision separately from changing government.
local function acknowledge(p,expected,blocker)
    if not blocker or blocker~=EndTurnBlockingTypes.ENDTURN_BLOCKING_CONSIDER_GOVERNMENT_CHANGE
        or expected.governmentNotice or not gate() then return false end
    local c=p:GetCulture()
    local current,changed=c:GetCurrentGovernment(),c:GovernmentChangeMade()
    local cards,open=c:PolicyChangeMade(),c:GetNumPolicySlotsOpen()
    local reviewed=c:GovernmentChangeConsidered()
    print(table.concat({"GovReview",trial.turn,trial.seat,blocker,tostring(current),tostring(changed),
        tostring(cards),tostring(open),tostring(reviewed),tostring(expected.government),
        tostring(expected.deck~=nil)},"|"))
    if not expected.government or not expected.deck or current~=expected.government
        or changed~=true or cards~=true or open~=0 or reviewed~=false
        or NotificationManager.GetFirstEndTurnBlocking(trial.seat)~=blocker
        or not gate() then return false end
    expected.governmentNotice=blocker
    c:SetGovernmentChangeConsidered(true)
    return true
end

return {request=request,observe=observe,acknowledge=acknowledge}
