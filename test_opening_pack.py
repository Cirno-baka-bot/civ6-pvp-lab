"""首回合动作试验的分席、拒绝和确认路径。"""
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
import unittest
import xml.etree.ElementTree as ET
import zipfile

from client.opening_pack import CLIENT, script


def fixtures(body: str, edges: list[str], seat: int) -> str:
    with TemporaryDirectory() as folder:
        path = Path(folder)/"run.lua"
        path.write_text(body,encoding="utf8")
        expected = Path(folder)/"edges"
        expected.write_bytes(("\n".join(edges)+"\n").encode())
        return subprocess.check_output(["texlua",str(CLIENT/"test_opening.lua"),str(path),
                                        str(expected),str(seat)],text=True,timeout=15)


def check_zip(path: Path, nodes: list[str], edges: list[str], seat: int) -> str:
    with zipfile.ZipFile(path) as z:
        if z.testzip() is not None:
            raise ValueError("damaged archive")
        names = sorted(z.namelist())
        if names != ["OpeningTrial/OpeningTrial."+ext for ext in ("lua","modinfo","xml")]:
            raise ValueError("unexpected archive contents")
        manifest = ET.fromstring(z.read(names[1]))
        if [e.text for e in manifest.findall("./Files/File")] != ["OpeningTrial.xml","OpeningTrial.lua"]:
            raise ValueError("manifest mismatch")
        ET.fromstring(z.read(names[2]))
        return fixtures(z.read(names[0]).decode(),nodes+edges,seat)


class OpeningPackTests(unittest.TestCase):
    def setUp(self) -> None:
        self.policy: dict[str,object] = {"weights":[-1.0]+[0.0]*7,"draw":1}
        self.edges: list[str] = []
        for kind in ("tech","civic"):
            prefix = kind.upper()+"_"
            names = [prefix+str(i) for i in range(6)]
            self.policy[kind] = names
            self.edges.extend(n+">"+prefix+"ROOT" for n in names)
        self.edges.sort()

    def test_invalid_identifiers(self) -> None:
        for a,b,c in [(0,1,0),(1,1,2),(1,-1,0),(1,1,True),(2**32,1,1)]:
            with self.assertRaises(ValueError):
                script(self.policy,self.edges,a,b,c)
        with self.assertRaises(ValueError):
            script(self.policy,[";"],1,1,0)

    @unittest.skipUnless(shutil.which("texlua"), "requires texlua")
    def test_both_seats(self) -> None:
        for seat in (0,1):
            with self.subTest(seat=seat):
                body=script(self.policy,self.edges,610129,810129,seat)
                log=fixtures(body,self.edges,seat)
                self.assertEqual(log.count("|sent|"),4)
                self.assertEqual(log.count("|observed|"),4)
                self.assertIn(f"OPEN1|{seat}|complete",log)
                for key in ("EndTurn","SaveGame","RequestCommand","Autoplay"):
                    self.assertNotIn(key,body)
