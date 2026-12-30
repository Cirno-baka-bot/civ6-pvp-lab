"""核对 201 续局及旧分支的可复现性。"""
import csv
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from client import combat_table
from client.check_duo import _shot
from client.lab_audit68 import _prior_steps
from client.lab_audit70 import _audit70, _exits, _opening201
from client.lab_branch64 import _unstack
from client.lab_branch186 import _resume69
from client.lab_branch201 import CLIENT, PREVIOUS, _exit210, _memory200, _resume70, _resume70b, _resume70c
from client.lab_pressure70 import _estimate, _pressure, _report
from code_probe import Q
from test_duel import GAME
from test_lab_branch94 import _syntax

BASE=PREVIOUS.parents[1]/"local-70a/long"
WIDE=PREVIOUS.parents[1]/"local-70b/long"
EXIT=PREVIOUS.parents[1]/"local-70c/long"


class BattleTest(unittest.TestCase):
    def test_should_not_learn_from_the_other_seat_future_wall_or_boundary(self) -> None:
        sample=dict(turn=235,seat=1,city=3,wall=0,outer=0,next_wall=0,hp=200,after=174,next_hp=194)
        data=[sample,dict(sample,turn=230,after=193,next_hp=200),dict(sample,turn=239,next_hp=180),
              dict(sample,turn=238,wall=10,next_hp=190),dict(sample,seat=0,next_hp=200),
              dict(sample,turn=240,next_hp=190)]
        result=_estimate(data,1,200,20)
        self.assertEqual((result["train"],result["test"],result["best"]),(2,1,[20]))
        self.assertEqual(result["fit"],dict(exact=0,total_error=4,misses=[(240,3,4)]))
        self.assertEqual(_estimate([data[1]],1,200,20)["best"],list(range(7,201)))
        self.assertNotIn("amount",_estimate(data[:1],0,200,20))
        with self.assertRaises(ValueError):
            _estimate([dict(sample,next_hp=201)],1,200,20)

    def test_should_only_compare_confirmed_same_city_and_seat_with_no_gap(self) -> None:
        def hand(t: int,seat: int=1,city: int=65) -> list[str]:
            events=(f"siege|{city}|200|0|8|3|0","sent|shell|7,12,19,11,20|-",
                    "effect|defense,191,0","observed|shell|7,12,19,11,20","end_requested")
            return [f"PairTrial: PAIR5|{i}|{t}|{seat}|{s}" for i,s in enumerate(events)]
        first=hand(1)
        second=hand(2)
        self.assertEqual(_pressure(first+second)[0]["next_hp"],200)
        for other in (hand(3),hand(2,0),hand(2,1,66),second[:-1],
                      [s.replace("shell","assault") for s in second]):
            self.assertEqual(_pressure(first+other),[])
        with self.assertRaises(ValueError):
            _pressure(first+second[:3])

    def test_should_bind_each_crossing_to_the_correct_unit_destination_and_receipt(self) -> None:
        lines=["PairTrial: "+s for s in ("Exit210|210|1|11|12|866|865|864","Unstack|210|1|11|12|26|21|24|21",
                "PAIR5|5|210|1|sent|move|11,26,21,24,21|-","PAIR5|6|210|1|observed|move|11,26,21,24,21")]
        self.assertEqual(_exits(lines),[(210,1,11,12,866,865,864)])
        for bad in (lines[:-1],lines[:3]+[lines[3].replace("24,21","25,21")],
                    [lines[0].replace("|865|","|864|")]+lines[1:]):
            with self.assertRaises(ValueError):
                _exits(bad)

    def test_should_only_cross_visible_friendly_land_on_a_confirmed_one_turn_path(self) -> None:
        with TemporaryDirectory() as temp:
            script=Path(temp)/"scout.lua"
            script.write_bytes(_exit210(_unstack((CLIENT/"duo_scout.lua").read_bytes())))
            subprocess.run(["texlua","client/test_exit210.lua",str(script)],cwd=CLIENT.parent,
                           capture_output=True,check=True,timeout=10)

    def test_should_preserve_each_previous_roll_and_bound_the_new_range(self) -> None:
        limit=combat_table._BATTLE_LIMIT
        last=(0,)*12
        for q in range(-limit,limit+1):
            current=combat_table._battle_rolls(q)
            self.assertTrue(all(1<=b<=100 and a<=b for a,b in zip(last,current,strict=True)))
            if abs(q)<=combat_table.LIMIT:
                self.assertEqual(current,combat_table.rolls(q))
            last=current
        self.assertEqual(combat_table._weighted(combat_table._battle_rolls(43*Q)),{100:65536})
        for invalid in (limit+1,-limit-1,True):
            with self.assertRaises(ValueError):
                combat_table._battle_rolls(invalid)

    def test_should_accept_the_turn_206_shot_only_with_matching_preview_and_kill(self) -> None:
        shot="5308421 2228243 100 43 65536 1 1 single".split()
        detail="100 60 17 0 0 11008 100".split()
        _shot(shot,"5308421,1,2,1,3","vacant",details=detail)
        for effect,preview in (("hp_1","100"),("vacant","99")):
            with self.assertRaises(ValueError):
                _shot(shot,"5308421,1,2,1,3",effect,details=detail[:-1]+[preview])


