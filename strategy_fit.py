"""按剩余研究投入和解锁需求训练排序。只评估给定研究目标的首选。"""
from functools import lru_cache
from random import Random
import math


def schedule(paths: list[dict[str,int]], needs: list[int]) -> list[int]:
    """计算先完成各个目标再最优排序的总等待成本。严格包含其他目标时不可先完成。"""
    if (not 1<=len(paths)<=6 or len(paths)!=len(needs) or any(type(w) is not int or w<1 for w in needs)
            or any(not row or any(type(c) is not int or c<1 for c in row.values()) for row in paths)):
        raise ValueError("bad research problem")
    costs: dict[str,int]={}
    for row in paths:
        for name,value in row.items():
            if costs.setdefault(name,value)!=value:
                raise ValueError("inconsistent cost")
    sets=[frozenset(row) for row in paths]
    if len(set(sets))!=len(sets):
        raise ValueError("duplicate goal")
    masks=[sum(1<<j for j,p in enumerate(sets) if p<row) for row in sets]

    @lru_cache(maxsize=64)
    def solve(mask: int) -> tuple[int,...]:
        done: set[str]=set()
        unpaid=0
        for i,row in enumerate(sets):
            if mask&(1<<i):
                done.update(row)
            else:
                unpaid+=needs[i]
        if not unpaid:
            return (0,)
        choices: list[int]=[]
        for i,row in enumerate(sets):
            if mask&(1<<i) or masks[i]&~mask:
                choices.append(-1)
                continue
            rest=solve(mask|(1<<i))
            choices.append(unpaid*sum(costs[key] for key in row-done)+min(v for v in rest if v>=0))
        return tuple(choices)

    result=list(solve(0))
    solve.cache_clear()
    return result


def inputs_for(paths: list[dict[str,int]],needs: list[int],i: int) -> list[float]:
    row=paths[i]
    amount=sum(row.values())
    sizes=[sum(p.values()) for p in paths]
    weight=sum(needs)
    reach=unique=shared=max_share=0.0
    seen: set[str]=set()
    for j,other in enumerate(paths):
        if i==j:
            continue
        overlap=sum(c for name,c in row.items() if name in other)
        seen.update(other)
        reach+=needs[j]*overlap/sizes[j]
        shared+=needs[j]*overlap/amount
        max_share=max(max_share,overlap/sizes[j])
    unique=sum(c for name,c in row.items() if name not in seen)/amount
    relative=amount/sum(sizes)
    average=sum(sizes)/weight
    return [relative,needs[i]/weight,relative/needs[i],reach/weight,shared/weight,
            unique,max_share,math.log(average*needs[i]/amount),
            math.log(average*(needs[i]+reach)/amount),relative*unique]


def train_strategy(graph: dict[str,list[str]],costs: dict[str,int],n: int=16000,test: int=4000) -> dict[str,object]:
    """按前置闭包留出目标组合。试题中费用与进度固定，需求数为合成条件。"""
    pools=[[k for k in sorted(graph) if k.startswith(prefix)] for prefix in ("TECH_","CIVIC_")]
    reserved: set[tuple[str,...]]=set()
    def sample(rng: Random,index: int) -> tuple[list[dict[str,int]],list[int],list[int]]:
        pool=pools[index%2]
        for _ in range(200):
            done=set(graph[rng.choice(pool)]) if rng.random()<0.8 else set()
            available=[name for name in pool if name not in done]
            if len(available)<6:
                continue
            goals=tuple(sorted(rng.sample(available,6)))
            if goals in reserved:
                continue
            budget: dict[str,int]={}
            paths: list[dict[str,int]]=[]
            for goal in goals:
                path: dict[str,int]={}
                for name in graph[goal]:
                    if name not in done:
                        if name not in budget:
                            budget[name]=rng.randint(1,costs[name]) if rng.random()<0.3 else costs[name]
                        path[name]=budget[name]
                paths.append(path)
            needs=[rng.randint(1,5) for _ in goals]
            values=schedule(paths,needs)
            if sum(v>=0 for v in values)>=2:
                reserved.add(goals)
                return paths,needs,values
        raise ValueError("insufficient independent goal sets")

    w=[0.0]*10
    avg=[0.0]*10
    rng=Random(409026)
    updates=0
    stats={k:{"correct":0,"excess":0} for k in ("fewest_nodes","least_remaining","cost_per_unlock","learned")}
    for i in range(n+test):
        if i==n:
            w=[v/n for v in avg]
            rng=Random(7288991)
        paths,needs,values=sample(rng,i)
        active=[j for j,v in enumerate(values) if v>=0]
        data={j:inputs_for(paths,needs,j) for j in active}
        pred=max(active,key=lambda j:sum(x*y for x,y in zip(data[j],w)))
        best=min(active,key=lambda j:values[j])
        if i<n:
            if values[pred]>values[best]:
                diff=[x-y for x,y in zip(data[best],data[pred])]
                factor=min(1.0,0.2/(0.001+sum(v*v for v in diff)))
                w=[v+factor*x for v,x in zip(w,diff)]
                updates+=1
            avg=[a+b for a,b in zip(avg,w)]
        else:
            indices=[min(active,key=lambda j:len(paths[j])),
                     min(active,key=lambda j:sum(paths[j].values())),
                     min(active,key=lambda j:sum(paths[j].values())/needs[j]),pred]
            for row,j in zip(stats.values(),indices):
                row["correct"]+=values[j]==values[best]
                row["excess"]+=values[j]-values[best]
    return dict(scope="weighted-unlocks",games=0,train=n,test=test,weights=w,updates=updates,
                exact=stats,unique_goal_sets=len(reserved),nodes=len(graph))
