-- Shared by the two setup contexts and the local-seat controller.
local g,m=GameConfiguration,MapConfiguration
local categories={"GOLD","FAVOR","STRATEGICS","LUXURIES","CITIES","CAPTIVES","GREATWORKS","AGREEMENTS"}
local victories={{"VICTORY_TECHNOLOGY",true},{"VICTORY_CULTURE",true},{"VICTORY_CONQUEST",true},
    {"VICTORY_RELIGIOUS",false},{"VICTORY_DIPLOMATIC",false},{"VICTORY_SCORE",false}}
local settings={
    {"Ruleset","Game","RULESET","RULESET_EXPANSION_2"},
    {"Map","Map","MAP_SCRIPT","DWPangaea.lua"},
    {"MapSize","Map","MAP_SIZE","MAPSIZE_DUEL",true},
    {"StartPosition","Map","start",2},
    {"Realism","Game","GAME_REALISM",0},
    {"GameSpeeds","Game","GAME_SPEED_TYPE","GAMESPEED_ONLINE",true},
    {"TurnTimerType","Game","TURN_TIMER_TYPE","TURNTIMER_NONE",true},
    {"MPT_TIMER_MODE","Game","MPT_TIMER_MODE","MPT_TIMER_MODE_OFF"},
    {"SETTINGS_DIPLOMATIC_DEAL","Game","SETTINGS_DIPLOMATIC_DEAL","SETTINGS_DEAL_CUSTOM"},
    {"TPT_NO_MAKE_PEACE","Game","TPT_NO_MAKE_PEACE","NO_MAKE_PEACE"}}
for _,suffix in ipairs(categories) do
    local key="TPT_NO_TRADING_"..suffix
    settings[#settings+1]={key,"Game",key,true}
end
for _,row in ipairs(victories) do settings[#settings+1]={row[1],"Game",row[1],row[2]} end
settings[#settings+1]={"GameRandomSeed","Game","GAME_SYNC_RANDOM_SEED",trial.game}
settings[#settings+1]={"MapRandomSeed","Map","RANDOM_SEED",trial.map}

local function matches(row)
    local source=row[2]=="Game" and g or m
    local actual=source.GetValue(row[3])
    if row[5] then return actual==DB.MakeHash(row[4]) end
    if type(row[4])=="boolean" and row[1]:sub(1,8)=="VICTORY_" and type(actual)=="number" then
        return actual==(row[4] and 1 or 0)
    end
    return actual==row[4]
end

local function validate(inGame)
    for _,row in ipairs(settings) do
        if inGame and row[1]:sub(1,8)=="VICTORY_" then
            if Game.IsVictoryEnabled(row[1])~=row[4] then return row[1] end
        elseif not matches(row) then return row[1] end
    end
    -- Map-dependent defaults are populated by the menu after changing the script.
    if m.GetValue("resources")~=2 then return "resources" end
    if g.GetValue("SpawnRecalculation")~=true then return "SpawnRecalculation" end
    if inGame then
        if Game:GetProperty("BBS_RESPAWN")~=true then return "bbs_placement" end
        if Game:GetProperty("BBS_SAFE_MODE")~=false then return "bbs_balance" end
        if Game:GetProperty("BBS_DISTANCE_ERROR")~=nil then return "bbs_distance" end
        if not GlobalParameters or GlobalParameters.DIPLOMACY_WAR_MIN_TURNS~=9000 then return "peace_turns" end
        if not GameInfo.DiplomaticActions then return "peace_action" end
        for action in GameInfo.DiplomaticActions() do
            if action.DiplomaticActionType=="DIPLOACTION_PROPOSE_PEACE_DEAL" then return "peace_action" end
        end
    end
end
return {settings=settings,matches=matches,validate=validate}