@unittest.skipUnless((PREVIOUS/"Lua.log").is_file(),"requires turn 200 records")
class ResumeTest(unittest.TestCase):
    @unittest.skipUnless(GAME.is_dir(),"requires local game")
    def test_should_resolve_the_real_60_vs_17_preview_in_the_built_lua(self) -> None:
        controller=_resume70b(GAME)["PairTrial.lua"]
        _syntax(controller)
        start=controller.rindex(b"local wound={",0,controller.index(b"local combatLimit="))
        end=controller.index(b"local function clamp",start)
        with TemporaryDirectory() as temp:
            path=Path(temp)/"preview.lua"
            path.write_bytes(controller[start:end]+b"""
CombatResultParameters={PREVIEW_TEXT_HEALTH=1,DAMAGE_TO=2}
local q,hits=resolve(100,100,60,17,{[2]=0},{[2]=100},true)
assert(q==43*256 and #hits==12)
for i=1,12 do assert(hits[i]==100) end
assert(not resolve(100,100,82,17,{[2]=0},{[2]=100},true))
""")
            subprocess.run(["texlua",str(path)],check=True,timeout=10)

    @unittest.skipUnless((BASE/"Lua.log").is_file(),"requires 201 replay")
    def test_should_reject_lost_council_submission_or_different_research(self) -> None:
        lines=(BASE/"Lua.log").read_text(encoding="utf8",errors="replace").splitlines()
        self.assertEqual(len(_opening201(lines)),2)
        for marker in ("Congress|submitted|201|1|0","|201|1|research|","Congress|vote|201|1|1"):
            with self.assertRaises(ValueError):
                _opening201([s for s in lines if marker not in s])

    @unittest.skipUnless((WIDE/"Lua.log").is_file() and (BASE/"Lua.log").is_file(),"requires both 206 runs")
    def test_should_replay_the_same_opening_and_confirm_the_previously_blocked_shot(self) -> None:
        before,after=[(p/"Lua.log").read_text(encoding="utf8",errors="replace").splitlines() for p in (BASE,WIDE)]
        old,new=[[s for s in log if s.startswith("PairTrial: PAIR5|")] for log in (before,after)]
        self.assertEqual(old[1:750],new[1:750])
        self.assertEqual(old[750:],["PairTrial: PAIR5|751|206|0|refuse|ranged_bounds"])
        self.assertIn("PairTrial: RangedBounds|206|0|5308421|2228243|100|100|60|17|0|0|100",before)
        self.assertIn("PairTrial: ShotCheck|751|206|0|5308421|2228243|100|100|60|17|0|0|11008|100",after)
        self.assertEqual(new[750:754],[
            "PairTrial: PAIR5|751|206|0|shot|5308421|2228243|100|43|65536|1|3|single",
            "PairTrial: PAIR5|752|206|0|sent|ranged|5308421,12,16,12,14|-",
            "PairTrial: PAIR5|753|206|0|effect|vacant",
            "PairTrial: PAIR5|754|206|0|observed|ranged|5308421,12,16,12,14"])
        with (WIDE/"CombatLog.csv").open(encoding="utf-8-sig",newline="") as stream:
            hit=[r for r in csv.reader(stream,skipinitialspace=True) if r[:5]==["206","0","1","1:1","5308421:2228243"]]
        self.assertEqual([r[7:] for r in hit],[["60","14","0","3","0","100"]])

    @unittest.skipUnless(GAME.is_dir() and (WIDE/"branch.json").exists() and (BASE/"branch.json").exists(),
                         "requires two archived 201 branches")
    def test_should_audit_both_branches_against_their_own_scripts(self) -> None:
        for folder,build in ((BASE,_resume70),(WIDE,_resume70b)):
            result=_audit70(GAME,folder,build(GAME)["PairTrial.lua"])
            self.assertEqual(json.loads(json.dumps(result)),json.loads((folder/"branch.json").read_text()))
            self.assertFalse(result["training_eligible"])

    @unittest.skipUnless(GAME.is_dir() and (EXIT/"branch.json").exists(),"requires archived 70c")
    def test_should_separate_garrison_fit_and_the_three_boundary_observations(self) -> None:
        result=_report(EXIT)
        self.assertEqual((result["cap"],result["heal"]),(200,20))
        self.assertEqual([(r["seat"],r["train"],r["best"],r["train_error"],r["test"]) for r in result["models"]],
                         [(0,5,[20],0,0),(1,46,[20],0,0)])
        self.assertEqual([(r["predicted"],r["observed"]) for r in result["models"][1]["boundary"]],
                         [(132,132),(153,153),(20,20)])
        stalled=[r for r in result["pairs"] if (r["seat"],r["city"],r["x"],r["y"])==(1,131073,11,20)
                 and r["wall"]==r["next_wall"]==0 and r["after"]<r["hp"]==r["next_hp"]]
        self.assertEqual((len(stalled),sum(r["shots"] for r in stalled),
                          sum(r["hp"]-r["after"] for r in stalled)),(21,35,266))

    @unittest.skipUnless(GAME.is_dir() and (EXIT/"branch.json").exists(),"requires archived 70c")
    def test_should_confirm_two_great_people_reached_their_destinations(self) -> None:
        summary=_audit70(GAME,EXIT,_resume70c(GAME)["PairTrial.lua"])
        self.assertEqual(json.loads(json.dumps(summary)),json.loads((EXIT/"branch.json").read_text()))
        self.assertIn((210,1,10944518,11010067,866,826,785),summary["exits"])
        self.assertIn((213,1,11010067,11206687,866,827,787),summary["exits"])
        self.assertIn((221,583,1,0),summary["owner_changes"])
        self.assertIn((223,583,0,62),summary["owner_changes"])
        self.assertIn((233,583,62,1),summary["owner_changes"])
        self.assertEqual(summary["stop"],["241","1","refuse","ranged_bounds"])
        self.assertEqual((summary["hands"],summary["confirmed"],summary["pending"]),(81,2960,None))
        self.assertFalse(summary["training_eligible"])

    def test_should_reject_swapped_or_missing_pages(self) -> None:
        lines=(PREVIOUS/"Lua.log").read_text(encoding="utf8",errors="replace").splitlines()
        self.assertTrue(_prior_steps(_memory200(lines),200,(1449290427,1430086296)))
        for seat,seq in enumerate((2211,2309)):
            i=lines.index(f"PairTrial: PAIR5|{seq}|200|{seat}|end_requested")
            for bad in (lines[:i-1]+lines[i:],lines[:i-2]+[lines[i-1],lines[i-2]]+lines[i:]):
                with self.assertRaises(ValueError):
                    _memory200(bad)

    def test_should_reject_wrong_checkpoint(self) -> None:
        with patch("client.lab_branch201.SOURCE",PREVIOUS/"auto/AutoSave_0200.Civ6Save"):
            with self.assertRaisesRegex(ValueError,"unverified turn 201"):
                _resume70(GAME)

    @unittest.skipUnless(GAME.is_dir(),"requires local game")
    def test_should_preserve_previous_build_and_only_restore_the_current_seat(self) -> None:
        self.assertEqual(_resume69(GAME)["PairTrial.lua"],(PREVIOUS/"PairTrial.lua").read_bytes())
        files=_resume70(GAME)
        script=files["PairTrial.lua"]
        _syntax(script)
        for clause in (b"trial.turn=201",b"trial.rounds=100",b"turn>301",b"Game.GetLocalPlayer()~=seat",
                       b"and 6 or 10",b"and 1449290427 or 1430086296",b"study66(p,restored)"):
            self.assertTrue(clause in script,clause)
        self.assertIn(b"Lab201_aa1153d4ffd914e1",files["HostGame.lua"])
