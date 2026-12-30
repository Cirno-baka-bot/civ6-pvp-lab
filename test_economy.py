"""战时抽样的独立复算、回执与策略梯度。"""
from pathlib import Path
import hashlib
import shutil
import subprocess
import unittest
import zipfile

from client.train_economy import decisions, update, _verified, _fit
from client.live_summary import summarize
from client.train_economy import _confirm_capture

ROOT=Path(__file__).parent

class EconomyTests(unittest.TestCase):
    @unittest.skipUnless((ROOT/"runs/local-57a/long/Lua.log").is_file(),"requires local trial 57")
    def test_unblocked_scientist_does_not_turn_a_stopped_shot_into_a_win(self) -> None:
        folder=ROOT/"runs/local-57a/long"
        archive=ROOT/"runs/PairDuel-57.zip"
        lines=_verified(folder,archive)
        self.assertIn("PairTrial: PAIR5|8880|83|1|observed|move|3932187,26,21,27,22",lines)
        self.assertIn("PairTrial: RangedBounds|94|0|2621449|2883592|100|25|45|11|0|1|100",lines)
        self.assertEqual(summarize(folder)["stop"],["10493","94","0","refuse","ranged_bounds"])
        rows=decisions(lines)
        self.assertEqual([sum(r.selected==i for r in rows) for i in range(5)],[66,6,8,19,40])
        with self.assertRaises(ValueError):
            _fit(folder,archive)

    @unittest.skipUnless(shutil.which("texlua") and (ROOT/"runs/local-55a/long/Lua.log").is_file(),
                         "requires real orders and Lua")
    def test_resuming_each_hand_reproduces_real_draws_but_resetting_changes_orders(self) -> None:
        from production_resume import _report
        result=_report(ROOT/"runs/local-55a/long",ROOT/"runs/PairDuel-55.zip")
        self.assertEqual([result[k] for k in ("matched","hands_with_draws","different_after_reset","last_turn")],
                         [121,79,61,83])
        self.assertEqual(result["first_changes"][0],dict(turn=26,seat=0,city=65536,recorded=5,reset=2))

    @unittest.skipUnless((ROOT/"runs/PairDuel-54.zip").exists(),"local packages")
    def test_should_use_the_same_zero_weight_sampler_in_51_54_and_55(self) -> None:
        for version in (51,54,55):
            with zipfile.ZipFile(ROOT/f"runs/PairDuel-{version}.zip") as archive:
                body=archive.read("PairTrial/PairTrial.lua")
                self.assertEqual(body.count(b"local economy=(function()\n"),1)
                source=body.split(b"local economy=(function()\n")[1].split(b"\nend)()")[0]
                self.assertEqual(hashlib.sha256(source).hexdigest(),
                                 "e3ba972839a4f2c7ecdbe0f51d50df11979be9d9205417da2bd9553842672e8f")

    @unittest.skipUnless((ROOT/"runs/local-50a/long/CombatLog.csv").exists(),"local conquest")
    def test_should_require_independent_evidence_for_capital_capture(self) -> None:
        folder=ROOT/"runs/local-50a/long"
        lines=(folder/"Lua.log").read_text(encoding="utf8",errors="replace").splitlines()
        _confirm_capture(folder,lines,0)
        for old,new in [("EndGameMenu: Showing EndGame Menu","missing"),
                        ("observed|found|65536,26,21,26,21","observed|found|65536,26,21,26,22"),
                        ("siege|65536|2|0|39","siege|65536|36|0|39")]:
            with self.assertRaises(ValueError):
                _confirm_capture(folder,[s.replace(old,new) for s in lines],0)
        with self.assertRaises(ValueError):
            _confirm_capture(folder,lines,1)

    @unittest.skipUnless((ROOT/"runs/local-52b/long/Lua.log").exists(),"local timeout")
    def test_should_reject_a_confirmed_battle_without_victory(self) -> None:
        folder=ROOT/"runs/local-52b/long"
        lines=(folder/"Lua.log").read_text(encoding="utf8",errors="replace").splitlines()
        with self.assertRaises(ValueError):
            _confirm_capture(folder,lines,1)

    @unittest.skipUnless(shutil.which("texlua"),"requires texlua")
    def test_should_only_separate_visible_stacked_units_when_skip_is_denied(self) -> None:
        result=subprocess.run(["texlua","client/test_unstack.lua"],cwd=ROOT,text=True,
                              capture_output=True,check=True)
        self.assertEqual(result.stdout.count("Unstack|"),7)
        self.assertIn("Unstack|83|1|3932187|2490388|26|21|25|21",result.stdout)
        self.assertIn("Unstack|79|1|3604482|2490388|26|21|27|21",result.stdout)
        self.assertIn("NoOrder|66|1|1|UNIT_ARCHER|26|21|2|true",result.stdout)
        self.assertTrue(result.stdout.rstrip().endswith("unstack ok"))

    @unittest.skipUnless((ROOT/"runs/local-55a/long/Lua.log").is_file(),"requires local trial 55")
    def test_should_reject_incomplete_trial_even_after_merchant_moved(self) -> None:
        folder=ROOT/"runs/local-55a/long"
        archive=ROOT/"runs/PairDuel-55.zip"
        lines=_verified(folder,archive)
        summary=summarize(folder)
        self.assertEqual(summary["stop"],["8879","83","1","refuse","no_order"])
        self.assertEqual((summary["rounds"],summary["hands"],summary["confirmed"]),(82,165,2643))
        self.assertIn("PairTrial: PAIR5|8232|79|1|observed|move|3604482,26,21,27,21",lines)
        self.assertIn("PairTrial: NoOrder|83|1|3932187|UNIT_GREAT_SCIENTIST|26|21|4|nil",lines)
        rows=decisions(lines)
        self.assertEqual([sum(r.selected==i for r in rows) for i in range(5)],[60,5,7,15,34])
        with self.assertRaises(ValueError):
            _fit(folder,archive)

    @unittest.skipUnless((ROOT/"runs/local-54b/long/Lua.log").is_file(),"requires local trial 54")
    def test_should_reject_economy_training_after_second_merchant_stalls(self) -> None:
        folder=ROOT/"runs/local-54b/long"
        archive=ROOT/"runs/PairDuel-54.zip"
        lines=_verified(folder,archive)
        summary=summarize(folder)
        self.assertEqual(summary["stop"],["8231","79","1","refuse","no_order"])
        self.assertEqual((summary["rounds"],summary["hands"],summary["confirmed"]),(78,157,2439))
        self.assertIn("PairTrial: NoOrder|79|1|3604482|UNIT_GREAT_MERCHANT|26|21|4|nil",lines)
        rows=decisions(lines)
        self.assertEqual([sum(r.selected==i for r in rows) for i in range(5)],[55,5,7,14,31])
        with self.assertRaises(ValueError):
            _fit(folder,archive)

    @unittest.skipUnless((ROOT/"runs/local-51a/long/Lua.log").is_file(),"requires local trial 51")
    def test_should_keep_turn_66_stop_out_of_training_even_after_congress_passes(self) -> None:
        folder=ROOT/"runs/local-51a/long"
        archive=ROOT/"runs/PairDuel-51.zip"
        lines=_verified(folder,archive)
        summary=summarize(folder)
        self.assertEqual(summary["stop"],["6101","66","1","refuse","no_order"])
        self.assertEqual(summary["confirmed"],1775)
        self.assertEqual([s for s in lines if "Congress|submitted" in s],
                         [f"PairTrial: Congress|submitted|61|1|{seat}|2" for seat in (0,1)])
        self.assertIn("PairTrial: PAIR5|5302|62|0|start",lines)
        rows=decisions(lines)
        self.assertEqual(len(rows),87)
        self.assertEqual([sum(r.selected==i for r in rows) for i in range(5)],[43,4,6,9,25])
        with self.assertRaises(ValueError):
            _fit(folder,archive)

    @unittest.skipUnless(shutil.which("texlua"),"requires texlua")
    def test_should_sample_all_classes_and_only_use_visible_own_work(self) -> None:
        result=subprocess.run(["texlua","client/test_economy.lua"],cwd=ROOT,text=True,
                              capture_output=True,check=True)
        self.assertTrue(result.stdout.rstrip().endswith("economy ok"))

    def setUp(self) -> None:
        self.lines=["PairTrial: PAIR5|10|23|0|observed|declare|1,25,20"]
        for seat in range(2):
            seed=((381629+104729*seat)+1)*48271%2147483647
            selected=1+int(3*seed/2147483647)
            item=["UNIT_ARCHER","UNIT_BUILDER","UNIT_SETTLER"][selected-1]
            self.lines.extend([
                f"PairTrial: ECON1|24|{seat}|2|3|3,4,5,0,0|{seed}|{selected}|65536,{item}",
                f"PairTrial: PAIR5|{11+2*seat}|24|{seat}|sent|build|65536,{item}|-",
                f"PairTrial: PAIR5|{12+2*seat}|24|{seat}|observed|build|65536,{item}"])

    def test_should_update_only_available_classes_and_reverse_on_swapped_result(self) -> None:
        rows=decisions(self.lines)
        self.assertEqual(len(rows),2)
        a,b=update(rows,0),update(rows,1)
        self.assertNotEqual(a,b)
        self.assertEqual(a,[[-x for x in row] for row in b])
        self.assertTrue(all(not any(row) for row in a[3:]))

    def test_should_reject_missing_duplicate_or_corrupt_decisions(self) -> None:
        for bad in [self.lines[:-1],self.lines[1:],self.lines[:1]+self.lines[2:],
                    self.lines[:1]+self.lines[1:2]+self.lines[1:],
                    [line.replace("3,4,5,0,0","0,0,0,0,0") for line in self.lines],
                    [line.replace("|65536,","|65537,")
                     if "ECON1" in line else line for line in self.lines]]:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                decisions(bad)
        with self.assertRaises(ValueError):
            update(decisions(self.lines),2)
