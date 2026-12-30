local check=dofile("client/lab_research_resume.lua")
local tech,civic=10,2
local owned={}
local t={GetResearchingTech=function() return tech end,HasTech=function(_,i) return owned[i]==true end}
local c={GetProgressingCivic=function() return civic end,HasCivic=function(_,i) return owned[i]==true end}
trial={seat=0,turn=151}
Game={GetLocalPlayer=function() return 0 end}
GameInfo={Technologies={[10]={},[11]={}},Civics={[2]={},[3]={}}}
local p={GetTechs=function() return t end,GetCulture=function() return c end}
Players={[0]=p}
local s={research={tech=10,civic=2}}
assert(check(p,s))
tech=11;assert(not check(p,s))
owned[10]=true;assert(check(p,s))
tech=-1;assert(check(p,s))
civic=3;assert(not check(p,s))
owned[2]=true;assert(check(p,s))
tech=12;assert(not check(p,s))
tech=10;assert(not check(p,s))
trial.seat=1;assert(not check(p,s))
print("study handoff ok")
