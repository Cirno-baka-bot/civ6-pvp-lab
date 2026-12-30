local capture=dofile("client/seat_memory.lua")
local read=dofile("client/read_memory.lua")
local session=string.rep("a",64)
local old={city=65536,known={[65536]={x=9,y=16}},war=true,tracking={[400]=3},
    targets={[100]={x=20,y=2,turn=50}},visits={},governors={GOVERNOR_THE_EDUCATOR=true},
    belief="BELIEF_Brilliant_Light",dedications={era=3,count=1,n=1,chosen={[0]=true}},
    upgraded={[301]=true},recruited={[130]={class=5,key="GREAT_PERSON_INDIVIDUAL_HYPATIA",used=true}},
    hypatia=true,research={tech=5,civic=0},departed={[98]={[50]=true}},hold={[99]=true},
    report={last={seat=0,turn=82,limits={IRON=10},changes={IRON=-10},own={},status="reported"}}}
for i=0,1599 do old.visits[i]=i%10+1 end
local seed=2143660445
local function save() return capture(session,82,0,8617,old,seed) end
local lines=save()
assert(#lines>2)
local restored,actual=read(lines,session,82,0,8617,capture)
assert(actual==seed and restored.known[65536].x==9 and restored.visits[1599]==10)
assert(restored.recruited[130].used and restored.dedications.chosen[0] and restored.report.last.changes.IRON==-10)
assert(restored.targets[100].turn==50 and not restored.departed and not restored.hold)
old.visits[0]=9
assert(restored.visits[0]==1)
for _,args in ipairs({{session,82,1,8617},{session,81,0,8617},{session,82,0,8616},{string.rep("b",64),82,0,8617}}) do
    assert(not pcall(read,lines,args[1],args[2],args[3],args[4],capture))
end
local function bad() assert(not pcall(read,lines,session,82,0,8617,capture)) end
lines[1],lines[2]=lines[2],lines[1];bad()
lines=save();lines[2]=lines[1];bad()
lines=save();lines[#lines]=nil;bad()
lines=save();lines[1]=lines[1]:gsub("{","!",1);bad()
old.keep={};assert(not pcall(save));old.keep=nil
old.unreviewed=true;assert(not pcall(save));old.unreviewed=nil
old.report.last.seat=1;assert(not pcall(save));old.report.last.seat=0
old.targets[0]=old;assert(not pcall(save));old.targets[0]=nil
old.belief="BELIEF_A|bad";assert(not pcall(save))
print("memory ok")
