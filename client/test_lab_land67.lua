-- Seat 1 has surveyed the lower coast, but only the first two exits are visible now.
local graph={[0]={1,2},[1]={0,3,7},[2]={0,4},[3]={1,5},[4]={2,6},[5]={3,6},
             [6]={4,5,8},[7]={1},[8]={6}}
local dist={[0]=3,2,4,1,3,1,2,2,1}
local known={[0]=true,true,true,true,true,true,true,false,true}
local plots={}
for i=0,8 do
    plots[i]={GetIndex=function() return i end,GetX=function() return i end,GetY=function() return 0 end,
        GetTerrainType=function()
            assert(known[i],"unexplored terrain read")
            if i==3 then return 2 elseif i==5 then return 3 end
            return 1
        end}
end
Map={GetPlotByIndex=function(id) return plots[id] end,
     GetAdjacentPlot=function(x,y,d) return plots[graph[x][d+1]] end,
     GetPlotDistance=function(x,y,tx,ty) assert(tx==9 and ty==0);return dist[x] end}
DirectionTypes={NUM_DIRECTION_TYPES=6}
PlayersVisibility={[1]={IsRevealed=function(_,x,y) assert(y==0);return known[x] end,
    IsVisible=function(_,x) return x<=2 end}}
GameInfo={Terrains={{Water=false,Mountain=false},{Water=true,Mountain=false},{Water=false,Mountain=true}}}
local choose=dofile("client/lab_land67.lua")
local function run(penalty,avoid)
    return choose(1,0,{x=9,y=0},{{id=1},{id=2}},avoid or {},1,penalty)
end
local picks,cost=run(nil)
assert(#picks==1 and picks[1].id==2 and cost==4)
assert(run(0)[1].id==1)
assert(run(5)[1].id==2)
assert(not run(nil,{[4]=true}))
known[4]=false
assert(not run(nil))
assert(run(3)[1].id==1)
known[4]=true
assert(run(nil)[1].id==2)
assert(not choose(1,0,{x=9,y=0},{},{},1,0))
print("land visibility ok")
