-- Record the local player's visible attack menu once per distinct health state.
local citySeen={}
local function traceCity(u)
    if not ready(u) or u:GetRangedCombat()>0 or u:GetBombardCombat()>0 then return end
    for d=0,DirectionTypes.NUM_DIRECTION_TYPES-1 do
        local target=Map.GetAdjacentPlot(u:GetX(),u:GetY(),d)
        local c=target and visibleCity(target:GetX(),target:GetY())
        if c then
            local id=target:GetIndex()
            local hp,wall=health(c)
            local key=table.concat({trial.turn,trial.seat,u:GetID(),u:GetPlotId(),id,hp,wall,
                u:GetMovesRemaining(),u:GetAttacksRemaining(),u:GetDamage()},"|")
            if not citySeen[key] then
                citySeen[key]=true
                local listed=false
                for _,v in ipairs(UnitManager.GetReachableTargets(u) or {}) do
                    if v==id then listed=true end
                end
                local k=UnitOperationTypes
                local args={[k.PARAM_X]=target:GetX(),[k.PARAM_Y]=target:GetY(),
                    [k.PARAM_MODIFIERS]=UnitOperationMoveModifiers.ATTACK}
                local permitted=UnitManager.CanStartOperation(u,k.MOVE_TO,nil,args)
                print(table.concat({"CityTrace",key,tostring(listed),tostring(permitted)},"|"))
            end
        end
    end
end
