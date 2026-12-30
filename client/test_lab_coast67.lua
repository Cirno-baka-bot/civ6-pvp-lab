-- No raw save objects here. The caller sends a redacted terrain mask and map geometry.
local choose=dofile("client/lab_land67.lua")
local state=dofile(arg[1])
local function numbers()
    local result={}
    for n in io.read():gmatch("%d+") do result[#result+1]=tonumber(n) end
    return result
end
local known,visible,near,plots={},{},{},{}
for _,i in ipairs(numbers()) do visible[i]=true end
for i=0,1599 do
    local row=numbers()
    known[i]=table.remove(row,1)
    near[i]=row
    plots[i]={GetIndex=function() return i end,GetX=function() return i%40 end,
        GetY=function() return math.floor(i/40) end,
        GetTerrainType=function() assert(known[i]>0);return known[i] end}
end
DirectionTypes={NUM_DIRECTION_TYPES=6}
GameInfo={Terrains={{Water=false,Mountain=false},{Water=true,Mountain=false},{Water=false,Mountain=true}}}
PlayersVisibility={[1]={IsRevealed=function(_,x,y) return known[y*40+x]>0 end,
    IsVisible=function(_,x,y) return visible[y*40+x]==true end}}
Map={GetPlotByIndex=function(id) return plots[id] end,
    GetAdjacentPlot=function(x,y,d) return plots[near[y*40+x][d+1]] end}
local from=713
local steps={}
for _,i in ipairs(near[from]) do
    assert(visible[i])
    if known[i]==1 then steps[#steps+1]={id=i} end
end
assert(#steps==2)
for id,target in pairs(state.targets) do
    assert(id==target.y*40+target.x and known[id]==1)
    local queue,dist={id},{[id]=0}
    for _,i in ipairs(queue) do
        for _,j in ipairs(near[i]) do
            if not dist[j] then queue[#queue+1]=j;dist[j]=dist[i]+1 end
        end
    end
    Map.GetPlotDistance=function(x,y,tx,ty)
        assert(tx==target.x and ty==target.y)
        return dist[y*40+x]
    end
    local _,cost=choose(1,from,target,steps,{},0,nil)
    local first,estimate=choose(1,from,target,steps,{},3,0)
    print(table.concat({id,dist[from],cost,first[1].id,estimate}," "))
end
