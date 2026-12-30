"""对照排列枚举与 Lua 在密集和稀疏选址距离题中的首步排序。"""
from itertools import permutations
import json
from pathlib import Path
from random import Random
import shutil
import subprocess
from tempfile import TemporaryDirectory
import unittest

from builder_fit import builder_menu,fit_routes,route_scores,sample_route
from client.train_builder import rank

Task=tuple[tuple[int,...],tuple[tuple[int,...],...],int]


def brute(first: tuple[int,...],dist: tuple[tuple[int,...],...],charges: int) -> list[int]:
    results=[999]*len(first)
    for order in permutations(range(len(first)),min(len(first),charges)):
        now=total=first[order[0]]
        for a,b in zip(order,order[1:]):
            now+=dist[a][b]
            total+=now
        results[order[0]]=min(results[order[0]],total)
    return results


def sparse(count: int) -> list[Task]:
    def gap(x: int,y: int) -> int:
        return max(abs(x),abs(y),abs(x+y))
    cells=[(x,y) for x in range(-5,6) for y in range(-5,6) if 0<gap(x,y)<=5]
    rng=Random(96)
    cases: list[Task]=[]
    for _ in range(count):
        coords=rng.sample(cells,rng.randint(3,8))
        cases.append((tuple(gap(x,y) for x,y in coords),
                      tuple(tuple(gap(x-a,y-b) for a,b in coords) for x,y in coords),3))
    return cases


def cross_routes(weights: list[int],cases: list[Task]) -> dict[str,int]:
    def table(obj: tuple) -> str:
        return json.dumps(obj).replace("[","{").replace("]","}")
    parts=[rank(weights)]
    nearest=learned=better=worse=0
    for task in cases:
        first,grid,k=task
        xs,ys=builder_menu(*task)
        if ys!=brute(*task):
            raise ValueError("completion distance mismatch")
        scores=route_scores(xs,weights)
        raw=max(range(len(xs)),key=scores.__getitem__)
        old=min(range(len(xs)),key=first.__getitem__)
        checked=min(range(len(xs)),key=lambda i:(ys[i],-scores[i]))
        nearest+=int(ys[old]==min(ys))
        learned+=int(ys[raw]==min(ys))
        better+=int(ys[raw]<ys[old])
        worse+=int(ys[raw]>ys[old])
        parts.append(f"do local x,y,s,c=route({table(first)},{table(grid)},{k})")
        parts.append(f"assert(x=={checked+1} and y=={raw+1})")
        for j,val in enumerate(scores):
            parts.append(f"assert(s[{j+1}]=={val} and c[{j+1}]=={ys[j]})")
        parts.append("end")
    with TemporaryDirectory() as folder:
        path=Path(folder)/"route.lua"
        path.write_text("\n".join(parts),encoding="utf8")
        subprocess.run(["texlua",str(path)],check=True,timeout=25)
    return dict(samples=len(cases),nearest=nearest,learned=learned,better=better,worse=worse)


class RouteTests(unittest.TestCase):
    def test_should_handle_single_charge_and_disconnected_input(self) -> None:
        self.assertEqual(builder_menu((4,),((0,),),3)[1],[4])
        self.assertEqual(builder_menu((1,2),((0,3),(3,0)),1)[1],[1,2])
        for task in [((0,),((0,),),3),((1,),((0,),),True),((2,),((0,),),0),
                     ((2,1),((0,1),(2,0)),3),((2,2),((0,-1),(-1,0)),2)]:
            with self.assertRaises(ValueError):
                builder_menu(*task)
        for bad in ([0]*6,[1]*5,[1.5]*6):
            with self.assertRaises(ValueError):
                rank(bad)

    @unittest.skipUnless(shutil.which("texlua"),"requires texlua")
    def test_should_match_independent_permutations_and_lua(self) -> None:
        seen: set[tuple]=set()
        weights=fit_routes(256,seen)
        rng=Random(83)
        tasks=[sample_route(rng,seen) for _ in range(120)]
        self.assertEqual(len(seen),376)
        self.assertEqual(cross_routes(weights,tasks+sparse(120))["samples"],240)
