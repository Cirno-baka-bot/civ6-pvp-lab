"""受伤单位的数值模型和可见预览约束。"""
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
import unittest

from client.check_duo import _shot, _shot_checks
from client import combat_table
from client.strike_pack import module as strike
from client.train_support import module as support
from client.volley_pack import lua_module as volley
from code_probe import Q,damage_counts,wound_q8
from strike_fit import bins,outcomes,reference


class WoundedTests(unittest.TestCase):
    def test_turn_94_saturated_ambiguous_shot_requires_unanimous_lethality(self) -> None:
        row="2621449 2883592 25 34 65536 1 1 single".split()
        key="2621449,12,17,14,18"
        detail="100 45 11 0 1 8576 100".split()
        self.assertEqual([min(combat_table.rolls(q)) for q in (8576,8832)],[89,92])
        _shot(row,key,"vacant",details=detail)
        for change in (detail[:-1]+["99"],detail[:-2]+["8832","100"],detail[:-1]+["25"]):
            with self.assertRaises(ValueError):
                _shot(row,key,"vacant",details=change)
        with self.assertRaises(ValueError):
            _shot(row,key,"hp_1",details=detail)
        with self.assertRaises(ValueError):
            _shot(row[:2]+["97"]+row[3:],key,"vacant",details="25 45 11 1 0 8576 100".split())

    def test_should_keep_every_original_roll_and_frequency(self) -> None:
        for q in range(-20*Q,20*Q+1):
            self.assertEqual(combat_table.rolls(q),bins(q)[0],q)
            self.assertEqual(combat_table.counts(q),damage_counts(q),q)

    def test_should_match_wide_table_at_transitions_and_reject_outside(self) -> None:
        limit=combat_table.LIMIT
        previous=(0,)*12
        for q in range(-limit,limit+1):
            hits=combat_table.rolls(q)
            self.assertTrue(all(x<=y for x,y in zip(previous,hits,strict=True)),q)
            self.assertEqual(combat_table.counts(q).total(),65536)
            previous=hits
        self.assertEqual(combat_table.rolls(26*Q),(66,69,72,75,77,80,83,86,88,91,94,97))
        self.assertEqual(combat_table.rolls(-26*Q),(9,9,9,10,10,11,11,11,12,12,12,13))
        self.assertEqual(combat_table.rolls(23*Q-1)[6],73)
        self.assertEqual(combat_table.rolls(23*Q)[6],74)
        self.assertEqual(combat_table.counts(40*Q),{100:65536})
        self.assertEqual(combat_table.rolls(9702)[6],100)
        self.assertEqual(combat_table.rolls(-9702)[6],7)
        for bad in (-limit-1,limit+1,True):
            with self.assertRaises(ValueError):
                combat_table.rolls(bad)

    def test_should_accept_wide_shot_only_with_correct_preview_and_receipt(self) -> None:
        row="42 91 100 26 0 1 1 single".split()
        detail="100 39 13 0 0 6656 83".split()
        key="42,1,2,2,2"
        _shot(row,key,"hp_9",details=detail)
        for bad in ("hp_10","vacant"):
            with self.assertRaises(ValueError):
                _shot(row,key,bad,details=detail)
        with self.assertRaises(ValueError):
            _shot(row,key,"hp_9",details=detail[:-1]+["82"])
        with self.assertRaises(ValueError):
            _shot(row,key,"hp_9")
        with self.assertRaises(ValueError):
            _shot(row[:5]+["2","2","learned"],key,"hp_9",details=detail)

    def test_should_bind_fractional_shot_to_turn_seat_and_target(self) -> None:
        evidence="ShotCheck|635|19|0|393219|196608|54|100|15|-2|0|1|4242|57"
        shot="PAIR5|635|19|0|shot|393219|196608|54|17|38229|1|1|single"
        self.assertEqual(_shot_checks([evidence,shot],True)[635],"100 15 -2 0 1 4242 57".split())
        self.assertEqual(_shot_checks([shot],False),{})
        for lines in ([shot],[evidence],[evidence,evidence,shot],[evidence,shot,evidence,shot],
                      [evidence,shot.replace("196608","196609")],[evidence,shot.replace("|19|0|","|19|1|")]):
            with self.assertRaises(ValueError):
                _shot_checks(lines,True)

    @unittest.skipUnless(shutil.which("texlua"),"requires texlua")
    def test_should_use_matching_rolls_for_score_and_feedback(self) -> None:
        fixture=Path(__file__).parent/"client/test_wounds.lua"
        code="\n".join(["local joint","local strike=(function()",strike(list(range(24))),"end)()",
                        "joint=(function()",support([1.0]*9),"end)()","local volley=(function()",
                        volley([1.0]*15),"end)()",fixture.read_text(encoding="utf8")])
        cases: list[str]=[]
        weights=reference()
        for own in range(1,101):
            for enemy in range(1,101):
                left,right=14*Q-wound_q8(own),17*Q-wound_q8(enemy)
                q=left-right
                hit,counter=bins(q)
                labels=outcomes(own,enemy,q)
                kill,loss=(sum(w for w,v in zip(weights,labels,strict=True) if v==i) for i in (1,2))
                cases.append(f"{own} {enemy} {(left+128)//Q} {(right+128)//Q} {q} "
                             f"{counter[6]} {hit[6]} {kill} {loss}")
        with TemporaryDirectory() as tmp:
            path=Path(tmp)/"trial.lua"
            path.write_text(code,encoding="utf8")
            proc=subprocess.run(["texlua",str(path)],input="\n".join(cases)+"\n",
                                capture_output=True,text=True,timeout=25)
        self.assertEqual(proc.returncode,0,proc.stdout+proc.stderr)
        self.assertIn("melee passed",proc.stdout)
        self.assertIn("ranged passed",proc.stdout)
        self.assertIn("10000 cases",proc.stdout)

    def test_should_not_accept_a_mismatched_damage_or_preview(self) -> None:
        row="42 91 54 17 38229 1 1 single".split()
        details="100 15 -2 0 1 4242 57".split()
        key="42,1,2,2,2"
        _shot(row,key,"hp_8",details=details)
        _shot(row,key,"vacant",details=details)
        for i in (1,2,4,5,6):
            bad=details.copy()
            bad[i]="0"
            with self.subTest(i=i),self.assertRaises(ValueError):
                _shot(row,key,"hp_8",details=bad)
        with self.assertRaises(ValueError):
            _shot(row,key,"hp_7",details=details)
        with self.assertRaises(ValueError):
            _shot(row,key,"hp_8")

    def test_should_decline_a_clipped_half_point_with_two_possible_tables(self) -> None:
        row="42 91 25 10 65536 1 1 single".split()
        key="42,1,2,2,2"
        for q in (10*Q-128,10*Q+128):
            details=f"100 15 5 0 1 {q} 25".split()
            with self.assertRaises(ValueError):
                _shot(row,key,"vacant",details=details)
            details[-1]=str(bins(q)[0][6])
            _shot(row,key,"vacant",details=details)
