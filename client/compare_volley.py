"""在相同的独立候选上复核首箭和整轮决策，不使用真人数据。"""
import argparse
import hashlib
import json
from pathlib import Path
from random import Random
from statistics import fmean, stdev

from client.eval_volley import Menu, play
from client.volley_pack import ROOT, verified_weights
from volley_fit import dot, features, oracle
from volley_refine import holdout, prior_cases, unseen_menu


def challenge(digest: str) -> list[Menu]:
    seen=prior_cases()
    rng=Random(729401)
    for i in range(16000):
        unseen_menu(rng,2+i%2,seen)
    cases=holdout(seen,3072)
    if hashlib.sha256(repr(cases).encode()).hexdigest()!=digest:
        raise ValueError("holdout changed")
    return cases


def compare(values: list[tuple[float,float]]) -> dict[str,float | int]:
    if len(values)<2:
        raise ValueError("paired comparison needs two or more cases")
    gaps=[b-a for a,b in values]
    return dict(n=len(values),old=fmean(a for a,_ in values),new=fmean(b for _,b in values),
                gain=fmean(gaps),paired_se=stdev(gaps)/len(gaps)**0.5,
                better=sum(x>1e-8 for x in gaps),worse=sum(x< -1e-8 for x in gaps))


def score(cases: list[Menu],old: list[float],new: list[float]) -> dict[str,object]:
    first: list[tuple[float,float]]=[]
    for data in cases:
        xs=features(*data)
        ys=oracle(*data)
        def pick(weights: list[float]) -> float:
            return ys[max(range(len(xs)),key=lambda j:(dot(xs[j],weights),xs[j][1]))]
        first.append((pick(old),pick(new)))
    chains: list[tuple[float,float]]=[]
    for start in range(0,len(cases),512):
        batch=cases[start:start+512]
        for (g,a),(h,b) in zip(play(batch,old),play(batch,new),strict=True):
            if g!=h:
                raise ValueError("reference shot changed")
            chains.append((a,b))
    return {name:dict(total=compare(values),two=compare(values[::2]),three=compare(values[1::2]))
            for name,values in (("first",first),("chain",chains))}


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("game","old","new","target"):
        parser.add_argument(name,type=Path)
    args=parser.parse_args()
    if args.target.exists() or args.target.resolve().parent!=(ROOT/"runs").resolve():
        parser.error("new file in runs/ required")
    old=verified_weights(args.game,args.old)
    new=verified_weights(args.game,args.new)
    model=json.loads(args.new.read_text(encoding="utf8"))
    if model["scope"]!="ranged-regret" or model["training"]!=16000:
        parser.error("expected isolated challenger")
    digest=model["holdout_sha256"]
    result=score(challenge(digest),old,new)
    report=dict(scope="conditional menus only",games=0,holdout_sha256=digest,
                old_sha256=hashlib.sha256(args.old.read_bytes()).hexdigest(),
                new_sha256=hashlib.sha256(args.new.read_bytes()).hexdigest(),results=result)
    with args.target.open("x",encoding="utf8") as out:
        json.dump(report,out,indent=2)
    print(json.dumps(result))
