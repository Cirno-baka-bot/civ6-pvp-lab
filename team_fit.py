"""两支探路部队共享已经看过的地块。读完路径后才从出生点集合计分。"""
from random import Random

if __name__!="code_probe":
    from explore_fit import Field


class TeamField(Field):
    def __init__(self,width: int,height: int,wrap: bool,land: list[int],starts: list[int]):
        super().__init__(width,height,wrap,land,starts)
        self.view: dict[int,dict[int,set[int]]]={}
        for radius in (1,2):
            self.view[radius]={i:{i}.union(*self.rings[i][:radius]) for i in land}

    def partner(self,start: int,rotation: int) -> int:
        if start not in self.land or not 0<=rotation<6 or not self.routes[start]:
            raise ValueError("no adjacent deployment")
        options=self.routes[start]
        return options[rotation%len(options)]

    def walk(self,start: int,weights: list[int],rotation: int,radius: int,burst: int) -> list[int]:
        """按一次或连续两次选格轮换单位，每次只占一个位置。"""
        if radius not in (1,2) or burst not in (1,2):
            raise ValueError("unknown movement test")
        a,b,c,d,e,f=weights
        view=self.view[radius]
        positions=[start,self.partner(start,rotation)]
        trace=positions.copy()
        seen=view[start]|view[positions[1]]
        visits: dict[int,int]={}
        for step in range(64):
            who=step//burst%2
            now,other=positions[who],positions[1-who]
            visible=view[now]|view[other]
            options=self.near[now]
            offset=rotation%len(options)
            best,top=now,None
            for i in options[offset:]+options[:offset]:
                if i==other or i not in self.land:
                    continue
                one,two,three=self.rings[i]
                score=(a*sum(p not in seen for p in one)+b*sum(p not in seen for p in two)
                       +c*sum(p not in seen for p in three)+d*visits.get(i,0)
                       +e*sum(visits.get(p,0) for p in one)
                       +f*sum(p in visible and p in self.land for p in one))
                if top is None or score>top:
                    best,top=i,score
            if now!=best:
                visits[best]=visits.get(best,0)+1
                positions[who]=best
                seen.update(view[best])
            trace.append(best)
        return trace

    def assess(self,trace: list[int],radius: int,burst: int) -> tuple[int,int,int,int]:
        if len(trace)!=66 or burst not in (1,2) or radius not in (1,2):
            raise ValueError("unknown team trace")
        positions=trace[:2]
        start,other=positions
        if start not in self.starts or other not in self.routes[start]:
            raise ValueError("invalid deployment")
        view=self.view[radius]
        seen=view[start]|view[other]
        targets=self.targets[start]
        cost=0
        for step,new in enumerate(trace[2:]):
            who=step//burst%2
            current=positions[who]
            if new==positions[1-who] or (new!=current and new not in self.routes[current]):
                raise ValueError("illegal team step")
            if new==current and any(i!=positions[1-who] for i in self.routes[current]):
                raise ValueError("unexpected team wait")
            cost+=len(targets-seen)
            positions[who]=new
            seen.update(view[new])
        return len(targets),len(targets&seen),cost+len(targets-seen),len(seen&self.land)


def fit_team(fields: list[TeamField],base: list[int],count: int=96) -> dict[str,object]:
    if not fields or count<2 or len(base)!=6 or not any(base):
        raise ValueError("missing training data")
    rng=Random(129385)
    tasks=[(f,start,j%6,r,1+j//6%2) for f in fields for j,start in enumerate(f.starts)
           if f.targets[start] for r in (1,2)]
    if not tasks:
        raise ValueError("no connected targets")
    def score(w: list[int]) -> int:
        value=0
        for field,start,rotation,radius,burst in tasks:
            _,hits,cost,land=field.assess(field.walk(start,w,rotation,radius,burst),radius,burst)
            value+=radius*(land+16*hits-cost)
        return value
    previous=score(base)
    pool=[(previous,base)]
    tried={tuple(base)}
    while len(tried)<count:
        if len(pool)<16:
            w=[rng.randint(-28,28) for _ in range(6)]
        else:
            parent=rng.choice(pool[:8])[1]
            w=[x+(rng.randint(-12,12) if rng.random()<0.5 else 0) for x in parent]
        if not any(w) or tuple(w) in tried:
            continue
        tried.add(tuple(w))
        pool.append((score(w),w))
        pool.sort(reverse=True)
    return dict(scope="two-unit-land-search",games=0,candidates=count,tasks=len(tasks),base=base,
                previous=previous,objective=pool[0][0],weights=pool[0][1])
