"""单城十回合预测。只用已有双席 AI 实验，后续存档仅作为标签。"""
import hashlib
from itertools import product
from pathlib import Path
from typing import NamedTuple

from client.lab_probe94 import CLIENT, _stocks, _verify_modding, _verify_save
from code_probe import Q, verify_inputs
from food_probe import (_BUILDINGS, _City, _Key, _fixed, _forecast, _history, _modifier, _observe,
                        _step, _verify_costs)
from saves import unpack
from state_probe import _catalog, _parse

_LOGS={
    "55a":"944405846e99da3e4c6b99238a02f10f2e9b98ad636ddaa14a33cbddc59e4ac0",
    "61c":"86a7ffada209442fe84772b1e81689470a48e7613f701028879eeeb6b4afd504",
    "70c":"82cdfddf4b1e9ec799d5aa7b44670bb3e4944faa875845ecda131737295d1c28",
}
type _Tiles=tuple[tuple[int,int],...]
type _Trace=tuple[tuple[int,int],...]
type _Weights=tuple[int,int,int]
_HORIZON=10


class _View(NamedTuple):
    city: _City
    vacant: _Tiles
    worked: _Tiles
    item: str
    remaining: int
    rate: int


class _Case(NamedTuple):
    key: _Key
    view: _View
    actual: _Trace


class _Plan(NamedTuple):
    pop: int
    stock: int
    when: int
    settler: int
    bonus: int
    net: tuple[int,...]
    before: tuple[int,...]
    after: tuple[int,...]


def _saved_cities(game: Path,folder: Path) -> dict[_Key,tuple[int,int]]:
    """核对续局初档的城市编号、人口与存粮，以前一轮为索引。"""
    verify_inputs(game)
    _verify_modding((folder/"Modding.log").read_text(encoding="utf8",errors="replace"))
    catalog=_catalog(game)
    saved: dict[_Key,tuple[int,int]]={}
    for path in sorted((folder/"auto").glob("AutoSave_*.Civ6Save")):
        turn=int(path.stem.split("_")[-1])-1
        raw=path.read_bytes()
        _verify_save(raw,True)
        data=unpack(raw)[1]
        state=_parse(data,catalog,side=40)
        pops={(s,i):p for s,i,p in state.cities.values() if s in (0,1)}
        stocks=_stocks(data,catalog,len(pops))
        for (s,i),pop in pops.items():
            saved[turn,s,i]=pop,stocks[s,i]
    return saved


def _history_after_reload(game: Path,folder: Path,lines: list[str],name: str) -> dict[_Key,tuple[int,int]]:
    """换手前记录对应同编号初档。与原观察器一致，用前一轮为索引。"""
    saved=_saved_cities(game,folder)
    observed={(int(a[1])-1,int(a[2]),int(a[3])) for line in lines
              if line.startswith("PlayerChange: Food55|") for a in [line.split("|")]}
    missing={(219,1,786439)} if name=="70c" else set()
    if saved.keys()-observed!=missing or observed-saved.keys():
        raise ValueError("mismatched handoff coverage")
    return {k:v for k,v in saved.items() if k in observed}


def _load(game: Path,name: str) -> tuple[list[_Case],dict[str,object]]:
    _verify_costs()
    folder=CLIENT.parent/f"runs/local-{name}/long"
    raw=(folder/"Lua.log").read_bytes()
    if hashlib.sha256(raw).hexdigest()!=_LOGS[name]:
        raise ValueError("unrecognized local experiment")
    lines=raw.decode("utf8",errors="replace").splitlines()
    history=(_history(game,folder) if name=="55a" else _history_after_reload(game,folder,lines,name))
    cities=_observe(lines,history)
    samples,absent=_cases(lines,cities,_HORIZON)
    report: dict[str,object]=dict(observed=len(cities),starts=len(samples),
        missing_order=absent,missing_observation=int(name=="70c"))
    if name=="55a":
        review=_forecast(cities,lines)
        if (review["compared"],review["exact_both"],review["exact_pop"])!=(563,546,562):
            raise ValueError("changed single turn comparison")
        report["one_turn"]=review
    return samples,report


def _cases(lines: list[str],cities: dict[_Key,_City],steps: int) -> tuple[list[_Case],int]:
    if not 1<=steps<=_HORIZON:
        raise ValueError("unsupported city horizon")
    orders: dict[_Key,tuple[str,int,int]]={}
    tiles: dict[_Key,tuple[_Tiles,_Tiles]]={}
    for line in lines:
        if line.startswith("PlayerChange: Food55|"):
            r=line.split("|")
            key=(int(r[1])-1,int(r[2]),int(r[3]))
            flags=[tuple(map(int,entry.split(","))) for entry in r[-1].split("/")]
            tiles[key]=(tuple((f,h) for _,used,f,h in flags if not used),
                        tuple((f,h) for _,used,f,h in flags if used))
        elif line.startswith("PairTrial: PAIR5|") and "|snapshot|" in line:
            r=line.split("|")
            key=int(r[2]),int(r[3]),int(r[5])
            if key in orders or len(r)!=19 or (key in cities and cities[key].pop!=int(r[6])):
                raise ValueError("invalid order snapshot")
            orders[key]=(r[-4],_fixed(r[-2])-_fixed(r[-3]),_fixed(r[-1]))
    samples: list[_Case]=[]
    for key,city in sorted(cities.items()):
        t,seat,uid=key
        if city.net!=city.food-2*city.pop*Q:
            raise ValueError("unexpected consumption")
        future=[(t+j,seat,uid) for j in range(1,steps+1)]
        if key in orders and all(k in cities for k in future):
            truth=tuple((cities[k].pop,cities[k].stored) for k in future)
            samples.append(_Case(key,_View(city,*tiles[key],*orders[key]),truth))
    return samples,len(cities.keys()-orders.keys())


