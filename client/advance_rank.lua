-- A row is one unit's list of currently legal improving moves.
local function count(rows,except)
    local owner={}
    local function augment(row,seen)
        for _,a in ipairs(row) do
            if (not except or a.id~=except.id) and not seen[a.id] then
                seen[a.id]=true
                if not owner[a.id] or augment(owner[a.id],seen) then
                    owner[a.id]=row
                    return true
                end
            end
        end
        return false
    end
    local n=0
    for _,row in ipairs(rows) do
        if #row>0 and (not except or row[1].unit~=except.unit) and augment(row,{}) then n=n+1 end
    end
    return n
end

return function(rows)
    local choices={}
    for _,row in ipairs(rows) do
        local offered={}
        for _,a in ipairs(row) do offered[a.id]=true end
        for _,a in ipairs(row) do
            local score=weights[1]*#row
            for _,other in ipairs(rows) do
                if other~=row then
                    for _,b in ipairs(other) do
                        if offered[b.id] then score=score+weights[5] end
                        if b.id==a.id then
                            score=score+weights[2]
                            if #other<=2 then score=score+weights[2+#other] end
                        end
                    end
                end
            end
            a.score=score
            choices[#choices+1]=a
        end
    end
    table.sort(choices,function(a,b)
        if a.score~=b.score then return a.score>b.score end
        if a.unit~=b.unit then return a.unit<b.unit end
        return a.id<b.id
    end)
    local best=count(rows,nil)
    for _,a in ipairs(choices) do
        if 1+count(rows,a)==best then return a,choices[1],best end
    end
end
