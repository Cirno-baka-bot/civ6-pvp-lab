-- Only operates in the explicitly enabled two-seat trial.
local announced=nil
local function victory(team,kind)
    announced={team=team,kind=kind}
end
local function start()
    Events.TeamVictory.Add(victory)
end
local function close()
    Events.TeamVictory.Remove(victory)
end
local function terminal()
    local team,kind=Game.GetWinningTeam()
    if announced or team~=nil then
        if not team or kind==nil then return true end
        if announced and (announced.team~=team or announced.kind~=kind) then error("victory conflict") end
        local a,b=Players[0]:GetTeam(),Players[1]:GetTeam()
        if a==b or (team~=a and team~=b) then error("team") end
        local label=GameInfo.Victories[kind].VictoryType
        if longTrial and label=="VICTORY_RELIGIOUS" then error("disabled victory") end
        if type(label)~="string" or not label:match("^VICTORY_[A-Z0-9_]+$") then error("victory") end
        finish(table.concat({"terminal",team==a and 0 or 1,label,pending and pending.kind or "-"},"|"))
        return true
    end
    -- Wait for official results if a seat dies before the victory notification.
    return not Players[0]:IsAlive() or not Players[1]:IsAlive()
end

local function reconcile(p,s)
    s.departed,s.hold={},{}
    if Players[0]:GetTeam()==Players[1]:GetTeam() then error("same team") end
    local owned,first={},nil
    for _,c in p:GetCities():Members() do
        if c:GetOwner()~=trial.seat then error("ownership") end
        local id=c:GetID()
        owned[id]=true
        if not first or first>id then first=id end
    end
    for id in pairs(s.known) do
        if not owned[id] then s.known[id]=nil end
    end
    if cityID and not owned[cityID] then
        if not first or not s.known[first] then error("no home") end
        cityID,s.city=first,first
    end
    if s.war and not p:GetDiplomacy():IsAtWarWith(1-trial.seat) then error("unexpected peace") end
end

local function ready(u)
    local row=GameInfo.Units[u:GetUnitType()]
    return u:GetOwner()==trial.seat and row.Domain=="DOMAIN_LAND"
        and row.FormationClass=="FORMATION_CLASS_LAND_COMBAT" and u:GetCombat()>0
        and not u:IsDelayedDeath() and not u:IsEmbarked() and u:IsReadyToMove() and u:GetMovesRemaining()>0
end

local function visibleCity(x,y)
    if PlayersVisibility[trial.seat]:IsVisible(x,y)~=true then return nil end
    local c=CityManager.GetCityAt(x,y)
    if c and c:GetOwner()==1-trial.seat and c:GetX()==x and c:GetY()==y then return c end
end

-- An adjacent visible plot is evidence of territory only. It never enters s.targets.
local function edge(u)
    if not ready(u) or u:HasMovedIntoZOC() then return end
    local x,y=u:GetX(),u:GetY()
    for dir=0,DirectionTypes.NUM_DIRECTION_TYPES-1 do
        local plot=Map.GetAdjacentPlot(x,y,dir)
        if plot then
            local a,b=plot:GetX(),plot:GetY()
            if PlayersVisibility[trial.seat]:IsVisible(a,b)==true and plot:GetOwner()==1-trial.seat
                and not plot:IsWater() and not plot:IsImpassable() and plot:GetDistrictType()==-1
                and Map.GetPlotDistance(x,y,a,b)==1 and not CityManager.GetCityAt(a,b) then
                return {x=a,y=b,unit=u:GetID(),ox=x,oy=y,id=plot:GetIndex()}
            end
        end
    end
end

local function contact(p)
    local best=nil
    for _,u in p:GetUnits():Members() do
        local t=edge(u)
        if t and (not best or t.id<best.id or t.id==best.id and t.unit<best.unit) then best=t end
    end
    return best
end

local function search(u,s)
    if not borderWeights or not s.war or next(s.targets) or not ready(u) then return end
    local id=u:GetID()
    s.tracking=s.tracking or {}
    if (s.tracking[id] or 0)==0 and edge(u) then s.tracking[id]=12 end
    if s.tracking[id] and s.tracking[id]>0 then return borderWeights end
