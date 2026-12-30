-- Both isolated trials share the same UI checks, order submission and readback.
local pending,cityID,log,finish
local function privateTrial(turn)
    if trial.rounds and (not GameConfiguration.IsSavedGame or GameConfiguration.IsSavedGame()~=false
        or not GameConfiguration.IsWorldBuilderEditor or GameConfiguration.IsWorldBuilderEditor()~=false) then
        return false
    end
    return GameConfiguration.IsHotseat()==true and GameConfiguration.IsNetworkMultiplayer()==false
        and GameConfiguration.IsPlayByCloud()==false and Game.GetCurrentGameTurn()==(turn or trial.turn or GameConfiguration.GetStartTurn())
        and GameConfiguration.GetValue("GAME_SYNC_RANDOM_SEED")==trial.game
        and MapConfiguration.GetValue("RANDOM_SEED")==trial.map
        and GameInfo.GameSpeeds[GameConfiguration.GetGameSpeedType()].GameSpeedType=="GAMESPEED_ONLINE"
end
if not privateTrial() then return end
local function verified()
    if GameInfo.Units.UNIT_SWORDSMAN.Combat~=36
        or GameInfo.Moments.MOMENT_PLAYER_MET_ALL_MAJORS.EraScore~=15
        or GameInfo.Moments.MOMENT_PLAYER_MET_ALL_MAJORS_FIRST_IN_WORLD.EraScore~=15 then return false end
    local a,b=0,0
    for row in GameInfo.ModifierArguments() do
        if row.Name=="Amount" then
            if row.ModifierId=="TRAIT_EXTRALIGHTCAVALRY" then
                if tonumber(row.Value)~=0 then return false end
                a=a+1
            elseif row.ModifierId=="TRAIT_EXTRASAKAHORSEARCHER" then
                if tonumber(row.Value)~=0 then return false end
                b=b+1
            end
        end
    end
    local edges={}
    for r in GameInfo.TechnologyPrereqs() do edges[#edges+1]=r.Technology..">"..r.PrereqTech end
    for r in GameInfo.CivicPrereqs() do edges[#edges+1]=r.Civic..">"..r.PrereqCivic end
    table.sort(edges)
    return a==1 and b==1 and table.concat(edges,",")==trial.edges
end

local function gate(openingOnly,seat,turn)
    seat=seat or trial.seat
    if not privateTrial(turn) or Game.GetLocalPlayer()~=seat then return false end
    if UI.IsGameCoreBusy() or UI.IsProcessingMessages() then return false end
    local seats=GameConfiguration.GetHumanPlayerIDs()
    local majors=PlayerManager.GetAliveMajorIDs()
    if #seats~=2 or seats[1]==seats[2] or #majors~=2 or majors[1]==majors[2] then return false end
    if trial.campaign then
        if not ((seats[1]==0 and seats[2]==1) or (seats[1]==1 and seats[2]==0))
            or Players[0]:GetTeam()==Players[1]:GetTeam() or Game.GetWinningTeam()~=nil
            or Game.IsVictoryEnabled("VICTORY_TECHNOLOGY")~=true
            or Game.IsVictoryEnabled("VICTORY_CULTURE")~=true
            or Game.IsVictoryEnabled("VICTORY_CONQUEST")~=true
            or Game.IsVictoryEnabled("VICTORY_RELIGIOUS")~=false then return false end
    end
    if seat~=seats[1] and seat~=seats[2] then return false end
    for _,id in ipairs(seats) do
        if id~=majors[1] and id~=majors[2] then return false end
        local p=Players[id]
        if not p or not p:IsAlive() or not p:IsHuman() then return false end
        if p:IsTurnActive()~=(id==seat) then return false end
    end
    return openingOnly==true or Players[seat]:IsTurnActiveComplete()==true
end

local function singleCity(p)
    local result=nil
    for _,c in p:GetCities():Members() do
        if result or c:GetOwner()~=trial.seat then error("unexpected city") end
        result=c
    end
    return result
end

local function settler(p)
    local result=nil
    for _,u in p:GetUnits():Members() do
        if u:GetOwner()~=trial.seat then error("owner") end
        if GameInfo.Units[u:GetUnitType()].UnitType=="UNIT_SETTLER" then
            if result then error("multiple settlers") end
            result=u
        end
    end
    return result
end

local function stillEmpty(p,kind)
    if kind=="tech" then
        local t=p:GetTechs()
        return t:GetResearchingTech()==-1 and next(t:GetResearchQueue({}))==nil
    end
    local c=p:GetCulture()
    return c:GetProgressingCivic()==-1 and next(c:GetCivicQueue({}))==nil
end

-- A feature removal notice is not a failed operation. Only the verified MPT
-- trial may accept it, and only for the actual visible feature under this unit.
local function foundResult(u,extra)
    if extra==nil or type(extra)=="table" and next(extra)==nil then return true end
    if not trial.instantFound or type(extra)~="table" then return false end
    local key,value=next(extra)
    if key~=UnitOperationResults.FEATURE_TYPE or next(extra,key)~=nil
        or type(value)~="number" or value%1~=0 then return false end
    local x,y=u:GetX(),u:GetY()
    if PlayersVisibility[trial.seat]:IsVisible(x,y)~=true then return false end
    local tile=Map.GetPlot(x,y)
    local feature=GameInfo.Features[value]
    if not tile or not feature or type(feature.Index)~="number" or feature.Index<0
        or tile:GetFeatureType()~=feature.Index then return false end
    return true,feature.Index
end

local function plan(p,city,kind)
    if kind=="found" then
        local u=settler(p)
        if city or not u or u:GetMovesRemaining()<=0 or u:IsEmbarked() then return nil,"start" end
        local ok,extra=UnitManager.CanStartOperation(u,UnitOperationTypes.FOUND_CITY,nil,false,OperationResultsTypes.ALL)
        if ok~=true then return nil,"found_unconfirmed" end
        local accepted,feature=foundResult(u,extra)
        if not accepted then return nil,"found_unconfirmed" end
        return {key="UNIT_SETTLER",source=u,x=u:GetX(),y=u:GetY(),feature=feature}
    end
    if kind=="unit" then return decide.production(city) end
    if not stillEmpty(p,kind) then return nil,"preselected_"..kind end
    return decide.choose(policy[kind],p,kind=="tech")
end

local function send(p,city,kind,action)
    if kind~="found" and (type(action.hash)~="number" or action.hash==0) then
        return finish("refuse|hash")
    end
    if not gate() then return finish("refuse|changed") end
    if kind=="found" and trial.instantFound then
        local check=plan(p,city,kind)
        if not check or check.source:GetID()~=action.source:GetID() or check.x~=action.x
            or check.y~=action.y or check.feature~=action.feature then return finish("refuse|found_changed") end
        action.source=check.source
    elseif kind=="unit" then
        local q=city:GetBuildQueue()
        if q:GetSize()~=0 or q:GetCurrentProductionTypeHash()~=0 then return finish("refuse|occupied") end
    elseif action.recheck then
        if not action.recheck() then return finish("refuse|queue_changed") end
    elseif kind~="found" and not stillEmpty(p,kind) then
        return finish("refuse|queue_changed")
    end
    if not gate() then return finish("refuse|changed") end
    pending=action
    if action.intent then log("intent|"..action.intent) end
    log("sent|"..kind.."|"..action.key.."|"..(action.goal or "-"))
    if kind=="found" then
        UnitManager.RequestOperation(action.source,UnitOperationTypes.FOUND_CITY)
    elseif kind=="unit" then
        local k=CityOperationTypes
        CityManager.RequestOperation(city,k.BUILD,{[k.PARAM_UNIT_TYPE]=action.hash,
                                     [k.PARAM_INSERT_MODE]=k.VALUE_APPEND})
    else
        local k=PlayerOperations
        local tech=kind=="tech"
        UI.RequestPlayerOperation(trial.seat,tech and k.RESEARCH or k.PROGRESS_CIVIC,
            {[tech and k.PARAM_TECH_TYPE or k.PARAM_CIVIC_TYPE]=action.hash,[k.PARAM_INSERT_MODE]=k.VALUE_EXCLUSIVE})
    end
end

local function confirm(p,city,kind)
    if kind=="found" then
        if not city then return false end
        if city:GetX()~=pending.x or city:GetY()~=pending.y then return nil end
        if settler(p) then return false end
        cityID=city:GetID()
        return true
    end
    if kind=="unit" then
        local q=city:GetBuildQueue()
        if q:GetSize()==0 then return false end
        if q:GetSize()~=1 or q:GetCurrentProductionTypeHash()~=pending.hash then return nil end
        return true
    end
    local idx
    if kind=="tech" then idx=p:GetTechs():GetResearchingTech()
    else idx=p:GetCulture():GetProgressingCivic() end
    if idx==-1 or idx==pending.previous then return false end
    if idx~=pending.index then return nil end
    return true
end
