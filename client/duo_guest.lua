-- Isolated two-seat wire test. Commands and acknowledgements are serialized.
local start=GameConfiguration.GetStartTurn()
trial.turn=start
local memory={[0]={visits={}},[1]={visits={}}}
local turnCount,commandCount,sequence=0,0,0
local state="wait"
local elapsed,period,waiting=0,0,0
local seatState=nil
local done=false
local expected={}

local function checkTrial()
    local reason=checkSession()
    if reason or not duel then return reason end
    local mismatch=duel.validate(true)
    if mismatch then return "duel_"..mismatch end
end

log=function(value)
    sequence=sequence+1
    print(table.concat({longTrial and "PAIR5" or campaign and "PAIR4" or cards and "PAIR3" or empire and "PAIR2" or "PAIR1",
        sequence,trial.turn,trial.seat,value},"|"))
end
local function opening(id,turn)
    if congress and state=="wait" then congress.opening(id,turn) end
    if state=="start" and id==trial.seat and turn==trial.turn and Game.GetLocalPlayer()==id
        and Game.GetCurrentGameTurn()==turn then
        state="requested"
        waiting=0
    end
end
local function closed(id)
    if congress and state=="wait" then congress.closed(id) end
    if state=="requested" and id==trial.seat and Game.GetLocalPlayer()==id
        and Game.GetCurrentGameTurn()==trial.turn then state="closed" end
end
finish=function(reason)
    if done then return end
    done=true
    log(reason)
    if campaign then campaign.close() end
    if people then people.close() end
    if upgrade then upgrade.close() end
    LuaEvents.PvpLabPair_Opening.Remove(opening)
    LuaEvents.PlayerChange_Close.Remove(closed)
    ContextPtr:ClearUpdate()
end

local function enter()
    if checkSession and turnCount==0 then
        local why=checkTrial()
        if why then return finish("refuse|"..why) end
    end
    if not gate() or not verified() or UserConfiguration.IsAutoEndTurn()~=false then
        return finish("refuse|entry")
    end
    seatState=memory[trial.seat]
    seatState.governors=seatState.governors or {}
    cityID=seatState.city
    policy=policies[trial.seat]
    decide=strategy or makeDecide(policy)
    expected={heads={},rejected={},settlerFrom={}}
    seatState.known=seatState.known or {}
    if campaign then campaign.reconcile(Players[trial.seat],seatState) end
    commandCount=0
    waiting=0
    state="active"
    log("begin")
    if sampleResources then
        seatState.report=seatState.report or {}
        sampleResources(trial.seat,trial.turn,seatState.report)
    end
    if longTrial and turnCount<2 then
        local cfg=PlayerConfigurations[trial.seat]
        log(table.concat({"identity",cfg:GetCivilizationTypeName(),cfg:GetLeaderTypeName()},"|"))
    end
    if strategy then
        local p=Players[trial.seat]
        local t,c=p:GetTechs():GetResearchingTech(),p:GetCulture():GetProgressingCivic()
        local setting=GameConfiguration.GetValue("MPT_NO_IDLE_RESEARCH")
        local auto="unknown"
        if setting==true or setting==1 then auto="on" elseif setting==false or setting==0 then auto="off" end
        if trial.reviewIdle and auto=="on" and seatState.research then
            expected.review={tech=true,civic=true}
        end
        if t~=-1 then expected.tech=t end
        if c~=-1 then expected.civic=c end
        log(table.concat({"research",t==-1 and "-" or GameInfo.Technologies[t].TechnologyType,
            c==-1 and "-" or GameInfo.Civics[c].CivicType,auto},"|"))
    end
end

