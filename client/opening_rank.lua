-- Input arrays are sorted. Each path contains the goal itself and all fixed ancestors.
local function rank(paths,weights)
    local best,peak=nil,-math.huge
    local scores={}
    for i,path in ipairs(paths) do
        local shared={}
        local n=#paths-1
        local minE,minC,maxC=math.huge,math.huge,0
        local total,fraction,discount=0,0,0
        local ready=true
        local index={}
        for _,name in ipairs(path) do index[name]=true end
        for j,other in ipairs(paths) do
            if j~=i then
                local c=0
                for _,name in ipairs(other) do
                    if index[name] then c=c+1; shared[name]=true end
                end
                local e=#other-c
                if e==0 then ready=false; break end
                total=total+e
                minE=math.min(minE,e)
                fraction=fraction+c/#other
                discount=discount+c/(1+e)
                minC=math.min(minC,c)
                maxC=math.max(maxC,c)
            end
        end
        if ready and n>0 and #path>0 then
            local unique=#path
            for _ in pairs(shared) do unique=unique-1 end
            local features={#path,minE,total/n,unique,fraction/n,discount/n,minC,maxC}
            local value=0
            for j,x in ipairs(features) do value=value+x*weights[j] end
            scores[i]=value
            if value>peak then best,peak=i,value end
        end
    end
    return best,scores
end
return rank
