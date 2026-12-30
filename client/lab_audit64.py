"""复核提前招募、实际占城和回合交接。仅在游戏之外读取全局数据。"""
import argparse
import json
from pathlib import Path

from client.lab_audit117 import _audit_branch
from client.lab_branch64 import _resume64
from saves import unpack
from state_probe import _catalog, _parse


def _claims(lines: list[str]) -> list[str]:
    """从本席发令和历史名单回执核实是否在城内平民待命前招募。"""
    claims: list[str]=[]
    prefix="PairTrial: PAIR5|"
    rows=[s[len(prefix):].split("|") for s in lines if s.startswith(prefix)]
    waiting=False
    for i,row in enumerate(rows):
        if row[1:3]!=["130","1"]:
            continue
        if row[3:5]==["sent","skip"]:
            waiting=True
        if row[3:5]!=["sent","recruit"]:
            continue
        name=row[5]
        _,group,individual,*_=row[6].split(",")
        if (waiting or name in claims or i+2>=len(rows)
                or rows[i+1][1:]!=["130","1","effect",f"1,{group},{individual},130"]
                or rows[i+2][1:]!=["130","1","observed","recruit",name]):
            raise ValueError("late or unverified claim")
        claims.append(name)
    return claims


def _audit64(game: Path,folder: Path,*,workers: bool=True) -> dict[str,object]:
    summary=_audit_branch(game,folder,130,_resume64(game,workers=workers)["PairTrial.lua"])
    lines=(folder/"Lua.log").read_text(encoding="utf8",errors="replace").splitlines()
    summary["early_claims"]=_claims(lines)
    summary["exits"]=[s.split("|")[1:] for s in lines if s.startswith("PairTrial: ClearExit|130|1|")]
    catalog=_catalog(game)
    changes: list[tuple[int,int,int,int]]=[]
    previous: dict[int,tuple[int,int,int]]={}
    for path in sorted((folder/"auto").glob("AutoSave_*.Civ6Save")):
        turn=int(path.stem.split("_")[-1])
        cities=_parse(unpack(path.read_bytes())[1],catalog,side=40).cities
        for site in sorted(previous.keys() & cities.keys()):
            before,after=previous[site][0],cities[site][0]
            if before!=after:
                changes.append((turn,site,before,after))
        previous=cities
    summary["owner_changes"]=changes
    return summary


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("game",type=Path)
    parser.add_argument("folder",type=Path)
    parser.add_argument("--first",action="store_true",help="复验 64a 的建造者中断")
    args=parser.parse_args()
    print(json.dumps(_audit64(args.game,args.folder,workers=not args.first),indent=2))
