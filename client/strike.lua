-- Caller supplies generated numeric tables and a current-seat snapshot.
local function outcome(a,b,hit,counter)
    local x,y=a-counter,b-hit
    if x<=0 and y<=0 then
        if x>=y then return 1,1,0 end
        return -1,0,1
    end
    if y<=0 then return 1,x,0 end
    if x<=0 then return -1,0,y end
    return 0,x,y
end

local function integer(n)
    return type(n)=="number" and n%1==0
end

local function matches(a,b,taken,dealt,hit,counter,raw)
    if raw and taken==counter and dealt==hit then return true end
    local _,left,right=outcome(a,b,hit,counter)
    if taken==a-left and dealt==b-right then return true end
    -- XP2 1578A6 / 1578D8 rewrites only the survivor's damage on a double KO.
    if counter<a or hit<b then return false end
    return (left==1 and taken==a-1 and dealt==hit)
        or (right==1 and taken==counter and dealt==b-1)
end

local function evaluate(a,b,d,taken,dealt,exactHit,exactCounter,hit,counter)
    if not integer(a) or not integer(b) or a<1 or a>100 or b<1 or b>100
       or not integer(d) or (not hit and not damage[d]) then return nil,"bounds" end
    -- Live DAMAGE_TO can exceed current health. Compare both raw numbers together.
    -- Keep the legacy integer estimator's contract for already resolved samples.
    local raw=hit~=nil
    hit,counter=hit or damage[d],counter or damage[-d]
    if not matches(a,b,taken,dealt,hit[7],counter[7],raw) and
        not (exactHit and exactCounter and matches(a,b,taken,dealt,exactHit,exactCounter,true)) then
        return nil,"preview"
    end
    local function classify(idx)
        return outcome(a,b,hit[math.floor(idx/12)+1],counter[idx%12+1])
    end
    local fast=0
    for _,idx in ipairs(support) do fast=fast+classify(idx) end
    local kill,loss=0,0
    for i,n in ipairs(frequency) do
        local k=classify(i-1)
        if k==1 then kill=kill+n elseif k==-1 then loss=loss+n end
    end
    return {fast=fast,kill=kill,loss=loss,score=kill-loss}
end

local function estimate(a,b,d,taken,dealt)
    return evaluate(a,b,d,taken,dealt)
end

local function ordinary(u)
    local info=GameInfo.Units[u:GetUnitType()]
    return info and info.Domain=="DOMAIN_LAND" and info.FormationClass=="FORMATION_CLASS_LAND_COMBAT"
        and not u:IsEmbarked() and u:GetMaxDamage()==100 and u:GetCombat()>0
        and not u:IsDelayedDeath()
end

local function compare(seat,turn,source,ids,opponent)
    if not ordinary(source) or source:GetOwner()~=seat or source:GetMovesRemaining()<=0
        or source:GetAttacksRemaining()<=0 or source:GetRangedCombat()~=0
        or source:GetBombardCombat()~=0 then return nil,"unsupported" end
    local vision=PlayersVisibility[seat]
    local function current()
        return seat==Game.GetLocalPlayer() and turn==Game.GetCurrentGameTurn()
            and not UI.IsGameCoreBusy() and not UI.IsProcessingMessages()
    end
    local best,fast=nil,nil
    if not current() then return nil,"stale" end
    if not Players[seat]:GetDiplomacy():IsAtWarWith(opponent) then return nil,"peace" end
    for _,id in ipairs(ids) do
        if not current() then return nil,"stale" end
        local plot=Map.GetPlotByIndex(id)
        local x,y=plot:GetX(),plot:GetY()
        if vision:IsVisible(x,y) and Map.GetPlotDistance(source:GetX(),source:GetY(),x,y)==1
            and plot:GetDistrictType()==-1 then
            local target=nil
            for _,u in ipairs(Units.GetUnitsInPlotLayerID(x,y,MapLayers.ANY)) do
                if vision:IsUnitVisible(u) and u:GetOwner()==opponent and ordinary(u) then
                    if target then return nil,"ambiguous" end
                    target=u
                end
            end
            if target then
                if not current() then return nil,"stale" end
                local r=CombatManager.SimulateAttackVersus(source:GetComponentID(),target:GetComponentID(),nil)
                local k=CombatResultParameters
                if not r or not CombatTypes.MELEE or r[k.COMBAT_TYPE]~=CombatTypes.MELEE then
                    return nil,"type"
                end
                local a,b=r[k.ATTACKER],r[k.DEFENDER]
                local function power(p)
                    if not p or not integer(p[k.COMBAT_STRENGTH]) or not integer(p[k.STRENGTH_MODIFIER])
                        then return nil end
                    return p[k.COMBAT_STRENGTH]+p[k.STRENGTH_MODIFIER]
                end
                local ap,bp=power(a),power(b)
                if not ap or not bp then return nil,"power" end
                local own,hp=100-source:GetDamage(),100-target:GetDamage()
                local function validPower(row,total,health)
                    if total>0 then return true end
                    local modifiers=row[k.PREVIEW_TEXT_HEALTH]
                    return joint and joint.resolve and row[k.COMBAT_STRENGTH]>0 and health<100
                        and type(modifiers)=="table" and #modifiers>0
                end
                if not validPower(a,ap,own) or not validPower(b,bp,hp) then return nil,"power" end
                local q,hit,counter
                if joint and joint.resolve then
                    q,hit,counter=joint.resolve(own,hp,ap,bp,a,b)
                    if not q then
                        print(table.concat({"MeleeBounds",turn,seat,source:GetID(),target:GetID(),own,hp,ap,bp,
                            tostring(a[k.DAMAGE_TO]),tostring(b[k.DAMAGE_TO])},"|"))
                        return nil,"bounds"
                    end
                end
                local row,why=evaluate(own,hp,ap-bp,a[k.DAMAGE_TO],b[k.DAMAGE_TO],nil,nil,hit,counter)
                if q and (own<100 or hp<100 or not damage[ap-bp] or not row) then
                    print(table.concat({"MeleeCheck",turn,seat,source:GetID(),target:GetID(),own,hp,ap,bp,
                        q,tostring(a[k.DAMAGE_TO]),tostring(b[k.DAMAGE_TO]),counter[7],hit[7],why or "ok"},"|"))
                end
                if not row then return nil,why end
                row.id,row.delta,row.enemy,row.hp=id,q and q/256 or ap-bp,target:GetID(),hp
                if not fast or row.fast>fast.fast then fast=row end
                if not best or row.score>best.score then best=row end
            end
        end
    end
    if not current() then return nil,"stale" end
    if not best then return nil,"empty" end
    best.proposed=fast.id
    return best
end

local function continuation(a,b,hit,counter)
    local net=0
    for i,n in ipairs(frequency) do
        local k=outcome(a,b,hit[math.floor((i-1)/12)+1],counter[(i-1)%12+1])
        net=net+n*k
    end
    return math.max(0,net/4294967296)
end
return {estimate=estimate, compare=compare,continuation=continuation,contact=evaluate}
