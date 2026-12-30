-- Feed static menus to the packaged march module. No hidden terrain reads.
local function k(value) return function() return value end end
local march=dofile(arg[1])
local direct=dofile(arg[2])
local near,plots,land={},{},{}
local position,target,seen,distance
local function numbers()
    local result={}
    for n in io.read():gmatch("%d+") do result[#result+1]=tonumber(n) end
    return result
end
local width=tonumber(io.read())
for _,i in ipairs(numbers()) do land[i]=true end
for i=0,width-1 do
    near[i]=numbers()
    plots[i]={GetX=k(i),GetY=k(0),GetIndex=k(i),GetOwner=k(-1),GetDistrictType=k(-1),
        IsWater=function() assert(seen[i]);return not land[i] end,IsImpassable=k(false)}
end
local u={GetID=k(1),GetX=function() return position end,GetY=k(0),GetComponentID=k(1),
    GetPlotId=function() return position end,GetRangedCombat=k(0),GetBombardCombat=k(0),
    HasMovedIntoZOC=k(false),GetAttacksRemaining=k(1)}
local p={GetUnits=k({Members=function() return ipairs({u}) end}),GetDiplomacy=k({IsAtWarWith=k(true)})}
PlayersVisibility={[0]={IsVisible=function(_,i) return seen[i]==true end}}
DirectionTypes={NUM_DIRECTION_TYPES=6}
Map={GetAdjacentPlot=function(x,y,d) return plots[near[x][d+1]] end,
    GetPlotByIndex=function(i) return plots[i] end,
    GetPlotDistance=function(x,y,a,b)
        if a==target then return distance[x] end
        if x==target then return distance[a] end
        for _,j in ipairs(near[x]) do if j==a then return 1 end end
        error("unexpected distance")
    end}
Units={GetUnitsInPlotLayerID=function(i) assert(seen[i]);return {} end}
MapLayers={ANY=0}
CombatManager={IsAttackChangeWarState=k({})}
UnitOperationTypes={PARAM_X=1,PARAM_Y=2,PARAM_MODIFIERS=3,MOVE_TO=4}
UnitOperationMoveModifiers={NONE=0}
UnitManager={GetReachableMovement=function() return near[position] end,
    GetUnit=k(u),CanStartOperation=k(true),
    GetMoveToPathEx=function(_,i)
        assert(seen[i] and land[i])
        return {plots={position,i},turns={1,1}}
    end}
local total,hits,previous,detours=0,0,0,0
for _,goal in ipairs(numbers()) do
    target=goal
    local queue,arrived,steps={goal},{},{}
    distance={[goal]=0}
    for _,i in ipairs(queue) do
        if distance[i]<=16 then
            for _,j in ipairs(near[i]) do
                if not distance[j] then queue[#queue+1]=j;distance[j]=distance[i]+1 end
            end
        end
    end
    -- A side exit on ring 16 can touch ring 17 before its peer is visited.
    for _,i in ipairs(queue) do
        if land[i] and distance[i]<=16 then
            if distance[i]<=3 then arrived[i]=true
            else
                position,seen=i,{[i]=true}
                for _,j in ipairs(near[i]) do
                    seen[j]=true
                    for _,m in ipairs(near[j]) do seen[m]=true end
                end
                local state={targets={[goal]={x=goal,y=0}},war=true,departed={}}
                local old=direct(p,state,k(true))
                local step=march(p,{targets=state.targets,war=true,departed={}},k(true))
                total=total+1
                if old then
                    assert(step and old.id==step.id,"lost direct step")
                    assert(distance[old.id]==distance[i]-1)
                    if arrived[old.id] then previous=previous+1;arrived[i]=true end
                end
                if step then
                    assert(step.from==i and step.id==step.params[1])
                    if not old then
                        assert(distance[step.id]==distance[i])
                        detours=detours+1
                    end
                    steps[i]=step.id
                end
            end
        end
    end
    -- A lateral successor may be evaluated later in the same distance ring.
    for start in pairs(steps) do
        local i=start
        while steps[i] do
            local j=steps[i]
            if distance[j]==distance[i] then
                assert(steps[j] and distance[steps[j]]<distance[j],"missing exit or loop")
            end
            i=j
        end
        assert(not arrived[start] or distance[i]<=3,"lost reachable start")
        if distance[i]<=3 then hits=hits+1 end
    end
end
io.write(total," ",previous," ",hits," ",detours,"\n")
