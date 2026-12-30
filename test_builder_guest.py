"""按席位验证建造者训练、步进、改良、次数及最后一次施工反馈。"""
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
                          "builder","test_builder.lua")


class BuilderGuest(unittest.TestCase):
    @unittest.skipUnless(shutil.which("texlua"),"requires texlua")
    def test_should_verify_tile_and_charge_for_each_operation(self) -> None:
        data=test_duo.PairTests
        data.setUpClass()
        args=(data.policy,data.policy,data.edges,841729,381629,10,list(range(24)),[0.0]*14+[1.0])
        with self.assertRaises(ValueError):
            _scripts(*args,builder=[1]*6)
        body,change=_scripts(*args,expansion=True,cards=[1.0]*7,builder=[-1]*6)
        log=_run_extra(body,change,data.nodes,data.edges,"builder","test_builder.lua")
        self.assertEqual(inspect(log.splitlines(),10).requests["improve"],6)
        self.assertEqual(log.count("|consumed"),2)
        self.assertEqual(log.count("|sent|build|11,UNIT_BUILDER"),1)
        for a,b in [("|effect|consumed","|effect|charges_0"),("|effect|charges_1","|effect|charges_2"),
                    ("43,0,2,2,IMPROVEMENT_MINE","43,0,1,2,IMPROVEMENT_MINE"),
                    ("43,0,2,2,IMPROVEMENT_MINE","43,0,5,2,IMPROVEMENT_MINE"),
                    ("43,0,2,2,IMPROVEMENT_MINE","43,0,2,3,IMPROVEMENT_MINE"),
                    ("IMPROVEMENT_MINE","IMPROVEMENT_UNKNOWN"),("|observed|improve","|observed|skip")]:
            with self.subTest(old=a),self.assertRaises(ValueError):
                inspect(log.replace(a,b).splitlines(),10)
