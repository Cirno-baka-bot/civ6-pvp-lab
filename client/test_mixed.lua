local decide=dofile("client/mixed_rank.lua")
local function row(id,p,eff)
    return {unit=id,target=id+10,hp=70,p=p,mean=40,effective=eff,delta=10,
        shooterKind="UNIT_ARCHER",targetKind="UNIT_WARRIOR"}
end
local base,second=row(1,0.5,30),row(2,0,40)
base.method,base.sources,base.targets="single",2,2
second.targetKind="UNIT_CROSSBOWMAN"
local rows={base,second}
local w={0,0,0,0,0,0,1,0}
local pick,used=decide(rows,base,w)
assert(used and pick==second and pick.sources==2 and pick.targets==2 and pick.method=="single")
base.p=1
assert(decide(rows,base,w)==base)
base.p=0.5
for _,case in ipairs({{"upper",8832},{"targetKind","UNIT_SCOUT"},{"shooterKind","UNIT_SLINGER"},
    {"delta",-31},{"delta",38}}) do
    local key,value=table.unpack(case)
    local old=second[key]
    second[key]=value
    local same,eligible=decide(rows,base,w)
    assert(not eligible and same==base)
    second[key]=old
end
for _,case in ipairs({{"sources",1},{"sources",6},{"targets",1},{"targets",7},{"method","learned"}}) do
    local key,value=table.unpack(case)
    local old=base[key]
    base[key]=value
    local same,eligible=decide(rows,base,w)
    assert(not eligible and same==base)
    base[key]=old
end
print("mixed ok")
