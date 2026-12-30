-- A two-seat snapshot of the quantities displayed by the global report.
-- Opponents' reported limits are never read as inventory.
local function active(seat,turn)
    return (seat==0 or seat==1) and Game.GetLocalPlayer()==seat and Game.GetCurrentGameTurn()==turn
        and Players[seat] and Players[seat]:IsTurnActive() and Players[seat]:IsTurnActiveComplete()
        and not UI.IsGameCoreBusy() and not UI.IsProcessingMessages()
        and GameInfo.GameCapabilities.CAPABILITY_DIPLOMACY_DEALS~=nil
end

local function eligible(id)
    local p=Players[id]
    if not p or p:IsBarbarian() or (p.IsFreeCities and p:IsFreeCities()) then return false end
    for _,m in ipairs(PlayerManager.GetAliveMajors()) do
        if m==p then return true end
    end
    return false
end

local function record(t,row,n)
    if not row or (row.ResourceClassType~="RESOURCECLASS_STRATEGIC"
        and row.ResourceClassType~="RESOURCECLASS_LUXURY") then return end
    if type(n)~="number" or n%1~=0 then error("resource amount") end
    if n<=0 then return end
    if t[row.ResourceType] then error("duplicate report row") end
    t[row.ResourceType]=n
end

local function visible(seat,turn)
    if not active(seat,turn) or not eligible(seat) then return nil,"unavailable" end
    local me,other=Players[seat],1-seat
    local own,limits={},{}
    for row in GameInfo.Resources() do
        record(own,row,me:GetResources():GetResourceAmount(row.Index))
    end
    local diplomacy=me:GetDiplomacy()
    if not diplomacy then return nil,"no_diplomacy" end
    local met=eligible(other) and diplomacy:HasMet(other)==true
    local state,relation="not_visible","unknown"
    if met then
        relation=diplomacy:IsAtWarWith(other) and "war" or "peace"
        local deal=DealManager.GetWorkingDeal(DealDirection.OUTGOING,seat,other)
        -- The base global report specifies the other ID twice, unlike a proposed deal.
        local menu=DealManager.GetPossibleDealItems(other,other,DealItemTypes.RESOURCES,deal)
        state="no_rows"
        for _,entry in ipairs(menu or {}) do
            record(limits,GameInfo.Resources[entry.ForType],entry.MaxAmount)
        end
        if next(limits) then state="reported" end
    end
    if not active(seat,turn) or not eligible(seat)
        or met~=(eligible(other) and diplomacy:HasMet(other)==true) then return nil,"changed" end
    return {seat=seat,turn=turn,own=own,limits=limits,status=state,relation=relation}
end

local function observe(seat,turn,previous)
    local ok,result,why=pcall(visible,seat,turn)
    if not ok then return nil,"report_error" end
    if not result then return nil,why end
    result.changes={}
    if previous and previous.seat==seat and previous.turn+1==turn and previous.status=="reported" then
        for name,n in pairs(result.limits) do
            local prior=previous.limits[name]
            if prior then result.changes[name]=n-prior end
        end
    end
    return result
end
local function values(rows)
    local out={}
    for name,n in pairs(rows) do out[#out+1]=name.."="..n end
    table.sort(out)
    return #out==0 and "-" or table.concat(out,",")
end

local function sample(seat,turn,history)
    local last=history.last
    local result,why=observe(seat,turn,last)
    if result and last and last.turn==turn and last.seat==seat then return last end
    history.last=result
    if not result then
        print(table.concat({"Resource56",turn,seat,"unknown",why,"-","-","-"},"|"))
        return
    end
    print(table.concat({"Resource56",turn,seat,result.relation,result.status,
        values(result.own),values(result.limits),values(result.changes)},"|"))
    return result
end
return observe,sample
