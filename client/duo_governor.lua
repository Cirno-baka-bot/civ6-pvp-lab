-- Only manage ordinary governors appointed by this controller. Never replace a city's governor.
local educator="GOVERNOR_THE_EDUCATOR"
local research="GOVERNOR_PROMOTION_EDUCATOR_RESEARCHER"
local culture="GOVERNOR_PROMOTION_EDUCATOR_CONNOISSEUR"
local verifiedRates=false
local function verifyRates()
    local rules={
        RESEARCHER_SCIENCE_CITIZEN={key=research,yield="YIELD_SCIENCE",amount=0.8},
        CONNOISSEUR_CULTURE_CITIZEN={key=culture,yield="YIELD_CULTURE",amount=0.6}}
    for row in GameInfo.GovernorPromotionModifiers() do
        if row.GovernorPromotionType==research or row.GovernorPromotionType==culture then
            local r=rules[row.ModifierId]
            if not r or r.link or row.GovernorPromotionType~=r.key then return false end
            r.link=true
        end
    end
    for row in GameInfo.Modifiers() do
        local r=rules[row.ModifierId]
        if r then
            if r.kind or row.ModifierType~="MODIFIER_SINGLE_CITY_ADJUST_CITY_YIELD_PER_POPULATION"
                or row.OwnerRequirementSetId or row.SubjectRequirementSetId then return false end
            r.kind=true
        end
    end
    for row in GameInfo.ModifierArguments() do
        local r=rules[row.ModifierId]
        if r then
            if row.Name=="YieldType" and not r.y and row.Value==r.yield then r.y=true
            elseif row.Name=="Amount" and not r.n and tonumber(row.Value)==r.amount then r.n=true
            else return false end
        end
    end
    for _,r in pairs(rules) do if not (r.link and r.kind and r.y and r.n) then return false end end
    verifiedRates=true
    return true
end

local function estimate(p,city)
    local t,c=p:GetTechs(),p:GetCulture()
    local i,j=t:GetResearchingTech(),c:GetProgressingCivic()
    if i<0 or j<0 then return end
    local function quant(x) return math.floor(10*x+0.5) end
    local pop=city:GetPopulation()
    local s,x=quant(t:GetScienceYield()),quant(t:GetResearchCost(i)-t:GetResearchProgress(i))
    local v,y=quant(c:GetCultureYield()),quant(c:GetCultureCost(j)-c:GetCulturalProgress(j))
    if pop<1 or pop>20 or s<10 or s>1000 or v<10 or v>1000 or x<1 or x>40*s or y<1 or y>40*v then return end
    local prediction,check=orderScore(pop,s,x,v,y)
    local effective=check==0 and prediction or check
    return effective>=0 and research or culture,table.concat({pop,s,x,v,y,prediction,check},",")
end

local function find(g,index)
    local _,list=g:GetGovernorList()
    for _,u in ipairs(list) do
        if u:GetOwner()~=trial.seat then error("governor owner") end
        if u:GetType()==index then return u end
    end
end

