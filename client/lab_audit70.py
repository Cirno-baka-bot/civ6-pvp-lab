"""从 201 初档核对两席研究、议会和逐步行动。"""
import argparse
import hashlib
import json
from pathlib import Path
import re

from client.lab_audit66 import _hands, _walks
from client.lab_audit68 import _owners, _prior_steps
from client.lab_audit69 import _research
from client.lab_audit117 import _audit_branch
from client.lab_branch201 import PREVIOUS, _memory200, _resume70, _resume70b, _resume70c

_SEEDS=(1449290427,1430086296)


def _opening201(lines: list[str]) -> list[list[str]]:
    rows=[s.removeprefix("PairTrial: ").split("|") for s in lines if s.startswith("PairTrial: ")]
    research=[r[3:8] for r in rows if r[0]=="PAIR5" and r[2]=="201" and r[4]=="research"]
    if research!=[["0","research","TECH_INDUSTRIALIZATION","CIVIC_CAPITALISM","on"],
                  ["1","research","TECH_REPLACEABLE_PARTS","CIVIC_URBANIZATION","on"]]:
        raise ValueError("changed study at turn 201")
    council=[r[1:] for r in rows if r[0]=="Congress" and r[2]=="201"]
    if len(council)!=8 or any(len(r)<4 for r in council):
        raise ValueError("unexpected council rows")
    for seat in ("0","1"):
        part=[r for r in council if r[3]==seat]
        if ([r[:4] for r in part]!=[[k,"201","1",seat] for k in ("open","vote","vote","submitted")]
                or part[-1][4:]!=["2"]
                or any(len(r)!=5 or not re.fullmatch(r"R:-?\d+:[12]:-?\d+",r[4]) for r in part[1:3])
                or {r[4].split(":")[1] for r in part[1:3]}!={"-1229858121","112679103"}):
            raise ValueError("incomplete council at turn 201")
    return research


def _exits(lines: list[str]) -> list[tuple[int,...]]:
    rows=[s.removeprefix("PairTrial: ").split("|") for s in lines
          if s.startswith(("PairTrial: Exit210|","PairTrial: Unstack|","PairTrial: PAIR5|"))]
    result: list[tuple[int,...]]=[]
    for i,r in enumerate(rows):
        if r[0]!="Exit210":
            continue
        if i+3>=len(rows):
            raise ValueError("missing exit receipt")
        turn,seat,unit,other,start,mid,end=map(int,r[1:])
        split,order,receipt=rows[i+1:i+4]
        route=[str(start%40),str(start//40),str(end%40),str(end//40)]
        target=",".join([str(unit),*route])
        if (len({start,mid,end})!=3 or min(start,mid,end)<0 or max(start,mid,end)>=1600
                or unit==other or split!=["Unstack",*r[1:5],*route]
                or order[2:]!=[str(turn),str(seat),"sent","move",target,"-"]
                or receipt[2:]!=[str(turn),str(seat),"observed","move",target]):
            raise ValueError("unconfirmed exit")
        result.append((turn,seat,unit,other,start,mid,end))
    return result


def _audit70(game: Path,folder: Path,controller: bytes) -> dict[str,object]:
    summary=_audit_branch(game,folder,201,controller)
    lines=(folder/"Lua.log").read_text(encoding="utf8",errors="replace").splitlines()
    previous=(PREVIOUS/"Lua.log").read_text(encoding="utf8",errors="replace").splitlines()
    session=hashlib.sha256(controller.partition(b"\n")[2]).hexdigest()
    summary["opening"]=_opening201(lines)
    if b'"Exit210"' in controller:
        summary["exits"]=_exits(lines)
    summary["routes"]=_walks(lines,prior=_prior_steps(_memory200(previous),200,_SEEDS))
    summary["memory"]=_hands(lines,session,seeds=_SEEDS)
    summary["research"]=_research(lines) if any(s.startswith("PairTrial: Quote69|") for s in lines) else []
    summary["owner_changes"]=_owners(game,folder)
    return summary


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("game",type=Path)
    parser.add_argument("folder",type=Path)
    parser.add_argument("--variant",choices=("a","b","c"),required=True)
    args=parser.parse_args()
    build={"a":_resume70,"b":_resume70b,"c":_resume70c}[args.variant]
    print(json.dumps(_audit70(args.game,args.folder,build(args.game)["PairTrial.lua"]),indent=2))
