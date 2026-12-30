"""换卡回执、金库时序与实机对照。"""
from pathlib import Path
import subprocess
import unittest

from client.lab_finance80 import _OLD, _audit, _forecast_gold, _ledger, _script
from test_duel import GAME

_HAND=[
    "PairTrial: PAIR5|3|130|0|begin",
    "PairTrial: Finance80|130|0|begin|42|3|1",
    "PairTrial: PAIR5|5|130|0|deck|a",
    "PairTrial: Finance80|130|0|end|42|3|1",
    "PairTrial: PAIR5|6|130|0|end_requested",
    "PairTrial: PAIR5|8|130|1|begin",
    "PairTrial: Finance80|130|1|begin|194.25|100|120",
    "PairTrial: Finance80|130|1|quote|194.25|100|120",
    "PairTrial: PAIR5|10|130|1|observed|cards|b",
    "PairTrial: Finance80|130|1|confirmed|194.25|100|90",
    "PairTrial: PAIR5|11|130|1|deck|b",
    "PairTrial: Finance80|130|1|end|194.25|100|90",
    "PairTrial: PAIR5|12|130|1|end_requested",
]


class FinanceTest(unittest.TestCase):
    def test_should_not_treat_net_income_as_balance(self) -> None:
        result=_forecast_gold(_ledger(_HAND,2),130)
        self.assertEqual((result["before_10"],result["after_10"]),(-5.75,294.25))
        self.assertEqual(result["saved"],30)
        self.assertIsNone(result["observed_10"])

    def test_should_preserve_opening_balance_for_interrupted_hand(self) -> None:
        lines=[*_HAND,"PairTrial: PAIR5|13|131|0|begin","PairTrial: Finance80|131|0|begin|44|3|1",
               "PairTrial: PAIR5|14|131|0|refuse|unexpected_city"]
        self.assertEqual(_ledger(lines,2)[131,0,"begin"].balance,44*256)
        with self.assertRaises(ValueError):
            _ledger(lines[:-1],2)

    def test_should_reject_mixed_missing_and_out_of_order_samples(self) -> None:
        for i,s in ((1,_HAND[1].replace("|0|","|1|")),(7,""),(8,_HAND[8].replace("cards","move")),
                    (9,_HAND[9].replace("194.25","194.1")),(11,_HAND[9])):
            with self.subTest(i=i), self.assertRaises(ValueError):
                _ledger([*_HAND[:i],s,*_HAND[i+1:]],2)
        with self.assertRaises(ValueError):
            _ledger([*_HAND,_HAND[11]],2)
        with self.assertRaises(ValueError):
            _script(b"changed")

    def test_should_require_constant_income_and_deficit(self) -> None:
        for i,s in ((7,_HAND[7].replace("120","119")),(9,_HAND[9].replace("100","102"))):
            with self.assertRaises(ValueError):
                _forecast_gold(_ledger([*_HAND[:i],s,*_HAND[i+1:]],2),130)

    def test_should_respect_slot_and_visibility(self) -> None:
        result=subprocess.run(["texlua","client/test_lab_finance80.lua"],capture_output=True,
                              check=True,timeout=10)
        self.assertEqual(result.stdout.splitlines()[-1],b"ok")

    @unittest.skipUnless(GAME.is_dir() and (_OLD/"Lua.log").is_file()
                         and Path("runs/local-80a/long/Lua.log").is_file(),"local game logs")
    def test_should_verify_same_save_and_one_policy_change(self) -> None:
        report=_audit(GAME,Path("runs/local-80a/long"))
        self.assertEqual(report["forecast"]["saved"],38)
        self.assertEqual(report["treatment"]["common_orders"],708)
        self.assertEqual(report["growth"]["settings"],324)
        self.assertEqual(report["growth"]["training"],"55a")
        self.assertEqual(report["session"]["confirmed"],1237)
        self.assertEqual(report["growth"]["repeated_16"]["paths"],16*report["growth"]["speed"]["paths"])
        self.assertEqual(report["growth"]["changed"]["windows"]["10"]["scores"]["fitted"]["both"],5)
        for key,damage,other,penalty in (("original",586,101,7),("changed",591,264,0)):
            self.assertEqual(report[key+"_damage"][1]["unit_damage_taken"],damage)
            self.assertEqual(report[key+"_damage"][1]["outside_unit_damage_taken"],other)
            self.assertEqual(list(report[key][-1]["bankruptcy"].values()),[penalty]*8)
