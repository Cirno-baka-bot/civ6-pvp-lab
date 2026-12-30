-- Plan using only the active unit's UI route. Execute and confirm one step.
local function range(u)
    if u:GetRangedCombat()==0 and u:GetBombardCombat()==0 then return 1 end
    return u:GetRange()
end

local function positions(target,radius)
    local sites,seen={},{}
    local wave={target}
    for i=1,radius do
        local layer={}
        for _,point in ipairs(wave) do
            for d=0,DirectionTypes.NUM_DIRECTION_TYPES-1 do
                local plot=Map.GetAdjacentPlot(point.x,point.y,d)
                if plot and not seen[plot:GetIndex()] then
                    local id,x,y=plot:GetIndex(),plot:GetX(),plot:GetY()
                    seen[id]=true
                    local dist=Map.GetPlotDistance(target.x,target.y,x,y)
                    if dist==radius and openLand(trial.seat,plot,true) then sites[#sites+1]=id end
                    if dist==i and i<radius then layer[#layer+1]={x=x,y=y} end
                end
            end
        end
        wave=layer
    end
    table.sort(sites)
    return sites
end

local function legalSteps(u)
    local result={}
    if not u:HasMovedIntoZOC() then
        local moves=UnitManager.GetReachableMovement(u)
        if moves==nil then return result end
        for _,id in ipairs(moves) do result[id]=true end
    end
    return result
end

local function route(u,goal,reachable,visited)
    local seat=trial.seat
    if goal==u:GetPlotId() or not openLand(seat,Map.GetPlotByIndex(goal),true) then return end
    local info=UnitManager.GetMoveToPathEx(u,goal)
    if not info then return end
    local plots,turns=info.plots,info.turns
    if not plots or #plots<2 or plots[#plots]~=goal or plots[1]~=u:GetPlotId() then return end
    if not turns or #turns~=#plots or turns[2]~=1 or not reachable[plots[2]] then return end
    local used={[plots[1]]=true}
    local x,y=u:GetX(),u:GetY()
    local arrival=1
    for j=2,#plots do
        local id,t=plots[j],turns[j]
        if used[id] or visited[id] or type(t)~="number" or t%1~=0 or t<arrival then return end
        local plot=Map.GetPlotByIndex(id)
        if not plot or not openLand(seat,plot,true) then return end
        local a,b=plot:GetX(),plot:GetY()
        if Map.GetPlotDistance(x,y,a,b)~=1 then return end
        used[id]=true
        x,y,arrival=a,b,t
    end
    local first=Map.GetPlotByIndex(plots[2])
    local args=allowed(seat,u,first,true)
    if not args then return end
    return {kind="move",op=UnitOperationTypes.MOVE_TO,unit=u:GetID(),from=plots[1],id=plots[2],
        x=first:GetX(),y=first:GetY(),goal=goal,arrival=arrival,length=#plots-1,
        path=table.concat(plots,","),params=args}
end

local function earlier(a,b)
    if a.arrival~=b.arrival then return a.arrival<b.arrival end
    if a.length~=b.length then return a.length<b.length end
    return a.goal<b.goal
end

local function exits(plot,target,distance,visited)
    if not rallyWeights then return 0,0 end
    local ahead,lateral=0,0
    for d=0,DirectionTypes.NUM_DIRECTION_TYPES-1 do
        local nextPlot=Map.GetAdjacentPlot(plot:GetX(),plot:GetY(),d)
        if nextPlot and not (visited and visited[nextPlot:GetIndex()]) and openLand(trial.seat,nextPlot,true) then
            local n=Map.GetPlotDistance(nextPlot:GetX(),nextPlot:GetY(),target.x,target.y)
            if n<distance then ahead=ahead+1 elseif n==distance then lateral=lateral+1 end
        end
    end
    return ahead*rallyWeights[1]+lateral*rallyWeights[2],ahead
end

-- When the firing ring is still behind fog, ask only about visible adjacent steps.
-- Reserve a single step and reconsider after its receipt. Never infer a hidden route.
local function approach(item,target,reachable,visited)
    local u,row=item.u,{}
    for d=0,DirectionTypes.NUM_DIRECTION_TYPES-1 do
        local plot=Map.GetAdjacentPlot(u:GetX(),u:GetY(),d)
        if plot and reachable[plot:GetIndex()] and not visited[plot:GetIndex()]
            and Map.GetPlotDistance(plot:GetX(),plot:GetY(),target.x,target.y)<item.dist then
            local a=route(u,plot:GetIndex(),reachable,visited)
            if a and a.length==1 then
                a.rally=exits(plot,target,item.dist-1)
                row[#row+1]=a
            end
        end
    end
    if #row>0 or not rallyWeights then return row end
    -- A lateral step is useful only around a blockage. A visible exit is a
    -- ranking signal, never permission to issue a second move.
    local _,direct=exits(Map.GetPlotByIndex(u:GetPlotId()),target,item.dist)
    if direct>0 then return row end
    for d=0,DirectionTypes.NUM_DIRECTION_TYPES-1 do
        local plot=Map.GetAdjacentPlot(u:GetX(),u:GetY(),d)
        if plot and reachable[plot:GetIndex()] and not visited[plot:GetIndex()]
            and Map.GetPlotDistance(plot:GetX(),plot:GetY(),target.x,target.y)==item.dist then
            local a=route(u,plot:GetIndex(),reachable,visited)
            if a and a.length==1 then
                local score,ahead=exits(plot,target,item.dist,visited)
                if ahead>0 then
                    a.rally=score
                    row[#row+1]=a
                end
            end
        end
    end
    return row
end

-- The learned matching decision breaks ties. Reserve both the immediate
-- step and the proposed final position. Reservations last one decision only.
local function assign(rows)
    if #rows==0 then return end
    local firstSteps={}
    for i,row in ipairs(rows) do
        local seen={}
        firstSteps[i]={}
        for _,a in ipairs(row) do
            if not seen[a.id] then
                firstSteps[i][#firstSteps[i]+1]=a
                seen[a.id]=true
            end
        end
    end
    local preferred,proposed=advance(firstSteps)
    local occupied={}
    local best,chosen=nil,nil
    local function solve(i,n,turns,steps,score,first,priority)
        if best and n+#rows-i+1<best.n then return end
        if i>#rows then
            if n==0 then return end
            if not best or n>best.n or (n==best.n and (turns<best.turns or
                (turns==best.turns and (steps<best.steps or
                (steps==best.steps and (score>best.score or
                (score==best.score and priority and not best.priority))))))) then
                best={n=n,turns=turns,steps=steps,score=score,priority=priority}
                chosen=priority or first
            end
            return
        end
        for _,a in ipairs(rows[i]) do
            if not occupied[a.id] and not occupied[a.goal] then
                occupied[a.id],occupied[a.goal]=true,true
                local match=preferred.unit==a.unit and preferred.id==a.id
                solve(i+1,n+1,turns+a.arrival,steps+a.length,score+(a.rally or 0),first or a,match and a or priority)
                occupied[a.id],occupied[a.goal]=nil,nil
            end
        end
        solve(i+1,n,turns,steps,score,first,priority)
    end
    solve(1,0,0,0,0,nil,nil)
    return chosen,proposed,best.n
end

local function move(p,s,ready)
    s.hold={}
    if not s.war or not next(s.targets) then return end
    local units={}
    for _,u in p:GetUnits():Members() do
        if ready(u) then
            local best,dist=nil,math.huge
            for id,t in pairs(s.targets) do
                local d=Map.GetPlotDistance(u:GetX(),u:GetY(),t.x,t.y)
                if d<dist or (d==dist and id<best) then best,dist=id,d end
            end
            local radius=range(u)
            if dist<=3 then s.hold[u:GetID()]=true end
            if radius>=1 and radius<=3 and not u:HasMovedIntoZOC() and
                (dist>radius or (radius>1 and u:GetAttacksRemaining()>0)) then
                units[#units+1]={u=u,id=u:GetID(),radius=radius,target=best,dist=dist}
            end
        end
    end
    table.sort(units,function(a,b)
        if a.dist~=b.dist then return a.dist<b.dist end
        return a.id<b.id
    end)
    local rows,approaches={},{}
    for _,item in ipairs(units) do
        local u=item.u
        local row,reachable={},legalSteps(u)
        local visited=s.departed[item.id] or {}
        if next(reachable) then
            for _,goal in ipairs(positions(s.targets[item.target],item.radius)) do
                local a=route(u,goal,reachable,visited)
                if a then row[#row+1]=a end
            end
        end
        if #row>0 then
            table.sort(row,earlier)
            while #row>6 do table.remove(row) end
            rows[#rows+1]=row
            if #rows==4 then break end
        elseif #rows==0 and #approaches<4 and item.dist>3 and next(reachable) then
            local steps=approach(item,s.targets[item.target],reachable,visited)
            if #steps>0 then approaches[#approaches+1]=steps end
        end
    end
    if #rows==0 then rows=approaches end
    local a,proposed,n=assign(rows)
    if not a then return end
    local u=UnitManager.GetUnit(trial.seat,a.unit)
    if not gate() or not u or not ready(u) or not p:GetDiplomacy():IsAtWarWith(1-trial.seat) then
        error("changed march")
    end
    local checked=route(u,a.goal,legalSteps(u),s.departed[a.unit] or {})
    if not checked or checked.path~=a.path or checked.arrival~=a.arrival then error("changed path") end
    if rallyWeights and a.rally then print(table.concat({"Rally",trial.turn,trial.seat,a.unit,a.id,a.rally},"|")) end
    checked.advance=table.concat({proposed.unit,proposed.id,a.id,n},",")
    return checked,u
end

return move
