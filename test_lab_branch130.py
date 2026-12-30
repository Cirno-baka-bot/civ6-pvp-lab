"""验证城内开拓者无令可下时的让路实验。"""
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest

from client.lab_branch130 import PREVIOUS, SOURCE, _resume130
from client.lab_audit130 import _audit130, _evidence
from test_duel import GAME
from test_lab_branch94 import _syntax


class Local130(unittest.TestCase):
    @unittest.skipUnless(GAME.is_dir() and (PREVIOUS.parents[1]/"local-63b/long/Lua.log").exists(),
                         "two local branch logs required")
    def test_should_verify_both_partial_hands_and_reject_missing_exit(self) -> None:
        for second in (False,True):
            result=_audit130(GAME,second)
            self.assertEqual((result["rounds"],result["hands"],result["training_eligible"]),(0,1,False))
        path=PREVIOUS.parents[1]/"local-63b/long/Lua.log"
        lines=path.read_text(encoding="utf8",errors="replace").splitlines()
        for token in ("observed|move|6750260","CityTrace|130|1|5963804"):
            with self.assertRaises(ValueError):
                _evidence([s for s in lines if token not in s],True)

    def test_should_free_one_safe_exit_without_changing_ordinary_moves(self) -> None:
        run=subprocess.run(["texlua","client/test_clear_exit.lua"],text=True,capture_output=True,
                           check=True,timeout=10)
        self.assertIn("NoOrder|130|1|11|UNIT_SETTLER",run.stdout)
        self.assertIn("exit clear",run.stdout)

    @unittest.skipUnless(GAME.is_dir() and SOURCE.exists(),"local game and checkpoint required")
    def test_should_restore_turn_129_but_never_use_partial_turn_130(self) -> None:
        files=_resume130(GAME)
        self.assertIn(b"Lab130_43be6db2e5ff5edd",files["HostGame.lua"])
        self.assertIn(b"turn<130 or turn>151",files["PlayerChange.lua"])
        script=files["PairTrial.lua"]
        self.assertIn(b"trial.rounds=21\ntrial.turn=130",script)
        self.assertIn(b"ClearExit",script)
        self.assertIn(b"CityTrace",script)
        self.assertNotIn(b"|130|0|3139|",script)
        _syntax(script)
        with TemporaryDirectory() as folder:
            path=Path(folder)/"session.lua"
            path.write_bytes(script)
            subprocess.run(["texlua","client/test_resume94.lua",str(path),str(PREVIOUS/"Lua.log"),"130"],
                           check=True,timeout=15,capture_output=True)
