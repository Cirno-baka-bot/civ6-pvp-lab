"""只用本席资源菜单产生信号，另用另一席已确认生产回执做离线检验。"""
import argparse
from collections import defaultdict
from contextlib import closing
import json
from pathlib import Path
import sqlite3

from production_probe import DB
from seat_archive import _amounts,_collect,_reports

_RESOURCES=("RESOURCE_HORSES","RESOURCE_IRON")
_Key=tuple[int,int,str]


def _signals(reports: list[tuple[int,dict[str,int]]]) -> dict[tuple[int,str],int]:
    """一个观察者的逐回合公开数量，保留未下降的可比较项。"""
    result: dict[tuple[int,str],int]={}
    last=0
    previous: dict[str,int]={}
    for turn,visible in reports:
        if turn<=last or any(v<=0 for v in visible.values()):
            raise ValueError("invalid visible series")
        if turn==last+1:
            for name in _RESOURCES:
                if name in visible and name in previous:
                    result[turn,name]=visible[name]-previous[name]
        last,previous=turn,visible
    return result


def _orders(lines: list[str],costly: dict[str,str],through: int,*,own: bool=False) -> dict[_Key,list[str]]:
    """用于打分。先手的订单由后手当回合观察，反向要等一轮。"""
    result: dict[_Key,list[str]]=defaultdict(list)
    for line in lines:
        if not line.startswith("PairTrial: PAIR5|"):
            continue
        fields=line.split("|")
        if fields[4:6]!=["observed","build"]:
            continue
        actor=int(fields[3])
        turn=int(fields[2])+(1 if own else actor)
        if turn>through:
            continue
        unit=fields[6].split(",")[1]
        if unit in costly:
            result[turn,actor if own else 1-actor,costly[unit]].append(unit)
    return dict(result)


def _learn(features: dict[_Key,int],labels: dict[_Key,list[str]]) -> tuple[int,int,int]:
    """最大化两类召回率的均值。仅用本席前 50 回合自己的库存变动和上回合开工。"""
    samples=[(v,bool(labels.get(k))) for k,v in features.items() if k[0]<=50]
    yes=sum(int(y) for _,y in samples)
    no=len(samples)-yes
    if not yes or not no:
        raise ValueError("need examples of both outcomes")
    def score(cut: int) -> tuple[int,int]:
        hits=sum(int(v<cut and y) for v,y in samples)
        quiet=sum(int(v>=cut and not y) for v,y in samples)
        return hits*no+quiet*yes,-abs(cut)
    cuts=sorted({v for v,_ in samples}|{max(v for v,_ in samples)+1})
    return max(cuts,key=score),yes,no


def _evaluate(readings: dict[_Key,int],orders: dict[_Key,list[str]],first: int,last: int,
              cut: int=0) -> dict[str,object]:
    counts=dict(hit=0,false_alarm=0,miss=0,quiet=0,unseen_order=0,unseen=0)
    events: list[dict[str,object]]=[]
    for turn in range(first,last+1):
        for observer in (0,1):
            for resource in _RESOURCES:
                key=(turn,observer,resource)
                delta=readings.get(key)
                units=orders.get(key,[])
                if delta is None:
                    status="unseen_order" if units else "unseen"
                elif delta<cut:
                    status="hit" if units else "false_alarm"
                else:
                    status="miss" if units else "quiet"
                counts[status]+=1
                if status not in ("quiet","unseen"):
                    events.append(dict(turn=turn,observer=observer,resource=resource,delta=delta,
                                       result=status,confirmed_orders=units))
    return dict(first=first,last=last,counts=counts,events=events)


def _score(lines: list[str],session: str,through: int) -> dict[str,object]:
    hands=_collect(lines,session,through)
    _reports(hands)
    readings: dict[_Key,int]={}
    train: dict[_Key,int]={}
    for seat in (0,1):
        own=[(h.turn,_amounts(h.report[2])) for h in hands if h.seat==seat and h.turn<=50]
        train.update({(t,seat,k):delta for (t,k),delta in _signals(own).items()})
        visible=[(h.turn,_amounts(h.report[3])) for h in hands if h.seat==seat]
        readings.update({(t,seat,k):delta for (t,k),delta in _signals(visible).items()})
    with closing(sqlite3.connect(DB.as_uri()+"?mode=ro",uri=True)) as db:
        costly=dict(db.execute("SELECT UnitType,StrategicResource FROM Units JOIN Units_XP2 USING(UnitType) "
                               "WHERE StrategicResource IN (?,?) AND ResourceCost>0",_RESOURCES))
    if costly.get("UNIT_HORSEMAN")!=_RESOURCES[0] or costly.get("UNIT_KNIGHT")!=_RESOURCES[1]:
        raise ValueError("unexpected resource rules")
    if through<51:
        raise ValueError("missing holdout")
    cut,yes,no=_learn(train,_orders(lines,costly,50,own=True))
    orders=_orders(lines,costly,through)
    return dict(early=_evaluate(readings,orders,2,50),later=_evaluate(readings,orders,51,through),
                trained=dict(alert_when_delta_below=cut,positive=yes,negative=no,deployed=False,
                             later=_evaluate(readings,orders,51,through,cut)))


if __name__=="__main__":
    from seat_archive import _audit
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("game",type=Path)
    parser.add_argument("folder",type=Path)
    parser.add_argument("turn",type=int,help="最后一个用于核对的回合初档编号")
    args=parser.parse_args()
    evidence=_audit(args.game,args.folder,args.turn)
    source=(args.folder/"Lua.log").read_text(encoding="utf8",errors="replace").splitlines()
    print(json.dumps(_score(source,str(evidence["session"]),args.turn-1),indent=2))
