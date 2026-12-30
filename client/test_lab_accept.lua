local function k(v) return function() return v end end
local function city(id,x)
    return {GetID=k(id),GetOwner=k(0),GetX=k(x),GetY=k(13)}
end
local c,d=city(524293,11),city(88,15)
local current=c
local p={GetCities=k({GetNextRebelledCity=function() return current end})}
local view={byID={[524293]=c,[88]=d}}
local joined={[524293]={x=11,y=13},[88]={x=15,y=13}}
local allowed,sends,refusals=true,0,0
trial={seat=0}
Game={GetLocalPlayer=k(0)}
Players={[0]=p}
PlayersVisibility={[0]={IsVisible=k(true)}}
CityDestroyDirectives={KEEP=0,RAZE=1,REJECT=2}
CityCommandTypes={DESTROY=77}
UnitOperationTypes={PARAM_FLAGS=8}
EndTurnBlockingTypes={ENDTURN_BLOCKING_CONSIDER_DISLOYAL_CITY=99}
NotificationManager={GetFirstEndTurnBlocking=k(99)}
CityManager={CanStartCommand=function() return allowed end,
    RequestCommand=function(t,op,args)
        assert(t==current and op==77 and args[8]==0 and pending.city==t:GetID())
        sends=sends+1
    end}
log=function() end
gate=k(true)
finish=function(why) assert(why=="refuse|rebel_choice");refusals=refusals+1 end
local accept=dofile("client/lab_accept.lua")
local function request() return accept.request(p,view,joined,99) end
assert(not accept.request(p,view,joined,88))
current=nil;assert(request())
current=city(99,7);assert(request())
current=city(524293,10);assert(request())
current=c;allowed=false;assert(request());allowed=true
CityDestroyDirectives.REJECT=0;assert(request());CityDestroyDirectives.REJECT=2
local prior=CityManager.CanStartCommand
CityManager.CanStartCommand=function() current=d;return true end
assert(request());current=c;CityManager.CanStartCommand=prior
assert(sends==0 and refusals==6)
assert(request() and sends==1 and accept.observe(p,view,joined)==false)
assert(request() and sends==1 and refusals==7)
current=d
assert(accept.observe(p,view,joined) and not joined[524293])
pending=nil
assert(request() and sends==2)
current=nil
assert(accept.observe(p,view,joined)==false)
NotificationManager.GetFirstEndTurnBlocking=k(0)
view.byID[88]=nil
assert(accept.observe(p,view,joined)==nil)
view.byID[88]=d
assert(accept.observe(p,view,joined) and not next(joined))
print("verified keep")
