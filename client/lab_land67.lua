-- Score pre-approved first steps. Beyond current sight use revealed terrain only.
-- nil penalty requires an entirely surveyed path. Other values price a fog crossing once.
return function(seat,origin,target,steps,avoid,radius,penalty)
    local vis=PlayersVisibility[seat]
    local terrain,dist={},{}
    local function distance(plot)
        local id=plot:GetIndex()
        if not dist[id] then
            dist[id]=Map.GetPlotDistance(plot:GetX(),plot:GetY(),target.x,target.y)
        end
        return dist[id]
    end
    local function surface(plot)
        local id=plot:GetIndex()
        if not terrain[id] then
            if not vis:IsRevealed(plot:GetX(),plot:GetY()) then
                terrain[id]="unknown"
            else
                local t=assert(GameInfo.Terrains[plot:GetTerrainType()])
                terrain[id]=(t.Water or t.Mountain or t.Impassable==true) and "blocked" or "land"
            end
        end
        return terrain[id]
    end
    local best,picks=math.huge,{}
    for _,action in ipairs(steps) do
        local first=Map.GetPlotByIndex(action.id)
        assert(first and action.id~=origin and not avoid[action.id] and
            vis:IsVisible(first:GetX(),first:GetY()) and surface(first)=="land")
        local queue,seen={first},{[origin]=0,[action.id]=1}
        local score=math.huge
        for _,plot in ipairs(queue) do
            local n=seen[plot:GetIndex()]
            if n>math.min(best,score) then break end
            if distance(plot)<=radius then score=math.min(score,n);break end
            for d=0,DirectionTypes.NUM_DIRECTION_TYPES-1 do
                local nextPlot=Map.GetAdjacentPlot(plot:GetX(),plot:GetY(),d)
                if nextPlot then
                    local id=nextPlot:GetIndex()
                    if not seen[id] and not avoid[id] then
                        seen[id]=n+1
                        local kind=surface(nextPlot)
                        if kind=="land" then
                            queue[#queue+1]=nextPlot
                        elseif kind=="unknown" and penalty then
                            score=math.min(score,n+1+math.max(0,distance(nextPlot)-radius)+penalty)
                        end
                    end
                end
            end
        end
        if score<best then best,picks=score,{} end
        if score==best then picks[#picks+1]=action end
    end
    if best<math.huge then return picks,best end
end
