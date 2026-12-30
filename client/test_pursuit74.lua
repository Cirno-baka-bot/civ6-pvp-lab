-- One exposed infantry, one target, three possible supporting guns. Axial test grid.
local function k(v) return function() return v end end
local policy=dofile(arg[1])
local choose=dofile(arg[2])
local function key(x,y) return 100*x+y end
local function plot(x,y)
    return {GetIndex=k(key(x,y)),GetX=k(x),GetY=k(y),GetTerrainType=k(1),
        GetFeatureType=k(-1),GetDistrictType=k(-1)}
end
local dirs={{1,0},{1,-1},{0,-1},{-1,0},{-1,1},{0,1}}
Map={GetPlot=plot,GetAdjacentPlot=function(x,y,d)
    return plot(x+dirs[d+1][1],y+dirs[d+1][2])
end,GetPlotDistance=function(x,y,a,b)
    return math.max(math.abs(x-a),math.abs(y-b),math.abs(x-a+y-b))
end}
trial={seat=0,turn=1}
gate=k(true)
Game={GetLocalPlayer=k(0),GetCurrentGameTurn=k(1)}
GameInfo={Units={{UnitType="UNIT_INFANTRY"},{UnitType="UNIT_FIELD_CANNON"}},
    Terrains={{DefenseModifier=0}}}
MilitaryFormationTypes={STANDARD_MILITARY_FORMATION=0}
DirectionTypes={NUM_DIRECTION_TYPES=6}
MapLayers={ANY=0}
local function unit(id,hp,owner)
    return {GetID=k(id),GetOwner=k(owner),GetUnitType=k(owner+1),IsDelayedDeath=k(false),
        GetCombat=k(50),GetDamage=k(100-hp),GetMaxDamage=k(100),GetMilitaryFormation=k(0),
        IsEmbarked=k(false),GetX=k(0),GetY=k(0),IsReadyToMove=k(true),GetMovesRemaining=k(1),
        GetAttacksRemaining=k(1)}
end
local u=unit(77,50,0)
local target=unit(88,70,1)
local cells={[key(1,0)]={target}}
local unseen=nil
local vis={IsVisible=function(_,x,y) return key(x,y)~=unseen end,
    IsUnitVisible=function(_,v) return not v.hidden end}
PlayersVisibility={[0]=vis}
Units={GetUnitsInPlotLayerID=function(x,y)
    assert(key(x,y)~=unseen)
    return cells[key(x,y)] or {}
end}
local move={x=-1,y=0,kind="move",advance="yes"}
local hit={x=1,y=0,target=88,kind="melee",damage=30,kill=2505375744,loss=0}
fight={choose=k(hit)}
local function check(expected,action)
    local features,fog=policy.features(u,hit,move)
    assert(fog==(unseen~=nil))
    assert(table.concat(features,",")=="50,70,2505375744,0,"..expected)
    assert(choose(u,move)==action)
end
check("0,0,0",hit)
cells[key(-1,1)]={unit(2,100,1)}
cells[key(1,2)]={unit(3,100,1)}
cells[key(2,1)]={unit(4,100,1)}
check("3,1,1",move)
unseen=key(2,1)
cells[key(1,2)]={{hidden=true,GetOwner=function() error("read invisible unit") end}}
check("1,1,1",hit)
unseen=key(1,0)
assert(not policy.features(u,hit,move) and choose(u,move)==move)
unseen=nil
target.GetDamage=k(31)
assert(not policy.features(u,hit,move))
target.GetDamage=k(30)
cells[key(-1,1)]={unit(2,90,1)}
assert(not policy.features(u,hit,move) and choose(u,move)==move)
Game.GetLocalPlayer=k(1)
assert(not policy.features(u,hit,move) and not choose(u,move))
Game.GetLocalPlayer=k(0)
assert(loadfile(arg[3]))
for line in io.lines(arg[4]) do
    local row={}
    for value in line:gmatch("%d+") do row[#row+1]=tonumber(value) end
    local expected=table.remove(row)
    local fog=table.remove(row)
    assert(#row==7 and policy.choose(row,fog==1)==(expected==1))
end
print("pursuit ok")