end

-- Keep last sightings within one seat. Never inspect a city again until it is visible.
local function scan(p,s)
    local seen=s.targets or {}
    s.targets=seen
    local touched={}
    local contact=nil
    local function visit(x,y,depth)
        for dir=0,DirectionTypes.NUM_DIRECTION_TYPES-1 do
            local plot=Map.GetAdjacentPlot(x,y,dir)
            if plot then
                local i=plot:GetIndex()
                local a,b=plot:GetX(),plot:GetY()
                if not touched[i] or touched[i]<depth then
                    touched[i]=depth
                    if PlayersVisibility[trial.seat]:IsVisible(a,b)==true then
                        if visibleCity(a,b) then
                            seen[i]={x=a,y=b,turn=trial.turn}
                            if not contact or i<contact then contact=i end
                        else seen[i]=nil end
                    end
                    if depth>1 then visit(a,b,depth-1) end
                end
            end
        end
    end
    for _,u in p:GetUnits():Members() do
        -- During war remember even a final-step sighting. Peacetime contact
        -- still requires a ready military unit before proposing a declaration.
        if ready(u) or (s.war and u:GetOwner()==trial.seat and not u:IsDelayedDeath()) then
            visit(u:GetX(),u:GetY(),3)
        end
    end
    for i,t in pairs(seen) do
        -- A last sighting is a destination only. Revalidate ownership on rediscovery.
        if PlayersVisibility[trial.seat]:IsVisible(t.x,t.y)==true
                and not visibleCity(t.x,t.y) then seen[i]=nil end
    end
    return seen[contact]
end

local function retained(c,a)
    return c and c:GetOwner()==trial.seat and c:GetID()==a.city and c:GetX()==a.x and c:GetY()==a.y
end

local function command(p,s)
    local c=p:GetCities():GetNextCapturedCity()
    if s.keep then
        local a=s.keep
        if not retained(c,a) or c:GetJustConqueredFrom()~=1-trial.seat
            or CityDestroyDirectives.KEEP==nil or CityDestroyDirectives.KEEP==CityDestroyDirectives.RAZE
            or CityCommandTypes.DESTROY==nil then error("keep") end
        local args={[UnitOperationTypes.PARAM_FLAGS]=CityDestroyDirectives.KEEP}
        if CityManager.CanStartCommand(c,CityCommandTypes.DESTROY,args)~=true or not gate()
            or not retained(p:GetCities():GetNextCapturedCity(),a)
            or args[UnitOperationTypes.PARAM_FLAGS]~=CityDestroyDirectives.KEEP then error("keep changed") end
        pending=a
        log("sent|keep|"..a.key.."|-")
        CityManager.RequestCommand(c,CityCommandTypes.DESTROY,args)
        return true
    elseif c then error("unexpected capture") end
    local target=scan(p,s)
    if next(s.targets) then s.tracking=nil end
    local d,other=p:GetDiplomacy(),1-trial.seat
    if d:IsAtWarWith(other)==true then s.war=true;return false end
    if s.war then error("unexpected peace") end
    if borderWeights and not target then target=contact(p) end
    if target and d:HasMet(other)==true and d:IsAtWarWith(other)==false
       and d:IsDiplomaticActionValid("DIPLOACTION_DECLARE_SURPRISE_WAR",other,true)==true then
        if target.unit then
            local u=UnitManager.GetUnit(trial.seat,target.unit)
            local now=u and edge(u)
            if not now or now.id~=target.id or now.unit~=target.unit or now.ox~=target.ox or now.oy~=target.oy
                or now.x~=target.x or now.y~=target.y then error("border changed") end
        elseif not visibleCity(target.x,target.y) then error("war") end
        if not gate() or d:IsAtWarWith(other)~=false or d:HasMet(other)~=true
            or d:IsDiplomaticActionValid("DIPLOACTION_DECLARE_SURPRISE_WAR",other,true)~=true then error("war") end
        pending={kind="declare",key=table.concat({other,target.x,target.y},",")}
        if target.unit then
            log(table.concat({"contact",target.unit,target.ox,target.oy,pending.key},"|"))
        end
        log("sent|declare|"..pending.key.."|"..(target.unit and "border" or "-"))
        DiplomacyManager.RequestSession(trial.seat,other,"DECLARE_SURPRISE_WAR")
        return true
    end
    return false
