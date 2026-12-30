-- The client supplies the firing mask. Never infer line of sight from geometry.
local function live(seat,turn)
    return Game.GetLocalPlayer()==seat and Game.GetCurrentGameTurn()==turn and
        not UI.IsGameCoreBusy() and not UI.IsProcessingMessages()
end

local function visible(seat,x,y)
    local vis=PlayersVisibility[seat]
    if not vis:IsVisible(x,y) then return nil,"fog" end
    local found=nil
    for _,u in ipairs(Units.GetUnitsInPlotLayerID(x,y,MapLayers.ANY)) do
        if vis:IsUnitVisible(u) and not u:IsDelayedDeath() and u:GetCombat()>0 then
            if found or u:GetOwner()~=1-seat then return nil,"ambiguous" end
            found=u
        end
    end
    return found,nil
end

local function ordinary(u)
    local row=GameInfo.Units[u:GetUnitType()]
    return row and row.Domain=="DOMAIN_LAND" and row.FormationClass=="FORMATION_CLASS_LAND_COMBAT"
        and u:GetMaxDamage()==100 and not u:IsEmbarked() and not u:IsDelayedDeath() and u:GetCombat()>0
end

local function candidate(seat,turn,u,plotID)
    local plot=Map.GetPlotByIndex(plotID)
    local x,y=plot:GetX(),plot:GetY()
    local v=visible(seat,x,y)
    if not v or plot:GetDistrictType()~=-1 or not ordinary(v) then return nil end
    local k=UnitOperationTypes
    local args={[k.PARAM_X]=x,[k.PARAM_Y]=y}
    local war=CombatManager.IsAttackChangeWarState(u:GetComponentID(),x,y)
    if war~=nil and next(war)~=nil then return nil end
    if not live(seat,turn) then return nil,"stale" end
    if UnitManager.CanStartOperation(u,k.RANGE_ATTACK,nil,args)~=true then return nil end
    local r=CombatManager.SimulateAttackVersus(u:GetComponentID(),v:GetComponentID(),CombatTypes.RANGED)
    local a=CombatResultParameters
    if not r or CombatTypes.RANGED==nil or r[a.COMBAT_TYPE]~=CombatTypes.RANGED then return nil,"type" end
    local attacker,defender=r[a.ATTACKER],r[a.DEFENDER]
    local function strength(b)
        if not b or type(b[a.COMBAT_STRENGTH])~="number" or type(b[a.STRENGTH_MODIFIER])~="number" then
            return nil
        end
        return b[a.COMBAT_STRENGTH]+b[a.STRENGTH_MODIFIER]
    end
    local first,last=strength(attacker),strength(defender)
    if not first or not last or first<=0 then return nil,"strength" end
    local hp=100-v:GetDamage()
    local own=100-u:GetDamage()
    local d=first-math.max(0,last)
    local q,rolls,details,upper
    local hit=defender[a.DAMAGE_TO]
    if joint and joint.resolve then
        local counter
        q,rolls,counter,upper=joint.resolve(own,hp,first,last,attacker,defender,true)
        local function wounded(row)
            local list=row[a.PREVIEW_TEXT_HEALTH]
            return type(list)=="table" and #list>0 and 1 or 0
        end
        if not q or type(hit)~="number" then
            print(table.concat({"RangedBounds",turn,seat,u:GetID(),v:GetID(),own,hp,first,last,
                wounded(attacker),wounded(defender),tostring(hit)},"|"))
            return nil,"bounds"
        end
        d=q/256
        details=table.concat({own,first,last,wounded(attacker),wounded(defender),q,hit},"|")
    else
        rolls=damage[d]
    end
    if not rolls or hp<1 or hp>100 or hp%1~=0 then return nil,"bounds" end
    if attacker[a.DAMAGE_TO]~=0 or (hit~=rolls[7] and hit~=math.min(hp,rolls[7])) then
        if details then print("RangedMismatch|"..hp.."|"..details.."|"..rolls[7]) end
        return nil,"preview"
    end
    return {unit=u:GetID(),target=v:GetID(),hp=hp,delta=d,rolls=rolls,details=details,upper=upper,
            shooterKind=GameInfo.Units[u:GetUnitType()].UnitType,targetKind=GameInfo.Units[v:GetUnitType()].UnitType,
            reported=details and first-last or d,plot=plotID,x=x,y=y,params=args}
end

local function eligible(u,seat)
    return u:GetOwner()==seat and u:IsReadyToMove() and u:GetMovesRemaining()>0 and u:GetAttacksRemaining()>0
        and u:GetRangedCombat()>0 and u:GetBombardCombat()==0 and ordinary(u)
end

