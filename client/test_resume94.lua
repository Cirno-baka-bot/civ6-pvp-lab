-- Verify the compiled load gate before the first real hand. No game input.
local function k(v) return function() return v end end
local file=assert(io.open(arg[1],"r"))
local script=file:read("*a")
file:close()
local turn0=tonumber(arg[3] or "94")
local later=turn0~=94
local entryStart=assert(script:find("-- A hotseat save may first report",1,true))
local gate=script:sub(entryStart)
local function simulate(fault)
    local step,started=nil,0
    local turn=turn0-1
    local env={ContextPtr={SetUpdate=function(_,cb) step=cb end,ClearUpdate=function() step=nil end,SetHide=k()},
        UI={IsGameCoreBusy=k(false),IsProcessingMessages=k(false)},Game={GetCurrentGameTurn=function() return turn end,
            GetLocalPlayer=k(fault=="seat" and 1 or 0),GetCurrentTurnSegment=k(fault=="vote" and 2 or 1),GetWinningTeam=k(nil)},
        DB={MakeHash=k(1)},UserConfiguration={IsAutoEndTurn=k(false)},
        session94=function() return fault~="map" and turn==turn0 end,close94=k(),
        Players={[0]={IsTurnActive=k(true)}},start94=function() started=started+1 end}
    setmetatable(env,{__index=_G})
    assert(load(gate,"entry","t",env))()
    step(0.01)
    assert(step and started==0)
    step(1)
    assert(started==0 and (step or fault=="seat" or fault=="vote"))
    turn=fault=="late" and turn0+1 or turn0
    if step then step(1) end
    assert(not step and started==(fault=="ok" and 1 or 0))
end
for _,mode in ipairs({"map","seat","vote","late","ok"}) do simulate(mode) end

local start=assert(script:find("local decode94=",1,true))
local stop=assert(script:find("-- Isolated two-seat wire test.",start,true))
local options={}
for row in io.lines(arg[2]) do
    local entry=row:match(later and "^PairTrial: ShotOption59|4186|%d+|(.+)" or "^PairTrial: Lab94|option|%d+|(.+)")
    if entry then options[#options+1]=entry end
end
local active=0
local env={session94=k(true),captureMemory=dofile("client/seat_memory.lua"),
    Game={GetCurrentGameTurn=k(turn0),GetCurrentTurnSegment=k(1),GetLocalPlayer=function() return active end},
    GameConfiguration={IsPaused=k(false)},DB={MakeHash=k(1)},YieldTypes={FOOD=1,PRODUCTION=2},
    GameInfo={Technologies={{TechnologyType=later and "TECH_SIEGE_TACTICS" or "TECH_GUNPOWDER"}},
        Civics={{CivicType=later and "CIVIC_MERCANTILISM" or "CIVIC_HUMANISM"}}},
    volley={choose=function(id) assert(id==0);return {options=options} end}, Players={}}
setmetatable(env,{__index=_G})
if turn0==130 then
    env.GameInfo.Technologies[1].TechnologyType="TECH_MILITARY_SCIENCE"
    env.GameInfo.Civics[1].CivicType="CIVIC_COLONIALISM"
    env.volley.choose=function(id,turn) assert(id==0 and turn==130);return nil end
end
local resume,read=assert(load(script:sub(start,stop-1).."\nreturn resume94,read94","memory","t",env))()
for _,id in ipairs({0,1}) do
    local original=read(id)
    local cities={}
    for key,city in pairs(original.known) do
        cities[key]={GetID=k(key),GetX=k(city.x),GetY=k(city.y),GetOwner=k(id),GetPopulation=k(5),
            GetGrowth=k({GetFood=k(1)}),GetYield=k(1)}
    end
    env.Players[id]={IsTurnActiveComplete=k(true),IsTurnActive=function() return active==id end,
        GetCities=k({Members=function() return pairs(cities) end}),GetTechs=k({GetResearchingTech=k(1)}),
        GetCulture=k({GetProgressingCivic=k(1)})}
end
for _,id in ipairs({0,1}) do
    active=id
    assert(not resume(1-id))
    local state,seed=resume(id)
    local seeds=later and {2066440335,1664646213} or {1470971315,1382270172}
    if turn0==130 then seeds={1371549840,1191375486} end
    assert(state.report.last.seat==id and seed==seeds[id+1])
end
active=0
if turn0==130 then env.volley.choose=k({}) else options[#options]=nil end
assert(not resume(0))
