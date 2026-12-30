"""开拓者的可见路径、间距代理与留出分离。"""
import unittest
from pathlib import Path
from random import Random
import shutil
import subprocess
from tempfile import TemporaryDirectory

from client.train_settler import ROOT
from settler_fit import CAPS,Ground,Route,Step,fit


def map_probe(body: str,parts: list[object],sample: int) -> int:
    """在同一批可见地形和空单位图层上执行实验包整个拓城选步。"""
    client=ROOT/"client"
    scout,planner,empire=[(client/name).read_text(encoding="utf8") for name in
                          ("duo_scout.lua","settler_rank.lua","duo_empire.lua")]
    if any(body.count(s)!=1 for s in (scout,planner,empire)):
        raise ValueError("packaged route code changed")
    code="\n".join(("local scout,allowed=(function()",scout,"end)()","local settler=(function()",
                    planner,"end)()","local empire=(function()",empire,"end)()"))
    script=(client/"test_settler_map.lua").read_text(encoding="utf8").replace("-- CONTROLLER",code)
    ground=Ground(*parts)
    width=int(parts[0])
    def key(i: int) -> int:
        return i%width+256*(i//width)
    lines: list[str]=[]
    for start in Random(177932).sample(sorted(ground.land),sample):
        for homes in ground.origins(start):
            distances=[ground.distance((c,)) for c in homes]
            for radius in (2,3):
                task=Route(ground,homes,radius)
                visits: dict[int,int]={}
                def trace(now: int,options: list[Step],chosen: int) -> None:
                    seen={now}
                    for _ in range(radius):
                        seen.update({j for i in seen for j in ground.near[i]})
                    visible=(seen&ground.land)-set(homes)|{now}
                    rows: list[str]=[]
                    for i in sorted(visible):
                        edges=[key(j) if j in visible else 65536 for j in ground.near[i]]
                        values=[key(i),visits.get(i,0),*(d.get(i,4) for d in distances),*edges]
                        rows.append(",".join(map(str,values)))
                    centers=",".join(str(key(i)) for i in homes)
                    lines.append(f"{key(now)}:{key(chosen)}:{centers}:"+"/".join(rows))
                    visits[chosen]=visits.get(chosen,0)+1
                task.walk(None,trace,search=True)
    with TemporaryDirectory() as temp:
        path=Path(temp)/"check.lua"
        path.write_text(script,encoding="utf8")
        result=subprocess.run(["texlua",str(path)],input="\n".join(lines)+"\n",capture_output=True,
                              text=True,timeout=40)
    if result.returncode or not lines or result.stdout.strip()!=str(len(lines)):
        raise ValueError("route mismatch "+result.stdout[:300]+result.stderr[:300])
    return len(lines)


class SettlerTest(unittest.TestCase):
    @unittest.skipUnless(shutil.which("texlua"),"requires texlua")
    def test_should_match_full_lua_route_from_visible_plot_graph_only(self) -> None:
        client=ROOT/"client"
        body="\n".join((client/n).read_text(encoding="utf8") for n in
                       ("duo_scout.lua","settler_rank.lua","duo_empire.lua"))
        parts: list[object]=[14,10,True,[i for i in range(140) if i%5!=2],[0]]
        self.assertGreater(map_probe(body,parts,12),100)
        with self.assertRaises(ValueError):
            map_probe("",parts,1)

    def test_should_use_only_visible_shortcuts_and_match_when_no_exit_is_in_sight(self) -> None:
        rng=Random(112046)
        improved=0
        for j in range(100):
            land=[i for i in range(180) if i==75 or rng.random()<0.55]
            g=Ground(15,12,j%2==0,land,[75])
            for homes in g.origins(75):
                for radius in (2,3):
                    case=Route(g,homes,radius)
                    old=case.walk(None)
                    new=case.walk(None,search=True)
                    self.assertEqual(old[:2],new[:2])
                    self.assertLessEqual(case.cost(new),case.cost(old))
                    if case.cost(new)<case.cost(old):
                        improved+=1
        self.assertGreater(improved,0)
        with self.assertRaises(ValueError):
            case.walk([1]*7,search=True)

    def test_should_distinguish_land_walk_and_hex_range_on_wrapped_map(self) -> None:
        g=Ground(10,5,True,[20,29,28,27,26],[20])
        case=Route(g,(20,),3)
        self.assertEqual(case.shortest(),4)
        self.assertEqual(case.walk(None),[20,29,28,27,26])
        self.assertEqual(Route(g,(20,26),3).shortest(),None)
        self.assertEqual(Route(g,(20,26),3).cost([20]),13)

    def test_should_ignore_terrain_hidden_beyond_the_current_view(self) -> None:
        for radius in (2,3):
            a=Ground(12,6,False,[26,27,28,29,30],[26])
            b=Ground(12,6,False,[26,27,28,29],[26])
            self.assertEqual(Route(a,(26,),radius).menu(26),Route(b,(26,),radius).menu(26))
            self.assertNotEqual(Route(a,(26,),radius).shortest(),Route(b,(26,),radius).shortest())

    def test_should_keep_factors_bounded_and_skip_reentry_into_home(self) -> None:
        g=Ground(14,12,False,list(range(168)),[90])
        for radius in (2,3):
            task=Route(g,(90,),radius)
            for origin in g.land:
                for step in task.menu(origin):
                    self.assertNotEqual(step.tile,90)
                    self.assertTrue(all(0<=x<=y for x,y in zip(step.factors,CAPS[:-1],strict=True)))
        self.assertEqual(task.shortest(),4)
        self.assertEqual(task.cost(task.walk(None)),4)

    def test_should_reject_bad_origin_and_unreachable_training_set(self) -> None:
        g=Ground(5,5,True,[0,1],[0])
        for homes,radius in [((0,),1),((2,),3),((0,0),2),((),2)]:
            with self.assertRaises(ValueError):
                Route(g,homes,radius)
        with self.assertRaises(ValueError):
            fit([g])