local function collect(seat,turn)
    if not live(seat,turn) then return nil,"stale" end
    local p=Players[seat]
    if not p:GetDiplomacy():IsAtWarWith(1-seat) then return nil end
    local rows,health={},{}
    local k=UnitOperationResults
    for _,u in p:GetUnits():Members() do
        if eligible(u,seat) then
            local result=UnitManager.GetOperationTargets(u,UnitOperationTypes.RANGE_ATTACK)
            if type(result)~="table" then return nil,"shape" end
            local plots,flags=result[k.PLOTS],result[k.MODIFIERS]
            if plots~=nil or flags~=nil then
                if type(plots)~="table" or type(flags)~="table" or #plots~=#flags then return nil,"shape" end
                local seen={}
                for j,id in ipairs(plots) do
                    if flags[j]==k.MODIFIER_IS_TARGET and not seen[id] then
                        seen[id]=true
                        if not live(seat,turn) then return nil,"stale" end
                        local r,why=candidate(seat,turn,u,id)
                        if why then return nil,why end
                        if r then
                            if health[r.target] and health[r.target]~=r.hp then return nil,"changed" end
                            health[r.target]=r.hp
                            rows[#rows+1]=r
                        end
                    end
                end
            end
        end
    end
    if not live(seat,turn) then return nil,"stale" end
    table.sort(rows,function(a,b)
        if a.unit~=b.unit then return a.unit<b.unit end
        return a.target<b.target
    end)
    return rows
end

local function same(a,b)
    return a and a.unit==b.unit and a.target==b.target and a.plot==b.plot and a.hp==b.hp
        and a.delta==b.delta and a.details==b.details and a.upper==b.upper
        and a.shooterKind==b.shooterKind and a.targetKind==b.targetKind
end

local function choose(seat,turn)
    local rows,why=collect(seat,turn)
    if not rows then return nil,why end
    local p,k=Players[seat],UnitOperationResults
    local r=selectShot(rows)
    if not r then return nil end
    if joint then r=joint.plan(seat,turn,rows,r) end
    if mixedRank then
        local original=r
        local used
        r,used=mixedRank(rows,original,mixedWeights)
        if used then
            local latest=collect(seat,turn)
            if not latest or #latest~=#rows then return nil,"changed" end
            for i,row in ipairs(rows) do
                if not same(latest[i],row) then return nil,"changed" end
            end
        end
        r.options={previous=original.unit,aim=original.target,used=used and 1 or 0}
        for i,row in ipairs(rows) do
            r.options[i]=table.concat({row.unit,row.target,row.plot,row.shooterKind,row.targetKind,
                row.hp,row.details,row.upper or "-"},"|")
        end
    end
    local u=UnitManager.GetUnit(seat,r.unit)
    if not u or not eligible(u,seat) or not p:GetDiplomacy():IsAtWarWith(1-seat) then return nil,"changed" end
    if r.follow then
        local result=UnitManager.GetOperationTargets(u,UnitOperationTypes.RANGE_ATTACK)
        local valid={}
        for i,id in ipairs(result[k.PLOTS] or {}) do
            if result[k.MODIFIERS][i]==k.MODIFIER_IS_TARGET then valid[id]=true end
        end
        if not valid[rows[1].plot] or not valid[rows[2].plot] then return nil,"changed" end
    end
    local check=candidate(seat,turn,u,r.plot)
    if not same(check,r) then return nil,"changed" end
    if r.upper then
        if r.method~="single" or r.p~=1 or r.effective~=r.hp then return nil,"bounds" end
        print(table.concat({"RangedCap",turn,seat,r.unit,r.target,math.floor(r.delta*256),r.upper},"|"))
    end
    r.unitType,r.ox,r.oy=u:GetUnitType(),u:GetX(),u:GetY()
    r.kind,r.op,r.attacks="ranged",UnitOperationTypes.RANGE_ATTACK,u:GetAttacksRemaining()
    r.key=table.concat({r.unit,r.ox,r.oy,r.x,r.y},",")
    return r,nil,u
end

local function observe(seat,a)
    local u=UnitManager.GetUnit(seat,a.unit)
    if not u or u:GetOwner()~=seat or u:GetUnitType()~=a.unitType
       or u:GetX()~=a.ox or u:GetY()~=a.oy then return nil end
    if u:GetAttacksRemaining()>=a.attacks then return false end
    local v,why=visible(seat,a.x,a.y)
    if why then return nil end
    if not v then
        if a.rolls[12]<a.hp then return nil end
        return true,"vacant"
    end
    if v:GetID()~=a.target then return nil end
    local now=100-v:GetDamage()
    if now==a.hp then return false end
    if now<1 or now>a.hp then return nil end
    for _,hit in ipairs(a.rolls) do
        if a.hp-now==hit then return true,"hp_"..now end
    end
    return nil
end
return {choose=choose,observe=observe}
