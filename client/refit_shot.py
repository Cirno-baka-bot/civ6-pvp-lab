"""从已冻结的单射手策略出发，仅凭局部换边成绩选择挑战者。"""
import argparse
import hashlib
import json
from pathlib import Path
from random import Random

from client.check_exchange import verified,compare
from client.volley_pack import ROOT,lua_rank
from exchange_fit import duel_pair

TRAIN=1400000
TEST=1600000
REPEAT=1700000


def fit(base: list[float],epochs: int=6,batch: int=512) -> dict[str,object]:
    """每代五对相反扰动，同组比较，另取三倍样本复赛。"""
    if (len(base)!=19 or epochs<1 or batch<4 or batch%4 or TRAIN+epochs*4*batch>TEST):
        raise ValueError("invalid starting model or training split")
    lua_rank(base)
    rng=Random(271092)
    best=base.copy()
    history: list[dict[str,object]]=[]
    games=0
    for epoch in range(epochs):
        start=TRAIN+epoch*4*batch
        def score(candidate: list[float],block: range) -> int:
            nonlocal games
            games+=2*len(block)
            return sum(sum(duel_pair(s,candidate,best)) for s in block)
        entries: list[list[float]]=[]
        for scale in (0.025,0.05,0.1,0.2,0.4):
            delta=[rng.gauss(0,scale) for _ in range(4)]
            for sign in (-1,1):
                entries.append(base[:15]+[round(w+sign*d,9) for w,d in zip(best[15:],delta,strict=True)])
        margins=[score(w,range(start,start+batch)) for w in entries]
        index=margins.index(max(margins))
        extra=0
        if margins[index]>0:
            extra=score(entries[index],range(start+batch,start+4*batch))
            if extra>0:
                best=entries[index]
        history.append(dict(start=start,margins=margins,chosen=index,rematch=extra,
                            challenger=entries[index][15:],accepted=extra>0))
    return dict(weights=best,epochs=epochs,batch=batch,history=history,local_duels=games,games=0)


def fingerprint() -> dict[str,str]:
    files=["client/refit_shot.py","client/volley_rank.lua","client/volley_pack.py",
           "exchange_fit.py","volley_fit.py","code_probe.py","client/check_exchange.py"]
    return {name:hashlib.sha256((ROOT/name).read_bytes()).hexdigest() for name in files}


def passed(report: dict[str,object]) -> bool:
    summary=report["results"]["all"]
    return summary["score"]-summary["paired_halfwidth"]>0.5


def run(game: Path,target: Path) -> None:
    directory=ROOT/"runs"
    if target.exists() or target.resolve().parent!=directory.resolve() or target.suffix!=".json":
        raise ValueError("new output in runs required")
    model=directory/"exchange-single-01.json"
    base=verified(game,directory/"volley-refined-01.json",model)
    digest=hashlib.sha256(model.read_bytes()).hexdigest()
    if json.loads((directory/"exchange-single-repeat-01.json").read_text())["model_sha256"]!=digest:
        raise ValueError("unreviewed parent model")
    sources=fingerprint()
    fitted=fit(base)
    candidate=fitted["weights"]
    lua_rank(candidate)
    fitted.update(scope="fixed-ranged-refit",parent_sha256=digest,sources=sources,
                  status="unchanged",environment="offline-python")
    if candidate!=base:
        test=compare(base,candidate,TEST,8192)
        fitted.update(evaluation=test,status="rejected")
        if passed(test):
            repeat=compare(base,candidate,REPEAT,32768)
            fitted.update(repeat=repeat,status="review" if passed(repeat) else "rejected")
    if sources!=fingerprint() or hashlib.sha256(model.read_bytes()).hexdigest()!=digest:
        raise ValueError("input changed")
    with target.open("x",encoding="utf8") as out:
        json.dump(fitted,out,indent=2)
    print(fitted["status"],fitted["local_duels"],fitted.get("evaluation",{}))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("game",type=Path)
    parser.add_argument("target",type=Path)
    args=parser.parse_args()
    run(args.game,args.target)
