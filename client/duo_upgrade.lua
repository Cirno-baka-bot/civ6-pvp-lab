-- Spend only the current seat's in-game treasury on two verified ordinary upgrade paths.
local paths={
    UNIT_SLINGER={kind=1,target="UNIT_ARCHER",tech="TECH_ARCHERY",before=5,after=15},
    UNIT_WARRIOR={kind=2,target="UNIT_SWORDSMAN",tech="TECH_IRON_WORKING",before=20,after=36}}
local function integer(value)
    return type(value)=="number" and value>=0 and value%1==0
end

local function quote(p,u,iron,tail)
    if u:GetOwner()~=trial.seat then error("upgrade owner") end
    local from=GameInfo.Units[u:GetUnitType()]
    local path=paths[from.UnitType]
    if not path or (path.kind==2 and tail) or u:IsDelayedDeath() or u:IsEmbarked()
        or not u:IsReadyToMove() or u:GetMovesRemaining()<=0 or u:GetMaxDamage()~=100
        or u:GetMilitaryFormation()~=MilitaryFormationTypes.STANDARD_MILITARY_FORMATION
        or u:GetFormationUnitCount()>1 or u:GetCombat()~=path.before then return end
    local tech=GameInfo.Technologies[path.tech]
    if not tech or not p:GetTechs():HasTech(tech.Index) then return end
    local op=UnitCommandTypes.UPGRADE
    if UnitManager.CanStartCommand(u,op,true)~=true then return end
    local ok,result=UnitManager.CanStartCommand(u,op,false,true)
    if ok~=true or not result then return end
    local index=result[UnitCommandResults.UNIT_TYPE]
    local to=index and GameInfo.Units[index]
    if not to or to.UnitType~=path.target or to.PrereqTech~=path.tech or to.Combat~=path.after
        or from.Maintenance~=0 or to.Maintenance~=path.kind then return end
    if path.kind==1 and (from.RangedCombat~=15 or from.Range~=1 or to.RangedCombat~=25
        or to.Range~=2 or to.StrategicResource) then return end
    if path.kind==2 and to.StrategicResource~="RESOURCE_IRON" then return end
    local cost=u:GetUpgradeCost()
    local resource,amount=u:GetUpgradeResourceCost()
    if not integer(cost) then return end
    if path.kind==2 then
        if resource~=iron or not integer(amount) then return end
    else
        if (resource~=nil and resource~=-1) or (amount~=nil and amount~=0) then return end
        amount=0
    end
    local hp=100-u:GetDamage()
    if not integer(hp) or hp<1 or hp>100 then return end
    return {id=u:GetID(),kind=path.kind,hp=hp,cost=math.floor(cost),iron=math.floor(amount),
        from=from.UnitType,to=to.UnitType,x=u:GetX(),y=u:GetY(),unit=u}
end

