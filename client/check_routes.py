"""在尚未训练的六目标组合上，逐项执行 Lua 研究选择并独立检查路径。"""
import argparse
from collections.abc import Sequence
from itertools import permutations
import json
from pathlib import Path
from random import Random
import subprocess
from tempfile import TemporaryDirectory

from client.opening_pack import CLIENT, ROOT, scenario
from opening_fit import dataset
from research_path import Research, load


def select_cases(graph: dict[str,list[str]], count: int) -> list[list[str]]:
    seen: set[tuple[str,...]] = set()
    dataset(graph,62410,16000,seen)
    dataset(graph,62411,4096,seen)
    rng = Random(62412)
    cases: list[list[str]] = []
    for _ in range(count*10):
        prefix = ("TECH_","CIVIC_")[len(cases)%2]
        pool = sorted(n for n in graph if n.startswith(prefix))
        goals = sorted(rng.sample(pool,6))
        if tuple(goals) not in seen:
            cases.append(goals)
            seen.add(tuple(goals))
        if len(cases)==count:
            return cases
    raise ValueError("not enough cases")


def reference(tree: Research, goals: list[str]) -> int:
    """六目标枚举 720 个目标顺序，只用于评分。"""
    keys = {name: 1<<i for i,name in enumerate(sorted(tree.parents))}
    masks = [sum(keys[n] for n in tree.needed({g},set())) for g in goals]
    best = 1<<30
    for order in permutations(masks):
        combined = total = 0
        for item in order:
            combined |= item
            total += combined.bit_count()
        best = min(best,total)
    return best


def verify_trace(tree: Research, goals: list[str], trace: list[str]) -> int:
    done: set[str] = set()
    required = tree.needed(set(goals), done)
    total = 0
    for i,key in enumerate(trace,1):
        if key in done or key not in required or not tree.parents[key] <= done:
            raise ValueError(f"illegal prerequisite step {key}")
        done.add(key)
        if key in goals:
            total += i
    if done!=required:
        raise ValueError("incomplete route")
    return total


def execute(groups: list[list[str]], nodes: list[str], edges: list[str],
            weights: list[float]) -> list[list[str]]:
    def table(values: Sequence[object]) -> str:
        return json.dumps(values,allow_nan=False).replace("[","{").replace("]","}")

    lua = "\n".join(["local links="+table(edges), "local nodes="+table(nodes), "local groups="+table(groups),
                     "local policy={weights="+table(weights)+"}",
                     "local rank=(function()", (CLIENT/"opening_rank.lua").read_text(encoding="utf8"),
                     "end)()", "local decide=(function()",
                     (CLIENT/"opening_decide.lua").read_text(encoding="utf8"), "end)()",
                     (CLIENT/"test_routes.lua").read_text(encoding="utf8")])
    with TemporaryDirectory() as folder:
        path = Path(folder)/"routes.lua"
        path.write_text(lua,encoding="utf8")
        try:
            output = subprocess.check_output(["texlua",str(path)],text=True,timeout=60)
        except subprocess.CalledProcessError as exc:
            raise ValueError(f"Lua route error: {exc.output[-400:]}") from exc
    return [s.split(",") for s in output.splitlines()]


def evaluate(game: Path, model: Path, target: Path) -> None:
    if target.exists() or target.resolve().parent!=(ROOT/"runs").resolve():
        raise ValueError("new runs/ file required")
    policy, edges = scenario(game, model, 1)
    tree = load(game)
    graph = {n:sorted(tree.needed({n},set())) for n in tree.parents if n not in tree.dynamic}
    groups = select_cases(graph, 512)
    truth = [reference(tree,g) for g in groups]
    records: list[dict[str,object]] = [{"goals":g,"minimum":v} for g,v in zip(groups,truth,strict=True)]
    metrics: dict[str,dict[str,int]] = {}
    for name,weights in (("shortest",[-1.0]+[0.0]*7),("ranked",policy["weights"])):
        if not isinstance(weights,list):
            raise ValueError("unknown ranker")
        traces = execute(groups,sorted(tree.parents),edges,weights)
        gaps: list[int] = []
        for i,(goals,trace) in enumerate(zip(groups,traces,strict=True)):
            total = verify_trace(tree,goals,trace)
            if total<truth[i]:
                raise ValueError("incorrect optimum")
            gaps.append(total-truth[i])
            records[i][name] = dict(order=trace,objective=total)
        metrics[name]=dict(steps=sum(map(len,traces)),optimal=gaps.count(0),excess=sum(gaps),
                           worst=max(gaps))
    with target.open("x", encoding="utf8") as out:
        json.dump(dict(scope="static-research-only", games=0, metrics=metrics, samples=records),out)
    print(metrics)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("game",type=Path)
    parser.add_argument("model",type=Path)
    parser.add_argument("target",type=Path)
    args=parser.parse_args()
    evaluate(args.game,args.model,args.target)
