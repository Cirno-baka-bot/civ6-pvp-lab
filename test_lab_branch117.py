"""第 117 回合断点与每手操作保护。"""
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest

from client.lab_branch117 import PREVIOUS, SOURCE, _memory116, _resume117
from client.lab_audit117 import _audit117, _limits
from test_duel import GAME
from test_lab_branch94 import _syntax


class Local117(unittest.TestCase):
    @unittest.skipUnless(GAME.is_dir() and (PREVIOUS.parents[1]/"local-62a/long/Lua.log").exists(),
                         "local turn 130 evidence required")
    def test_should_reproduce_real_handoff_and_stop(self) -> None:
        result=_audit117(GAME,PREVIOUS.parents[1]/"local-62a/long")
        self.assertEqual(result["opening"],dict(previous=69,current=69,prefix=29,shared=66))
        self.assertEqual(result["limits"],dict(first=64,limit=188,largest=80,completed_at_64_or_more=11))
        self.assertEqual((result["confirmed"],result["pending"],result["hands"]),(1111,None,27))
        self.assertEqual(result["stop"],["130","1","refuse","no_order"])

    def test_should_allow_65th_receipt_only_in_a_larger_hand(self) -> None:
        lines=["PairTrial: LabLimit|117|0|3|64","PairTrial: PAIR5|1|117|0|end_requested",
               "PairTrial: LabLimit|117|1|41|188"]
        lines.extend(f"PairTrial: PAIR5|{i+2}|117|1|observed|move|{i}" for i in range(65))
        lines.append("PairTrial: PAIR5|67|117|1|end_requested")
        self.assertEqual(_limits(lines)["largest"],65)
        for budget in ("PairTrial: LabLimit|117|1|3|64","PairTrial: LabLimit|117|1|41|257",
                       "PairTrial: LabLimit|117|0|41|188",""):
            with self.assertRaises(ValueError):
                _limits(lines[:2]+[budget]+lines[3:])

    def test_should_bound_each_hand_by_its_own_units(self) -> None:
        subprocess.run(["texlua","client/test_lab_budget.lua"],check=True,timeout=10)

    @unittest.skipUnless(SOURCE.exists(),"local replay required")
    def test_should_ignore_partial_turn_and_reject_lost_page(self) -> None:
        lines=(PREVIOUS/"Lua.log").read_text(encoding="utf8",errors="replace").splitlines()
        cut=lines.index("PairTrial: PAIR5|4183|117|0|start")
        self.assertEqual(_memory116(lines),_memory116(lines[:cut]))
        with self.assertRaises(ValueError):
            _memory116(lines[:cut-2]+lines[cut-1:])

    @unittest.skipUnless(GAME.is_dir() and SOURCE.exists(),"local game and checkpoint required")
    def test_should_bind_copy_menu_and_seat_before_play(self) -> None:
        files=_resume117(GAME)
        script=files["PairTrial.lua"]
        self.assertIn(b"Lab117_65e850a194138b25",files["HostGame.lua"])
        self.assertIn(b"turn<117 or turn>151",files["PlayerChange.lua"])
        self.assertIn(b"trial.rounds=34\ntrial.turn=117",script)
        self.assertIn(b"commandCount>=commandLimit",script)
        self.assertIn(b"waiting>(loading and 120 or 30)",script)
        self.assertNotIn(b"commandCount>=64",script)
        _syntax(script)
        with TemporaryDirectory() as folder:
            path=Path(folder)/"session.lua"
            path.write_bytes(script)
            subprocess.run(["texlua","client/test_resume94.lua",str(path),str(PREVIOUS/"Lua.log"),"117"],
                           check=True,timeout=15,capture_output=True)
