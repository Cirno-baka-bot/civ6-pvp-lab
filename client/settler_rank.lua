-- Look ahead over currently visible terrain only. The engine authorizes each actual step.
local function factors(origin,plot,visits,range,neighbors)
    local id=plot:GetIndex()
    local seen={[id]=true,[origin]=true}
    local wave={plot}
    local v={range(plot),0,0,0,0,0,visits[id] or 0}
    for depth=1,2 do
        local layer={}
        for _,p in ipairs(wave) do
            for _,other in ipairs(neighbors(p)) do
                local n=other:GetIndex()
                if not seen[n] then
                    seen[n]=true
                    layer[#layer+1]=other
                    local d=range(other)
                    v[1+depth]=math.max(v[1+depth],d)
                    if depth==1 and d==4 then v[4]=v[4]+1 end
                end
            end
        end
        v[4+depth]=#layer
        wave=layer
    end
    return v
end

local function shortest(rows)
    local best,depth=nil,5
    for _,row in ipairs(rows) do
        local f=row.factors
        local d=f[1]==4 and 1 or f[2]==4 and 2 or f[3]==4 and 3 or 4
        if d<depth or (d==depth and (f[7]<best.factors[7] or
            (f[7]==best.factors[7] and f[1]>best.factors[1]))) then
            best,depth=row,d
        end
    end
    return best,depth
end
return {factors=factors,select=shortest}
