-- Installed is not the same as active. Read IDs only, never subscription or account data.
local function identity(row)
    if type(row)~="table" or type(row.Id)~="string" or #row.Id==0 then return nil end
    return string.lower(row.Id)
end

return function()
    if not Modding or not Modding.IsModActive or not Modding.GetActiveMods or not Modding.GetInstalledMods
        or not GameConfiguration.GetRuleSet then return "mod_api" end
    if GameConfiguration.GetRuleSet()~="RULESET_EXPANSION_2" or Modding.IsModActive(xp2)~=true then
        return "ruleset"
    end
    local mods=Modding.GetActiveMods()
    if type(mods)~="table" then return "mod_api" end
    local active,other={},{}
    for i,row in pairs(mods) do
        local uid=identity(row)
        if not uid or type(i)~="number" then return "mod_entry" end
        if active[uid] then return "mod_duplicate" end
        active[uid]=true
        if uid~=xp2 and uid~=pair and not requiredMods[uid] then other[uid]=true end
    end
    if not active[xp2] or not active[pair] then return "mod_context" end
    for uid,key in pairs(requiredMods) do
        if not active[uid] then return "mod_missing_"..key end
    end
    if next(other) then
        local installed=Modding.GetInstalledMods()
        if type(installed)~="table" then return "mod_api" end
        local official={}
        for _,row in ipairs(installed) do
            local uid=identity(row)
            if other[uid] then
                if official[uid] or row.Official~=true then return "mod_extra" end
                official[uid]=true
            end
        end
        for uid in pairs(other) do if not official[uid] then return "mod_unknown" end end
    end
end
