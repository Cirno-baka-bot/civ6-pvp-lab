-- Numeric inputs only. Choose a single shot and discard the menu after issuing it.
local function selectShot(rows)
    local sources,targets={},{}
    local ns,nt=0,0
    local inside,exchange=true,true
    for _,r in ipairs(rows) do
        if not sources[r.unit] then ns=ns+1; sources[r.unit]=0 end
        sources[r.unit]=sources[r.unit]+1
        if not targets[r.target] then nt=nt+1; targets[r.target]=true end
        if r.delta < -16 or r.delta>10 then inside=false end
        if math.abs(r.delta)>16 then exchange=false end
        local k,m,e=0,0,0
        for j,v in ipairs(r.rolls or damage[r.delta]) do
            local w=freq[j]
            if v>=r.hp then k=k+w end
            m=m+w*v
            e=e+w*math.min(r.hp,v)
        end
        r.p,r.mean,r.effective=k/65536,m/65536,e/65536
    end
    local trained=inside and ns>=2 and ns<=3 and nt>=2 and nt<=3
    local finalShot=exchange and #weights==19 and ns==1 and nt>=2 and nt<=3
    local best=nil
    for _,r in ipairs(rows) do
        local score=r.p
        if finalShot then
            score=weights[16]*r.p+weights[17]*(r.effective/100)+weights[18]*(r.hp/100)+weights[19]*(r.delta/20)
        elseif trained then
            local n,spare,backup,partner,locked,pool=0,0,0,0,0,r.mean
            local alt=sources[r.unit]-1
            for _,s in ipairs(rows) do
                if s.unit==r.unit and s.target~=r.target then spare=math.max(spare,s.p)
                elseif s.unit~=r.unit and s.target==r.target then
                    backup=math.max(backup,s.p)
                    partner=math.max(partner,s.mean)
                    pool=pool+s.mean
                    n=n+1
                    if sources[s.unit]==1 then locked=locked+1 end
                end
            end
            local function cover(amount)
                return math.min(1,math.max(0,0.5+2.5*(1-r.hp/amount)))
            end
            local p=r.p
            local assist=n>0 and cover(r.mean+partner) or p
            local xs={p,r.effective/100,r.mean/100,(r.hp-r.effective)/100,spare,backup,p*backup,
                      p*locked,alt/3,n/2,assist-p,cover(pool)-assist,(assist-p)*spare,(1-p)*locked,
                      alt==0 and 1 or 0}
            score=0
            for j,x in ipairs(xs) do score=score+weights[j]*x end
        end
        r.score=score
        if not best or score>best.score or (score==best.score and r.effective>best.effective) then best=r end
    end
    if best then
        best.method=trained and "learned" or finalShot and "last_shot" or "single"
        best.sources,best.targets=ns,nt
    end
    return best
end
return selectShot