local function handoff()
    if not GameConfiguration.IsHotseat() or GameConfiguration.IsNetworkMultiplayer()
       or GameConfiguration.IsPlayByCloud() or GameConfiguration.GetValue("GAME_SYNC_RANDOM_SEED")~=trial.game
       or MapConfiguration.GetValue("RANDOM_SEED")~=trial.map then return finish("refuse|trial") end
    local turn,id=Game.GetCurrentGameTurn(),Game.GetLocalPlayer()
    if turn>trial.turn or turn<trial.turn-1 then return finish("refuse|sequence") end
    if congress and state=="wait" and turnCount>0 and trial.seat==0 then
        local handled,progress,why=congress.step(turn,id)
        if why then return finish("refuse|congress_"..why) end
        if progress then waiting=0 end
        if handled then return end
    end
    if state=="start" or state=="requested" or state=="closed" then
        if turn~=trial.turn or id~=trial.seat then return finish("refuse|handoff") end
    end
    if id~=trial.seat or turn~=trial.turn or UI.IsProcessingMessages() or UI.IsGameCoreBusy() then return end
    local p=Players[id]
    if not p or not p:IsTurnActive() then return end
    -- The hotseat dialog pauses the turn. Only allow opening it before completion.
    if state=="closed" and not p:IsTurnActiveComplete() then return end
    if not gate(state~="closed") then return finish("refuse|overlap") end
    if state=="wait" then
        if checkSession and turnCount==0 then
            local why=checkTrial()
            if why then return finish("refuse|"..why) end
        end
        if not verified() or UserConfiguration.IsAutoEndTurn()~=false then return finish("refuse|rules") end
        if turnCount==trial.rounds*2 then return finish(longTrial and "cutoff" or "complete") end
        if longTrial and turnCount==0 then
            log(table.concat({"session",longTrial,trial.game,trial.map,trial.rounds,trial.choice},"|"))
        end
        state="start"
        log("start")
    end
    -- Poll only until the native context accepts one request. Its close event is separate.
    if state=="start" then
        if UserConfiguration.IsAutoEndTurn()~=false then return finish("refuse|rules") end
        LuaEvents.PvpLabPair_Start(id,turn)
    elseif state=="closed" then
        enter()
    end
end

local function observe(p,city,view)
    local kind=pending.kind
    if kind=="veteran" then return veteran.observe() end
    if kind=="upgrade" then return upgrade.observe(p,seatState,expected) end
    if kind=="recruit" or kind=="activate" then return people.observe(seatState) end
    if kind=="envoy" or kind=="dedicate" then return counsel.observe(p,seatState) end
    if kind=="appoint" or kind=="promote" or kind=="assign" then return governors.observe(p,view,pending) end
    if kind=="government" then return government.observe(p,pending) end
    if kind=="pantheon" then return pantheon.observe(p,seatState) end
    if campaign and (kind=="declare" or kind=="keep" or kind=="shell" or kind=="assault") then
        return campaign.observe(p,view,seatState)
    end
    if kind=="district" then return districts.observe(view,expected.heads,pending) end
    if kind=="improve" then return builder.observe(trial.seat,pending) end
    if kind=="cards" then return cards.observe(p,pending) end
    if kind=="settle" or kind=="build" then return empire.observe(p,view,expected.heads) end
    if kind=="ranged" then return volley.observe(trial.seat,pending) end
    if kind=="melee" then return fight.observe(trial.seat,pending) end
    if kind=="move" or kind=="skip" then
        local u=UnitManager.GetUnit(trial.seat,pending.unit)
        if not u or u:GetOwner()~=trial.seat or u:GetUnitType()~=pending.unitType then return nil end
        if pending.route and u:GetBuildCharges()~=pending.charges then return nil end
        if pending.campus then
            local person=u:GetGreatPerson()
            if not person or person:GetIndividual()~=pending.person or person:GetActionCharges()~=1 then return nil end
        end
        if kind=="skip" then
            if u:GetX()~=pending.x or u:GetY()~=pending.y then return nil end
            return u:IsReadyToMove()==false
        end
        if u:GetX()==pending.x and u:GetY()==pending.y then
            if u:GetMovesRemaining()>=pending.moves then return false end
            local visits=seatState.visits
            visits[pending.id]=(visits[pending.id] or 0)+1
            if pending.siteFrom then expected.settlerFrom[pending.unit]=pending.siteFrom end
            if pending.border then
                seatState.tracking[pending.unit]=seatState.tracking[pending.unit]-1
            end
            if pending.advance or (campaign and pending.explore) then
                local departed=seatState.departed
                departed[pending.unit]=departed[pending.unit] or {}
                departed[pending.unit][pending.from]=true
            end
            return true
        end
        if u:GetX()~=pending.ox or u:GetY()~=pending.oy then return nil end
        return false
    end
    return confirm(p,city,kind)
end

