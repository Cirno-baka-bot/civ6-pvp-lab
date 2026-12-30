-- Order by predicted reduction in the sum of arrival distances. Check the first choice.
local k=math.min(charges,#first,3)
local scores,costs={},{}
local raw,checked=1,1
for i,d in ipairs(first) do
    local hops={}
    for j,v in ipairs(dist[i]) do
        if j~=i then hops[#hops+1]=v end
    end
    table.sort(hops)
    local one=k>=2 and hops[1] or 0
    local two=k>=3 and hops[2] or 0
    local onward,extra=0,one
    if k==3 then
        onward,extra=math.huge,math.huge
        for j,v in ipairs(dist[i]) do
            if j~=i then
                local tail=math.huge
                for h,span in ipairs(dist[j]) do
                    if h~=i and h~=j then tail=math.min(tail,span) end
                end
                if v==one then onward=math.min(onward,tail) end
                extra=math.min(extra,2*v+tail)
            end
        end
    end
    local terms={k*d,(k-1)*one,two,onward,k==3 and two==one and 1 or 0,k==3 and d==1 and 1 or 0}
    local value=0
    for j,x in ipairs(terms) do value=value+x*weights[j] end
    scores[i],costs[i]=value,k*d+extra
    if value>scores[raw] then raw=i end
    if costs[i]<costs[checked] or (costs[i]==costs[checked] and value>scores[checked]) then checked=i end
end
return checked,raw,scores,costs
