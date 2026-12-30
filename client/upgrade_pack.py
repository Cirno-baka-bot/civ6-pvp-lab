"""用已检验的升级策略构建双席实验包。"""
import argparse
import hashlib
import json
from pathlib import Path
import re

from client.train_upgrade import ROOT,inputs,sha
from upgrade_fit import Budget,Quote,plan

MODEL="c7525c8a1b7172a605ebb785d9029217bb1f7ec0e216dbff9c5f98ebbc46c6f7"


def verified(game: Path) -> list[int]:
    raw=(ROOT/"runs/upgrade-01.json").read_bytes()
    data=json.loads(raw)
    if (hashlib.sha256(raw).hexdigest()!=MODEL or data["sources"]!=inputs(game)
            or not data["passed"] or data["games"]!=0):
        raise ValueError("unverified upgrade model")
    weights: list[int]=data["weights"]
    return weights


def module(weights: list[int]) -> str:
    plan([],Budget(0,0,0,0),weights)
    return ("local upgradeWeights={"+",".join(map(str,weights))+"}\n"+
            (ROOT/"client/upgrade_rank.lua").read_text(encoding="utf8"))


def embedded(body: bytes) -> list[int] | None:
    if b"upgradeWeights" not in body:
        return None
    rows=re.findall(rb"^local upgradeWeights=\{([0-9,]+)\}$",body,re.M)
    if len(rows)!=1:
        raise ValueError("malformed upgrade model")
    weights=list(map(int,rows[0].split(b",")))
    if body.count(module(weights).encode())!=1:
        raise ValueError("unknown upgrade ranker")
    return weights


def audit(weights: list[int],key: str,goal: str) -> tuple[int,str]:
    if not re.fullmatch(r"[0-9]{1,10},-?[0-9]{1,10},[0-9]{1,10},[0-9]{1,10}"
                        r"(?:/[0-9]{1,10},[12],\d{1,3},\d{1,9},\d{1,9})+",goal):
        raise ValueError("invalid upgrade budget")
    header,*entries=goal.split("/")
    b=Budget(*map(int,header.split(",")))
    menu=[Quote(*map(int,e.split(","))) for e in entries]
    selected=plan(menu,b,weights)
    if not selected or menu!=sorted(menu):
        raise ValueError("unaffordable or unsorted upgrade")
    chosen=next(q for q in menu if q.unit==selected[0])
    source,target=(("UNIT_SLINGER","UNIT_ARCHER"),("UNIT_WARRIOR","UNIT_SWORDSMAN"))[chosen.kind-1]
    if key!=f"{chosen.unit},{source},{target}":
        raise ValueError("upgrade choice mismatch")
    return chosen.unit,f"{chosen.unit},{target},{b.gold-chosen.cost},{b.stock-chosen.iron}"


if __name__=="__main__":
    from client.duel_pack import _build_trial
    from client.formation_pack import verified as formation
    from client.veteran_pack import verified as veteran
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("game",type=Path)
    parser.add_argument("target",type=Path)
    parser.add_argument("--shot-seat",type=int,choices=(0,1))
    args=parser.parse_args()
    _build_trial(args.game,args.target,args.shot_seat,formation(args.game),veteran(args.game),verified(args.game))
    print(sha(args.target))
