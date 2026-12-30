"""学习短期人口变化。单城输入不含对手、后续生产或地图标识。"""
import argparse
from dataclasses import dataclass
import hashlib
from itertools import product
import json
from pathlib import Path
import zipfile

from client.check_duo import inspect_long
from client.live_summary import summarize
from client.train_economy import _confirm_capture
from code_probe import Q, growth_food
from food_probe import _history, _step, _verify_costs

ROOT=Path(__file__).resolve().parent
_TRAIN="a38d3146dbf41805b272c9f2526e0fa9774e3dc7e6e29d1dc2c5f2b9b733f56b"
_CHECK="043df00bb35e83bf436205dea4872192b9ffe268e740dc746ee54628e7ff6a0c"
_State=tuple[int,int]
_Weights=tuple[int,int,int]


@dataclass(frozen=True)
class _View:
    earlier: _State
    last: _State
    now: _State
    settler: bool
    remaining: int
    production: int


def _gain(a: _State,b: _State) -> int:
    # Infer effective gain from two visible food stocks. Population losses and
    # simultaneous settler completion can make this estimate unreliable.
    return b[1]-a[1]+(growth_food(a[0])*Q if b[0]>a[0] else 0)


def _estimate(view: _View,weights: _Weights) -> int:
    recent,scale,carry=weights
    old,new=_gain(view.earlier,view.last),_gain(view.last,view.now)
    gain=(recent*new+(4-recent)*old)*scale//16
    pop,stock=view.now
    for t in range(1,5):
        if (view.settler and (t-1)*view.production<view.remaining<=t*view.production and pop>1):
            pop-=1
        nxt,stock=_step(pop,stock,gain,Q)
        if nxt>pop:
            gain=gain*carry//4
        pop=nxt
    return pop


@dataclass(frozen=True)
class _Example:
    view: _View
    label: int
    turn: int
    seat: int
    city: int


def _samples(game: Path,train: bool) -> list[_Example]:
    version,name,digest=(50,"50a",_TRAIN) if train else (54,"54b",_CHECK)
    folder=ROOT/f"runs/local-{name}/long"
    archive=ROOT/f"runs/PairDuel-{version}.zip"
    if hashlib.sha256(archive.read_bytes()).hexdigest()!=digest:
        raise ValueError("unexpected archive")
    with zipfile.ZipFile(archive) as z:
        if z.read("PairTrial/PairTrial.lua")!=(folder/"PairTrial.lua").read_bytes():
            raise ValueError("controller changed")
    lines=(folder/"Lua.log").read_text(encoding="utf8",errors="replace").splitlines()
    if train:
        audit=inspect_long(lines,archive)
        if audit.winning_seat!=0 or audit.victory!="VICTORY_CONQUEST":
            raise ValueError("expected verified trial 50")
        _confirm_capture(folder,lines,0)
    elif summarize(folder)["stop"]!=["8231","79","1","refuse","no_order"]:
        raise ValueError("wrong test trial")
    history=_history(game,folder)
    menu: dict[tuple[int,int,int],tuple[bool,int,int]]={}
    for line in lines:
        if not line.startswith("PairTrial: PAIR5|"):
            continue
        r=line.split("|")
        if r[4]=="snapshot":
            key=int(r[2]),int(r[3]),int(r[5])
            menu[key]=(r[-4]=="UNIT_SETTLER",round((float(r[-2])-float(r[-3]))*Q),round(float(r[-1])*Q))
    result: list[_Example]=[]
    for (turn,seat,uid),now in history.items():
        if not train and turn<26:
            continue
        if any((t,seat,uid) not in history for t in range(turn-2,turn+5)):
            continue
        view=_View(history[turn-2,seat,uid],history[turn-1,seat,uid],now,*menu[turn,seat,uid])
        result.append(_Example(view,history[turn+4,seat,uid][0],turn,seat,uid))
    return result


def _score(examples: list[_Example],weights: _Weights | None) -> dict[str,int]:
    if not examples:
        raise ValueError("no examples")
    errors=exact=direction=changes=correct_change=0
    for e in examples:
        current=e.view.now[0]
        pred=_estimate(e.view,weights) if weights is not None else current
        errors+=abs(pred-e.label)
        exact+=int(pred==e.label)
        changed=e.label!=current
        changes+=int(changed)
        correct_change+=int((pred-current)*(e.label-current)>0)
        direction+=int((pred-current)*(e.label-current)>0 or pred==e.label==current)
    return dict(n=len(examples),absolute_error=errors,exact=exact,direction=direction,
                changes=changes,correct_change=correct_change)


def _fit(train: list[_Example]) -> _Weights:
    def loss(w: _Weights) -> tuple[int,int,int]:
        s=_score(train,w)
        return s["absolute_error"],-s["direction"],-s["exact"]
    return min(product(range(5),range(1,7),range(6)),key=loss)


def _report(game: Path) -> dict[str,object]:
    _verify_costs()
    train=_samples(game,True)
    weights=_fit(train)
    seen={e.view for e in train}
    test=_samples(game,False)
    held=[e for e in test if e.view not in seen]
    recent=(4,4,4)
    metrics={name:_score(held,w) for name,w in (("unchanged",None),("recent",recent),("trained",weights))}
    return dict(horizon=4,train=_TRAIN,check=_CHECK,weights=weights,train_score=_score(train,weights),
                excluded=len(test)-len(held),test_score=metrics,deployed=False,
                by_seat=[_score([e for e in held if e.seat==seat],weights) for seat in (0,1)])


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("game",type=Path)
    parser.add_argument("output",type=Path)
    args=parser.parse_args()
    report=_report(args.game)
    with args.output.open("x",encoding="utf8") as stream:
        json.dump(report,stream,indent=2,allow_nan=False)
    print(json.dumps(report))
