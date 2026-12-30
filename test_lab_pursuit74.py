"""追击与行军的同局面反事实对照。"""
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest

from client.combat_table import _battle_rolls
from client.lab_fog74 import _audit, _board, _refit, _rows, _seen
from client.lab_pack74 import CLIENT, _FOG, _MODEL, _both, _candidate74, _module, _policy
from client.lab_pursuit74 import _cases, _compare, _death, _fit, _learn, _predict, _verify
from code_probe import Q, _surviving_hp, damage_counts, wound_q8
from strike_fit import reference
from test_duel import GAME


class PursuitTest(unittest.TestCase):
    def test_should_change_scoring_without_revealing_the_ambush(self) -> None:
        guns=[(1,2),(2,1),(3,0)]
        self.assertEqual(_seen(50,70,guns),_seen(50,70,[]))
        self.assertGreater(_board(50,70,guns).attack.death,_board(50,70,[]).attack.death)
        for bad in [[(1,0)],[(1,2),(1,2)],[(4,0)]]:
            with self.assertRaises(ValueError):
                _board(50,70,bad)

    @unittest.skipUnless(_MODEL.exists(),"requires frozen policy")
    def test_should_reproduce_fog_evaluation(self) -> None:
        result=_audit(74200,8192)
        self.assertTrue(0<result["hidden"]<8192)
        self.assertTrue(result["example"])
        path=_MODEL.with_name("fog-74.json")
        if path.exists():
            self.assertEqual(json.loads(json.dumps(result)),json.loads(path.read_bytes()))

    def test_should_reject_unverified_model(self) -> None:
        with self.assertRaises(ValueError):
            _module(b"{}")
        with self.assertRaises(ValueError):
            _both(b"{}")

    @unittest.skipUnless(GAME.is_dir() and _FOG.exists(),"requires frozen models")
    def test_should_reproduce_fog_training_and_new_seeds(self) -> None:
        data=_refit(GAME)
        self.assertTrue(data["passed"])
        self.assertEqual(json.loads(json.dumps(data)),json.loads(_FOG.read_bytes()))

    @unittest.skipUnless(GAME.is_dir() and _FOG.exists(),"requires local rules and models")
    def test_should_match_lua_on_all_held_examples_and_ignore_hidden_units(self) -> None:
        raw=_MODEL.read_bytes()
        tree=json.loads(raw)["tree"]
        with TemporaryDirectory() as temp:
            module,policy,script,rows=[Path(temp)/p for p in ("tree.lua","policy.lua","full.lua","cases.txt")]
            module.write_bytes(_both(_FOG.read_bytes()))
            policy.write_bytes(_policy())
            full=_candidate74(GAME)["PairTrial.lua"]
            self.assertEqual(full.count(policy.read_bytes()),1)
            script.write_bytes(full)
            with rows.open("w",encoding="ascii") as stream:
                for i,name in enumerate(("rear","river","dense")):
                    for r in _cases(74100+i,8192,name):
                        print(*r.features,0,int(_predict(tree,r.features)),file=stream)
                fog=json.loads(_FOG.read_bytes())["tree"]
                for seed in (74400,74500):
                    for r in _rows(seed,16384,fog)[0]:
                        print(*r.features,1,int(_predict(fog,r.features)),file=stream)
            run=subprocess.run(["texlua",str(CLIENT/"test_pursuit74.lua"),str(module),str(policy),
                                str(script),str(rows)],capture_output=True,text=True,timeout=20)
            self.assertEqual(run.returncode,0,run.stdout+run.stderr)
            self.assertIn("pursuit ok",run.stdout)

    def test_should_separate_health_and_keep_the_seed_reproducible(self) -> None:
        train=_cases(47,256,"train")
        self.assertEqual(train,_cases(47,256,"train"))
        self.assertTrue(all(row.features[0]%5!=0 for row in train))
        for split in ("rear","river","dense"):
            held=_cases(47,128,split)
            self.assertTrue(all(r.features[0]%5==0 for r in held))
            for row in held:
                for action in (row.attack,row.march):
                    self.assertTrue(0<=action.kill<=1 and 0<=action.death<=1)
        with self.assertRaises(ValueError):
            _cases(47,10,"wrong")
        with self.assertRaises(ValueError):
            _learn([])

    @unittest.skipUnless(GAME.is_dir(),"requires active rules")
    def test_should_reproduce_model_and_beat_fixed_choices_on_all_splits(self) -> None:
        data=_fit(GAME)
        self.assertTrue(data["passed"])
        for results in data["held"].values():
            self.assertGreaterEqual(results["best"]["net"],results["learned"]["net"])
            self.assertLess(results["learned"]["deaths"],results["attack"]["deaths"])
        model=Path(__file__).parent/"runs/pursuit-74.json"
        if model.is_file():
            self.assertEqual(json.loads(json.dumps(data)),json.loads(model.read_bytes()))

    @unittest.skipUnless(GAME.is_dir(),"requires XP2 and active rules")
    def test_should_match_installed_rules(self) -> None:
        _verify(GAME)

    def test_should_match_turn_203_melee_check_and_reject_invalid_rows(self) -> None:
        hits,counters=_battle_rolls(5582),_battle_rolls(-5582)
        self.assertEqual((hits[6],counters[6]),(70,13))
        row=_compare(60,62,5582,2,1,0)
        self.assertIsNotNone(row)
        self.assertEqual(row.features[2:4],(3221225472,0))
        self.assertEqual(row.attack.kill,0.75)
        self.assertIsNone(_compare(1,100,0,0,0,0))
        for fields in [(0,62,5582,1,2,0),(60,62,5582,6,2,0),(60,62,5582,1,-1,0)]:
            with self.assertRaises(ValueError):
                _compare(*fields)

    def test_should_match_explicit_shots_and_recompute_wounds(self) -> None:
        def shots(a: int,b: int) -> list[tuple[int,int]]:
            return list(damage_counts(-15*Q-wound_q8(b)+wound_q8(a)).items())
        for own in (24,37,45):
            expected=0
            for hit,weight in shots(own,78):
                left=own-hit
                if left<=0:
                    expected+=weight*65536
                else:
                    expected+=weight*sum(n for h,n in shots(left,100) if h>=left)
            self.assertAlmostEqual(_death(own,78,1),expected/2**32)

    def test_should_charge_support_only_at_actual_destination(self) -> None:
        row=_compare(27,70,22*Q,1,0,0)
        hits,counters=_battle_rolls(22*Q),_battle_rolls(-22*Q)
        expected=0
        for i,n in enumerate(reference()):
            a,b=_surviving_hp(27,70,hits[i//12],counters[i%12])
            if a:
                shots=damage_counts(-15*Q-wound_q8(b or 100)+wound_q8(a))
                expected+=n*sum(w for h,w in shots.items() if h>=a)
            else:
                expected+=n*65536
        self.assertAlmostEqual(row.attack.death,expected/2**48)
        self.assertEqual(_death(1,0,0),0)
        self.assertEqual(_death(0,0,0),1)
