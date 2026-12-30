-- Only an adjacent ordinary target in an existing war is eligible.
local function enemy(seat,x,y)
    local vision=PlayersVisibility[seat]
    if not vision:IsVisible(x,y) then return nil end
    local found=nil
    for _,obj in ipairs(Units.GetUnitsInPlotLayerID(x,y,MapLayers.ANY)) do
        if vision:IsUnitVisible(obj) and obj:GetOwner()==1-seat and obj:GetCombat()>0 and not obj:IsDelayedDeath() then
            if found then return nil end
            found=obj
        end
    end
    return found
end

local function choose(seat,turn,u)
    if not Players[seat]:GetDiplomacy():IsAtWarWith(1-seat) then return nil end
    local ids=UnitManager.GetReachableTargets(u)
    if ids==nil or #ids==0 then return nil end
    local result,why=strike.compare(seat,turn,u,ids,1-seat)
    if not result then
        if why=="empty" or why=="unsupported" then return nil end
        return nil,"preview_"..why
    end
    if result.score<0 then return nil end
    local plot=Map.GetPlotByIndex(result.id)
    local x,y=plot:GetX(),plot:GetY()
    local target=enemy(seat,x,y)
    if not target or target:GetID()~=result.enemy or 100-target:GetDamage()~=result.hp then
        return nil,"ambiguous"
    end
    local war=CombatManager.IsAttackChangeWarState(u:GetComponentID(),x,y)
    if war~=nil and next(war)~=nil then return nil,"diplomacy" end
    local k=UnitOperationTypes
    local params={[k.PARAM_X]=x,[k.PARAM_Y]=y,[k.PARAM_MODIFIERS]=UnitOperationMoveModifiers.ATTACK}
    if UnitManager.CanStartOperation(u,k.MOVE_TO,nil,params)~=true then return nil,"attack_disabled" end
    return {kind="melee",op=k.MOVE_TO,params=params,x=x,y=y,target=target:GetID(),
            damage=target:GetDamage(),attacks=u:GetAttacksRemaining(),proposed=result.proposed,
            checked=result.id,kill=result.kill,loss=result.loss}
end

local function observe(seat,action)
    local u=UnitManager.GetUnit(seat,action.unit)
    local target=enemy(seat,action.x,action.y)
    if u and (u:GetOwner()~=seat or u:GetUnitType()~=action.unitType) then return nil end
    if u and u:GetAttacksRemaining()>=action.attacks then return false end
    if u and u:GetX()==action.x and u:GetY()==action.y and not target then
        return true,"advanced"
    end
    if not target then return false end
    if target:GetID()~=action.target then return nil end
    if target:GetDamage()<=action.damage then return false end
    if not u then return true,"attacker_missing" end
    if u:GetX()~=action.ox or u:GetY()~=action.oy then return nil end
    return true,"damage"
end

return {choose=choose,observe=observe}
