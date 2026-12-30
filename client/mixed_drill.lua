-- One fixed firing window per seat, then a front-line melee opportunity.
-- Positions, legal shot links and random words never enter the ranker.
local function generate(seed)
    local function rand(n)
        seed=(48271*seed)%2147483647
        return math.floor(seed*n/2147483647)
    end
    for _=1,5 do rand(2) end
    local size=2+rand(4)
    local hp,kind,links,words={},{},{},{}
    local dense=rand(2)==1
    for s=1,2 do
        hp[s],kind[s],links[s],words[s]={},{},{},{}
        for i=1,size+1 do
            hp[s][i]=15+rand(86)
            kind[s][i]=unitNames[i<=size and (1+rand(2)) or (3+rand(4))]
            words[s][i]=rand(65536)*65536+rand(65536)
            if i<=size then
                links[s][i]={}
                for j=1,size+1 do links[s][i][j]=i==j or rand(100)<(dense and 67 or 27) end
            end
        end
    end
    return size,hp,kind,links,words
end

local function duel(seed,first,second)
    local size,hp,kind,links,words=generate(seed)
    local balance,used,changed,shots=0,0,0,0
    local front=size+1
    for s=1,2 do
        local e,sign=3-s,3-2*s
        local policy=first
        if s==2 then policy=second end
        local spent={}
        for step=1,size do
            local rows={}
            for i=1,size do
                if hp[s][i]>0 and not spent[i] then
                    for j=1,front do
                        local h=hp[e][j]
                        if h>0 and links[s][i][j] then
                            local a,b=kind[s][i],kind[e][j]
                            local q=(stats[a][2]-stats[b][1])*256-wound[hp[s][i]]+wound[h]
                            rows[#rows+1]={unit=i,target=j,hp=h,delta=q/256,rolls=assert(dice[q]),
                                shooterKind=a,targetKind=b}
                        end
                    end
                end
            end
            if #rows==0 then break end
            local base=selectShot(rows)
            local pick=base
            if policy then
                local eligible
                pick,eligible=decide(rows,base,policy)
                if eligible then used=used+1 end
                if pick~=base then changed=changed+1 end
                shots=shots+1
            end
            spent[pick.unit]=true
            local damage=pick.rolls[1+math.floor(math.floor(words[s][step]/65536)*12/65536)]
            hp[e][pick.target]=math.max(0,pick.hp-damage)
            if damage>=pick.hp then balance=balance+sign end
        end
        local a,b=hp[s][front],hp[e][front]
        if a>0 and b>0 then
            local q=(stats[kind[s][front]][1]-stats[kind[e][front]][1])*256-wound[a]+wound[b]
            local attack,reply=assert(dice[q]),assert(dice[-q])
            local preview=assert(strike.contact(a,b,0,reply[7],attack[7],nil,nil,attack,reply))
            if preview.score>=0 then
                local word=words[s][front]
                -- The low 32 bits of the LCG are exact in the integer Lua test runtime.
                local counter=(1103515245*word+12345)%4294967296
                local x=a-reply[1+math.floor(math.floor(counter/65536)*12/65536)]
                local y=b-attack[1+math.floor(math.floor(word/65536)*12/65536)]
                if x<=0 and y<=0 then
                    if x>=y then x=1 else y=1 end
                end
                hp[s][front],hp[e][front]=math.max(0,x),math.max(0,y)
                if x<=0 then balance=balance-sign end
                if y<=0 then balance=balance+sign end
            end
        end
    end
    return math.max(-1,math.min(1,balance)),used,changed,shots
end

local function policy(text)
    if text=="old" then return false end
    local w={}
    for v in text:gmatch("[^,]+") do w[#w+1]=assert(tonumber(v)) end
    assert(#w==8)
    return w
end
assert(math.type(1103515245*4294967295)=="integer")
for line in io.lines() do
    local start,count,left,right=line:match("^(%d+) (%d+) (%S+) (%S+)")
    local x,y=policy(left),policy(right)
    local wins,ties,losses,squares,used,changed,shots=0,0,0,0,0,0,0
    for seed=tonumber(start),tonumber(start)+tonumber(count)-1 do
        local a,u,c,n=duel(seed,x,y)
        local b,v,d,m=duel(seed,y,x)
        squares=squares+(a-b)^2
        used,changed,shots=used+u+v,changed+c+d,shots+n+m
        if a>0 then wins=wins+1 elseif a<0 then losses=losses+1 else ties=ties+1 end
        if b<0 then wins=wins+1 elseif b>0 then losses=losses+1 else ties=ties+1 end
    end
    print(wins,ties,losses,math.floor(squares),used,changed,shots)
    io.flush()
end
