-- Estimate direct output on the current research heads only. No hidden city data.
local monument,library="BUILDING_MONUMENT","BUILDING_LIBRARY"
local bonus="MONUMENT_CULTURE_AT_FULL_LOYALTY"
local group="MONUMENT_FULL_LOYALTY_REQUIREMENTS"
local full="REQUIRES_FULL_LOYALTY"
local checked=false
local function verify()
    local function one(rows,field,value,match)
        local found=false
        for row in rows() do
            if row[field]==value then
                if found or not match(row) then return false end
                found=true
            end
        end
        return found
    end
    local culture,science,amount,yield=false,false,false,false
    for row in GameInfo.Building_YieldChanges() do
        if row.BuildingType==monument and row.YieldType=="YIELD_CULTURE" then
            if culture or row.YieldChange~=1 then return false end
            culture=true
        elseif row.BuildingType==library and row.YieldType=="YIELD_SCIENCE" then
            if science or row.YieldChange~=2 then return false end
            science=true
        end
    end
    for r in GameInfo.ModifierArguments() do
        if r.ModifierId==bonus then
            if r.Name=="Amount" and not amount and tonumber(r.Value)==1 then amount=true
            elseif r.Name=="YieldType" and not yield and r.Value=="YIELD_CULTURE" then yield=true
            else return false end
        end
    end
    -- The Old God Obelisk also uses this modifier. Only the pair must be unique.
    local links=0
    for r in GameInfo.BuildingModifiers() do
        if r.BuildingType==monument and r.ModifierId==bonus then links=links+1 end
    end
    return culture and science and amount and yield and links==1
        and one(GameInfo.Modifiers,"ModifierId",bonus,function(r)
            return r.ModifierType=="MODIFIER_SINGLE_CITY_ADJUST_YIELD_CHANGE"
                and not r.OwnerRequirementSetId and r.SubjectRequirementSetId==group end)
        and one(GameInfo.RequirementSets,"RequirementSetId",group,function(r)
            return r.RequirementSetType=="REQUIREMENTSET_TEST_ALL" end)
        and one(GameInfo.RequirementSetRequirements,"RequirementSetId",group,function(r)
            return r.RequirementId==full end)
        and one(GameInfo.Requirements,"RequirementId",full,function(r)
            return r.RequirementType=="REQUIREMENT_CITY_HAS_FULL_LOYALTY" and not r.Inverse end)
end

local function gain(city,item,hypatia)
    if item==library then return hypatia and 768 or 512 end
    local identity=city:GetCulturalIdentity()
    local current,limit=identity:GetLoyalty(),identity:GetMaxLoyalty()
    if limit<=0 or current<0 or current>limit then error("invalid loyalty") end
    if current==limit and identity:GetLoyaltyPerTurn()>=0 then return 512 end
    return 256
end

-- First integer turn at which cumulative output reaches the remaining cost.
local function eta(rate,left,jobs,delay,extra)
    local lo,hi=1,math.ceil(left/rate)
    while lo<hi do
        local mid=math.floor((lo+hi)/2)
        local total=rate*mid
        for i=1,#jobs,2 do total=total+math.max(0,mid-jobs[i])*jobs[i+1] end
        if delay then total=total+math.max(0,mid-delay)*extra end
        if total>=left then hi=mid else lo=mid+1 end
    end
    return lo
end

local function valid(x)
    return x>0 and x<100000000 and x%1==0
end

local function forecast(p,view,a)
    local item=a.row and a.row.BuildingType
    if (item~=library and item~=monument) or not valid(a.turns) then return end
    if not checked then
        if not verify() then return nil,"study_rules" end
        checked=true
    end
    local rate,left,index
    if item==library then
        local t=p:GetTechs()
        index=t:GetResearchingTech()
        if index<0 then return end
        rate,left=t:GetScienceYield(),t:GetResearchCost(index)-t:GetResearchProgress(index)
    else
        local c=p:GetCulture()
        index=c:GetProgressingCivic()
        if index<0 then return end
        rate,left=c:GetCultureYield(),c:GetCultureCost(index)-c:GetCulturalProgress(index)
    end
    rate,left=math.floor(rate*256+0.5),math.floor(left*256+0.5)
    if not valid(rate) or not valid(left) then return end
    local jobs={}
    for _,city in ipairs(view.all) do
        local q=city:GetBuildQueue()
        if q:GetSize()>0 and q:GetCurrentProductionTypeHash()==a.hash then
            local duration=q:GetTurnsLeft(a.hash)
            if not valid(duration) then return end
            jobs[#jobs+1]=math.floor(duration)
            jobs[#jobs+1]=gain(city,item,view.hypatia)
        end
    end
    local delay,extra=math.floor(a.turns),gain(view.byID[a.city],item,view.hypatia)
    local before=eta(rate,left,jobs)
    local after=eta(rate,left,jobs,delay,extra)
    if before<=after then return end
    local info={"study",rate,left,delay,extra,before,after}
    for _,n in ipairs(jobs) do info[#info+1]=n end
    return before-after,table.concat(info,","),index
end

local function choose(p,view,menus,default)
    if p:GetDiplomacy():IsAtWarWith(1-trial.seat)~=false then return default end
    local best,peak=default,0
    for _,menu in ipairs(menus) do
        for _,a in ipairs(menu) do
            local saved,evidence,index=forecast(p,view,a)
            if not saved and evidence then return nil,evidence end
            if saved and (saved>peak or saved==peak and (a.turns<best.turns
                or a.turns==best.turns and a.key<best.key)) then
                a.forecast,a.project=evidence,index
                best,peak=a,saved
            end
        end
    end
    return best
end

local function recheck(p,view,a)
    if p:GetDiplomacy():IsAtWarWith(1-trial.seat)~=false then return false end
    local saved,details,index=forecast(p,view,a)
    return saved and index==a.project and details==a.forecast
end

return {choose=choose,recheck=recheck,eta=eta}
