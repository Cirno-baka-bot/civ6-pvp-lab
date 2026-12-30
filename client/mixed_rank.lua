-- Only the acting seat's legal, visible rows, after the original selector.
local ranged={UNIT_ARCHER=true,UNIT_CROSSBOWMAN=true}
local front={UNIT_WARRIOR=true,UNIT_SWORDSMAN=true,UNIT_MAN_AT_ARMS=true,UNIT_HORSEMAN=true}
local function decide(rows,base,w)
    if base.method~="single" or base.sources<2 or base.sources>5 or base.targets<2 or base.targets>6 then
        return base,false
    end
    local counts,pool={},{}
    for _,r in ipairs(rows) do
        if r.upper or not ranged[r.shooterKind] or not (front[r.targetKind] or ranged[r.targetKind])
            or r.delta < -30 or r.delta>37 then return base,false end
        counts[r.unit]=(counts[r.unit] or 0)+1
        pool[r.target]=(pool[r.target] or 0)+r.mean
    end
    local best,high
    for _,r in ipairs(rows) do
        if base.p<1 or r.p==1 then
            local soon=math.min(1,pool[r.target]/r.hp)
            local mobile=counts[r.unit]-1
            local score=w[1]*r.p+w[2]*r.effective/100+w[3]*r.hp/100+w[4]*soon+
                w[5]*mobile/5+w[6]*(ranged[r.targetKind] and 1 or 0)+
                w[7]*(r.targetKind=="UNIT_CROSSBOWMAN" and 1 or 0)+w[8]*r.delta/40
            if not best or score>high or (score==high and r.effective>best.effective) then
                best,high=r,score
            end
        end
    end
    assert(best)
    best.method,best.sources,best.targets=base.method,base.sources,base.targets
    return best,true
end
return decide
