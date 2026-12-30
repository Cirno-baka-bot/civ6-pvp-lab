local function run(mode)
    local update,exits=nil,0
    local function k(v) return function() return v end end
    local turn=mode=="early" and 93 or 94
    local env={GameConfiguration={IsSavedGame=k(mode~="new"),IsHotseat=k(true),IsPlayByCloud=k(false),
            IsNetworkMultiplayer=k(mode=="network"),IsWorldBuilderEditor=k(false),GetValue=k(841729)},
        PlayerConfigurations={[0]={GetLeaderTypeName=k("LEADER_MENELIK")},[1]={GetLeaderTypeName=k("LEADER_HAMMURABI")}},
        MapConfiguration={GetValue=k(381629)},Game={GetCurrentGameTurn=function() return turn end},
        Events={UserConfirmedClose=function() exits=exits+1 end},
        ContextPtr={SetUpdate=function(_,fn) update=fn end,ClearUpdate=function() update=nil end}}
    setmetatable(env,{__index=_G})
    local f=assert(io.open("client/lab_quit94.lua","r"))
    local close=assert(load(f:read("*a").."\nreturn close94","test","t",env))()
    f:close()
    close();close()
    if update then
        update(1)
        assert(exits==0)
        if mode=="turn" then turn=95 end
        if mode=="map" then env.MapConfiguration.GetValue=k(1) end
        update(4)
    end
    assert(not update and exits==(mode=="ok" and 1 or 0))
end
for _,mode in ipairs({"early","network","new","turn","map","ok"}) do run(mode) end
