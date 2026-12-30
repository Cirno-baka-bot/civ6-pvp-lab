"""按单步合法前进格的冲突图训练排序。图不包含战斗结果。"""
from random import Random


def graph(rng: Random) -> dict[int, list[int]]:
    width=rng.randint(3,7)
    return {i:sorted(rng.sample(range(width),rng.randint(1,3))) for i in range(rng.randint(3,7))}


def after(g: dict[int,list[int]], unit: int, tile: int) -> dict[int,list[int]]:
    return {i:[j for j in moves if j!=tile] for i,moves in g.items() if i!=unit}


def maximum(g: dict[int,list[int]]) -> int:
    """用增广路核对最大能同时安排多少个不同落点。"""
    taken: dict[int,int]={}
    def augment(i: int, seen: set[int]) -> bool:
        for j in g[i]:
            if j in seen:
                continue
            seen.add(j)
            if j not in taken or augment(taken[j],seen):
                taken[j]=i
                return True
        return False
    return sum(augment(i,set()) for i in g)


def features(g: dict[int,list[int]], i: int, j: int) -> list[int]:
    other=[len(v) for u,v in g.items() if i!=u and j in v]
    return [len(g[i]),len(other),other.count(1),other.count(2),
            sum(len(set(v)&set(g[i])) for u,v in g.items() if i!=u)]


def ranked(g: dict[int,list[int]], w: list[int]) -> list[tuple[int,int]]:
    return sorted(((i,j) for i,moves in g.items() for j in moves),
                  key=lambda a:(-sum(x*y for x,y in zip(features(g,*a),w)),*a))


def rollout(g: dict[int,list[int]], w: list[int] | None) -> int:
    count=0
    while any(g.values()):
        i,j=ranked(g,w)[0] if w else next((u,v[0]) for u,v in g.items() if v)
        g=after(g,i,j)
        count+=1
    return count


def train_advance(n: int=16000, test: int=4000) -> dict[str,object]:
    rng=Random(811991)
    w=[0]*5
    total=[0]*5
    updates=0
    for _ in range(n):
        g=graph(rng)
        target=maximum(g)
        actions=ranked(g,w)
        good=next(a for a in actions if 1+maximum(after(g,*a))==target)
        if good!=actions[0]:
            updates+=1
            w=[a+b-c for a,b,c in zip(w,features(g,*good),features(g,*actions[0]))]
        total=[a+b for a,b in zip(w,total)]
    rng=Random(948321)
    optimal=naive=learned=slots=baseline_slots=possible=0
    for _ in range(test):
        g=graph(rng)
        best=maximum(g)
        baseline=rollout(g,None)
        picked=rollout(g,total)
        possible+=best
        baseline_slots+=baseline
        slots+=picked
        naive+=baseline==best
        learned+=picked==best
        optimal+=1+maximum(after(g,*ranked(g,total)[0]))==best
    return dict(scope="advance-matching",train=n,test=test,weights=total,updates=updates,
                learned_optimal=learned,first_optimal=optimal,baseline_optimal=naive,
                placed=slots,baseline_placed=baseline_slots,maximum=possible)
