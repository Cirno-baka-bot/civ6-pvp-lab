"""本地 64 版调度、近战城市候选及隔离验证。"""
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest

from client.lab_branch64 import CLIENT, _civilian, _resume64, _schedule, _siege, _unstack
from client.lab_audit64 import _audit64, _claims
from saves import unpack
from state_probe import _catalog, _parse
from test_duel import GAME
from test_lab_branch94 import _syntax


def _exercise(code: bytes,fixture: str,*args: str) -> None:
    with TemporaryDirectory() as tmp:
        path=Path(tmp)/"module.lua"
        path.write_bytes(code)
        result=subprocess.run(["texlua",str(CLIENT/fixture),*args,str(path)],timeout=15,
                              text=True,capture_output=True)
        if result.returncode:
            raise AssertionError(result.stdout+result.stderr)


class Local64(unittest.TestCase):
    @unittest.skipUnless(GAME.is_dir() and (CLIENT.parent/"runs/local-64b/long/Lua.log").exists(),
                         "real turn 130 to 143 records required")
    def test_should_verify_both_captures_and_stop_on_a_returning_city(self) -> None:
        folder=CLIENT.parent/"runs/local-64b/long"
        summary=_audit64(GAME,folder)
        self.assertEqual((summary["rounds"],summary["confirmed"],summary["pending"]),(13,1215,None))
        self.assertEqual(summary["stop"],["143","0","refuse","unexpected_city"])
        self.assertFalse(summary["training_eligible"])
        self.assertEqual(summary["early_claims"],["GREAT_PERSON_INDIVIDUAL_ZHOU_DAGUAN",
                                                  "GREAT_PERSON_INDIVIDUAL_ANA_NZINGA"])
        self.assertEqual(summary["owner_changes"],[(131,531,0,1),(134,531,1,62),(134,823,1,0),
                                                   (136,823,0,62),(143,531,62,0)])
        self.assertEqual(summary["menu"],{"shots":20,"eligible":1,"changed":0})
        catalog=_catalog(GAME)
        for turn,seat,uid,kind,site,damage in (
            (131,1,5963804,"UNIT_COURSER",531,19),(134,0,2686982,"UNIT_KNIGHT",823,89)
        ):
            path=folder/"auto"/f"AutoSave_{turn:04d}.Civ6Save"
            state=_parse(unpack(path.read_bytes())[1],catalog,side=40)
            unit=state.units[seat,uid]
            self.assertEqual((unit.kind,unit.plot,unit.damage),(kind,site,damage))
            self.assertEqual(state.cities[site][0],seat)
            if turn==131:
                self.assertEqual([state.units[1,i].plot for i in (5898273,6619186,6750260,6815797)],
                                 [907,826,905,866])

    @unittest.skipUnless(GAME.is_dir() and (CLIENT.parent/"runs/local-64a/long/Lua.log").exists(),
                         "real turn 130 records required")
    def test_should_preserve_the_first_capture_and_builder_interruption(self) -> None:
        folder=CLIENT.parent/"runs/local-64a/long"
        summary=_audit64(GAME,folder,workers=False)
        self.assertEqual((summary["confirmed"],summary["rounds"],summary["pending"]),(93,0,None))
        self.assertEqual(summary["combat"],{"shell":3,"assault":2})
        self.assertEqual(summary["stop"],["130","1","refuse","no_order"])
        self.assertEqual(summary["early_claims"],["GREAT_PERSON_INDIVIDUAL_ZHOU_DAGUAN",
                                                  "GREAT_PERSON_INDIVIDUAL_ANA_NZINGA"])
        self.assertEqual(summary["owner_changes"],[])
        text=(folder/"Lua.log").read_text(encoding="utf8",errors="replace")
        self.assertIn("|observed|keep|655369,11,13",text)
        self.assertIn("NoOrder|130|1|6619186|UNIT_BUILDER",text)

    def test_should_reject_late_recruits_or_wrong_grants(self) -> None:
        prefix="PairTrial: PAIR5|"
        rows=[prefix+row for row in ("1|130|1|sent|recruit|A|merchant,3,200,120,2,2",
                                    "2|130|1|effect|1,3,200,130","3|130|1|observed|recruit|A")]
        self.assertEqual(_claims(rows),["A"])
        for invalid in (rows[:2],rows+rows,[prefix+"0|130|1|sent|skip|x|-"]+rows,
                        [rows[0],rows[1].replace("1,3,200","0,3,200"),rows[2]]):
            with self.assertRaises(ValueError):
                _claims(invalid)

    def test_should_confirm_each_new_claim_before_rechecking_the_list(self) -> None:
        _exercise(_schedule((CLIENT/"duo_people.lua").read_bytes()),"test_lab_recruit.lua")

    def test_should_reassess_exits_after_recruitment(self) -> None:
        _exercise(_civilian((CLIENT/"lab_clear_exit.lua").read_bytes()),"test_clear_exit.lua")

    def test_should_allow_workers_to_use_an_exit_only_when_stacked_and_blocked(self) -> None:
        _exercise(_unstack((CLIENT/"duo_scout.lua").read_bytes()),"test_unstack.lua")

    def test_should_use_visible_city_and_two_previews_without_overlay(self) -> None:
        _exercise(_siege((CLIENT/"duo_campaign.lua").read_bytes()),"test_siege_risk.lua","adjacent")

    @unittest.skipUnless(GAME.is_dir(),"local game required")
    def test_should_schedule_claims_before_moving_civilians(self) -> None:
        script=_resume64(GAME)["PairTrial.lua"]
        _syntax(script)
        self.assertLess(script.index(b"people.recruit(nil,true)"),script.index(b"expected.cleared="))
        self.assertLess(script.index(b"expected.cleared="),script.index(b"local u=p:GetUnits():GetFirstReadyUnit()"))
        self.assertEqual(script.count(b"CityTrace"),1)
        self.assertEqual(script.count(b"cityTargets(u)"),3)
        self.assertIn(b"if pending then return false end",script)
