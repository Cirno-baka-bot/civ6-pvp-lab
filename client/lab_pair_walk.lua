-- Two adjacent-step budgets per turn. Visibility is shared only within the team.
local function k(v) return function() return v end end
return function(march,scout,near,land,visible,known,dist,goal,a,b,depth)
    local trace=arg[3]=="trace"
    if trace then io.stderr:write("start ",goal," ",a," ",b,"\n") end
    local squad,visits={},{}
    local steps,backs,escapes=0,0,0
    local function ready(u) return u.left>0 and dist[u.pos]>3 end
    for id,pos in ipairs({a,b}) do
        local u={pos=pos,id=id,history={},GetOwner=k(0),GetID=k(id),GetComponentID=k(id),GetY=k(0),
            GetRangedCombat=k(0),GetBombardCombat=k(0),HasMovedIntoZOC=k(false),IsDelayedDeath=k(false),
            IsReadyToMove=ready,GetUnitType=k(1),IsEmbarked=k(false)}
        u.GetX=function() return u.pos end
        u.GetPlotId=u.GetX
        u.GetMovesRemaining=function() return u.left end
        squad[id]=u
    end
    local p=Players[0]
    p.GetUnits=k({Members=function() return ipairs(squad) end})
    PlayersVisibility[0].IsUnitVisible=k(true)
    Units.GetUnitsInPlotLayerID=function(i)
        assert(visible[i])
        for _,u in ipairs(squad) do if u.pos==i then return {u} end end
        return {}
    end
    local function legal(u,i)
        assert(visible[i])
        if not ready(u) or squad[3-u.id].pos==i or not land[i] then return false end
        for _,j in ipairs(near[u.pos]) do if j==i then return true end end
        return false
    end
    UnitManager.GetUnit=function(seat,id) assert(seat==0);return squad[id] end
    UnitManager.GetReachableMovement=function(u)
        local out={}
        for _,i in ipairs(near[u.pos]) do if legal(u,i) then out[#out+1]=i end end
        return out
    end
    UnitManager.CanStartOperation=function(u,op,_,args) return op==5 or legal(u,args[1]) end
    UnitManager.GetMoveToPathEx=function(u,i)
        if legal(u,i) then return {plots={u.pos,i},turns={1,1}} end
    end
    local s={targets={[goal]={x=goal,y=0}},war=true}
    for turn=1,12 do
        if dist[squad[1].pos]<=3 and dist[squad[2].pos]<=3 then break end
        for _,u in ipairs(squad) do u.left,u.departed=2,{} end
        while ready(squad[1]) or ready(squad[2]) do
            for i in pairs(visible) do visible[i]=nil end
            s.departed={}
            for _,u in ipairs(squad) do
                visible[u.pos]=true
                for _,i in ipairs(near[u.pos]) do
                    visible[i]=true
                    for _,j in ipairs(near[i]) do visible[j]=true end
                end
                local avoid={}
                for i in pairs(u.departed) do avoid[i]=true end
                for j=math.max(1,#u.history-depth+1),#u.history do avoid[u.history[j]]=true end
                s.departed[u.id]=avoid
            end
            for i in pairs(visible) do known[i]=true end
            local action,u=march(p,s,ready)
            if not action then
                u=ready(squad[1]) and squad[1] or squad[2]
                action=assert(scout(0,u,visits,false,nil,s.departed[u.id]))
                if action.kind=="skip" and depth>0 then
                    action=assert(scout(0,u,visits,false,nil,u.departed))
                    if action.kind=="move" then escapes=escapes+1 end
                end
            end
            assert(ready(u))
            if trace then
                io.stderr:write(turn," ",u.id," ",u.pos," ",action.id or u.pos," ",
                    action.kind=="skip" and "skip" or action.advance and "march" or "scout","\n")
            end
            if action.kind=="skip" then u.left=0
            else
                local dest=action.id
                assert(action.kind=="move" and legal(u,dest) and dest==action.params[1] and not u.departed[dest])
                if u.history[#u.history]==dest then backs=backs+1 end
                u.history[#u.history+1]=u.pos
                u.departed[u.pos]=true
                visits[dest]=(visits[dest] or 0)+1
                u.pos,u.left=dest,u.left-1
                steps=steps+1
            end
        end
    end
    io.write(dist[squad[1].pos]<=3 and 1 or 0," ",dist[squad[2].pos]<=3 and 1 or 0,
        " ",steps," ",backs," ",escapes,"\n")
end
