"""独立枚举预算约束及最优集合。"""
from itertools import combinations
from pathlib import Path
from random import Random
import shutil
import subprocess
from tempfile import TemporaryDirectory
import unittest

from client.upgrade_pack import audit,embedded,module
from upgrade_fit import Budget,Quote,fit,gain,plan,sample,slot


class Upgrade(unittest.TestCase):
    def test_should_reject_wrong_unit_or_overspending_in_log(self) -> None:
        w=[20]*10+[35]*10
        key="6,UNIT_WARRIOR,UNIT_SWORDSMAN"
        goal="55,2,20,10/5,1,100,30,0/6,2,100,55,10"
        self.assertEqual(audit(w,key,goal),(6,"6,UNIT_SWORDSMAN,0,10"))
        self.assertEqual(embedded(module(w).encode()),w)
        for bad in (goal.replace("55,2","54,2"),goal.replace("55,2","55,1"),
                    goal.replace("20,10","19,10"),goal+"/6,2,100,55,10"):
            with self.assertRaises(ValueError):
                audit(w,key,bad)
        with self.assertRaises(ValueError):
            audit(w,"5,UNIT_SLINGER,UNIT_ARCHER",goal)

    @unittest.skipUnless(shutil.which("texlua"),"requires texlua")
    def test_should_match_lua_under_varied_unit_quotes(self) -> None:
        rng=Random(711)
        weights=fit(per_slot=128)
        menus: list[tuple[list[Quote],Budget]]=[]
        for _ in range(512):
            menu,b=sample(rng,rng.randint(1,9))
            menus.append(([q._replace(cost=rng.randint(0,120)) for q in menu],b))
        self.assertEqual(check_lua(weights,menus),len(menus))

    def test_should_match_exhaustive_choices_without_respending_gold_or_iron(self) -> None:
        rng=Random(20261229)
        w=fit(per_slot=24)
        for _ in range(256):
            menu,b=sample(rng,rng.randint(1,8))
            valid: list[tuple[int,int,int,int,tuple[int,...]]]=[]
            for n in range(len(menu)+1):
                for group in combinations(menu,n):
                    price=sum(q.cost for q in group)
                    metal=sum(q.iron for q in group)
                    upkeep=sum(q.kind for q in group)
                    if group and (price>b.gold or b.gold-price+b.income-upkeep<0
                                  or metal>max(0,b.stock-b.reserved)):
                        continue
                    valid.append((-sum(w[slot(q)] for q in group),price,metal,upkeep,tuple(q.unit for q in group)))
            rng.shuffle(menu)
            self.assertEqual(plan(menu,b,w),min(valid)[-1])

    def test_should_reserve_queue_then_allow_an_archer_without_iron(self) -> None:
        archer=Quote(5,1,100,30,0)
        sword=Quote(6,2,100,55,10)
        w=[20]*10+[35]*10
        self.assertEqual(plan([archer,sword],Budget(55,2,20,10),w),(6,))
        self.assertEqual(plan([archer,sword],Budget(55,1,20,10),w),(5,))
        self.assertEqual(plan([archer,sword],Budget(55,2,19,10),w),(5,))
        self.assertEqual(plan([archer,sword],Budget(30,1,0,10),w),(5,))
        self.assertEqual(plan([archer,sword],Budget(30,0,5,10),w),())
        self.assertEqual(plan([archer,sword,archer._replace(unit=1)],Budget(60,2,30,10),w),(1,5))
        for row in (archer,archer._replace(unit=1,hp=0),sword._replace(cost=-1),archer._replace(unit=1,iron=1)):
            with self.assertRaises(ValueError):
                plan([archer,row],Budget(100,10,50,0),w)

    def test_should_only_assign_extra_range_to_archer(self) -> None:
        q=Quote(1,1,100,25,0)
        self.assertGreater(gain(q,90,True,1),gain(q,90,False,1))
        q=q._replace(kind=2)
        self.assertEqual(gain(q,60,False,1),gain(q,60,True,1))
        self.assertEqual(fit(per_slot=8),fit(per_slot=8))
        with self.assertRaises(ValueError):
            gain(q,59,False,1)


def check_lua(weights: list[int],menus: list[tuple[list[Quote],Budget]]) -> int:
    script="local choose=(function()\n"+module(weights)+"\nend)()\n"+"""
local count=0
for line in io.lines() do
    local v,menu={},{}
    for word in line:gmatch("-?%d+") do v[#v+1]=tonumber(word) end
    for i=6,#v,5 do
        table.insert(menu,1,{id=v[i],kind=v[i+1],hp=v[i+2],cost=v[i+3],iron=v[i+4]})
    end
    local row=choose(menu,v[2],v[3],v[4],v[5])
    assert((row and row.id or -1)==v[1],line)
    count=count+1
end
print(count)
"""
    lines: list[str]=[]
    for menu,b in menus:
        selected=plan(menu,b,weights)
        values=[selected[0] if selected else -1,*b,*(x for q in menu for x in q)]
        lines.append(",".join(map(str,values)))
    with TemporaryDirectory() as folder:
        file=Path(folder)/"choose.lua"
        file.write_text(script,encoding="utf8")
        result=subprocess.run(["texlua",str(file)],input="\n".join(lines)+"\n",text=True,
                              capture_output=True,timeout=30)
        if result.returncode:
            raise ValueError(result.stdout[-400:]+result.stderr[-400:])
        return int(result.stdout.strip())
