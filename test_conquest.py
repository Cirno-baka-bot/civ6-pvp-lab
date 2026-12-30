"""对照首场实机统治胜利的会话、战斗记录及游戏回执。"""
import csv
import hashlib
from pathlib import Path
import unittest
import zipfile

from client.check_duo import inspect_long
from client.live_summary import _verify_modding,_verify_generation,_verify_save,_PVP_CONTROLLERS

RUNS=Path(__file__).parent/"runs"
FOLDER=RUNS/"local-50a/long"
PACK=RUNS/"PairDuel-50.zip"


@unittest.skipUnless((FOLDER/"Lua.log").is_file() and PACK.is_file(),"requires conquest capture")
class ConquestTests(unittest.TestCase):
    def test_should_confirm_recommended_map_and_all_turn_starts(self) -> None:
        with zipfile.ZipFile(PACK) as archive:
            body=archive.read("PairTrial/PairTrial.lua")
        self.assertIn(hashlib.sha256(body).hexdigest(),_PVP_CONTROLLERS)
        self.assertEqual(body,(FOLDER/"PairTrial.lua").read_bytes())
        log=(FOLDER/"Lua.log").read_text(encoding="utf8",errors="replace").splitlines()
        self.assertFalse(any("SIMULATED_API_ONLY" in line for line in log))
        self.assertEqual([s.split("DUEL1|")[1] for s in log if "DUEL1|" in s],["setup","host","launch"])
        _verify_modding((FOLDER/"Modding.log").read_text(encoding="utf8",errors="replace"))
        _verify_generation(log)
        saves: set[str]=set()
        for turn in range(1,68):
            raw=(FOLDER/"auto"/f"AutoSave_{turn:04d}.Civ6Save").read_bytes()
            _verify_save(raw,True)
            saves.add(hashlib.sha256(raw).hexdigest())
        self.assertEqual(len(saves),67)

    def test_should_match_capital_location_and_final_attack_to_game_damage(self) -> None:
        log=(FOLDER/"Lua.log").read_text(encoding="utf8",errors="replace").splitlines()
        rows=[s.split("PAIR5|")[1].split("|") for s in log if "PAIR5|" in s]
        self.assertEqual(rows[3][1:],["1","0","identity","CIVILIZATION_ETHIOPIA","LEADER_MENELIK"])
        self.assertEqual(rows[21][1:],["1","1","identity","CIVILIZATION_BABYLON_STK","LEADER_HAMMURABI"])
        self.assertEqual(rows[25][1:],["1","1","observed","found","65536,26,21,26,21"])
        with (FOLDER/"CombatLog.csv").open(encoding="utf-8-sig",newline="") as stream:
            battles=[r for r in csv.reader(stream,skipinitialspace=True) if r[1] in ("0","1")]
        self.assertEqual(sum(r[3]=="1:1" for r in battles),109)
        hits=[r for r in battles if r[3]=="1:3"]
        previews=[i for i,r in enumerate(rows) if r[3]=="siege"]
        self.assertEqual([int(r[-1]) for r in hits],[15,11,19,34,51,18,53,43,35])
        self.assertEqual([int(rows[i][5]) for i in previews],[200,200,200,181,147,116,98,45,2])
        for fight,i in zip(hits,previews,strict=True):
            preview,order,feedback=rows[i:i+3]
            unit,_,_,x,y=order[5].split(",")
            self.assertEqual((x,y),("26","21"))
            self.assertEqual(fight[:5],[preview[1],"0","1","1:3",unit+":65536"])
            self.assertEqual(preview[2:5],["0","siege","65536"])
            self.assertEqual(preview[6],"0")
            hp=int(preview[5])-int(fight[-1])
            if i==previews[-1]:
                self.assertLessEqual(hp,0)
                self.assertEqual(order[3:6],["sent","assault","1835018,26,20,26,21"])
                self.assertEqual(fight[5],"UNIT_HEAVY_CHARIOT")
                self.assertEqual(feedback[1:],["67","0","terminal","0","VICTORY_CONQUEST","assault"])
                self.assertEqual(feedback,rows[-1])
            else:
                self.assertEqual(feedback[3:],["effect",f"defense,{hp},0"])
        self.assertLess(log.index("PairTrial: PAIR5|"+"|".join(rows[-1])),
                        log.index("EndGameMenu: Showing EndGame Menu"))

    def test_should_validate_session_through_winning_assault(self) -> None:
        log=(FOLDER/"Lua.log").read_text(encoding="utf8",errors="replace")
        result=inspect_long(log.splitlines(),PACK)
        self.assertEqual((result.winning_seat,result.victory,result.unconfirmed),(0,"VICTORY_CONQUEST","assault"))
        self.assertEqual((result.rounds,result.total_observed),(66,2184))
        self.assertIsNone(result.all_recorded_cities_held_by)

    def test_should_require_research_completion_in_the_matching_hand(self) -> None:
        log=(FOLDER/"Lua.log").read_text(encoding="utf8",errors="replace")
        for entry in ("FinishedTech|23|1|4|4|true|true","PairTrial completed\ttech\t11"):
            self.assertIn(entry,log)
            with self.subTest(marker=entry),self.assertRaisesRegex(ValueError,"research"):
                inspect_long(log.replace(entry,"missing",1).splitlines(),PACK)
