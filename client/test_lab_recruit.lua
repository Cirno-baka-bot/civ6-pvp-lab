-- Model successive changes of the native offer list. No end-turn notification.
local offered,past,requests={}, {}, {}
local allowed=true
trial={turn=130,seat=1,choice=0}
PlayerOperations={RECRUIT_GREAT_PERSON=50,PARAM_GREAT_PERSON_INDIVIDUAL_TYPE=51}
GameInfo={GameCapabilities={CAPABILITY_GREAT_PEOPLE_CAN_RECRUIT=true},
    GreatPersonClasses={},GreatPersonIndividuals={}}
for i=1,2 do
    GameInfo.GreatPersonClasses[i]={GreatPersonClassType="C"..i}
    GameInfo.GreatPersonIndividuals[i]={Index=i,GreatPersonClassType="C"..i,GreatPersonIndividualType="P"..i}
    offered[i]={Class=i,Individual=i,Cost=120}
end
local g={GetPastTimeline=function() return past end,GetTimeline=function() return offered end,
    CanRecruitPerson=function(_,seat,i) assert(seat==1);return allowed end}
Game={GetGreatPeople=function() return g end}
UI={RequestPlayerOperation=function(seat,op,args)
    assert(seat==1 and op==50 and args[51]==pending.id)
    requests[#requests+1]=pending.id
end}
log=function() end
gate=function() return true end
finish=function(why) error(why) end
local people=dofile(arg[1])
local s={}
allowed=false
assert(not people.recruit(nil,true) and #requests==0)
allowed=true
gate=function() return false end
local ok,reason=pcall(people.recruit,nil,true)
assert(not ok and reason:find("refuse|recruit_changed",1,true) and #requests==0)
gate=function() return true end
assert(people.recruit(nil,true) and #requests==1)
assert(not people.recruit(nil,true) and #requests==1)
assert(people.observe(s)==false)
local function confirm()
    local id=pending.id
    local row={Class=id,Individual=id,Claimant=0,TurnGranted=130}
    past[#past+1]=row
    assert(people.observe(s)==nil)
    row.Claimant=1
    assert(people.observe(s)==true)
    assert(people.observe(s)==nil)
    for i,v in ipairs(offered) do if id==v.Individual then table.remove(offered,i);break end end
    pending=nil
end
confirm()
assert(people.recruit(nil,true) and #requests==2 and requests[1]~=requests[2])
confirm()
assert(not people.recruit(nil,true) and #requests==2)
print("two offers confirmed")
