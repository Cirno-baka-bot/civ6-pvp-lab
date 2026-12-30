-- One sample per empty queue. The streams never draw on Game's RNG.
local streams={}
local weights={{0,0,0,0},{0,0,0,0},{0,0,0,0},{0,0,0,0},{0,0,0,0}}
local function group(a)
    if a.military then return 1 end
    if a.work then return 2 end
    if a.expand then return 3 end
    if a.kind=="district" then return 4 end
    if a.row and a.row.BuildingType then return 5 end
end

local function choose(menu,counts,cities,earlier)
    local best={}
    for _,a in ipairs(menu) do
        local i=group(a)
        if i and earlier(a,best[i]) then best[i]=a end
    end
    local army=counts.front+counts.ranged+counts.siege
    local prices,probs={},{}
    local total=0
    for i=1,5 do
        local a=best[i]
        prices[i]=0
        if a then
            assert(a.turns>=1 and a.turns%1==0)
            prices[i]=math.floor(a.turns)
            local w=weights[i]
            local score=w[1]+w[2]*cities/(cities+1)+w[3]*army/(army+cities)+w[4]*a.turns/(a.turns+1)
            probs[i]=math.exp(score)
            total=total+probs[i]
        end
    end
    if total==0 then return nil end
    local seat=trial.seat
    local seed=streams[seat] or ((trial.map+104729*seat)%2147483646+1)
    seed=(seed*48271)%2147483647
    streams[seat]=seed
    local target=total*seed/2147483647
    for i=1,5 do
        if probs[i] then
            target=target-probs[i]
            if target<0 then
                print(table.concat({"ECON1",Game.GetCurrentGameTurn(),seat,cities,army,
                    table.concat(prices,","),math.floor(seed),i,best[i].key},"|"))
                return best[i]
            end
        end
    end
    error("production draw")
end
return choose,streams
