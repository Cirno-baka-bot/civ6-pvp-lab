-- One guest-only opening. At most four commands. Never end a turn or change seats.
local order={"found","tech","civic","unit"}
local phase=1
local observed={}
local bound,done,elapsed,period=false,false,0,0
log=function(value)
    print("OPEN1|"..trial.seat.."|"..value)
end
finish=function(reason)
    done=true
    ContextPtr:ClearUpdate()
    log(reason)
end

local function step()
    if not privateTrial() then return finish("refuse|trial") end
    if Game.GetLocalPlayer()~=trial.seat then
        if bound then return finish("refuse|seat") end
        return
    end
    if UI.IsGameCoreBusy() or UI.IsProcessingMessages() then return end
    if not bound then
        local p=Players[trial.seat]
        if not p or not p:IsTurnActive() or not p:IsTurnActiveComplete() then return end
    end
    if not gate() then return finish("refuse|inactive") end
    if not bound then
        if not verified() then return finish("refuse|rules") end
        bound=true
        log("start|"..Game.GetCurrentGameTurn())
    end
    local p=Players[trial.seat]
    local city=singleCity(p)
    if phase>1 and (not city or city:GetID()~=cityID) then return finish("refuse|city") end
    if (observed.tech and p:GetTechs():GetResearchingTech()~=observed.tech)
       or (observed.civic and p:GetCulture():GetProgressingCivic()~=observed.civic) then
        return finish("refuse|replaced")
    end
    local kind=order[phase]
    if pending then
        local ok=confirm(p,city,kind)
        if not gate() then return finish("refuse|changed") end
        if ok==nil then return finish("refuse|mismatch") end
        if ok then
            log("observed|"..kind.."|"..pending.key)
            observed[kind]=pending.index
            phase, pending=phase+1,nil
            if phase>#order then finish("complete") end
        end
        return
    end
    local action,why=plan(p,city,kind)
    if not action then return finish("refuse|"..why) end
    send(p,city,kind,action)
end
ContextPtr:SetUpdate(function(dt)
    if done then return end
    period,elapsed=period+dt,elapsed+dt
    if elapsed>60 then return finish("refuse|timeout") end
    if period<0.5 then return end
    period=0
    local ok=pcall(step)
    if not ok and not done then finish("refuse|api") end
end)
