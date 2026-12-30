"""在静态局部视野中选择进军和探索共享的步数，仅作离线实验。"""
import argparse
import json
import subprocess
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory

from client.first_trial import BODY, REFERENCE_SHA, _reference
from client.train_explore import HELD, TRAIN, inputs
from code_probe import verify_inputs
from explore_fit import adjacent

_DEPTHS=(0,1,2,4,8)
type _Walk=tuple[int,int,int]
type _Trials=dict[int,list[_Walk]]


def _policy() -> str:
    body=_reference()[BODY].decode()
    scout=body[body.index("local scout,allowed,openLand="):body.index("local joint\n")]
    march=body[body.index("local advance=(function()"):body.index("local campaign=(function()")]
    return "\n".join(["local trial={seat=0,turn=1}","local function gate() return true end",
                     "local function print() end",scout,march,"return march,scout"])


def _walk(w: int,h: int,wrap: bool,land: list[int],pairs: list[tuple[int,int]],
          depths: tuple[int,...]) -> _Trials:
    ground=set(land)
    if (w<4 or h<4 or len(ground)!=len(land) or not ground.issubset(range(w*h))
            or not pairs or any(a not in ground or b not in ground for a,b in pairs)
            or not depths or len(set(depths))!=len(depths) or not set(depths)<=set(_DEPTHS)):
        raise ValueError("invalid walk experiment")
    rows=_run(w,h,wrap,land,[f"{a} {b}" for a,b in pairs],depths)
    results: _Trials={d:[] for d in depths}
    for i,row in enumerate(rows):
        hit,steps,backs=map(int,row.split())
        if hit not in (0,1) or not 0<=steps<=24 or not 0<=backs<=max(0,steps-1):
            raise ValueError("invalid walk report")
        results[depths[i%len(depths)]].append((hit,steps,backs))
    return results


def _run(w: int,h: int,wrap: bool,land: list[int],cases: list[str],
         depths: tuple[int,...],*,team: bool=False) -> list[str]:
    return _simulate(w,h,wrap,land,cases,depths,_policy(),team=team)


def _simulate(w: int,h: int,wrap: bool,land: list[int],cases: list[str],
              variants: tuple[int,...],policy: str,*,team: bool,trace: list[str] | None=None) -> list[str]:
    data=[" ".join(map(str,variants)),str(w*h)," ".join(map(str,land))]
    data.extend(" ".join(map(str,adjacent(w,h,wrap,i))) for i in range(w*h))
    data.extend(cases)
    with TemporaryDirectory() as tmp:
        path=Path(tmp)/"policy.lua"
        path.write_text(policy,encoding="utf8")
        cmd=["texlua",str(Path(__file__).with_suffix(".lua")),str(path)]
        if team:
            cmd.append(str(Path(__file__).with_name("lab_pair_walk.lua")))
            if trace is not None:
                cmd.append("trace")
        run=subprocess.run(cmd,
                           input="\n".join(data)+"\n",text=True,capture_output=True,timeout=120)
    if run.returncode:
        raise RuntimeError(run.stdout+run.stderr)
    if trace is not None:
        trace.extend(run.stderr.splitlines())
    rows=run.stdout.splitlines()
    if len(rows)!=len(variants)*len(cases):
        raise ValueError("incomplete walk report")
    return rows


def _pairs(w: int,h: int,wrap: bool,land: list[int],seed: int) -> list[tuple[int,int]]:
    rng=Random(seed)
    ground=set(land)
    pairs: list[tuple[int,int]]=[]
    for goal in rng.sample(sorted(land),32):
        distance={goal:0}
        wave=[goal]
        for i in wave:
            if distance[i]==16:
                break
            for j in adjacent(w,h,wrap,i):
                if j not in distance:
                    distance[j]=distance[i]+1
                    wave.append(j)
        starts=sorted(i for i in wave if i in ground and distance[i]>=4)
        pairs.extend((goal,i) for i in rng.sample(starts,16))
    return pairs


def _scores(results: _Trials) -> dict[int,dict[str,int]]:
    scores: dict[int,dict[str,int]]={}
    for d,rows in results.items():
        common=[(a[1],b[1]) for a,b in zip(results[0],rows,strict=True) if a[0] and b[0]]
        hits,steps,backs=map(sum,zip(*rows))
        scores[d]=dict(total=len(rows),hits=hits,steps=steps,backs=backs,
                       gained=hits-len(common),lost=sum(r[0] for r in results[0])-len(common),
                       common_old_steps=sum(a for a,b in common),common_steps=sum(b for a,b in common))
    return scores


def _trial(field: list[object],seed: int,depths: tuple[int,...]) -> _Trials:
    w,h,wrap,land,_=field
    if (type(w) is not int or type(h) is not int or type(wrap) is not bool
            or not isinstance(land,list) or not all(type(i) is int for i in land)):
        raise ValueError("unexpected map data")
    return _walk(w,h,wrap,land,_pairs(w,h,wrap,land,seed),depths)


def _fit(game: Path) -> dict[str,object]:
    verify_inputs(game)
    training: _Trials={d:[] for d in _DEPTHS}
    for i,field in enumerate(inputs(game,TRAIN).values()):
        trials=_trial(field,61000+i,_DEPTHS)
        for d in _DEPTHS:
            training[d].extend(trials[d])
    scores=_scores(training)
    best=min(scores,key=lambda d:(-scores[d]["hits"],scores[d]["backs"],scores[d]["steps"],d))
    review: dict[str,dict[int,dict[str,int]]]={}
    for i,(name,field) in enumerate(inputs(game,HELD).items()):
        trials=_trial(field,71000+i,(0,best) if best else (0,))
        review[name]=_scores(trials)
    return dict(archive=REFERENCE_SHA,training=scores,depth=best,held=review)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("game",type=Path)
    args=parser.parse_args()
    print(json.dumps(_fit(args.game),indent=2))
