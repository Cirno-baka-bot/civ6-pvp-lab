"""检验最后一步的可见信息、动作排序和旧模型对照。"""
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from client.lab_escape75 import _HOME, _STEPS, _Menu, _draw, _fit, _menu, _rules, _select
from client.lab_confirm75 import _confirm, _trees
from client.lab_pack74 import _MODEL
from client.lab_pack75 import CLIENT, _REPORT, _candidate75, _decision, _module, _scorer
from client.lab_pursuit74 import _Point, _distance, _predict
from test_duel import GAME


class EscapeTest(unittest.TestCase):
    def test_should_refuse_altered_evaluation(self) -> None:
        with self.assertRaises(ValueError):
            _scorer(b"{}")

    @unittest.skipUnless(GAME.is_dir() and _REPORT.is_file(),"requires local game and held results")
    def test_should_reproduce_policy_selection(self) -> None:
        report=_confirm(GAME)
        self.assertEqual(report,json.loads(_REPORT.read_bytes()))
        self.assertEqual(report["summary"]["clear"]["selected"],"expanded")
        self.assertEqual(report["summary"]["fog"]["selected"],"refit")

    @unittest.skipUnless(GAME.is_dir() and _REPORT.is_file(),"requires local game and held results")
    def test_should_recheck_steps_and_match_lua(self) -> None:
        with TemporaryDirectory() as temp:
            module,policy,script,rows=[Path(temp)/p for p in ("escape.lua","policy.lua","full.lua","cases.txt")]
            module.write_bytes(_module())
            policy.write_bytes(_decision())
            full=_candidate75(GAME)["PairTrial.lua"]
            self.assertEqual(full.count(policy.read_bytes()),1)
            script.write_bytes(full)
            with rows.open("w",encoding="ascii") as out:
                trees=(json.loads(_MODEL.read_bytes())["tree"],_trees()["fog"])
                def record(own: int,target: int,guns: tuple[_Point,...],steps: list[_Point],
                           hold: bool,fog: bool) -> _Menu | None:
                    row=_menu(own,target,guns,steps,hold,fog)
                    if row is not None:
                        visible=[g for g in guns if not fog or _distance(g,_HOME)<=2]
                        counts=[sum(_distance(p,g)<=2 for g in visible) for p in steps]
                        chase=_predict(trees[int(fog)],row.safer.features)
                        expected=7 if chase else 6 if row.step==_HOME else steps.index(row.step)+1
                        print(int(hold),int(fog),expected,*row.original.features[:6],*counts,file=out)
                    return row
                with patch("client.lab_escape75._menu",new=record):
                    for fog in (False,True):
                        _draw(75300,65536,fog,False)
            run=subprocess.run(["texlua",str(CLIENT/"test_escape75.lua"),str(module),str(policy),
                                str(script),str(rows)],capture_output=True,text=True,timeout=25)
            self.assertEqual(run.returncode,0,run.stdout+run.stderr)
            self.assertIn("escape ok",run.stdout)

    @unittest.skipUnless(GAME.is_dir(),"requires local XP2")
    def test_should_match_active_movement_rules(self) -> None:
        _rules(GAME)

    def test_should_avoid_occupied_and_unlisted_steps(self) -> None:
        self.assertEqual(_select(((0,2),),[(0,1),(-1,0)],False,False),(-1,0))
        self.assertEqual(_select((),list(_STEPS),False,True),_STEPS[0])
        self.assertEqual(_select((),list(_STEPS),True,True),_HOME)
        for steps in [[],[(1,0)],[(0,1),(0,1)],[(0,2)],[(0,0)]]:
            with self.assertRaises(ValueError):
                _select((),steps,True,False)
        with self.assertRaises(ValueError):
            _select(((0,1),),[(0,1)],True,False)

    def test_should_hide_outside_guns_until_scoring(self) -> None:
        route=[(-1,0),(0,-1)]
        hidden=((-3,0),(-3,1),(-3,2))
        a=_menu(50,70,(),route,False,True)
        b=_menu(50,70,hidden,route,False,True)
        self.assertEqual(a.step,b.step)
        self.assertEqual(a.original.features,b.original.features)
        self.assertEqual(a.safer.features,b.safer.features)
        self.assertLess(a.original.march.death,b.original.march.death)
        self.assertEqual(_menu(50,70,hidden,route,False,False).step,(0,-1))

    def test_should_share_underlying_cases_for_both_visibility_modes(self) -> None:
        clear,fog=(_draw(75310,256,v,False) for v in (False,True))
        self.assertEqual([r.route for r in clear],[r.route for r in fog])
        for x,y in zip(clear,fog,strict=True):
            self.assertEqual(x.original[1:],y.original[1:])
            self.assertEqual(x.original.features[0]%5,0)
            self.assertLessEqual(x.safer.march.death,x.original.march.death)
            self.assertEqual(x.original.attack,x.safer.attack)

    @unittest.skipUnless(GAME.is_dir(),"requires local rules")
    def test_should_reproduce_training_and_held_results(self) -> None:
        model=Path(__file__).parent/"runs/escape-75.json"
        data=_fit(GAME)
        self.assertEqual(data["use"],dict(clear="refit",fog="refit"))
        if model.is_file():
            self.assertEqual(json.loads(model.read_bytes()),json.loads(json.dumps(data)))
