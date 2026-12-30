"""只对研究依赖图做多目标排序训练，无游戏回合和玩家数据。"""
from functools import lru_cache
from random import Random
import math


def size(bits: int) -> int:
    return bin(bits).count("1")


def features(paths: list[int], i: int) -> tuple[float, ...]:
    """每个目标描述为仍欠缺的前置集合（含自己）。"""
    here = paths[i]
    width = size(here)
    others = [p for j, p in enumerate(paths) if j != i]
    if not width or not others:
        raise ValueError("need at least two incomplete targets")
    extra = [size(p & ~here) for p in others]
    overlap = [size(p & here) for p in others]
    unique = here
    for p in others:
        unique &= ~p
    return (width, min(extra), sum(extra) / len(extra), size(unique),
            sum(c / (c + e) for c, e in zip(overlap, extra)) / len(extra),
            sum(c / (1 + e) for c, e in zip(overlap, extra)) / len(extra),
            min(overlap), max(overlap))


def costs(paths: list[int]) -> list[int]:
    """先完成指定目标，余下目标最优排序时的完成序号之和。"""
    if not 1 <= len(paths) <= 10 or any(p <= 0 for p in paths) or len(set(paths)) != len(paths):
        raise ValueError("bad target set")

    @lru_cache(maxsize=None)
    def solve(done: int) -> int:
        options = [p | done for p in paths if p & ~done]
        if not options:
            return 0
        # Nested objectives must be counted when completed en route.
        return min(len(options) * size(new ^ done) + solve(new) for new in options
                   if not any(other != new and other & new == other for other in options))

    return [len(paths)*size(p) + solve(p) if not any(q!=p and q&p == q for q in paths)
            else -1 for p in paths]


def score(row: tuple[float, ...], w: list[float]) -> float:
    return sum(x*y for x, y in zip(row, w))


def dataset(graph: dict[str, list[str]], seed: int, count: int, reserved: set[tuple[str, ...]]
            ) -> list[tuple[list[tuple[float, ...]], list[int], list[str]]]:
    """局面由前置闭包产生，目标组合跨集合互斥。"""
    rng = Random(seed)
    names = sorted(graph)
    codes = {name: 1 << i for i, name in enumerate(names)}
    closure = {k: sum(codes[n] for n in v) for k, v in graph.items()}
    pools = [[n for n in names if n.startswith(prefix)] for prefix in ("TECH_", "CIVIC_")]
    rows: list[tuple[list[tuple[float, ...]], list[int], list[str]]] = []
    for _ in range(count*40):
        pool = pools[len(rows) % 2]
        done = 0
        if rng.random() < 0.75:
            done = closure[rng.choice(pool)]
        legal = [n for n in pool if not codes[n] & done]
        if len(legal) < 6:
            continue
        goals = sorted(rng.sample(legal, 6))
        key = tuple(goals)
        if key in reserved:
            continue
        paths = [closure[n] & ~done for n in goals]
        values = costs(paths)
        indices = [j for j, cost in enumerate(values) if cost >= 0]
        if len(indices) < 2:
            continue
        reserved.add(key)
        rows.append(([features(paths, j) for j in indices], [values[j] for j in indices],
                     [goals[j] for j in indices]))
        if len(rows)==count:
            return rows
    raise ValueError("insufficient distinct multi-target cases")


def fit_rank(rows: list[tuple[list[tuple[float, ...]], list[int], list[str]]]) -> list[float]:
    """在线成对排序。只比较不同代价的选项，累计平均参数。"""
    weights = [0.0]*8
    summed = [0.0]*8
    updates = 0
    for _ in range(4):
        for xs, ys, _names in rows:
            for i, a in enumerate(xs):
                for j, b in enumerate(xs[:i]):
                    if ys[i]==ys[j]:
                        continue
                    sign = 1 if ys[i]<ys[j] else -1
                    direction = [(x-y)*sign for x, y in zip(a,b)]
                    margin = score(tuple(direction), weights)
                    norm = sum(x*x for x in direction)
                    if margin < 1 and norm > 0:
                        step = min(0.1, (1-margin)/norm)
                        for k, diff in enumerate(direction):
                            weights[k] += step*diff
                    for k, w in enumerate(weights):
                        summed[k] += w
                    updates += 1
    if not updates:
        raise ValueError("no learning signal")
    return [round(w/updates, 10) for w in summed]


def evaluate_rank(rows: list[tuple[list[tuple[float, ...]], list[int], list[str]]],
                  weights: list[float]) -> dict[str, object]:
    exact = [0, 0]
    gaps = [0, 0]
    uneven = 0
    for xs, ys, _names in rows:
        optimum = min(ys)
        uneven += int(max(ys) != optimum)
        short = min(range(len(xs)), key=lambda j: xs[j][0])
        best = max(range(len(xs)), key=lambda j: score(xs[j], weights))
        for k, index in enumerate((short, best)):
            gap = ys[index]-optimum
            exact[k] += int(gap==0)
            gaps[k] += gap
    return dict(total=len(rows), informative=uneven,
                metrics={name: dict(optimal=exact[k], excess=gaps[k])
                         for k,name in enumerate(("shortest", "ranked"))})


def train_opening(graph: dict[str, list[str]]) -> dict[str, object]:
    reserved: set[tuple[str, ...]] = set()
    train = dataset(graph, 62410, 16000, reserved)
    weights = fit_rank(train)
    if not all(math.isfinite(w) for w in weights):
        raise ValueError("nonfinite ranker")
    test = dataset(graph, 62411, 4096, reserved)
    return dict(weights=weights, train_count=len(train), games=0, scope="research-order-only",
                holdout=evaluate_rank(test, weights), tech=evaluate_rank(test[::2], weights),
                civic=evaluate_rank(test[1::2], weights))
