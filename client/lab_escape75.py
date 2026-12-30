"""步兵最后一步。比较原路线、邻格和停留，再学什么时候值得追击。"""
from contextlib import closing
import hashlib
import json
from pathlib import Path
from random import Random
import sqlite3
from typing import NamedTuple

from client.lab_pack74 import _FOG, _MODEL, _both
from client.lab_pursuit74 import (_Point, _Tree, _Trial, _compare, _death, _distance, _exchange, _learn,
                                  _predict, _Result, _verify, _WOUND)
from code_probe import Q
from production_probe import DB

_HOME=(0,0)
_ENEMY=(1,0)
_STEPS=((0,1),(-1,1),(-1,0),(0,-1),(1,-1))
_CELLS=tuple((x,y) for x in range(-3,4) for y in range(-3,4)
             if (x,y)!=_ENEMY and 1<=_distance(_HOME,(x,y))<=3)


def _rules(game: Path) -> None:
    _verify(game)
    with closing(sqlite3.connect(DB.as_uri()+"?mode=ro",uri=True)) as db:
        units=db.execute("""SELECT UnitType,BaseMoves,BaseSightRange,Range FROM Units
            WHERE UnitType IN ('UNIT_INFANTRY','UNIT_FIELD_CANNON') ORDER BY UnitType""").fetchall()
        land=db.execute("""SELECT TerrainType,MovementCost,DefenseModifier FROM Terrains
            WHERE TerrainType IN ('TERRAIN_GRASS','TERRAIN_PLAINS') ORDER BY TerrainType""").fetchall()
    if (units!=[("UNIT_FIELD_CANNON",2,2,2),("UNIT_INFANTRY",3,2,0)]
            or land!=[("TERRAIN_GRASS",1,0),("TERRAIN_PLAINS",1,0)]):
        raise ValueError("different movement or vision rules")


class _Menu(NamedTuple):
    original: _Trial
    safer: _Trial
    step: _Point
    route: _Point


def _range(point: _Point,guns: tuple[_Point,...]) -> int:
    return sum(_distance(point,g)<=2 for g in guns)


def _select(guns: tuple[_Point,...],steps: list[_Point],hold: bool,fog: bool) -> _Point:
    """只比较看得见的支援炮。视野不完整且威胁数相同时，停留不暴露新地块。"""
    if (not steps or len(set(steps))!=len(steps) or set(guns).intersection(steps)
            or any(p not in _STEPS for p in steps)):
        raise ValueError("invalid movement menu")
    candidates=steps+([_HOME] if hold else [])
    return min(candidates,key=lambda p:(_range(p,guns),int(fog and p!=_HOME)))


def _menu(own: int,target: int,guns: tuple[_Point,...],steps: list[_Point],
          hold: bool,fog: bool) -> _Menu | None:
    if (len(guns)>5 or len(set(guns))!=len(guns) or any(p not in _CELLS for p in guns)
            or not 1<=own<=100 or not 1<=target<=100):
        raise ValueError("invalid position")
    seen=tuple(p for p in guns if not fog or _distance(p,_HOME)<=2)
    picked=_select(seen,steps,hold,fog)
    a,b=_range(_ENEMY,seen),_range(_HOME,seen)
    delta=25*Q+_WOUND[target]-_WOUND[own]
    kill,loss,_=_exchange(own,target,delta)
    if kill<loss:
        return None
    def inputs(p: _Point) -> tuple[int,...]:
        return (own,target,kill,loss,a,b,_range(p,seen))
    original,safer=inputs(steps[0]),inputs(picked)
    # Only the scorer sees where the remaining guns are.
    truth=_compare(own,target,delta,_range(_ENEMY,guns),_range(_HOME,guns),_range(steps[0],guns))
    if truth is None:
        raise ValueError("support affected melee eligibility")
    escape=_Result(0,_death(own,target,_range(picked,guns)))
    return _Menu(_Trial(original,truth.attack,truth.march),_Trial(safer,truth.attack,escape),picked,steps[0])


def _draw(seed: int,n: int,fog: bool,train: bool) -> list[_Menu]:
    if n<1:
        raise ValueError("empty study")
    rng=Random(seed)
    hp=[i for i in range(1,101) if (i%5!=0)==train]
    cases: list[_Menu]=[]
    for _ in range(n*3):
        guns=tuple(rng.sample(_CELLS,rng.randint(1,5)))
        options=[p for p in _STEPS if p not in guns]
        if len(options)<2:
            continue
        rng.shuffle(options)
        # Some legal menus exclude an otherwise empty hex (for example, a previous step).
        steps=options[:rng.randint(2,len(options))]
        menu=_menu(rng.choice(hp),rng.randint(1,100),guns,steps,rng.choice((True,False)),fog)
        if menu is not None:
            cases.append(menu)
            if len(cases)==n:
                return cases
    raise ValueError("too few positions")


def _score(rows: list[_Menu],tree: _Tree,expand: bool) -> dict[str,float]:
    kills=deaths=0.0
    attacks=sides=holds=0
    for row in rows:
        sample=row.safer if expand else row.original
        chase=_predict(tree,sample.features)
        payoff=sample.attack if chase else sample.march
        kills+=payoff.kill
        deaths+=payoff.death
        attacks+=int(chase)
        if expand and not chase:
            sides+=int(row.step not in (row.route,_HOME))
            holds+=int(row.step==_HOME)
    n=len(rows)
    return dict(attacks=attacks,sides=sides,holds=holds,kill=round(kills/n,6),
                survival=round(1-deaths/n,6),net=round(_Result(kills,deaths).net/n,6))


def _fit(game: Path) -> dict[str,object]:
    _rules(game)
    _both(_FOG.read_bytes())
    models: dict[str,_Tree]={}
    scores: dict[str,dict[str,dict[str,float]]]={}
    for i,name in enumerate(("clear","fog")):
        training=_draw(75000+i,32768,bool(i),True)
        models[name]=_learn([r.safer for r in training])
    for i,name in enumerate(("clear","fog")):
        old=json.loads((_FOG if i else _MODEL).read_bytes())["tree"]
        for seed in (75100,75200):
            rows=_draw(seed,8192,bool(i),False)
            scores[f"{name}_{seed}"]=dict(original=_score(rows,old,False),
                expanded=_score(rows,old,True),refit=_score(rows,models[name],True))
    use: dict[str,str]={}
    for name in models:
        metrics=[v for k,v in scores.items() if k.startswith(name+"_")]
        if all(r["refit"]["net"]>max(r["original"]["net"],r["expanded"]["net"]) for r in metrics):
            use[name]="refit"
        elif all(r["expanded"]["net"]>r["original"]["net"] for r in metrics):
            use[name]="expanded"
        else:
            use[name]="original"
    return dict(source=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                train_each=32768,test_each=8192,models=models,scores=scores,use=use)


if __name__=="__main__":
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("game",type=Path)
    print(json.dumps(_fit(parser.parse_args().game),indent=2))