def _curve(view: _View,weights: _Weights) -> tuple[int,...]:
    """按人口相对起点的变化量估计净粮。最高粮只是可见空格的乐观假设。"""
    priority,empty,loss=weights
    def score(tile: tuple[int,int]) -> tuple[int,int]:
        food,production=tile
        return 4*food+priority*production,food
    extra=sorted(view.vacant,key=score,reverse=True)
    left=sorted(view.worked,key=score)
    base=view.city.net
    up,down=[base],[base]
    for i in range(_HORIZON):
        new=extra[i][0] if i<len(extra) else empty
        gone=left[i][0] if loss==1 and i<len(left) else (2 if loss==2 else 0)
        up.append(up[-1]+(new-2)*Q)
        down.append(down[-1]+(2-gone)*Q)
    return (*reversed(down[1:]),*up)


def _when(v: _View) -> int:
    return (v.remaining+v.rate-1)//v.rate if 0<v.remaining<=10*v.rate else 11


def _plan(v: _View,mode: str,weights: _Weights=(0,0,0)) -> _Plan:
    c=v.city
    if mode=="steady":
        net=(c.net,)*21
    elif mode=="frozen":
        net=tuple(c.net-2*i*Q for i in range(-10,11))
    elif mode=="rank":
        net=_curve(v,weights)
    else:
        raise ValueError("unexpected mode")
    when=_when(v)
    housing,food=_BUILDINGS.get(v.item,(0,0))
    normal=c.required==(c.pop+1)//2 and _modifier(c.amenities-c.required,c.housing-c.pop)==c.modifier
    def mods(extra: int) -> tuple[int,...]:
        return tuple(_modifier(c.amenities-(p+1)//2,c.housing+extra-p)
                     if normal and p>0 else c.modifier for p in range(c.pop-10,c.pop+11))
    before=mods(0)
    return _Plan(c.pop,c.stored,when,int(v.item=="UNIT_SETTLER"),food*Q,net,
                 before,mods(housing) if housing else before)


def _predict(p: _Plan) -> _Trace:
    """只预估当前队首一次完工。先计开拓者人口，再结算当轮粮食。"""
    pop,stock=p.pop,p.stock
    result: list[tuple[int,int]]=[]
    for tick in range(1,11):
        net=p.net[10+pop-p.pop]+(p.bonus if tick>=p.when else 0)
        if tick==p.when and p.settler and pop>1:
            pop-=1
        mod=(p.after if tick>=p.when else p.before)[10+pop-p.pop]
        pop,stock=_step(pop,stock,net,mod)
        result.append((pop,stock))
    return tuple(result)


def _score(rows: list[_Case],predictions: list[_Trace],turn: int) -> dict[str,int]:
    if not rows or not 1<=turn<=10:
        raise ValueError("invalid evaluation")
    hits=both=pop_error=food_error=changes=changed_hits=0
    for row,trace in zip(rows,predictions,strict=True):
        a,b=trace[turn-1]
        x,y=row.actual[turn-1]
        hits+=int(a==x)
        both+=int(a==x and b==y)
        pop_error+=abs(x-a)
        food_error+=abs(y-b)
        changes+=int(x!=row.view.city.pop)
        changed_hits+=int(a==x and x!=row.view.city.pop)
    return dict(n=len(rows),population=hits,both=both,pop_error=pop_error,
                stock_error_q8=food_error,changes=changes,changed_hits=changed_hits)


def _choices() -> list[_Weights]:
    return list(product(range(9),range(3),range(3)))


def _fit(rows: list[_Case]) -> tuple[_Weights,list[dict[str,object]]]:
    """小规模离散参数用穷举。依次最小化人口误差、联合错数和存粮误差。"""
    history: list[dict[str,object]]=[]
    ranking: list[tuple[int,int,int,_Weights]]=[]
    for weights in _choices():
        score=_score(rows,[_predict(_plan(r.view,"rank",weights)) for r in rows],10)
        history.append(dict(weights=weights,score=score))
        ranking.append((score["pop_error"],-score["both"],score["stock_error_q8"],weights))
    return min(ranking)[-1],history


def _compare(rows: list[_Case],weights: _Weights) -> dict[str,object]:
    report: dict[str,object]={}
    for label,mode,w in (("frozen","frozen",(0,0,0)),("steady","steady",(0,0,0)),
                         ("food","rank",(0,0,0)),("trained","rank",weights)):
        paths=[_predict(_plan(r.view,mode,w)) for r in rows]
        report[label]={str(t):_score(rows,paths,t) for t in (1,5,10)}
        if label=="trained":
            report["first_errors"]=[dict(start=r.key,tick=t,predicted=trace[t-1],actual=r.actual[t-1])
                for r,trace in zip(rows,paths,strict=True)
                if (t:=next((i for i,(x,y) in enumerate(zip(trace,r.actual,strict=True),1) if x!=y),0))]
    return report


def _experiment(game: Path) -> dict[str,object]:
    rows,check=_load(game,"55a")
    weights,history=_fit(rows)
    if weights!=(5,0,1):
        raise ValueError("different model from frozen run")
    review={"55a":check}
    scores={"55a":_compare(rows,weights)}
    for name in ("61c","70c"):
        held,review[name]=_load(game,name)
        scores[name]=_compare(held,weights)
    return dict(source=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                logs=_LOGS,weights=weights,training=history,verification=review,scores=scores)


if __name__=="__main__":
    import argparse
    import json
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("game",type=Path)
    print(json.dumps(_experiment(parser.parse_args().game),indent=2))
