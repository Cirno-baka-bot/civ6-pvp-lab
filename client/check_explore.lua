-- Read-only adjacency menu. No enemy, target list or reward is visible to the module.
local function numbers()
    local t={}
    for word in io.read("*l"):gmatch("%-?%d+") do t[#t+1]=tonumber(word) end
    return t
end
local lines={}
for i=1,tonumber(io.read("*l")) do lines[i]=io.read("*l") end
local dims=numbers()
local width,height=dims[1],dims[2]
local land,neighbors,plots={},{},{}
local seen,view,now,rotation,seat
local partner
local owners,cities,rival,home,weights={},{},nil,nil,nil
if arg[1]=="border" then
    weights=numbers()
    for _,t in ipairs({owners,cities}) do
        local row=numbers()
        for i=1,#row,2 do t[row[i]]=row[i+1] end
    end
end
local function owner(i)
    assert(view[i],"hidden owner")
    if owners[i]==nil then return -1 end
    if owners[i]==rival then return 1-seat end
    if owners[i]==home then return seat end
    return 9
end
local function k(v) return function() return v end end
for _,id in ipairs(numbers()) do land[id]=true end
for i=0,width*height-1 do
    neighbors[i]=numbers()
    plots[i]={GetIndex=k(i),GetX=k(i%width),GetY=k(math.floor(i/width)),
        GetOwner=function() return owner(i) end,
        GetDistrictType=function() assert(view[i]);return cities[i] and 0 or -1 end,
        IsWater=function() assert(view[i],"hidden terrain");return not land[i] end,
        IsImpassable=function() assert(view[i],"hidden obstacle");return false end}
end
local function index(x,y) return x+y*width end
local function around(x,y,d)
    local row=neighbors[index(x,y)]
    if d>=#row then return nil end
    return plots[row[1+(rotation+d)%#row]]
end
local unit={GetOwner=function() return seat end,GetUnitType=k(1),GetComponentID=k(1),
    GetX=function() return now%width end,GetY=function() return math.floor(now/width) end,
    IsReadyToMove=k(true),HasMovedIntoZOC=k(false),GetMovesRemaining=k(1),
    IsDelayedDeath=k(false),IsEmbarked=k(false)}
local function menu()
    local list={}
    for _,i in ipairs(neighbors[now]) do
        if i~=partner and land[i] and not cities[i] and owner(i)~=9 then list[#list+1]=i end
    end
    return list
end
local function can(_,op,_,args)
    if op==4 then return true end
    local id=index(args[1],args[2])
    assert(view[id] and land[id])
    for _,i in ipairs(menu()) do if i==id then return true end end
    error("not adjacent")
end
local visibility={}
for i=0,1 do
    visibility[i]={IsRevealed=function(_,x,y) assert(seat==i);return seen[index(x,y)]==true end,
        IsVisible=function(_,x,y) assert(seat==i);return view[index(x,y)]==true end}
end
local env={ipairs=ipairs,next=next,table={concat=table.concat},Map={GetAdjacentPlot=around},
    GameInfo={Units={{Domain="DOMAIN_LAND",FormationClass="FORMATION_CLASS_LAND_COMBAT"}},
        UnitOperations={UNITOPERATION_SKIP_TURN={Hash=4}}},
    PlayersVisibility=visibility,MapLayers={ANY=1},DirectionTypes={NUM_DIRECTION_TYPES=6},
    UnitManager={GetReachableMovement=menu,CanStartOperation=can},
    Units={GetUnitsInPlotLayerID=function(x,y) assert(view[index(x,y)]);return {} end},
    CombatManager={IsAttackChangeWarState=k({})},
    UnitOperationTypes={MOVE_TO=2,PARAM_X=1,PARAM_Y=2,PARAM_MODIFIERS=3},
    UnitOperationMoveModifiers={NONE=0},OperationResultsTypes={NO_TARGETS=1}}
env.Players={}
for i=0,1 do
    env.Players[i]={GetUnits=function()
        assert(i==seat)
        local other={GetOwner=k(i),GetUnitType=k(1),IsDelayedDeath=k(false),IsEmbarked=k(false)}
        return {Members=function() return ipairs(partner and {unit,other} or {unit}) end}
    end,GetDiplomacy=function()
        assert(i==seat and weights)
        return {IsAtWarWith=function(_,other) assert(other==1-seat);return true end}
    end}
end
local scout=assert(load(table.concat(lines,"\n"),"archive scout","t",env))()
local function reveal(center,sight)
    view[center]=true
    for _,j in ipairs(neighbors[center]) do
        view[j]=true
        if sight==2 then
            for _,p in ipairs(neighbors[j]) do view[p]=true end
        end
    end
end
for _=1,tonumber(io.read("*l")) do
    local query=numbers()
    now,rotation,seat,seen=query[1],query[2],query[2]%2,{}
    if weights then home,rival,seat=owners[now],query[4],query[5] end
    local visits,steps={},{now}
    local team
    if arg[1]=="team" then
        team={now,query[4]}
        steps[2]=query[4]
    end
    for i=1,(weights and 12 or 64) do
        view={}
        local who
        if team then
            who=1+math.floor((i-1)/query[5])%2
            now,partner=team[who],team[3-who]
            reveal(partner,query[3])
        end
        reveal(now,query[3])
        local hit=false
        for j in pairs(view) do
            seen[j]=true
            if weights and cities[j]==rival then hit=true end
        end
        if hit then break end
        local move=assert(scout(seat,unit,visits,false,weights))
        if move.kind=="move" and arg[1]=="team" and arg[2]=="packed" then assert(move.team) end
        if not team then assert(not move.team) end
        if move.kind=="skip" then
            assert(#menu()==0)
            if not team then break end
        else
            assert(move.kind=="move" and move.id==index(move.x,move.y) and view[move.id] and move.id~=partner)
            now=move.id
            visits[now]=(visits[now] or 0)+1
        end
        if team then team[who]=now end
        steps[#steps+1]=now
    end
    print(table.concat(steps,","))
end
