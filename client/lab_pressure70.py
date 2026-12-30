"""赛后核对同一席连续炮击的效果。只使用本席的预览和操作回执。"""
import argparse
from collections import defaultdict
from contextlib import closing
import json
from pathlib import Path
import sqlite3

from production_probe import DB


def _pressure(lines: list[str]) -> list[dict[str,int]]:
    """比较相邻两回合第一次炮击前城防。混有近战、目标变化和缺回合均不推算。"""
    events=[s.split("|")[2:] for s in lines if s.startswith("PairTrial: PAIR5|")]
    groups: defaultdict[tuple[int,...],list[tuple[int,...]]]=defaultdict(list)
    mixed: set[tuple[int,...]]=set()
    completed: set[tuple[int,int]]=set()
    for i,row in enumerate(events):
        t,seat=map(int,row[:2])
        if row[2]=="end_requested":
            completed.add((t,seat))
        if row[2]!="siege":
            continue
        city,hp,wall,_,_,_=map(int,row[3:])
        if i+1>=len(events) or events[i+1][:3]!=row[:2]+["sent"]:
            raise ValueError("missing siege order")
        order=events[i+1]
        _,_,_,x,y=map(int,order[4].split(","))
        key=(t,seat,city,x,y)
        if order[3]=="assault":
            mixed.add(key)
            continue
        if (order[3]!="shell" or i+3>=len(events) or events[i+2][:3]!=row[:2]+["effect"]
                or events[i+3]!=row[:2]+["observed","shell",order[4]]):
            raise ValueError("unconfirmed bombardment")
        kind,body,outer=events[i+2][3].split(",")
        if kind!="defense" or not 0<=int(body)<=hp or not 0<=int(outer)<=wall:
            raise ValueError("invalid bombardment result")
        groups[key].append((hp,wall,int(body),int(outer)))
    pairs: list[dict[str,int]]=[]
    for key,shots in sorted(groups.items()):
        t,seat,city,x,y=key
        nxt=(t+1,seat,city,x,y)
        if (key in mixed or nxt in mixed or nxt not in groups or (t,seat) not in completed
                or (t+1,seat) not in completed):
            continue
        if any(a[2:]!=b[:2] for a,b in zip(shots,shots[1:])):
            continue
        hp,wall=shots[0][:2]
        after,outer=shots[-1][2:]
        new_hp,new_wall=groups[nxt][0][:2]
        pairs.append(dict(turn=t,seat=seat,city=city,x=x,y=y,shots=len(shots),
                          hp=hp,wall=wall,after=after,outer=outer,next_hp=new_hp,next_wall=new_wall))
    return pairs


def _settings() -> tuple[int,int]:
    """从本机已加载 Mod 的游戏数据库只读核对驻军上限和恢复参数。"""
    with closing(sqlite3.connect(DB.as_uri()+"?mode=ro",uri=True)) as con:
        cap=con.execute("SELECT HitPoints FROM Districts WHERE DistrictType='DISTRICT_CITY_CENTER'").fetchone()
        heal=con.execute("SELECT Value FROM GlobalParameters WHERE Name='COMBAT_HEAL_CITY_GARRISON'").fetchone()
    if not cap or not heal or not 0<int(heal[0])<int(cap[0]):
        raise ValueError("unverified garrison parameters")
    return int(cap[0]),int(heal[0])


def _estimate(pairs: list[dict[str,int]],seat: int,cap: int,heal: int) -> dict[str,object]:
    """用早期回执选绝对误差最小的整数恢复量。满血截断时保留并列区间。"""
    samples=[r for r in pairs if r["seat"]==seat and r["wall"]==r["outer"]==r["next_wall"]==0]
    if any(not 0<=r["after"]<=r["hp"]<=cap or not 0<=r["next_hp"]<=cap for r in samples):
        raise ValueError("unsupported city health")
    train=[r for r in samples if r["turn"]+1<240]
    test=[r for r in samples if r["turn"]>=240]
    def errors(rows: list[dict[str,int]],amount: int) -> list[int]:
        return [abs(min(cap,r["after"]+amount)-r["next_hp"]) for r in rows]
    result: dict[str,object]=dict(seat=seat,train=len(train),test=len(test))
    if not train:
        return result
    losses=[sum(errors(train,i)) for i in range(cap+1)]
    minimum=min(losses)
    best=[i for i,e in enumerate(losses) if e==minimum]
    result.update(best=best,amount=best[0],train_error=minimum)
    # A transition spanning the split is neither training nor a new independent game.
    boundary=[r for r in samples if r["turn"]==239]
    result["boundary"]=[dict(city=r["city"],after=r["after"],predicted=min(cap,r["after"]+best[0]),
                             observed=r["next_hp"]) for r in boundary]
    if test:
        for key,value in (("fit",best[0]),("base_rule",heal),("no_change",0)):
            residuals=errors(test,value)
            result[key]=dict(exact=residuals.count(0),total_error=sum(residuals),
                             misses=[(r["turn"],r["city"],d) for r,d in zip(test,residuals,strict=True) if d])
    return result


def _report(folder: Path) -> dict[str,object]:
    lines=(folder/"Lua.log").read_text(encoding="utf8",errors="replace").splitlines()
    pairs=_pressure(lines)
    cap,heal=_settings()
    models=[_estimate(pairs,s,cap,heal) for s in (0,1)]
    return dict(cap=cap,heal=heal,models=models,pairs=pairs)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder",type=Path)
    args=parser.parse_args()
    print(json.dumps(_report(args.folder),indent=2))
