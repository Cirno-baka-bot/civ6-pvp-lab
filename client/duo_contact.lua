-- Only ordinary, visible warrior contacts. Discard the entire menu after one attack.
local function warrior(u)
    local row=GameInfo.Units[u:GetUnitType()]
    return row and row.UnitType=="UNIT_WARRIOR" and u:GetCombat()==20 and u:GetMaxDamage()==100
        and not u:IsDelayedDeath() and not u:IsEmbarked()
end

local function inspect(u,id)
    local seat=trial.seat
    local plot=Map.GetPlotByIndex(id)
    local x,y=plot:GetX(),plot:GetY()
    local vis=PlayersVisibility[seat]
    if not vis:IsVisible(x,y) or Map.GetPlotDistance(u:GetX(),u:GetY(),x,y)~=1
        or plot:GetDistrictType()~=-1 then return nil end
    local target=nil
    for _,v in ipairs(Units.GetUnitsInPlotLayerID(x,y,MapLayers.ANY)) do
        if vis:IsUnitVisible(v) then
            if target or v:GetOwner()~=1-seat or not warrior(v) then return nil end
            target=v
        end
    end
    if not target then return nil end
    local war=CombatManager.IsAttackChangeWarState(u:GetComponentID(),x,y)
    if war and next(war) then return nil end
    local k=UnitOperationTypes
    local params={[k.PARAM_X]=x,[k.PARAM_Y]=y,[k.PARAM_MODIFIERS]=UnitOperationMoveModifiers.ATTACK}
    if UnitManager.CanStartOperation(u,k.MOVE_TO,nil,params)~=true then return nil end
    local result=CombatManager.SimulateAttackVersus(u:GetComponentID(),target:GetComponentID(),nil)
    local r=CombatResultParameters
    if not result or result[r.COMBAT_TYPE]~=CombatTypes.MELEE then return false end
    local left,right=result[r.ATTACKER],result[r.DEFENDER]
    local ap=left[r.COMBAT_STRENGTH]+left[r.STRENGTH_MODIFIER]
    local bp=right[r.COMBAT_STRENGTH]+right[r.STRENGTH_MODIFIER]
    local a,b=100-u:GetDamage(),100-target:GetDamage()
    local preview=joint.warriorPreview(a,b,ap,bp,left[r.DAMAGE_TO],right[r.DAMAGE_TO])
    if not preview then return false end
    return {actor=u:GetID(),enemy=target:GetID(),health=a,hp=b,delta=ap-bp,
        kill=preview.kill,loss=preview.loss,id=id,x=x,y=y,params=params,
        ox=u:GetX(),oy=u:GetY(),source=u}
end

local function scan(p,follow)
    if not gate() or p:GetDiplomacy():IsAtWarWith(1-trial.seat)~=true then return end
    local menu,sources,targets={},{},{}
    local ns,nt=0,0
    for _,u in p:GetUnits():Members() do
        if u:GetOwner()~=trial.seat then error("foreign contact unit") end
        if (not follow or u:GetID()==follow.actor) and u:IsReadyToMove() and warrior(u)
            and u:GetMovesRemaining()>0 and u:GetAttacksRemaining()==1 then
            if follow and (follow.x~=u:GetX() or follow.y~=u:GetY()) then return end
            local seen={}
            for _,id in ipairs(UnitManager.GetReachableTargets(u) or {}) do
                local row=inspect(u,id)
                if row==false then return end
                if row then
                    local i,j=row.actor,row.enemy
                    if seen[j] or (targets[j] and (targets[j].hp~=row.hp or targets[j].id~=id))
                        or (follow and follow.targets[j]~=id) then return end
                    seen[j]=true
                    if not sources[i] then sources[i]=true;ns=ns+1 end
                    if not targets[j] then targets[j]=row;nt=nt+1 end
                    if ns>2 or nt>2 then return end
                    menu[#menu+1]=row
                end
            end
        end
    end
    if (not follow and (ns~=2 or nt~=2 or #menu<3)) or #menu==0 then return end
    table.sort(menu,function(a,b)
        return a.actor<b.actor or (a.actor==b.actor and a.enemy<b.enemy)
    end)
    local partial=rankPartial~=nil and ((not follow and #menu==3) or (follow and follow.partial))
    local rank=partial and rankPartial or rankContact
    local chosen,score=rank(menu)
    if not chosen then return end
    local evidence={}
    local nextStep=not follow and {targets={},partial=partial} or nil
    for _,r in ipairs(menu) do
        evidence[#evidence+1]=table.concat({r.actor,r.enemy,r.health,r.hp,r.delta,r.id,r.ox,r.oy,r.x,r.y},",")
        if nextStep and r.actor~=chosen.actor then
            nextStep.actor=r.actor
            nextStep.x,nextStep.y=r.ox,r.oy
            nextStep.targets[r.enemy]=r.id
        end
    end
    return {kind="melee",op=UnitOperationTypes.MOVE_TO,params=chosen.params,
        x=chosen.x,y=chosen.y,target=chosen.enemy,damage=100-chosen.hp,attacks=1,
        proposed=chosen.id,checked=chosen.id,kill=chosen.kill,loss=chosen.loss,
        clash=tostring(score).."|"..table.concat(evidence,"/"),nextContact=nextStep},chosen.source
end

return function(p,follow)
    local a=scan(p,follow)
    if not a then return end
    local b,u=scan(p,follow)
    if not b or a.clash~=b.clash or a.target~=b.target or a.checked~=b.checked or not gate() then
        return nil,nil,"contact_changed"
    end
    return b,u
end
