"""核对多城落地位置、重新报价、已占用地块与确认失败。"""
from pathlib import Path
import shutil
import unittest
import zipfile

from client.check_duo import inspect
from client.duo_pack import _scripts
import test_duo
from test_volley_guest import _run_extra


def verify_archive(path: Path,nodes: list[str],edges: list[str]) -> str:
    with zipfile.ZipFile(path) as z:
        if z.testzip() is not None:
            raise ValueError("corrupted archive")
        return _run_extra(z.read("PairTrial/PairTrial.lua").decode(),
                          z.read("PairTrial/PairTrialChange.lua").decode(),nodes,edges,
                          "district","test_empire.lua")


class DistrictGuest(unittest.TestCase):
    @unittest.skipUnless(shutil.which("texlua"),"requires texlua")
    def test_should_confirm_both_tile_and_cost_and_requote_next_city(self) -> None:
        data=test_duo.PairTests
        data.setUpClass()
        args=(data.policy,data.policy,data.edges,841729,381629,10,list(range(24)),[0.0]*14+[1.0])
        with self.assertRaises(ValueError):
            _scripts(*args,districts=[1]*6)
        body,change=_scripts(*args,expansion=True,cards=[1.0]*7,builder=[-1]*6,districts=[1,0,0,0,0,0])
        log=_run_extra(body,change,data.nodes,data.edges,"district","test_empire.lua")
        audit=inspect(log.splitlines(),10)
        self.assertEqual(audit.requests["district"],4)
        self.assertEqual(audit.unattributed,0)
        self.assertIn("|572,571,3,30",log)
        self.assertIn("|612,611,3,51",log)
        for old,new in [("|placed,572,30","|placed,572,51"),("|placed,612,51","|placed,572,51"),
                        ("7,DISTRICT_CAMPUS,4,2","7,DISTRICT_CAMPUS,0,0"),
                        ("11,DISTRICT_CAMPUS,0,2","11,DISTRICT_CAMPUS,4,2"),
                        ("7,DISTRICT_CAMPUS,4,2","7,DISTRICT_THEATER,4,2"),
                        ("|612,611,3,51","|612,611,3,0")]:
            with self.subTest(old=old),self.assertRaises(ValueError):
                inspect(log.replace(old,new).splitlines(),10)
