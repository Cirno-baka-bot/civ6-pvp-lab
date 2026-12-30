-- This optional build is used only in the dedicated test guest.
local g=GameConfiguration
local function fresh()
    return g.IsHotseat()==true and g.IsNetworkMultiplayer()==false and g.IsPlayByCloud()==false
        and g.IsSavedGame()==false and g.IsWorldBuilderEditor()==false
        and g.GetGameState()==GameStateTypes.GAMESTATE_PREGAME
end
local function seats()
    local players={}
    for _,id in ipairs(g.GetParticipatingPlayerIDs()) do
        local cfg=PlayerConfigurations[id]
        if cfg:GetCivilizationLevelTypeID()==CivilizationLevelTypes.CIVILIZATION_LEVEL_FULL_CIV then
            if (id~=0 and id~=1) or players[id] then return end
            players[id]=cfg
        end
    end
    if not players[0] or not players[1] then return end
    local a,b=players[0]:GetTeam(),players[1]:GetTeam()
    if a==nil or b==nil or (a==b and a~=TeamTypes.NO_TEAM) then return end
    return players
end
local function humans()
    local ids=g.GetHumanPlayerIDs()
    local slots=seats()
    return slots and #ids==2 and ((ids[1]==0 and ids[2]==1) or (ids[1]==1 and ids[2]==0))
        and slots[0]:GetSlotStatus()==SlotStatus.SS_TAKEN and slots[1]:GetSlotStatus()==SlotStatus.SS_TAKEN
end
local function status(message)
    print("DUEL1|"..message)
end
