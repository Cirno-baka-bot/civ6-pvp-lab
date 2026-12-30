-- Offline verifier. Parse only data rows from a completed hand, never evaluate input.
local read=dofile("client/read_memory.lua")
local capture=dofile("client/seat_memory.lua")
local function input() return (assert(io.read()):gsub("\r$","")) end
local session=input()
local function render(values)
    local keys={}
    for k,v in pairs(values) do keys[#keys+1]=k.."="..v end
    table.sort(keys)
    return #keys==0 and "-" or table.concat(keys,",")
end
local function count(t)
    local n=0
    for _ in pairs(t or {}) do n=n+1 end
    return n
end
for i=1,tonumber(input()) do
    local sequence,n=input():match("^(%d+) (%d+)$")
    local parts={}
    for j=1,tonumber(n) do parts[j]=input() end
    local seat,turn=(i-1)%2,math.floor((i-1)/2)+1
    local s,seed=read(parts,session,turn,seat,tonumber(sequence),capture)
    local cities={}
    for id,c in pairs(s.known) do cities[id]=c.x+40*c.y end
    local last=assert(s.report.last,"missing resource report")
    local visited=0
    for _,amount in pairs(s.visits) do visited=visited+amount end
    print(table.concat({turn,seat,seed or "-",render(cities),visited,count(s.targets),
        count(s.governors),count(s.recruited),last.relation,last.status,render(last.own),
        render(last.limits),render(last.changes)},"|"))
end
assert(not io.read(),"extra rows")
