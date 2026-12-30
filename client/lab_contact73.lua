-- Distances are measured along revealed land, targets only on currently visible tiles.
local weights=CONTACT_WEIGHTS
local function features(c,seat)
    local vis=PlayersVisibility[seat]
    local first=Map.GetPlot(c:GetX(),c:GetY())
    local seen,queue,counts,targets={[first:GetIndex()]=0},{first},{0,0,0,0,0},{}
    for _,plot in ipairs(queue) do
        local x,y=plot:GetX(),plot:GetY()
        local d=seen[plot:GetIndex()]
        if d>0 and vis:IsVisible(x,y) then
            for _,u in ipairs(Units.GetUnitsInPlotLayerID(x,y,MapLayers.ANY)) do
                if vis:IsUnitVisible(u) and u:GetOwner()==1-seat and not u:IsDelayedDeath()
                    and u:GetCombat()>0 and GameInfo.Units[u:GetUnitType()].Domain=="DOMAIN_LAND" then
                    counts[d]=counts[d]+1
                    targets[#targets+1]=table.concat({u:GetID(),x,y,d},",")
                end
            end
        end
        if d<#weights then
            for dir=0,DirectionTypes.NUM_DIRECTION_TYPES-1 do
                local nextPlot=Map.GetAdjacentPlot(x,y,dir)
                if nextPlot and not seen[nextPlot:GetIndex()] then
                    local a,b=nextPlot:GetX(),nextPlot:GetY()
                    if vis:IsRevealed(a,b) then
                        local terrain=GameInfo.Terrains[nextPlot:GetTerrainType()]
                        if not (terrain.Water or terrain.Mountain or terrain.Impassable==true) then
                            seen[nextPlot:GetIndex()]=d+1
                            queue[#queue+1]=nextPlot
                        end
                    end
                end
            end
        end
    end
    table.sort(targets)
    return counts,table.concat(targets,";")
end

return function(p,seat,menu)
    assert(gate() and Game.GetLocalPlayer()==seat and p==Players[seat],"wrong buyer")
    if p:GetDiplomacy():IsAtWarWith(1-seat)~=true then return end
    local best,top=nil,0
    local cities={}
    for _,v in ipairs(menu.choices) do
        local c=v.city
        if v.row.UnitType=="UNIT_INFANTRY" then
            local id=c:GetID()
            assert(c:GetOwner()==seat and not cities[id],"invalid city")
            cities[id]=true
            local counts,targets=features(c,seat)
            local score=0
            for d,w in ipairs(weights) do score=score+w*counts[d] end
            print(table.concat({"Contact73",trial.turn,seat,id,c:GetX(),c:GetY(),score,
                table.concat(counts,","),targets},"|"))
            if score>top or (best and score==top and id<best.city:GetID()) then
                best,top=v,score
            end
        end
    end
    return best
end
