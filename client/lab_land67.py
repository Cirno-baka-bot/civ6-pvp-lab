"""在相同视野、起点和八步记忆下选择未知路段的估价。"""
import argparse
import hashlib
import json
from pathlib import Path

from client.lab_branch94 import CLIENT, _once
from client.lab_pair_walk import _Results, _cases, _decode, _scores
from client.lab_walk import _policy, _simulate
from client.train_explore import HELD, TRAIN, inputs
from code_probe import verify_inputs

_MODES=(0,1,2,3,4)
_METRICS=("total","both","hits","steps","backs","escapes")


def _inject(script: bytes) -> bytes:
    marker=b"local function approach(item,target,reachable,visited)"
    script=_once(script,marker,b"local function geometric(item,target,reachable,visited)")
    marker=b"local function assign(rows)"
    script=_once(script,marker,(CLIENT/"lab_approach67.lua").read_bytes()+b"\n"+marker)
    marker=b"local march=(function()"
    script=_once(script,marker,b"local landMode,fogCost\nlocal landRoutes=(function()\n"+
                 (CLIENT/"lab_land67.lua").read_bytes()+b"\nend)()\n"+marker)
    return script


def _land_policy() -> str:
    return _once(_inject(_policy().encode()),b"return march,scout",b"""return march,scout,function(mode)
    assert(mode>=0 and mode<=4)
    landMode=mode~=0
    fogCost=({[2]=0,[3]=2,[4]=6})[mode]
    return 8
end""").decode()


def _candidate(script: bytes,report: bytes) -> bytes:
    """只在内存中构造接续脚本，保留原有行动和队列校验。"""
    if hashlib.sha256(report).hexdigest()!="e2f1555b9fa6b3c67d5d9ce214bfd3db5cb0aa59381206a6c3d9293ecef9f550":
        raise ValueError("unexpected route report")
    model=json.loads(report)
    if (model["selected"]!=2 or model["memory"]!=8
            or model["policy"]!=hashlib.sha256(_land_policy().encode()).hexdigest()):
        raise ValueError("unverified policy")
    header,_,body=script.partition(b"\n")
    if (header!=f'local longTrial="{hashlib.sha256(body).hexdigest()}"'.encode()
            or b"local visited=recent.avoid(s,u)" not in body or b"local depth=8\n" not in body):
        raise ValueError("unverified movement controller")
    body=_once(_inject(body),b"local landMode,fogCost\n",b"local landMode,fogCost=true,0\n")
    return f'local longTrial="{hashlib.sha256(body).hexdigest()}"\n'.encode()+body


def _evaluate(field: list[object],seed: int,modes: tuple[int,...],policy: str) -> tuple[list[str],_Results]:
    if not modes or modes[0]!=0 or len(set(modes))!=len(modes) or not set(modes)<=set(_MODES):
        raise ValueError("invalid route comparison")
    w,h,wrap,land,cases=_cases(field,seed)
    raw=_simulate(w,h,wrap,land,cases,modes,policy,team=True)
    return cases,_decode(raw,modes)


def _baseline(actual: dict[str,int],reference: dict[str,int]) -> None:
    if any(actual[k]!=reference[k] for k in _METRICS):
        raise ValueError("different baseline, abort comparison")


def _fit(game: Path) -> dict[str,object]:
    verify_inputs(game)
    prior=(CLIENT.parent/"runs/pair-review-65.json").read_bytes()
    if hashlib.sha256(prior).hexdigest()!="93e82544583ea1072eea6a39ca2fb95dda628b241a5dc7845c9ed0d1d895932c":
        raise ValueError("unverified baseline")
    reference=json.loads(prior)
    policy=_land_policy()
    training: _Results={m:[] for m in _MODES}
    for i,field in enumerate(inputs(game,TRAIN).values()):
        _,rows=_evaluate(field,65000+i,_MODES,policy)
        for mode in _MODES:
            training[mode].extend(rows[mode])
    scores=_scores(training)
    _baseline(scores[0],reference["training"]["8"])
    best=min(scores,key=lambda m:(-scores[m]["both"],-scores[m]["hits"],scores[m]["backs"],scores[m]["steps"],m))
    modes=(0,best) if best else (0,)
    reviews: dict[str,dict[str,object]]={}
    for i,(name,field) in enumerate(inputs(game,HELD).items()):
        for seed in (75000+i,87000+i):
            cases,rows=_evaluate(field,seed,modes,policy)
            review=_scores(rows)
            if seed==75000+i:
                _baseline(review[0],reference["held"][name]["8"])
            changes: list[dict[str,object]]=[]
            for case,a,b in zip(cases,rows[0],rows[best],strict=True):
                if (a[:2]==(1,1))!=(b[:2]==(1,1)):
                    goal,x,y=map(int,case.split())
                    changes.append(dict(goal=goal,starts=[x,y],old=a,new=b))
            reviews[str(seed)]=dict(name=name,scores=review,changes=changes)
    return dict(policy=hashlib.sha256(policy.encode()).hexdigest(),memory=8,training=scores,
                selected=best,reviews=reviews)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("game",type=Path)
    args=parser.parse_args()
    print(json.dumps(_fit(args.game),indent=2))
