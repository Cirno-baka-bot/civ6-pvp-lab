-- Protocol fixture only. No simulation of yields, turns-to-completion or combat.
local body,change=arg[1],arg[2]
local function k(v) return function() return v end end
local function rows(t)
    return setmetatable(t,{__call=function()
        local i=0
        return function() i=i+1; return t[i] end
    end})
end
local techs,civics,te,ce=rows({}),rows({}),rows({}),rows({})
for s in io.lines(arg[3]) do
    local isTech=s:sub(1,4)=="TECH"
    local table0=isTech and techs or civics
    local child,parent=s:match("^([A-Z0-9_]+)>([A-Z0-9_]+)$")
    if child then
        if isTech then te[#te+1]={Technology=child,PrereqTech=parent}
        else ce[#ce+1]={Civic=child,PrereqCivic=parent} end
        table0[child].locked=true
    else
        local i=#table0+1
        table0[i]={TechnologyType=s,CivicType=s,Hash=300+i,Index=i}
        table0[s]=table0[i]
    end
end
local units=rows({{UnitType="UNIT_SETTLER",Hash=11,Index=1},
                  {UnitType="UNIT_WARRIOR",Hash=12,Index=2,Domain="DOMAIN_LAND",FormationClass="FORMATION_CLASS_LAND_COMBAT"}})
units[11],units[12],units.UNIT_SWORDSMAN=units[1],units[2],{Combat=36}
GameInfo={GameSpeeds={[0]={GameSpeedType="GAMESPEED_ONLINE"}},Units=units,Buildings=rows({}),Districts=rows({}),
    Technologies=techs,Civics=civics,TechnologyPrereqs=te,CivicPrereqs=ce,
    UnitOperations={UNITOPERATION_SKIP_TURN={Hash=4}},
    Moments={MOMENT_PLAYER_MET_ALL_MAJORS={EraScore=15},MOMENT_PLAYER_MET_ALL_MAJORS_FIRST_IN_WORLD={EraScore=15}},
    ModifierArguments=rows({{Name="Amount",ModifierId="TRAIT_EXTRALIGHTCAVALRY",Value="0"},
                           {Name="Amount",ModifierId="TRAIT_EXTRASAKAHORSEARCHER",Value="0"}})}
local current,turn,mode,tick,log,state,orderCount,ends,dialog,opens,busy
local function contact()
    return mode:sub(1,6)=="fight_" and current==0 and turn==1 and not state[0].resolved
end
local function event()
    local callback
    return setmetatable({Add=function(fn) callback=fn end,Remove=function(fn) assert(fn==callback);callback=nil end},
        {__call=function(_,...) if callback then callback(...) end end})
end
Game={GetLocalPlayer=function() return current end, GetCurrentGameTurn=function() return turn end}
GameConfiguration={IsHotseat=k(true),IsNetworkMultiplayer=function() return mode=="online" end,
    IsSavedGame=function() return mode=="saved" end,
    IsWorldBuilderEditor=function() return mode=="editor" end,
    IsPlayByCloud=k(false),GetStartTurn=k(1),GetGameSpeedType=k(0),GetValue=k(841729),GetHumanPlayerIDs=k({0,1})}
MapConfiguration={GetValue=function() if mode=="seed" then return 4 end return 381629 end}
PlayerManager={GetAliveMajorIDs=k({0,1})}
local bundle=assert(io.open(body,"r"))
local packed=bundle:read("*a")
HasSessionCheck=packed:find("local checkSession=(function()",1,true)~=nil
HasFinishedCivicCheck=packed:find("FinishedCivic|",1,true)~=nil
HasFinishedTechCheck=packed:find("FinishedTech|",1,true)~=nil
HasDuel=packed:find("local duel=(function()",1,true)~=nil
HasPvpMap=packed:find('"DWPangaea.lua"',1,true)~=nil
bundle:close()
if HasDuel then
    local values={GAME_SYNC_RANDOM_SEED=841729,RULESET="RULESET_EXPANSION_2",TURN_TIMER_TYPE=103,GAME_SPEED_TYPE=102,
        MPT_TIMER_MODE="MPT_TIMER_MODE_OFF",GAME_REALISM=0,SpawnRecalculation=true,
        TPT_NO_MAKE_PEACE="NO_MAKE_PEACE",SETTINGS_DIPLOMATIC_DEAL="SETTINGS_DEAL_CUSTOM"}
    DB={MakeHash=function(key) return ({MAPSIZE_DUEL=101,GAMESPEED_ONLINE=102,TURNTIMER_NONE=103})[key] end}
    GlobalParameters=setmetatable({CITY_MIN_RANGE=3},{__index=function(_,name)
        if name=="DIPLOMACY_WAR_MIN_TURNS" then return mode=="peace" and 10 or 9000 end
    end})
    GameConfiguration.GetValue=function(key)
        if key:match("^TPT_NO_TRADING_") then
            return key~="TPT_NO_TRADING_LUXURIES" or not (mode=="trade" or mode=="drift" and not dialog)
        end
        return values[key]
    end
    MapConfiguration.GetValue=function(key)
        if key=="MAP_SCRIPT" then return mode=="world" and "Continents.lua" or HasPvpMap and "DWPangaea.lua" or "Pangaea.lua" end
        if key=="start" or key=="resources" then return 2 end
        if key=="MAP_SIZE" then return 101 end
        if key=="RANDOM_SEED" then return mode=="seed" and 4 or 381629 end
    end
    function Game:GetProperty(key)
        if key=="BBS_RESPAWN" then return mode~="fallback" end
        if key=="BBS_SAFE_MODE" then return mode=="safe" end
        if key=="BBS_DISTANCE_ERROR" and mode=="distance" then return "remap" end
    end
end
local expectedMods={
    "E1111DD3-3E59-4C42-8CBB-FB03C10AAB39","58f3abf8-8074-44d9-bae2-bd1bab701843",
    "3cfbc742-30f5-480f-a938-e7b71f160d4e","5ae72daa-fffe-4c91-b76e-fbe5777946ff",
    "00000000-2514-424e-bc67-95b3a5e3e208","cd46543f-c104-4203-9246-d5714386a4e0",
    "4873eb62-8ccc-4574-b784-dda455e74e68","e27e0379-b5ba-4460-9f54-765b00cab155"}
GameConfiguration.GetRuleSet=function()
    if mode=="mod_ruleset" then return "RULESET_STANDARD" end
    return "RULESET_EXPANSION_2"
end
Modding={IsModActive=function(id) return id==expectedMods[7] and mode~="mod_xp" end,
    GetActiveMods=function()
        if mode=="mod_api" then return end
        local list={{Id="official"}}
        for i=#expectedMods,1,-1 do
            if mode~="mod_remove_"..i and not (mode=="mod_changed" and not dialog and i==5) then
                list[#list+1]={Id=expectedMods[i]}
            end
        end
        if mode=="mod_duplicate" then list[#list+1]={Id=expectedMods[1]:lower()} end
        if mode=="mod_malformed" then list[#list+1]={Name="bad"} end
        if mode=="mod_unknown" then list[#list+1]={Id="unknown"} end
        if mode=="mod_extra" then list[#list+1]={Id="community"} end
        return list
    end,
    GetInstalledMods=k({{Id="official",Official=true},{Id="community",Official=false}})}
UserConfiguration={IsAutoEndTurn=function() return mode=="auto" end}
ContextPtr={SetUpdate=function(_,fn) tick=fn end,ClearUpdate=function() tick=nil end,IsHidden=function() return not dialog end}
local controllerHidden=true
function ContextPtr:SetHide(value) controllerHidden=value end
local dialogTicks=0
Controls={PopupAlphaIn={IsHidden=function() return mode=="premature" or mode=="delayed" and dialogTicks<4 end},
          PasswordStack={IsHidden=function() return mode~="password" end},
          OkButton={IsHidden=k(false),IsDisabled=k(false)}}
local native=arg[4]=="strategy" and io.read("*a") or ""
if arg[7] and arg[7]:match("test_upgrade%.lua$") then
    UpgradeSource,native=native:gsub("\r\n","\n"),""
    UpgradeEvent=event
    UpgradeTrace=packed:find("UpgradeCheck|",1,true)~=nil
    StrictUpgradeID=packed:find("if a.event and a.added and a.event~=id",1,true)~=nil
end
if arg[7] and arg[7]:match("test_veteran%.lua$") then
    VeteranSource,native=native,""
end
if arg[7] and arg[7]:match("test_settler%.lua$") and native:match("^feature") then
    FoundProbe,native=native,""
end
if arg[7] and arg[7]:match("test_clash%.lua$") and native=="partial" then
    PartialContact,native=true,""
end
if arg[7] and arg[7]:match("test_people%.lua$") then
    PeopleSource,native=native:gsub("\r\n","\n"),""
end
if arg[7] and arg[7]:match("test_counsel%.lua$") then
    CounselSource,native=native:gsub("\r\n","\n"),""
end
if arg[7] and arg[7]:match("test_governor%.lua$") then
    GovernorSource,native=native:gsub("\r\n","\n"),""
end
if arg[7] and arg[7]:match("test_idle%.lua$") then
    IdleSource,native=native,""
end
if arg[7] and arg[7]:match("test_government%.lua$") then
    GovernmentSource,native=native:gsub("\r\n","\n"),""
end
local popup,changeSource=nil,nil
if arg[7] and #native>0 then
    native=native:gsub("\r\n","\n")
    local menu,rest=native:match("^(.-)\n%-%-CHECK_FIRST%-%-\n(.*)$")
    if menu then
        assert(HasDuel and arg[8]=="border")
        local fault,source=menu:match("^([a-z]+)\n(.*)$")
        assert(fault and source)
        FirstMenu=assert(loadfile(arg[#arg-2]))({source=source})
        local config=FirstMenu.game
        assert(FirstMenu.ready() and FirstMenu.session())
        for _,name in ipairs({"GetValue","GetHumanPlayerIDs","IsHotseat","IsNetworkMultiplayer",
                              "IsPlayByCloud","IsWorldBuilderEditor","IsSavedGame"}) do
            GameConfiguration[name]=config[name]
        end
        MapConfiguration=FirstMenu.world
        DB.MakeHash=FirstMenu.hash
        GameInfo.GameSpeeds[DB.MakeHash("GAMESPEED_ONLINE")]=GameInfo.GameSpeeds[0]
        GameConfiguration.GetGameSpeedType=function() return config.GetValue("GAME_SPEED_TYPE") end
        GameConfiguration.GetRuleSet=function() return config.GetValue("RULESET") end
        if fault=="trade" then
            FirstMenu.options.TPT_NO_TRADING_LUXURIES=false
            FirstMenu.expected="|duel_TPT_NO_TRADING_LUXURIES"
        elseif fault=="victory" then
            FirstMenu.options.VICTORY_DIPLOMATIC=true
            FirstMenu.expected="|duel_VICTORY_DIPLOMATIC"
        elseif fault=="seat" then
            GameConfiguration.GetHumanPlayerIDs=k({0})
            FirstMenu.expected="|overlap"
        elseif fault=="absent" or fault=="invalid" then
            FirstMenu.range=fault
        else assert(fault=="clean") end
        native=rest
    end
    local separator="\n--CHECK_HANDOFF--\n"
    local a,b=native:find(separator,1,true)
    if a then
        native,changeSource=native:sub(1,a-1),native:sub(b+1)
        local shared,launch=changeSource:match("^(.-)\n%-%-CHECK_LAUNCH%-%-\n(.*)$")
        if launch then
            changeSource=shared
            NativeLaunch=dofile(arg[#arg-1])
            LaunchSource=launch
        end
        NativeHandoff=dofile(arg[#arg])
        if arg[8]~="border" then arg[8]=nil end
    end
    local marker="\n%-%-CHECK_CHOOSER%-%-\n"
    local base,mod
    native,base,mod=native:match("^(.-)"..marker.."(.-)"..marker.."(.*)$")
    assert(native and base and mod)
    PantheonChecks={base,mod}
end
function include(name)
    if name=="TechAndCivicUnlockables" then
        if #native>0 then
            local env={Players=Players,PlayerConfigurations=PlayerConfigurations,GameInfo=GameInfo,
                table=table,ipairs=ipairs,pairs=pairs,type=type,select=select,unpack=table.unpack}
            env.include=function(which,all) assert(which=="TechAndCivicUnlockables_" and all) end
            assert(load(native,"installed unlock filter","t",env))()
            GetFilteredUnlockableItems=env.GetFilteredUnlockableItems
        elseif arg[4]~="strategy" then
            GetFilteredUnlockableItems=function() return {} end
        end
        return
    end
    assert(name=="PlayerChange.lua")
    function OnKeyUp_Return()
        assert(mode~="password" and dialog)
        opens=opens+1
        dialog=false
        if mode~="no_close" then LuaEvents.PlayerChange_Close(current) end
    end
end
local function own(id)
    assert(current==id and not dialog,"private seat access")
    return state[id]
end
local function unit(id,kind)
    return {GetOwner=k(id),GetUnitType=k(kind),GetID=k(40+kind),IsEmbarked=k(false),IsDelayedDeath=k(false),
        GetComponentID=k(42),GetMovesRemaining=function() return own(id).moves end,
        GetCombat=k(20),GetMaxDamage=k(100),GetRangedCombat=k(0),GetBombardCombat=k(0),
        GetDamage=function() return mode=="fight_choice" and 68 or 0 end,
        GetAttacksRemaining=function() return own(id).resolved and 0 or 1 end,
        IsReadyToMove=function() return own(id).moves>0 end,HasMovedIntoZOC=k(false),
        GetX=function() return kind==1 and id*100 or own(id).x end,GetY=k(0)}
end
local function members(list) return {Members=function() return ipairs(list) end} end
local function player(id)
    local settler,army=unit(id,1),unit(id,2)
    local t={HasTech=k(false),GetResearchQueue=k({}),GetResearchProgress=k(0),GetResearchCost=k(30),GetScienceYield=k(1),
        CanResearch=function(_,i) return not techs[i].locked end,GetResearchingTech=function() return own(id).tech end}
    local c={HasCivic=k(false),GetCivicQueue=k({}),GetCulturalProgress=k(0),GetCultureCost=k(30),GetCultureYield=k(1),
        GetCurrentGovernment=k(-1),GetNumPolicySlots=k(0),CanChangeGovernmentAtAll=k(false),
        CanProgress=function(_,i) return not civics[i].locked end,GetProgressingCivic=function() return own(id).civic end}
    local q={GetSize=function() return own(id).build==0 and 0 or 1 end,
        GetCurrentProductionTypeHash=function() return own(id).build end,
        GetUnitProgress=k(0),GetUnitCost=k(40),GetTurnsLeft=k(4),CanProduce=function(_,params) return params.UnitType==12 end}
    local city={GetID=k(11+id),GetOwner=k(id),GetX=k(id*100),GetY=k(0),GetBuildQueue=k(q),GetPopulation=k(1),GetYield=k(2)}
    local p={IsHuman=k(true),IsAlive=k(true),IsTurnActiveComplete=function()
        return not LabPaused or not dialog
    end,CanUnreadyTurn=k(false),
             IsTurnActive=function() return id==current or mode=="overlap" end}
    function p:GetDiplomacy() own(id);return {IsAtWarWith=contact} end
    function p:GetTechs() own(id);return t end
    function p:GetCulture() own(id);return c end
    function p:GetGovernors()
        own(id)
        return {GetGovernorPoints=k(0),GetGovernorPointsSpent=k(0),GetGovernorList=function() return false,{} end}
    end
    function p:GetCities() return members(own(id).city and {city} or {}) end
    function p:GetUnits()
        local list=members(own(id).city and {army} or {settler,army})
        list.GetFirstReadyUnit=function() if own(id).moves>0 then return army end end
        return list
    end
    return p,army
end
local armies={}
Players={}
for i=0,1 do Players[i],armies[i]=player(i) end
PlayersVisibility={}
for i=0,1 do
    PlayersVisibility[i]={IsVisible=function(_,x) return x~=own(i).x+2 end,
        IsRevealed=function(_,x) return x<own(i).x+2 end,
        IsUnitVisible=function(_,u) return u.visible==true and mode~="fight_hidden" end}
end
DirectionTypes={NUM_DIRECTION_TYPES=6}
Map={GetAdjacentPlot=function(x,y,d)
    if d>1 then return nil end
    local n=x+1+d
    return {GetX=k(n),GetY=k(y),GetIndex=k(n),IsWater=k(false),IsImpassable=k(false),GetDistrictType=k(-1),
            GetOwner=function() assert(n~=own(current).x+2);return -1 end}
end}
MapLayers={ANY=1}
Map.GetPlotByIndex=function(id) return {GetX=k(id),GetY=k(0),GetDistrictType=k(-1)} end
Map.GetPlotDistance=function(x,_,xx,y) return math.abs(xx-x) end
local target={visible=true,GetID=k(91),GetComponentID=k(91),GetOwner=k(1),GetUnitType=k(2),
    GetCombat=k(20),GetMaxDamage=k(100),IsEmbarked=k(false),IsDelayedDeath=k(false),
    GetDamage=function()
        if mode=="fight_choice" then return state[0].resolved and 99 or 74 end
        return state[0].resolved and 30 or 0
    end}
local alternate=setmetatable({GetID=k(92),GetComponentID=k(92),GetDamage=k(70)},{__index=target})
Units={GetUnitsInPlotLayerID=function(x)
    assert(x~=own(current).x+2)
    if mode=="fight_choice" and x==2 then return {alternate} end
    if x==4 and current==0 and turn==1 and mode:sub(1,6)=="fight_"
        and not (mode=="fight_advance" and state[0].resolved) then return {target} end
    if mode=="hidden" then return {{GetOwner=function() error("hidden read") end}} end
    return {}
end}
CombatManager={IsAttackChangeWarState=function() if mode=="war" then return {1} end return {} end}
CombatTypes={MELEE=1}
CombatResultParameters={COMBAT_TYPE=1,ATTACKER=2,DEFENDER=3,COMBAT_STRENGTH=1,STRENGTH_MODIFIER=2,DAMAGE_TO=3}
CombatManager.SimulateAttackVersus=function(a,b)
    if mode=="fight_choice" then
        assert(a==42 and (b==91 or b==92) and contact())
        return {1,{20,0,30},{20,0,b==91 and 26 or 30}}
    end
    assert(a==42 and b==91 and mode~="fight_hidden" and contact())
    return {1,{20,0,30},{20,0,mode=="fight_bad" and 29 or 30}}
end
UnitOperationTypes={FOUND_CITY=1,MOVE_TO=2,PARAM_X=3,PARAM_Y=4,PARAM_MODIFIERS=5}
UnitOperationMoveModifiers={NONE=0,ATTACK=1}
OperationResultsTypes={ALL=1,NO_TARGETS=2}
MilitaryFormationTypes={STANDARD_MILITARY_FORMATION=9}
YieldTypes={PRODUCTION=4}
local function order()
    assert(not busy and not dialog)
    orderCount=orderCount+1
    busy=true
    return own(current)
end
UnitManager={
    GetReachableTargets=function() return mode=="fight_choice" and {2,4} or {4} end,
    GetUnit=function(id,num) assert(current==id and num==42); return armies[id] end,
    GetReachableMovement=function(u)
        if turn==3 then return {} end
        return {u:GetX()+1,u:GetX()+2}
    end,
    CanStartOperation=function(u,op) assert(u:GetOwner()==current);return true,{} end,
    RequestOperation=function(u,op,args)
        assert(current==u:GetOwner())
        local s=order()
        if op==1 then assert(not s.city);s.city=true
        elseif op==2 and args[5]==1 then
            assert(args[3]==4 and args[4]==0 and contact() and mode~="fight_hidden")
            if mode=="fight_lost" then return end
            s.resolved=true
            s.moves=0
            if mode=="fight_advance" then s.x=4 end
        elseif op==2 then
            assert(args[3]==s.x+1 and args[4]==0 and args[5]==0 and mode~="war")
            if mode=="lost" then return end
            if mode=="seat_change" then current=1;return end
            s.x=s.x+(mode=="wrong_tile" and 3 or 1)
            s.moves=s.moves-1
        elseif op==4 then s.moves=0
        else error("unknown order") end
    end}
PlayerOperations={RESEARCH=2,PROGRESS_CIVIC=3,PARAM_TECH_TYPE=4,PARAM_CIVIC_TYPE=5,
                  PARAM_INSERT_MODE=6,VALUE_EXCLUSIVE=7}
CityOperationTypes={BUILD=4,PARAM_UNIT_TYPE=5,PARAM_INSERT_MODE=6,VALUE_APPEND=8}
CityManager={RequestOperation=function(city,op,args)
    assert(city:GetOwner()==current and op==4 and args[5]==12 and args[6]==8)
    local s=order()
    assert(s.build==0);s.build=12
end}
ActionTypes={ACTION_ENDTURN=7}
EndTurnBlockingTypes={NO_ENDTURN_BLOCKING=0}
NotificationManager={GetFirstEndTurnBlocking=function() return mode=="blocked" and 1 or 0 end}
UI={IsGameCoreBusy=function() return busy end,IsProcessingMessages=k(false),CanEndTurn=k(true),HasSentTurnComplete=k(false),
    RequestPlayerOperation=function(id,op,args)
        assert(current==id and args[6]==7)
        local s=order()
        if op==2 then assert(s.tech==-1); s.tech=args[4]-300
        elseif op==3 then assert(s.civic==-1); s.civic=args[5]-300
        else error("unexpected player order") end
    end,
    RequestAction=function(op,extra)
        assert(op==7 and extra==nil and mode~="blocked" and not dialog)
        local s=own(current)
        assert(s.moves==0 and s.city and s.tech>=0 and s.civic>=0 and s.build>0)
        ends=ends+1
        if mode=="no_pass" then return end
        if popup then popup.leave() end
        if current==1 then turn=turn+1 end
        current=1-current
        if mode=="jump" then turn=turn+2 end
        dialog=true
        dialogTicks=0
        state[current].moves=2
        if turn==5 then state[current].build=0 end
        if turn==6 then state[current].tech=-1 end
    end}
local output=print
print=function(record) log[#log+1]=record end
local function injectCongress()
    local oldAction,oldOp,hash=UI.RequestAction,UI.RequestPlayerOperation,DB.MakeHash
    local phase,votes,submits=0,0,0
    Game.GetCurrentTurnSegment=function() return phase end
    GameConfiguration.IsPaused=function() return dialog end
    DB.MakeHash=function(key)
        return ({TURNSEG_WORLDCONGRESS_1=1,TURNSEG_WORLDCONGRESS_2=2})[key] or hash(key)
    end
    Game.GetWorldCongress=k({GetResolutions=k({[0]={Type=1,PossibleTargets={"X"}}}),
        GetVotesandFavorCost=k({[0]=0,MaxVotes=1}),GetProposals=k({Proposals={}})})
    GameInfo.Resolutions={[1]={Hash=12}}
    local ops=PlayerOperations
    ops.WORLD_CONGRESS_RESOLUTION_VOTE,ops.WORLD_CONGRESS_SUBMIT_TURN=701,702
    ops.PARAM_RESOLUTION_TYPE,ops.PARAM_WORLD_CONGRESS_VOTES=31,32
    ops.PARAM_RESOLUTION_OPTION,ops.PARAM_RESOLUTION_SELECTION=33,34
    UI.RequestPlayerOperation=function(id,op,args)
        if phase==0 then return oldOp(id,op,args) end
        assert(turn==61 and id==current and not dialog)
        if op==701 then
            assert(phase==1 and votes==id and args[31]==12 and args[32]==1 and args[34]==0)
            votes=votes+1
        else
            assert(op==702 and submits==(phase-1)*2+id)
            submits=submits+1
        end
    end
    UI.RequestAction=function(op,...)
        if phase==0 then
            local start=turn==61 and current==1
            oldAction(op,...)
            if start then turn,phase=61,1 end
        else
            assert(not dialog and op==7 and submits==(phase-1)*2+current+1)
            popup.leave()
            if current==1 then phase=phase+1 end
            current,dialog,dialogTicks=1-current,true,0
            if phase==3 then phase,turn=0,62 end
        end
    end
    return function()
        assert(votes==2 and submits==4 and opens==304)
        UI.RequestAction,UI.RequestPlayerOperation,DB.MakeHash=oldAction,oldOp,hash
        Game.GetCurrentTurnSegment,Game.GetWorldCongress,GameConfiguration.IsPaused=nil,nil,nil
    end
end
local function run(which,suffix,count)
    current,turn,mode,tick,log,state,orderCount,ends,dialog,opens,busy=0,1,which,nil,{}, {},0,0,true,0,false
    dialogTicks=0
    LuaEvents={PvpLabPair_Start=event(),PvpLabPair_Opening=event(),PlayerChange_Close=event()}
    for i=0,1 do state[i]={city=false,x=i*100+3,moves=2,tech=-1,civic=-1,build=0} end
    popup=nil
    if which=="native" or which:match("^native_") then
        popup=NativeHandoff(changeSource,change,LuaEvents,event,which=="native_locked",function()
            assert(dialog)
            opens=opens+1
            dialog=false
        end,which)
    else dofile(change) end
    controllerHidden=true
    local check=which=="native_congress" and injectCongress()
    dofile(body)
    if LabPaused and tick then assert(not controllerHidden,"controller remained hidden") end
    for i=1,(arg[7] and 14405 or 2401) do
        if dialog then dialogTicks=dialogTicks+1 end
        if mode=="premature" and i==2 then LuaEvents.PlayerChange_Close(current) end
        if popup and dialog then popup.update(dialogTicks) end
        if tick and (arg[4]=="campaign" or arg[4]=="support" or arg[4]=="strategy") then CampaignTestTick() end
        if tick then tick(mode=="fast_poll" and 0.03 or mode=="clock_limit" and 3 or popup and 0.25 or arg[7] and 0.75 or 0.25) end
        if not tick then break end
        busy=false
    end
    local result=table.concat(log,"\n")
    local correct=mode=="clock_limit" and ends>20 and ends<300 or ends==count
    assert(not tick and correct and (suffix and result:sub(-#suffix)==suffix or not suffix and #log==0),
           which.." / "..ends.." / "..result:sub(-300))
    if mode=="lost" then assert(orderCount==5) end
    if mode=="no_close" or mode=="password" then assert(orderCount==0) end
    if mode:match("^mod_") then
        assert(orderCount==0 and opens==(mode=="mod_changed" and 1 or 0))
    end
    if mode=="ok" then assert(opens==count and count==20) end
    if mode=="native" then
        if FirstMenu and FirstMenu.expected then assert(count==0 and opens==0 and orderCount==0)
        else assert(opens==count and count==(FirstMenu and 22 or 300)) end
    end
    if mode=="native_locked" then assert(opens==0 and orderCount==0) end
    if check then check() end
    if mode=="native_manual" or mode=="native_stalled" then
        assert(opens==0 and orderCount==0 and dialogTicks<=481)
    end
    if mode=="premature" or mode=="saved" or mode=="editor" then assert(opens==0 and orderCount==0) end
    return result
end
if arg[4]=="campaign" or arg[4]=="support" or arg[4]=="strategy" then
    local check=dofile(arg[5])
    output(check(run,own,order,unit,k,members,function() return mode end,event))
    return
end
local full=run("ok","|complete",20)
assert(run("delayed","|complete",20)==full and opens==20)
run("premature","|timeout",0)
run("saved",nil,0)
run("editor",nil,0)
assert(run("hidden","|complete",20)==full)
assert(run("fight_hidden","|complete",20)==full)
local combat=run("fight_damage","|complete",20)
assert(combat:find("|effect|damage",1,true))
local choice=run("fight_choice","|complete",20)
assert(choice:find("|preview|42|91|",1,true) and choice:find("|sent|melee|42,3,0,4,0",1,true))
assert(run("fight_advance","|complete",20):find("|effect|advanced",1,true))
run("fight_bad","|preview_preview",0)
run("fight_lost","|timeout",0)
assert(not run("war","|complete",20):find("|sent|move|",1,true))
run("online",nil,0);run("seed",nil,0);run("password","|timeout",0)
run("overlap","|overlap",0);run("no_close","|timeout",0);run("auto","|rules",0)
run("lost","|timeout",0);run("wrong_tile","|mismatch",0);run("blocked","|blocker",0)
run("seat_change","|seat",0);run("no_pass","|timeout",1);run("jump","|sequence",1)
if arg[4]=="ranged" or arg[4]=="empire" or arg[4]=="cards" or arg[4]=="joint" or arg[4]=="builder" or arg[4]=="district" then
    local check=dofile(arg[5])
    output(check(run,own,order,unit,k,members,function() return mode end))
else
    output(arg[4]=="combat" and choice or full)
end
