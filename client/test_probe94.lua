local function simulate(mode)
    local turn,id,phase=93,0,1
    local cb,reason,opened=nil,nil,0
    local function k(v) return function() return v end end
    local function player(active)
        return {IsHuman=k(true),IsTurnActive=k(active),IsTurnActiveComplete=k(false)}
    end
    local env={
        ContextPtr={SetUpdate=function(_,f) cb=f end,SetHide=k(),ClearUpdate=function() cb=nil end},
        print=function(s) reason=s:match("^Lab94|stop|(.+)$") or reason end,
        GameConfiguration={IsHotseat=k(true),IsNetworkMultiplayer=k(false),IsPlayByCloud=k(false),
            IsWorldBuilderEditor=k(false),IsSavedGame=k(true),IsPaused=k(true)},
        UserConfiguration={IsAutoEndTurn=k(false)},UI={IsGameCoreBusy=k(false),IsProcessingMessages=k(false)},
        Game={GetCurrentGameTurn=function() return turn end,GetLocalPlayer=function() return id end,
            GetCurrentTurnSegment=function() return phase end,GetWinningTeam=k(nil)},
        DB={MakeHash=function(s) return s=="TURNSEG_SINGLEPLAYER" and 1 or 2 end},
        duel={validate=k(nil)},Players={[0]=player(true),[1]=player(false)},
        PlayerConfigurations={[0]={GetLeaderTypeName=k("LEADER_MENELIK")},[1]={GetLeaderTypeName=k("LEADER_HAMMURABI")}},
        LuaEvents={PvpLabPair_Start=function(who,t) assert(who==0 and t==94);opened=opened+1 end}
    }
    setmetatable(env,{__index=_G})
    assert(loadfile("client/lab_probe94.lua","t",env))()
    cb(1)
    assert(cb and not reason and opened==0,"wait for turn settlement")
    if mode=="timeout" then cb(101);assert(reason=="timeout" and opened==0);return end
    turn=mode=="skip" and 95 or 94
    if mode=="seat" then id=1 end
    if mode=="vote" then phase=3 end
    cb(1)
    if mode=="ok" then
        assert(opened==1 and not reason)
        turn=93;cb(1);assert(reason=="seat" and opened==1)
    else assert(opened==0 and reason==(mode=="vote" and "segment" or "seat")) end
end
for _,mode in ipairs({"timeout","skip","vote","seat","ok"}) do simulate(mode) end
