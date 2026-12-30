-- Numeric rows are produced by mixed_audit after verifying the raw previews.
for line in io.lines() do
    local n,a,b,expected,x,y,method=line:match("^(%d+) (%d+) (%d+) (%d+) (%d+) (%d+) (%S+)")
    local rows={}
    for i=1,tonumber(n) do
        local row=assert(io.read())
        local u,t,h,q,upper,ours,theirs,data=row:match("^(%d+) (%d+) (%d+) (%-?%d+) (%S+) (%S+) (%S+) (.+)")
        local hits={}
        for v in data:gmatch("%d+") do hits[#hits+1]=tonumber(v) end
        assert(#hits==12)
        rows[i]={unit=tonumber(u),target=tonumber(t),hp=tonumber(h),delta=tonumber(q)/256,
            upper=tonumber(upper),shooterKind=ours,targetKind=theirs,rolls=hits}
    end
    local old=assert(selectShot(rows))
    assert(old.unit==tonumber(a) and old.target==tonumber(b) and old.method==method,"baseline changed")
    local choice,used=mixedRank(rows,old,mixedWeights)
    assert(used==(expected=="1") and choice.unit==tonumber(x) and choice.target==tonumber(y),"mixed changed")
end
