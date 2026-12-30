"""本席城市增长。冻结前期选择后，核对未参与训练的分段记录。"""
from collections import Counter
from contextlib import closing
from functools import lru_cache
import hashlib
from pathlib import Path
import sqlite3
from statistics import median
import struct
from tempfile import TemporaryDirectory
from time import perf_counter_ns
from typing import NamedTuple

from client.lab_fast76 import _TRACE, _compile, _execute, _pack_plans, _ratings
from client.lab_growth76 import (CLIENT, _LOGS, _Case, _Key, _Plan, _View, _Weights, _cases,
                                 _choices, _curve, _history, _plan, _predict, _saved_cities, _score, _when)
from client.lab_orders77 import _Options, _correct, _forecast, _panels, _policy
from food_probe import Q, _AMENITIES, _BUILDINGS, _City, _modifier, _observe, _step, _verify_costs
from production_probe import DB

_NEW={
    "62a":"5690177639be4e615372b3dd04b873e367b19118d74bd4e42169d9c25ce9892d",
    "64b":"f8bcd6a8eef0468c8e246b646978767c1a7d1557a2ae3c3e55b8eb12578dc336",
    "66b":"077d8c680fc9cc83f9f0ff80abf381a79cff38dcfb5ed7569dfd335528e588ba",
    "68d":"da26356c5aee527f76d94c06d8a19b7dae81c314e2d46ba7c89b7fe1b5d15ecf",
    "69a":"3cf11ca3b2f8b7985214519258312d44c452cff9cc9e1260d0d74a646f7c0b96",
    "71a":"cbdc5f0a5900b3840f86800868a1f3e4b1ec01bc80efdf8bd917d337fcfd98a3",
}
_MISSING={"64b":9,"66b":10,"69a":16,"70c":1,"71a":13}
_MODES=("hold","low","high","nearest")


class _Effect(NamedTuple):
    housing: int
    amenities: int
    food: int


class _Batch(NamedTuple):
    cities: dict[_Key,_City]
    rows: dict[int,list[_Case]]
    missing: list[_Key]
    resumed: list[_Key]


def _effects() -> dict[str,_Effect]:
    """仅计算本机表内直接加成。区域范围、地形条件和宜居度再分配另行核对。"""
    _verify_costs()
    with closing(sqlite3.connect(DB.as_uri()+"?mode=ro",uri=True)) as db:
        effects={i:_Effect(h,a,f) for i,h,a,f in db.execute("""
            SELECT b.BuildingType,b.Housing,b.Entertainment,coalesce(y.YieldChange,0)
            FROM Buildings b LEFT JOIN Building_YieldChanges y
            ON b.BuildingType=y.BuildingType AND y.YieldType='YIELD_FOOD'
            WHERE b.Housing<>0 OR b.Entertainment<>0 OR y.YieldChange<>0
            UNION ALL SELECT DistrictType,Housing,Entertainment,0 FROM Districts
            WHERE Housing<>0 OR Entertainment<>0""")}
        levels=db.execute("SELECT MinimumAmenityScore,MaximumAmenityScore,GrowthModifier FROM Happinesses "
                          "ORDER BY MinimumAmenityScore").fetchall()
    if levels!=list(_AMENITIES) or any(effects[k]!=_Effect(h,0,f) for k,(h,f) in _BUILDINGS.items()):
        raise ValueError("inconsistent growth parameters")
    return effects


def _batch(game: Path,name: str,policy: dict[str,int]) -> _Batch:
    folder=CLIENT.parent/f"runs/local-{name}/long"
    raw=(folder/"Lua.log").read_bytes()
    if hashlib.sha256(raw).hexdigest()!=(_LOGS|_NEW)[name]:
        raise ValueError("changed city history")
    lines=raw.decode("utf8",errors="replace").splitlines()
    saved=_history(game,folder) if name=="55a" else _saved_cities(game,folder)
    seen={(int(a[1])-1,int(a[2]),int(a[3])) for line in lines
          if line.startswith("PlayerChange: Food55|") for a in [line.split("|")]}
    missing=sorted(saved.keys()-seen)
    if len(missing)!=_MISSING.get(name,0) or seen-saved.keys():
        raise ValueError("changed handoff coverage")
    cities=_observe(lines,{k:saved[k] for k in seen})
    panels=_panels(lines,policy)
    estimates=_forecast(panels,_Options(True,True,0))
    rows={n:_correct(_cases(lines,cities,n)[0],panels,estimates) for n in (1,5,10)}
    resumed=[k for k,p in panels.items() if p.fresh and p.progress]
    return _Batch(cities,rows,missing,resumed)


