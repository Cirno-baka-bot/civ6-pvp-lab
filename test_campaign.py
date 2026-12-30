"""隔离热座的模拟接口、行动回执和终局分离。"""
from pathlib import Path
import shutil
import subprocess
import unittest
import zipfile

from client.check_duo import CampaignAudit, inspect
from client.combat_table import STEPS
from client.duo_pack import _scripts
import test_duo
from test_volley_guest import _run_extra


def verify_archive(path: Path,nodes: list[str],edges: list[str]) -> list[str]:
    with zipfile.ZipFile(path) as z:
        if z.testzip() is not None:
            raise ValueError("corrupted archive")
        return _run_extra(z.read("PairTrial/PairTrial.lua").decode(),
                          z.read("PairTrial/PairTrialChange.lua").decode(),nodes,edges,
                          "campaign","test_campaign.lua").split("#SESSION#")


@unittest.skipUnless(shutil.which("texlua"),"requires texlua")
class CampaignTests(unittest.TestCase):
    late: str
    early: str
    science: str

    @classmethod
    def setUpClass(cls) -> None:
        data=test_duo.PairTests
        data.setUpClass()
        args=(data.policy,data.policy,data.edges,841729,381629,10,list(range(24)),[0.0]*14+[1.0])
        body,change=_scripts(*args,expansion=True,cards=[1.0]*7,builder=[-1]*6,districts=[1,0,0,0,0,0],
                             campaign=[1,-4,-2,-2,-3])
        cls.late,cls.early,cls.science=_run_extra(body,change,data.nodes,data.edges,"campaign",
                                                 "test_campaign.lua").split("#SESSION#")

    def test_should_avoid_potentially_lethal_city_counterattack(self) -> None:
        matrix="".join(f"{hits[6]} {max(hits)}\n" for _,hits in STEPS)
        result=subprocess.run(["texlua","client/test_siege_risk.lua","matrix"],input=matrix,cwd=Path(__file__).parent,
                              check=True,capture_output=True,text=True)
        self.assertEqual(result.stdout.strip(),"siege ok")

    def test_should_require_full_campaign_mode(self) -> None:
        data=test_duo.PairTests
        with self.assertRaises(ValueError):
            _scripts(data.policy,data.policy,data.edges,841729,381629,10,list(range(24)),
                     None,campaign=[1]*5)

    def test_should_separate_retention_from_victory(self) -> None:
        full=inspect(self.late.splitlines(),10)
        assert isinstance(full,CampaignAudit)
        self.assertEqual(full.retained_capitals,[(3,0)])
        self.assertEqual((full.all_recorded_cities_held_by,full.winning_seat,full.victory),(0,0,"VICTORY_CONQUEST"))
        self.assertEqual(full.requests["keep"],2)
        self.assertEqual(full.requests["declare"],1)
        self.assertEqual(full.seat_snapshots,6)
        partial=self.late.split("|4|0|start")[0]+"|4|0|complete"
        capital=inspect(partial.splitlines(),3)
        assert isinstance(capital,CampaignAudit)
        self.assertIsNone(capital.all_recorded_cities_held_by)
        self.assertEqual(capital.retained_capitals,[(3,0)])
        self.assertIsNone(capital.winning_seat)

    def test_should_report_unconfirmed_final_attack(self) -> None:
        early=inspect(self.early.splitlines(),10)
        assert isinstance(early,CampaignAudit)
        self.assertEqual(early.unconfirmed,"assault")
        self.assertNotIn("assault",early.requests)
        self.assertEqual(early.retained_capitals,[])
        self.assertIsNone(early.all_recorded_cities_held_by)
        pending=self.late.split("|4|0|effect|kept")[0]+"|4|0|terminal|0|VICTORY_CONQUEST|keep"
        ack=inspect(pending.splitlines(),10)
        assert isinstance(ack,CampaignAudit)
        self.assertTrue(ack.retention_pending)
        self.assertIsNone(ack.all_recorded_cities_held_by)

    def test_should_keep_nonmilitary_result(self) -> None:
        science=inspect(self.science.splitlines(),10)
        assert isinstance(science,CampaignAudit)
        self.assertEqual(science.victory,"VICTORY_TECHNOLOGY")
        self.assertIsNone(science.all_recorded_cities_held_by)
        self.assertEqual(science.retained_capitals,[])

    def test_should_reject_mismatched_targets_feedback_and_late_orders(self) -> None:
        for old,new in [("declare|1,8,0","declare|0,8,0"),("declare|1,8,0","declare|1,10,0"),
                        ("defense,20,0","defense,20,25"),("defense,20,0","defense,20,1"),
                        ("defense,20,0","captured,28,1,1"),("siege|12|","siege|17|"),
                        ("captured,28,1,1","captured,28,1,0"),("captured,28,1,1","captured,11,1,1"),
                        ("captured,30,1,0","captured,30,0,0"),("keep|28,8,0","keep|28,10,0"),
                        ("effect|kept","effect|lost"),("terminal|0|","terminal|2|"),
                        ("VICTORY_CONQUEST|-","VICTORY_CONQUEST|assault"),
                        ("PAIR4|4|","PAIR3|4|")]:
            with self.subTest(old=old,new=new),self.assertRaises(ValueError):
                inspect(self.late.replace(old,new).splitlines(),10)
        with self.assertRaises(ValueError):
            inspect(self.late.splitlines()+["PAIR4|97|4|0|begin"],10)