end

local function health(c)
    local d=CityManager.GetDistrictAt(c:GetX(),c:GetY())
    if not d or d:GetID()~=c:GetDistrictID() or d:GetOwner()~=c:GetOwner()
        or not GameInfo.Districts[d:GetType()].CityCenter then error("district") end
    local function hp(t)
        local limit,damage=d:GetMaxDamage(t),d:GetDamage(t)
        if damage<0 or damage>limit then error("invalid hp") end
        return limit-damage
    end
    return hp(DefenseTypes.DISTRICT_GARRISON),hp(DefenseTypes.DISTRICT_OUTER)
end

-- Estimate risk to the unit only. A rounded preview can hide almost half
-- a point before scaling from the preview roll to the highest roll.
local function risky(loss,left)
    local base,extra=GlobalParameters.COMBAT_BASE_DAMAGE,GlobalParameters.COMBAT_MAX_EXTRA_DAMAGE
    if base~=24 or extra~=12 then error("unverified assault parameters") end
    local high=math.floor((loss+0.5)*(base+extra-1)/(base+extra/2)+0.5)
    return high>=left
end

local function preview(u,id,ranged)
    local plot=Map.GetPlotByIndex(id)
    local x,y=plot:GetX(),plot:GetY()
    local c=visibleCity(x,y)
    if not c or (not ranged and Map.GetPlotDistance(u:GetX(),u:GetY(),x,y)~=1) then return end
    local war=CombatManager.IsAttackChangeWarState(u:GetComponentID(),x,y)
    if war and next(war) then return end
    local k=UnitOperationTypes
    local params={[k.PARAM_X]=x,[k.PARAM_Y]=y}
    local op,mode=k.MOVE_TO,nil
    if ranged then
        op=k.RANGE_ATTACK
        mode=u:GetBombardCombat()>u:GetRangedCombat() and CombatTypes.BOMBARD or CombatTypes.RANGED
    else params[k.PARAM_MODIFIERS]=UnitOperationMoveModifiers.ATTACK end
    if UnitManager.CanStartOperation(u,op,nil,params)~=true then return end
    local hp,wall=health(c)
    local r=CombatManager.SimulateAttackInto(u:GetComponentID(),mode,x,y)
    local k0=CombatResultParameters
    if not r or r[k0.COMBAT_TYPE]~=(mode or CombatTypes.MELEE) then error("mode") end
    local defender=r[k0.DEFENDER]
    local dst=defender[k0.ID]
    if dst.type~=ComponentType.DISTRICT or dst.id~=c:GetDistrictID() or dst.player~=1-trial.seat then
        error("target")
    end
    local hit,breach,loss=defender[k0.DAMAGE_TO],defender[k0.DEFENSE_DAMAGE_TO],r[k0.ATTACKER][k0.DAMAGE_TO]
    local left=u:GetMaxDamage()-u:GetDamage()
    if hit<0 or breach<0 or loss<0 then error("preview") end
    local gain=math.min(hp,hit)+math.min(wall,breach)
    if loss>=left or (gain<=0 and (ranged or hp+wall>0)) then return end
    local finishable=not ranged and hit>=hp and breach>=wall
    -- Keep a capture attempt against a wall-free city if the preview leaves us alive.
    if not ranged and risky(loss,left) and not (finishable and wall==0) then return end
    return {kind=ranged and "shell" or "assault",x=x,y=y,op=op,params=params,attacks=u:GetAttacksRemaining(),
        unit=u:GetID(),id=id,hp=hp,wall=wall,hit=hit,breach=breach,loss=loss,city=c:GetID(),
        tier=finishable and 3 or ranged and 2 or 1,value=gain-loss}
end

