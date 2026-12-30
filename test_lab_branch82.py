"""第 142 初档、分席风险、区域回归和双解射击回执。"""
from pathlib import Path
import subprocess
import unittest

from client.lab_audit82 import _compare, _divergence, _exposures, _menus
from client.lab_audit94 import _receipts
from client.lab_branch82 import PREVIOUS, SAVE_SHA, SOURCE, _past, _prior
from client.lab_probe94 import _compare as _legacy, _compare_copy
from test_duel import GAME

_BEGIN="PairTrial: PAIR5|3|142|1|begin"
_LOSS="PairTrial: Loss81|142|1|7209005|825|0|18"
_STEP="PairTrial: March82|142|1|7274552|UNIT_BOMBARD|785|825|825|1|0|1|1"
_LIVE=Path("runs/local-82c/long/Lua.log")


class MarchTest(unittest.TestCase):
    def test_should_only_filter_valid_same_seat_first_step(self) -> None:
        self.assertEqual(_menus([_BEGIN,_LOSS,_STEP],[],True)[0].age,1)
        self.assertEqual(_menus([_BEGIN,_LOSS,_STEP[:-1]+"0"],[],False)[0].blocked,0)
        for bad in ([_BEGIN,_STEP],[_BEGIN,_LOSS,_STEP,_STEP],[_BEGIN,_LOSS,_STEP[:-1]+"0"],
                    [_BEGIN,_LOSS.replace("142|1","142|0"),_STEP],
                    [_BEGIN,_LOSS,_STEP.replace("785|","500|")],
                    [_BEGIN,_LOSS,_STEP.replace("|0|1|1","|0|2|1")]):
            with self.assertRaises(ValueError):
                _menus(bad,[],True)

    def test_should_expire_old_wounds_and_respect_seats(self) -> None:
        prior=["PairTrial: PAIR5|3|134|1|begin",_LOSS.replace("142|","134|"),
               "PairTrial: PAIR5|4|134|1|end_requested"]
        clear=_STEP[:-3]+"0|0"
        self.assertEqual(_menus([_BEGIN,clear],prior,True)[0].age,0)
        past=[r.replace("134|1","141|0") for r in prior]
        self.assertEqual(_menus([_BEGIN,clear],past,True)[0].age,0)

    def test_should_compare_even_when_one_run_ends_first(self) -> None:
        result=_divergence([["a"],["b"]],[["a"]])
        self.assertEqual(result["common"],1)
        self.assertEqual(result["first"],[[["b"]],[]])

    def test_should_catch_blocked_orders_and_report_reentry_by_exploration(self) -> None:
        options=_menus([_BEGIN,_LOSS,_STEP],[],True)
        lines=["PairTrial: PAIR5|4|142|1|advance|7274552,825,825,1",
               "PairTrial: PAIR5|5|142|1|sent|move|7274552,25,19,25,20|-",
               "PairTrial: PAIR5|6|142|1|observed|move|7274552,25,19,25,20"]
        with self.assertRaises(ValueError):
            _exposures(lines,options)
        lines[0]=lines[0].replace("advance","explore")
        self.assertEqual(_exposures(lines,options)[0]["reason"],"explore")

    def test_should_allow_escape_and_keep_melee_choices(self) -> None:
        result=subprocess.run(["texlua","client/test_lab_march82.lua"],capture_output=True,check=True,timeout=10)
        self.assertEqual(result.stdout.splitlines()[-1],b"ok")

    @unittest.skipUnless(GAME.is_dir() and SOURCE.is_file(),"local checkpoint")
    def test_should_distinguish_two_turn_142_saves(self) -> None:
        self.assertEqual(_compare_copy(GAME,PREVIOUS,142,SOURCE,SAVE_SHA,13)["stocks"],13)
        with self.assertRaisesRegex(ValueError,"changed history"):
            _legacy(GAME,PREVIOUS,142)
        lines=_past()
        self.assertEqual(lines[-1],"PairTrial: PAIR5|3411|141|1|end_requested")
        self.assertIn(b'[7209005]={kind="UNIT_FIELD_CANNON",p=825,h=0}',_prior(GAME,lines))

    @unittest.skipUnless(Path("runs/local-82a/long/Lua.log").exists(),"local pilot")
    def test_should_reject_other_checkpoint_production_draws(self) -> None:
        lines=Path("runs/local-82a/long/Lua.log").read_text(encoding="utf8",errors="replace").splitlines()
        session=next(r.split("|")[5] for r in lines if r.startswith("PairTrial: PAIR5|1|"))
        with self.assertRaisesRegex(ValueError,"wrong seat memory"):
            _receipts(lines,session,142)
        result=_receipts(lines,session,142,seeds=(292649573,1861359492))
        self.assertEqual(result["stop"],["144","1","refuse","ranged_bounds"])

    @unittest.skipUnless(GAME.is_dir() and _LIVE.exists(),"completed local trials")
    def test_should_replay_both_trials_and_verify_city_handoff(self) -> None:
        data=_compare(GAME)
        self.assertEqual(data["before_interval"]["common"],205)
        self.assertFalse(data["baseline"]["intervals"][0]["rivals"])
        for key in ("baseline","candidate"):
            self.assertEqual(data[key]["metrics"]["accepted"][0][4],"524293,11,13")
        self.assertEqual(data["baseline"]["metrics"]["received"][0],[142,62,40])
        self.assertTrue(any(o.uid==7274552 and o.first==825 and o.blocked
                            for o in data["candidate"]["warnings"]))
