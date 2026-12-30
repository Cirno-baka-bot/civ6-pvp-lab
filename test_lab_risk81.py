"""本席炮兵受损时间、候选选取和实机回执。"""
from collections import Counter
import json
from pathlib import Path
import subprocess
import unittest

from client.lab_risk81 import _Exposure, _bucket, _delta, _fit, _history, _load, _script, _train
from client.lab_route81 import _audit, _receipts, _verify_menu
from test_duel import GAME
from test_lab_branch94 import _syntax

_REPORT=Path("runs/risk-handoff-81.json")
_FOLDER=Path("runs/local-81a/long")


class RouteTest(unittest.TestCase):
    def test_should_align_damage_with_second_players_next_hand(self) -> None:
        hits=Counter({(131,9):32,(132,9):31})
        self.assertEqual(_delta(hits,130,1,9,0,0),32)
        self.assertEqual(_delta(hits,131,1,9,0,32),31)
        self.assertEqual(_delta(hits,132,1,9,32,63),0)
        self.assertEqual(_delta(hits,131,0,9,0,32),32)
        self.assertIsNone(_delta(hits,130,1,9,0,68))

    def test_should_keep_history_private_and_lagged(self) -> None:
        rows=_history([(5,1,2,700,32),(6,0,3,700,31),(6,1,4,700,0),(9,1,4,700,-5)])
        self.assertEqual([r.age for r in rows],[0,0,1,4])
        stacked=_history([(1,1,1,99,20),(1,1,2,99,0),(2,1,3,99,0)])
        self.assertEqual([r.age for r in stacked],[0,0,1])
        self.assertEqual([_bucket(i) for i in (0,1,2,4,5,8,9)],[0,1,2,2,3,3,0])
        with self.assertRaises(ValueError):
            _bucket(-1)
        with self.assertRaises(ValueError):
            _history([(2,2,4,700,15)])

    def test_should_ignore_noisy_or_empty_age_bands(self) -> None:
        safe=_Exposure(1,0,1,44,0,0)
        groups={key:[safe]*50+[safe._replace(age=1,loss=16)]*5+[safe._replace(age=5)]*5
                for key in ("a","b")}
        self.assertEqual(_fit(groups)["avoid"],[1])
        with self.assertRaises(ValueError):
            _fit({"a":[safe]})

    def test_should_check_original_choice_and_forbid_wrong_seat_memory(self) -> None:
        menu=[(700,22,2),(698,7,0)]
        _verify_menu(menu,699,700,698,133,1,{(1,700):131})
        for old,new,seat in ((700,700,1),(700,None,1),(698,698,1),(700,698,0)):
            with self.assertRaises(ValueError):
                _verify_menu(menu,699,old,new,133,seat,{(1,700):131})

    def test_should_not_accept_unconfirmed_idle_or_modified_receipt(self) -> None:
        rows=["PairTrial: PAIR5|4|132|1|begin","PairTrial: Loss81|132|1|9|700|0|31",
              "PairTrial: Route81|132|1|9|UNIT_BOMBARD|699|700|skip|700,-94,1",
              "PairTrial: PAIR5|6|132|1|observed|skip|9,19,17,19,17"]
        self.assertEqual(len(_receipts(rows)[1]),1)
        for bad in (rows[:-1],[*rows[:-1],rows[-1].replace("skip","move")],rows[1:]):
            with self.assertRaises(ValueError):
                _receipts(bad)

    def test_should_execute_lua_observations_and_choices(self) -> None:
        result=subprocess.run(["texlua","client/test_lab_risk81.lua"],check=True,
                              timeout=10,capture_output=True)
        self.assertEqual(result.stdout.splitlines()[-1],b"ok")

    @unittest.skipUnless(GAME.is_dir() and _REPORT.is_file(),"local training runs")
    def test_should_reproduce_model_and_prove_executed_script_unchanged(self) -> None:
        report=_REPORT.read_bytes()
        self.assertEqual(json.loads(json.dumps(_train(GAME))),json.loads(report))
        script=_script(Path("runs/local-80a/long/PairTrial.lua").read_bytes(),report)
        self.assertEqual(script,(_FOLDER/"PairTrial.lua").read_bytes())
        _syntax(script)
        with self.assertRaises(ValueError):
            _script(script,report)
        rows,_=_load(GAME,"80a")
        self.assertIn(_Exposure(131,1,6684723,700,1,31),rows)
        self.assertIn(_Exposure(133,1,6684723,700,2,34),rows)

    @unittest.skipUnless(GAME.is_dir() and (_FOLDER/"Lua.log").is_file(),"finished local replay")
    def test_should_validate_matched_trials(self) -> None:
        d=_audit(GAME,_FOLDER)
        self.assertEqual(d["common"],411)
        self.assertEqual(d["changes"][0][2:7],["6684723","UNIT_BOMBARD","699","700","skip"])
        self.assertGreater(d["before_split"],0)
        self.assertEqual(d["unconfirmed"],[])
        self.assertEqual(d["menus"],139)
        self.assertEqual(len(d["changes"]),1)
        for choice,loss,shots,taken in (("original",65,[],591),("candidate",31,[2,6,16,20],528)):
            branch=d[choice]
            self.assertEqual(branch["trajectory"][6684723][-1][2],loss)
            self.assertEqual([r[3] for r in branch["siege"] if r[1]==6684723],shots)
            self.assertEqual(branch["damage"][1]["unit_damage_taken"],taken)
