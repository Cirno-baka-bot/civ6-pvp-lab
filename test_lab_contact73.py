"""实机选城模型与本席可见性。"""
import csv
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest

from client.lab_branch94 import CLIENT
from client.lab_audit73 import CERTAIN, EARLY, FOLLOW, FRONT, _audit73, _before, _decision, _passed, _read
from client.lab_buy73 import MODEL, _certain, _order, _selector, _weights
from client.lab_contact73 import _distances, _fit, _learn
from saves import unpack
from state_probe import _catalog, _parse
from test_duel import GAME


class ContactTest(unittest.TestCase):
    @unittest.skipUnless((CERTAIN/"Lua.log").exists(),"requires 73d")
    def test_should_bind_declined_attack_to_real_movement(self) -> None:
        lines=_read(CERTAIN)
        self.assertEqual(_passed(lines)[0][2:7],[5439494,12,18,11,17])
        for old,new in (("Pass73|203|0","Pass73|203|1"),
                        ("|3221225472|0","|4294967296|0"),
                        ("286|203|0|observed|move","286|203|0|observed|skip")):
            with self.assertRaises(ValueError):
                _passed([s.replace(old,new) for s in lines])

    def test_should_check_infantry_before_marching_and_keep_opponent_unchanged(self) -> None:
        with TemporaryDirectory() as temp:
            strict=Path(temp)/"certain.lua"
            original=CLIENT/"lab_before73.lua"
            strict.write_bytes(_certain(original.read_bytes()))
            run=subprocess.run(["texlua",str(CLIENT/"test_before73.lua"),str(original),str(strict)],
                               capture_output=True,text=True,timeout=15)
        self.assertEqual(run.returncode,0,run.stdout+run.stderr)
        self.assertIn("Pass73|202|0|77|11|18|10|17|12|18|11|3221225472|0",run.stdout)
        self.assertIn("before march ok",run.stdout)

    def test_should_exclude_unreachable_tiles_and_stop_at_edge(self) -> None:
        graph={0:(1,),1:(0,2),2:(1,),3:()}
        self.assertEqual(_distances(graph,0,1),{0:0,1:1})
        self.assertEqual(_distances(graph,0,5),{0:0,1:1,2:2})
        with self.assertRaises(ValueError):
            _learn([([[1,0,0,0,0]],[1])])

    @unittest.skipUnless((FOLLOW/"deployment.json").exists(),"requires 73c")
    def test_should_reject_altered_scores_duplicate_targets_and_mislabeled_hit(self) -> None:
        lines=_read(FOLLOW)
        self.assertEqual(_decision(lines)[1]["city"],131073)
        i=next(i for i,s in enumerate(lines) if "Contact73|201|0|131073|" in s)
        for bad in (lines[i].replace("|31229|","|31228|"),lines[i]+";7602225,12,18,2"):
            with self.assertRaises(ValueError):
                _decision(lines[:i]+[bad]+lines[i+1:])
        with self.assertRaises(ValueError):
            _before([s.replace("Before73|202|0|5439494","Before73|202|1|5439494") for s in lines])

    @unittest.skipUnless(GAME.exists() and (CERTAIN/"deployment.json").exists(),"requires 73a through 73d")
    def test_should_verify_encampment_attack_and_death(self) -> None:
        for folder in (FRONT,EARLY,FOLLOW,CERTAIN):
            data=_audit73(GAME,folder)
            self.assertEqual(json.loads(json.dumps(data)),json.loads((folder/"deployment.json").read_text()))
            self.assertEqual(data["purchase"]["city"],131073)
            self.assertFalse(data["training_eligible"])
            if folder==EARLY:
                self.assertEqual(data["stop"],["202","1","refuse","ranged_bounds"])
            else:
                self.assertEqual((data["hands"],data["roster"][205]),(20,folder!=FOLLOW))
                self.assertEqual(len(data["before"]),{FRONT:0,FOLLOW:4,CERTAIN:2}[folder])
                self.assertEqual(data["owner_changes"],[(205,531,62,0)])

    @unittest.skipUnless(GAME.exists() and (CERTAIN/"deployment.json").exists(),"requires 73d")
    def test_should_distinguish_city_shells_assaults_and_infantry_survival(self) -> None:
        catalog=_catalog(GAME)
        for folder,shells,assaults,armies,health in (
                (FRONT,13,0,(6,12),(91,88)),
                (FOLLOW,7,1,(5,9),(12,None)),
                (CERTAIN,11,0,(6,11),(47,44))):
            actions=[s.split("|") for s in _read(folder) if s.startswith("PairTrial: PAIR5|")]
            hits=[s[5] for s in actions if s[3:5]==["1","observed"] and s[5] in ("shell","assault")
                  and s[6].endswith(",11,20") and 201<=int(s[2])<=210]
            self.assertEqual((hits.count("shell"),hits.count("assault")),(shells,assaults))
            with (folder/"CombatLog.csv").open(encoding="utf-8-sig",newline="") as stream:
                rows=csv.reader(stream,skipinitialspace=True)
                self.assertEqual(sum(r[1:4]==["1","0","1:3"] and r[4].endswith(":131073")
                                     for r in rows),len(hits))
            with (folder/"Player_Stats.csv").open(encoding="utf-8-sig",newline="") as stream:
                stats={r["Player"]:int(r["Land Units"]) for r in csv.DictReader(stream,skipinitialspace=True)
                       if r["Game Turn"]=="210"}
                self.assertEqual((stats["CIVILIZATION_ETHIOPIA"],stats["CIVILIZATION_BABYLON_STK"]),armies)
            for turn,hp in zip((204,211),health,strict=True):
                raw=(folder/f"auto/AutoSave_{turn:04d}.Civ6Save").read_bytes()
                soldier=_parse(unpack(raw)[1],catalog,side=40).units.get((0,5439494))
                if hp is None:
                    self.assertIsNone(soldier)
                else:
                    self.assertEqual((soldier.kind,100-soldier.damage),("UNIT_INFANTRY",hp))

    @unittest.skipUnless(GAME.is_dir() and MODEL.is_file(),"needs local game and model")
    def test_should_reproduce_held_results(self) -> None:
        data=_fit(GAME)
        self.assertEqual(data,json.loads(MODEL.read_text()))
        self.assertEqual(_weights(),data["weights"])
        self.assertTrue(data["passed"])

    @unittest.skipUnless(MODEL.exists(),"needs contact model")
    def test_should_ignore_invisible_units_and_verify_single_purchase(self) -> None:
        with TemporaryDirectory() as temp:
            selector,order=Path(temp)/"pick.lua",Path(temp)/"buy.lua"
            selector.write_bytes(_selector())
            order.write_bytes(_order())
            run=subprocess.run(["texlua",str(CLIENT/"test_contact73.lua"),str(selector),str(order)],
                               capture_output=True,text=True,timeout=15)
            self.assertEqual(run.returncode,0,run.stdout+run.stderr)
            self.assertIn("contact and purchase ok",run.stdout)
