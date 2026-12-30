-- XP2 inserts voting segments between two normal hands. Do not advance trial.turn here.
local session=nil
local submitted={}
local function stage()
    if not Game.GetCurrentTurnSegment then return end
    local segment=Game.GetCurrentTurnSegment()
    if segment==nil then return end
    if segment==DB.MakeHash("TURNSEG_WORLDCONGRESS_1") then return 1 end
    if segment==DB.MakeHash("TURNSEG_WORLDCONGRESS_2") then return 2 end
end

local function opening(id,turn)
    if session and session.state=="open" and session.id==id and session.turn==turn
        and Game.GetLocalPlayer()==id and Game.GetCurrentGameTurn()==turn and stage()==session.phase then
        session.state="requested"
    end
end

local function closed(id)
    if session and session.state=="requested" and session.id==id and Game.GetLocalPlayer()==id
        and Game.GetCurrentGameTurn()==session.turn and stage()==session.phase then session.state="closed" end
end

-- Sample the legal menu reproducibly. Spend no favor until vote values are trained.
local function ballot(s)
    local wc,k=Game.GetWorldCongress(),PlayerOperations
    local votes,seen={},{}
    local seed=trial.map+trial.choice+31*s.turn+17*s.id
    if s.phase==1 then
        local menu=wc:GetResolutions(s.id)
        if type(menu)~="table" then return nil,"resolutions" end
        for index,r in pairs(menu) do
            if type(index)=="number" then
                local info=GameInfo.Resolutions[r.Type]
                local targets=r.PossibleTargets
                if not info or type(info.Hash)~="number" or seen[info.Hash] then return nil,"resolution" end
                if type(targets)~="table" or #targets==0 then return nil,"targets" end
                for i=1,#targets do if targets[i]==nil then return nil,"target_gap" end end
                seen[info.Hash]=true
                local pick=(seed+info.Hash)%(2*#targets)
                local option,target=1+pick%2,math.floor(pick/2)
                votes[#votes+1]={op=k.WORLD_CONGRESS_RESOLUTION_VOTE,
                    key=table.concat({"R",info.Hash,option,target},":"),
                    params={[k.PARAM_RESOLUTION_TYPE]=info.Hash,[k.PARAM_WORLD_CONGRESS_VOTES]=1,
                            [k.PARAM_RESOLUTION_OPTION]=option,[k.PARAM_RESOLUTION_SELECTION]=target}}
            elseif index~="Stage" then return nil,"menu" end
        end
        if #votes==0 then return nil,"no_resolutions" end
    end
    local menu=wc:GetProposals(s.id)
    if type(menu)~="table" then return nil,"proposals" end
    if menu.Proposals~=nil and type(menu.Proposals)~="table" then return nil,"categories" end
    for kind,group in pairs(menu.Proposals or {}) do
        if not GameInfo.ProposalTypes[kind] or type(group.ProposalsOfType)~="table" then return nil,"category" end
        for _,item in pairs(group.ProposalsOfType) do
            local block=item.VotingRestriction and GameInfo.VotingBlockers[item.VotingRestriction]
            if item.VotingRestriction and not block then return nil,"restriction" end
            if not item.Disabled and not (block and block.NoUpvote and block.NoDownvote) then
                local a,b=item.Sender,item.Target
                if type(a)~="number" or type(b)~="number" then return nil,"proposal" end
                local key=table.concat({"P",a,b},":")
                if seen[key] then return nil,"duplicate" end
                seen[key]=true
                local vote=(seed+a+b)%2==0 and 1 or -1
                if block and block.NoUpvote then vote=-1 elseif block and block.NoDownvote then vote=1 end
                votes[#votes+1]={op=k.WORLD_CONGRESS_DISCUSSION_VOTE,key=key..":"..vote,
                    params={[k.PARAM_PLAYER_ONE]=a,[k.PARAM_PLAYER_TWO]=b,[k.PARAM_WORLD_CONGRESS_VOTES]=vote}}
            end
        end
    end
    if #votes>0 then
        local costs=wc:GetVotesandFavorCost(s.id)
        if not costs or costs[0]~=0 or type(costs.MaxVotes)~="number" or costs.MaxVotes<1 then
            return nil,"cost"
        end
    end
    for _,v in ipairs(votes) do if not v.op then return nil,"operation" end end
    table.sort(votes,function(a,b) return a.key<b.key end)
    return votes
end

local function step(turn,id)
    local phase=stage()
    if not phase and not session then return false end
    if UI.IsProcessingMessages() or UI.IsGameCoreBusy() then return true end
    if session and (turn~=session.turn or id~=session.id or phase~=session.phase) then
        return true,false,"changed"
    end
    if turn~=trial.turn-1 or trial.seat~=0 then return true,false,"sequence" end
    if id~=0 and id~=1 then return true end
    local key=table.concat({turn,phase,id},"|")
    if submitted[key] or not Players[id]:IsTurnActive() then return true end
    if not gate(true,id,turn) or UserConfiguration.IsAutoEndTurn()~=false then return true,false,"seat" end
    if not session then
        session={id=id,turn=turn,phase=phase,state="open"}
        print("Congress|open|"..key)
    end
    if session.state=="open" then
        LuaEvents.PvpLabPair_Start(id,turn)
        return true,session.state~="open"
    end
    if session.state~="closed" or GameConfiguration.IsPaused() then return true end
    if not gate(false,id,turn) then return true end
    local votes,why=ballot(session)
    if not votes then return true,false,why end
    if stage()~=phase or not verified() or not gate(false,id,turn) or GameConfiguration.IsPaused()
        or not PlayerOperations.WORLD_CONGRESS_SUBMIT_TURN or not ActionTypes.ACTION_ENDTURN then
        return true,false,"recheck"
    end
    submitted[key]=true
    session=nil
    for _,v in ipairs(votes) do
        print("Congress|vote|"..key.."|"..v.key)
        UI.RequestPlayerOperation(id,v.op,v.params)
    end
    UI.RequestPlayerOperation(id,PlayerOperations.WORLD_CONGRESS_SUBMIT_TURN,{})
    UI.RequestAction(ActionTypes.ACTION_ENDTURN)
    print("Congress|submitted|"..key.."|"..#votes)
    return true,true
end
return {step=step,opening=opening,closed=closed}
