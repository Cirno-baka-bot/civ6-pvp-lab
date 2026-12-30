"""为独立机打包战士首次晋升策略。"""
import argparse
import hashlib
import json
from pathlib import Path
import re
from client.train_veteran import ROOT,index,inputs,sha

MODEL="d95256c01ae0c8528fb0fdc229411046074df359d6718a8c0531c3fb561a7912"


def verified(game: Path) -> str:
    path=ROOT/"runs/veteran-01.json"
    raw=path.read_bytes()
    data=json.loads(raw)
    if (hashlib.sha256(raw).hexdigest()!=MODEL or data["sources"]!=inputs(game)
            or not data["passed"] or data["games"]!=0):
        raise ValueError("unverified promotion model")
    return data["policy"]


def module(policy: str) -> str:
    if not re.fullmatch("[01]{200}",policy):
        raise ValueError("invalid promotion policy")
    return ('local veteranPolicy="'+policy+'"\n'+
            (ROOT/"client/duo_veteran.lua").read_text(encoding="utf8"))


def embedded(body: bytes) -> str | None:
    if b"veteranPolicy" not in body:
        return None
    entries=re.findall(rb'^local veteranPolicy="([01]{200})"$',body,re.M)
    if len(entries)!=1 or body.count(module(entries[0].decode()).encode())!=1:
        raise ValueError("invalid promotion selector")
    return entries[0].decode()


def audit(policy: str,key: str,goal: str) -> tuple[int,str]:
    if (not re.fullmatch(r"(?:\d{1,10},){3}PROMOTION_(?:BATTLECRY|TORTOISE)",key)
            or not re.fullmatch(r"[1-9]\d?,[1-9]\d{0,2},[0-3]",goal)):
        raise ValueError("invalid promotion decision")
    unit,_,_,name=key.split(",")
    hp,enemy,archers=map(int,goal.split(","))
    expected=("PROMOTION_BATTLECRY","PROMOTION_TORTOISE")[int(policy[index(hp,enemy,archers)])]
    if name!=expected:
        raise ValueError("promotion policy mismatch")
    return int(unit),f"{name},{min(100,hp+50)}"


if __name__=="__main__":
    from client.duel_pack import _build_trial
    from client.formation_pack import verified as formation
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("game",type=Path)
    parser.add_argument("target",type=Path)
    parser.add_argument("--shot-seat",type=int,choices=(0,1))
    args=parser.parse_args()
    _build_trial(args.game,args.target,args.shot_seat,formation(args.game),verified(args.game))
    print(sha(args.target))
