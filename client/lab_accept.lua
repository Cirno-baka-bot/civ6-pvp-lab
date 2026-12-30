-- Respond only to the native choice for a city verified at this handoff.
local function matches(c,id,pos)
    return c and pos and c:GetOwner()==trial.seat and c:GetID()==id
        and c:GetX()==pos.x and c:GetY()==pos.y and PlayersVisibility[trial.seat]:IsVisible(pos.x,pos.y)
end
local function request(p,view,joined,blocker)
    if not blocker or blocker~=EndTurnBlockingTypes.ENDTURN_BLOCKING_CONSIDER_DISLOYAL_CITY then return false end
    local function refuse() finish("refuse|rebel_choice");return true end
    if pending or not gate() or Game.GetLocalPlayer()~=trial.seat or p~=Players[trial.seat] then return refuse() end
    local city=p:GetCities():GetNextRebelledCity()
    if not city then return refuse() end
    local id=city:GetID()
    local pos=joined[id]
    local keep=CityDestroyDirectives.KEEP
    if not matches(city,id,pos) or not matches(view.byID[id],id,pos)
        or keep==nil or keep==CityDestroyDirectives.REJECT or keep==CityDestroyDirectives.RAZE
        or CityCommandTypes.DESTROY==nil then return refuse() end
    local args={[UnitOperationTypes.PARAM_FLAGS]=keep}
    if CityManager.CanStartCommand(city,CityCommandTypes.DESTROY,args)~=true or not gate()
        or args[UnitOperationTypes.PARAM_FLAGS]~=keep
        or NotificationManager.GetFirstEndTurnBlocking(trial.seat)~=blocker
        or not matches(p:GetCities():GetNextRebelledCity(),id,pos) then return refuse() end
    pending={kind="accept",city=id,key=table.concat({id,pos.x,pos.y},",")}
    log("sent|accept|"..pending.key.."|-")
    CityManager.RequestCommand(city,CityCommandTypes.DESTROY,args)
    return true
end
local function observe(p,view,joined)
    local id=pending.city
    if not matches(view.byID[id],id,joined[id]) then return nil end
    local nextCity=p:GetCities():GetNextRebelledCity()
    if nextCity then
        local other=nextCity:GetID()
        if not matches(nextCity,other,joined[other]) then return nil end
        if other==id then return false end
    elseif NotificationManager.GetFirstEndTurnBlocking(trial.seat)==
        EndTurnBlockingTypes.ENDTURN_BLOCKING_CONSIDER_DISLOYAL_CITY then return false end
    joined[id]=nil
    return true,"joined"
end
return {request=request,observe=observe}
