"""比较同一组五目标完整研究路径，不调用游戏，不涉及外交或战局。"""
import argparse
from itertools import permutations
import json
from pathlib import Path
from random import Random
import subprocess
from tempfile import TemporaryDirectory

from client import check_routes,train_strategy
from client.opening_pack import CLIENT,ROOT,scenario
from research_path import load,Research


def reference(paths: dict[str,list[str]],costs: dict[str,int],needs: dict[str,int]) -> int:
    """枚举所有目标次序，按完成时实际累计的研究成本加权。"""
    best: int | None=None
    for order in permutations(needs):
        done: set[str]=set()
        elapsed=value=0
        for goal in order:
            elapsed+=sum(costs[key] for key in paths[goal] if key not in done)
            done.update(paths[goal])
            value+=elapsed*needs[goal]
        if best is None or value<best:
            best=value
    if best is None:
        raise ValueError("no reference")
    return best


def trace_value(tree: Research,trace: list[str],costs: dict[str,int],needs: dict[str,int]) -> int:
    check_routes.verify_trace(tree,list(needs),trace)
    elapsed=value=0
    for key in trace:
        elapsed+=costs[key]
        value+=elapsed*needs.get(key,0)
    return value


def execute(cases: list[dict[str,int]],nodes: list[str],edges: list[str],costs: dict[str,int],
            model: tuple[list[float],list[str]]) -> list[list[str]]:
    def prices(row: dict[str,int]) -> str:
        return "{"+",".join(f'[{json.dumps(k)}]={int(n)}' for k,n in row.items())+"}"
    def strings(row: list[str]) -> str:
        return "{"+",".join(map(json.dumps,row))+"}"
    program="\n".join(["local links="+strings(edges),"local nodes="+strings(nodes),
        "local groups={"+",".join(strings(list(row)) for row in cases)+"}",
        "local scheduleCases={"+",".join(prices(row) for row in cases)+"}",
        "local prices="+prices(costs),'local function include(name) assert(name=="TechAndCivicUnlockables") end',
        "local decide=(function()",train_strategy.module(*model),"end)()",
        (CLIENT/"test_routes.lua").read_text(encoding="utf8")])
    with TemporaryDirectory() as tmp:
        path=Path(tmp)/"schedule.lua"
        path.write_bytes(program.encode())
        result=subprocess.run(["texlua",str(path)],capture_output=True,text=True,timeout=60)
        if result.returncode:
            raise ValueError(result.stdout[-500:]+result.stderr[-500:])
    return [line.split(",") for line in result.stdout.splitlines()]


def evaluate(game: Path,opening: Path,model: Path,target: Path) -> None:
    if target.exists() or target.resolve().parent!=(ROOT/"runs").resolve():
        raise ValueError("new runs/ file required")
    tree=load(game)
    paths,costs=train_strategy.research_inputs(game)
    prior,edges=scenario(game,opening,1)
    current=train_strategy.verified(game,model)
    rng=Random(659221)
    cases: list[dict[str,int]]=[]
    seen: set[tuple[str,...]]=set()
    for i in range(512):
        prefix=("TECH_","CIVIC_")[i%2]
        pool=sorted(name for name in paths if name.startswith(prefix))
        goals=tuple(sorted(rng.sample(pool,5)))
        while goals in seen:
            goals=tuple(sorted(rng.sample(pool,5)))
        seen.add(goals)
        cases.append({key:rng.randint(1,5) for key in goals})
    optimum=[reference(paths,costs,row) for row in cases]
    weights=prior["weights"]
    if not isinstance(weights,list):
        raise ValueError("old model unavailable")
    old=check_routes.execute([list(row) for row in cases],sorted(tree.parents),edges,weights)
    new=execute(cases,sorted(tree.parents),edges,costs,current)
    metrics: dict[str,dict[str,int]]={}
    for name,traces in (("previous",old),("strategy",new)):
        gaps=[trace_value(tree,trace,costs,needs)-value
              for trace,needs,value in zip(traces,cases,optimum,strict=True)]
        if min(gaps)<0:
            raise ValueError("invalid reference")
        metrics[name]=dict(steps=sum(map(len,traces)),optimal=gaps.count(0),excess=sum(gaps),worst=max(gaps))
    with target.open("x",encoding="utf8") as f:
        json.dump(dict(scope="five-goal-static-prices",games=0,metrics=metrics,
                       records=[dict(needs=row,optimum=v,prior=a,strategy=b)
                                for row,v,a,b in zip(cases,optimum,old,new,strict=True)]),f)
    print(metrics)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("game","opening","model","target"):
        parser.add_argument(name,type=Path)
    args=parser.parse_args()
    evaluate(args.game,args.opening,args.model,args.target)
