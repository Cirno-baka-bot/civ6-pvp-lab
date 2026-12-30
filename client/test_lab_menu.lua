local function test(fault)
    local recorded={}
    local cb=nil
    local function k(v) return function() return v end end
    local function send(mode) recorded[#recorded+1]=mode or "host" end
    local active=false
    local used=fault=="used"
    local ContextPtr={LookUpControl=function(_,name) assert(name=="/FrontEnd/MainMenu");return {IsHidden=k(fault=="hidden")} end}
    local LuaEvents={UpdateFiraxisLiveState={Add=function(f) cb=f end},ChangeMPLobbyMode=send,MainMenu_RaiseHostGame=send}
    local Modding={GetLastLoadError=k(fault=="error" and 4 or nil)}
    local Network={IsInSession=k(fault=="busy")}
    local UI={HasFeature=k(fault~="disabled")}
    local GameConfiguration={IsSavedGame=k(fault=="save"),IsWorldBuilderEditor=k(fault=="editor"),IsPlayByCloud=k(fault=="cloud"),IsNetworkMultiplayer=k(fault=="network"),GetGameState=k(fault=="started" and 3 or 2)}
    local GameStateTypes={GAMESTATE_PREGAME=2}
    local MPLobbyTypes={HOTSEAT=7}
    local env={ContextPtr=ContextPtr,LuaEvents=LuaEvents,Modding=Modding,Network=Network,
               UI=UI,GameConfiguration=GameConfiguration,GameStateTypes=GameStateTypes,
               MPLobbyTypes=MPLobbyTypes,active=active,used=used,print=print}
    assert(loadfile("client/lab_menu.lua","t",env))()
    cb()
    cb()
    if fault=="ok" then assert(#recorded==2 and recorded[1]==7 and recorded[2]=="host") else assert(#recorded==0) end
end
for _,f in ipairs({"used","hidden","error","busy","disabled","save","editor","cloud","network","started","ok"}) do test(f) end
