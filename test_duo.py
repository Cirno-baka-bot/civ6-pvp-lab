"""对导出双席控制器跑完整模拟接口序列并独立核对日志。"""
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
import unittest
from xml.etree import ElementTree as ET
import zipfile

from client.check_duo import inspect
from client.duo_pack import CLIENT, scripts


class MidTurnTests(unittest.TestCase):
    @unittest.skipUnless(shutil.which("texlua"),"requires texlua")
    def test_should_require_owned_research_before_accepting_an_empty_head(self) -> None:
        source=(CLIENT/"duo_guest.lua").read_text(encoding="utf8")
        start=source.index("local function researchStable(")
        code=source[start:source.index("local function active()",start)]
        with TemporaryDirectory() as folder:
            script=Path(folder)/"mid.lua"
            script.write_text("""
local expected={tech=7,civic=3}
local current,known=8,false
local t={GetResearchingTech=function() return current end,
    HasTech=function(_,i) return i==7 and known end}
local c={GetProgressingCivic=function() return current end,
    HasCivic=function(_,i) return i==3 and known end}
local p={GetTechs=function() return t end,GetCulture=function() return c end}
""" +code+ """
assert(not researchStable(p,"tech") and expected.tech==7)
current=-1
assert(not researchStable(p,"tech") and not researchStable(p,"civic"))
known=true
current=8
assert(not researchStable(p,"tech"))
current=-1
assert(researchStable(p,"tech") and expected.tech==nil)
assert(researchStable(p,"civic") and expected.civic==nil)
""",encoding="utf8")
            subprocess.run(["texlua",str(script)],check=True,timeout=5)


def run_fixture(body: str, change: str, nodes: list[str], edges: list[str], combat: bool=False) -> str:
    with TemporaryDirectory() as folder:
        paths=[Path(folder)/s for s in ("PairTrial.lua","PairTrialChange.lua","graph.txt")]
        for path, content in zip(paths,(body,change,"\n".join(nodes+edges)+"\n"),strict=True):
            path.write_bytes(content.encode())
        result=subprocess.run(["texlua",str(CLIENT/"test_duo.lua"),*map(str,paths),"combat" if combat else "normal"],
                              timeout=20,capture_output=True,text=True)
        if result.returncode:
            raise ValueError(result.stdout[-500:]+result.stderr[-500:])
        return result.stdout


def probe(path: Path, nodes: list[str], edges: list[str], combat: bool=False) -> str:
    with zipfile.ZipFile(path) as archive:
        if archive.testzip() is not None:
            raise ValueError("bad zip")
        prefix="PairTrial/PairTrial"
        manifest=ET.fromstring(archive.read(prefix+".modinfo"))
        files={f"PairTrial/{s.text}" for s in manifest.findall("./Files/File")}
        if (files|{prefix+".modinfo"}!=set(archive.namelist())
                or manifest.findtext("./InGameActions/ReplaceUIScript/Properties/LuaContext")!="PlayerChange"):
            raise ValueError("manifest changed")
        ET.fromstring(archive.read(prefix+".xml"))
        return run_fixture(archive.read(prefix+".lua").decode(),archive.read(prefix+"Change.lua").decode(),
                           nodes,edges,combat)


class PairTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.policy: dict[str,object]={"weights":[-1]+[0]*7,"draw":5}
        cls.edges: list[str]=[]
        cls.nodes: list[str]=[]
        for kind in ("tech","civic"):
            prefix=kind.upper()+"_"
            root=prefix+"ROOT"
            goals=[prefix+str(i) for i in range(6)]
            cls.policy[kind]=goals
            cls.nodes.extend(goals+[root])
            cls.edges.extend(g+">"+root for g in goals)
        cls.edges.sort()

    def test_invalid_limits(self) -> None:
        for limit in (True,0,-1,11):
            with self.assertRaises(ValueError):
                scripts(self.policy,self.policy,self.edges,1,2,limit,list(range(24)))

    @unittest.skipUnless(shutil.which("texlua"),"requires texlua")
    def test_should_open_paused_hotseat_before_requiring_complete_turn(self) -> None:
        body,change=scripts(self.policy,self.policy,self.edges,841729,381629,10,list(range(24)))
        lines=run_fixture("LabPaused=true\n"+body,change,self.nodes,self.edges).splitlines()
        self.assertEqual(inspect(lines,10).rounds,10)

    @unittest.skipUnless(shutil.which("texlua"),"requires texlua")
    def test_two_seat_handshake(self) -> None:
        body,change=scripts(self.policy,self.policy,self.edges,841729,381629,10,list(range(24)))
        for unsafe in ("UserForced","GetHotseatPassword","SetWantsPause","SetLocalPlayer","SaveGame"):
            self.assertNotIn(unsafe,body+change)
        lines=run_fixture(body,change,self.nodes,self.edges).splitlines()
        report=inspect(lines,10)
        self.assertEqual(report.rounds,10)
        self.assertEqual(report.total_observed,50)
        self.assertEqual(report.requests,dict(found=2,tech=4,civic=2,unit=4,move=36,skip=2))
        self.assertEqual(report.unattributed,0)
        self.assertEqual(report.unchanged,50)
        changed=lines.copy()
        i=next(i for i,line in enumerate(lines) if "|snapshot|" in line)
        changed[i]=changed[i].replace("UNIT_WARRIOR","UNIT_SCOUT")
        cross=lines.copy()
        cross[0]=cross[0].replace("|0|start","|1|start")
        mismatched=lines.copy()
        mismatched[3]=mismatched[3].replace("UNIT_SETTLER","UNIT_OTHER")
        for damaged in ([],lines[:-1],lines+lines,lines[1:],changed,cross,mismatched,
                        lines[:12]+lines[13:],lines[:6]+[lines[5]]+lines[6:]):
            with self.assertRaises(ValueError):
                inspect(damaged,10)
        outside=lines.copy()
        j=next(i for i,line in enumerate(lines) if "|2|0|snapshot|" in line)
        outside[j]=outside[j].replace("UNIT_WARRIOR","UNIT_SCOUT")
        self.assertEqual(inspect(outside,10).unattributed,2)
        fight=run_fixture(body,change,self.nodes,self.edges,True)
        self.assertEqual(inspect(fight.splitlines(),10).requests["melee"],1)
        with self.assertRaises(ValueError):
            inspect(fight.replace("|effect|damage","|effect|unknown").splitlines(),10)
        with self.assertRaises(ValueError):
            inspect(fight.replace("|preview|42","|preview|43").splitlines(),10)
