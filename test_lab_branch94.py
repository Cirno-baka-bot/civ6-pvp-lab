"""固定断点的实验文件与进入、退出边界。"""
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest

from client.lab_branch94 import MATCH, _preview, _resume
from client.lab_audit94 import _branch_report, _handoff, _options, _preview_report, _receipts
from test_duel import GAME


def _syntax(script: bytes) -> None:
    with TemporaryDirectory() as folder:
        code=Path(folder)/"trial.lua"
        code.write_bytes(script)
        test=Path(folder)/"syntax.lua"
        test.write_text("assert(loadfile(arg[1]))",encoding="utf8")
        subprocess.run(["texlua",str(test),str(code)],check=True,timeout=10)


class LocalBranch(unittest.TestCase):
    @unittest.skipUnless(GAME.is_dir() and (MATCH.parents[1]/"local-61c/long/Lua.log").exists(),
                         "local continuation required")
    def test_should_validate_117_stop_and_reject_lost_or_swapped_receipts(self) -> None:
        folder=MATCH.parents[1]/"local-61c/long"
        result=_branch_report(GAME,folder)
        self.assertEqual((result["confirmed"],result["hands"],result["precise"]),(1433,47,26))
        self.assertEqual(result["menu"],dict(shots=26,eligible=0,changed=0))
        text=(folder/"Lua.log").read_text(encoding="utf8",errors="replace")
        session=(folder/"PairTrial.lua").read_bytes().splitlines()[0].decode().split('"')[1]
        for before,after in (("Branch94|resume|1","Branch94|resume|0"),("PAIR5|9|94","PAIR5|8|94"),
                             ("|observed|ranged|2490374","|observed|ranged|2490375")):
            with self.assertRaises(ValueError):
                _receipts(text.replace(before,after,1).splitlines(),session)

    def test_should_reject_wrong_handoff_order_or_missing_option(self) -> None:
        path=MATCH.parents[1]/"local-61a/long/Lua.log"
        if not path.exists():
            self.skipTest("preview record required")
        lines=path.read_text(encoding="utf8",errors="replace").splitlines()
        with self.assertRaises(ValueError):
            _handoff([line for line in lines if "OnPlayerChangeClose" not in line],True)
        with self.assertRaises(ValueError):
            _options([line for line in lines if "Lab94|option|4|" not in line])

    @unittest.skipUnless(GAME.is_dir() and (MATCH.parents[1]/"local-61a/long/Lua.log").exists(),
                         "real preview required")
    def test_should_match_one_growth_and_both_lethal_ranges(self) -> None:
        report=_preview_report(GAME)
        self.assertEqual(report["capped_minimum"],[89,92])
        self.assertEqual(report["growth_q8"],{65536:0,131073:108,196610:162,262147:216,327684:218})

    @unittest.skipUnless(GAME.is_dir() and (MATCH.parents[1]/"local-61a/long/Lua.log").exists(),
                         "local checkpoint required")
    def test_should_restore_each_seat_and_reject_changed_shot_menu(self) -> None:
        script=_resume(GAME)["PairTrial.lua"]
        _syntax(script)
        with TemporaryDirectory() as folder:
            code=Path(folder)/"trial.lua"
            code.write_bytes(script)
            preview=MATCH.parents[1]/"local-61a/long/Lua.log"
            subprocess.run(["texlua","client/test_resume94.lua",str(code),str(preview)],
                           check=True,timeout=10,capture_output=True)

    def test_should_only_exit_the_matching_saved_session(self) -> None:
        subprocess.run(["texlua","client/test_quit94.lua"],check=True,capture_output=True,timeout=10)

    @unittest.skipUnless(GAME.is_dir(),"local game required")
    def test_should_preview_all_targets_without_sending_orders(self) -> None:
        panels=_preview(GAME)
        script=panels["PairTrial.lua"]
        self.assertTrue(b"Lab94|option|" in script and b"Food55" in panels["PlayerChange.lua"])
        self.assertTrue(b"Events.UserConfirmedClose()" in script)
        for key in (b"RequestOperation",b"RequestAction",b"RequestCommand",b"|93|1|"):
            self.assertFalse(key in script)
        _syntax(script)
