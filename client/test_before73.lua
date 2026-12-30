local function k(v) return function() return v end end
trial={turn=202,seat=0}
gate=k(true)
local unit={GetOwner=k(0),IsReadyToMove=k(true),GetID=k(77),GetX=k(11),GetY=k(18),
    GetMovesRemaining=k(3),GetAttacksRemaining=k(1),GetUnitType=k(2)}
GameInfo={Units={[2]={UnitType="UNIT_INFANTRY"}}}
local move={kind="move",advance="77,690,690,1",x=10,y=17}
local hit={kind="melee",target=11,x=12,y=18,kill=1,loss=0}
local count=0
fight={choose=function(s,t,u)
    assert(s==0 and t==202 and u==unit)
    count=count+1
    return hit
end}
local choose=dofile(arg[1])
trial.seat=1
assert(choose(unit,move)==move and count==0)
trial.seat=0
assert(choose(unit,move)==hit and count==1)
if arg[2] then
    local strict=dofile(arg[2])
    hit.kill=3221225472
    assert(strict(unit,move)==move)
    hit.kill=4294967296
    assert(strict(unit,move)==hit)
    hit.kill=1
end
hit.loss=2
assert(not choose(unit,move))
fight.choose=k(nil)
assert(choose(unit,move)==move)
fight.choose=function() return nil,"disabled" end
local result,why=choose(unit,move)
assert(not result and why=="disabled")
unit.GetAttacksRemaining=k(0)
assert(choose(unit,move)==move)
gate=k(false)
assert(not choose(unit,move))
print("before march ok")
