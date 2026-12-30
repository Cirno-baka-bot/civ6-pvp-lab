"""用逐轮累加独立验证生产计划的两种求解实现。"""
from hashlib import sha256
from itertools import product
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
import unittest
import zipfile

from client.study import LIBRARY,MONUMENT,check,check_plan,eta


def count_turns(rate: int,need: int,events: list[tuple[int,int]]) -> int:
    turns=0
    while need>0:
        turns+=1
        need-=rate
        for tick,gain in events:
            if tick==turns:
                rate+=gain
    return turns


def compare(archive: Path | None=None) -> dict[str,int | str]:
    source=Path(__file__).with_name("client").joinpath("duo_study.lua").read_text(encoding="utf8")
    if archive:
        with zipfile.ZipFile(archive) as package:
            lua=package.read("PairTrial/PairTrial.lua").decode()
            if sha256(archive.read_bytes()).hexdigest()=="a36298d2a08e8270c52f62486ac1bd6b6534adf0239e9940e860d4f50e4c3bb2":
                archived=lua.split("local study=(function()\n",1)[1].split("\nend)()\nlocal empire=",1)[0]
                if sha256(archived.encode()).hexdigest()!="68a9e166772c2994646aa886be25add3463c32f6b9e34ee3356be5f4e0eee204":
                    raise ValueError("changed archived study source")
                source=archived
            if lua.count("local study=(function()\n"+source+"\nend)()")!=1:
                raise ValueError("different study module")
    program="""local trial={seat=0}
local m=(function()
"""+source+"""
end)()
local player={GetDiplomacy=function() return {IsAtWarWith=function() return true end} end}
local candidate={row={BuildingType="BUILDING_LIBRARY"},turns=1}
local fallback={}
assert(m.choose(player,{},{{candidate}},fallback)==fallback)
assert(m.recheck(player,{},candidate)==false)
local n=0
for line in io.lines() do
    local nums={}
    for v in line:gmatch("%d+") do nums[#nums+1]=tonumber(v) end
    local jobs={table.unpack(nums,7)}
    local rate,left,delay,gain,before,after=table.unpack(nums)
    assert(m.eta(rate,left,jobs)==before,line)
    assert(m.eta(rate,left,jobs,delay,gain)==after,line)
    n=n+1
end
print(n)
"""
    lines: list[str]=[]
    improved=0
    for rate,need,delay,gain,jobs in product(
            [64,255,256,385,512,768,1024,2560],
            [1,64,255,256,257,512,768,769,1024,1280,5120,5121,12800,15360,20000,25600],
            [1,2,3,4,5,8,16,45],[256,512],
            [[],[(1,512)],[(4,256)],[(4,512),(4,256)],[(5,512),(1,256)],[(10,256),(3,512),(5,256)]]):
        extra=jobs+[(delay,gain)]
        before=count_turns(rate,need,jobs)
        after=count_turns(rate,need,extra)
        if (eta(rate,need,jobs),eta(rate,need,extra))!=(before,after) or before<after:
            raise AssertionError((rate,need,extra))
        values=[rate,need,delay,gain,before,after]+[v for pair in jobs for v in pair]
        if before>after:
            check(MONUMENT,"study,"+",".join(map(str,values)),len(jobs)+1)
            improved+=1
        lines.append(" ".join(map(str,values)))
    with TemporaryDirectory() as tmp:
        script=Path(tmp)/"eta.lua"
        script.write_text(program,encoding="utf8")
        result=subprocess.run(["texlua",str(script)],input="\n".join(lines)+"\n",timeout=20,
                              capture_output=True,text=True)
        if result.returncode or result.stdout.strip()!=str(len(lines)):
            raise AssertionError(result.stdout[-300:]+result.stderr[-300:])
    return dict(module_sha256=sha256(source.encode()).hexdigest(),cases=len(lines),
                earlier=improved,same=len(lines)-improved,forecasts=2*len(lines),games=0)


class StudyTest(unittest.TestCase):
    @unittest.skipUnless(shutil.which("texlua"),"requires texlua")
    def test_should_match_direct_counting_with_simultaneous_and_deferred_completions(self) -> None:
        self.assertEqual(compare()["cases"],12288)

    def test_should_ignore_yields_on_the_completion_turn(self) -> None:
        self.assertEqual(eta(255,510,[(2,512)]),2)
        self.assertEqual(eta(255,511,[(2,512)]),3)
        self.assertEqual(eta(255,1021,[(2,512),(2,256)]),3)
        self.assertEqual(eta(1,99999999,[(99999999,512)]),99999999)

    def test_should_apply_permanent_bonus_to_queued_and_new_libraries_only_after_use(self) -> None:
        plan="study,512,12800,4,768,11,9,1,768"
        check_plan(LIBRARY,plan,2,hypatia=True)
        for item,bonus in [(MONUMENT,True),(LIBRARY,False)]:
            with self.assertRaises(ValueError):
                check_plan(item,plan,2,hypatia=bonus)
        with self.assertRaises(ValueError):
            check_plan(LIBRARY,"study,512,12800,4,768,13,10,1,512",2,hypatia=True)

    def test_should_reject_bad_schedules_and_extra_cities(self) -> None:
        for rate,need,events in [(0,1,[]),(1,-1,[]),(1,1,[(0,256)]),(1,1,[(4,-512)])]:
            with self.assertRaises(ValueError):
                eta(rate,need,events)
        check(MONUMENT,"study,512,5120,3,512,6,5,1,512",2)
        with self.assertRaises(ValueError):
            check(MONUMENT,"study,512,5120,3,512,6,5,1,512",1)
        with self.assertRaises(ValueError):
            check(LIBRARY,"study,512,5120,3,256,10,8",1)
