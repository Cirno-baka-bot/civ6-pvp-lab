"""换卡必须按当前本方槽位和政策类型核对回执。"""
from pathlib import Path
import shutil
import unittest
import zipfile

from client.check_duo import inspect
from client.duo_pack import _scripts
import test_duo
from test_volley_guest import _run_extra


def verify_archive(path: Path,nodes: list[str],edges: list[str],joint: bool=False) -> str:
    with zipfile.ZipFile(path) as z:
        if z.testzip() is not None:
            raise ValueError("corrupted archive")
        return _run_extra(z.read("PairTrial/PairTrial.lua").decode(),
                          z.read("PairTrial/PairTrialChange.lua").decode(),nodes,edges,
                          "joint" if joint else "cards","test_cards.lua")


class CardGuest(unittest.TestCase):
    @unittest.skipUnless(shutil.which("texlua"),"requires texlua")
    def test_should_enforce_free_window_and_read_back_both_slots(self) -> None:
        data=test_duo.PairTests
        data.setUpClass()
        args=(data.policy,data.policy,data.edges,841729,381629,10,list(range(24)),[0.0]*14+[1.0])
        with self.assertRaises(ValueError):
            _scripts(*args,cards=[1.0]*7)
        body,change=_scripts(*args,expansion=True,cards=[-1.0]+[0.0]*6)
        log=_run_extra(body,change,data.nodes,data.edges,"cards","test_cards.lua")
        self.assertEqual(inspect(log.splitlines(),10).requests["cards"],4)
        self.assertEqual(log.count("|deck|"),20)
        self.assertEqual(log.count("|corrected"),2)
        joint=_run_extra(body,change,data.nodes,data.edges,"joint","test_cards.lua")
        audit=inspect(joint.splitlines(),10)
        self.assertEqual((audit.requests["settle"],audit.requests["cards"],audit.requests["build"]),(2,4,10))
        self.assertEqual(joint.count("|snapshot|"),34)
        self.assertIn("|5|0|sent|cards|GOVERNMENT_CHIEFDOM,POLICY_DISCIPLINE,POLICY_COLONIZATION",joint)
        for old,new in [("PAIR3|2|","PAIR2|2|"),("|deck|","|missing|"),
                        ("|deck|GOVERNMENT_CHIEFDOM,POLICY_SURVEY","|deck|GOVERNMENT_CHIEFDOM,POLICY_DISCIPLINE"),
                        ("POLICY_COLONIZATION","EMPTY"),("POLICY_COLONIZATION","POLICY_SURVEY"),
                        ("|corrected","|paid"),("POLICY_SURVEY","OTHER")]:
            with self.subTest(old=old,new=new),self.assertRaises(ValueError):
                inspect(log.replace(old,new).splitlines(),10)
