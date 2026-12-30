"""冻结追击策略后，按进军前两格视野做独立压力测试。"""
import hashlib
import json
from pathlib import Path
from random import Random

from client.lab_pack74 import _MODEL, _module
from client.lab_pursuit74 import (_Point, _Tree, _Trial, _cases, _compare, _distance, _evaluate,
                                  _learn, _predict, _verify)
from code_probe import Q, wound_q8

_SITES=((1,0),(0,0),(-1,0))


def _board(own: int,target: int,guns: list[_Point]) -> _Trial | None:
    if (len(guns)>5 or len(set(guns))!=len(guns) or any(
            not 1<=min(_distance(g,p) for p in _SITES)<=2 for g in guns)):
        raise ValueError("invalid support layout")
    delta=25*Q-wound_q8(own)+wound_q8(target)
    counts=tuple(sum(_distance(g,p)<=2 for g in guns) for p in _SITES)
    return _compare(own,target,delta,*counts)


def _seen(own: int,target: int,guns: list[_Point]) -> tuple[int,...] | None:
    visible=[g for g in guns if _distance(g,(0,0))<=2]
    row=_board(own,target,visible)
    return row.features if row else None


def _rows(seed: int,count: int,tree: _Tree | None) -> tuple[list[_Trial],list[_Trial],dict[str,object]]:
    if count<1:
        raise ValueError("empty evaluation")
    hp=[v for v in range(1,101) if (v%5==0)==(tree is not None)]
    rng=Random(seed)
    pool=[(x,y) for x in range(-3,4) for y in range(-3,4)
          if 1<=min(_distance((x,y),p) for p in _SITES)<=2]
    rows: list[_Trial]=[]
    covered: list[_Trial]=[]
    example: dict[str,object]={}
    for _ in range(3*count):
        own,target=rng.choice(hp),rng.randint(1,100)
        guns=rng.sample(pool,rng.randint(1,5))
        inputs=_seen(own,target,guns)
        if inputs is None:
            continue
        decision=tree is not None and _predict(tree,inputs)
        # Full layout is available only to the scorer. Training receives the two payoffs.
        actual=_board(own,target,guns)
        if actual is None:
            raise ValueError("hidden support changed eligibility")
        row=_Trial(inputs,actual.attack,actual.march)
        rows.append(row)
        if inputs!=actual.features:
            covered.append(row)
            if (not example and decision and inputs[4]<actual.features[4]
                    and actual.attack.net<actual.march.net-100):
                example=dict(index=len(rows)-1,inputs=inputs,guns=guns,attack=actual.attack.net,
                             march=actual.march.net,death=actual.attack.death)
        if len(rows)==count:
            break
    if len(rows)!=count or not covered:
        raise ValueError("insufficient fog cases")
    return rows,covered,example


def _audit(seed: int,count: int) -> dict[str,object]:
    raw=_MODEL.read_bytes()
    _module(raw)
    tree=json.loads(raw)["tree"]
    rows,covered,example=_rows(seed,count,tree)
    return dict(seed=seed,model=hashlib.sha256(raw).hexdigest(),count=count,hidden=len(covered),
                all_rows=_evaluate(rows,tree),with_hidden=_evaluate(covered,tree),example=example)


def _refit(game: Path) -> dict[str,object]:
    _verify(game)
    raw=_MODEL.read_bytes()
    _module(raw)
    old=json.loads(raw)["tree"]
    train,_,_=_rows(74300,65536,None)
    tree=_learn(train)
    reports: dict[str,dict[str,dict[str,float]]]={}
    sizes: dict[str,int]={}
    for seed in (74400,74500):
        rows,covered,_=_rows(seed,16384,tree)
        for name,subset in (("all",rows),("hidden",covered)):
            key=f"{seed}_{name}"
            results=_evaluate(subset,tree)
            results["old"]=_evaluate(subset,old)["learned"]
            reports[key]=results
            sizes[key]=len(subset)
    passed=all(r["learned"]["net"]>max(r[k]["net"] for k in ("attack","certain","march","old"))
               for r in reports.values())
    full={name:_evaluate(_cases(74100+i,8192,name),tree)["learned"]
          for i,name in enumerate(("rear","river","dense"))}
    return dict(source=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                base=hashlib.sha256(raw).hexdigest(),train=len(train),tree=tree,
                sizes=sizes,reports=reports,full=full,passed=passed)


if __name__=="__main__":
    print(json.dumps(_audit(74200,8192),indent=2))
