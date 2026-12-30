"""接近已知位置的局部训练对照。"""
from pathlib import Path
from random import Random
import shutil
import subprocess
from tempfile import TemporaryDirectory
import unittest
import zipfile

from client import train_explore,train_rally
from client.first_trial import ROOT,verify_pilot
from explore_fit import adjacent
from rally_fit import rally_scores
from test_duel import GAME


DIRECT=ROOT/"runs/PairDuel-45.zip"
DETOUR=ROOT/"runs/PairDuel-46.zip"


def march_module(archive_path: Path) -> str:
    with zipfile.ZipFile(archive_path) as archive:
        body=archive.read("PairTrial/PairTrial.lua").decode()
    scout=body[body.index("local scout,allowed,openLand="):body.index("local joint\n")]
    march=body[body.index("local advance=(function()"):body.index("local campaign=(function()")]
    return "\n".join(["local trial={seat=0,turn=1}","local function gate() return true end",
                     "local function print() end",scout,march,"return march"])


class RallyTraining(unittest.TestCase):
    @unittest.skipUnless(GAME.is_dir() and DIRECT.is_file() and DETOUR.is_file()
                         and shutil.which("texlua"),"needs game and Lua")
    def test_should_reproduce_held_out_scores_using_packaged_lua(self) -> None:
        verify_pilot(ROOT/"runs/PairFirst-45.zip")
        verify_pilot(ROOT/"runs/PairFirst-46.zip")
        direct,detour=march_module(DIRECT),march_module(DETOUR)
        for module in (direct,detour):
            self.assertIn("local rallyWeights={2,1}",module)
        results=train_rally.review(GAME,ROOT/"runs/rally-02.json")
        maps=train_explore.inputs(GAME,train_explore.HELD)
        with TemporaryDirectory() as tmp:
            old=Path(tmp)/"direct.lua"
            old.write_text(direct,encoding="utf8")
            path=Path(tmp)/"rally.lua"
            path.write_text(detour,encoding="utf8")
            for i,(name,(w,h,wrap,land,_)) in enumerate(maps.items()):
                goals=Random(50111+i).sample(sorted(land),48)
                data=[str(w*h)," ".join(map(str,land))]
                data.extend(" ".join(map(str,adjacent(w,h,wrap,j))) for j in range(w*h))
                data.append(" ".join(map(str,goals)))
                probe=subprocess.run(["texlua",str(ROOT/"client/test_rally_field.lua"),str(path),str(old)],
                                     input="\n".join(data)+"\n",text=True,capture_output=True,timeout=30)
                self.assertEqual(probe.returncode,0,probe.stdout+probe.stderr)
                pairs,(base,learned)=results[name]
                count,prior,hits,detours=map(int,probe.stdout.split())
                self.assertEqual((count,prior),(pairs,learned))
                self.assertEqual((hits,detours),[(7700,259),(7009,572),(11336,463)][i])
                self.assertGreater(hits,prior)
                self.assertGreater(detours,0)
                self.assertGreater(learned,base)

    def test_should_reach_all_targets_on_open_fields(self) -> None:
        for wrap in (True,False):
            self.assertEqual(rally_scores(18,16,wrap,list(range(288)),adjacent,[(0,0),(2,-1)],34,10,30),
                             (300,[300,300]))
        total,counts=rally_scores(8,4,False,[1,6],adjacent,[(1,0)],27,2,None)
        self.assertEqual((total,counts),(2,[0]))

    def test_should_reject_repeated_missing_or_disconnected_inputs(self) -> None:
        for land in ([0,0],[99],[0]):
            with self.assertRaises(ValueError):
                rally_scores(8,8,False,land,adjacent,[(1,0)],13,1,1)

    def test_should_not_route_through_a_gap_in_land(self) -> None:
        self.assertEqual(rally_scores(8,4,False,[1,6],adjacent,[(0,0),(1,1)],27,2,1),(2,[0,0]))
        self.assertEqual(rally_scores(8,4,False,[1,6,2,5],adjacent,[(0,0)],27,4,1),(4,[2]))
