"""比较两份对调策略的热座包。只测试模拟接口，不给任何模型记胜。"""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
import zipfile

from client.check_duo import inspect_long
from client.duo_pack import _scripts
from test_volley_guest import _run_extra


def swap_probe(archives: tuple[Path,Path],nodes: list[str],edges: list[str]) -> list[str]:
    logs: list[str]=[]
    common: dict[str,bytes]={}
    comparison: list[str]=[]
    for seat,path in enumerate(archives):
        with zipfile.ZipFile(path) as z:
            if z.testzip() is not None or len(z.namelist())!=len(set(z.namelist())):
                raise ValueError("invalid paired archive")
            files={name:z.read(name) for name in z.namelist()}
        body=files["PairTrial/PairTrial.lua"].decode()
        marker=f"\ntrial.shotSeat={seat}\n"
        if body.count(marker)!=1:
            raise ValueError("incorrect model assignment")
        files["PairTrial/PairTrial.lua"]=body.split("\n",1)[1].replace(marker,"\n").encode()
        if seat and files!=common:
            raise ValueError("unrelated differences between trials")
        common=files
        log=_run_extra(body,files["PairTrial/PairTrialChange.lua"].decode(),nodes,edges,"seats","test_campaign.lua")
        audit=inspect_long(log.splitlines(),path)
        if audit.requests.get("ranged")!=2 or audit.unconfirmed or audit.seat_snapshots!=24:
            raise ValueError("incomplete paired observations")
        lines=log.splitlines()[1:]
        for player in (0,1):
            candidate=player==seat
            shot="91|51|-1|0|1|2|last_shot" if candidate else "92|73|1|0|1|2|single"
            action="45,22,0,21,0" if candidate else "45,22,0,23,0"
            expected=["shot|45|"+shot,"sent|ranged|"+action+"|-",
                      "effect|hp_22" if candidate else "effect|hp_42","observed|ranged|"+action]
            start,=[i for i,line in enumerate(lines) if f"|11|{player}|shot|" in line]
            if [line.split("|",4)[4] for line in lines[start:start+4]]!=expected:
                raise ValueError("model order, target or receipt mismatch")
            if '"ShotCheck"' in body:
                if not lines[start-1].startswith("ShotCheck|"):
                    raise ValueError("missing checked shot inputs")
                # inspect_long already validated this target-specific evidence.
                lines[start-1]="checked inputs"
            lines[start:start+4]=["checked shot"]*4
        if seat and lines!=comparison:
            raise ValueError("unexpected change outside the shot fixture")
        comparison=lines
        logs.append(log)
    return logs


class SwapTests(unittest.TestCase):
    def test_should_follow_the_model_when_it_changes_seats(self) -> None:
        edges=sorted(["TECH_ARCHERY>TECH_ANIMAL_HUSBANDRY","TECH_BRONZE_WORKING>TECH_MINING",
                      "TECH_IRON_WORKING>TECH_BRONZE_WORKING","CIVIC_CRAFTSMANSHIP>CIVIC_CODE_OF_LAWS"])
        nodes=sorted({s for edge in edges for s in edge.split(">")}|{"TECH_POTTERY"})
        with TemporaryDirectory() as tmp:
            paths=(Path(tmp)/"first.zip",Path(tmp)/"second.zip")
            for seat,path in enumerate(paths):
                body,change=_scripts({},{},edges,841729,381629,150,list(range(24)),[0.0]*15+[1.0,0.0,-1.0,0.0],
                    expansion=True,cards=[1.0]*7,builder=[-1]*6,districts=[1]*6,campaign=[1]*5,joint=[1.0]*9,
                    strategy=([1.0]*10,[]),long_game=True,explore=[1,2,3,-1,-2,1],border=[1,2,3,-1,-2,1,2,3],
                    team=[7,4,6,-2,-4,8],governor=[1,3,4,2],shot_seat=seat)
                with zipfile.ZipFile(path,"x") as z:
                    z.writestr("PairTrial/PairTrial.lua",body)
                    z.writestr("PairTrial/PairTrialChange.lua",change)
            logs=swap_probe(paths,nodes,edges)
            for seat,log in enumerate(logs):
                with self.assertRaisesRegex(ValueError,"outside last-shot domain"):
                    inspect_long(log.replace("|single","|last_shot").splitlines(),paths[seat])
                with self.assertRaisesRegex(ValueError,"trial package mismatch"):
                    inspect_long(log.splitlines(),paths[1-seat])
            with self.assertRaisesRegex(ValueError,"incorrect model assignment"):
                swap_probe((paths[1],paths[0]),nodes,edges)
            with zipfile.ZipFile(paths[1],"a") as z:
                z.writestr("extra","unexpected")
            with self.assertRaisesRegex(ValueError,"unrelated differences"):
                swap_probe(paths,nodes,edges)

    def test_should_reject_invalid_or_unqualified_seats(self) -> None:
        for seat in (0,1,2,False):
            with self.assertRaisesRegex(ValueError,"paired test"):
                _scripts({},{},[],841729,381629,10,list(range(24)),[0.0]*15,shot_seat=seat)
