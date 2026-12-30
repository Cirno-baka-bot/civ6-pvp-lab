-- Stress test. Conditional on fixed effective strength differences and fixed reachability.
-- Reapply the deployed selector after every damage result. No oracle continuation.
local function rollout(rows,learned)
    if #rows==0 then return 0 end
    local chosen=selectShot(rows)
    if not learned then
        chosen=rows[1]
        for _,r in ipairs(rows) do
            if r.p>chosen.p or (r.p==chosen.p and r.effective>chosen.effective) then chosen=r end
        end
    end
    if chosen.sources==1 then return chosen.p end
    local value=0
    for j,hit in ipairs(damage[chosen.delta]) do
        local nextRows={}
        local left=math.max(0,chosen.hp-hit)
        for _,r in ipairs(rows) do
            if r.unit~=chosen.unit and (r.target~=chosen.target or left>0) then
                nextRows[#nextRows+1]={unit=r.unit,target=r.target,delta=r.delta,
                    hp=r.target==chosen.target and left or r.hp}
            end
        end
        value=value+freq[j]*((left==0 and 1 or 0)+rollout(nextRows,learned))
    end
    return value/65536
end
for i,menu in ipairs(menus) do
    print(string.format("%d %.15f %.15f",i,rollout(menu,false),rollout(menu,true)))
end
