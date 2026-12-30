local function k(x) return function() return x end end
local function iter(rows)
    return setmetatable(rows,{__call=function()
        local i=0
        return function() i=i+1;return rows[i] end
    end})
end
local rows=iter({{Index=1,Hash=11,TechnologyType="A"},{Index=2,Hash=12,TechnologyType="B"},
                 {Index=3,Hash=13,TechnologyType="C"}})
rows.A,rows.B,rows.C=rows[1],rows[2],rows[3]
GameInfo={Technologies=rows,TechnologyPrereqs=iter({{Technology="C",PrereqTech="A"}})}
local data={HasTech=k(false),CanResearch=function(_,i) return i==2 end,GetResearchCost=k(40),
    GetResearchProgress=function(_,i) return i==1 and 44 or 0 end}
local player={GetTechs=k(data)}
Players={[1]=player}
trial={seat=1,turn=186}
Game={GetLocalPlayer=k(1)}
gate=k(true)
local plan=dofile(arg[1])
local function pick() return plan(player,true,{C=20,B=2}) end
assert(pick().key=="B")
assert(plan(player,true,{C=20}).key=="B")
data.GetResearchProgress=function(_,i) return i==1 and 40 or 0 end
assert(pick().key=="B")
data.CanResearch=k(true)
assert(not pcall(pick))
data.GetResearchProgress=k(-1)
assert(not pcall(pick))
data.GetResearchProgress=k(0)
data.GetResearchCost=k(0)
assert(not pcall(pick))
data.GetResearchCost=k(40)
assert(pick().key=="A")
Game.GetLocalPlayer=k(0)
assert(not pcall(pick))
print("quote checks ok")
