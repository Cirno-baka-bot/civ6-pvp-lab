-- Only new, empty-site builds with no purchase or automatic removal.
local function supports(row)
    return row.RequiresPlacement==true and row.RequiresPopulation==true and row.OnePerCity==true
        and not row.InternalOnly and not row.MustPurchase
end

local function eligible(city,q,row)
    return supports(row)
        and q:CanProduce(row.Hash,true)==true and q:CanProduce(row.Hash,false,true)==true
        and q:HasBeenPlaced(row.Hash)==false and city:GetDistricts():HasDistrict(row.Index)==false
end

local function parameters(row,plot)
    local k=CityOperationTypes
    return {[k.PARAM_X]=plot:GetX(),[k.PARAM_Y]=plot:GetY(),[k.PARAM_DISTRICT_TYPE]=row.Hash,
            [k.PARAM_INSERT_MODE]=k.VALUE_APPEND}
end

local function site(city,row,plot)
    local seat=trial.seat
    if not plot or PlayersVisibility[seat]:IsVisible(plot:GetX(),plot:GetY())~=true then return nil end
    if plot:GetOwner()~=seat or plot:GetDistrictType()~=-1 or plot:GetImprovementType()~=-1
        or plot:GetFeatureType()~=-1 or plot:GetWorkerCount()~=0 then return nil end
    local owner=Cities.GetPlotPurchaseCity(plot)
    if not owner or owner:GetOwner()~=seat or owner:GetID()~=city:GetID() then return nil end
    local resource=plot:GetResourceType()
    if resource~=-1 and Players[seat]:GetResources():IsResourceVisible(GameInfo.Resources[resource].Hash)~=false then
        return nil
    end
    if plot:CanHaveDistrict(row.Index,seat,city:GetID())~=true then return nil end
    local ok,info=CityManager.CanStartOperation(city,CityOperationTypes.BUILD,parameters(row,plot),true)
    if ok~=true then return nil end
    local conditions=info and info[CityOperationResults.SUCCESS_CONDITIONS]
    if conditions and next(conditions)~=nil then return nil end
    local total=0
    for i=GameInfo.Yields.YIELD_FOOD.Index,GameInfo.Yields.YIELD_FAITH.Index do
        local bonus=plot:GetAdjacencyYield(seat,city:GetID(),row.Index,i)
        if type(bonus)~="number" or bonus%1~=0 then return nil end
        total=total+math.max(0,bonus)
    end
    return total
end

local function options(city,row)
    local k=CityOperationTypes
    local targets=CityManager.GetOperationTargets(city,k.BUILD,{[k.PARAM_DISTRICT_TYPE]=row.Hash})
    local ids=targets and targets[CityOperationResults.PLOTS]
    if not ids or #ids==0 then return nil end
    local sites={}
    for _,id in ipairs(ids) do
        if type(id)~="number" or id<0 or id%1~=0 then error("invalid plot") end
        sites[id]=site(city,row,Map.GetPlotByIndex(id))
    end
    if next(sites) then return sites end
    return nil
end

local function choose(city)
    local q=city:GetBuildQueue()
    if city:GetOwner()~=trial.seat or q:GetSize()~=0 or q:GetCurrentProductionTypeHash()~=0 then return nil end
    local choices={}
    for row in GameInfo.Districts() do
        if eligible(city,q,row) then
            local sites=options(city,row)
            if sites then
                local turns,cost=q:GetTurnsLeft(row.DistrictType),q:GetDistrictCost(row.Index)
                if turns>0 and cost>0 and cost%1==0 then
                    choices[#choices+1]={row=row,sites=sites,turns=turns,cost=cost}
                end
            end
        end
    end
    if #choices==0 then return nil end
    table.sort(choices,function(a,b)
        if a.turns~=b.turns then return a.turns<b.turns end
        if a.cost~=b.cost then return a.cost<b.cost end
        return a.row.DistrictType<b.row.DistrictType
    end)
    local rows={}
    for i=1,math.min(5,#choices) do rows[i]=choices[i].sites end
    local picked,raw=rankSites(rows)
    local winner=choices[1]
    local row,plot=winner.row,Map.GetPlotByIndex(picked)
    local x,y=plot:GetX(),plot:GetY()
    return {kind="district",work=false,expand=false,city=city:GetID(),hash=row.Hash,index=row.Index,
        name=row.DistrictType,plot=picked,x=x,y=y,turns=winner.turns,cost=winner.cost,
        key=table.concat({city:GetID(),row.DistrictType,x,y},","),
        goal=table.concat({picked,raw,winner.sites[picked],winner.cost},",")}
end

local function send(city,heads,a)
    if not gate() or city:GetOwner()~=trial.seat then return finish("refuse|district_seat") end
    local fresh=choose(city)
    if not fresh or fresh.key~=a.key or fresh.goal~=a.goal or fresh.turns~=a.turns
        or fresh.hash~=a.hash or fresh.index~=a.index then return finish("refuse|district_changed") end
    local params=parameters(GameInfo.Districts[a.hash],Map.GetPlotByIndex(a.plot))
    local q=city:GetBuildQueue()
    if q:GetSize()~=0 or q:GetCurrentProductionTypeHash()~=0 or not gate() then
        return finish("refuse|district_occupied")
    end
    heads[a.city]=nil
    pending=a
    log("sent|district|"..a.key.."|"..a.goal)
    CityManager.RequestOperation(city,CityOperationTypes.BUILD,params)
end

local function placed(city,a)
    if not city or city:GetOwner()~=trial.seat or city:GetID()~=a.city then return nil end
    local q=city:GetBuildQueue()
    if q:GetSize()==0 then return false end
    if q:GetSize()~=1 or q:GetCurrentProductionTypeHash()~=a.hash then return nil end
    if PlayersVisibility[trial.seat]:IsVisible(a.x,a.y)~=true then return nil end
    local plot=Map.GetPlotByIndex(a.plot)
    if not plot or plot:GetOwner()~=trial.seat or plot:GetX()~=a.x or plot:GetY()~=a.y then return nil end
    local found=false
    for _,d in city:GetDistricts():Members() do
        if d:GetType()==a.index then
            if found or d:GetX()~=a.x or d:GetY()~=a.y then return nil end
            found=true
        end
    end
    local current=plot:GetDistrictType()
    if current~=-1 and current~=a.index then return nil end
    if not found or current==-1 or q:HasBeenPlaced(a.hash)~=true then return false end
    local locked=q:GetDistrictCost(a.index)
    if type(locked)~="number" or locked<=0 or locked%1~=0 then return nil end
    return locked
end

local function observe(view,heads,a)
    local locked=placed(view.byID[a.city],a)
    if not locked then return locked end
    heads[a.city]={size=1,hash=a.hash,placement=a,locked=locked}
    return true,table.concat({"placed",a.plot,locked},",")
end

return {choose=choose,send=send,observe=observe,placed=placed,supports=supports}
