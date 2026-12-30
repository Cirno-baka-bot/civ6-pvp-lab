-- Economic slot only. No player, city or UI handles enter the scorer.
local function ceildiv(a,b) return math.floor((a+b-1)/b) end
return function(jobs,window,available)
    local scores,costs={},{}
    for index,kind in ipairs(available) do
        local xs={0,0,0,0,0,0,0}
        local totals={}
        for i in ipairs(available) do totals[i]=0 end
        for _,job in ipairs(jobs) do
            local unit,prod,need=job[1],job[2],job[3]*100
            local base=prod*100
            local speeds={[0]=base+100,prod*(unit==1 and 150 or 100),prod*(unit==2 and 130 or 100)}
            local best=0
            for _,other in ipairs(available) do best=math.max(best,speeds[other]) end
            local speed=speeds[kind]
            local finish,ordinary=ceildiv(need,speed),ceildiv(need,base)
            local rest=math.max(0,need-window*speed)
            for i,other in ipairs(available) do
                totals[i]=totals[i]+math.min(window,finish)+ceildiv(rest,speeds[other])
            end
            local fixed=ordinary-finish
            local prefix=ordinary-math.min(window,finish)-ceildiv(rest,base)
            local flexible=math.min(window,ordinary)+ceildiv(math.max(0,need-window*base),best)
                           -math.min(window,finish)-ceildiv(rest,best)
            local gain=(math.min(need,window*speed)-math.min(need,window*base))/base
            local terms={fixed,prefix,flexible,gain,(speed-base)/base,
                         finish<=window and window<ordinary and 1 or 0,speed==best and speed>base and 1 or 0}
            for k,v in ipairs(terms) do xs[k]=xs[k]+v end
        end
        local score=0
        for i,x in ipairs(xs) do score=score+x*cardWeights[i] end
        scores[index]=score
        costs[index]=totals[1]
        for i=2,#totals do costs[index]=math.min(costs[index],totals[i]) end
    end
    local proposal,check=1,1
    for i=2,#available do
        if scores[i]>scores[proposal] then proposal=i end
        if costs[i]<costs[check] or (costs[i]==costs[check] and scores[i]>scores[check]) then check=i end
    end
    return available[check],available[proposal],scores,costs
end
