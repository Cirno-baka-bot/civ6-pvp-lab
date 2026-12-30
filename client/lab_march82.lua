-- Only called after the game has validated the path and the first order.
local recorded={}
local function allow(u,id,goal,arrival)
    local row=GameInfo.Units[u:GetUnitType()]
    if row.PromotionClass~="PROMOTION_CLASS_SIEGE" and row.PromotionClass~="PROMOTION_CLASS_RANGED" then
        return true
    end
    assert(u:GetOwner()==trial.seat and Game.GetLocalPlayer()==trial.seat,"foreign march")
    local origin=u:GetPlotId()
    local age,home=risk(id),risk(origin)
    local blocked=enabled and age>0 and home==0
    local line=table.concat({"March82",trial.turn,trial.seat,u:GetID(),row.UnitType,
        origin,id,goal,arrival,home,age,blocked and 1 or 0},"|")
    if not recorded[line] then
        print(line)
        recorded[line]=true
    end
    return not blocked
end
return allow
