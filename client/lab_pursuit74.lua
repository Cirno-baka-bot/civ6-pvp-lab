-- Candidate only. Reachability, preview, war state and target are checked by fight.choose.
local clearTree,hiddenTree=PURSUIT_TREE,FOG_TREE
local function choose(features,fog)
    local tree=fog and hiddenTree or clearTree
    local node=tree[1]
    while node[1]>=0 do
        local value=features[node[1]+1]
        node=tree[(value<=node[2] and node[3] or node[4])+1]
    end
    return node[2]==1
end

local function standard(unit)
    return unit:GetMilitaryFormation()==MilitaryFormationTypes.STANDARD_MILITARY_FORMATION
        and unit:GetMaxDamage()==100 and not unit:IsEmbarked()
end

local function features(u,hit,move)
    local seat=trial.seat
    local x,y=u:GetX(),u:GetY()
    if not gate() or Game.GetLocalPlayer()~=seat or u:GetOwner()~=seat
        or Game.GetCurrentGameTurn()~=trial.turn or not standard(u)
        or GameInfo.Units[u:GetUnitType()].UnitType~="UNIT_INFANTRY"
        or Map.GetPlotDistance(x,y,move.x,move.y)~=1
        or Map.GetPlotDistance(x,y,hit.x,hit.y)~=1
        or (hit.x==move.x and hit.y==move.y) then return end
    local vis=PlayersVisibility[seat]
    local sites={{hit.x,hit.y},{x,y},{move.x,move.y}}
    local queue,seen={},{}
    for _,site in ipairs(sites) do
        local a,b=site[1],site[2]
        if not vis:IsVisible(a,b) then return end
        local p=Map.GetPlot(a,b)
        local t=GameInfo.Terrains[p:GetTerrainType()]
        if t.Water or t.Mountain or t.DefenseModifier~=0 or p:GetFeatureType()~=-1
            or p:GetDistrictType()~=-1 then return end
        queue[#queue+1]={p,0}
        seen[p:GetIndex()]=true
    end
    local counts,found,total,fog={0,0,0},false,0,false
    for _,item in ipairs(queue) do
        local p,depth=item[1],item[2]
        local a,b=p:GetX(),p:GetY()
        if vis:IsVisible(a,b) then
            for _,v in ipairs(Units.GetUnitsInPlotLayerID(a,b,MapLayers.ANY)) do
                if vis:IsUnitVisible(v) and v:GetOwner()==1-seat and not v:IsDelayedDeath()
                    and v:GetCombat()>0 then
                    if GameInfo.Units[v:GetUnitType()].UnitType~="UNIT_FIELD_CANNON"
                        or not standard(v) then return end
                    if v:GetID()==hit.target then
                        if found or a~=hit.x or b~=hit.y or v:GetDamage()~=hit.damage then return end
                        found=true
                    else
                        total=total+1
                        if total>5 or v:GetDamage()~=0 then return end
                        for i,site in ipairs(sites) do
                            local d=Map.GetPlotDistance(a,b,site[1],site[2])
                            if d==0 then return end
                            if d<=2 then counts[i]=counts[i]+1 end
                        end
                    end
                end
            end
        else
            fog=true
        end
        if depth<2 then
            for dir=0,DirectionTypes.NUM_DIRECTION_TYPES-1 do
                local nextPlot=Map.GetAdjacentPlot(a,b,dir)
                if nextPlot and not seen[nextPlot:GetIndex()] then
                    seen[nextPlot:GetIndex()]=true
                    queue[#queue+1]={nextPlot,depth+1}
                end
            end
        end
    end
    if found and gate() and Game.GetLocalPlayer()==seat and Game.GetCurrentGameTurn()==trial.turn then
        return {100-u:GetDamage(),100-hit.damage,hit.kill,hit.loss,counts[1],counts[2],counts[3]},fog
    end
end
return {choose=choose,features=features}
