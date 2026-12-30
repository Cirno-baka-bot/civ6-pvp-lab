"""独立树搜索、射击分配反例及 Python / Lua 打分一致性。"""
from pathlib import Path
from random import Random
import shutil
import subprocess
from tempfile import TemporaryDirectory
import unittest

from client.volley_pack import lua_rank
from client.eval_volley import play, summarize
from code_probe import Q,WORD,damage_counts,wound_q8
from volley_fit import dot,features,fit,options,oracle,sample

Menu=tuple[tuple[int | None,...],...]


def enumerate_shots(hp: tuple[int,...], menu: Menu) -> list[float]:
    """不使用训练程序的递归或记忆表，按单次伤害频数递归核对。"""
    def search(remaining: list[int], current: list[int]) -> list[float]:
        results: list[float]=[]
        for i in remaining:
            for j,d in enumerate(menu[i]):
                if d is None or current[j]==0:
                    continue
                power=d*Q+wound_q8(current[j])-wound_q8(hp[j])
                total=0.0
                for damage,weight in damage_counts(power).items():
                    now=current.copy()
                    now[j]=max(0,now[j]-damage)
                    other=search([s for s in remaining if s!=i],now)
                    total+=(int(now[j]==0)+max(other,default=0.0))*weight/WORD
                results.append(total)
        return results
    return search(list(range(len(menu))),list(hp))


def cross(weights: list[float],count: int) -> None:
    rng=Random(6743905)
    body=[lua_rank(weights)]
    for case in range(count):
        hp,menu=sample(rng,2+case%2)
        shots=options(hp,menu)
        terms=features(hp,menu)
        values=[dot(row,weights) for row in terms]
        winner=max(range(len(values)),key=lambda i:(values[i],terms[i][1]))
        tables=[f"{{unit={i},target={j},hp={hp[j]},delta={v}}}" for i,j,v in shots]
        body.append("do local rows={"+",".join(tables)+"} local pick=selectShot(rows)")
        body.append(f"assert(pick==rows[{winner+1}] and pick.method=='learned')")
        for j,val in enumerate(values):
            body.append(f"assert(math.abs(rows[{j+1}].score-({val}))<1e-8)")
        body.append("end")
    with TemporaryDirectory() as folder:
        lua=Path(folder)/"scores.lua"
        lua.write_text("\n".join(body),encoding="utf8")
        subprocess.run(["texlua",str(lua)],check=True,timeout=20)


class VolleyTests(unittest.TestCase):
    def test_save_flexible_shooter(self) -> None:
        hp=(30,30)
        grid=((0,0),(0,None))
        self.assertEqual(oracle(hp,grid),[1,1,1.25])
        self.assertEqual(oracle((30,),((0,),)),[0.5])
        self.assertEqual(oracle((1,),((10,),(10,),(10,))),[1,1,1])

    def test_exact(self) -> None:
        for hp,grid in [((41,59),((7,None),(-3,2),(None,4))),
                        ((29,71),((0,3),(-2,1))),
                        ((100,1),((-20,10),(None,10),(-16,None)))]:
            self.assertEqual(oracle(hp,grid),enumerate_shots(hp,grid))

    def test_guards(self) -> None:
        for hp,grid in [((0,),((1,),)),((1,),((None,),)),((1,),((11,),)),((1,),((True,),)),
                        ((1,),((2,3),)),((1,),((1,),)*4)]:
            with self.assertRaises(ValueError):
                oracle(hp,grid)
        with self.assertRaises(ValueError):
            lua_rank([float("nan")]*15)

    @unittest.skipUnless(shutil.which("texlua"), "requires texlua")
    def test_consistency(self) -> None:
        weights=fit(Random(78),48,set())
        cross(weights,80)

    @unittest.skipUnless(shutil.which("texlua"), "requires texlua")
    def test_full_chain_without_oracle(self) -> None:
        results=play([((30,30),((0,0),(0,None))),((1,),((1,),))],[0.0]*14+[1.0])
        self.assertEqual(results,[(1.0,1.25),(1.0,1.0)])
        self.assertEqual(summarize(results),dict(count=2,greedy=1.0,trained=1.125,better=1,worse=0,tied=1))
