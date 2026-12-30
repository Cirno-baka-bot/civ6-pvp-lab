-- Offline only. Check against the expected session, completed hand and receipt.
local function read(lines,session,turn,seat,sequence,capture)
    assert(#lines>0 and #lines<=512,"incomplete memory")
    local parts={}
    for i,line in ipairs(lines) do
        local prefix=table.concat({"SeatMemory1",session,turn,seat,sequence,i,#lines,""},"|")
        assert(line:sub(1,#prefix)==prefix and #line<=#prefix+512,"mismatched memory")
        parts[i]=line:sub(#prefix+1)
    end
    local nextToken=table.concat(parts):gmatch("[^:]+")
    local function value(depth)
        local token=assert(nextToken(),"missing token")
        if token=="{" then
            assert(depth<7,"nested memory")
            local t={}
            while true do
                local k=value(depth+1)
                if k==nil then return t end
                assert(type(k)~="table" and t[k]==nil,"invalid key")
                local v=value(depth+1)
                assert(v~=nil,"missing value")
                t[k]=v
            end
        elseif token=="}" then return nil
        elseif token=="T" then return true
        elseif token=="F" then return false
        elseif token:sub(1,1)=="N" then return assert(tonumber(token:sub(2)))
        elseif token:sub(1,1)=="S" then return token:sub(2)
        end
        error("invalid token")
    end
    local item=value(0)
    assert(nextToken()==nil and type(item)=="table","trailing data")
    local check=capture(session,turn,seat,sequence,item.state,item.seed)
    assert(#check==#lines,"memory length")
    for i,line in ipairs(lines) do assert(line==check[i],"noncanonical memory") end
    return item.state,item.seed
end
return read
