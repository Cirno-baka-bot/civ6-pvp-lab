"""用同一份下令模块验证引擎路径的接纳条件。"""
from pathlib import Path
import hashlib
import shutil
import subprocess
from tempfile import TemporaryDirectory
import unittest
import zipfile

from client.duo_pack import CLIENT
from client.train_advance import rank


@unittest.skipUnless(shutil.which("texlua"),"requires texlua")
class MarchTests(unittest.TestCase):
    def test_should_share_only_confirmed_scout_departures_with_march(self) -> None:
        guest=(CLIENT/"duo_guest.lua").read_text(encoding="utf8")
        source="\n".join([guest[guest.index("local function observe("):guest.index("local function snapshot(")],
                          guest[guest.index("local function directUnit("):guest.index("local function reviewIdle(")],
                          "return directUnit,observe"])
        with TemporaryDirectory() as tmp:
            path=Path(tmp)/"receipt.lua"
            path.write_bytes(source.encode())
            probe=subprocess.run(["texlua",str(CLIENT/"test_departure.lua"),str(path)],
                                 text=True,capture_output=True,timeout=10)
            self.assertEqual(probe.returncode,0,probe.stdout+probe.stderr)

    def test_should_rally_both_seats_without_reading_hidden_tiles(self) -> None:
        archive=CLIENT.parent/"runs/PairDuel-43.zip"
        if not archive.is_file():
            self.skipTest("requires pre-rally baseline")
        self.assertEqual(hashlib.sha256(archive.read_bytes()).hexdigest(),
                         "cb37b8efb62f7a6c59ec311238ca943603a5972ba08635310624290a2cf10d08")
        with zipfile.ZipFile(archive) as z:
            body=z.read("PairTrial/PairTrial.lua").decode()
        start=body.index("local march=(function()")
        middle=body.index("local campaign=(function()",start)
        end=body.index("local builder=(function()",middle)
        with TemporaryDirectory() as tmp:
            path=Path(tmp)/"campaign.lua"
            def run(memory: bool,steps: bool) -> list[int]:
                code=["trial={seat=0}", "local function gate() return true end",
                      "local scout,allowed,openLand=(function()",
                      (CLIENT/"duo_scout.lua").read_text(encoding="utf8"),"end)()",
                      body[body.index("local advance=(function()"):start]]
                for name,changed,old in (("march",steps,body[start:middle]),("campaign",memory,body[middle:end])):
                    if changed:
                        code.extend([f"local {name}=(function()",(CLIENT/f"duo_{name}.lua").read_text(encoding="utf8"),
                                     "end)()"])
                    else:
                        code.append(old)
                path.write_bytes("\n".join([*code,"return campaign,scout"]).encode())
                result=subprocess.run(["texlua",str(CLIENT/"test_rally.lua"),str(path),
                                       "strict" if steps and memory else "compare"],
                                      text=True,capture_output=True,timeout=10,check=False)
                self.assertEqual(result.returncode,0,result.stdout+result.stderr)
                return list(map(int,result.stdout.split()))
            self.assertEqual(run(False,False),[0,0,0])
            self.assertEqual(run(True,False),[28,0,0])
            self.assertEqual(run(False,True),[0,4,0])
            self.assertEqual(run(True,True),[28,28,28])

    def test_should_detour_reserve_roles_and_reject_stale_or_hidden_paths(self) -> None:
        code="\n".join(["local trial={seat=0,turn=1}", "local function gate() return true end",
                         "local scout,allowed,openLand=(function()",
                         (CLIENT/"duo_scout.lua").read_text(encoding="utf8"),"end)()",
                         "local advance=(function()",rank([1,-4,-2,-2,-3]),"end)()",
                         "local rallyWeights={2,1}",
                         (CLIENT/"duo_march.lua").read_text(encoding="utf8")])
        with TemporaryDirectory() as tmp:
            path=Path(tmp)/"march.lua"
            path.write_bytes(code.encode())
            probe=subprocess.run(["texlua",str(CLIENT/"test_march.lua"),str(path)],
                                 text=True,capture_output=True,timeout=10)
            self.assertEqual(probe.returncode,0,probe.stdout+probe.stderr)
            self.assertIn("march cases passed",probe.stdout)
