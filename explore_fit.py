"""仅在本地读入的陆地连通图上学习发现目标。一步是一次相邻选择。"""
from random import Random


def adjacent(width: int, height: int, wrap: bool, index: int) -> tuple[int,...]:
    x,y=index%width,index//width
    right=x+y%2
    return tuple(b*width+a%width for a,b in ((right,y+1),(x+1,y),(right,y-1),
                 (right-1,y-1),(x-1,y),(right-1,y+1))
                 if 0<=b<height and (wrap or 0<=a<width))


class Field:
    def __init__(self, width: int, height: int, wrap: bool, land: list[int], starts: list[int]):
        self.width,self.height=width,height
        self.near=[adjacent(width,height,wrap,i) for i in range(width*height)]
        self.land=set(land)
        self.starts=starts
        if width<4 or height<4 or not self.land.issubset(range(len(self.near))) or not set(starts)<=self.land:
            raise ValueError("invalid terrain input")
        self.routes={i:tuple(j for j in self.near[i] if j in self.land) for i in land}
        self.rings: dict[int,tuple[tuple[int,...],...]]={}
        for i in land:
            known={i}
            wave={i}
            layers: list[tuple[int,...]]=[]
            for _ in range(3):
                wave={p for j in wave for p in self.near[j]}-known
                layers.append(tuple(wave))
                known.update(wave)
            self.rings[i]=tuple(layers)
        self.targets: dict[int,set[int]]={}
        for start in starts:
            visited={start}
            todo=[start]
            for i in todo:
                for j in self.routes[i]:
                    if j not in visited:
                        todo.append(j)
                        visited.add(j)
            self.targets[start]=set(starts).intersection(visited)-{start}

    def path(self,start: int,weights: list[int] | None,rotation: int=0,
             radius: int=2,limit: int=64) -> list[int]:
        """选步仅用相邻可达菜单、已揭示标记、可见陆地与己方走过的位置。"""
        if radius not in (1,2) or start not in self.land or not 0<=rotation<6:
            raise ValueError("invalid walk")
        seen: set[int]=set()
        visits: dict[int,int]={}
        trail=[start]
        if weights is not None:
            a,b,c,d,e,f=weights
        for _ in range(limit):
            now=trail[-1]
            view={now,*self.rings[now][0]}
            if radius==2:
                view.update(self.rings[now][1])
            seen.update(view)
            best=None
            top=None
            options=self.near[now]
            offset=rotation%len(options)
            for j in options[offset:]+options[:offset]:
                if j not in self.land:
                    continue
                one,two,three=self.rings[j]
                fog=sum(p not in seen for p in one)
                count=visits.get(j,0)
                if weights is None:
                    score=(fog,-count)
                else:
                    score=(a*fog+b*sum(p not in seen for p in two)+c*sum(p not in seen for p in three)
                           +d*count+e*sum(visits.get(p,0) for p in one)
                           +f*sum(p in view and p in self.land for p in one),)
                if top is None or score>top:
                    best,top=j,score
            if best is None:
                break
            trail.append(best)
            visits[best]=visits.get(best,0)+1
        return trail

    def result(self,trail: list[int],radius: int) -> tuple[int,int,int,int,int]:
        """完成整条路线后才查询可达目标。未发现按 65 步计入代价。"""
        targets=self.targets[trail[0]]
        seen: set[int]=set()
        found: dict[int,int]={}
        for step,i in enumerate(trail):
            visible={i,*self.rings[i][0]}
            if radius==2:
                visible.update(self.rings[i][1])
            for p in visible&targets:
                found.setdefault(p,step)
            seen.update(visible)
        return (len(targets),len(found),sum(found.values())+65*(len(targets)-len(found)),
                len(seen&self.land),len(set(trail)))


def measure(field: Field, weights: list[int] | None, rotations: range, radius: int) -> dict[str,int]:
    rows=[field.result(field.path(i,weights,r,radius),radius) for i in field.starts for r in rotations]
    return dict(paths=len(rows),pairs=sum(row[0] for row in rows),found=sum(row[1] for row in rows),
                cost=sum(row[2] for row in rows),land=sum(row[3] for row in rows),
                unique=sum(row[4] for row in rows))


def fit_explore(inputs: dict[str,list[object]]) -> dict[str,object]:
    fields=[Field(*args) for args in inputs.values()]
    rng=Random(67391)
    def score(w: list[int]) -> int:
        total=0
        for field in fields:
            m=measure(field,w,range(1),2)
            stress=measure(field,w,range(1),1)
            total+=2*(m["land"]-m["cost"])+stress["land"]-stress["cost"]
        return total
    population: list[tuple[int,list[int]]]=[]
    seen: set[tuple[int,...]]=set()
    while len(seen)<64:
        if len(seen)<16:
            w=[rng.randint(-24,24) for _ in range(6)]
        else:
            parent=rng.choice(population[:6])[1]
            w=[val+(rng.randint(-12,12) if rng.random()<0.5 else 0) for val in parent]
        if tuple(w) in seen or not any(w):
            continue
        seen.add(tuple(w))
        population.append((score(w),w))
        population.sort(reverse=True)
    value,winner=population[0]
    return dict(scope="land-search-v1",weights=winner,objective=value,candidates=len(seen),
                training={key:{"before":measure(f,None,range(1),2),"after":measure(f,winner,range(1),2)}
                          for key,f in zip(inputs,fields)})
