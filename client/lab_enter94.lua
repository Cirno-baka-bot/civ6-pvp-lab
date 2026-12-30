-- A hotseat save may first report turn 93 while the core is still settling.
local waited,interval,previous=0,0,nil
local function refuse94(why)
    ContextPtr:ClearUpdate()
    print("Branch94|refuse|"..why)
    if Game.GetCurrentGameTurn()==94 then close94() end
end
ContextPtr:SetUpdate(function(dt)
    waited,interval=waited+dt,interval+dt
    if waited>120 then return refuse94("timeout") end
    if interval<0.25 or UI.IsGameCoreBusy() or UI.IsProcessingMessages() then return end
    interval=0
    local turn,id=Game.GetCurrentGameTurn(),Game.GetLocalPlayer()
    local segment=Game.GetCurrentTurnSegment()
    if previous~=turn then
        print("Branch94|load|"..tostring(turn).."|"..tostring(id).."|"..tostring(segment))
    end
    if (turn~=93 and turn~=94) or (turn==93 and previous==94) then return refuse94("turn") end
    previous=turn
    if id~=-1 and id~=0 then return refuse94("seat") end
    if segment~=DB.MakeHash("TURNSEG_SINGLEPLAYER") then return refuse94("phase") end
    if turn==93 or id==-1 then return end
    if not session94() then return refuse94("identity") end
    if UserConfiguration.IsAutoEndTurn()~=false then return refuse94("auto") end
    if Game.GetWinningTeam()~=nil then return refuse94("terminal") end
    if not Players[0]:IsTurnActive() then return end
    ContextPtr:ClearUpdate()
    print("Branch94|enter")
    local ok,why=pcall(start94)
    if not ok then return refuse94("initialization|"..tostring(why)) end
end)
ContextPtr:SetHide(false)
