"""复验 186 交接、巴比伦科技选择和随后的城市易手。"""
import argparse
import hashlib
import json
from pathlib import Path

from client.lab_audit66 import _hands, _walks
from client.lab_audit68 import _owners, _prior_steps
from client.lab_audit117 import _audit_branch
from client.lab_branch186 import PREVIOUS, _memory185, _resume69

_SEEDS=(951067525,434276242)


def _opening(lines: list[str]) -> list[list[str]]:
    rows=[s.split("|") for s in lines if s.startswith("PairTrial: PAIR5|")]
    return [r[4:] for r in rows if r[2:4]==["186","0"] and r[4] in ("sent","observed")]


def _research(lines: list[str]) -> list[tuple[int,int,str,int,int,str]]:
    waiting: set[tuple[int,int,str,int,int]]=set()
    result: list[tuple[int,int,str,int,int,str]]=[]
    for line in lines:
        if not line.startswith("PairTrial: "):
            continue
        r=line.removeprefix("PairTrial: ").split("|")
        if r[0]=="Quote69":
            _,t,s,key,done,can,cost,progress=r
            if done!="false" or can!="false" or not 0<int(cost)<=int(progress):
                raise ValueError("unverified quote")
            waiting.add((int(t),int(s),key,int(cost),int(progress)))
        if waiting and r[0]=="PAIR5" and r[4]=="observed":
            for turn,seat,key,cost,progress in sorted(waiting):
                kind="tech" if key.startswith("TECH_") else "civic"
                if r[2:6]!=[str(turn),str(seat),"observed",kind] or r[6]==key:
                    raise ValueError("wrong research receipt")
                result.append((turn,seat,key,cost,progress,r[6]))
            waiting.clear()
    if waiting or not result:
        raise ValueError("missing research receipt")
    return result


def _audit69(game: Path,folder: Path) -> dict[str,object]:
    script=_resume69(game)["PairTrial.lua"]
    summary=_audit_branch(game,folder,186,script)
    lines=(folder/"Lua.log").read_text(encoding="utf8",errors="replace").splitlines()
    old=(PREVIOUS/"Lua.log").read_text(encoding="utf8",errors="replace").splitlines()
    previous,current=_opening(old),_opening(lines)
    if not current or not previous:
        raise ValueError("missing opening")
    summary["same_opening"]=previous==current
    summary["opening_orders"]=sum(r[0]=="sent" for r in current)
    session=hashlib.sha256(script.partition(b"\n")[2]).hexdigest()
    summary["routes"]=_walks(lines,prior=_prior_steps(_memory185(),185,_SEEDS))
    summary["memory"]=_hands(lines,session,seeds=_SEEDS)
    summary["research"]=_research(lines)
    summary["owner_changes"]=_owners(game,folder)
    return summary


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("game",type=Path)
    parser.add_argument("folder",type=Path)
    args=parser.parse_args()
    print(json.dumps(_audit69(args.game,args.folder),indent=2))
