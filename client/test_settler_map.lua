-- Rows contain the visible graph only. A hidden destination must never provide terrain data.
local trial={seat=0}
local function gate() return true end
GlobalParameters={CITY_MIN_RANGE=3}
MilitaryFormationTypes={STANDARD_MILITARY_FORMATION=1}
DirectionTypes={NUM_DIRECTION_TYPES=6}
UnitOperationTypes={PARAM_X=1,PARAM_Y=2,PARAM_MODIFIERS=3,MOVE_TO=4,FOUND_CITY=5}
UnitOperationMoveModifiers={NONE=0}
OperationResultsTypes={ALL=0}
MapLayers={ANY=0}
CombatManager={IsAttackChangeWarState=function() return {} end}
local nodes,here
local function key(x,y) return x+256*y end
local function visible(_,x,y) return nodes[key(x,y)]~=nil end
PlayersVisibility={[0]={IsVisible=visible}}
Units={GetUnitsInPlotLayerID=function(x,y) assert(visible(nil,x,y));return {} end}
local function point(i)
    return {GetIndex=function() return i end,GetX=function() return i%256 end,GetY=function() return i//256 end,
        GetOwner=function() assert(nodes[i]);return -1 end,GetDistrictType=function() assert(nodes[i]);return -1 end,
        IsWater=function() assert(nodes[i]);return false end,IsImpassable=function() assert(nodes[i]);return false end}
end
Map={GetPlotDistance=function(x,y,xx,yy) return nodes[key(x,y)].distance[key(xx,yy)] end,
    GetAdjacentPlot=function(x,y,d)
        local v=nodes[key(x,y)].edges[d+1]
        if v then return point(v) end
    end}
UnitManager={CanStartOperation=function(_,op) return op==4,{} end,
    GetReachableMovement=function() return nodes[here].edges end}
-- CONTROLLER
-- T26: one step left toward the old tile, no step left toward the new site.
do
    local home,back,forward,enemy=key(9,16),key(8,14),key(7,12),key(7,14)
    here=key(7,13)
    nodes={
        [here]={edges={back,forward,enemy},distance={[home]=3}},
        [back]={edges={here},distance={[home]=2}},
        [forward]={edges={here},distance={[home]=4}},
        [enemy]={edges={here},distance={[home]=2}}
    }
    local u=point(here)
    u.IsReadyToMove=function() return true end
    u.IsDelayedDeath,u.IsEmbarked,u.HasMovedIntoZOC=u.IsWater,u.IsWater,u.IsWater
    u.GetMovesRemaining=function() return 1 end
    u.GetPlotId,u.GetComponentID=u.GetIndex,u.GetIndex
    local view={all={point(home)}}
    local reach,layer=UnitManager.GetReachableMovement,Units.GetUnitsInPlotLayerID
    UnitManager.GetReachableMovement=function() return {back} end
    assert(not empire.colonize(u,view,{},back))
    PlayersVisibility[0].IsUnitVisible=function() return true end
    Units.GetUnitsInPlotLayerID=function(x,y)
        if key(x,y)==enemy then return {{GetOwner=function() return 1 end}} end
        return {}
    end
    assert(empire.colonize(u,view,{},back).id==back)
    Units.GetUnitsInPlotLayerID=layer
    UnitManager.GetReachableMovement=function() return {back,forward} end
    local step=assert(empire.colonize(u,view,{},back))
    assert(step.id==forward and step.siteFrom==here)
    UnitManager.GetReachableMovement=reach
end
local checked=0
for line in io.lines() do
    local start,wanted,homes,graph=line:match("^(%d+):(%d+):([%d,]+):(.+)$")
    here=tonumber(start)
    local view={all={}}
    local ids={}
    for value in homes:gmatch("%d+") do
        ids[#ids+1]=tonumber(value)
        view.all[#view.all+1]=point(tonumber(value))
    end
    local visits={}
    nodes={}
    for text in graph:gmatch("[^/]+") do
        local row={}
        for value in text:gmatch("%d+") do row[#row+1]=tonumber(value) end
        local i=table.remove(row,1)
        visits[i]=table.remove(row,1)
        local distance={}
        for _,h in ipairs(ids) do distance[h]=table.remove(row,1) end
        nodes[i]={edges=row,distance=distance}
    end
    local u=point(here)
    u.IsReadyToMove=function() return true end
    u.IsDelayedDeath=u.IsWater
    u.IsEmbarked=u.IsWater
    u.HasMovedIntoZOC=u.IsWater
    u.GetComponentID=u.GetIndex
    u.GetMovesRemaining=function() return 1 end
    u.GetPlotId=u.GetIndex
    local action=assert(empire.colonize(u,view,visits))
    assert(action.id==tonumber(wanted) and action.site,line)
    if checked==0 then
        local reach=UnitManager.GetReachableMovement
        local back=action.id
        UnitManager.GetReachableMovement=function() return {back} end
        assert(not empire.colonize(u,view,visits,back),"safe settler doubled back")
        assert(empire.colonize(u,view,visits,nil).id==back,"new turn lost its legal exit")
        UnitManager.GetReachableMovement=reach
        local reroute=empire.colonize(u,view,visits,back)
        assert(not reroute or reroute.id~=back)
        UnitManager.GetReachableMovement=function() return nil end
        assert(not empire.colonize(u,view,visits))
        UnitManager.GetReachableMovement=reach
    end
    checked=checked+1
end
print(checked)
