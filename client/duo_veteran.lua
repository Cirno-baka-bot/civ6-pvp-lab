-- Choose between two currently offered promotions. Do not inspect enemy commands.
local cry,shield="PROMOTION_BATTLECRY","PROMOTION_TORTOISE"
local function choice(hp,target,n)
    local cell=1+50*n+10*math.floor((hp-1)/20)+math.floor((target-1)/10)
    return veteranPolicy:sub(cell,cell)=="1" and shield or cry
end

local function threats(u)
    local vis=PlayersVisibility[trial.seat]
    local archer,hp=0,nil
    local seen,wave={[u:GetPlotId()]=true},{u}
    for depth=1,2 do
        local layer={}
        for _,center in ipairs(wave) do
            for d=0,DirectionTypes.NUM_DIRECTION_TYPES-1 do
                local plot=Map.GetAdjacentPlot(center:GetX(),center:GetY(),d)
                if plot and not seen[plot:GetIndex()] then
                    seen[plot:GetIndex()]=true
                    layer[#layer+1]=plot
                    local x,y=plot:GetX(),plot:GetY()
                    if vis:IsVisible(x,y) then
                        for _,v in ipairs(Units.GetUnitsInPlotLayerID(x,y,MapLayers.ANY)) do
                            if vis:IsUnitVisible(v) and v:GetOwner()~=trial.seat and not v:IsDelayedDeath()
                                and v:GetCombat()>0 then
                                if v:GetOwner()~=1-trial.seat or v:IsEmbarked() or v:GetMaxDamage()~=100 then return end
                                local name=GameInfo.Units[v:GetUnitType()].UnitType
                                if name=="UNIT_WARRIOR" and depth==1 and not hp and v:GetCombat()==20 then
                                    hp=100-v:GetDamage()
                                elseif name=="UNIT_ARCHER" and v:GetDamage()==0 and v:GetRangedCombat()==25 then
                                    archer=archer+1
                                else return end
                            end
                        end
                    end
                end
            end
        end
        wave=layer
    end
    if hp and hp>=1 and hp<=100 and archer<=3 then return hp,archer end
end

local function inspect(p,u)
    if not u or u:GetOwner()~=trial.seat or GameInfo.Units[u:GetUnitType()].UnitType~="UNIT_WARRIOR"
        or u:IsDelayedDeath() or u:IsEmbarked() or not u:IsReadyToMove() or u:GetMovesRemaining()<=0
        or u:GetAttacksRemaining()~=1 or u:GetMaxDamage()~=100 or u:GetCombat()~=20
        or p:GetDiplomacy():IsAtWarWith(1-trial.seat)~=true then return end
    local hp=100-u:GetDamage()
    if hp<1 or hp>=100 then return end
    local op=UnitCommandTypes.PROMOTE
    local ok,data=UnitManager.CanStartCommand(u,op,true,true)
    local list=ok and data and data[UnitCommandResults.PROMOTIONS]
    if type(list)~="table" or #list~=2 or UnitManager.CanStartCommand(u,op,false,true)~=true then return end
    local current=u:GetExperience():GetPromotions()
    if type(current)~="table" or next(current) then return end
    local options={}
    for _,i in ipairs(list) do
        local r=GameInfo.UnitPromotions[i]
        if not r or r.Index~=i or r.PromotionClass~="PROMOTION_CLASS_MELEE" or r.Level~=1 then return end
        options[r.UnitPromotionType]=i
    end
    if not options[cry] or not options[shield] then return end
    local target,n=threats(u)
    if not target then return end
    local name=choice(hp,target,n)
    return {kind="veteran",unit=u:GetID(),id=options[name],name=name,hp=hp,x=u:GetX(),y=u:GetY(),
        key=table.concat({u:GetID(),u:GetX(),u:GetY(),name},","),input=table.concat({hp,target,n},",")}
end

local function request(p)
    if not UnitCommandTypes or not UnitCommandTypes.PROMOTE or not UnitCommandResults
        or not UnitCommandTypes.PARAM_PROMOTION_TYPE or not UnitCommandResults.PROMOTIONS
        or GlobalParameters.EXPERIENCE_PROMOTE_HEALED~=50 or p:GetDiplomacy():IsAtWarWith(1-trial.seat)~=true then
        return false
    end
    local best=nil
    for _,u in p:GetUnits():Members() do
        local item=inspect(p,u)
        if item and (not best or item.unit<best.unit) then best=item end
    end
    if not best then return false end
    local amount={}
    for row in GameInfo.ModifierArguments() do
        if row.Name=="Amount" then amount[row.ModifierId]=tonumber(row.Value) end
    end
    if amount.BATTLECRY_BONUS_VS_MELEE_RANGED~=7 or amount.TORTOISE_DEFENSE_BONUS_VS_RANGED_COMBAT~=10 then
        return false
    end
    local source=UnitManager.GetUnit(trial.seat,best.unit)
    local again=gate() and inspect(p,source)
    if not again or again.key~=best.key or again.id~=best.id or again.input~=best.input or not gate() then
        finish("refuse|veteran_changed")
        return true
    end
    pending=best
    log("sent|veteran|"..best.key.."|"..best.input)
    UnitManager.RequestCommand(source,UnitCommandTypes.PROMOTE,{[UnitCommandTypes.PARAM_PROMOTION_TYPE]=best.id})
    return true
end

local function observe()
    local u=UnitManager.GetUnit(trial.seat,pending.unit)
    if not u or u:GetOwner()~=trial.seat or u:GetX()~=pending.x or u:GetY()~=pending.y
        or GameInfo.Units[u:GetUnitType()].UnitType~="UNIT_WARRIOR" then return nil end
    local active=u:GetExperience():GetPromotions()
    if type(active)~="table" then return nil end
    if not next(active) then return false end
    local id=next(active)
    if next(active,id) or active[id]~=pending.id then return nil end
    local hp=100-u:GetDamage()
    if hp==pending.hp then return false end
    if hp~=math.min(100,pending.hp+50) then return nil end
    return true,pending.name..","..hp
end
return {request=request,observe=observe}