local function snapshot(p,city)
    local t,c,q=p:GetTechs(),p:GetCulture(),city:GetBuildQueue()
    local ti,ci=t:GetResearchingTech(),c:GetProgressingCivic()
    local tech,civic=GameInfo.Technologies[ti],GameInfo.Civics[ci]
    local hash=q:GetCurrentProductionTypeHash()
    local unit=GameInfo.Units[hash]
    local item,progress,cost
    if unit then
        item,progress,cost=unit.UnitType,q:GetUnitProgress(unit.Index),q:GetUnitCost(unit.Index)
    elseif empire and GameInfo.Buildings[hash] then
        local b=GameInfo.Buildings[hash]
        item,progress,cost=b.BuildingType,q:GetBuildingProgress(b.Index),q:GetBuildingCost(b.Index)
    elseif districts and GameInfo.Districts[hash] then
        local d=GameInfo.Districts[hash]
        item,progress,cost=d.DistrictType,q:GetDistrictProgress(d.Index),q:GetDistrictCost(d.Index)
    else return nil end
    if not tech or not civic then return nil end
    return table.concat({"snapshot",city:GetID(),city:GetPopulation(),
        tech.TechnologyType,t:GetResearchProgress(ti),t:GetResearchCost(ti),t:GetScienceYield(),
        civic.CivicType,c:GetCulturalProgress(ci),c:GetCultureCost(ci),c:GetCultureYield(),
        item,progress,cost,
        city:GetYield(YieldTypes.PRODUCTION)},"|")
end

-- A boost can leave the completed item at the UI queue head. Replace it only
-- for its own end-turn prompt, never when a later item is already queued.
local function finishedResearch(p,city,kind,blocker)
    local tech=kind=="tech"
    local last=expected[kind]
    local rows=tech and GameInfo.Technologies or GameInfo.Civics
    if not last or not rows[last] then return false end
    local function eligible()
        local index,known,queue
        if tech then
            local t=p:GetTechs()
            index,known,queue=t:GetResearchingTech(),t:HasTech(last),t:GetResearchQueue({})
        else
            local c=p:GetCulture()
            index,known,queue=c:GetProgressingCivic(),c:HasCivic(last),c:GetCivicQueue({})
        end
        local single=type(queue)=="table" and (next(queue)==nil
            or (queue[1]==last and next(queue)==1 and next(queue,1)==nil))
        print((tech and "FinishedTech|" or "FinishedCivic|")..table.concat({trial.turn,trial.seat,last,tostring(index),
            tostring(known),tostring(single)},"|"))
        return index==last and known==true and single and
            NotificationManager.GetFirstEndTurnBlocking(trial.seat)==blocker
    end
    if not eligible() then return false end
    local action,why=decide.choose(policy[kind],p,tech)
    if not action or action.index==last then
        finish("refuse|"..(why or kind.."_repeat"))
        return true
    end
    action.kind,action.previous=kind,last
    action.recheck=function()
        if not eligible() then return false end
        if tech then
            local t=p:GetTechs()
            return t:CanResearch(action.index)==true and t:HasTech(action.index)==false
        end
        local c=p:GetCulture()
        return c:CanProgress(action.index)==true and c:HasCivic(action.index)==false
    end
    expected[kind]=nil
    send(p,city,kind,action)
    return true
end