local function scan(p,view,completed)
    local iron=GameInfo.Resources.RESOURCE_IRON.Index
    local reserved,_,tail=empire.budget(p,view)
    local locked=reserved.RESOURCE_IRON or 0
    local treasury=p:GetTreasury()
    local gold=math.floor(treasury:GetGoldBalance())
    local income=math.floor(treasury:GetGoldYield()-treasury:GetTotalMaintenance())
    local stock=p:GetResources():GetResourceAmount(iron)
    if not integer(gold) or not integer(stock) or not integer(locked) then return end
    local menu={}
    for _,u in p:GetUnits():Members() do
        if not completed[u:GetID()] then
            local q=quote(p,u,iron,tail)
            if q then menu[#menu+1]=q end
        end
    end
    local chosen=bestUpgrade(menu,gold,income,stock,locked)
    if not chosen then return end
    local rows={table.concat({gold,income,math.floor(stock),math.floor(locked)},",")}
    for _,row in ipairs(menu) do
        rows[#rows+1]=table.concat({row.id,row.kind,row.hp,row.cost,row.iron},",")
    end
    return {kind="upgrade",key=table.concat({chosen.id,chosen.from,chosen.to},","),goal=table.concat(rows,"/"),
        gold=gold,stock=stock,iron=iron,choice=chosen}
end

-- Only listen between the order and its receipt. An upgrade can replace the unit.
local listening=false
local function current(owner)
    if pending and pending.kind=="upgrade" and owner==trial.seat and owner==Game.GetLocalPlayer()
        and trial.turn==Game.GetCurrentGameTurn() then return pending end
end
local function upgraded(owner,id,index)
    local a=current(owner)
    if not a then return end
    print("UpgradeEvent|upgraded|"..tostring(id).."|"..tostring(index))
    local target=index and GameInfo.Units[index]
    if a.event or not integer(id) or not target or target.UnitType~=a.choice.to then a.conflict=true end
    a.event=id
end
local function removed(owner,id)
    local a=current(owner)
    if not a or id~=a.choice.id then return end
    print("UpgradeEvent|removed|"..tostring(id))
    if a.removed then a.conflict=true end
    a.removed=true
end
local function added(owner,id,x,y)
    local a=current(owner)
    if not a or x~=a.choice.x or y~=a.choice.y then return end
    print("UpgradeEvent|added|"..tostring(id).."|"..tostring(x).."|"..tostring(y))
    if a.added or not integer(id) or a.before[id] then a.conflict=true end
    a.added=id
end
local function close()
    if not listening then return end
    Events.UnitUpgraded.Remove(upgraded)
    Events.UnitAddedToMap.Remove(added)
    Events.UnitRemovedFromMap.Remove(removed)
    listening=false
end

local function request(p,view,state,expected)
    if not UnitCommandTypes or not UnitCommandTypes.UPGRADE or not UnitCommandResults
        or not UnitCommandResults.UNIT_TYPE then return false end
    state.upgraded=state.upgraded or {}
    local a=scan(p,view,state.upgraded)
    if not a then return false end
    local last=expected.upgradeBalance
    if last and (a.gold~=last.gold or a.stock~=last.stock) then
        finish("refuse|upgrade_balance")
        return true
    end
    local b=gate() and scan(p,view,state.upgraded)
    if not b or a.key~=b.key or a.goal~=b.goal or a.choice.x~=b.choice.x or a.choice.y~=b.choice.y
        or not gate() then
        finish("refuse|upgrade_changed")
        return true
    end
    b.before={}
    for _,u in p:GetUnits():Members() do b.before[u:GetID()]=true end
    pending=b
    if Events.UnitUpgraded and Events.UnitAddedToMap and Events.UnitRemovedFromMap then
        Events.UnitUpgraded.Add(upgraded)
        Events.UnitAddedToMap.Add(added)
        Events.UnitRemovedFromMap.Add(removed)
        listening=true
    end
    log("sent|upgrade|"..b.key.."|"..b.goal)
    UnitManager.RequestCommand(b.choice.unit,UnitCommandTypes.UPGRADE)
    return true
end

local function observe(p,state,expected)
    local a=pending
    local q=a.choice
    local old=UnitManager.GetUnit(trial.seat,q.id)
    local id=a.added or q.id
    local u=UnitManager.GetUnit(trial.seat,id)
    local gold=math.floor(p:GetTreasury():GetGoldBalance())
    local stock=p:GetResources():GetResourceAmount(a.iron)
    local owned=u and u:GetOwner()==trial.seat
    local name=owned and GameInfo.Units[u:GetUnitType()].UnitType or "-"
    local trace=table.concat({trial.turn,trial.seat,q.id,q.x,q.y,tostring(old~=nil),
        id,name,owned and u:GetX() or "-",owned and u:GetY() or "-",
        tostring(owned and u:IsDelayedDeath()),gold,stock,tostring(a.event),tostring(a.removed)},"|")
    if trace~=a.last then print("UpgradeCheck|"..trace);a.last=trace end
    if a.conflict or gold~=a.gold and gold~=a.gold-q.cost
        or stock~=a.stock and stock~=a.stock-q.iron then return nil end
    if a.event and a.added and a.event~=id then return nil end
    if id~=q.id then
        if old and not old:IsDelayedDeath() then return nil end
        if not a.removed or not a.event or old then return false end
    elseif a.removed or a.event and a.event~=id then return false end
    if not u then return false end
    if not owned or u:GetID()~=id or u:GetX()~=q.x or u:GetY()~=q.y then return nil end
    if u:IsDelayedDeath() then return false end
    if name~=q.from and name~=q.to then return nil end
    if name~=q.to or gold~=a.gold-q.cost or stock~=a.stock-q.iron then return false end
    close()
    state.upgraded[q.id],state.upgraded[id]=true,true
    expected.upgradeBalance={gold=gold,stock=stock}
    return true,table.concat({q.id,name,gold,math.floor(stock)},",")
end
return {request=request,observe=observe,close=close}
