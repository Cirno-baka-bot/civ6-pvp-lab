"""构建仅在起手三种攻击选择时启用新权重的独立机热座包。"""
import argparse
import hashlib
import json
from pathlib import Path
import re

from client.train_contact import ROOT,module as contact_module,sources
from client.contact_pack import MODEL

REVIEW="c14003fde788fc69ade6806710c351a87bd64d27188bf84e1899ab605ad3f114"


def verified(game: Path) -> list[int]:
    folder=ROOT/"runs"
    raw=(folder/"contact-19-formation.json").read_bytes()
    model=(folder/"contact-19-research.json").read_bytes()
    review=json.loads(raw)
    data=json.loads(model)
    if (hashlib.sha256(raw).hexdigest()!=REVIEW or not review["passed"]
            or hashlib.sha256(model).hexdigest()!=review["candidate"]
            or hashlib.sha256(MODEL.read_bytes()).hexdigest()!=review["opponent"]
            or data["sources"]!=sources(game)):
        raise ValueError("unverified formation comparison")
    result: list[int]=data["weights"]
    contact_module(result)
    return result


def module(weights: list[int]) -> str:
    contact_module(weights)
    rank=(ROOT/"client/contact_rank.lua").read_text(encoding="utf8")
    return ("local formationWeights={"+",".join(map(str,weights))+"}\n"+
            "local rankPartial=(function(contactWeights)\n"+rank+"\nend)(formationWeights)\n")


def embedded(body: bytes) -> list[int] | None:
    records=re.findall(rb"^local formationWeights=\{([^\n]*)\}$",body,re.M)
    if not records and b"formationWeights" not in body:
        return None
    if len(records)!=1 or not re.fullmatch(rb"-?\d{1,4}(?:,-?\d{1,4}){9}",records[0]):
        raise ValueError("invalid formation weights")
    weights=list(map(int,records[0].split(b",")))
    if body.count(module(weights).encode())!=1:
        raise ValueError("invalid formation module")
    return weights


if __name__=="__main__":
    from client.duel_pack import _build_trial
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("game",type=Path)
    parser.add_argument("target",type=Path)
    parser.add_argument("--shot-seat",type=int,choices=(0,1))
    args=parser.parse_args()
    _build_trial(args.game,args.target,args.shot_seat,verified(args.game))
    print(hashlib.sha256(args.target.read_bytes()).hexdigest())
