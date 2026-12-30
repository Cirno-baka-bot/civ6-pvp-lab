-- Only at handoff, after gate(), before any orders and before choosing a replacement home.
local function admit(p,s)
    local seat=trial.seat
    if pending or Game.GetLocalPlayer()~=seat or p~=Players[seat] then return false end
    local ids,sites,added={},{},{}
    for _,city in p:GetCities():Members() do
        local id,x,y=city:GetID(),city:GetX(),city:GetY()
        local site=x..","..y
        if city:GetOwner()~=seat or ids[id] or sites[site] then return false end
        ids[id],sites[site]=true,true
        local old=s.known[id]
        if old then
            if old.x~=x or old.y~=y then return false end
        else
            if PlayersVisibility[seat]:IsVisible(x,y)~=true then return false end
            local current=CityManager.GetCityAt(x,y)
            if not current or current:GetOwner()~=seat or current:GetID()~=id
                or current:GetX()~=x or current:GetY()~=y then return false end
            added[#added+1]={id=id,x=x,y=y}
        end
    end
    for _,c in ipairs(added) do
        s.known[c.id]={x=c.x,y=c.y}
        for index,t in pairs(s.targets or {}) do
            if t.x==c.x and t.y==c.y then s.targets[index]=nil end
        end
        print(table.concat({"CityJoined",trial.turn,seat,c.id,c.x,c.y},"|"))
    end
    return true
end
return admit
