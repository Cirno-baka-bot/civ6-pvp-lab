"""半点伤势在本席选靶和回执核对中的传播。"""
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest

from client.check_duo import _shot, _shot_differences
from client.lab_audit71 import _audit71, _intervals
from client.lab_audit117 import _exit_kind
from client.lab_branch94 import CLIENT
from client.lab_branch241 import PREVIOUS, _memory240, _resume71
from client.lab_audit68 import _prior_steps
from test_duel import GAME
from test_lab_branch94 import _syntax

CURRENT=PREVIOUS.parents[1]/"local-71a/long"


class IntervalTest(unittest.TestCase):
    @unittest.skipUnless(GAME.is_dir() and (CURRENT/"branch.json").exists(),"requires archived 71a")
    def test_should_verify_ten_rounds_and_separate_menu_from_timeout(self) -> None:
        result=_audit71(GAME,CURRENT)
        self.assertEqual(json.loads(json.dumps(result)),json.loads((CURRENT/"branch.json").read_text()))
        self.assertEqual(result["stop"],["251","0","refuse","timeout"])
        self.assertEqual(result["exit_kind"],"defeat_screen")
        self.assertIsNone(result["pending"])
        self.assertFalse(result["training_eligible"])
        self.assertEqual((result["checkpoints"],result["hands"],result["confirmed"]),(11,20,994))
        self.assertEqual(result["owner_changes"],[(246,531,0,1),(246,971,0,1),(249,531,1,62),
                                                 (249,971,1,62),(251,811,0,1)])
        self.assertEqual([(m["seq"],m["rivals"]) for m in result["intervals"]],[(101,[]),(105,[])])
        a,b=result["recovery"]
        self.assertEqual((a["test"],b["test"],b["fit"]["exact"],b["amount"]),(0,12,12,20))
        self.assertEqual(result["menu"],dict(shots=29,eligible=0,changed=0))

    def test_should_require_the_defeat_event_before_accepting_menu_teardown(self) -> None:
        stop=["251","0","refuse","timeout"]
        tail=["EndGameMenu: Showing EndGame Menu",
              "InGame: Request to BulkHide( true, EndGame ), Show on 0 = 1",
              "PlayerChange: OnEndGameMenu_ViewingPlayerDefeat",
              "PairTrial: PAIR5|2876|251|0|refuse|timeout","PairTrial: Lab94|exit|251",
              "EndGameMenu: Hiding EndGame Menu",
              "InGame: Request to BulkHide( false, EndGame ), Show on 0 = 0"]
        self.assertEqual(_exit_kind(tail,stop),"defeat_screen")
        self.assertEqual(_exit_kind(tail[3:5],stop),"controller")
        for bad in (tail[:2]+tail[3:],tail[:4]+tail[5:],tail+["later"],tail[4:]+tail,
                    tail[:3]+[tail[3].replace("251","252")]+tail[4:]):
            with self.assertRaises(ValueError):
                _exit_kind(bad,stop)

    def test_should_detect_a_choice_that_changes_under_the_upper_estimate(self) -> None:
        lines=["PairTrial: "+s for s in (
            "ShotOption59|9|1|3|4|50|UNIT_FIELD_CANNON|UNIT_INFANTRY|75|100|60|73|0|1|-3456|18|-3200",
            "ShotOption59|9|2|3|5|55|UNIT_FIELD_CANNON|UNIT_INFANTRY|100|100|60|73|0|0|-3328|18|-",
            "PAIR5|9|241|1|shot|3|5|100|-13|0|1|2|single")]
        self.assertEqual(_intervals(lines)[0]["rivals"],[["3","4"]])
        with self.assertRaises(ValueError):
            _intervals(lines[:2]+[lines[2].replace("shot|3|5","shot|3|4")])
        with self.assertRaises(ValueError):
            _intervals(lines[:-1])
        chosen=[lines[0],lines[2].replace("shot|3|5","shot|3|4")]
        with self.assertRaises(ValueError):
            _intervals(chosen)
        proof="PairTrial: Interval71|241|1|3|4|-3456|-3200"
        self.assertEqual(_intervals([proof,*chosen])[0]["rivals"],[])

    @unittest.skipUnless(GAME.is_dir() and (PREVIOUS/"Lua.log").is_file(),"requires turn 241")
    def test_should_use_both_tables_and_compare_conservative_damage_in_actual_selector(self) -> None:
        self.assertTrue(_prior_steps(_memory240(),240,(465265090,2001562383)))
        files=_resume71(GAME)
        script=files["PairTrial.lua"]
        _syntax(script)
        code=script[script.index(b"local joint\n"):script.index(b"-- Both isolated trials share")]
        fixture=(CLIENT/"test_wounds.lua").read_bytes()
        setup=fixture[:fixture.index(b"local function attack()")]
        setup+=fixture[fixture.index(b"source.GetDamage=k(0)\nsource.IsReadyToMove"):fixture.index(b"local shot=assert(volley.choose")]
        with TemporaryDirectory() as temp:
            path=Path(temp)/"preview.lua"
            path.write_bytes(code+b"\n"+setup+b"\n"+(CLIENT/"test_interval71.lua").read_bytes())
            run=subprocess.run(["texlua",str(path)],capture_output=True,text=True,timeout=15)
            self.assertEqual(run.returncode,0,run.stdout+run.stderr)
            self.assertIn("two previews ok",run.stdout)

    def test_should_keep_both_nonlethal_differences_but_reject_false_kills(self) -> None:
        details="100 60 73 0 1 -3456 18".split()
        row="12910625 6881280 75 -13 0 1 1 single".split()
        key="12910625,15,20,13,20"
        self.assertEqual(_shot_differences("75","-13","single",details),(-3456,-3200))
        for effect in ("hp_61","hp_54"):
            _shot(row,key,effect,details=details)
        for bad in ("hp_62","hp_53","vacant"):
            with self.assertRaises(ValueError):
                _shot(row,key,bad,details=details)
        for invalid in (details[:-1]+["19"],details[:-2]+["-3200","18"]):
            with self.assertRaises(ValueError):
                _shot(row,key,"hp_57",details=invalid)
        with self.assertRaises(ValueError):
            _shot_differences("75","-13","learned",details)
