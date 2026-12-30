-- Rank at most six closures. Each includes its goal and any unpaid ancestors.
local function score(rows,a)
    local amount,weight,reach,shared,peak,seen=0,0,0,0,0,{}
    for _,b in ipairs(rows) do
        amount=amount+b.cost
        weight=weight+b.need
        if b~=a then
            local overlap=0
            for name,value in pairs(b.path) do
                seen[name]=true
                if a.path[name] then overlap=overlap+value end
            end
            reach=reach+b.need*overlap/b.cost
            shared=shared+b.need*overlap/a.cost
            peak=math.max(peak,overlap/b.cost)
        end
    end
    local unique=0
    for name,value in pairs(a.path) do if not seen[name] then unique=unique+value end end
    unique=unique/a.cost
    local relative,average=a.cost/amount,amount/weight
    local xs={relative,a.need/weight,relative/a.need,reach/weight,shared/weight,unique,peak,
              math.log(average*a.need/a.cost),math.log(average*(a.need+reach)/a.cost),relative*unique}
    local result=0
    for i,x in ipairs(xs) do result=result+x*weights[i] end
    return result
end

return function(rows)
    if #rows<1 or #rows>6 then error("strategy size") end
    local memo,done={},{}
    local proposed,peak=nil,-math.huge
    local function solve(mask)
        if memo[mask] then return memo[mask] end
        local paid,remaining={},0
        for i,row in ipairs(rows) do
            if done[i] then
                for name in pairs(row.path) do paid[name]=true end
            else remaining=remaining+row.need end
        end
        if remaining==0 then return 0 end
        local best,value=nil,math.huge
        for i,row in ipairs(rows) do
            local permitted=not done[i]
            for j,other in ipairs(rows) do
                if i~=j and not done[j] and row.path[other.goal] then permitted=false end
            end
            if permitted then
                local cost=0
                for name,c in pairs(row.path) do if not paid[name] then cost=cost+c end end
                done[i]=true
                local loss=remaining*cost+solve(mask+2^(i-1))
                done[i]=nil
                if mask==0 then
                    local prediction=score(rows,row)
                    if prediction>peak then peak,proposed=prediction,i end
                end
                if loss<value or (loss==value and i==proposed) then best,value=i,loss end
            end
        end
        if not best then error("goal cycle") end
        memo[mask]=value
        return value,best
    end
    local loss,best=solve(0)
    return rows[best],rows[proposed],loss
end
