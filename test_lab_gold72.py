"""金币菜单、游戏房间设置和本席日志。"""
from contextlib import closing
import json
from pathlib import Path
import sqlite3
import subprocess
from tempfile import TemporaryDirectory
import unittest

from client.lab_audit72 import CONTROL, _audit72, _comparison, _receipt, _samples, _stats
from client.lab_branch94 import CLIENT
from client.lab_gold72 import _probe72
from production_probe import DB
from test_duel import GAME

PROBE=CONTROL.parents[1]/"local-72b/long"
BRANCH=CONTROL.parents[1]/"local-72e/long"


class PurchaseTest(unittest.TestCase):
    @unittest.skipUnless(GAME.is_dir() and CONTROL.exists(),"requires turn 201")
    def test_should_preserve_missing_configuration_instead_of_losing_the_menu(self) -> None:
        code=_probe72(GAME)["PairTrial.lua"]
        limits=code[code.index(b"    local mode=GameConfiguration.GetValue"):code.index(b'    print(table.concat({"Gold72"')]
        with TemporaryDirectory() as temp:
            file=Path(temp)/"limits.lua"
            file.write_bytes(b"""GameConfiguration={GetValue=function() end,GetMaxTurns=function() return 250 end}
DB={MakeHash=function(s) return 7 end}
Game={IsVictoryEnabled=function() return false end}
"""+limits)
            run=subprocess.run(["texlua",str(file)],text=True,capture_output=True,timeout=10)
            self.assertEqual(run.returncode,0,run.stdout+run.stderr)
            self.assertEqual(run.stdout.strip(),"Limits72|unknown|nil|nil|250|false")

    def test_should_only_include_visible_affordable_permitted_units(self) -> None:
        run=subprocess.run(["texlua",str(CLIENT/"test_gold72.lua"),str(CLIENT/"lab_gold72.lua")],
                           text=True,capture_output=True,timeout=15)
        self.assertEqual(run.returncode,0,run.stdout+run.stderr)
        self.assertIn("purchase menu ok",run.stdout)

    def test_should_wait_for_unit_gold_and_niter_without_repeating_purchase(self) -> None:
        run=subprocess.run(["texlua",str(CLIENT/"test_buy72.lua"),str(CLIENT/"lab_buy72.lua")],
                           text=True,capture_output=True,timeout=15)
        self.assertEqual(run.returncode,0,run.stdout+run.stderr)
        self.assertIn("purchase receipt ok",run.stdout)

    def test_should_reject_a_debit_without_a_matching_infantry_receipt(self) -> None:
        start=["PairTrial: PAIR5|"+str(i) for i in range(1,5)]+[
            "PairTrial: PAIR5|5|201|0|research|TECH_INDUSTRIALIZATION|CIVIC_CAPITALISM|on",
            "PairTrial: Buy72|sent|201|0|65536|UNIT_INFANTRY|4121|800|RESOURCE_NITER|50|10|40|-1721899392"]
        result="PairTrial: Buy72|observed|201|0|65536|UNIT_INFANTRY|3321|45|16|9|16|0|-1721899392"
        self.assertEqual(_receipt(start+[result])["unit"],16)
        for tail in ([],[start[-1],result],[result,result],[result.replace("3321","3322")],
                     [result.replace("|45|","|40|")],[result.replace("INFANTRY","BUILDER")]):
            with self.assertRaises(ValueError):
                _receipt(start+tail)

    def test_should_refuse_repeated_options_missing_cities_and_price_changes(self) -> None:
        cities=[f"city|{key}|{x}|1|0|0" for x,key in enumerate([65536,131073,196610,262147,327684,589830])]
        unit="unit|65536|UNIT_WARRIOR|90|1|1|-|0|0"
        def sample(rows: list[str]) -> list[str]:
            return ["PairTrial: Limits72|TURNLIMIT_NONE|1|0|0|false"]+[
                "PairTrial: Gold72|"+s for s in ["begin|201|0|100|1",*sorted(rows),"end"]]
        good=sample([*cities,unit])
        self.assertEqual(_samples(good*2)["available"],1)
        for rows in ([*cities,unit,unit],[*cities[:-1],unit],[*cities,unit.replace("90","200")],
                     [*cities,unit.replace("90|1","90|0")]):
            with self.assertRaises(ValueError):
                _samples(sample(rows)*2)
        with self.assertRaises(ValueError):
            _samples(good+sample([*cities,unit.replace("90","80")]))

    @unittest.skipUnless(GAME.is_dir() and (PROBE/"gold.json").exists(),"requires local 72b")
    def test_should_verify_both_snapshots_from_the_same_save(self) -> None:
        data=_audit72(GAME,PROBE)
        self.assertEqual(json.loads(json.dumps(data)),json.loads((PROBE/"gold.json").read_text()))
        self.assertFalse(data["training_eligible"])
        self.assertEqual((data["balance"],data["visible"],data["available"]),(4121,78,78))
        self.assertEqual(data["limits"],["TURNLIMIT_GAMESPEED","-554045265","nil","0","false"])
        self.assertIn("unit|65536|UNIT_INFANTRY|800|1|1|RESOURCE_NITER|50|10",data["rows"])

    @unittest.skipUnless(GAME.is_dir() and (BRANCH/"purchase.json").exists(),"requires local 72e")
    def test_should_compare_against_original_turn_201_and_verify_debit(self) -> None:
        result=_comparison(GAME,BRANCH)
        self.assertEqual(json.loads(json.dumps(result)),json.loads((BRANCH/"purchase.json").read_text()))
        self.assertFalse(result["training_eligible"])
        self.assertEqual(result["purchase"],dict(unit=5439494,x=9,y=16,moves=0,paid=800,shown_niter=10,
                                                spent_niter=5,reserved=40))
        self.assertEqual(result["activity"][0],["202","0","observed","move","5439494,9,16,9,15"])
        self.assertEqual(result["stop"],["211","0","refuse","comparison_end"])
        self.assertEqual((result["hands"],result["confirmed"],result["pending"]),(20,579,None))
        self.assertEqual(result["activity"][-1][-1],"5439494,18,14,19,14")
        self.assertEqual([r[:3] for r in result["fights"]],[["203","62","0"]])
        self.assertEqual(result["stats"]["control"][-1],dict(turn=210,cities=7,population=63,land=5,gold=4666))
        self.assertEqual(result["stats"]["branch"][-1],dict(turn=210,cities=7,population=63,land=6,gold=3821))

    @unittest.skipUnless(DB.is_file() and (BRANCH/"purchase.json").is_file(),"requires 72e and rules")
    def test_should_match_maintenance_for_every_turn_with_conscription(self) -> None:
        with closing(sqlite3.connect(DB.as_uri()+"?mode=ro",uri=True)) as db:
            base=db.execute("SELECT Maintenance FROM Units WHERE UnitType='UNIT_INFANTRY'").fetchall()
            discount=db.execute("""SELECT a.Value FROM PolicyModifiers p
                JOIN Modifiers m ON m.ModifierId=p.ModifierId
                JOIN ModifierArguments a ON a.ModifierId=m.ModifierId
                WHERE p.PolicyType='POLICY_CONSCRIPTION' AND a.Name='Amount'
                AND m.ModifierType='MODIFIER_PLAYER_ADJUST_UNIT_MAINTENANCE_DISCOUNT'""").fetchall()
        self.assertEqual((base,discount),([(6,)],[("1",)]))
        for f in (CONTROL,BRANCH):
            lines=(f/"Lua.log").read_text(encoding="utf8",errors="replace").splitlines()
            turns=[int(s.split("|")[2]) for s in lines if s.startswith("PairTrial: PAIR5|")
                   and "|0|deck|" in s and "POLICY_CONSCRIPTION" in s.split("|")[-1].split(",")
                   and int(s.split("|")[2])<=210]
            self.assertEqual(turns,list(range(201,211)))
        gaps=[a["gold"]-b["gold"] for a,b in zip(_stats(CONTROL,210),_stats(BRANCH,210),strict=True)]
        self.assertEqual(gaps,[0]+[800+i*(base[0][0]-int(discount[0][0])) for i in range(1,10)])
