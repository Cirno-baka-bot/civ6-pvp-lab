-- Group partial plans by their total expenditure, metal and recurring cost.
-- Only the first unit is issued an order. Reprice the entire menu after feedback.
local function better(a,b)
    if a.value~=b.value then return a.value>b.value end
    if a.gold~=b.gold then return a.gold<b.gold end
    if a.iron~=b.iron then return a.iron<b.iron end
    if a.upkeep~=b.upkeep then return a.upkeep<b.upkeep end
    return a.first.id<b.first.id
end

local function bestUpgrade(menu,gold,net,stock,reserved)
    local limit=math.max(0,stock-reserved)
    local states={zero={value=0,gold=0,iron=0,upkeep=0}}
    local best=nil
    table.sort(menu,function(a,b) return a.id<b.id end)
    for _,q in ipairs(menu) do
        local points=upgradeWeights[(q.kind-1)*10+1+math.floor((q.hp-1)/10)]
        local after={}
        for k,plan in pairs(states) do after[k]=plan end
        for _,plan in pairs(states) do
            local g,i,m=plan.gold+q.cost,plan.iron+q.iron,plan.upkeep+q.kind
            if g+math.max(0,m-net)<=gold and i<=limit then
                local key=table.concat({g,i,m},",")
                local nextPlan={gold=g,iron=i,upkeep=m,value=plan.value+points,first=plan.first or q}
                if not after[key] or better(nextPlan,after[key]) then
                    after[key]=nextPlan
                    if not best or better(nextPlan,best) then best=nextPlan end
                end
            end
        end
        states=after
    end
    if best then return best.first end
end
return bestUpgrade
