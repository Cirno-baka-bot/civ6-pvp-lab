-- Integer Q8 differences after a wound can fall between UI strength values.
local function hits(q)
    if math.abs(q)>combatLimit then error("support delta") end
    local lo,hi=1,#bins
    while lo<hi do
        local mid=math.floor((lo+hi+1)/2)
        if bins[mid][1]<=q then lo=mid else hi=mid-1 end
    end
    return bins[lo][2]
end

-- Recover the fractional part only when the client reports a wound modifier.
-- Preserve the signed total, including negative defense before UnitPanel clamps it.
local function resolve(a,b,ap,bp,attacker,defender,ranged)
    if not wound[a] or not wound[b] or ap%1~=0 or bp%1~=0 then return nil end
    local key=CombatResultParameters.PREVIEW_TEXT_HEALTH
    local function correction(hp,row)
        local list=key and row[key]
        if not list or type(list)~="table" or #list==0 then return 0 end
        local w=wound[hp]
        return math.floor((w+128)/256)*256-w
    end
    local da,db=correction(a,attacker),correction(b,defender)
    local q=(ap-bp)*256+da-db
    -- At exactly half a point, rounding the penalty or the displayed total
    -- produces different residues. Require an unambiguous raw preview.
    local alternative=q-(da==128 and 256 or 0)+(db==128 and 256 or 0)
    if alternative~=q then
        local k=CombatResultParameters.DAMAGE_TO
        local function compatible(candidate)
            if math.abs(candidate)>combatLimit then return false end
            local hit=hits(candidate)[7]
            if ranged then return defender[k]==hit or defender[k]==math.min(b,hit) end
            return defender[k]==hit and attacker[k]==hits(-candidate)[7]
        end
        local first,second=compatible(q),compatible(alternative)
        -- At the raw damage cap, the exact difference can remain unknown.
        -- Outside the learned domains a single shot uses kill probability
        -- and effective damage only. Both must be invariant for every roll.
        if first and second and ranged and defender[k]==100 then
            local lower,upper=math.min(q,alternative),math.max(q,alternative)
            if lower>16*256 and hits(lower)[1]>=b and hits(upper)[1]>=b then
                return lower,hits(lower),nil,upper
            end
        end
        if first==second then return nil end
        if second then q=alternative end
    end
    if math.abs(q)>combatLimit then return nil end
    return q,hits(q),hits(-q)
end

local function clamp(x) return math.max(0,math.min(1,x)) end
local function rank(own,hp,d,m,p,other,prior,baseline)
    local shot,finish,counter=hits(d*256)[7],hits(m*256)[7],hits(-m*256)[7]
    local margin=(shot+finish-hp)/(shot+finish)
    local survive=(own-counter)/counter
    local cover,safe=clamp(0.75+3.5*margin),clamp(0.8+2.5*survive)
    local xs={1,cover,safe,cover*safe,cover*(1-safe)*clamp(margin+survive),
              cover*(1-cover),safe*(1-safe)*cover,cover*(1-safe)*shot/50,cover*safe*shot/50}
    local value=0
    for i,x in ipairs(xs) do value=value+weights[i]*x end
    local alt=other+prior
    local gain=p+(1-p)*clamp(value)-alt
    local proposed=baseline
    if math.abs(gain)>=1e-8 then proposed=gain>0 end

    -- Bound remaining probability mass in the direction of the proposal.
    local exact,remaining=p,1-p
    for i,hit in ipairs(hits(d*256)) do
        if proposed and exact>=alt then return true,proposed end
        if not proposed and exact+remaining<=alt then return false,proposed end
        if hit<hp then
            local w=(math.ceil(i*65536/12)-math.ceil((i-1)*65536/12))/65536
            local q=m*256-wound[hp]+wound[hp-hit]
            exact=exact+w*strike.continuation(own,hp-hit,hits(q),hits(-q))
            remaining=remaining-w
        end
    end
    if math.abs(exact-alt)<1e-8 then return proposed,proposed end
    return exact>alt,proposed
end

local function plan(seat,turn,rows,base)
    if #rows~=2 or base.sources~=1 or base.targets~=2 then return base end
    for _,row in ipairs(rows) do
        if row.delta < -16 or row.delta>10 then return base end
    end
    local source=nil
    for _,u in Players[seat]:GetUnits():Members() do
        if u:GetOwner()~=seat then error("support seat") end
        if u:GetID()~=base.unit and u:IsReadyToMove() and not u:IsDelayedDeath() and not u:IsEmbarked()
            and u:GetCombat()>0 and u:GetMovesRemaining()>0 and u:GetAttacksRemaining()>0 then
            if source or u:GetRangedCombat()>0 or u:GetBombardCombat()>0 then return base end
            source=u
        end
    end
    if not source then return base end
    local ids=UnitManager.GetReachableTargets(source)
    if not ids or #ids~=1 then return base end
    local shared,other=rows[1],rows[2]
    if ids[1]==other.plot then shared,other=other,shared end
    if ids[1]~=shared.plot then return base end
    local war=CombatManager.IsAttackChangeWarState(source:GetComponentID(),shared.x,shared.y)
    if war and next(war) then return base end
    local k=UnitOperationTypes
    local params={[k.PARAM_X]=shared.x,[k.PARAM_Y]=shared.y,[k.PARAM_MODIFIERS]=UnitOperationMoveModifiers.ATTACK}
    if UnitManager.CanStartOperation(source,k.MOVE_TO,nil,params)~=true then return base end
    local r=strike.compare(seat,turn,source,ids,1-seat)
    if not r or r.enemy~=shared.target or r.hp~=shared.hp or r.delta < -12 or r.delta>10 then return base end
    local focus,predicted=rank(100-source:GetDamage(),shared.hp,shared.delta,r.delta,
                            shared.p,other.p,math.max(0,r.score/4294967296),base==shared)
    local chosen=focus and shared or other
    chosen.sources,chosen.targets=1,2
    chosen.method=focus==predicted and "support" or "support_checked"
    chosen.follow={unit=source:GetID(),unitType=source:GetUnitType(),enemy=r.enemy,plot=shared.plot}
    return chosen
end

local function follow(seat,turn,step)
    local u=UnitManager.GetUnit(seat,step.unit)
    if not u or u:GetOwner()~=seat or u:GetUnitType()~=step.unitType or not u:IsReadyToMove()
        or u:IsDelayedDeath() or u:GetMovesRemaining()<=0 or u:GetAttacksRemaining()<=0 then return end
    local ids=UnitManager.GetReachableTargets(u)
    if not ids or #ids~=1 or ids[1]~=step.plot then return end
    local action,why=fight.choose(seat,turn,u)
    if why then return nil,why end
    if action and action.checked==step.plot and action.target==step.enemy then return action,nil,u end
end

local function warriorPreview(a,b,ap,bp,taken,dealt)
    if not wound[a] or not wound[b] then return end
    local q=wound[b]-wound[a]
    if ap~=math.floor((5120-wound[a]+128)/256) or bp~=math.floor((5120-wound[b]+128)/256) then return end
    return strike.contact(a,b,ap-bp,taken,dealt,hits(q)[7],hits(-q)[7])
end

return {rank=rank,plan=plan,follow=follow,warriorPreview=warriorPreview,resolve=resolve}
