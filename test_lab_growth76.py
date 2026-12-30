"""十回合城市增长的时序、可见输入和离线复核。"""
from dataclasses import replace
import hashlib
import json
from pathlib import Path
from random import Random
import subprocess
from tempfile import TemporaryDirectory
import unittest

from client.lab_growth76 import _Case, _View, _compare, _curve, _experiment, _plan, _predict, _score
from client.lab_fast76 import _compact, _compile, _fit_fast, _ratings, _reference, _run, _winner
from code_probe import Q
from food_probe import _City
from test_duel import GAME

_CITY=_City(2,11*Q,6*Q,2*Q,Q,8,1,1,5*Q,(1,2))
_VIEW=_View(_CITY,((3,0),(1,3)),((2,2),(1,0)),"UNIT_SETTLER",5*Q,5*Q)


class GrowthTest(unittest.TestCase):
    def test_should_charge_settler_before_growth_and_only_once(self) -> None:
        prediction=_predict(_plan(_VIEW,"steady"))
        self.assertEqual(prediction[0],(2,6*Q))
        self.assertEqual(prediction[1],(2,8*Q))
        self.assertEqual(_plan(_VIEW._replace(rate=0),"steady").when,11)

    def test_should_apply_food_and_housing_only_on_completion(self) -> None:
        city=_City(3,3*Q,10*Q,4*Q,Q//4,3,2,2,5*Q,())
        view=_VIEW._replace(city=city,item="BUILDING_GRANARY",remaining=6*Q)
        trace=_predict(_plan(view,"steady"))
        self.assertEqual(trace[:3],((3,4*Q),(3,9*Q),(3,14*Q)))

    def test_should_rank_visible_yields_without_future_labels(self) -> None:
        self.assertEqual(_curve(_VIEW,(0,0,0))[11],3*Q)
        self.assertEqual(_curve(_VIEW,(5,0,1))[11],Q)
        path=_predict(_plan(_VIEW,"rank",(5,0,1)))
        row=_Case((1,0,1),_VIEW,path)
        self.assertEqual(_compare([row],(5,0,1))["first_errors"],[])
        changed=row._replace(actual=((0,0),*path[1:]))
        self.assertEqual(_compare([changed],(5,0,1))["first_errors"][0]["predicted"],path[0])
        with self.assertRaises(ValueError):
            _score([row],[],10)
        with self.assertRaises(ValueError):
            _plan(_VIEW,"bad")

    def test_should_match_every_tick_of_native_batches(self) -> None:
        rng=Random(7600)
        views=[_VIEW,_VIEW._replace(city=replace(_CITY,pop=1,net=-2*Q,stored=0)),
               _VIEW._replace(city=replace(_CITY,stored=300*Q,net=22*Q)),
               _VIEW._replace(city=replace(_CITY,pop=15,stored=0,net=-60*Q),remaining=50*Q)]
        for _ in range(84):
            pop=rng.randint(1,40)
            city=replace(_CITY,pop=pop,stored=rng.randrange(100*Q),net=rng.randint(-8*Q,20*Q),
                                housing=pop+rng.randint(-2,4),required=(pop+1)//2,amenities=(pop+1)//2)
            items=("BUILDING_PALGUM","BUILDING_GRANARY","UNIT_SETTLER","UNIT_WARRIOR","BUILDING_WATER_MILL")
            views.append(_VIEW._replace(city=city,item=rng.choice(items),remaining=rng.randint(0,55)*Q,
                         vacant=tuple((rng.randrange(6),rng.randrange(7)) for _ in range(rng.randrange(16)))))
        expected=_reference(views)
        with TemporaryDirectory() as temp:
            exe=_compile(Path(temp))
            rows=[_Case((j,0,1),v,_predict(_plan(v,"steady"))) for j,v in enumerate(views)]
            for workers in (1,4):
                self.assertEqual(_run(exe,views,workers,2)[0],expected)
                self.assertEqual(_compact(exe,rows,workers),_ratings(rows,expected))
            with self.assertRaises(ValueError):
                _winner([])
            self.assertNotEqual(subprocess.run([str(exe)],input=b"truncated",timeout=5).returncode,0)
            with self.assertRaises(ValueError):
                _run(exe,[_VIEW._replace(vacant=((-1,0),))],1,1)
            with self.assertRaises(ValueError):
                _run(exe,views,0,1)
            with self.assertRaises(ValueError):
                _ratings([],b"")

    @unittest.skipUnless(GAME.is_dir() and Path("runs/growth-76.json").is_file(),"needs local AI trials")
    def test_should_match_python_for_all_training_scores(self) -> None:
        native=_fit_fast(GAME)
        report=json.loads(Path("runs/growth-76.json").read_bytes())
        self.assertEqual(list(native["weights"]),report["weights"])
        for fast,ref in zip(native["scores"],report["training"],strict=True):
            self.assertEqual(list(fast["weights"]),ref["weights"])
            for key in ("pop_error","both","stock_error_q8"):
                self.assertEqual(fast[key],ref["score"][key])

    @unittest.skipUnless(GAME.is_dir() and Path("runs/growth-76.json").is_file(),"needs local AI trials")
    def test_should_reproduce_frozen_fit_and_held_errors(self) -> None:
        actual=_experiment(GAME)
        frozen=json.loads(Path("runs/growth-76.json").read_bytes())
        # 旧报告指向 save/duel76 的源码。单独核对两个来源，所有得分与逐步反例仍需完全一致。
        self.assertEqual(frozen.pop("source"),"18084b6013fb2a8c6712a5260318fabf43b838ea111c1b7f91c2a03f318b5cae")
        self.assertEqual(actual.pop("source"),hashlib.sha256(Path("client/lab_growth76.py").read_bytes()).hexdigest())
        self.assertEqual(json.loads(json.dumps(actual)),frozen)
        self.assertEqual([actual["verification"][k]["starts"] for k in ("55a","61c","70c")],[464,166,484])
        base=actual["scores"]["55a"]
        self.assertEqual([base[k]["10"]["both"] for k in ("frozen","steady","food","trained")],[46,96,123,128])
