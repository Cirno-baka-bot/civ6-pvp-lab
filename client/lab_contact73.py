"""在内置地图上估计一轮敌方移动后，某座城市附近的可见目标数。"""
import argparse
from contextlib import closing
import hashlib
import json
from pathlib import Path
from random import Random
import sqlite3

from client.train_explore import HELD, TRAIN, inputs
from code_probe import verify_inputs
from explore_fit import adjacent
from production_probe import DB

type _Graph=dict[int,tuple[int,...]]
type _Case=tuple[list[list[int]],list[int]]
_RADIUS=3
_LIMIT=5
_SCALE=10000


def _distances(graph: _Graph,origin: int,limit: int) -> dict[int,int]:
    distances={origin:0}
    wave=[origin]
    for step in range(1,limit+1):
        layer: list[int]=[]
        for i in wave:
            for j in graph[i]:
                if j not in distances:
                    distances[j]=step
                    layer.append(j)
        wave=layer
    return distances


def _cases(field: list[object],seed: int,n: int) -> list[_Case]:
    """六个候选点，所有观测目标都已显示。只对地图陆地连通性作推演。"""
    w,h,wrap,land,_=field
    if not isinstance(w,int) or not isinstance(h,int) or not isinstance(wrap,bool) or not isinstance(land,list):
        raise ValueError("unexpected map")
    tiles=set(land)
    near={i:adjacent(w,h,wrap,i) for i in range(w*h)}
    graph={i:tuple(j for j in near[i] if j in tiles) for i in land}
    around: dict[int,dict[int,int]]={}
    local: dict[int,list[int]]={}
    rng=Random(seed)
    cases: list[_Case]=[]
    for attempt in range(n*4):
        center=rng.choice(land)
        if center not in local:
            local[center]=[i for i in _distances(near,center,9) if i in tiles]
        towns: list[int]=[]
        blocked: set[int]=set()
        for i in rng.sample(local[center],min(len(local[center]),40)):
            if i not in blocked:
                towns.append(i)
                blocked.update(_distances(near,i,3))
                if len(towns)==6:
                    break
        if len(towns)!=6:
            continue
        for i in towns:
            if i not in around:
                around[i]=_distances(graph,i,_LIMIT)
        pool=sorted(set().union(*(around[i] for i in towns)).difference(towns))
        if len(pool)<6:
            continue
        targets=rng.sample(pool,rng.randint(1,6))
        counts=[[0]*_LIMIT for _ in towns]
        outcome=[0]*len(towns)
        occupied=set(towns+targets)
        for enemy in targets:
            # A local stress test, not a model of the opponent's policy or movement points.
            position=enemy
            for _ in range(rng.randrange(3)):
                options=[i for i in graph[position] if i not in occupied]
                if not options:
                    break
                occupied.remove(position)
                position=rng.choice(options)
                occupied.add(position)
            for j,town in enumerate(towns):
                d=around[town].get(enemy)
                if d is not None:
                    counts[j][d-1]+=1
                outcome[j]+=int(around[town].get(position,_LIMIT+1)<=_RADIUS)
        cases.append((counts,outcome))
        if len(cases)==n:
            return cases
    raise ValueError("too few deployment sites")


def _learn(cases: list[_Case]) -> list[int]:
    """按城市拟合邻近目标数，非负约束最小二乘。"""
    gram=[[0]*_LIMIT for _ in range(_LIMIT)]
    cross=[0]*_LIMIT
    for towns,labels in cases:
        for row,y in zip(towns,labels,strict=True):
            for i,x in enumerate(row):
                if x:
                    cross[i]+=x*y
                    for j,v in enumerate(row):
                        gram[i][j]+=x*v
    if not all(gram[i][i]>0 for i in range(_LIMIT)):
        raise ValueError("incomplete distance coverage")
    weights=[0.0]*_LIMIT
    for _ in range(100):
        old=weights.copy()
        for i in range(_LIMIT):
            residual=cross[i]-sum(gram[i][j]*weights[j] for j in range(_LIMIT) if j!=i)
            weights[i]=min(1.0,max(0.0,residual/gram[i][i]))
        if max(abs(a-b) for a,b in zip(old,weights,strict=True))<1e-10:
            return [round(_SCALE*w) for w in weights]
    raise ValueError("contact fit did not converge")


def _scores(cases: list[_Case],weights: list[int]) -> dict[str,list[int]]:
    """依次报告目标数、有目标的次数和选中事后最佳城市的次数。"""
    scores={key:[0,0,0] for key in ("first","nearest","count","fit","best")}
    for towns,labels in cases:
        values={"first":[0]*len(towns),
                "nearest":[next((_LIMIT-i for i,v in enumerate(row) if v),0) for row in towns],
                "count":[sum(row[:_RADIUS]) for row in towns],
                "fit":[sum(x*w for x,w in zip(row,weights,strict=True)) for row in towns],
                "best":labels}
        for mode,points in values.items():
            value=labels[points.index(max(points))]
            for i,delta in enumerate((value,int(value>0),int(value==max(labels)))):
                scores[mode][i]+=delta
    return scores


def _fit(game: Path) -> dict[str,object]:
    verify_inputs(game)
    with closing(sqlite3.connect(DB.as_uri()+"?mode=ro",uri=True)) as db:
        unit=db.execute("SELECT BaseMoves,Domain,Combat,StrategicResource FROM Units WHERE UnitType='UNIT_INFANTRY'").fetchall()
    if unit!=[(_RADIUS,"DOMAIN_LAND",75,"RESOURCE_NITER")]:
        raise ValueError("unexpected infantry rules")
    training: list[_Case]=[]
    for i,field in enumerate(inputs(game,TRAIN).values()):
        training.extend(_cases(field,73000+i,4096))
    weights=_learn(training)
    held={name:_scores(_cases(field,73100+i,2048),weights)
          for i,(name,field) in enumerate(inputs(game,HELD).items())}
    passed=all(report["fit"][0]>max(report["nearest"][0],report["first"][0]) for report in held.values())
    return dict(source=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                train=len(training),test_each=2048,weights=weights,held=held,passed=passed)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("game",type=Path)
    print(json.dumps(_fit(parser.parse_args().game),indent=2))
