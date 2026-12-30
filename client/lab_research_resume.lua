-- A saved hand precedes the next turn's yield and possible automatic queue advance.
return function(p,s)
    if Game.GetLocalPlayer()~=trial.seat or Players[trial.seat]~=p or not s.research then return false end
    local function verify(kind,tree,rows,active,has)
        local last=s.research[kind]
        if not last or not rows[last] then return false end
        if active~=-1 and (not rows[active] or has(tree,active)~=false) then return false end
        if last~=active and has(tree,last)~=true then return false end
        print(table.concat({"Study66",trial.turn,trial.seat,kind,last,active},"|"))
        return true
    end
    local t,c=p:GetTechs(),p:GetCulture()
    return verify("tech",t,GameInfo.Technologies,t:GetResearchingTech(),t.HasTech)
        and verify("civic",c,GameInfo.Civics,c:GetProgressingCivic(),c.HasCivic)
end
