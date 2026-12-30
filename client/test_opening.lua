-- Fixture for an extracted guest zip, invoked from Python with a separate edge list.
local file=arg[1]
local function constant(x) return function() return x end end
local function rows(t)
    return setmetatable(t,{__call=function()
        local i=0
        return function() i=i+1; return t[i] end
    end})
end
local side=tonumber(arg[3])
local current,other=side,1-side
local scenario,tick,logs,calls,created,tech,civic,build,busy,hidden
local nodes,locked={},{}
local function node(name,domain)
    if nodes[name] then return end
    local i=#domain+1
    local row={Index=i,Hash=i+300,TechnologyType=name,CivicType=name}
    domain[i],domain[name],nodes[name]=row,row,true
end
local techs,civics,tedges,cedges=rows({}),rows({}),rows({}),rows({})
for line in io.lines(arg[2]) do
    if not line:find(">") then
        node(line,line:sub(1,4)=="TECH" and techs or civics)
    else
        local k,v=line:match("([A-Z0-9_]+)>([A-Z0-9_]+)")
        local t=k:sub(1,4)=="TECH"
        local d=t and techs or civics
        node(k,d); node(v,d)
        locked[k]=true
        if t then tedges[#tedges+1]={Technology=k,PrereqTech=v}
        else cedges[#cedges+1]={Civic=k,PrereqCivic=v} end
    end
end
GameInfo={GameSpeeds={[0]={GameSpeedType="GAMESPEED_ONLINE"}}, Technologies=techs,Civics=civics,
    TechnologyPrereqs=tedges,CivicPrereqs=cedges,
    Units=rows({{UnitType="UNIT_SETTLER",Hash=11},{UnitType="UNIT_WARRIOR",Hash=12},
                {UnitType="UNIT_SCOUT",Hash=13},{UnitType="UNIT_ARCHER",Hash=14,MustPurchase=true}}),
    Moments={MOMENT_PLAYER_MET_ALL_MAJORS={EraScore=15},MOMENT_PLAYER_MET_ALL_MAJORS_FIRST_IN_WORLD={EraScore=15}},
    ModifierArguments=rows({{Name="Amount",ModifierId="TRAIT_EXTRALIGHTCAVALRY",Value="0"},
                           {Name="Amount",ModifierId="TRAIT_EXTRASAKAHORSEARCHER",Value="0"}})}
GameInfo.Units.UNIT_SWORDSMAN={Combat=36}
GameConfiguration={IsHotseat=function() return scenario~="online" end,
    IsNetworkMultiplayer=function() return scenario=="network" end,IsPlayByCloud=constant(false),
    GetGameSpeedType=constant(0),GetStartTurn=constant(1),GetValue=constant(610129),
    GetHumanPlayerIDs=constant({0,1})}
MapConfiguration={GetValue=function() if scenario=="wrong_seed" then return 4 end return 810129 end}
Game={GetCurrentGameTurn=constant(1),GetLocalPlayer=function() return current end}
PlayerManager={GetAliveMajorIDs=constant({1,0})}
local setter={GetOwner=constant(side),GetMovesRemaining=constant(2),GetX=constant(8),GetY=constant(1),
    IsEmbarked=constant(false),GetUnitType=constant(1)}
local q={GetSize=function() return build==0 and 0 or 1 end,GetCurrentProductionTypeHash=function() return build end}
function q:CanProduce(args,list,detail)
    assert(args.UnitType~=14 and args.MilitaryFormationType==9)
    if list then return args.UnitType~=11 end
    assert(detail and args.UnitType~=11)
    return args.UnitType==12
end
local city={GetOwner=constant(side),GetID=constant(5),GetX=constant(8),GetY=constant(1),GetBuildQueue=constant(q)}
local t={HasTech=constant(false), GetResearchingTech=function() return tech end,
    CanResearch=function(_,i) return not locked[techs[i].TechnologyType] and scenario~="no_target" end,
    GetResearchQueue=function() return scenario=="queued" and {2} or {} end}
local c={HasCivic=constant(false),GetProgressingCivic=function() return civic end,
    CanProgress=function(_,i) return not locked[civics[i].CivicType] end,GetCivicQueue=constant({})}
local function collection(items) return {Members=function() return ipairs(items) end} end
local p={IsAlive=constant(true),IsHuman=constant(true),IsTurnActive=constant(true),
    IsTurnActiveComplete=constant(true),GetTechs=constant(t),GetCulture=constant(c)}
function p:GetCities() return collection(created and {city} or {}) end
function p:GetUnits() return collection(created and {} or {setter}) end
Players={[side]=p,[other]={IsAlive=constant(true),IsHuman=constant(true),
    IsTurnActive=function() return scenario=="overlap" end,
    GetUnits=function() error("opponent units forbidden: "..hidden) end}}
UnitOperationTypes={FOUND_CITY=1}
OperationResultsTypes={ALL=1}
MilitaryFormationTypes={STANDARD_MILITARY_FORMATION=9}
UnitManager={
    CanStartOperation=function(u,op)
        assert(u==setter and op==1)
        return scenario~="blocked",scenario=="dialog" and {1} or {}
    end,
    RequestOperation=function(u,op)
        calls=calls+1
        assert(u==setter and op==1 and calls==1)
        if scenario~="missing" then created=true end
        if scenario=="swap" then current=other end
        if scenario=="busy" then busy=true end
        if scenario=="autopick" then tech=1 end
    end}
PlayerOperations={RESEARCH=2,PROGRESS_CIVIC=3,PARAM_TECH_TYPE=4,PARAM_CIVIC_TYPE=5,
    PARAM_INSERT_MODE=6,VALUE_EXCLUSIVE=7}
UI={IsGameCoreBusy=function() return busy end,IsProcessingMessages=constant(false),
    RequestPlayerOperation=function(seat,op,args)
        calls=calls+1
        assert(seat==side and op==calls and args[6]==7)
        if op==2 then
            tech=args[4]-300
            assert(t:CanResearch(tech))
            if scenario=="different" then tech=tech+1 end
        elseif op==3 then
            civic=args[5]-300
            assert(c:CanProgress(civic))
            if scenario=="changed" then tech=-1 end
            if scenario=="occupied" then build=22 end
        else error("operation") end
    end}
CityOperationTypes={BUILD=4,PARAM_UNIT_TYPE=5,PARAM_INSERT_MODE=6,VALUE_APPEND=8}
CityManager={RequestOperation=function(c0,op,args)
    calls=calls+1
    assert(calls==4 and c0==city and op==4 and args[5]==12 and args[6]==8)
    build=args[5]
end}
ContextPtr={SetUpdate=function(_,f) tick=f end,ClearUpdate=function() tick=nil end}
local output=print
print=function(line) logs[#logs+1]=line end
local function run(which,n,final)
    current,scenario,tick,logs,calls,created,tech,civic,build,busy,hidden=side,which,nil,{},0,false,-1,-1,0,false,which
    GameInfo.Units.UNIT_SWORDSMAN.Combat=which=="wrong_mod" and 35 or 36
    dofile(file)
    for i=1,130 do if tick then tick(0.5) end end
    local record=table.concat(logs,"\n")
    assert(not tick and calls==n and (final and record:sub(-#final)==final or not final and #logs==0),
           which.." / "..calls.." / "..record)
    return record
end
local full=run("ok",4,"|complete")
assert(full==run("hidden_change",4,"|complete"))
output(full)
run("online",0); run("network",0); run("wrong_seed",0)
run("wrong_mod",0,"|rules"); run("overlap",0,"|inactive")
run("blocked",0,"|found_unconfirmed"); run("dialog",0,"|found_unconfirmed")
run("missing",1,"|timeout"); run("swap",1,"|seat"); run("busy",1,"|timeout")
run("autopick",1,"|preselected_tech"); run("queued",1,"|preselected_tech")
run("no_target",1,"|unavailable"); run("different",2,"|mismatch")
run("changed",3,"|replaced"); run("occupied",3,"|occupied")
output("OpeningTrial fixtures OK")
