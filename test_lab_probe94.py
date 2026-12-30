"""验证独立热座预览的进入条件和数据范围。"""
import subprocess
import tempfile
from pathlib import Path
import unittest

from client.lab_probe94 import MATCH, _growth, _probe, _review
from food_probe import _City
from test_duel import GAME


class CheckpointPreview(unittest.TestCase):
    def test_should_reject_double_food_tick_missing_or_duplicate_city(self) -> None:
        cities={i:_City(5,3196,3072,512,54,5,2,3,2304,()) for i in range(5)}
        rows=[[str(i),"5","12.90625","12","9"] for i in cities]
        self.assertEqual(_growth(cities,rows),dict.fromkeys(cities,108))
        for wrong in (rows[:-1],rows+[rows[0]],rows[1:]+[["0","5","13.328125","12","9"]]):
            with self.assertRaises(ValueError):
                _growth(cities,wrong)

    @unittest.skipUnless(GAME.is_dir() and (MATCH.parents[1]/"local-60b/long/Lua.log").exists(),
                         "archived experiment required")
    def test_should_reconcile_two_reloads_and_keep_preview_separate_from_combat(self) -> None:
        report=_review(GAME)
        self.assertEqual(report["original_observations"],696)
        self.assertEqual(report["food_gain_q8"],{65536:0,131073:108,196610:162,262147:216,327684:218})
        self.assertEqual(report["shot"],dict(unit=2490374,target=2883592,hp=25,min_damage=71,max_damage=100,issued=False))
        self.assertTrue(report["exit_helper_failed"])

    def test_should_wait_for_settlement_and_reject_wrong_phase(self) -> None:
        subprocess.run(["texlua","client/test_probe94.lua"],check=True,capture_output=True,timeout=10)

    def test_should_load_only_unique_compatible_local_copy(self) -> None:
        subprocess.run(["texlua","client/test_load94.lua"],check=True,capture_output=True,timeout=10)

    @unittest.skipUnless(GAME.is_dir(),"local game required")
    def test_should_embed_only_first_seat_and_no_orders(self) -> None:
        files=_probe(GAME)
        script=files["PairTrial.lua"]
        self.assertIn(b"|93|0|10359|",script)
        self.assertNotIn(b"|93|1|",script)
        for key in (b"RequestOperation",b"RequestCommand",b"EndTurn(",b"RequestPlayerOperation",
                    b"RequestAction",b"ActionTypes.ACTION_ENDTURN"):
            self.assertFalse(key in script.replace(b"UserConfiguration.IsAutoEndTurn()",b""),key)
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"probe.lua"
            path.write_bytes(script)
            check=Path(d)/"syntax.lua"
            check.write_text("assert(loadfile(arg[1]))",encoding="utf8")
            subprocess.run(["texlua",str(check),str(path)],check=True,timeout=10)