local function attack(p)
    if not p:GetDiplomacy():IsAtWarWith(1-trial.seat) then return end
    local best=nil
    for _,u in p:GetUnits():Members() do
        if ready(u) and u:GetAttacksRemaining()>0 then
            local ranged=u:GetRangedCombat()>0 or u:GetBombardCombat()>0
            local ids,flags
            local k=UnitOperationResults
            if ranged then
                local r=UnitManager.GetOperationTargets(u,UnitOperationTypes.RANGE_ATTACK)
                ids,flags=r[k.PLOTS] or {},r[k.MODIFIERS] or {}
                if #ids~=#flags then error("mask") end
            else ids=UnitManager.GetReachableTargets(u) or {} end
            for j,id in ipairs(ids) do
                if not ranged or flags[j]==k.MODIFIER_IS_TARGET then
                    local a=preview(u,id,ranged)
                    if a and (not best or a.tier>best.tier or (a.tier==best.tier and a.value>best.value)) then best=a end
                end
            end
        end
    end
    if not best then return end
    local u=UnitManager.GetUnit(trial.seat,best.unit)
    if not gate() or not u or not ready(u) or not p:GetDiplomacy():IsAtWarWith(1-trial.seat) then error("stale") end
    local found=false
    if best.kind=="shell" then
        local k=UnitOperationResults
        local r=UnitManager.GetOperationTargets(u,UnitOperationTypes.RANGE_ATTACK)
        for j,id in ipairs(r[k.PLOTS] or {}) do
            if id==best.id and r[k.MODIFIERS][j]==k.MODIFIER_IS_TARGET then found=true end
        end
    else
        for _,id in ipairs(UnitManager.GetReachableTargets(u) or {}) do
            if id==best.id then found=true end
        end
    end
    if not found then error("stale target") end
    local a=preview(u,best.id,best.kind=="shell")
    for _,key in ipairs({"city","unit","x","y","kind","hp","wall","hit","breach","loss","attacks"}) do
        if not a or a[key]~=best[key] then error("stale preview") end
    end
    return a,u
end

local function move(p,s)
    return march(p,s,ready)
end

local function observe(p,view,s)
    local a=pending
    if a.kind=="declare" then
        if not p:GetDiplomacy():IsAtWarWith(1-trial.seat) then return false end
        s.war=true
        return true,"war"
    elseif a.kind=="keep" then
        if not retained(view.byID[a.city],a) then return nil end
        local c=p:GetCities():GetNextCapturedCity()
        if c then
            if not retained(c,a) then return nil end
            return false
        end
        s.keep=nil
        return true,"kept"
    end
    local u=UnitManager.GetUnit(trial.seat,a.unit)
    if u and (u:GetOwner()~=trial.seat or u:GetUnitType()~=a.unitType) then return nil end
    if u and u:GetAttacksRemaining()>=a.attacks then return false end
    if view.newCity then
        local c=view.newCity
        if a.kind~="assault" or not u or u:GetX()~=a.x or u:GetY()~=a.y then return nil end
        local keep={kind="keep",city=c:GetID(),x=a.x,y=a.y}
        if not retained(p:GetCities():GetNextCapturedCity(),keep) then return false end
        if c:GetJustConqueredFrom()~=1-trial.seat then return nil end
        keep.key=table.concat({keep.city,a.x,a.y},",")
        s.known[c:GetID()]={x=a.x,y=a.y}
        s.keep=keep
        return true,table.concat({"captured",c:GetID(),c:GetOriginalOwner(),c:IsOriginalCapital() and 1 or 0},",")
    end
    if not u or u:GetX()~=a.ox or u:GetY()~=a.oy then return false end
    local c=visibleCity(a.x,a.y)
    if not c then return false end
    if c:GetID()~=a.city then return nil end
    local hp,wall=health(c)
    if hp>a.hp or wall>a.wall then return nil end
    if hp==a.hp and wall==a.wall then return false end
    return true,table.concat({"defense",hp,wall},",")
end

return {start=start,close=close,terminal=terminal,reconcile=reconcile,command=command,search=search,
        attack=attack,move=move,observe=observe}
