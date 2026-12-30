local seat,turn,stage,paused,valid=0,61,1,true,true
local calls,requests={},0
trial={game=841729,map=381629,choice=0,seat=0,turn=62}
local costs={[0]=0,MaxVotes=2}
local res={Stage=1,[0]={Type=101,PossibleTargets={"a","b"}},[1]={Type=102,PossibleTargets={"x"}}}
local proposals={}
local wc={
    GetResolutions=function(_,p) assert(p==seat);return res end,
    GetProposals=function(_,p) assert(p==seat);return {Proposals=proposals} end,
    GetVotesandFavorCost=function(_,p) assert(p==seat);return costs end
}
DB={MakeHash=function(k) return tonumber(k:sub(-1)) end}
Game={GetCurrentTurnSegment=function() return stage end,GetWorldCongress=function() return wc end,
      GetCurrentGameTurn=function() return turn end,GetLocalPlayer=function() return seat end}
GameInfo={Resolutions={[101]={Hash=111},[102]={Hash=112}},VotingBlockers={x={NoDownvote=true}},
          ProposalTypes={[4]={}}}
GameConfiguration={IsPaused=function() return paused end}
UserConfiguration={IsAutoEndTurn=function() return false end}
PlayerOperations={WORLD_CONGRESS_RESOLUTION_VOTE="res",WORLD_CONGRESS_DISCUSSION_VOTE="prop",
    WORLD_CONGRESS_SUBMIT_TURN="submit",PARAM_RESOLUTION_TYPE="id",PARAM_WORLD_CONGRESS_VOTES="votes",
    PARAM_RESOLUTION_OPTION="option",PARAM_RESOLUTION_SELECTION="target",PARAM_PLAYER_ONE="source",PARAM_PLAYER_TWO="dest"}
ActionTypes={ACTION_ENDTURN="end"}
UI={IsGameCoreBusy=function() return false end,IsProcessingMessages=function() return false end,
    RequestPlayerOperation=function(p,k,args)
        assert(p==seat and not paused and valid)
        calls[#calls+1]={seat,k,args}
    end,
    RequestAction=function(action) assert(action=="end");calls[#calls+1]={seat,action} end}
Players={[0]={IsTurnActive=function() return seat==0 end},[1]={IsTurnActive=function() return seat==1 end}}
function gate(early,p,t) return p==seat and t==turn and valid end
function verified() return true end
local c=dofile("duo_congress.lua")
LuaEvents={PvpLabPair_Start=function(p,t)
    requests=requests+1
    assert(p==seat and t==turn)
    c.opening(p,t)
    c.closed(1-p)
end}
local function open()
    assert(c.step(turn,seat))
    assert(c.step(turn,seat))
    c.closed(seat)
    assert(c.step(turn,seat))
    paused=false
end
for p=0,1 do
    seat,paused=p,true
    open()
    assert(#calls==4*p)
    for i=1,4 do assert(c.step(turn,seat)) end
    assert(#calls==4*(p+1) and requests==p+1)
    for i=1,2 do
        local a=calls[p*4+i]
        assert(a[1]==p and a[2]=="res" and a[3].votes==1 and a[3].id==110+i)
        assert(a[3].target>=0 and a[3].target<=2-i and (a[3].option==1 or a[3].option==2))
    end
    assert(calls[p*4+3][2]=="submit" and calls[p*4+4][2]=="end")
end
seat,paused,stage=0,true,2
proposals={[4]={ProposalsOfType={{Sender=1,Target=0,VotingRestriction="x"},{Sender=0,Target=1,Disabled=true}}}}
open()
assert(c.step(turn,seat))
assert(#calls==11 and calls[9][2]=="prop" and calls[9][3].votes==1 and calls[9][3].dest==0)
seat,paused=1,true
proposals={}
open()
assert(c.step(turn,seat))
assert(#calls==13 and calls[12][2]=="submit" and calls[13][2]=="end")
stage,turn,seat=0,62,0
assert(not c.step(turn,seat) and trial.turn==62 and trial.seat==0)
for _,fault in ipairs({"cost","empty","duplicate","changed","wrongseat","wrongturn"}) do
    c=dofile("duo_congress.lua")
    turn,seat,paused,stage,valid=61,0,true,1,true
    open()
    if fault=="cost" then costs[0]=5
    elseif fault=="empty" then res[1].PossibleTargets={}
    elseif fault=="duplicate" then res[1].Type=101
    elseif fault=="changed" then valid=false
    elseif fault=="wrongseat" then seat=1
    else turn=62 end
    local ok,handled,_,why=pcall(c.step,turn,seat)
    assert(ok and handled and why and #calls==13,fault)
    costs[0],res[1].PossibleTargets,res[1].Type=0,{"x"},102
end
print("congress ok")
