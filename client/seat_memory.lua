-- End-of-hand data for local trials. No game API calls, executable input or orders.
local allowed={city=true,known=true,visits=true,governors=true,belief=true,research=true,
    dedications=true,war=true,targets=true,tracking=true,upgraded=true,recruited=true,
    hypatia=true,report=true}
local function number(v)
    assert(type(v)=="number" and v%1==0 and math.abs(v)<=2147483647,"memory integer")
    return string.format("%d",v)
end
local function scalar(v)
    if type(v)=="boolean" then return v and "T" or "F" end
    if type(v)=="number" then return "N"..number(v) end
    assert(type(v)=="string" and #v<=160 and v:match("^[A-Za-z0-9_]+$"),"memory name")
    return "S"..v
end

local function tokens(t,out,depth)
    assert(depth<7 and getmetatable(t)==nil,"memory table")
    local keys,values={},{}
    for k,v in pairs(t) do
        local name=scalar(k)
        keys[#keys+1]=name
        values[name]=v
    end
    table.sort(keys)
    out[#out+1]="{"
    for _,name in ipairs(keys) do
        local v=values[name]
        out[#out+1]=name
        if type(v)=="table" then tokens(v,out,depth+1)
        else out[#out+1]=scalar(v) end
    end
    out[#out+1]="}"
end

local function capture(session,turn,seat,sequence,state,seed)
    assert(#session==64 and session:match("^[a-f0-9]+$") and (seat==0 or seat==1))
    assert(turn>0 and sequence>0 and state.city and state.known[state.city] and state.visits)
    local fields={}
    for k,v in pairs(state) do
        -- reconcile() clears both temporary movement maps before the next action.
        if k~="departed" and k~="hold" then
            assert(allowed[k],"unknown or unfinished memory field")
            fields[k]=v
        end
    end
    local last=fields.report and fields.report.last
    assert(not last or (last.turn==turn and last.seat==seat),"invalid report seat")
    assert(not seed or (seed>=1 and seed<2147483647),"memory seed")
    local out={}
    tokens({state=fields,seed=seed},out,0)
    local text=table.concat(out,":")
    local count=math.ceil(#text/512)
    assert(count<=512,"memory size")
    local lines={}
    for i=1,count do
        lines[i]=table.concat({"SeatMemory1",session,number(turn),seat,number(sequence),i,count,
            text:sub(512*(i-1)+1,512*i)},"|")
    end
    return lines
end
return capture
