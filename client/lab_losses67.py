"""复验落单的部队。地形全图只供行军结束后的距离核对。"""
import argparse
import hashlib
import json
from pathlib import Path

from client.lab_land67 import CLIENT, _land_policy
from client.lab_pair_walk import _cases, _decode
from client.lab_walk import _simulate
from client.train_explore import HELD, inputs
from explore_fit import adjacent


def _remaining(w: int,h: int,wrap: bool,land: set[int],goal: int,
               blocked: int | None) -> dict[int,int]:
    """从三格内所有可站立点往外计算静态最少步数。"""
    ring={goal}
    for _ in range(3):
        ring.update({j for i in ring for j in adjacent(w,h,wrap,i)})
    queue=[i for i in ring if i in land and i!=blocked]
    steps=dict.fromkeys(queue,0)
    for i in queue:
        for j in adjacent(w,h,wrap,i):
            if j!=blocked and j in land and j not in steps:
                steps[j]=steps[i]+1
                queue.append(j)
    return steps


def _losses(game: Path) -> list[dict[str,object]]:
    report=json.loads((CLIENT.parent/"runs/land-review-67.json").read_text(encoding="utf8"))
    policy=_land_policy()
    if report["selected"]!=2 or report["policy"]!=hashlib.sha256(policy.encode()).hexdigest():
        raise ValueError("unmatched policy")
    maps=inputs(game,HELD)
    result: list[dict[str,object]]=[]
    for seed,review in report["reviews"].items():
        w,h,wrap,land,cases=_cases(maps[review["name"]],int(seed))
        losses=[c for c in review["changes"] if c["old"][:2]==[1,1]]
        if len(losses)!=review["scores"]["2"]["lost"]:
            raise ValueError("missing failed pairs")
        for case in losses:
            goal=case["goal"]
            text=" ".join(map(str,[goal,*case["starts"]]))
            if text not in cases or sum(case["new"][:2])!=1:
                raise ValueError("not a solo straggler")
            trace: list[str]=[]
            raw=_simulate(w,h,wrap,land,[text],(0,2),policy,team=True,trace=trace)
            rows=_decode(raw,(0,2))
            if list(rows[0][0])!=case["old"] or list(rows[2][0])!=case["new"]:
                raise ValueError("route changed")
            sections="\n".join(trace).split("start "+text+"\n")
            if len(sections)!=3 or sections[0]:
                raise ValueError("missing trace")
            old,new=[s.splitlines() for s in sections[1:]]
            failed=case["new"][:2].index(0)
            pos=list(case["starts"])
            path=[pos[failed]]
            for move in new:
                turn,unit,src,dst,kind=move.split()
                index=int(unit)-1
                if (index not in (0,1) or pos[index]!=int(src) or int(dst)==pos[1-index]
                        or not 1<=int(turn)<=12 or (kind=="skip")!=(src==dst)
                        or src!=dst and int(dst) not in adjacent(w,h,wrap,int(src))):
                    raise ValueError("invalid route trace")
                pos[index]=int(dst)
                if index==failed and src!=dst:
                    path.append(pos[index])
            free=_remaining(w,h,wrap,set(land),goal,None)
            other=pos[1-failed]
            if free[other]!=0 or free[path[-1]]==0:
                raise ValueError("arrival mismatch")
            occupied=_remaining(w,h,wrap,set(land),goal,other)
            result.append(dict(seed=int(seed),goal=goal,starts=case["starts"],failed=failed+1,
                               old=old,new=new,ally=other,steps=len(path)-1,
                               initial=free[path[0]],remaining=free[path[-1]],
                               blocked_remaining=occupied.get(path[-1]),
                               missed_budget_at=next((i for i,site in enumerate(path) if i+free[site]>24),None)))
    return result


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("game",type=Path)
    args=parser.parse_args()
    print(json.dumps(_losses(args.game),indent=2))
