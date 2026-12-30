"""双席多城导出包，队列、开拓者和回合末快照必须一一对应。"""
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
                          "empire","test_empire.lua")


class EmpireTest(unittest.TestCase):
    @unittest.skipUnless(shutil.which("texlua"), "requires texlua")
    def test_should_bind_each_settler_queue_and_snapshot_to_its_seat(self) -> None:
        data=test_duo.PairTests
        data.setUpClass()
        body,change=_scripts(data.policy,data.policy,data.edges,841729,381629,10,
                             list(range(24)),[0.0]*14+[1.0],True)
        log=_run_extra(body,change,data.nodes,data.edges,"empire","test_empire.lua")
        audit=inspect(log.splitlines(),10)
        self.assertEqual(audit.requests["build"],10)
        self.assertEqual(audit.requests["settle"],2)
        self.assertEqual(audit.unattributed,0)
        self.assertEqual(log.count("|snapshot|"),34)
        for a,b in [("|founded|7|4|","|founded|7|5|"),("|founded|7|4|","|founded|11|4|"),
                    ("|snapshot|7|","|snapshot|11|"),("|observed|build|7,","|observed|build|11,"),
                    ("|build|7,UNIT_SWORDSMAN","|build|11,UNIT_SWORDSMAN"),
                    ("|UNIT_SWORDSMAN|","|UNIT_WARRIOR|"),("|begin","|sent"),
                    ("PAIR2|2|","PAIR1|2|"),("|2|0|snapshot|","|2|1|snapshot|")]:
            with self.subTest(a=a,b=b),self.assertRaises(ValueError):
                inspect(log.replace(a,b).splitlines(),10)
        short=[line for line in log.splitlines() if "|4|0|snapshot|7|" not in line]
        renumbered=[f"PAIR2|{i}|{line.split('|',2)[2]}" for i,line in enumerate(short,1)]
        with self.assertRaises(ValueError):
            inspect(renumbered,10)
