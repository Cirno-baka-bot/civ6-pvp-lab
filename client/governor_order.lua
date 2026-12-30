-- Paired fixed-rate estimates, all inputs in tenths except population.
local function eta(remaining,rate,extra,delay)
    if remaining<=rate*delay then return math.ceil(remaining/rate) end
    return delay+math.ceil((remaining-rate*delay)/(rate+extra))
end
return function(pop,science,leftS,culture,leftC)
    local x,y=eta(leftS,science,8*pop,0),eta(leftC,culture,6*pop,0)
    local predicted,check=0,0
    for i,wait in ipairs({1,4,12,100,2,3,6,8,10,16,24}) do
        local sx,cy=eta(leftS,science,8*pop,wait),eta(leftC,culture,6*pop,wait)
        local delta=sx+y+math.max(sx,y)-x-cy-math.max(x,cy)
        if i<=4 then predicted=predicted+orderWeights[i]*delta end
        check=check+delta
    end
    return predicted,check
end
