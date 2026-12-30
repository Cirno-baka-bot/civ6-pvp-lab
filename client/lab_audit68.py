"""第 173 回合续局的行军、队列交接和实机回执核对。"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from client.lab_audit66 import _hands, _walks
from client.lab_audit117 import _audit_branch
from client.lab_branch66 import CLIENT, _capture
from client.lab_branch68 import _resume68d
from client.lab_branch173 import _memory172
from saves import unpack
from state_probe import _catalog, _parse


def _prior() -> dict[tuple[int,int],tuple[int,int,int]]:
    """依据断点绑定的双方手记，核对第一步之前的所在格和历史长度。"""
    return _prior_steps(_memory172(),172,(1979342082,508347653))


def _prior_steps(memory: bytes,turn: int,seeds: tuple[int,int]) -> dict[tuple[int,int],tuple[int,int,int]]:
    data=b"local captureMemory=(function()\n"+_capture()+b"\nend)()\n"+memory+b"""
for seat=0,1 do
    local s,seed=read94(seat)
    assert(seed==tonumber(arg[1+seat]))
    for id,item in pairs(s.recent) do
        assert(item.seat==seat and #item.steps>0 and #item.steps<=8)
        print(table.concat({seat,id,item.at,#item.steps}," "))
    end
end"""
    with TemporaryDirectory() as tmp:
        path=Path(tmp)/"prior.lua"
        path.write_bytes(data)
        result=subprocess.run(["texlua",str(path),*map(str,seeds)],text=True,capture_output=True,
                              timeout=15,check=True)
    prior: dict[tuple[int,int],tuple[int,int,int]]={}
    for line in result.stdout.splitlines():
        seat,uid,site,n=map(int,line.split())
        prior[seat,uid]=turn,site,n-1
    return prior


def _production(lines: list[str]) -> dict[str,object]:
    """检查在首都回执之后才为零产能的城发令，并由同一手的城市面板确认。"""
    rows=[s.removeprefix("PairTrial: ") for s in lines if s.startswith("PairTrial: ")]
    done=rows.index("Job68|173|0|655367|-764771404")
    district=rows.index("PAIR5|8|173|0|observed|district|65536,DISTRICT_ENCAMPMENT,12,16")
    start=rows.index("PAIR5|9|173|0|sent|build|655367,BUILDING_MONUMENT|-")
    menu=[s.split("|") for s in rows[district+1:start] if s.startswith("Menu68|173|0|655367|")]
    if (not done<district<start or len(menu)!=18 or len({r[4] for r in menu})!=18
            or {r[5] for r in menu}!={"-1"} or not any(r[4]=="-2025065568" for r in menu)
            or rows[start+1:start+4]!=["Paused68|173|0|655367|-2025065568|-1|8",
                "Next68|173|0|655367|-764771404|-2025065568|655367,BUILDING_MONUMENT",
                "PAIR5|10|173|0|observed|build|655367,BUILDING_MONUMENT"]):
        raise ValueError("unexpected zero-production order")
    end=next(i for i,s in enumerate(rows) if s.startswith("PAIR5|") and s.endswith("|173|0|end_requested"))
    snapshots=[s.split("|")[15:] for s in rows[start+4:end] if s.startswith("PAIR5|")
               and s.split("|")[2:6]==["173","0","snapshot","655367"]]
    if snapshots!=[["BUILDING_MONUMENT","22","30","0"]]:
        raise ValueError("missing zero-production snapshot")
    return dict(city=655367,completed="BUILDING_GRANARY",offered=len(menu),turns=-1,
                order="BUILDING_MONUMENT",progress=22,cost=30,production=0)


def _owners(game: Path,folder: Path) -> list[tuple[int,int,int,int]]:
    catalog=_catalog(game)
    result: list[tuple[int,int,int,int]]=[]
    previous: dict[int,tuple[int,int,int]]={}
    for path in sorted((folder/"auto").glob("AutoSave_*.Civ6Save")):
        turn=int(path.stem.split("_")[-1])
        cities=_parse(unpack(path.read_bytes())[1],catalog,side=40).cities
        for site in sorted(previous.keys() & cities.keys()):
            before,after=previous[site][0],cities[site][0]
            if before!=after:
                result.append((turn,site,before,after))
        previous=cities
    return result


def _audit68(game: Path,folder: Path) -> dict[str,object]:
    script=_resume68d(game)["PairTrial.lua"]
    summary=_audit_branch(game,folder,173,script)
    lines=(folder/"Lua.log").read_text(encoding="utf8",errors="replace").splitlines()
    session=hashlib.sha256(script.partition(b"\n")[2]).hexdigest()
    summary["routes"]=_walks(lines,prior=_prior())
    summary["memory"]=_hands(lines,session,seeds=(1979342082,508347653))
    summary["opening"]=_production(lines)
    summary["owner_changes"]=_owners(game,folder)
    return summary


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("game",type=Path)
    parser.add_argument("folder",type=Path)
    args=parser.parse_args()
    print(json.dumps(_audit68(args.game,args.folder),indent=2))
