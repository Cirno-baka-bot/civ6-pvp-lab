-- Only the current visible attack menu and a formation flag are needed.
-- The caller rechecks the next menu after receiving the combat result.
local scale=4294967296
local cache={}
local function quote(a,b)
    local key=100*a+b
    if cache[key] then return cache[key] end
    local diff=wound[b]-wound[a]
    local hit,reply=damage[diff],damage[-diff]
    local kill,loss,standing=0,0,{}
    for i=1,12 do
        local y=b-hit[i]
        for j=1,12 do
            local x=a-reply[j]
            local n=frequency[(i-1)*12+j]
            if y<=0 and (x>0 or x>=y) then kill=kill+n
            elseif x<=0 then loss=loss+n
            else standing[y]=(standing[y] or 0)+n end
        end
    end
    local q={kill=kill,loss=loss,standing=standing}
    cache[key]=q
    return q
end

-- Keep sums of products exact even on Lua builds using doubles.
local function product(n,v)
    local x,y=math.floor(n/65536),math.floor(v/65536)
    local a,b=n%65536,v%65536
    local mid=x*b+y*a
    local low=mid%65536*65536+a*b
    return x*y+math.floor(mid/65536)+math.floor(low/scale),low%scale
end

local function nextValue(ally,alternative,q)
    local other=0
    if alternative then
        local alt=quote(alternative.health,alternative.hp)
        other=math.max(0,alt.kill-alt.loss)
    end
    if not ally then return product(scale-q.kill-q.loss,other) end
    local high,low=0,0
    for hp,n in pairs(q.standing) do
        local s=quote(ally.health,hp)
        local h,l=product(n,math.max(other,s.kill-s.loss))
        high,low=high+h,low+l
    end
    return high+math.floor(low/scale),low%scale
end

local function valid(rows,first,partial)
    if type(rows)~="table" or type(first)~="boolean" or type(partial)~="boolean" then return false end
    if first and #rows~=(partial and 3 or 4) then return false end
    if not first and (#rows<1 or #rows>2) then return false end
    local actors,targets,na,nt={},{},0,0
    local last=nil
    for _,r in ipairs(rows) do
        if type(r)~="table" then return false end
        local a,b=r.health,r.hp
        if type(a)~="number" or a%1~=0 or a<1 or a>100 or type(b)~="number"
            or b%1~=0 or b<1 or b>100 or type(r.actor)~="number" or type(r.enemy)~="number"
            or r.actor%1~=0 or r.enemy%1~=0 or r.actor<0 or r.enemy<0 then return false end
        if r.delta~=math.floor((5248-wound[a])/256)-math.floor((5248-wound[b])/256) then return false end
        if last and (r.actor<last.actor or (r.actor==last.actor and r.enemy<=last.enemy)) then return false end
        if not actors[r.actor] then actors[r.actor]=a; na=na+1 end
        if not targets[r.enemy] then targets[r.enemy]=b; nt=nt+1 end
        if actors[r.actor]~=a or targets[r.enemy]~=b then return false end
        last=r
    end
    if first then return na==2 and nt==2 end
    return na==1
end

return function(rows,first,partial)
    if not valid(rows,first,partial) then return nil,"unsupported" end
    local weights=partial and three or four
    local best,hi,lo,rank,kill,loss=nil,0,0,nil,0,0
    for _,r in ipairs(rows) do
        local q=quote(r.health,r.hp)
        local ally,alternative,other=nil,nil,nil
        for _,s in ipairs(rows) do
            if s.actor~=r.actor then
                if s.enemy==r.enemy then ally=s else alternative=s end
            elseif s.enemy~=r.enemy then other=s end
        end
        local h,l=0,0
        if first then h,l=nextValue(ally,alternative,q) end
        h=4*q.kill-(first and price or 4)*q.loss+4*h+math.floor(4*l/scale)
        l=4*l%scale
        local x={math.floor(q.kill*1000/scale),math.floor(q.loss*1000/scale),
            r.health*10,r.hp*10,r.delta*100,ally and 1000 or 0,ally and ally.health*10 or 0,
            other and 1000 or 0,other and other.hp*10 or 0,
            other and math.floor(quote(other.health,other.hp).kill*1000/scale) or 0}
        local score=0
        for i,n in ipairs(x) do score=score+n*weights[i] end
        if h>hi or (h==hi and (l>lo or (l==lo and (not rank or score>rank)))) then
            best,hi,lo,rank,kill,loss=r,h,l,score,q.kill,q.loss
        end
    end
    return best,nil,kill,loss
end