local function endSeat(p,city,view)
    local blocker=NotificationManager.GetFirstEndTurnBlocking(trial.seat)
    if longTrial and blocker~=nil then
        if blocker==EndTurnBlockingTypes.ENDTURN_BLOCKING_CIVIC
            and finishedResearch(p,city,"civic",blocker) then return end
        if blocker==EndTurnBlockingTypes.ENDTURN_BLOCKING_RESEARCH
            and finishedResearch(p,city,"tech",blocker) then return end
    end
    if government and government.acknowledge(p,expected,blocker) then return end
    if counsel and counsel.request(p,seatState,blocker) then return end
    if people and people.recruit(blocker) then return end
    if blocker~=EndTurnBlockingTypes.NO_ENDTURN_BLOCKING
        or UI.CanEndTurn()~=true or UI.HasSentTurnComplete()~=false or p:CanUnreadyTurn() then
        if longTrial then
            local name="UNKNOWN"
            for key,value in pairs(EndTurnBlockingTypes) do
                if blocker==value and type(key)=="string" then name=key;break end
            end
            log("blocked|"..name.."|"..tostring(blocker))
        end
        return finish("refuse|blocker")
    end
    local lines={}
    for _,c in ipairs(view and view.all or {city}) do
        local line=snapshot(p,c)
        if not line then return finish("refuse|snapshot") end
        lines[#lines+1]=line
    end
    if #lines==0 or not gate() or p:GetUnits():GetFirstReadyUnit()~=nil or pending then
        return finish("refuse|not_ready")
    end
    if cards then log("deck|"..cards.key(p)) end
    for _,line in ipairs(lines) do log(line) end
    if trial.reviewIdle then seatState.research={tech=expected.tech,civic=expected.civic} end
    if captureMemory then
        local ok,parts=pcall(captureMemory,longTrial,trial.turn,trial.seat,sequence+1,
                             seatState,productionSeeds[trial.seat])
        if ok then
            for _,part in ipairs(parts) do print(part) end
        else
            print(table.concat({"SeatMemoryRejected",trial.turn,trial.seat,sequence+1},"|"))
        end
    end
    log("end_requested")
    state="wait"
    waiting=0
    turnCount=turnCount+1
    trial.seat=turnCount%2
    trial.turn=start+math.floor(turnCount/2)
    policy,decide,cityID,seatState=nil,nil,nil,nil
    UI.RequestAction(ActionTypes.ACTION_ENDTURN)
end

local function directUnit(u,shot,view)
    if u:GetOwner()~=trial.seat or not u:IsReadyToMove() then return finish("refuse|unit") end
    local action,why=shot,nil
    if people and not shot and GameInfo.Units[u:GetUnitType()].UnitType=="UNIT_GREAT_SCIENTIST" then
        if people.activate(u,seatState) then return end
        action,why=people.toward(u,seatState,empire.safe)
    elseif builder and GameInfo.Units[u:GetUnitType()].UnitType=="UNIT_BUILDER" then
        action,why=builder.choose(u,empire.safe,expected.rejected)
    elseif view and GameInfo.Units[u:GetUnitType()].UnitType=="UNIT_SETTLER" then
        action,why=empire.colonize(u,view,seatState.visits,expected.settlerFrom[u:GetID()])
    elseif not action then action,why=fight.choose(trial.seat,trial.turn,u) end
    if not action and not why then
        local profile=borderWeights and campaign.search(u,seatState)
        local departed=campaign and seatState.departed[u:GetID()]
        action,why=scout(trial.seat,u,seatState.visits,campaign and seatState.hold[u:GetID()],profile,departed,
                         empire and empire.safe)
    end
    if not action then return finish("refuse|"..why) end
    action.unit,action.unitType=u:GetID(),u:GetUnitType()
    action.ox,action.oy,action.moves=u:GetX(),u:GetY(),u:GetMovesRemaining()
    if campaign and action.explore then action.from=u:GetPlotId() end
    action.key=table.concat({action.unit,action.ox,action.oy,action.x,action.y},",")
    if action.kind=="improve" then
        if not builder.recheck(u,action) then return finish("refuse|improvement_changed") end
        action.key=table.concat({action.unit,action.x,action.y,action.charges,action.target},",")
    end
    if not gate() or u:GetOwner()~=trial.seat or not u:IsReadyToMove() then return finish("refuse|changed") end
    pending=action
    if action.kind=="shell" or action.kind=="assault" then
        log(table.concat({"siege",action.city,action.hp,action.wall,action.hit,action.breach,action.loss},"|"))
    elseif action.advance then
        log("advance|"..action.advance)
    elseif action.explore then
        log(table.concat({action.border and "search" or action.team and "team" or "explore",
            action.key,action.explore,action.score},"|"))
    elseif action.kind=="melee" then
        if action.clash then log("clash|"..action.clash) end
        log(table.concat({"preview",action.unit,action.target,action.proposed,action.checked,
                          action.kill,action.loss},"|"))
    elseif action.kind=="ranged" then
        if action.options then
            local menu=action.options
            print(table.concat({"ShotMenu59",sequence+1,trial.turn,trial.seat,#menu,menu.previous,
                menu.aim,menu.used,action.unit,action.target},"|"))
            for i,row in ipairs(menu) do
                print(table.concat({"ShotOption59",sequence+1,i,row},"|"))
            end
        end
        if action.details then
            print(table.concat({"ShotCheck",sequence+1,trial.turn,trial.seat,action.unit,action.target,
                action.hp,action.details},"|"))
        end
        log(table.concat({"shot",action.unit,action.target,action.hp,action.reported,
                          math.floor(action.p*65536),action.sources,action.targets,action.method},"|"))
    end
    log("sent|"..action.kind.."|"..action.key.."|"..(action.route or action.campus or action.site or "-"))
    if action.params then UnitManager.RequestOperation(u,action.op,action.params)
    else UnitManager.RequestOperation(u,action.op) end
end

-- A changed research head is observable. Its author cannot be inferred from the UI.
local function reviewIdle(p,kind)
    if not expected.review or not expected.review[kind] then return end
    expected.review[kind]=nil
    local current,last=expected[kind],seatState.research[kind]
    if not current or not last or current==last then return end
    local tech=kind=="tech"
    local function eligible()
        local flag=GameConfiguration.GetValue("MPT_NO_IDLE_RESEARCH")
        if flag~=true and flag~=1 then return false end
        local q
        if tech then
            local t=p:GetTechs()
            if t:GetResearchingTech()~=current or t:HasTech(last)~=true or t:HasTech(current)~=false
                or t:GetResearchProgress(current)~=0 then return false end
            q=t:GetResearchQueue({})
        else
            local c=p:GetCulture()
            if c:GetProgressingCivic()~=current or c:HasCivic(last)~=true or c:HasCivic(current)~=false
                or c:GetCulturalProgress(current)~=0 then return false end
            q=c:GetCivicQueue({})
        end
        if type(q)~="table" or q[1]~=current then return false end
        for i in pairs(q) do if i~=1 then return false end end
        return true
    end
    if not eligible() then return end
    local action=decide.choose(policy[kind],p,tech)
    if not action or action.index==current or action.index==last then return end
    action.kind,action.previous,action.recheck=kind,current,eligible
    expected[kind]=nil
    return action
end

-- A boost can complete a project while the seat is moving or founding a city.
local function researchStable(p,kind)
    local last=expected[kind]
    if not last then return true end
    local tech=kind=="tech"
    local tree=tech and p:GetTechs() or p:GetCulture()
    local current=tech and tree:GetResearchingTech() or tree:GetProgressingCivic()
    if current==last then return true end
    if current~=-1 then return false end
    if tech then
        if tree:HasTech(last)~=true then return false end
    elseif tree:HasCivic(last)~=true then return false end
    print("PairTrial completed",kind,last)
    expected[kind]=nil
    return true
end

local function active()
    if not privateTrial() or Game.GetLocalPlayer()~=trial.seat then return finish("refuse|seat") end
    if UI.IsGameCoreBusy() or UI.IsProcessingMessages() then return end
    if not gate() or UserConfiguration.IsAutoEndTurn()~=false then return finish("refuse|inactive") end
    local p=Players[trial.seat]
    local city,view
    if empire then
        local why
        view,why=empire.read(p,seatState.known,expected.heads)
        if not view then return finish("refuse|"..why) end
        view.hypatia=seatState.hypatia
        if cityID then city=view.byID[cityID] else city=view.newCity end
    else city=singleCity(p) end
    if cityID and (not city or city:GetID()~=cityID) then return finish("refuse|city") end
    if not researchStable(p,"tech")
       or (expected.government and p:GetCulture():GetCurrentGovernment()~=expected.government)
       or (expected.deck and cards.key(p)~=expected.deck)
       or not researchStable(p,"civic")
       or (expected.unit and city:GetBuildQueue():GetCurrentProductionTypeHash()~=expected.unit) then
        print("PairTrial changed",expected.tech,p:GetTechs():GetResearchingTech(),
              expected.civic,p:GetCulture():GetProgressingCivic())
        return finish("refuse|replaced")
    end
    if pending then
        local result,evidence=observe(p,city,view)
        if not gate() then return finish("refuse|changed") end
        if result==nil then return finish("refuse|mismatch") end
        if result then
            if view and view.newCity and pending.kind~="assault" then empire.record(view.newCity,seatState.known) end
            if evidence then log("effect|"..evidence) end
            log("observed|"..pending.kind.."|"..pending.key)
            if pending.kind~="upgrade" then expected.upgradeBalance=nil end
            if pending.kind=="tech" or pending.kind=="civic" then expected[pending.kind]=pending.index end
            if pending.kind=="unit" then expected.unit=pending.hash end
            if pending.kind=="cards" then expected.deck=pending.key end
            if pending.kind=="government" then expected.government=pending.index end
            if pending.kind=="appoint" then seatState.governors[pending.key]=true end
            if pending.nextContact and evidence=="damage" then expected.nextContact=pending.nextContact end
            if pending.follow and not (pending.target==pending.follow.enemy and evidence=="vacant") then
                expected.follow=pending.follow
            end
            seatState.city=cityID
            pending=nil
            waiting=0
        end
        return
    end
    if expected.governmentNotice and not expected.reviewConfirmed then
        if p:GetCulture():GovernmentChangeConsidered()~=true
            or NotificationManager.GetFirstEndTurnBlocking(trial.seat)==expected.governmentNotice then return end
        expected.reviewConfirmed=true
        print(table.concat({"GovReviewed",trial.turn,trial.seat,expected.government},"|"))
    end
    if commandCount>=64 then return finish("refuse|command_limit") end
    if campaign and cityID and campaign.command(p,seatState) then
        commandCount=commandCount+1
        return
    end
    if pantheon and cityID and pantheon.request(p,seatState) then
        commandCount=commandCount+1
        return
    end
    local kind=nil
    if not cityID then
        if city or trial.turn~=start then return finish("refuse|not_new") end
        kind="found"
    elseif p:GetTechs():GetResearchingTech()==-1 then kind="tech"
    elseif p:GetCulture():GetProgressingCivic()==-1 then kind="civic"
    elseif not empire and city:GetBuildQueue():GetSize()==0 then kind="unit" end
    commandCount=commandCount+1
    if kind then
        if expected.review then expected.review[kind]=nil end
        local action,why=plan(p,city,kind)
        if not action then return finish("refuse|"..why) end
        if empire and kind=="found" then
            action.key=table.concat({action.source:GetID(),action.x,action.y,action.x,action.y},",")
        end
        action.kind=kind
        return send(p,city,kind,action)
    end
    if expected.review then
        local replacement=reviewIdle(p,"tech") or reviewIdle(p,"civic")
        if replacement then return send(p,city,replacement.kind,replacement) end
    end
    if empire then
        local action,why=empire.choose(p,view)
        if why then return finish("refuse|"..why) end
        if action then return empire.sendBuild(p,view,expected.heads,action) end
    end
    if governors and governors.request(p,view,seatState.governors) then return end
    if government and not expected.checkedGovernment then
        expected.checkedGovernment=true
        if government.request(p) then return end
    end
    if cards and not expected.deck then
        local action,why=cards.plan(p,view)
        if why then return finish("refuse|"..why) end
        if action then return cards.request(p,action) end
    end
    if joint and expected.follow then
        local action,why,source=joint.follow(trial.seat,trial.turn,expected.follow)
        expected.follow=nil
        if why then return finish("refuse|"..why) end
        if action then return directUnit(source,action,view) end
    end
    if volley then
        local shot,why,shooter=volley.choose(trial.seat,trial.turn)
        if why then return finish("refuse|ranged_"..why) end
        if shot then return directUnit(shooter,shot,view) end
    end
    if campaign then
        local action,source=campaign.attack(p)
        if action then return directUnit(source,action,view) end
        if orderedAttack then
            local chosen,actor,why=orderedAttack(p,expected.nextContact)
            expected.nextContact=nil
            if why then return finish("refuse|"..why) end
            if chosen then return directUnit(actor,chosen,view) end
        end
        if veteran and veteran.request(p) then return end
        if upgrade and upgrade.request(p,view,seatState,expected) then return end
        action,source=campaign.move(p,seatState)
        if action then return directUnit(source,action,view) end
    end
    local u=p:GetUnits():GetFirstReadyUnit()
    if u then return directUnit(u,nil,view) end
    endSeat(p,city,view)
end

LuaEvents.PvpLabPair_Opening.Add(opening)
LuaEvents.PlayerChange_Close.Add(closed)
if campaign then campaign.start() end
ContextPtr:SetUpdate(function(dt)
    if done then return end
    period,elapsed,waiting=period+dt,elapsed+dt,waiting+dt
    local loading=longTrial and turnCount==0 and (state=="wait" or state=="start")
    if waiting>(loading and 120 or 30) or elapsed>(longTrial and 3600 or 600) then
        return finish("refuse|timeout")
    end
    -- Keep native handoff and non-movement receipts on the original cadence.
    -- Movement still requires the idle core, exact position and a separate acknowledgement.
    local quick=duel and state=="active" and (not pending or pending.kind=="move")
    if period<(quick and 0.06 or 0.25) then return end
    period=0
    local ok,err=pcall(function()
        if campaign and campaign.terminal() then return end
        if state=="active" then active() else handoff() end
    end)
    if not ok and not done then
        print("PairTrial API",err)
        finish("refuse|api")
    end
end)
-- InGame loads add-in contexts hidden. Hidden contexts receive no updates.
ContextPtr:SetHide(false)
