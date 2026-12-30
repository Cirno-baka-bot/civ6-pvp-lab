-- Re-run only the production sampler using the visible category costs of each order.
-- The input does not contain the observed draw or the selected category.
local output=print
print=function() end
trial={map=381629}
Game={GetCurrentGameTurn=function() return trial.turn end}
local sampler,seeds=dofile("client/duo_economy.lua")
local function choose(fn,prices,cities,army)
    local menu={}
    local index=0
    for turns in prices:gmatch("%d+") do
        index=index+1
        if turns~="0" then
            menu[#menu+1]={military=index==1,work=index==2,expand=index==3,
                kind=index==4 and "district" or "build",row={BuildingType=index==5},
                key=index,turns=tonumber(turns)}
        end
    end
    assert(index==5)
    return fn(menu,{front=army,ranged=0,siege=0},cities,function(_,b) return b==nil end).key
end

-- A single real hand, in a fresh process. The decision sees no later
-- memory and no data from the other seat. All scoring happens outside Lua.
if arg[1]=="memory" then
    local function input() return (assert(io.read()):gsub("\r$","")) end
    local session=input()
    local t,id,seq,count=input():match("^(%d+) (%d+) (%d+) (%d+)$")
    trial.turn,trial.seat=tonumber(t),tonumber(id)
    local seat=trial.seat
    assert(trial.turn>=2 and (seat==0 or seat==1))
    local pages={}
    for i=1,tonumber(count) do pages[i]=input() end
    local read=dofile("client/read_memory.lua")
    local state,seed=read(pages,session,trial.turn-1,seat,tonumber(seq),dofile("client/seat_memory.lua"))
    seeds[seat]=seed
    local previous=assert(state.report.last)
    local values={}
    for k,v in pairs(previous.limits) do values[#values+1]=k.."="..v end
    table.sort(values)
    output(#values>0 and table.concat(values,",") or "-")
    local reset=dofile("client/duo_economy.lua")
    for line in io.lines() do
        local n,a,prices=line:match("^(%d+) (%d+) ([%d,]+)\r?$")
        local function draw(fn) return choose(fn,prices,tonumber(n),tonumber(a)) end
        local selected,baseline=draw(sampler),draw(reset)
        assert(not seeds[1-seat])
        output(table.concat({seeds[seat],selected,baseline}," "))
    end
    return
end

local hand,restored,restoredSeeds,reset
for line in io.lines() do
    local t,id,n,a,prices=line:match("^(%d+) (%d+) (%d+) (%d+) ([%d,]+)\r?$")
    trial.turn,trial.seat=tonumber(t),tonumber(id)
    local seat=trial.seat
    assert(seat==0 or seat==1)
    if hand~=t..":"..id then
        hand=t..":"..id
        local previous=seeds[seat]
        restored,restoredSeeds=dofile("client/duo_economy.lua")
        restoredSeeds[seat]=previous
        reset=dofile("client/duo_economy.lua")
    end
    local function draw(fn) return choose(fn,prices,tonumber(n),tonumber(a)) end
    local first,nextChoice,baseline=draw(sampler),draw(restored),draw(reset)
    assert(first==nextChoice and seeds[seat]==restoredSeeds[seat] and not restoredSeeds[1-seat])
    output(table.concat({t,id,seeds[seat],first,baseline}," "))
end
