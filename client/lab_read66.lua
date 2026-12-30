-- Decode untrusted game logs as data only, with the same canonical serializer as the runner.
local decode=dofile("client/read_memory.lua")
local capture=dofile(arg[1])
for line in io.lines() do
    local session,turn,seat,seq,n=line:match("^(%x+) (%d+) (%d) (%d+) (%d+)$")
    assert(session and #session==64 and tonumber(n)<=512)
    local pages={}
    for i=1,tonumber(n) do pages[i]=assert(io.read()) end
    local s,draw=decode(pages,session,tonumber(turn),tonumber(seat),tonumber(seq),capture)
    local count=0
    for id,item in pairs(s.recent or {}) do
        assert(item.seat==tonumber(seat) and #item.steps>=1 and #item.steps<=8)
        assert(type(id)=="number" and type(item.kind)=="number" and item.at>=0 and item.at<1600)
        for _,site in ipairs(item.steps) do assert(site>=0 and site<1600) end
        count=count+1
    end
    print(table.concat({turn,seat,seq,draw,count}," "))
end
