"""验证最终热座包中两箭的真实 Lua 分支。游戏 API 由夹具提供。"""
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
import unittest
import zipfile

from client.check_duo import inspect
from client.duo_pack import CLIENT, _scripts


def run_ranged(body: str,change: str,nodes: list[str],edges: list[str]) -> str:
    return _run_extra(body,change,nodes,edges,"ranged","test_volley.lua")


def _run_extra(body: str,change: str,nodes: list[str],edges: list[str],mode: str,fixture: str,
               native: str="") -> str:
    with TemporaryDirectory() as folder:
        paths=[Path(folder)/s for s in ("PairTrial.lua","PairTrialChange.lua","graph.txt")]
        for path,content in zip(paths,(body,change,"\n".join(nodes+edges)+"\n"),strict=True):
            path.write_bytes(content.encode())
        extra=[str(CLIENT/"test_empire.lua")] if mode=="joint" else []
        if mode=="district":
            extra=[str(CLIENT/"test_district.lua")]
        if mode=="support":
            extra=[str(CLIENT/"test_support.lua")]
        if mode=="strategy":
            extra=[str(CLIENT/"test_strategy.lua")]
        if mode in ("long","idle","government","governor","counsel","seats","study","people",
                    "clash","settler","veteran","upgrade"):
            scenario_file=f"test_{mode}.lua"
            mode="strategy"
            extra=[str(CLIENT/"test_strategy.lua"),str(CLIENT/scenario_file)]
            if "local borderWeights={" in body:
                extra.append("border")
            if "--CHECK_HANDOFF--" in native:
                if "--CHECK_FIRST--" in native:
                    extra.append(str(CLIENT/"test_duel.lua"))
                if "--CHECK_LAUNCH--" in native:
                    extra.append(str(CLIENT/"test_launch.lua"))
                extra.append(str(CLIENT/"test_handoff.lua"))
        result=subprocess.run(["texlua",str(CLIENT/"test_duo.lua"),*map(str,paths),
                               mode,str(CLIENT/fixture),*extra],
                              timeout=20,capture_output=True,text=True,input=native)
        if result.returncode:
            raise ValueError(result.stdout[-600:]+result.stderr[-500:])
        return result.stdout


def verify_archive(path: Path,nodes: list[str],edges: list[str]) -> str:
    with zipfile.ZipFile(path) as z:
        if z.testzip() is not None:
            raise ValueError("corrupted archive")
        return run_ranged(z.read("PairTrial/PairTrial.lua").decode(),
                          z.read("PairTrial/PairTrialChange.lua").decode(),nodes,edges)


class VolleyGuest(unittest.TestCase):
    @unittest.skipUnless(shutil.which("texlua"), "requires texlua")
    def test_rescan_after_each_shot(self) -> None:
        policy: dict[str,object]={"weights":[-1]+[0]*7,"draw":5}
        edges: list[str]=[]
        nodes: list[str]=[]
        for kind in ("tech","civic"):
            prefix=kind.upper()+"_"
            root=prefix+"ROOT"
            goals=[prefix+str(i) for i in range(6)]
            policy[kind]=goals
            nodes.extend(goals+[root])
            edges.extend(g+">"+root for g in goals)
        edges.sort()
        weights=[0.0]*14+[1.0]
        body,change=_scripts(policy,policy,edges,841729,381629,10,list(range(24)),weights)
        log=run_ranged("LabZeroDefense=true\n"+body,change,nodes,edges)
        self.assertEqual(inspect(log.splitlines(),10).requests["ranged"],2)
        for invalid in (log.replace("|hp_4","|hp_29"),log.replace("|32768|","|32769|"),
                        log.replace("|shot|2|","|shot|3|"),log.replace("|single","|learned")):
            with self.assertRaises(ValueError):
                inspect(invalid.splitlines(),10)
