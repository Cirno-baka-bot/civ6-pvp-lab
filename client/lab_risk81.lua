-- The caller validates the hotseat gate before each begin/end sample.
local memory={{hits={}},{hits={}}}
local function current()
    local seat=trial.seat
    assert((seat==0 or seat==1) and Game.GetLocalPlayer()==seat,"wrong local player")
    return memory[seat+1]
end

local function sample(opening)
    local m=current()
    local t=trial.turn
    if opening then
        assert(not m.active and (not m.closed or m.closed==t-1),"out of order observation")
        m.active=t
    else
        assert(m.active==t,"missing opening")
        m.active=nil
        m.closed=t
    end
    local snapshot={}
    for _,u in Players[trial.seat]:GetUnits():Members() do
        assert(u:GetOwner()==trial.seat,"wrong owner")
        local row=GameInfo.Units[u:GetUnitType()]
        if row.Domain=="DOMAIN_LAND" and row.FormationClass=="FORMATION_CLASS_LAND_COMBAT"
            and not u:IsDelayedDeath() and not u:IsEmbarked() then
            local id,p,h=u:GetID(),u:GetPlotId(),u:GetDamage()
            assert(p>=0 and h>=0 and h<=u:GetMaxDamage() and not snapshot[id],"invalid unit")
            local prior=m.previous and m.previous[id]
            if opening and prior and prior.p==p and prior.kind==row.UnitType and h>prior.h then
                m.hits[p]=t-1
                print(table.concat({"Loss81",t,trial.seat,id,p,prior.h,h},"|"))
            end
            snapshot[id]={kind=row.UnitType,p=p,h=h}
        end
    end
    if not opening then m.previous=snapshot end
end

local function risk(id)
    local m=current()
    assert(m.active==trial.turn,"outside active hand")
    local time=m.hits[id]
    if not time then return 0 end
    local age=trial.turn-time
    assert(age>0,"future damage")
    if age>8 then return 0 end
    return warning[age==1 and 1 or age<=4 and 2 or 3] and age or 0
end

local function choose(u,row,border,team,options,best)
    if not best or border or team or (row.PromotionClass~="PROMOTION_CLASS_SIEGE"
        and row.PromotionClass~="PROMOTION_CLASS_RANGED") then return best end
    assert(u:GetOwner()==trial.seat,"foreign decision")
    local clear=nil
    local menu={}
    for _,option in ipairs(options) do
        local age=risk(option.id)
        menu[#menu+1]=table.concat({option.id,option.score,age},",")
        if age==0 and (not clear or option.score>clear.score) then clear=option end
    end
    local selected=best
    if risk(best.id)>0 then
        if clear then selected=clear
        elseif risk(u:GetPlotId())==0 and UnitManager.CanStartOperation(u,GameInfo.UnitOperations.UNITOPERATION_SKIP_TURN.Hash,
            nil,false,OperationResultsTypes.NO_TARGETS)==true then selected=nil end
    end
    print(table.concat({"Route81",trial.turn,trial.seat,u:GetID(),row.UnitType,u:GetPlotId(),
        best.id,selected and selected.id or "skip",table.concat(menu,"/")},"|"))
    return selected
end
return {sample=sample,choose=choose}
