-- Relative retention within each type. One plot can support at most one district.
local function rankSites(rows)
    local values,all,ids={},{},{}
    for i,row in ipairs(rows) do
        local peak=0
        for id,v in pairs(row) do
            peak=math.max(peak,v)
            all[id]=true
            if i==1 then ids[#ids+1]=id end
        end
        values[i]={}
        for id,v in pairs(row) do
            values[i][id]=1000+(peak==0 and 0 or math.floor(100*v/peak))
        end
    end
    table.sort(ids)
    local scores,totals,raw,checked={},{},nil,nil
    for _,choice in ipairs(ids) do
        local penalty,sum,shared,affected=0,0,0,0
        for j=2,#values do
            local row=values[j]
            if row[choice] then
                local nextBest=0
                for id,v in pairs(row) do if id~=choice then nextBest=math.max(nextBest,v) end end
                local lost=math.max(0,row[choice]-nextBest)
                penalty=math.max(penalty,lost)
                sum=sum+math.min(lost,100)
                shared=shared+1
                if lost>0 then affected=affected+1 end
            end
        end
        local xs={values[1][choice]-1000,math.min(100,penalty),sum,penalty>=1000 and 100 or 0,
                  25*shared,25*affected}
        local score=0
        for j,x in ipairs(xs) do score=score+x*weights[j] end
        scores[choice]=score
        if not raw or score>scores[raw] then raw=choice end
        -- Descending masks prevent the current plot being used twice.
        local dp={[0]=values[1][choice]}
        local limit=2^(#values-1)-1
        for id in pairs(all) do
            if id~=choice then
                for mask=limit,0,-1 do
                    if dp[mask] then
                        local bit=1
                        for j=2,#values do
                            local value=values[j][id]
                            if value and math.floor(mask/bit)%2==0 then
                                dp[mask+bit]=math.max(dp[mask+bit] or 0,dp[mask]+value)
                            end
                            bit=bit*2
                        end
                    end
                end
            end
        end
        local best=0
        for _,value in pairs(dp) do best=math.max(best,value) end
        totals[choice]=best
        if not checked or best>totals[checked] or (best==totals[checked] and score>scores[checked]) then
            checked=choice
        end
    end
    return checked,raw,scores,totals
end
