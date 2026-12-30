"""用内置地图的可通行陆地研究开拓者走出城市间距范围的相邻选步。"""
from collections.abc import Callable,Iterator
from random import Random
from typing import NamedTuple

from explore_fit import adjacent

LIMIT=12
CAPS=(4,4,4,5,5,12,4)
Vector=tuple[int,...]


class Step(NamedTuple):
    tile: int
    factors: Vector


class Ground:
    def __init__(self,w: int,h: int,wrap: bool,land: list[int],starts: list[int]):
        self.land=frozenset(land)
        if (not self.land or min(self.land)<0 or max(self.land)>=w*h or len(land)!=len(self.land)
                or not set(starts)<=self.land or min(w,h)<4):
            raise ValueError("bad plot list")
        self.near=[adjacent(w,h,wrap,i) for i in range(w*h)]
        self.routes={i:tuple(j for j in self.near[i] if j in self.land) for i in self.land}

    def distance(self,homes: tuple[int,...]) -> dict[int,int]:
        """按蜂窝格几何距离计算，不使用道路、地面移动消耗或视野。"""
        wave=set(homes)
        marked=dict.fromkeys(homes,0)
        for r in (1,2,3,4):
            wave={j for i in wave for j in self.near[i] if j not in marked}
            marked.update(dict.fromkeys(wave,r))
        return marked

    def origins(self,index: int) -> Iterator[tuple[int,...]]:
        """第二座己方城市仅用于路径压力测试，不假定游戏允许在此建城。"""
        yield (index,)
        d=self.distance((index,))
        known={index}
        for _ in range(6):
            known.update({j for i in known for j in self.routes[i]})
        possible=sorted(j for j in known if d.get(j)==4)
        if possible:
            yield (index,Random(150104+index).choice(possible))


Trace=Callable[[int,list[Step],int],None]


class Route:
    def __init__(self,ground: Ground,homes: tuple[int,...],radius: int):
        if (radius not in (2,3) or not homes or not set(homes)<=ground.land
                or len(set(homes))!=len(homes)):
            raise ValueError("bad observation")
        self.ground=ground
        self.homes=homes
        self.radius=radius
        self.ranges=ground.distance(homes)
        self.cache: dict[int,list[Step]]={}

    def available(self,i: int) -> bool:
        return self.ranges.get(i,4)==4

    def shortest(self) -> int | None:
        """仅用于事后比较和筛除 12 步内不可达的题，策略没有这个输入。"""
        start=self.homes[0]
        past=set(self.homes)
        wave={start}
        for step in range(1,LIMIT+1):
            wave={j for i in wave for j in self.ground.routes[i] if j not in past}
            if any(self.available(j) for j in wave):
                return step
            past.update(wave)
        return None

    def menu(self,now: int) -> list[Step]:
        if now in self.cache:
            return self.cache[now]
        seen={now}
        for _ in range(self.radius):
            seen.update({j for i in seen for j in self.ground.near[i]})
        local=seen.intersection(self.ground.land).difference(self.homes)
        def d(tile: int) -> int:
            return self.ranges.get(tile,4)
        rows: list[Step]=[]
        for i in self.ground.near[now]:
            if i not in local:
                continue
            one={j for j in self.ground.near[i] if j!=now and j in local}
            two={j for t in one for j in self.ground.near[t] if j!=now and j in local and j!=i}-one
            rows.append(Step(i,(d(i),max(map(d,one),default=0),max(map(d,two),default=0),
                                sum(d(j)==4 for j in one),
                                len(one),len(two))))
        self.cache[now]=rows
        return rows

    def walk(self,model: list[int] | None,trace: Trace | None=None,*,search: bool=False) -> list[int]:
        if model is not None and search:
            raise ValueError("separate policies required")
        visits: dict[int,int]={}
        path=[self.homes[0]]
        for _ in range(LIMIT):
            now=path[-1]
            rows=self.menu(now)
            if not rows:
                break
            options=[Step(i,f+((visits.get(i,0) if search else min(visits.get(i,0),4)),)) for i,f in rows]
            if model is None:
                def order(row: Step) -> tuple[int,int,int]:
                    depth=next((k for k,d in enumerate(row.factors[:3],1) if d==4),4) if search else 4
                    return -depth,-visits.get(row.tile,0),row.factors[0]
                choice=max(options,key=order)
            else:
                choice=max(options,key=lambda r:score(r.factors,model))
            if trace:
                trace(now,options,choice.tile)
            path.append(choice.tile)
            if self.available(choice.tile):
                break
            visits[choice.tile]=visits.get(choice.tile,0)+1
        return path

    def cost(self,path: list[int]) -> int:
        return len(path)-1 if self.available(path[-1]) else LIMIT+1


def score(v: Vector,w: list[int]) -> int:
    a,b,c,d,e,f,g=v
    p,q,r,s,t,u,h=w
    return a*p+b*q+c*r+d*s+e*t+f*u+g*h


def fit(fields: list[Ground]) -> dict[str,object]:
    """从零开始，以超时罚为 13 步的路径长度为目标，随机扰动并择优保留。"""
    rng=Random(618824)
    cases: list[Route]=[]
    for field in fields:
        for origin in rng.sample(sorted(field.land),min(72,len(field.land))):
            for homes in field.origins(origin):
                for radius in (2,3):
                    task=Route(field,homes,radius)
                    if task.shortest() is not None:
                        cases.append(task)
    if not cases:
        raise ValueError("no reachable sites")
    def evaluate(w: list[int]) -> tuple[int,int]:
        costs=[case.cost(case.walk(w)) for case in cases]
        return sum(costs),costs.count(LIMIT+1)
    best=[0]*len(CAPS)
    current=evaluate(best)
    history=[current]
    for scale in (32,32,24,24,16,12,8,6,4,2,1,1):
        children=[[w+rng.randint(-scale,scale) for w in best] for _ in range(12)]
        for child in children:
            value=evaluate(child)
            if value<current:
                best,current=child,value
        history.append(current)
    return dict(weights=best,cases=len(cases),history=history,routes=len(cases)*145,games=0)