def _adjust(c: _City,mode: str) -> int | None:
    """从面板倒推住房折减前的未知增长修正，零住房倍率下无唯一解。"""
    if mode not in _MODES or c.required!=(c.pop+1)//2:
        raise ValueError("unsupported modifier inputs")
    free=c.housing-c.pop
    delta=c.amenities-c.required
    if _modifier(delta,free)==c.modifier:
        return 0
    scale=_modifier(0,free)
    if mode=="hold" or not scale:
        return None
    width=Q//scale
    lo=c.modifier*width-_modifier(delta,2)
    hi=lo+width-1
    if mode=="nearest":
        return max(lo,min(hi,0))
    return lo if mode=="low" else hi


@lru_cache(maxsize=4096)
def _factors(pop: int,observed: int,housing: int,amenities: int,offset: int | None) -> tuple[int,...]:
    """相同面板条件共享不可变系数表，不缓存玩家决策、回执或后续状态。"""
    if offset is None:
        return (observed,)*21
    return tuple(max(0,_modifier(amenities-(p+1)//2,housing-p,offset)) if p>0
                 else observed for p in range(pop-10,pop+11))


def _model(view: _View,effects: dict[str,_Effect],mode: str) -> _Plan:
    c=view.city
    impact=effects.get(view.item,_Effect(0,0,0))
    offset=_adjust(c,mode)
    before=_factors(c.pop,c.modifier,c.housing,c.amenities,offset)
    after=_factors(c.pop,c.modifier,c.housing+impact.housing,c.amenities+impact.amenities,offset)
    if before[10]!=c.modifier:
        raise ValueError("growth multiplier not reproduced")
    return _Plan(c.pop,c.stored,_when(view),int(view.item=="UNIT_SETTLER"),impact.food*Q,
                 (c.net,)*21,before,after)



def _native(exe: Path,views: list[_View],plans: list[_Plan],threads: int) -> bytes:
    if not 1<=threads<=min(32,len(views)):
        raise ValueError("unsupported thread count")
    batch=struct.pack("<3i",len(views),threads,1)+_pack_plans(views,plans)
    return _execute(exe,batch,1,False,len(views)*len(_choices())*_TRACE.size)[0]


def _reference(views: list[_View],plans: list[_Plan]) -> bytes:
    out=bytearray()
    for v,p in zip(views,plans,strict=True):
        for weights in _choices():
            path=_predict(p._replace(net=_curve(v,weights)))
            out.extend(_TRACE.pack(*(n for pair in path for n in pair)))
    return bytes(out)


def _fit(exe: Path,train: list[_Case],effects: dict[str,_Effect]) -> tuple[str,_Weights,list[dict[str,object]]]:
    """只用 55a 的十步终点决定增长修正延续方式和工作格偏好。"""
    views=[r.view for r in train]
    results: list[dict[str,object]]=[]
    rank: list[tuple[int,int,int,int,_Weights]]=[]
    for j,mode in enumerate(_MODES):
        plans=[_model(v,effects,mode) for v in views]
        raw=_native(exe,views,plans,8)
        if raw!=_reference(views,plans):
            raise ValueError("training path mismatch")
        for w,(err,both,stock) in zip(_choices(),_ratings(train,raw),strict=True):
            rank.append((err,-both,stock,j,w))
            results.append(dict(mode=mode,weights=w,pop_error=err,both=both,stock_error_q8=stock))
    _,_,_,idx,weights=min(rank)
    return _MODES[idx],weights,results


def _compare(batch: _Batch,effects: dict[str,_Effect],mode: str,weights: _Weights) -> dict[str,object]:
    audit: dict[str,object]={}
    for steps,rows in batch.rows.items():
        if not rows:
            continue
        scores: dict[str,object]={}
        first: list[dict[str,object]]=[]
        changes: Counter[str]=Counter()
        for label,m,w in (("v77",None,(5,0,1)),("effects","hold",(5,0,1)),("fitted",mode,weights)):
            plans=[_plan(r.view,"steady") if m is None else _model(r.view,effects,m) for r in rows]
            paths=[_predict(p._replace(net=_curve(r.view,w))) for r,p in zip(rows,plans,strict=True)]
            scores[label]=_score(rows,paths,steps)
            if label!="fitted":
                continue
            for row,trace in zip(rows,paths,strict=True):
                t,s,u=row.key
                for i,actual in enumerate(row.actual):
                    if actual==trace[i]:
                        continue
                    a,b=batch.cities[t+i,s,u],batch.cities[t+i+1,s,u]
                    changed=[field for field in ("modifier","amenities","housing","pop","food","worked")
                             if getattr(a,field)!=getattr(b,field)]
                    changes.update(changed)
                    first.append(dict(start=row.key,tick=i+1,predicted=trace[i],actual=actual,changes=changed))
                    break
        audit[str(steps)]=dict(scores=scores,first=first,coincident=dict(changes))
    return dict(observed=len(batch.cities),missing=batch.missing,resumed=batch.resumed,windows=audit,
                diagnosis=_diagnose(batch,effects,mode,weights))


def _diagnose(batch: _Batch,effects: dict[str,_Effect],mode: str,weights: _Weights) -> dict[str,int]:
    """仅在赛后替换已错样本的增长系数。此处读取下一轮，禁止用于预测或选参。"""
    counts: Counter[str]=Counter()
    for row in batch.rows[1]:
        t,s,u=row.key
        plan=_model(row.view,effects,mode)
        path=_predict(plan._replace(net=_curve(row.view,weights)))
        if path[0]==row.actual[0]:
            continue
        counts["wrong"]+=1
        c=row.view.city
        later=batch.cities[t+1,s,u]
        if c.amenities!=later.amenities:
            counts["amenities"]+=1
            if _step(c.pop,c.stored,c.net,later.modifier)==row.actual[0]:
                counts["next_factor_only"]+=1
    return dict(counts)


def _speed(exe: Path,views: list[_View],effects: dict[str,_Effect],mode: str) -> dict[str,object]:
    expected=_reference(views,[_model(v,effects,mode) for v in views])
    times: list[int]=[]
    for _ in range(5):
        _factors.cache_clear()
        start=perf_counter_ns()
        raw=_native(exe,views,[_model(v,effects,mode) for v in views],8)
        times.append(perf_counter_ns()-start)
        if raw!=expected:
            raise ValueError("evaluation trajectory mismatch")
    count=len(views)*len(_choices())
    return dict(threads=8,paths=count,ns=times,per_second=round(count*1e9/median(times)),
                digest=hashlib.sha256(expected).hexdigest())


def _experiment(game: Path) -> dict[str,object]:
    effects=_effects()
    policy=_policy()
    train=_batch(game,"55a",policy)
    with TemporaryDirectory() as folder:
        exe=_compile(Path(folder))
        mode,weights,results=_fit(exe,train.rows[10],effects)
        detail: dict[str,object]={}
        views: list[_View]=[]
        unique: set[_Key]=set()
        for name in (_LOGS|_NEW):
            batch=train if name=="55a" else _batch(game,name,policy)
            starts={r.key for r in batch.rows[1]}
            if unique.intersection(starts):
                raise ValueError("duplicate city start across trials")
            unique.update(starts)
            detail[name]=_compare(batch,effects,mode,weights)
            views.extend(r.view for r in batch.rows[10])
        speed=_speed(exe,views,effects,mode)
    return dict(source=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),logs=_LOGS|_NEW,
                fresh=list(_NEW),mode=mode,weights=weights,training=results,effects=effects,
                segments=detail,speed=speed)


if __name__=="__main__":
    import argparse
    import json
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("game",type=Path)
    print(json.dumps(_experiment(parser.parse_args().game),indent=2))
