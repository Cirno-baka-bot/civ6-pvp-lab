-- Replay the turn 46 scout step. No operation may mark a tile before movement.
local function k(v) return function() return v end end
trial={seat=1,turn=46}
campaign={}
rallyWeights={2,1}
seatState={departed={},visits={}}
local x,y,moves=33,18,2
local u={GetOwner=k(1),GetUnitType=k(1),GetID=k(851976),IsReadyToMove=k(true),
    GetX=function() return x end,GetY=function() return y end,
    GetPlotId=function() return 40*y+x end,GetMovesRemaining=function() return moves end}
UnitManager={GetUnit=function(seat,id) assert(seat==1 and id==851976);return u end,
             RequestOperation=function(actor,op) assert(actor==u and op==4) end}
gate=k(true)
log=k(nil)
local send,observe=dofile(arg[1])
send(u,{kind="move",op=4,id=792,x=32,y=19,explore="0,0,0,3,21,5",score=41})
assert(observe()==false and not next(seatState.departed))
x,y=32,19
assert(observe()==false and not next(seatState.departed))
moves=1
assert(observe()==true)
local left=seatState.departed[851976]
assert(left and left[753] and not left[792],"scout origin unavailable to march")
assert(seatState.visits[792]==1 and not seatState.visits[753])
