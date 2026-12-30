-- One visible adjacent move per step. The selectors only receive UI methods.
local march,scout,configure=dofile(arg[1])
local function k(v) return function() return v end end
local function numbers()
    local a={}
    for s in io.read():gmatch("%d+") do a[#a+1]=tonumber(s) end
    return a
end
local depths=numbers()
local count=tonumber(io.read())
local near,plots,land={},{},{}
local pos,goal,visible,known,dist
for _,i in ipairs(numbers()) do land[i]=true end
for i=0,count-1 do
    near[i]=numbers()
    plots[i]={GetX=k(i),GetY=k(0),GetIndex=k(i),
        GetTerrainType=function() assert(known[i]);return land[i] and 1 or 2 end,
        GetOwner=function() assert(visible[i]);return -1 end,
        IsWater=function() assert(visible[i]);return not land[i] end,
        IsImpassable=k(false),GetDistrictType=k(-1)}
end
local here=function() return pos end
local u={GetOwner=k(0),GetID=k(1),GetComponentID=k(1),GetPlotId=here,GetX=here,GetY=k(0),
    GetRangedCombat=k(0),GetBombardCombat=k(0),HasMovedIntoZOC=k(false),IsDelayedDeath=k(false),
    IsReadyToMove=k(true),GetUnitType=k(1),IsEmbarked=k(false),GetMovesRemaining=k(1)}
local p={GetUnits=k({Members=function() return ipairs({u}) end}),GetDiplomacy=k({IsAtWarWith=k(true)})}
Players={[0]=p}
PlayersVisibility={[0]={IsVisible=function(_,i) return visible[i]==true end,
    IsRevealed=function(_,i) return known[i]==true end}}
GameInfo={Units={{Domain="DOMAIN_LAND",FormationClass="FORMATION_CLASS_LAND_COMBAT"}},
    Terrains={{Water=false,Mountain=false},{Water=true,Mountain=false}},
    UnitOperations={UNITOPERATION_SKIP_TURN={Hash=5}}}
OperationResultsTypes={NO_TARGETS=1}
DirectionTypes={NUM_DIRECTION_TYPES=6}
Map={GetAdjacentPlot=function(x,y,d) return plots[near[x][d+1]] end,
    GetPlotByIndex=function(i) return plots[i] end,
    GetPlotDistance=function(x,y,a,b)
        if a==goal then return dist[x] end
        if x==goal then return dist[a] end
        for _,j in ipairs(near[x]) do if j==a then return 1 end end
        error("unexpected distance")
    end}
Units={GetUnitsInPlotLayerID=function(i) assert(visible[i]);return {} end}
MapLayers={ANY=0}
CombatManager={IsAttackChangeWarState=k({})}
UnitOperationTypes={PARAM_X=1,PARAM_Y=2,PARAM_MODIFIERS=3,MOVE_TO=4}
UnitOperationMoveModifiers={NONE=0}
local function legal(i)
    assert(visible[i])
    for _,j in ipairs(near[pos]) do if i==j then return land[i]==true end end
    return false
end
UnitManager={GetReachableMovement=function()
        local moves={}
        for _,i in ipairs(near[pos]) do if legal(i) then moves[#moves+1]=i end end
        return moves
    end,GetUnit=k(u),CanStartOperation=function(_,op,_,args) return op==5 or legal(args[1]) end,
    GetMoveToPathEx=function(_,i)
        assert(legal(i))
        return {plots={pos,i},turns={1,1}}
    end}

local function walk(start,depth)
    pos,known=start,{[goal]=true}
    local visits,history,backs={},{},0
    local state={targets={[goal]={x=goal,y=0}},war=true}
    local function choose(avoid)
        state.departed={[1]=avoid}
        return march(p,state,k(true)) or assert(scout(0,u,visits,false,nil,avoid))
    end
    while #history<24 and dist[pos]>3 do
        visible={[pos]=true}
        for _,i in ipairs(near[pos]) do
            visible[i]=true
            for _,j in ipairs(near[i]) do visible[j]=true end
        end
        for i in pairs(visible) do known[i]=true end
        local avoid={}
        for j=math.max(1,#history-depth+1),#history do avoid[history[j]]=true end
        local a=choose(avoid)
        if a.kind=="skip" and next(avoid) then a=choose({}) end
        if a.kind=="skip" then assert(#UnitManager.GetReachableMovement()==0);break end
        assert(a.kind=="move" and legal(a.id) and a.id==a.params[1])
        if history[#history]==a.id then backs=backs+1 end
        history[#history+1]=pos
        pos=a.id
        visits[pos]=(visits[pos] or 0)+1
    end
    io.write(dist[pos]<=3 and 1 or 0," ",#history," ",backs,"\n")
end
local pair=arg[2] and dofile(arg[2])
for line in io.lines() do
    local target,start,second=line:match("^(%d+) (%d+)%s*(%d*)%s*$")
    second=tonumber(second)
    assert((pair~=nil)==(second~=nil))
    assert(target and start,"invalid start and target")
    target,start=tonumber(target),tonumber(start)
    if goal~=target then
        goal,dist=target,{[target]=0}
        local queue={goal}
        for _,i in ipairs(queue) do
            for _,j in ipairs(near[i]) do
                if not dist[j] then queue[#queue+1]=j;dist[j]=dist[i]+1 end
            end
        end
    end
    assert(land[start] and land[goal] and dist[start]>3 and dist[start]<=16)
    if pair then
        assert(second~=start and land[second] and dist[second]>3 and dist[second]<=16)
        for _,depth in ipairs(depths) do
            visible,known={},{[goal]=true}
            local memory=configure and configure(depth) or depth
            pair(march,scout,near,land,visible,known,dist,goal,start,second,memory)
        end
    else
        for _,depth in ipairs(depths) do walk(start,depth) end
    end
end