local function pick(list,spent)
    table.sort(list,function(a,b) return a.key<b.key end)
    return list[1+(trial.choice+trial.seat+spent)%#list]
end

local function plan(p,view,ours)
    local g=p:GetGovernors()
    local total,spent=g:GetGovernorPoints(),g:GetGovernorPointsSpent()
    if spent<0 or spent>total or total%1~=0 or spent%1~=0 then return nil,"title_count" end
    if total==spent and not next(ours) then return end
    if Game.IsAllowStrategicCommands(trial.seat)~=true then return end
    local info=spent..","..total
    local empty={}
    for _,city in ipairs(view.all) do
        if city:GetOwner()~=trial.seat then return nil,"governor_owner" end
        if not city:GetAssignedGovernor() then empty[#empty+1]=city end
    end
    table.sort(empty,function(a,b)
        if a:GetPopulation()~=b:GetPopulation() then return a:GetPopulation()>b:GetPopulation() end
        return a:GetID()<b:GetID()
    end)
    local blocked={}
    for _,source in ipairs({"SecretSocieties","GovernorsCannotAssign"}) do
        if GameInfo[source] then
            for row in GameInfo[source]() do
                if source=="SecretSocieties" or row.CannotAssign then blocked[row.GovernorType]=true end
            end
        end
    end
    local waiting,hires,skills={}, {}, {}
    local idle=false
    for row in GameInfo.Governors() do
        local key,h,i=row.GovernorType,row.Hash,row.Index
        if not blocked[key] then
            if ours[key] then
                local u=find(g,i)
                if not u or not g:HasGovernor(h) then return nil,"governor_missing" end
                local city=u:GetAssignedCity()
                if not city then
                    idle=true
                    if u:GetNeutralizedTurns()==0 then
                        for _,target in ipairs(empty) do
                            if g:CanAssignGovernor(h,target,true)==true then
                                waiting[#waiting+1]={kind="assign",name=key,index=i,city=target:GetID(),
                                    key=key..","..target:GetID(),spent=spent,total=total,goal=info}
                                break
                            end
                        end
                    end
                elseif city:GetOwner()~=trial.seat or not view.byID[city:GetID()] then
                    return nil,"governor_owner"
                elseif total>spent and u:GetNeutralizedTurns()==0 and g:CanPromoteGovernor(h)==true then
                    local menu,held={},{}
                    for entry in GameInfo.GovernorPromotionSets() do
                        if entry.GovernorType==key then
                            local r=GameInfo.GovernorPromotions[entry.GovernorPromotion]
                            held[r.Hash]=u:HasPromotion(r.Hash)
                            if not r.BaseAbility and held[r.Hash]==false and g:CanEarnPromotion(h,r.Hash)==true then
                                menu[r.GovernorPromotionType]=r
                            end
                        end
                    end
                    local selected,features
                    if key==educator and menu[research] and menu[culture] and u:IsEstablished()==true then
                        if not verifiedRates and not verifyRates() then return nil,"governor_rules" end
                        selected,features=estimate(p,city)
                    end
                    for skill,r in pairs(menu) do
                        if not selected or selected==skill then
                            skills[#skills+1]={kind="promote",index=i,name=key,promotion=r.Index,hash=r.Hash,held=held,
                                key=key..","..skill,spent=spent,total=total,goal=features and info..","..features or info}
                        end
                    end
                end
            elseif total>spent and #empty>0 and g:HasGovernor(h)==false and g:CanAppoint()==true
                and g:CanEverAppointGovernor(h)==true then
                hires[#hires+1]={kind="appoint",index=i,name=key,key=key,spent=spent,total=total,goal=info}
            end
        end
    end
    if #waiting>0 then return pick(waiting,spent) end
    if not idle and #hires>0 then return pick(hires,spent) end
    if #skills>0 then return pick(skills,spent) end
end

local function request(p,view,ours)
    local a,reason=plan(p,view,ours)
    if reason then finish("refuse|"..reason);return true end
    if not a then return false end
    local again=plan(p,view,ours)
    if not again or a.key~=again.key or a.kind~=again.kind or a.goal~=again.goal
        or a.index~=again.index or a.promotion~=again.promotion or not gate() then
        finish("refuse|governor_changed");return true
    end
    local ops=PlayerOperations
    local args={[ops.PARAM_GOVERNOR_TYPE]=a.index}
    local op=ops.APPOINT_GOVERNOR
    if a.kind=="assign" then
        args[ops.PARAM_CITY_DEST]=a.city
        args[ops.PARAM_PLAYER_ONE]=trial.seat
        op=ops.ASSIGN_GOVERNOR
    elseif a.kind=="promote" then
        args[ops.PARAM_GOVERNOR_PROMOTION_TYPE]=a.promotion
        op=ops.PROMOTE_GOVERNOR
    end
    if not op then finish("refuse|governor_api");return true end
    pending=a
    log("sent|"..a.kind.."|"..a.key.."|"..a.goal)
    UI.RequestPlayerOperation(trial.seat,op,args)
    return true
end

local function observe(p,view,a)
    local g=p:GetGovernors()
    local n=g:GetGovernorPointsSpent()
    local cost=a.kind=="assign" and 0 or 1
    if n<a.spent or n>a.spent+cost or g:GetGovernorPoints()~=a.total then return nil end
    local u=find(g,a.index)
    if not u then
        if a.kind=="appoint" then return false end
        return nil
    end
    if a.kind=="assign" then
        local city=u:GetAssignedCity()
        if not city then return false end
        if city:GetOwner()~=trial.seat or city:GetID()~=a.city or not view.byID[a.city] then return nil end
        local assigned=view.byID[a.city]:GetAssignedGovernor()
        if not assigned then return false end
        if assigned:GetOwner()~=trial.seat or assigned:GetType()~=a.index then return nil end
        return true
    end
    if a.kind=="promote" and not u:HasPromotion(a.hash) then
        for entry in GameInfo.GovernorPromotionSets() do
            if entry.GovernorType==a.name then
                local row=GameInfo.GovernorPromotions[entry.GovernorPromotion]
                if not row.BaseAbility and not a.held[row.Hash] and u:HasPromotion(row.Hash) then return nil end
            end
        end
        return false
    end
    return n==a.spent+1 and g:HasGovernor(GameInfo.Governors[a.index].Hash)==true
end
return {request=request,observe=observe}
