-- Only score first steps which the normal route and operation checks passed.
local function approach(item,target,reachable,visited)
    if not landMode then return geometric(item,target,reachable,visited) end
    local u,steps=item.u,{}
    for d=0,DirectionTypes.NUM_DIRECTION_TYPES-1 do
        local plot=Map.GetAdjacentPlot(u:GetX(),u:GetY(),d)
        if plot and reachable[plot:GetIndex()] and not visited[plot:GetIndex()] then
            local a=route(u,plot:GetIndex(),reachable,visited)
            if a and a.length==1 then steps[#steps+1]=a end
        end
    end
    local picks=landRoutes(trial.seat,u:GetPlotId(),target,steps,visited,3,fogCost)
    if not picks then return geometric(item,target,reachable,visited) end
    for _,a in ipairs(picks) do
        local plot=Map.GetPlotByIndex(a.id)
        local dist=Map.GetPlotDistance(plot:GetX(),plot:GetY(),target.x,target.y)
        a.rally=exits(plot,target,dist,visited)
    end
    return picks
end
